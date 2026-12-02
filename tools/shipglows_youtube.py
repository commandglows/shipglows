#!/usr/bin/env python3
"""Zero-cookie YouTube reader: static player metadata, yt-dlp subtitles, and Groq/OpenAI Whisper fallback."""

from __future__ import annotations

import html as html_lib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request
import uuid

from shipglows_http import ProviderError, _open_once, safe_message

YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "music.youtube.com")
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_PLAYER_MARKER = re.compile(r"ytInitialPlayerResponse\s*=\s*")

SUBTITLES_ENV = "SHIPGLOWS_YOUTUBE_SUBTITLES"
TRANSCRIBE_ENV = "SHIPGLOWS_YOUTUBE_TRANSCRIBE"
LANGS_ENV = "SHIPGLOWS_YOUTUBE_LANGS"
GROQ_MODEL_ENV = "SHIPGLOWS_GROQ_WHISPER_MODEL"
OPENAI_MODEL_ENV = "SHIPGLOWS_OPENAI_WHISPER_MODEL"

GROQ_WHISPER_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
OPENAI_WHISPER_URL = "https://api.openai.com/v1/audio/transcriptions"
DEFAULT_GROQ_MODEL = "whisper-large-v3"
DEFAULT_OPENAI_MODEL = "whisper-1"

MAX_SOURCE_BYTES = 256 * 1024 * 1024
SIZE_LIMIT_BYTES = 24 * 1024 * 1024
MAX_SUBTITLE_BYTES = 5 * 1024 * 1024
MAX_API_RESPONSE_BYTES = 4 * 1024 * 1024
CHUNK_SECONDS = 600
MAX_CHUNKS = 12
MAX_AUTO_TRANSCRIBE_SECONDS = 1800
MAX_EXPLICIT_TRANSCRIBE_SECONDS = 7200
SUBTITLE_URL_HOSTS = ("youtube.com", "googlevideo.com", "ytimg.com")
HTTP_USER_AGENT = "Mozilla/5.0 (compatible; ShipGlows-fetch/1.0)"

_VTT_TIME_RE = re.compile(
    r"^(?:\d{2,}:)?\d{2}:\d{2}\.\d{3}[ \t]+-->[ \t]+(?:\d{2,}:)?\d{2}:\d{2}\.\d{3}(?:[ \t]|$)"
)
_TAG_RE = re.compile(r"<[^>]+>")
_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")


def is_youtube_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").rstrip(".").lower()
    return host in YOUTUBE_HOSTS


def extract_video_id(url: str) -> str | None:
    """Return the 11-character video ID for a YouTube watch/short/live/embed URL, else None."""
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in ("http", "https"):
        return None
    host = (parsed.hostname or "").rstrip(".").lower()
    if host not in YOUTUBE_HOSTS:
        return None
    segments = [seg for seg in parsed.path.split("/") if seg]
    if host == "youtu.be":
        candidate = segments[0] if segments else ""
        return candidate if VIDEO_ID_RE.fullmatch(candidate) else None
    if segments == ["watch"] or not segments:
        candidate = (parse_qs(parsed.query).get("v") or [""])[0]
        return candidate if VIDEO_ID_RE.fullmatch(candidate) else None
    if len(segments) >= 2 and segments[0] in ("shorts", "live", "embed", "v"):
        candidate = segments[1]
        return candidate if VIDEO_ID_RE.fullmatch(candidate) else None
    return None


def canonical_video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def format_duration(seconds: int | float | None) -> str:
    if seconds is None:
        return ""
    total = max(0, int(round(seconds)))
    minutes, sec = divmod(total, 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02d}:{sec:02d}"
    return f"{minutes}:{sec:02d}"


def parse_youtube_html(html: str, url: str) -> dict | None:
    """Extract video metadata from ytInitialPlayerResponse embedded in static HTML."""
    match = YOUTUBE_PLAYER_MARKER.search(html)
    if match is None:
        return None
    try:
        player, _ = json.JSONDecoder().raw_decode(html, match.end())
    except ValueError:
        return None
    details = player.get("videoDetails") if isinstance(player, dict) else None
    if not isinstance(details, dict) or not isinstance(details.get("title"), str):
        return None
    microformat = (player.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    raw_seconds = details.get("lengthSeconds")
    duration_seconds = int(raw_seconds) if isinstance(raw_seconds, (int, str)) and str(raw_seconds).isdigit() else None
    author = details.get("author")
    published = microformat.get("publishDate")
    description = details.get("shortDescription")
    return {
        "title": details["title"].strip(),
        "channel": author.strip() if isinstance(author, str) else "",
        "published": published.strip() if isinstance(published, str) else "",
        "duration_seconds": duration_seconds,
        "duration": format_duration(duration_seconds),
        "url": url,
        "description": description.strip() if isinstance(description, str) else "",
    }


def _subprocess_kwargs() -> dict:
    kwargs: dict = {"stdin": subprocess.DEVNULL}
    if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return kwargs


def ytdlp_base_args(binary: str) -> list[str]:
    """Always run yt-dlp cookie-free and single-video only."""
    args = [binary, "--no-warnings", "--no-cookies", "--no-playlist"]
    if os.environ.get("SSL_CERT_FILE") or os.environ.get("SSL_CERT_DIR"):
        args += ["--compat-options", "no-certifi"]
    if shutil.which("deno") is None and shutil.which("node"):
        args += ["--js-runtimes", "node"]
    return args


def _regroup_paragraphs(cues: list[str], target_chars: int = 500) -> str:
    paragraphs: list[str] = []
    current: list[str] = []
    current_len = 0
    for cue in cues:
        current.append(cue)
        current_len += len(cue) + (1 if len(current) > 1 else 0)
        ended_sentence = cue.endswith((".", "!", "?", "…"))
        if (ended_sentence and current_len >= 250) or current_len >= target_chars:
            paragraphs.append(" ".join(current))
            current = []
            current_len = 0
    if current:
        paragraphs.append(" ".join(current))
    return "\n\n".join(paragraphs)


def vtt_to_text(vtt: str) -> str:
    """Turn WebVTT captions into clean paragraphs, collapsing rolling auto-caption repeats."""
    cues: list[str] = []
    in_cue = False
    block_start = True
    skip_block = False
    for line in vtt.splitlines():
        stripped = line.strip()
        if not stripped:
            in_cue, block_start, skip_block = False, True, False
            continue
        if block_start:
            block_start = False
            skip_block = stripped in {"NOTE", "STYLE", "REGION"} or stripped.startswith(("NOTE ", "NOTE\t"))
        if skip_block:
            continue
        if _VTT_TIME_RE.match(stripped):
            in_cue = True
            continue
        if not in_cue:
            continue
        text = " ".join(html_lib.unescape(_TAG_RE.sub("", stripped)).split())
        if not text:
            continue
        if text in cues[-2:]:
            continue
        if cues and text.startswith(cues[-1]):
            cues[-1] = text
        elif cues and cues[-1].startswith(text):
            continue
        else:
            cues.append(text)
    return _regroup_paragraphs(cues)


def _allowed_subtitle_url(url: object) -> str | None:
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        return None
    host = (urlsplit(url).hostname or "").rstrip(".").lower()
    if any(host == domain or host.endswith("." + domain) for domain in SUBTITLE_URL_HOSTS):
        return url
    return None


def _vtt_url_from_formats(formats: object) -> str | None:
    if not isinstance(formats, list):
        return None
    for fmt in formats:
        if isinstance(fmt, dict) and fmt.get("ext") == "vtt":
            allowed = _allowed_subtitle_url(fmt.get("url"))
            if allowed:
                return allowed
    return None


def _find_track_key(tracks: dict, lang_code: str, *, allow_orig: bool) -> str | None:
    wanted = lang_code.strip().lower()
    if not wanted or wanted == "live_chat":
        return None
    by_lower = {k.lower(): k for k in tracks if k.lower() != "live_chat"}
    if wanted in by_lower:
        return by_lower[wanted]
    if allow_orig and f"{wanted}-orig" in by_lower:
        return by_lower[f"{wanted}-orig"]
    for lower, original in by_lower.items():
        if lower.startswith(f"{wanted}-") and (allow_orig or not lower.endswith("-orig")):
            return original
    return None


def choose_subtitle_track(info: dict, preferred_langs: list[str] | None = None) -> tuple[str, bool, str | None] | None:
    """Select the best subtitle track as (lang_code, is_auto, direct_vtt_url)."""
    manual = info.get("subtitles") if isinstance(info.get("subtitles"), dict) else {}
    auto = info.get("automatic_captions") if isinstance(info.get("automatic_captions"), dict) else {}
    manual_clean = {k: v for k, v in manual.items() if k.lower() != "live_chat" and isinstance(v, list) and v}
    auto_clean = {k: v for k, v in auto.items() if k.lower() != "live_chat" and isinstance(v, list) and v}

    if preferred_langs:
        for lang in preferred_langs:
            key = _find_track_key(manual_clean, lang, allow_orig=True)
            if key:
                return key, False, _vtt_url_from_formats(manual_clean[key])
        for lang in preferred_langs:
            by_lower = {k.lower(): k for k in auto_clean}
            orig_key = by_lower.get(f"{lang.lower()}-orig")
            key = orig_key or _find_track_key(auto_clean, lang, allow_orig=True)
            if key:
                return key, True, _vtt_url_from_formats(auto_clean[key])
        return None

    orig_lang = str(info.get("language") or "").strip()
    if orig_lang:
        key = _find_track_key(manual_clean, orig_lang, allow_orig=True)
        if key:
            return key, False, _vtt_url_from_formats(manual_clean[key])
    for lang in ("fr", "en"):
        key = _find_track_key(manual_clean, lang, allow_orig=True)
        if key:
            return key, False, _vtt_url_from_formats(manual_clean[key])
    if manual_clean:
        first_key = next(iter(manual_clean))
        return first_key, False, _vtt_url_from_formats(manual_clean[first_key])

    by_lower_auto = {k.lower(): k for k in auto_clean}
    if orig_lang and f"{orig_lang.lower()}-orig" in by_lower_auto:
        key = by_lower_auto[f"{orig_lang.lower()}-orig"]
        return key, True, _vtt_url_from_formats(auto_clean[key])
    for lang in ("fr-orig", "en-orig"):
        if lang in by_lower_auto:
            key = by_lower_auto[lang]
            return key, True, _vtt_url_from_formats(auto_clean[key])
    for lower, key in by_lower_auto.items():
        if lower.endswith("-orig"):
            return key, True, _vtt_url_from_formats(auto_clean[key])
    if orig_lang:
        key = _find_track_key(auto_clean, orig_lang, allow_orig=False)
        if key:
            return key, True, _vtt_url_from_formats(auto_clean[key])
    for lang in ("fr", "en"):
        key = _find_track_key(auto_clean, lang, allow_orig=False)
        if key:
            return key, True, _vtt_url_from_formats(auto_clean[key])
    return None


def _run_ytdlp(binary: str, args: list[str], *, timeout: float, cwd: str | None = None) -> str:
    cmd = ytdlp_base_args(binary) + args
    try:
        done = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=cwd,
            check=False,
            **_subprocess_kwargs(),
        )
    except subprocess.TimeoutExpired:
        raise ProviderError(f"yt-dlp timed out after {timeout:g}s") from None
    except OSError as error:
        raise ProviderError(f"yt-dlp could not start ({type(error).__name__})") from None

    if done.returncode != 0:
        detail = safe_message(done.stderr or done.stdout or f"exit {done.returncode}", "")
        lowered = detail.lower()
        if any(marker in lowered for marker in ("sign in to confirm", "not a bot")):
            raise ProviderError("YouTube asked for bot verification (yt-dlp --no-cookies)")
        if any(marker in lowered for marker in ("video unavailable", "private video", "has been removed")):
            raise ProviderError(f"YouTube video unavailable: {detail}")
        if "429" in lowered or "too many requests" in lowered:
            raise ProviderError("YouTube rate limited yt-dlp (HTTP 429)")
        raise ProviderError(f"yt-dlp failed: {detail}")
    return done.stdout


def probe_ytdlp_info(video_url: str, binary: str, timeout: float) -> dict:
    raw = _run_ytdlp(binary, ["--dump-single-json", "--skip-download", "--", video_url], timeout=min(max(timeout, 15.0), 60.0))
    lines = [line for line in raw.splitlines() if line.strip()]
    if not lines:
        raise ProviderError("yt-dlp returned empty video metadata")
    try:
        info = json.loads(lines[-1])
    except ValueError:
        raise ProviderError("yt-dlp returned invalid JSON metadata") from None
    if not isinstance(info, dict):
        raise ProviderError("yt-dlp returned unexpected metadata format")
    return info


def _download_vtt_url(vtt_url: str, timeout: float, opener=None) -> str:
    request = Request(vtt_url, headers={"User-Agent": HTTP_USER_AGENT, "Accept": "text/vtt, text/plain, */*"})
    with (opener or _open_once)(request, timeout=min(timeout, 20.0)) as response:
        raw = response.read(MAX_SUBTITLE_BYTES + 1)
    if len(raw) > MAX_SUBTITLE_BYTES:
        raise ProviderError("subtitle file exceeded 5 MiB limit")
    return vtt_to_text(raw.decode("utf-8", "replace"))


def fetch_subtitles(
    video_url: str,
    info: dict,
    binary: str,
    timeout: float,
    preferred_langs: list[str] | None = None,
    opener=None,
) -> tuple[str, str] | None:
    track = choose_subtitle_track(info, preferred_langs=preferred_langs)
    if track is None:
        return None
    lang, is_auto, vtt_url = track
    source_label = f"subtitles ({lang}, {'auto' if is_auto else 'manual'})"
    if vtt_url:
        try:
            text = _download_vtt_url(vtt_url, timeout, opener=opener)
            if text.strip():
                return text, source_label
        except HTTPError as error:
            error.close()
        except (URLError, TimeoutError, OSError, HTTPException, ProviderError):
            pass

    sub_flag = "--write-auto-subs" if is_auto else "--write-subs"
    with tempfile.TemporaryDirectory(prefix="shipglows-yt-subs-") as tmpdir:
        try:
            _run_ytdlp(
                binary,
                [
                    "--skip-download",
                    "--no-simulate",
                    sub_flag,
                    "--sub-langs",
                    lang,
                    "--sub-format",
                    "vtt",
                    "-o",
                    "%(id)s.%(ext)s",
                    "--",
                    video_url,
                ],
                timeout=min(max(timeout, 20.0), 60.0),
                cwd=tmpdir,
            )
        except ProviderError:
            return None
        vtt_files = sorted(Path(tmpdir).glob("*.vtt"))
        if not vtt_files:
            return None
        text = vtt_to_text(vtt_files[0].read_text(encoding="utf-8", errors="replace"))
        return (text, source_label) if text.strip() else None


def _whisper_providers() -> list[tuple[str, str, str, str]]:
    providers: list[tuple[str, str, str, str]] = []
    groq_key = os.environ.get("GROQ_API_KEY", "").strip() or os.environ.get("GROQ", "").strip()
    if groq_key:
        model = os.environ.get(GROQ_MODEL_ENV, "").strip() or DEFAULT_GROQ_MODEL
        providers.append(("groq", GROQ_WHISPER_URL, model, groq_key))
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        model = os.environ.get(OPENAI_MODEL_ENV, "").strip() or DEFAULT_OPENAI_MODEL
        providers.append(("openai", OPENAI_WHISPER_URL, model, openai_key))
    return providers


def _multipart_audio_request(url: str, api_key: str, model: str, chunk_path: Path) -> Request:
    boundary = f"----ShipGlowsBoundary{uuid.uuid4().hex}"
    audio_bytes = chunk_path.read_bytes()
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n{model}\r\n".encode("utf-8"),
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"response_format\"\r\n\r\ntext\r\n".encode("utf-8"),
        (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{chunk_path.name}\"\r\n"
            f"Content-Type: audio/mp4\r\n\r\n"
        ).encode("utf-8"),
        audio_bytes,
        f"\r\n--{boundary}--\r\n".encode("utf-8"),
    ]
    body = b"".join(parts)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Accept": "text/plain, application/json",
        "User-Agent": HTTP_USER_AGENT,
    }
    return Request(url, data=body, headers=headers, method="POST")


def _extract_transcript_text(raw: str) -> str:
    text = raw.strip()
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict) and isinstance(parsed.get("text"), str):
                return parsed["text"].strip()
        except ValueError:
            pass
    return text


def _transcribe_chunk(
    chunk_path: Path,
    providers: list[tuple[str, str, str, str]],
    timeout: float,
    opener=None,
) -> tuple[str, str]:
    errors: list[str] = []
    for name, endpoint, model, api_key in providers:
        request = _multipart_audio_request(endpoint, api_key, model, chunk_path)
        try:
            with (opener or _open_once)(request, timeout=max(timeout, 120.0)) as response:
                raw = response.read(MAX_API_RESPONSE_BYTES + 1)
            if len(raw) > MAX_API_RESPONSE_BYTES:
                raise ProviderError(f"{name} Whisper response exceeded safety limit")
            text = _extract_transcript_text(raw.decode("utf-8", "replace"))
            if not text:
                raise ProviderError(f"{name} Whisper returned empty transcript")
            return text, name
        except HTTPError as error:
            try:
                body = error.read(65536).decode("utf-8", "replace")
            finally:
                error.close()
            errors.append(f"{name} HTTP {error.code}: {safe_message(body, api_key)}")
        except (URLError, TimeoutError, OSError, HTTPException) as error:
            errors.append(f"{name} network error: {safe_message(type(error).__name__, api_key)}")
        except ProviderError as error:
            errors.append(safe_message(error, api_key))
    raise ProviderError("; ".join(errors) if errors else "no Whisper provider attempted")


def _run_ffmpeg(cmd: list[str], timeout: float, *, check: bool = True) -> subprocess.CompletedProcess:
    try:
        done = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            **_subprocess_kwargs(),
        )
    except subprocess.TimeoutExpired:
        raise ProviderError(f"ffmpeg timed out after {timeout:g}s") from None
    except OSError as error:
        raise ProviderError(f"ffmpeg could not start ({type(error).__name__})") from None
    if check and done.returncode != 0:
        raise ProviderError(f"ffmpeg failed: {safe_message(done.stderr or f'exit {done.returncode}', '')}")
    return done


def _probe_audio_duration(ffmpeg: str, path: Path) -> float | None:
    done = _run_ffmpeg([ffmpeg, "-hide_banner", "-i", str(path)], timeout=30.0, check=False)
    match = _DURATION_RE.search(done.stderr or "")
    if not match:
        return None
    return int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))


def transcribe_youtube_audio(
    video_url: str,
    duration_seconds: int | float | None,
    binary: str,
    timeout: float,
    *,
    max_seconds: int,
    opener=None,
) -> tuple[str | None, str]:
    providers = _whisper_providers()
    if not providers:
        return None, "audio transcription skipped (no GROQ or OPENAI_API_KEY configured)"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None, "audio transcription skipped (ffmpeg is not installed)"
    if duration_seconds is not None and duration_seconds > max_seconds:
        return None, (
            f"audio transcription skipped (duration {format_duration(duration_seconds)} "
            f"exceeds {max_seconds // 60} min auto limit; pass --transcribe force)"
        )

    with tempfile.TemporaryDirectory(prefix="shipglows-yt-audio-") as tmpdir:
        work = Path(tmpdir)
        _run_ytdlp(
            binary,
            [
                "-f",
                "bestaudio/best",
                "-x",
                "--audio-format",
                "m4a",
                "--audio-quality",
                "5",
                "--ffmpeg-location",
                str(Path(ffmpeg).parent),
                "--max-filesize",
                str(MAX_SOURCE_BYTES),
                "-o",
                str(work / "source.%(ext)s"),
                "--",
                video_url,
            ],
            timeout=max(timeout, 300.0),
        )
        downloaded = sorted(work.glob("source.*"))
        if not downloaded:
            return None, "audio download produced no file"
        src = downloaded[0]
        if src.stat().st_size > MAX_SOURCE_BYTES:
            return None, "audio source exceeds 256 MiB limit"
        if duration_seconds is None:
            probed = _probe_audio_duration(ffmpeg, src)
            if probed is not None and probed > max_seconds:
                return None, f"audio transcription skipped (duration {format_duration(probed)} exceeds {max_seconds // 60} min limit)"

        compressed = work / "compressed.m4a"
        _run_ffmpeg(
            [
                ffmpeg,
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(src),
                "-t",
                str(max_seconds),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-b:a",
                "32k",
                str(compressed),
            ],
            timeout=300.0,
        )
        if not compressed.is_file() or compressed.stat().st_size == 0:
            return None, "ffmpeg compression produced no audio"
        if compressed.stat().st_size <= SIZE_LIMIT_BYTES:
            chunks = [compressed]
        else:
            pattern = work / "chunk_%03d.m4a"
            _run_ffmpeg(
                [
                    ffmpeg,
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(compressed),
                    "-t",
                    str(max_seconds),
                    "-f",
                    "segment",
                    "-segment_time",
                    str(CHUNK_SECONDS),
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-b:a",
                    "32k",
                    str(pattern),
                ],
                timeout=300.0,
            )
            chunks = sorted(work.glob("chunk_*.m4a"))
            if not chunks or len(chunks) > MAX_CHUNKS:
                return None, f"audio chunking exceeded {MAX_CHUNKS} chunk safety limit"
            if any(chunk.stat().st_size > SIZE_LIMIT_BYTES for chunk in chunks):
                return None, "compressed audio chunk exceeds 24 MiB Whisper API limit"

        pieces: list[str] = []
        used_provider = ""
        for chunk in chunks:
            piece, provider_name = _transcribe_chunk(chunk, providers, timeout, opener=opener)
            if piece:
                pieces.append(piece)
            if not used_provider:
                used_provider = provider_name
        transcript = "\n\n".join(pieces).strip()
        if not transcript:
            return None, "Whisper returned an empty transcript"
        return transcript, f"whisper/{used_provider}"


def _format_upload_date(raw: object) -> str:
    text = str(raw or "").strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    return ""


def _merge_metadata(meta: dict | None, info: dict | None, url: str) -> dict | None:
    if meta is None and not isinstance(info, dict):
        return None
    merged = dict(meta or {
        "title": "",
        "channel": "",
        "published": "",
        "duration_seconds": None,
        "duration": "",
        "url": url,
        "description": "",
    })
    if isinstance(info, dict):
        if not merged["title"] and isinstance(info.get("title"), str):
            merged["title"] = info["title"].strip()
        if not merged["channel"]:
            channel = info.get("uploader") or info.get("channel")
            if isinstance(channel, str):
                merged["channel"] = channel.strip()
        if not merged["published"]:
            merged["published"] = _format_upload_date(info.get("upload_date"))
        if merged["duration_seconds"] is None and isinstance(info.get("duration"), (int, float)):
            merged["duration_seconds"] = int(info["duration"])
            merged["duration"] = format_duration(merged["duration_seconds"])
        if not merged["description"] and isinstance(info.get("description"), str):
            merged["description"] = info["description"].strip()
    return merged if merged.get("title") else None


def render_youtube_markdown(
    meta: dict,
    transcript: str | None = None,
    transcript_source: str | None = None,
    transcript_note: str | None = None,
) -> tuple[str, str]:
    lines = [f"# {meta['title']}", ""]
    facts = [
        ("Channel", meta.get("channel")),
        ("Published", meta.get("published")),
        ("Duration", meta.get("duration")),
        ("URL", meta.get("url")),
        ("Transcript", transcript_source),
    ]
    lines += [f"- {label}: {value}" for label, value in facts if isinstance(value, str) and value]
    if meta.get("description"):
        lines += ["", "## Description", "", meta["description"]]
    if transcript:
        lines += ["", "## Transcript", "", transcript.strip()]
    elif transcript_note:
        lines += ["", "## Transcript", "", f"_{transcript_note}_"]
    return meta["title"], "\n".join(lines) + "\n"


def resolve_transcribe_mode(transcribe: str | None) -> str:
    if transcribe in ("auto", "force", "off"):
        return transcribe
    env_value = os.environ.get(TRANSCRIBE_ENV, "").strip().lower()
    if env_value in ("auto", "force", "off"):
        return env_value
    return "auto"


def _resolve_preferred_langs(lang: str | None) -> list[str] | None:
    raw = lang if lang is not None else os.environ.get(LANGS_ENV, "")
    langs = [item.strip() for item in raw.split(",") if item.strip()]
    return langs or None


def fetch_youtube(
    url: str,
    *,
    html: str | None,
    timeout: float,
    transcribe: str | None = None,
    lang: str | None = None,
    opener=None,
) -> dict | None:
    """Read YouTube metadata, free subtitles (yt-dlp), and optional Whisper transcript."""
    video_id = extract_video_id(url)
    if video_id is None:
        return None

    meta = parse_youtube_html(html, url) if html else None
    if os.environ.get(SUBTITLES_ENV, "").strip().lower() == "off":
        if meta is None:
            return None
        title, markdown = render_youtube_markdown(meta)
        return {"title": title, "markdown": markdown}

    mode = resolve_transcribe_mode(transcribe)
    ytdlp = shutil.which("yt-dlp")
    if not ytdlp:
        if meta is None:
            return None
        title, markdown = render_youtube_markdown(
            meta,
            transcript_note="yt-dlp is not installed (run `uv tool install yt-dlp[default]`) for subtitles/transcription",
        )
        return {"title": title, "markdown": markdown}

    target_url = canonical_video_url(video_id)
    info: dict | None = None
    probe_note: str | None = None
    try:
        info = probe_ytdlp_info(target_url, ytdlp, timeout)
    except ProviderError as error:
        if meta is None:
            raise
        probe_note = str(error)

    merged = _merge_metadata(meta, info, url)
    if merged is None:
        raise ProviderError("YouTube video metadata could not be read")

    if probe_note is not None:
        title, markdown = render_youtube_markdown(merged, transcript_note=probe_note)
        return {"title": title, "markdown": markdown}

    preferred_langs = _resolve_preferred_langs(lang)
    transcript: str | None = None
    transcript_source: str | None = None
    transcript_note: str | None = None

    if mode != "force" and info is not None:
        sub_result = fetch_subtitles(target_url, info, ytdlp, timeout, preferred_langs=preferred_langs, opener=opener)
        if sub_result is not None:
            transcript, transcript_source = sub_result

    if transcript is None:
        if mode == "off":
            transcript_note = "no subtitles available (audio transcription disabled)"
        else:
            max_seconds = MAX_EXPLICIT_TRANSCRIBE_SECONDS if mode == "force" else MAX_AUTO_TRANSCRIBE_SECONDS
            try:
                audio_text, audio_detail = transcribe_youtube_audio(
                    target_url,
                    merged.get("duration_seconds"),
                    ytdlp,
                    timeout,
                    max_seconds=max_seconds,
                    opener=opener,
                )
            except ProviderError as error:
                transcript_note = f"no subtitles available; audio transcription failed ({error})"
            else:
                if audio_text:
                    transcript = audio_text
                    transcript_source = audio_detail
                else:
                    transcript_note = f"no subtitles available; {audio_detail}"

    title, markdown = render_youtube_markdown(
        merged,
        transcript=transcript,
        transcript_source=transcript_source,
        transcript_note=transcript_note,
    )
    return {"title": title, "markdown": markdown}
