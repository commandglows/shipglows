from __future__ import annotations

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from unittest.mock import patch

import tools.shipglows_fetch as fetch  # noqa: E402  (adds tools/ to sys.path)
import shipglows_html  # noqa: E402
import shipglows_http  # noqa: E402


class FakeResponse:
    def __init__(self, value):
        self.body = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size=-1):
        return self.body[:size]


def attempt(page, provider):
    """The page's attempt record for one provider (positions shift as tiers are added)."""
    return next(item for item in page["attempts"] if item["provider"] == provider)


def crawl_result(url, markdown, fit=None, status=200, success=True):
    return {"results": [{"url": url, "success": success, "status_code": status, "error_message": "blocked",
                         "metadata": {"title": "Local"},
                         "markdown": {"raw_markdown": markdown, "fit_markdown": markdown if fit is None else fit}}]}


class FetchFallbackTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {fetch.HINTS_ENV: "off", "DEEPSEEK_API_KEY": "", "CRAWL4AI_API_TOKEN": "c4-token", "FIRECRAWL_API_KEY": "fc-key",
                                      "PARALLEL_API_KEY": "", fetch.HTTP_ENV: "off", fetch.BROWSER_ENV: "off"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(fetch.TIMEOUT_ENV, None)
        sleeper = patch.object(shipglows_http, "_sleep")
        sleeper.start()
        self.addCleanup(sleeper.stop)

    def run_fetch(self, argv, crawl4ai):
        calls = []

        def opener(request, timeout):
            calls.append(request)
            if "firecrawl" in request.full_url:
                return FakeResponse({"success": True, "data": {"markdown": "# FC", "metadata": {"title": "T"}}})
            if isinstance(crawl4ai, BaseException):
                raise crawl4ai
            return FakeResponse(crawl4ai)

        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = fetch.main(argv, opener=opener)
        return status, json.loads(out.getvalue()), calls

    def test_crawl4ai_serves_first_with_token(self):
        status, output, calls = self.run_fetch(["https://example.com/"], crawl_result("https://example.com/", "# Local"))
        self.assertEqual(status, 0)
        self.assertEqual(output["pages"][0]["provider"], "crawl4ai")
        self.assertEqual(output["pages"][0]["title"], "Local")
        self.assertEqual(calls[0].get_header("Authorization"), "Bearer c4-token")
        params = json.loads(calls[0].data)["crawler_config"]["params"]
        self.assertEqual(params["markdown_generator"]["params"]["content_filter"]["type"], "PruningContentFilter")

    def test_query_uses_bm25_and_empty_fit_keeps_whole_page(self):
        result = crawl_result("https://example.com/", "whole page", fit="")
        _, output, calls = self.run_fetch(["https://example.com/", "--query", "pricing"], result)
        content_filter = json.loads(calls[0].data)["crawler_config"]["params"]["markdown_generator"]["params"]["content_filter"]
        self.assertEqual(content_filter, {"type": "BM25ContentFilter", "params": {"user_query": "pricing"}})
        self.assertEqual(output["pages"][0]["markdown"], "whole page")

    def test_blocked_or_http_error_page_falls_back(self):
        result = crawl_result("https://example.com/", "Just a moment", status=403, success=False)
        _, output, _ = self.run_fetch(["https://example.com/"], result)
        self.assertEqual(output["pages"][0]["provider"], "firecrawl")
        self.assertIn("HTTP 403", next(a for a in output["pages"][0]["attempts"] if a["provider"] == "crawl4ai")["reason"])

    def test_urls_share_one_crawl4ai_call(self):
        result = {"results": [*crawl_result("https://b.example/", "B")["results"],
                              *crawl_result("https://a.example/", "A")["results"]]}
        _, output, calls = self.run_fetch(["https://a.example/", "https://b.example/"], result)
        self.assertEqual([page["markdown"] for page in output["pages"]], ["A", "B"])
        self.assertEqual(len(calls), 1)

    def test_stopped_stack_falls_back_after_one_attempt(self):
        status, output, calls = self.run_fetch(["https://example.com/"], ConnectionRefusedError("refused"))
        self.assertEqual(status, 0)
        self.assertEqual(output["pages"][0]["provider"], "firecrawl")
        self.assertEqual(sum("firecrawl" not in call.full_url for call in calls), 1)

    def test_empty_page_falls_back(self):
        _, output, _ = self.run_fetch(["https://example.com/"], crawl_result("https://example.com/", "  "))
        self.assertEqual(output["pages"][0]["provider"], "firecrawl")

    def test_no_paid_flag_stops_before_paid_providers(self):
        result = crawl_result("https://example.com/", "Just a moment", status=403, success=False)
        status, output, calls = self.run_fetch(["https://example.com/", "--no-paid"], result)
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        self.assertFalse(any("firecrawl" in call.full_url for call in calls))
        for provider in fetch.PAID_PROVIDERS:
            self.assertEqual(attempt(output["pages"][0], provider)["reason"], fetch.PAID_SKIP_REASON)

    def test_paid_env_off_stops_before_paid_providers(self):
        result = crawl_result("https://example.com/", "Just a moment", status=403, success=False)
        with patch.dict(os.environ, {fetch.PAID_ENV: "off"}):
            status, output, calls = self.run_fetch(["https://example.com/"], result)
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        self.assertFalse(any("firecrawl" in call.full_url for call in calls))
        self.assertEqual(attempt(output["pages"][0], "firecrawl")["status"], "skipped")

    def test_max_chars_truncates(self):
        _, output, _ = self.run_fetch(["https://example.com/", "--max-chars", "3"], crawl_result("https://example.com/", "abcdef"))
        self.assertEqual(output["pages"][0]["markdown"], "abc")
        self.assertTrue(output["pages"][0]["truncated"])

    def test_firecrawl_rate_limit_moves_on_without_retry_in_auto_mode(self):
        from urllib.error import HTTPError
        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            if "firecrawl" in request.full_url:
                raise HTTPError(request.full_url, 429, "rate", {}, io.BytesIO(b"{}"))
            raise ConnectionRefusedError("refused")

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            status = fetch.main(["https://example.com/"], opener=opener)
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        self.assertEqual(sum("firecrawl" in url for url in calls), 1)

    def test_every_provider_failing_exits_3(self):
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": ""}):
            status, output, _ = self.run_fetch(["https://example.com/"], ConnectionRefusedError("refused"))
        self.assertEqual(status, fetch.EXIT_ALL_FAILED)
        self.assertIsNone(output["pages"][0]["provider"])


ARTICLE = "<p>" + "Notes app pricing starts at nine euros per month for teams. " * 12 + "</p>"
STATIC_PAGE = f"""<html><head><title>Notes</title><script>x()</script></head><body>
<nav><a href="/menu">Menu</a></nav><main><h1>Pricing</h1>{ARTICLE}<p><a href="/plans">Plans</a></p></main>
<footer>Legal</footer></body></html>"""
SHELL_PAGE = "<html><head>" + "<script src='a.js'></script>" * 5 + "</head><body><div id='root'></div></body></html>"


class HtmlResponse:
    def __init__(self, html, content_type="text/html; charset=utf-8"):
        self.body = html.encode("utf-8")
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size=-1):
        return self.body[:size]


class HttpFirstTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "CRAWL4AI_API_TOKEN": "c4-token", "FIRECRAWL_API_KEY": "", "PARALLEL_API_KEY": "",
                                      fetch.BROWSER_ENV: "off"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(fetch.HTTP_ENV, None)
        os.environ.pop(fetch.TIMEOUT_ENV, None)

    def run_fetch(self, argv, page):
        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            if request.full_url.endswith("/crawl"):
                return FakeResponse(crawl_result("https://app.example/", "# Rendered by the browser"))
            return page

        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = fetch.main(argv, opener=opener)
        return status, json.loads(out.getvalue()), calls

    def test_static_page_skips_the_browser(self):
        status, output, calls = self.run_fetch(["https://app.example/"], HtmlResponse(STATIC_PAGE))
        page = output["pages"][0]
        self.assertEqual((status, page["provider"], page["title"]), (0, "http", "Notes"))
        self.assertIn("# Pricing", page["markdown"])
        self.assertIn("[Plans](https://app.example/plans)", page["markdown"])
        self.assertNotIn("Menu", page["markdown"])
        self.assertFalse(any(url.endswith("/crawl") for url in calls))

    def test_javascript_shell_goes_to_the_browser(self):
        _, output, calls = self.run_fetch(["https://app.example/"], HtmlResponse(SHELL_PAGE))
        page = output["pages"][0]
        self.assertEqual(page["provider"], "crawl4ai")
        self.assertIn("JavaScript shell", attempt(page, "http")["reason"])
        self.assertTrue(calls[-1].endswith("/crawl"))

    def test_non_html_answer_goes_to_the_browser(self):
        _, output, _ = self.run_fetch(["https://app.example/"], HtmlResponse("%PDF", "application/pdf"))
        self.assertEqual(attempt(output["pages"][0], "http")["status"], "skipped")
        self.assertEqual(output["pages"][0]["provider"], "crawl4ai")


class AgentBrowserTierTests(unittest.TestCase):
    """agent-browser sits between plain HTTP and Crawl4AI; it is skipped when the CLI is absent."""

    def setUp(self):
        env = patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "CRAWL4AI_API_TOKEN": "c4-token", "FIRECRAWL_API_KEY": "",
                                      "PARALLEL_API_KEY": "", fetch.HTTP_ENV: "off"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(fetch.BROWSER_ENV, None)
        os.environ.pop(fetch.TIMEOUT_ENV, None)
        self.commands = []

    def run_fetch(self, argv, binary="agent-browser.exe", content="Rendered by agent-browser", fail=None):
        def runner(bin_path, session, command, timeout):
            self.commands.append((session, command))
            if fail and command[0] == fail:
                raise fetch.ProviderError("agent-browser failed: boom")
            return {"title": "Rendered"} if command[0] == "open" else {"content": content} if command[0] == "read" else {}

        def opener(request, timeout):
            return FakeResponse(crawl_result("https://app.example/", "# Crawl4AI"))

        out = io.StringIO()
        with patch.object(fetch.shutil, "which", return_value=binary), patch.object(fetch, "agent_browser_run", runner),                 redirect_stdout(out), redirect_stderr(io.StringIO()):
            status = fetch.main(argv, opener=opener)
        return status, json.loads(out.getvalue())

    def test_renders_before_crawl4ai_and_closes_the_session(self):
        status, output = self.run_fetch(["https://app.example/"])
        page = output["pages"][0]
        self.assertEqual((status, page["provider"], page["title"]), (0, "agent-browser", "Rendered"))
        self.assertEqual([command[0] for _, command in self.commands], ["open", "read", "close"])
        self.assertEqual(len({session for session, _ in self.commands}), 1)

    def test_missing_cli_is_skipped_for_crawl4ai(self):
        _, output = self.run_fetch(["https://app.example/"], binary=None)
        page = output["pages"][0]
        self.assertEqual(page["provider"], "crawl4ai")
        self.assertEqual(attempt(page, "agent-browser")["status"], "skipped")
        self.assertIn("not installed", attempt(page, "agent-browser")["reason"])

    def test_browser_failure_still_closes_and_falls_back(self):
        _, output = self.run_fetch(["https://app.example/"], fail="read")
        page = output["pages"][0]
        self.assertEqual(page["provider"], "crawl4ai")
        self.assertEqual(self.commands[-1][1][0], "close")

    def test_empty_render_falls_back(self):
        _, output = self.run_fetch(["https://app.example/"], content="  ")
        self.assertEqual(output["pages"][0]["provider"], "crawl4ai")

    def test_static_page_never_starts_the_browser(self):
        def opener(request, timeout):
            return HtmlResponse(STATIC_PAGE)
        with patch.object(fetch, "agent_browser_run") as run, redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            os.environ.pop(fetch.HTTP_ENV, None)
            fetch.main(["https://app.example/"], opener=opener)
        run.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["pages"][0]["provider"], "http")

    def test_query_filters_rendered_text(self):
        content = "# Intro\n\nWelcome.\n\n## Tarifs\n\nLe prix demarre a 9 euros.\n\n## Contact\n\nEcrivez-nous."
        _, output = self.run_fetch(["https://app.example/", "--query", "prix"], content=content)
        markdown = output["pages"][0]["markdown"]
        self.assertIn("Tarifs", markdown)
        self.assertNotIn("Ecrivez-nous", markdown)

    def test_kernel_without_api_key_is_skipped_for_crawl4ai(self):
        with patch.dict(os.environ, {"SHIPGLOWS_BROWSE_PROVIDER": "kernel", "KERNEL_API_KEY": ""}), \
                patch.object(fetch, "agent_browser_run") as run:
            def opener(request, timeout):
                return FakeResponse(crawl_result("https://app.example/", "# Crawl4AI"))

            out = io.StringIO()
            with patch.object(fetch.shutil, "which", return_value="agent-browser.exe"), \
                    redirect_stdout(out), redirect_stderr(io.StringIO()):
                status = fetch.main(["https://app.example/"], opener=opener)
        run.assert_not_called()
        page = json.loads(out.getvalue())["pages"][0]
        self.assertEqual((status, page["provider"]), (0, "crawl4ai"))
        self.assertEqual(attempt(page, "agent-browser")["status"], "skipped")
        self.assertIn("KERNEL_API_KEY", attempt(page, "agent-browser")["reason"])

    def test_no_paid_skips_kernel_cloud_browser_for_crawl4ai(self):
        with patch.dict(os.environ, {"SHIPGLOWS_BROWSE_PROVIDER": "kernel", "KERNEL_API_KEY": "k-secret"}), \
                patch.object(fetch, "agent_browser_run") as run:
            def opener(request, timeout):
                return FakeResponse(crawl_result("https://app.example/", "# Crawl4AI"))

            out = io.StringIO()
            with patch.object(fetch.shutil, "which", return_value="agent-browser.exe"), \
                    redirect_stdout(out), redirect_stderr(io.StringIO()):
                status = fetch.main(["https://app.example/", "--no-paid"], opener=opener)
        run.assert_not_called()
        page = json.loads(out.getvalue())["pages"][0]
        self.assertEqual((status, page["provider"]), (0, "crawl4ai"))
        self.assertEqual(attempt(page, "agent-browser"), {
            "provider": "agent-browser",
            "status": "skipped",
            "reason": fetch.PAID_SKIP_REASON,
        })

    def test_agent_browser_env_sets_kernel_defaults_and_strips_profile(self):
        with patch.dict(
            os.environ,
            {
                "SHIPGLOWS_BROWSE_PROVIDER": "kernel",
                "KERNEL_API_KEY": "k-secret",
                "KERNEL_PROFILE_NAME": "personal-profile",
                "KERNEL_PROFILE_SAVE_CHANGES": "true",
            },
            clear=False,
        ):
            os.environ.pop("KERNEL_TIMEOUT_SECONDS", None)
            env = fetch.agent_browser_env(45.0)
            self.assertEqual(env["AGENT_BROWSER_PROVIDER"], "kernel")
            self.assertEqual(env["KERNEL_TIMEOUT_SECONDS"], "75")
            self.assertNotIn("KERNEL_PROFILE_NAME", env)
            self.assertNotIn("KERNEL_PROFILE_SAVE_CHANGES", env)

            env_short = fetch.agent_browser_env(10.0)
            self.assertEqual(env_short["KERNEL_TIMEOUT_SECONDS"], "60")

        with patch.dict(
            os.environ,
            {
                "SHIPGLOWS_BROWSE_PROVIDER": "kernel",
                "KERNEL_API_KEY": "k-secret",
                "KERNEL_TIMEOUT_SECONDS": "180",
            },
            clear=False,
        ):
            self.assertEqual(fetch.agent_browser_env(45.0)["KERNEL_TIMEOUT_SECONDS"], "180")

    def test_agent_browser_run_redacts_kernel_key_from_errors(self):
        fake_completed = type("Completed", (), {"stdout": b"not json", "stderr": b"bad key k-super-secret", "returncode": 1})()
        with patch.dict(os.environ, {"SHIPGLOWS_BROWSE_PROVIDER": "kernel", "KERNEL_API_KEY": "k-super-secret"}), \
                patch.object(fetch.subprocess, "run", return_value=fake_completed):
            with self.assertRaises(fetch.ProviderError) as ctx:
                fetch.agent_browser_run("agent-browser", "sess", ["open", "https://app.example/"], 15.0)
        self.assertNotIn("k-super-secret", str(ctx.exception))
        self.assertIn("[REDACTED]", str(ctx.exception))


class HtmlConversionTests(unittest.TestCase):
    def test_short_static_page_is_not_a_shell(self):
        # The real example.com body: genuine short HTML above the 50-character floor.
        html = ("<html><body><h1>Example Domain</h1><p>This domain is for use in illustrative examples "
                "in documents. You may use this domain in literature without prior coordination.</p></body></html>")
        _, markdown = shipglows_html.html_to_markdown(html, "https://example.com/")
        self.assertFalse(shipglows_html.looks_like_js_shell(html, markdown))

    def test_query_keeps_matching_blocks_with_their_heading(self):
        markdown = "# Intro\n\nWelcome.\n\n## Tarifs\n\nLe prix démarre à 9 €.\n\n## Équipe\n\nNous sommes dix."
        self.assertEqual(shipglows_html.filter_by_query(markdown, "prix"), "## Tarifs\n\nLe prix démarre à 9 €.")


class RedirectSecurityTests(unittest.TestCase):
    def test_safe_public_redirect_handler_blocks_private_targets_and_strips_sensitive_headers(self):
        from urllib.error import URLError
        from urllib.request import Request

        handler = fetch._SafePublicRedirectHandler()
        req = Request(
            "https://public.example/start",
            headers={
                "Authorization": "Bearer secret-tok",
                "Cookie": "sid=abc",
                "Proxy-Authorization": "Basic xyz",
                "User-Agent": "ShipGlows-fetch/1.0",
            },
        )
        for bad_target in (
            "http://127.0.0.1/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost./secret",
            "file:///etc/passwd",
        ):
            with self.subTest(target=bad_target):
                with self.assertRaises(URLError):
                    handler.redirect_request(req, None, 302, "Found", {}, bad_target)

        redirected = handler.redirect_request(req, None, 302, "Found", {}, "https://other.example/next")
        self.assertIsNotNone(redirected)
        for header_name in ("Authorization", "Cookie", "Proxy-authorization"):
            self.assertFalse(redirected.has_header(header_name), header_name)


if __name__ == "__main__":
    unittest.main()
