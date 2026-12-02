from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import tools.shipglows_fetch as fetch  # noqa: E402  (adds tools/ to sys.path)
import shipglows_youtube as yt  # noqa: E402


def player_html(title: str = "Demo Video", author: str = "ShipGlows", length_s: str = "75", desc: str = "Hello world") -> str:
    payload = {
        "videoDetails": {
            "title": title,
            "author": author,
            "lengthSeconds": length_s,
            "shortDescription": desc,
        },
        "microformat": {
            "playerMicroformatRenderer": {
                "publishDate": "2026-12-01",
            }
        },
    }
    return f"<html><head><title>{title}</title></head><body><script>var ytInitialPlayerResponse = {json.dumps(payload)};</script></body></html>"


class TextResponse:
    def __init__(self, body: str | bytes, content_type: str = "text/html; charset=utf-8"):
        self.body = body.encode("utf-8") if isinstance(body, str) else body
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size=-1):
        return self.body[:size]


class YouTubeHelpersTests(unittest.TestCase):
    def test_extract_video_id_supported_and_rejected_urls(self):
        self.assertEqual(yt.extract_video_id("https://www.youtube.com/watch?v=jNQXAC9IVRw&t=5s"), "jNQXAC9IVRw")
        self.assertEqual(yt.extract_video_id("https://youtu.be/jNQXAC9IVRw?si=abc"), "jNQXAC9IVRw")
        self.assertEqual(yt.extract_video_id("https://m.youtube.com/shorts/jNQXAC9IVRw"), "jNQXAC9IVRw")
        self.assertEqual(yt.extract_video_id("https://www.youtube.com/live/jNQXAC9IVRw"), "jNQXAC9IVRw")
        self.assertEqual(yt.extract_video_id("https://www.youtube.com/embed/jNQXAC9IVRw"), "jNQXAC9IVRw")

        self.assertIsNone(yt.extract_video_id("https://www.youtube.com/@openai"))
        self.assertIsNone(yt.extract_video_id("https://www.youtube.com/playlist?list=PL123"))
        self.assertIsNone(yt.extract_video_id("https://www.youtube.com/watch?v=short"))
        self.assertIsNone(yt.extract_video_id("https://example.com/watch?v=jNQXAC9IVRw"))

    def test_vtt_to_text_cleans_headers_tags_notes_and_rolling_duplicates(self):
        vtt = """WEBVTT
Kind: captions
Language: en

NOTE Ignored comment block

STYLE
::cue { color: white; }

1
00:00:00.000 --> 00:00:02.000
<c>Hello</c>

00:00:02.000 --> 00:00:04.000
Hello world &amp; friends.

00:00:04.000 --> 00:00:06.000
Hello world &amp; friends.

00:00:06.000 --> 00:00:08.000
Welcome to ShipGlows.
"""
        text = yt.vtt_to_text(vtt)
        self.assertEqual(text, "Hello world & friends. Welcome to ShipGlows.")

    def test_choose_subtitle_track_prefers_manual_then_original_auto_then_explicit_lang(self):
        info = {
            "language": "ja",
            "subtitles": {
                "live_chat": [{"ext": "json3", "url": "https://www.youtube.com/chat"}],
                "en": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?lang=en"}],
                "fr": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?lang=fr"}],
            },
            "automatic_captions": {
                "ja-orig": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?lang=ja"}],
                "en": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?lang=en-auto"}],
            },
        }
        self.assertEqual(
            yt.choose_subtitle_track(info),
            ("fr", False, "https://www.youtube.com/api/timedtext?lang=fr"),
        )
        self.assertEqual(
            yt.choose_subtitle_track(info, preferred_langs=["en"]),
            ("en", False, "https://www.youtube.com/api/timedtext?lang=en"),
        )
        info_auto_only = {"language": "ja", "subtitles": {"live_chat": []}, "automatic_captions": info["automatic_captions"]}
        self.assertEqual(
            yt.choose_subtitle_track(info_auto_only),
            ("ja-orig", True, "https://www.youtube.com/api/timedtext?lang=ja"),
        )

    def test_ytdlp_base_args_always_disable_cookies_and_playlists(self):
        args = yt.ytdlp_base_args("yt-dlp")
        self.assertIn("--no-cookies", args)
        self.assertIn("--no-playlist", args)
        self.assertNotIn("--cookies", args)
        self.assertNotIn("--cookies-from-browser", args)


class YouTubeFetchAndWhisperTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            {
                "GROQ": "",
                "GROQ_API_KEY": "",
                "OPENAI_API_KEY": "",
                "DEEPSEEK_API_KEY": "",
                "CRAWL4AI_API_TOKEN": "",
                "SHIPGLOWS_CRAWL4AI_URL": "off",
                "SHIPGLOWS_SCRAPING_AUTOSTART": "off",
                "FIRECRAWL_API_KEY": "",
                "PARALLEL_API_KEY": "",
                fetch.BROWSER_ENV: "off",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        for key in (yt.SUBTITLES_ENV, yt.TRANSCRIBE_ENV, yt.LANGS_ENV, fetch.HTTP_ENV):
            os.environ.pop(key, None)

    def test_fetch_youtube_uses_direct_vtt_fast_path_and_rescues_missing_html(self):
        info = {
            "title": "Rescued Video",
            "uploader": "Channel Name",
            "upload_date": "20261130",
            "duration": 19,
            "description": "From yt-dlp",
            "subtitles": {"en": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?v=jNQXAC9IVRw"}]},
            "automatic_captions": {},
        }
        seen_cmds: list[list[str]] = []

        def fake_run(cmd, **_kwargs):
            seen_cmds.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(info), stderr="")

        def opener(request, timeout):
            return TextResponse("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nDirect VTT line.\n", "text/vtt")

        with patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name == "yt-dlp" else None), \
             patch.object(yt.subprocess, "run", side_effect=fake_run):
            result = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=None, timeout=30.0, opener=opener)

        self.assertEqual(result["title"], "Rescued Video")
        self.assertIn("- Channel: Channel Name", result["markdown"])
        self.assertIn("- Transcript: subtitles (en, manual)", result["markdown"])
        self.assertIn("Direct VTT line.", result["markdown"])
        self.assertIn("--no-cookies", seen_cmds[0])

    def test_fetch_youtube_falls_back_to_ytdlp_write_subs_when_direct_vtt_fails(self):
        info = {
            "title": "Fallback Subs",
            "duration": 20,
            "automatic_captions": {"en-orig": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?broken=1"}]},
        }

        def fake_run(cmd, **kwargs):
            if "--write-auto-subs" in cmd:
                Path(kwargs["cwd"], "jNQXAC9IVRw.en-orig.vtt").write_text(
                    "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nWritten by yt-dlp.\n",
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(info), stderr="")

        def opener(request, timeout):
            raise HTTPError(request.full_url, 404, "not found", {}, io.BytesIO(b""))

        with patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name == "yt-dlp" else None), \
             patch.object(yt.subprocess, "run", side_effect=fake_run):
            result = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Fallback Subs"), timeout=30.0, opener=opener)

        self.assertIn("- Transcript: subtitles (en-orig, auto)", result["markdown"])
        self.assertIn("Written by yt-dlp.", result["markdown"])

    def test_fetch_youtube_whisper_uses_groq_env_key_and_cleans_tempdir(self):
        info = {"title": "No Subs Video", "duration": 19, "subtitles": {}, "automatic_captions": {}}
        seen_requests = []
        created_dirs: list[Path] = []
        orig_tempdir = tempfile.TemporaryDirectory

        class TrackingTempDir(orig_tempdir):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                created_dirs.append(Path(self.name))

        def fake_run(cmd, **_kwargs):
            exe_name = Path(cmd[0]).stem
            if exe_name == "yt-dlp":
                if "--dump-single-json" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(info), stderr="")
                out_template = cmd[cmd.index("-o") + 1]
                Path(out_template.replace("%(ext)s", "m4a")).write_bytes(b"FAKEAUDIO")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if exe_name == "ffmpeg":
                Path(cmd[-1]).write_bytes(b"COMPRESSED")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            raise AssertionError(f"Unexpected command: {cmd}")

        def opener(request, timeout):
            seen_requests.append(request)
            return TextResponse("All right, so here we are in front of the elephants.", "text/plain")

        with patch.dict(os.environ, {"GROQ": "gsk_secret_groq_value"}), \
             patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name in ("yt-dlp", "ffmpeg") else None), \
             patch.object(yt.subprocess, "run", side_effect=fake_run), \
             patch.object(yt.tempfile, "TemporaryDirectory", TrackingTempDir):
            result = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("No Subs Video", length_s="19"), timeout=30.0, opener=opener)

        self.assertIn("- Transcript: whisper/groq", result["markdown"])
        self.assertIn("in front of the elephants", result["markdown"])
        self.assertEqual(seen_requests[0].full_url, yt.GROQ_WHISPER_URL)
        self.assertEqual(seen_requests[0].get_header("Authorization"), "Bearer gsk_secret_groq_value")
        self.assertEqual(seen_requests[0].get_header("User-agent"), yt.HTTP_USER_AGENT)
        self.assertEqual(yt.OPENAI_WHISPER_URL, "https://api.openai.com/v1/audio/transcriptions")
        self.assertIn(b"whisper-large-v3", seen_requests[0].data)
        self.assertTrue(created_dirs and all(not d.exists() for d in created_dirs))

    def test_fetch_youtube_whisper_falls_back_to_openai_and_redacts_secrets(self):
        info = {"title": "Fallback Audio", "duration": 15, "subtitles": {}, "automatic_captions": {}}
        urls: list[str] = []

        def fake_run(cmd, **_kwargs):
            exe_name = Path(cmd[0]).stem
            if exe_name == "yt-dlp" and "--dump-single-json" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(info), stderr="")
            if exe_name == "yt-dlp":
                Path(cmd[cmd.index("-o") + 1].replace("%(ext)s", "m4a")).write_bytes(b"FAKEAUDIO")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            Path(cmd[-1]).write_bytes(b"COMPRESSED")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        def opener_fallback(request, timeout):
            urls.append(request.full_url)
            if "groq.com" in request.full_url:
                raise HTTPError(request.full_url, 429, "rate", {}, io.BytesIO(b"rate limit gsk_secret_123"))
            return TextResponse("OpenAI Whisper transcript.", "text/plain")

        with patch.dict(os.environ, {"GROQ": "gsk_secret_123", "OPENAI_API_KEY": "sk_secret_456"}), \
             patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name in ("yt-dlp", "ffmpeg") else None), \
             patch.object(yt.subprocess, "run", side_effect=fake_run):
            result = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Fallback Audio", length_s="15"), timeout=30.0, opener=opener_fallback)

        self.assertEqual(urls, [yt.GROQ_WHISPER_URL, yt.OPENAI_WHISPER_URL])
        self.assertIn("- Transcript: whisper/openai", result["markdown"])
        self.assertIn("OpenAI Whisper transcript.", result["markdown"])

        def opener_both_fail(request, timeout):
            raise HTTPError(request.full_url, 500, "err", {}, io.BytesIO(b"bad token sk_secret_456"))

        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk_secret_456"}), \
             patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name in ("yt-dlp", "ffmpeg") else None), \
             patch.object(yt.subprocess, "run", side_effect=fake_run):
            fail_result = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Fallback Audio", length_s="15"), timeout=30.0, opener=opener_both_fail)

        self.assertNotIn("sk_secret_456", fail_result["markdown"])
        self.assertIn("[REDACTED]", fail_result["markdown"])

    def test_fetch_youtube_enforces_duration_cap_and_force_extends_cap(self):
        info = {"title": "Long Talk", "duration": 2400, "subtitles": {}, "automatic_captions": {}}
        seen_whisper: list[str] = []

        def fake_run(cmd, **_kwargs):
            exe_name = Path(cmd[0]).stem
            if exe_name == "yt-dlp" and "--dump-single-json" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(info), stderr="")
            if exe_name == "yt-dlp":
                Path(cmd[cmd.index("-o") + 1].replace("%(ext)s", "m4a")).write_bytes(b"FAKEAUDIO")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            Path(cmd[-1]).write_bytes(b"COMPRESSED")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        def opener(request, timeout):
            seen_whisper.append(request.full_url)
            return TextResponse("Forced transcript.", "text/plain")

        with patch.dict(os.environ, {"GROQ": "gsk_test"}), \
             patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name in ("yt-dlp", "ffmpeg") else None), \
             patch.object(yt.subprocess, "run", side_effect=fake_run):
            auto_res = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Long Talk", length_s="2400"), timeout=30.0, transcribe="auto", opener=opener)
            self.assertEqual(seen_whisper, [])
            self.assertIn("exceeds 30 min auto limit", auto_res["markdown"])

            force_res = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Long Talk", length_s="2400"), timeout=30.0, transcribe="force", opener=opener)
            self.assertEqual(seen_whisper, [yt.GROQ_WHISPER_URL])
            self.assertIn("Forced transcript.", force_res["markdown"])

    def test_fetch_youtube_transcribe_off_skips_audio_and_whisper(self):
        info = {"title": "Silent", "duration": 19, "subtitles": {}, "automatic_captions": {}}
        with patch.dict(os.environ, {"GROQ": "gsk_test"}), \
             patch.object(yt.shutil, "which", side_effect=lambda name: f"C:/bin/{name}.exe" if name == "yt-dlp" else None), \
             patch.object(yt.subprocess, "run", return_value=subprocess.CompletedProcess(["yt-dlp"], 0, stdout=json.dumps(info), stderr="")), \
             patch.object(yt, "transcribe_youtube_audio") as transcribe_mock:
            res = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Silent", length_s="19"), timeout=30.0, transcribe="off")
        transcribe_mock.assert_not_called()
        self.assertIn("audio transcription disabled", res["markdown"])

    def test_fetch_youtube_missing_ytdlp_and_probe_error_degrade_to_static_html(self):
        with patch.object(yt.shutil, "which", return_value=None):
            res_missing = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Static Only"), timeout=30.0)
        self.assertEqual(res_missing["title"], "Static Only")
        self.assertIn("yt-dlp is not installed", res_missing["markdown"])

        with patch.object(yt.shutil, "which", side_effect=lambda name: "C:/bin/yt-dlp.exe" if name == "yt-dlp" else None), \
             patch.object(yt.subprocess, "run", return_value=subprocess.CompletedProcess(["yt-dlp"], 1, stdout="", stderr="Sign in to confirm you're not a bot")):
            res_blocked = yt.fetch_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw", html=player_html("Static Fallback"), timeout=30.0)
        self.assertEqual(res_blocked["title"], "Static Fallback")
        self.assertIn("bot verification", res_blocked["markdown"])

    def test_fetch_main_youtube_with_query_filters_transcript(self):
        info = {
            "title": "Pricing Talk",
            "duration": 60,
            "subtitles": {"en": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?v=jNQXAC9IVRw"}]},
        }
        vtt = (
            "WEBVTT\n\n"
            "00:00:00.000 --> 00:00:05.000\nWelcome everyone to the channel intro.\n\n"
            "00:00:05.000 --> 00:00:10.000\n" + ("Filler text. " * 25) + "\n\n"
            "00:00:10.000 --> 00:00:15.000\nOur pricing tier starts at nine euros per month.\n"
        )

        def opener(request, timeout):
            if "timedtext" in request.full_url:
                return TextResponse(vtt, "text/vtt")
            return TextResponse(player_html("Pricing Talk", desc="No match here"), "text/html")

        out = io.StringIO()
        with patch.object(yt.shutil, "which", side_effect=lambda name: "C:/bin/yt-dlp.exe" if name == "yt-dlp" else None), \
             patch.object(yt.subprocess, "run", return_value=subprocess.CompletedProcess(["yt-dlp"], 0, stdout=json.dumps(info), stderr="")), \
             redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = fetch.main(["https://www.youtube.com/watch?v=jNQXAC9IVRw", "--query", "pricing"], opener=opener)

        self.assertEqual(status, 0)
        page = json.loads(out.getvalue())["pages"][0]
        self.assertEqual(page["provider"], "http")
        self.assertIn("nine euros per month", page["markdown"])
        self.assertNotIn("Filler text.", page["markdown"])


if __name__ == "__main__":
    unittest.main()
