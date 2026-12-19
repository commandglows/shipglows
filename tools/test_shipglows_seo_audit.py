#!/usr/bin/env python3
"""Offline & local-server tests for tools/shipglows_seo_audit.py and MCP contract."""

from __future__ import annotations

from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract.envelope import validate_envelope  # noqa: E402
from cli.contract.redaction import REDACTED  # noqa: E402
from cli.contract.runner import invoke_operation  # noqa: E402
from cli.contract.schema_catalog import format_schema  # noqa: E402
import tools.shipglows_seo_audit as seo_audit  # noqa: E402


class _FixtureHandler(BaseHTTPRequestHandler):
    """Serve deterministic SEO/AEO HTTP fixtures for offline tests."""

    base_url_fn = None

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _send(self, code: int, body: str, *, ctype: str = "text/html; charset=utf-8", extra_headers: dict[str, str] | None = None) -> None:
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        base = f"http://127.0.0.1:{self.server.server_port}"
        ua = self.headers.get("User-Agent", "")
        path = self.path.split("?", 1)[0]

        if path == "/robots.txt":
            self._send(
                200,
                (
                    "User-agent: Applebot-Extended\n"
                    "Disallow: /\n\n"
                    "User-agent: GPTBot\n"
                    "Disallow: /\n\n"
                    "User-agent: OAI-SearchBot\n"
                    "Allow: /\n"
                    "Disallow: /private/\n\n"
                    f"Sitemap: {base}/sitemap_index.xml\n"
                ),
                ctype="text/plain; charset=utf-8",
            )
            return

        if path == "/llms.txt":
            self._send(
                200,
                f"# Fixture Site\n\n> Summary.\n\n- [SSR Guide]({base}/ssr)\n- [SPA App]({base}/spa)\n",
                ctype="text/plain; charset=utf-8",
            )
            return

        if path == "/llms-full.txt":
            self._send(404, "Not found", ctype="text/plain; charset=utf-8")
            return

        if path == "/sitemap_index.xml":
            self._send(
                200,
                (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    f"  <sitemap><loc>{base}/sitemap-main.xml</loc><lastmod>2026-12-01</lastmod></sitemap>\n"
                    "</sitemapindex>\n"
                ),
                ctype="application/xml; charset=utf-8",
            )
            return

        if path == "/sitemap-main.xml":
            self._send(
                200,
                (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    f"  <url><loc>{base}/ssr</loc><lastmod>2026-12-01</lastmod></url>\n"
                    f"  <url><loc>{base}/old-redirect</loc><lastmod>bad-date</lastmod></url>\n"
                    f"  <url><loc>{base}/missing-404</loc><lastmod>2026-12-02</lastmod></url>\n"
                    f"  <url><loc>{base}/noindex-page</loc><lastmod>2026-12-03</lastmod></url>\n"
                    f"  <url><loc>{base}/dup-a</loc></url>\n"
                    f"  <url><loc>{base}/dup-b</loc></url>\n"
                    "</urlset>\n"
                ),
                ctype="application/xml; charset=utf-8",
            )
            return

        if path == "/ssr" or path == "/":
            article_ld = json.dumps({
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "Article",
                        "headline": "Complete Guide to Deterministic AEO Audits",
                        "author": {"@type": "Person", "name": "Diane"},
                        "datePublished": "2026-12-01",
                    },
                    {
                        "@type": "FAQPage",
                        "mainEntity": [
                            {"@type": "Question", "name": "How does it score?", "acceptedAnswer": {"@type": "Answer", "text": "Deterministically."}}
                        ],
                    },
                    {
                        "@type": "Product",
                        "name": "ShipGlows Core",
                    },
                ],
            })
            words = " ".join(["deterministic"] * 320)
            html = f"""<!doctype html>
<html lang="en">
<head>
  <title>Deterministic Technical SEO and AEO Guide</title>
  <meta name="description" content="Learn how deterministic technical SEO and answer engine audits prove indexability without paid SaaS lock-in.">
  <meta name="author" content="Diane">
  <link rel="canonical" href="{base}{path}">
  <link rel="alternate" hreflang="en" href="{base}{path}">
  <link rel="alternate" hreflang="x-default" href="{base}{path}">
  <meta property="og:title" content="Deterministic SEO Guide">
  <meta property="og:description" content="Og desc">
  <meta property="og:image" content="{base}/og.png">
  <meta property="og:url" content="{base}{path}">
  <meta name="twitter:card" content="summary_large_image">
  <script type="application/ld+json">{article_ld}</script>
</head>
<body>
  <main>
    <h1>Deterministic Technical SEO and AEO Guide</h1>
    <p>Deterministic technical SEO checks compare raw HTML against rendered browser output so teams can verify AI crawler readiness.</p>
    <h2>What does AEO verify?</h2>
    <ul><li>Robots policy</li><li>Structured data</li></ul>
    <table><tr><th>Check</th><th>Status</th></tr><tr><td>Canonical</td><td>Pass</td></tr></table>
    <p>{words}</p>
    <img src="/hero.png" alt="Hero diagram">
    <img src="/missing-alt.png">
    <a href="{base}/spa">Internal link</a>
    <a href="https://example.org" rel="nofollow">External link</a>
  </main>
</body>
</html>"""
            self._send(
                200,
                html,
                extra_headers={"Link": f'<{base}{path}>; rel="canonical"'},
            )
            return

        if path == "/spa":
            html = """<!doctype html>
<html>
<head><title>SPA App</title></head>
<body>
  <div id="root"></div>
  <script src="/a.js"></script><script src="/b.js"></script><script src="/c.js"></script>
</body>
</html>"""
            self._send(200, html)
            return

        if path == "/waf-blocked":
            if "OAI-SearchBot" in ua:
                self._send(
                    403,
                    "<html><title>Attention Required! | Cloudflare</title><body>Verify you are human</body></html>",
                    extra_headers={"CF-Ray": "fake-ray-123", "CF-Mitigated": "challenge"},
                )
            else:
                self._send(200, "<html><head><title>Open to Humans</title></head><body><h1>Open to Humans</h1><p>" + ("word " * 120) + "</p></body></html>")
            return

        if path == "/forbidden":
            self._send(403, "<html><head><title>Forbidden</title></head><body>Forbidden</body></html>")
            return

        if path == "/old-redirect":
            self._send(301, "", extra_headers={"Location": f"{base}/ssr"})
            return

        if path == "/noindex-page":
            self._send(
                200,
                '<html><head><title>Noindex Page</title><meta name="robots" content="noindex"></head><body><h1>Hidden</h1></body></html>',
            )
            return

        if path in ("/dup-a", "/dup-b"):
            self._send(
                200,
                '<html><head><title>Shared Duplicate Title For Testing</title><meta name="description" content="Shared duplicate meta description with enough characters for validation."></head><body><h1>Page</h1></body></html>',
            )
            return

        if path == "/redirect-to-local":
            self._send(302, "", extra_headers={"Location": "http://127.0.0.1:1/private"})
            return

        self._send(404, "<html><head><title>Not Found</title></head><body>404</body></html>")


class _FakeResponse:
    def __init__(self, code: int, body: str, headers: dict[str, str] | None = None) -> None:
        self.status = code
        self._raw = body.encode("utf-8")
        self.headers = _SimpleHeaders(headers or {"Content-Type": "text/html"})

    def read(self, n: int = -1) -> bytes:
        return self._raw[:n] if n >= 0 else self._raw

    def getcode(self) -> int:
        return self.status

    def close(self) -> None:
        return

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _SimpleHeaders(dict):
    def get(self, key, default=None):
        for k, v in self.items():
            if k.lower() == key.lower():
                return v
        return default

    def get_all(self, key):
        return [v for k, v in self.items() if k.lower() == key.lower()]


class SeoAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _FixtureHandler)
        cls.port = cls.server.server_port
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_ssrf_blocks_local_private_and_dns_rebinding_unless_allowed(self) -> None:
        for bad_url in (
            "http://127.0.0.1/test",
            "http://localhost:8080/test",
            "http://10.0.0.5/internal",
            "http://[::1]/loopback",
            "https://user:pass@example.com/auth",
            "ftp://example.com/file",
        ):
            with self.assertRaises(seo_audit.AuditCliError) as ctx:
                seo_audit.validate_target_url(bad_url, allow_local=False, check_dns=False)
            self.assertIn(ctx.exception.code, ("REFUSED", "INVALID_PARAM"), bad_url)

        fake_dns = lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.50", port))]
        with self.assertRaises(seo_audit.AuditCliError) as dns_ctx:
            seo_audit.validate_target_url("https://rebind.example.com/", allow_local=False, resolver=fake_dns)
        self.assertEqual(dns_ctx.exception.code, "REFUSED")

        def redirect_to_loopback_opener(req, timeout=10.0):
            return _FakeResponse(302, "", {"Location": "http://127.0.0.1:9999/secret"})

        with self.assertRaises(seo_audit.AuditCliError) as redir_ctx:
            seo_audit.http_fetch(
                "https://public.example.com/start",
                allow_local=False,
                opener=redirect_to_loopback_opener,
            )
        self.assertEqual(redir_ctx.exception.code, "REFUSED")

        self.assertTrue(seo_audit.validate_target_url("http://127.0.0.1:4321/ssr", allow_local=True).startswith("http://127.0.0.1:4321"))

    def test_ssr_page_audit_checks_all_seo_and_aeo_signals(self) -> None:
        res1 = seo_audit.audit_page(f"{self.base_url}/ssr", browser_mode="off", allow_local=True)
        res2 = seo_audit.audit_page(f"{self.base_url}/ssr", browser_mode="off", allow_local=True)

        # Determinism & JSON safety
        self.assertEqual(res1["score"], res2["score"])
        self.assertEqual(res1["issues"], res2["issues"])
        dumped = json.dumps(res1, allow_nan=False)
        self.assertNotIn(REDACTED, dumped)

        tech = res1["technical_seo"]
        self.assertEqual(tech["title"]["verdict"], "ok")
        self.assertGreater(tech["title"]["estimated_px"], 100)
        self.assertEqual(tech["meta_description"]["verdict"], "ok")
        self.assertEqual(tech["headings"]["h1_count"], 1)
        self.assertEqual(tech["headings"]["question_heading_count"], 1)
        self.assertEqual(tech["canonical"]["status"], "self_referencing")
        self.assertEqual(len(tech["canonical"]["http_link_canonicals"]), 1)
        self.assertTrue(tech["hreflang"]["has_self_reference"])
        self.assertTrue(tech["hreflang"]["has_x_default"])
        self.assertEqual(tech["images"]["missing_alt_count"], 1)
        self.assertEqual(tech["links"]["internal_count"], 1)
        self.assertEqual(tech["links"]["external_count"], 1)
        self.assertEqual(tech["links"]["nofollow_count"], 1)

        sd = tech["structured_data"]
        self.assertIn("Article", sd["types_detected"])
        self.assertIn("FAQPage", sd["types_detected"])
        self.assertIn("Product", sd["types_detected"])
        self.assertTrue(sd["schema_org_valid"])
        self.assertTrue(any("Product: missing required property" in err for err in sd["rich_results_errors"]))

        gov = res1["ai_crawler_governance"]
        training = {row["bot"]: row for row in gov["tiers"]["training"]}
        search = {row["bot"]: row for row in gov["tiers"]["search_retrieval"]}
        self.assertFalse(training["Applebot-Extended"]["allowed"])
        self.assertNotIn("Applebot-Extended", search)
        self.assertFalse(training["GPTBot"]["allowed"])
        self.assertTrue(search["OAI-SearchBot"]["allowed"])
        self.assertTrue(gov["llms_txt"]["present"])
        self.assertTrue(gov["llms_txt"]["has_h1"])
        self.assertEqual(gov["llms_txt"]["link_count"], 2)

    def test_spa_js_vs_html_comparison_and_js_only_jsonld(self) -> None:
        fake_browser = lambda url, timeout: {
            "ok": True,
            "finalUrl": url,
            "statusCode": 200,
            "visibleTextLength": 1400,
            "wordCount": 220,
            "h1Texts": ["Rendered App Heading"],
            "jsonLdRaw": [json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": []})],
        }
        res = seo_audit.audit_page(
            f"{self.base_url}/spa",
            browser_mode="auto",
            allow_local=True,
            browser_runner=fake_browser,
        )
        avh = res["ai_vs_human"]
        self.assertTrue(avh["looks_like_js_shell"])
        self.assertTrue(avh["browser_comparison_verified"])
        self.assertEqual(avh["hidden_from_ai_verdict"], "severe")
        self.assertEqual(avh["js_only_jsonld_types"], ["FAQPage"])
        self.assertTrue(any(i["code"] == "content_hidden_from_ai" for i in res["issues"]))

    def test_waf_ai_bot_403_and_target_403_stay_exit_zero_not_auth_required(self) -> None:
        waf_res = seo_audit.audit_page(f"{self.base_url}/waf-blocked", browser_mode="off", allow_local=True)
        gov = waf_res["ai_crawler_governance"]
        self.assertTrue(gov["ai_bot_probe"]["blocked"])
        self.assertTrue(gov["ai_bot_probe"]["mismatch_vs_standard_http"])
        self.assertTrue(gov["waf_conflict_detected"])
        self.assertTrue(any(i["code"] == "ai_bot_http_blocked" and i["severity"] == "critical" for i in waf_res["issues"]))

        # Target page returning HTTP 403 must still succeed cleanly in envelope mode (ok=True, rc=0).
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools/shipglows_seo_audit.py"), "--envelope", "page", "--browser", "off", "--allow-local", "--", f"{self.base_url}/forbidden"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = json.loads(proc.stdout)
        self.assertEqual(validate_envelope(parsed), [])
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["command"], "web.seo_audit_page")
        self.assertEqual(parsed["data"]["http"]["status_code"], 403)
        self.assertTrue(any(i["code"] == "http_error_status" for i in parsed["data"]["issues"]))

    def test_d3_missing_playwright_degrades_gracefully_under_auto_and_fails_under_on(self) -> None:
        with patch.object(seo_audit, "discover_node_playwright_runtime", side_effect=seo_audit.AuditCliError("DEPENDENCY_MISSING", "Playwright absent")):
            auto_res = seo_audit.audit_page(f"{self.base_url}/ssr", browser_mode="auto", allow_local=True)
            self.assertEqual(auto_res["ai_vs_human"]["browser_status"], "unavailable")
            self.assertFalse(auto_res["score"]["browser_comparison_verified"])
            self.assertEqual(auto_res["score"]["coverage_pct"], 80)

            with self.assertRaises(seo_audit.AuditCliError) as on_ctx:
                seo_audit.audit_page(f"{self.base_url}/ssr", browser_mode="on", allow_local=True)
            self.assertEqual(on_ctx.exception.code, "DEPENDENCY_MISSING")

            # Verify --envelope wrapper reports DEPENDENCY_MISSING on --browser on.
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with patch("sys.stdout", out_buf), patch("sys.stderr", err_buf):
                rc = seo_audit.main(["--envelope", "page", "--browser", "on", "--allow-local", "--", f"{self.base_url}/ssr"])
            self.assertEqual(rc, 1)
            env = json.loads(out_buf.getvalue())
            self.assertEqual(validate_envelope(env), [])
            self.assertFalse(env["ok"])
            self.assertEqual(env["error"]["code"], "DEPENDENCY_MISSING")

    def test_site_sweep_sitemap_index_and_max_urls_cap(self) -> None:
        res = seo_audit.audit_site(f"{self.base_url}/", max_urls=6, browser_mode="off", allow_local=True)
        sm = res["sitemap_validation"]
        self.assertTrue(sm["found"])
        self.assertTrue(sm["xml_valid"])
        self.assertEqual(sm["sitemaps_checked"], 2)
        self.assertEqual(sm["total_urls_discovered"], 6)
        self.assertEqual(sm["lastmod_invalid_count"], 1)

        counts = res["counts"]
        self.assertEqual(counts["audited_pages"], 6)
        self.assertEqual(counts["redirects"], 1)
        self.assertEqual(counts["broken_4xx_5xx"], 1)
        self.assertEqual(counts["noindex_pages"], 1)
        self.assertEqual(counts["duplicate_title_groups"], 1)
        self.assertEqual(counts["duplicate_description_groups"], 1)

        capped = seo_audit.audit_site(f"{self.base_url}/", max_urls=4, browser_mode="off", allow_local=True)
        self.assertEqual(capped["counts"]["audited_pages"], 4)

        with self.assertRaises(seo_audit.AuditCliError) as cap_ctx:
            seo_audit.audit_site(f"{self.base_url}/", max_urls=101, allow_local=True)
        self.assertEqual(cap_ctx.exception.code, "INVALID_PARAM")

    def test_mcp_schema_and_contract_runner_wiring(self) -> None:
        mcp_tools = {tool["name"]: tool for tool in format_schema("mcp-tools")}
        for name in ("shipglows_seo_audit_page", "shipglows_seo_audit_site", "shipglows_seo_audit_authority"):
            self.assertIn(name, mcp_tools)
            self.assertTrue(mcp_tools[name]["annotations"]["readOnlyHint"])
            self.assertTrue(mcp_tools[name]["annotations"]["idempotentHint"])
            self.assertTrue(mcp_tools[name]["annotations"]["openWorldHint"])

        auth_env, auth_rc = invoke_operation(
            "web.seo_audit_authority",
            {"mode": "lookup", "domains": []},
            timeout=15.0,
        )
        self.assertEqual(auth_rc, 1)
        self.assertEqual(validate_envelope(auth_env), [])
        self.assertEqual(auth_env["error"]["code"], "INVALID_PARAM")

        # SSRF refusal via runner without allow_local
        refused_env, refused_rc = invoke_operation("web.seo_audit_page", {"url": "http://127.0.0.1/blocked"}, timeout=15.0)
        self.assertEqual(refused_rc, 1)
        self.assertEqual(validate_envelope(refused_env), [])
        self.assertEqual(refused_env["error"]["code"], "REFUSED")

        # Valid local page audit via runner
        page_env, page_rc = invoke_operation(
            "web.seo_audit_page",
            {"url": f"{self.base_url}/ssr", "allow_local": True, "browser": "off"},
            timeout=20.0,
        )
        self.assertEqual(page_rc, 0, page_env)
        self.assertEqual(validate_envelope(page_env), [])
        self.assertTrue(page_env["ok"])
        self.assertEqual(page_env["command"], "web.seo_audit_page")

        # Valid local site audit via runner
        site_env, site_rc = invoke_operation(
            "web.seo_audit_site",
            {"url": f"{self.base_url}/", "allow_local": True, "max_urls": 4},
            timeout=25.0,
        )
        self.assertEqual(site_rc, 0, site_env)
        self.assertEqual(validate_envelope(site_env), [])
        self.assertTrue(site_env["ok"])
        self.assertEqual(site_env["data"]["counts"]["audited_pages"], 4)

    def test_perf_and_portfolio_radar_offline_and_contract(self) -> None:
        mcp_tools = {tool["name"]: tool for tool in format_schema("mcp-tools")}
        for name in ("shipglows_seo_audit_perf", "shipglows_seo_audit_portfolio"):
            self.assertIn(name, mcp_tools)
            self.assertTrue(mcp_tools[name]["annotations"]["readOnlyHint"])
            self.assertTrue(mcp_tools[name]["annotations"]["idempotentHint"])
            self.assertTrue(mcp_tools[name]["annotations"]["openWorldHint"])

        def fake_perf_runner(url: str, *, device: str, runs: int, throttle: bool, timeout: float):
            if url.endswith("/bad-perf"):
                sample_runs = [
                    {
                        "finalUrl": url,
                        "statusCode": 200,
                        "ttfbMs": 950,
                        "fcpMs": 2200,
                        "lcpMs": 4350,
                        "lcpElement": "img",
                        "lcpUrl": f"{self.base_url}/hero.png",
                        "cls": 0.29,
                        "tbtMs": 680,
                        "domContentLoadedMs": 2500,
                        "loadMs": 4600,
                        "totalBytes": 1_100_000,
                        "documentBytes": 42_000,
                        "jsBytes": 560_000,
                        "cssBytes": 95_000,
                        "imageBytes": 620_000,
                        "fontBytes": 30_000,
                        "otherBytes": 0,
                        "requestCount": 18,
                        "thirdPartyRequestCount": 5,
                        "thirdPartyHosts": ["fonts.googleapis.com", "youtube.com", "clerk.dev", "sentry.io"],
                        "failedSubresources": [{"url": f"{self.base_url}/missing.webp", "status": 404, "type": "Image"}],
                    }
                    for _ in range(runs)
                ]
                return {"ok": True, "mode": "perf", "device": device, "throttled": throttle, "runs": sample_runs}

            # Vary numbers across 3 runs to verify median aggregation
            lcp_series = [1200, 1450, 3100][:runs]
            tbt_series = [40, 80, 300][:runs]
            return {
                "ok": True,
                "mode": "perf",
                "device": device,
                "throttled": throttle,
                "runs": [
                    {
                        "finalUrl": url,
                        "statusCode": 200,
                        "ttfbMs": 120,
                        "fcpMs": 700,
                        "lcpMs": lcp_series[idx],
                        "lcpElement": "img",
                        "lcpUrl": f"{self.base_url}/hero.webp",
                        "cls": 0.01,
                        "tbtMs": tbt_series[idx],
                        "domContentLoadedMs": 800,
                        "loadMs": 1500,
                        "totalBytes": 210_000,
                        "documentBytes": 25_000,
                        "jsBytes": 65_000,
                        "cssBytes": 18_000,
                        "imageBytes": 90_000,
                        "fontBytes": 12_000,
                        "otherBytes": 0,
                        "requestCount": 6,
                        "thirdPartyRequestCount": 0,
                        "thirdPartyHosts": [],
                        "failedSubresources": [],
                    }
                    for idx in range(len(lcp_series))
                ],
            }

        # SSRF refusal for perf
        with self.assertRaises(seo_audit.AuditCliError) as ssrf_ctx:
            seo_audit.audit_perf("http://127.0.0.1/ssr", allow_local=False, perf_runner=fake_perf_runner)
        self.assertEqual(ssrf_ctx.exception.code, "REFUSED")

        good_perf = seo_audit.audit_perf(
            f"{self.base_url}/ssr",
            runs=3,
            allow_local=True,
            perf_runner=fake_perf_runner,
        )
        self.assertEqual(good_perf["medians"]["lcp_ms"], 1450)
        self.assertEqual(good_perf["medians"]["tbt_ms"], 80)
        self.assertEqual(good_perf["ratings"]["lcp"], "good")
        self.assertEqual(good_perf["score"]["grade"], "excellent")

        # Envelope dispatch for perf
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with patch("sys.stdout", out_buf), patch("sys.stderr", err_buf):
            rc = seo_audit.main(
                ["--envelope", "perf", "--allow-local", "--runs", "1", "--", f"{self.base_url}/bad-perf"],
                perf_runner=fake_perf_runner,
            )
        self.assertEqual(rc, 0, err_buf.getvalue())
        perf_env = json.loads(out_buf.getvalue())
        self.assertEqual(validate_envelope(perf_env), [])
        self.assertEqual(perf_env["command"], "web.seo_audit_perf")
        self.assertEqual(perf_env["data"]["score"]["grade"], "poor")
        codes = {i["code"] for i in perf_env["data"]["issues"]}
        self.assertTrue({"lcp_poor", "cls_poor", "tbt_poor", "js_budget_exceeded", "css_budget_exceeded"}.issubset(codes))

        # Portfolio sweep orders worst-first & survives individual errors
        def mixed_runner(url: str, *, device: str, runs: int, throttle: bool, timeout: float):
            if url.endswith("/down"):
                raise seo_audit.AuditCliError("NETWORK_ERROR", "Connection refused")
            return fake_perf_runner(url, device=device, runs=runs, throttle=throttle, timeout=timeout)

        port = seo_audit.audit_portfolio(
            [f"{self.base_url}/ssr", f"{self.base_url}/bad-perf", f"{self.base_url}/down"],
            runs=1,
            include_seo=True,
            allow_local=True,
            perf_runner=mixed_runner,
        )
        self.assertEqual(port["summary"]["total_sites"], 3)
        self.assertEqual(port["summary"]["error_sites"], 1)
        self.assertEqual(port["summary"]["ok_sites"], 2)
        self.assertEqual(port["ranked_sites"][0]["url"], f"{self.base_url}/down")
        self.assertEqual(port["ranked_sites"][1]["url"], f"{self.base_url}/bad-perf")
        self.assertEqual(port["ranked_sites"][2]["url"], f"{self.base_url}/ssr")

        # SSRF refusal via MCP contract runner
        perf_refused, perf_rc = invoke_operation("web.seo_audit_perf", {"url": "http://127.0.0.1/blocked"}, timeout=15.0)
        self.assertEqual(perf_rc, 1)
        self.assertEqual(validate_envelope(perf_refused), [])
        self.assertEqual(perf_refused["error"]["code"], "REFUSED")

        port_refused, port_rc = invoke_operation("web.seo_audit_portfolio", {"urls": ["http://127.0.0.1/blocked"]}, timeout=15.0)
        self.assertEqual(port_rc, 0)
        self.assertEqual(validate_envelope(port_refused), [])
        self.assertEqual(port_refused["data"]["summary"]["error_sites"], 1)

    def test_audit_history_persistence_for_page_perf_and_portfolio(self) -> None:
        def fake_perf_runner(url: str, *, device: str, runs: int, throttle: bool, timeout: float):
            return {
                "ok": True,
                "mode": "perf",
                "device": device,
                "throttled": throttle,
                "runs": [
                    {
                        "finalUrl": url,
                        "statusCode": 200,
                        "ttfbMs": 140,
                        "fcpMs": 620,
                        "lcpMs": 1320,
                        "lcpElement": "img",
                        "lcpUrl": f"{self.base_url}/hero.webp",
                        "cls": 0.012,
                        "tbtMs": 95,
                        "domContentLoadedMs": 740,
                        "loadMs": 1450,
                        "totalBytes": 180_000,
                        "documentBytes": 20_000,
                        "jsBytes": 62_000,
                        "cssBytes": 16_000,
                        "imageBytes": 72_000,
                        "fontBytes": 10_000,
                        "otherBytes": 0,
                        "requestCount": 7,
                        "thirdPartyRequestCount": 0,
                        "thirdPartyHosts": [],
                        "failedSubresources": [],
                    }
                    for _ in range(runs)
                ],
            }

        with tempfile.TemporaryDirectory() as tmp_dir:
            hist_path = Path(tmp_dir) / "nested" / "audit-metrics.v1.jsonl"
            env_patch = {"SHIPGLOWS_AUDIT_HISTORY_PATH": str(hist_path)}

            with patch.dict(os.environ, env_patch):
                # 1. --allow-local skips recording by default.
                out_buf = io.StringIO()
                err_buf = io.StringIO()
                with patch("sys.stdout", out_buf), patch("sys.stderr", err_buf):
                    rc = seo_audit._legacy_main(
                        ["perf", "--allow-local", "--runs", "1", f"{self.base_url}/ssr"],
                        perf_runner=fake_perf_runner,
                    )
                self.assertEqual(rc, 0, err_buf.getvalue())
                self.assertFalse(hist_path.exists())
                json.loads(out_buf.getvalue())

                # 2. --allow-local --record-history records perf with project tags.
                out_buf = io.StringIO()
                with patch("sys.stdout", out_buf), patch("sys.stderr", io.StringIO()):
                    rc = seo_audit._legacy_main(
                        [
                            "perf",
                            "--allow-local",
                            "--record-history",
                            "--project-id",
                            "prj_demo",
                            "--project-name",
                            "demo",
                            "--runs",
                            "1",
                            f"{self.base_url}/ssr",
                        ],
                        perf_runner=fake_perf_runner,
                    )
                self.assertEqual(rc, 0)
                parsed_perf = json.loads(out_buf.getvalue())
                self.assertEqual(parsed_perf["mode"], "perf")

                # 3. page --allow-local --record-history records SEO snapshot.
                out_buf = io.StringIO()
                with patch("sys.stdout", out_buf), patch("sys.stderr", io.StringIO()):
                    rc = seo_audit._legacy_main(
                        [
                            "page",
                            "--allow-local",
                            "--record-history",
                            "--browser",
                            "off",
                            f"{self.base_url}/ssr",
                        ],
                    )
                self.assertEqual(rc, 0)
                parsed_page = json.loads(out_buf.getvalue())
                self.assertEqual(parsed_page["mode"], "page")

                # 4. portfolio --allow-local --record-history records each site.
                out_buf = io.StringIO()
                with patch("sys.stdout", out_buf), patch("sys.stderr", io.StringIO()):
                    rc = seo_audit._legacy_main(
                        [
                            "portfolio",
                            "--allow-local",
                            "--record-history",
                            "--runs",
                            "1",
                            f"{self.base_url}/ssr",
                            f"{self.base_url}/spa",
                        ],
                        perf_runner=fake_perf_runner,
                    )
                self.assertEqual(rc, 0)
                parsed_port = json.loads(out_buf.getvalue())
                self.assertEqual(parsed_port["mode"], "portfolio")

                # 5. --no-record-history suppresses recording even with --record-history.
                lines_before = hist_path.read_text(encoding="utf-8").splitlines()
                out_buf = io.StringIO()
                with patch("sys.stdout", out_buf), patch("sys.stderr", io.StringIO()):
                    rc = seo_audit._legacy_main(
                        [
                            "perf",
                            "--allow-local",
                            "--record-history",
                            "--no-record-history",
                            "--runs",
                            "1",
                            f"{self.base_url}/ssr",
                        ],
                        perf_runner=fake_perf_runner,
                    )
                self.assertEqual(rc, 0)
                lines_after = hist_path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(lines_after), len(lines_before))

            rows = [json.loads(line) for line in hist_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 4)
            for row in rows:
                self.assertEqual(row["schemaVersion"], "shipglows.audit-metric-snapshot.v1")
                self.assertEqual(row["source"], "shipglows-seo-audit")
                self.assertTrue(row["observedAt"].endswith("Z"))
                self.assertEqual(row["host"], "127.0.0.1")
            self.assertEqual(rows[0]["mode"], "perf")
            self.assertEqual(rows[0]["projectId"], "prj_demo")
            self.assertEqual(rows[0]["projectName"], "demo")
            self.assertEqual(rows[0]["lcpMs"], 1320)
            self.assertEqual(rows[0]["tbtMs"], 95)
            self.assertEqual(rows[1]["mode"], "page")
            self.assertIsNotNone(rows[1]["seoScore"])
            self.assertEqual(rows[2]["mode"], "portfolio")
            self.assertEqual(rows[3]["mode"], "portfolio")
            self.assertIsNotNone(rows[2]["perfScore"])
            self.assertIsNotNone(rows[2]["seoScore"])


if __name__ == "__main__":
    unittest.main()
