#!/usr/bin/env python3
"""Offline tests for tools/shipglows_openpagerank.py and `shipglows-seo-audit authority`."""

from __future__ import annotations

from email.message import Message
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract.envelope import validate_envelope  # noqa: E402
import tools.shipglows_seo_audit as seo_audit  # noqa: E402
import shipglows_http  # noqa: E402
import shipglows_openpagerank as opr  # noqa: E402


class _FakeHttpResponse:
    def __init__(self, body: dict | bytes, headers: dict[str, str] | None = None) -> None:
        self._raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        msg = Message()
        for k, v in (headers or {}).items():
            msg[k] = str(v)
        self.headers = msg

    def __enter__(self) -> "_FakeHttpResponse":
        return self

    def __exit__(self, *_args) -> bool:
        return False

    def read(self, size: int = -1) -> bytes:
        return self._raw if size < 0 else self._raw[:size]


def _make_http_error(url: str, code: int, body: dict | str, headers: dict[str, str] | None = None) -> HTTPError:
    msg = Message()
    for k, v in (headers or {}).items():
        msg[k] = str(v)
    raw = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
    return HTTPError(url, code, f"HTTP {code}", msg, io.BytesIO(raw))


def _sample_history(values: list[tuple[str, float]]) -> list[dict]:
    return [{"date": dt, "open_page_rank": val, "estimated": False} for dt, val in values]


class OpenPageRankUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.prev_key = os.environ.get(opr.API_KEY_ENV)
        self.prev_cache = os.environ.get(opr.CACHE_PATH_ENV)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.cache_path = Path(self.tmpdir.name) / "opr-cache.json"
        os.environ[opr.CACHE_PATH_ENV] = str(self.cache_path)

    def tearDown(self) -> None:
        if self.prev_key is None:
            os.environ.pop(opr.API_KEY_ENV, None)
        else:
            os.environ[opr.API_KEY_ENV] = self.prev_key
        if self.prev_cache is None:
            os.environ.pop(opr.CACHE_PATH_ENV, None)
        else:
            os.environ[opr.CACHE_PATH_ENV] = self.prev_cache
        self.tmpdir.cleanup()

    def test_normalization_and_validation(self) -> None:
        self.assertEqual(opr.normalize_authority_target("WWW.Example.COM."), "example.com")
        self.assertEqual(opr.normalize_authority_target("https://www.claiire.fr/guide?a=1"), "claiire.fr")
        self.assertEqual(opr.normalize_authority_target("https://blog.example.com/posts"), "blog.example.com")
        self.assertEqual(opr.normalize_authority_target("sub.github.io"), "sub.github.io")

        deduped = opr.normalize_authority_targets([
            "https://www.example.com/a",
            "example.com",
            "blog.example.com",
            "http://blog.example.com/x",
        ])
        self.assertEqual(deduped, ["example.com", "blog.example.com"])

        for bad in (
            "",
            "   ",
            "localhost",
            "127.0.0.1",
            "https://192.168.1.1/test",
            "[::1]",
            "2001:db8::1",
            "example.com:8080",
            "https://user:pass@example.com",
            "ftp://example.com",
            "mailto:user@example.com",
            "bad host.com",
            "123.456",
            "-bad.example.com",
        ):
            with self.assertRaises(opr.OpenPageRankError, msg=f"expected INVALID_PARAM for {bad!r}") as ctx:
                opr.normalize_authority_target(bad)
            self.assertEqual(ctx.exception.code, "INVALID_PARAM")
            self.assertEqual(ctx.exception.exit_code, 2)

        too_many = [f"d{i}.example.com" for i in range(501)]
        with self.assertRaises(opr.OpenPageRankError) as many_ctx:
            opr.normalize_authority_targets(too_many)
        self.assertEqual(many_ctx.exception.code, "INVALID_PARAM")

    def test_batch_chunking_subdomains_quota_and_qualification_trends(self) -> None:
        os.environ[opr.API_KEY_ENV] = "opr_live_" + "testkey_" + "1234567890"
        calls: list[tuple[str, str, dict | None]] = []

        def fake_opener(request, timeout=15.0):
            url = request.full_url
            method = request.get_method()
            body = json.loads(request.data.decode("utf-8")) if request.data else None
            calls.append((method, url, body))
            if url == opr.OPR_HEALTH_URL:
                return _FakeHttpResponse({"status": "ok", "as_of": "2026-11-01", "redis": "ok"})
            if url == opr.OPR_BULK_URL:
                domains = body["domains"]
                results = []
                for idx, dom in enumerate(domains):
                    if dom == "rising.example.com":
                        results.append({
                            "domain": "example.com",
                            "found": True,
                            "open_page_rank": 6.4,
                            "rank": 12000,
                            "referring_domains": 1500,
                            "hosts": [{
                                "host": "rising.example.com",
                                "found": True,
                                "open_page_rank": 6.2,
                                "rank": 25000,
                                "referring_hosts": 420,
                                "history": _sample_history([
                                    ("2025-11-01", 5.2),
                                    ("2026-05-01", 5.8),
                                    ("2026-11-01", 6.2),
                                ]),
                            }],
                        })
                    elif dom == "falling.org":
                        results.append({
                            "domain": "falling.org",
                            "found": True,
                            "open_page_rank": 4.1,
                            "rank": 90000,
                            "referring_domains": 210,
                            "history": _sample_history([
                                ("2025-11-01", 4.8),
                                ("2026-11-01", 4.1),
                            ]),
                        })
                    elif dom == "stable.net":
                        results.append({
                            "domain": "stable.net",
                            "found": True,
                            "open_page_rank": 2.1,
                            "rank": 500000,
                            "referring_domains": 22,
                            "history": _sample_history([
                                ("2025-11-01", 2.0),
                                ("2026-11-01", 2.1),
                            ]),
                        })
                    elif dom == "spamrisk.biz":
                        results.append({
                            "domain": "spamrisk.biz",
                            "found": True,
                            "open_page_rank": 0.8,
                            "rank": 4000000,
                            "referring_domains": 2,
                            "history": [],
                        })
                    elif dom == "missing.io":
                        results.append({
                            "domain": "missing.io",
                            "found": False,
                            "open_page_rank": None,
                            "rank": None,
                            "referring_domains": None,
                        })
                    else:
                        results.append({
                            "domain": dom,
                            "found": True,
                            "open_page_rank": 3.5 + (idx % 3),
                            "rank": 1000 + idx,
                            "referring_domains": 50 + idx,
                            "history": _sample_history([("2025-11-01", 3.5), ("2026-11-01", 3.5)]),
                        })
                return _FakeHttpResponse(
                    {"as_of": "2026-11-01", "count": len(results), "results": results, "invalid": []},
                    headers={
                        "X-Domains-Limit": "30000",
                        "X-Domains-Remaining": "29895",
                        "X-RateLimit-Limit": "60",
                        "X-RateLimit-Remaining": "58",
                    },
                )
            raise AssertionError(f"Unexpected URL: {url}")

        targets = [
            "rising.example.com",
            "falling.org",
            "stable.net",
            "spamrisk.biz",
            "missing.io",
        ] + [f"bulk{i}.example.org" for i in range(100)]  # 105 unique targets -> 2 POST batches

        res = opr.lookup_authority(targets, cache_path=self.cache_path, opener=fake_opener, now_fn=lambda: 1000.0)
        bulk_calls = [c for c in calls if c[1] == opr.OPR_BULK_URL]
        self.assertEqual(len(bulk_calls), 2)
        self.assertEqual(len(bulk_calls[0][2]["domains"]), 100)
        self.assertEqual(len(bulk_calls[1][2]["domains"]), 5)

        self.assertEqual(res["requested_count"], 105)
        self.assertEqual(res["upstream_requests"], 2)
        self.assertEqual(res["cache_hits"], 0)
        self.assertEqual(res["as_of"], "2026-11-01")
        self.assertEqual(res["quota"]["domains_remaining"], 29895)
        self.assertEqual(res["quota"]["rate_limit"], 60)

        by_target = {r["target"]: r for r in res["results"]}
        self.assertEqual(by_target["rising.example.com"]["target_type"], "subdomain")
        self.assertEqual(by_target["rising.example.com"]["qualification"], {
            "tier": "high",
            "trend_12m": 1.0,
            "trend_direction": "rising",
            "caveats": [],
        })
        self.assertEqual(by_target["falling.org"]["qualification"]["tier"], "medium")
        self.assertEqual(by_target["falling.org"]["qualification"]["trend_direction"], "falling")
        self.assertEqual(by_target["falling.org"]["qualification"]["trend_12m"], -0.7)
        self.assertEqual(by_target["stable.net"]["qualification"]["tier"], "low")
        self.assertEqual(by_target["stable.net"]["qualification"]["trend_direction"], "stable")
        self.assertEqual(by_target["spamrisk.biz"]["qualification"]["tier"], "minimal_or_spam_risk")
        self.assertIn("low_score_check_new_site_or_link_spam", by_target["spamrisk.biz"]["qualification"]["caveats"])
        self.assertEqual(by_target["missing.io"]["qualification"]["tier"], "not_found")
        self.assertIn("not_in_common_crawl_graph", by_target["missing.io"]["qualification"]["caveats"])

        # Secrets must never land in the local cache.
        cache_text = self.cache_path.read_text(encoding="utf-8")
        self.assertNotIn("opr_live_", cache_text)

    def test_monthly_cache_hit_history_upgrade_invalidation_and_cache_modes(self) -> None:
        os.environ[opr.API_KEY_ENV] = "opr_live_" + "testkey_" + "1234567890"
        current_release = {"as_of": "2026-11-01"}
        calls: list[str] = []

        def fake_opener(request, timeout=15.0):
            url = request.full_url
            calls.append(url)
            if url == opr.OPR_HEALTH_URL:
                return _FakeHttpResponse({"status": "ok", "as_of": current_release["as_of"], "redis": "ok"})
            body = json.loads(request.data.decode("utf-8"))
            rows = []
            for dom in body["domains"]:
                row = {
                    "domain": dom,
                    "found": True,
                    "open_page_rank": 5.5,
                    "rank": 4200,
                    "referring_domains": 800,
                }
                if body.get("include_history"):
                    row["history"] = _sample_history([("2025-11-01", 5.0), ("2026-11-01", 5.5)])
                rows.append(row)
            return _FakeHttpResponse({"as_of": current_release["as_of"], "count": len(rows), "results": rows, "invalid": []})

        # 1. Fetch without history -> cached with has_history=False
        res1 = opr.lookup_authority(
            ["claiire.fr"],
            include_history=False,
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1000.0,
        )
        self.assertEqual(res1["upstream_requests"], 1)
        self.assertNotIn("history", res1["results"][0])

        # 2. Request with include_history=True -> must refetch because cached entry lacks history
        calls.clear()
        res2 = opr.lookup_authority(
            ["claiire.fr"],
            include_history=True,
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1100.0,
        )
        self.assertEqual(res2["upstream_requests"], 1)
        self.assertIn("history", res2["results"][0])

        # 3. Subsequent hit WITHOUT API key and within health TTL -> 0 upstream calls!
        os.environ.pop(opr.API_KEY_ENV, None)
        calls.clear()
        res3 = opr.lookup_authority(
            ["https://www.claiire.fr/about"],
            include_history=False,
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1200.0,
        )
        self.assertEqual(calls, [])
        self.assertEqual(res3["cache_hits"], 1)
        self.assertEqual(res3["upstream_requests"], 0)
        self.assertTrue(res3["results"][0]["cached"])
        self.assertNotIn("history", res3["results"][0])

        # Cached entry must still retain history for subsequent include_history=True reads!
        res3b = opr.lookup_authority(
            ["claiire.fr"],
            include_history=True,
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1300.0,
        )
        self.assertEqual(calls, [])
        self.assertIn("history", res3b["results"][0])

        # 4. --cache-only works offline with both cached and uncached domains
        res_co = opr.lookup_authority(
            ["claiire.fr", "notcached.fr"],
            cache_only=True,
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1400.0,
        )
        self.assertEqual(calls, [])
        self.assertEqual([r["target"] for r in res_co["results"]], ["claiire.fr"])
        self.assertEqual(res_co["uncached"], ["notcached.fr"])

        # 5. --no-cache forces upstream call
        os.environ[opr.API_KEY_ENV] = "opr_live_" + "testkey_" + "1234567890"
        calls.clear()
        res_nc = opr.lookup_authority(
            ["claiire.fr"],
            use_cache=False,
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1500.0,
        )
        self.assertEqual(calls, [opr.OPR_BULK_URL])
        self.assertEqual(res_nc["upstream_requests"], 1)
        self.assertFalse(res_nc["results"][0]["cached"])

        # 6. Monthly release bumps after TTL -> cache invalidated automatically via /v1/health
        current_release["as_of"] = "2026-12-01"
        calls.clear()
        res_new_month = opr.lookup_authority(
            ["claiire.fr"],
            cache_path=self.cache_path,
            opener=fake_opener,
            now_fn=lambda: 1500.0 + opr.HEALTH_TTL_SECONDS + 10.0,
        )
        self.assertEqual(calls, [opr.OPR_HEALTH_URL, opr.OPR_BULK_URL])
        self.assertEqual(res_new_month["as_of"], "2026-12-01")
        self.assertEqual(res_new_month["upstream_requests"], 1)

    def test_error_mappings_and_single_attempt_no_retry_on_4xx(self) -> None:
        # Missing key -> AUTH_REQUIRED
        os.environ.pop(opr.API_KEY_ENV, None)
        with self.assertRaises(opr.OpenPageRankError) as missing_ctx:
            opr.lookup_authority(["example.com"], use_cache=False, cache_path=self.cache_path)
        self.assertEqual(missing_ctx.exception.code, "AUTH_REQUIRED")

        secret = "opr_live_" + "fixture_" + "1234567890"
        os.environ[opr.API_KEY_ENV] = secret

        cases = [
            (401, {"error": {"type": "authentication_error", "message": f"Bad key {secret}"}}, "AUTH_REQUIRED"),
            (403, {"error": {"type": "address_error", "message": "IP mismatch"}}, "PERMISSION_DENIED"),
            (429, {"error": {"type": "quota_error", "message": "Monthly limit reached"}}, "BUDGET_EXCEEDED"),
            (429, {"error": {"type": "rate_limit_error", "message": "Too fast"}}, "RATE_LIMITED"),
        ]
        for status, payload, expected_code in cases:
            attempts = []

            def err_opener(request, timeout=15.0):
                attempts.append(request.full_url)
                raise _make_http_error(request.full_url, status, payload)

            with self.assertRaises(opr.OpenPageRankError) as ctx:
                opr.lookup_authority(["example.com"], use_cache=False, cache_path=self.cache_path, opener=err_opener)
            self.assertEqual(len(attempts), 1, f"HTTP {status} must not retry")
            self.assertEqual(ctx.exception.code, expected_code)
            self.assertNotIn(secret, ctx.exception.message)
            if expected_code == "PERMISSION_DENIED":
                self.assertTrue(any("IPv4" in act for act in ctx.exception.operator_actions))

        # 503 retries up to MAX_ATTEMPTS then raises UNAVAILABLE
        attempts_503 = []

        def opener_503(request, timeout=15.0):
            attempts_503.append(request.full_url)
            raise _make_http_error(request.full_url, 503, {"error": {"type": "unavailable", "message": "Maint"}})

        with patch.object(shipglows_http, "_sleep", return_value=None):
            with self.assertRaises(opr.OpenPageRankError) as ctx_503:
                opr.lookup_authority(["example.com"], use_cache=False, cache_path=self.cache_path, opener=opener_503)
        self.assertEqual(len(attempts_503), shipglows_http.MAX_ATTEMPTS)
        self.assertEqual(ctx_503.exception.code, "UNAVAILABLE")

    def test_cli_health_usage_lookup_and_secret_redaction_envelopes(self) -> None:
        secret = "opr_live_" + "fixture_" + "1234567890"

        def run_cli(argv: list[str], opener) -> tuple[int, dict, str]:
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with patch("sys.stdout", out_buf), patch("sys.stderr", err_buf):
                rc = seo_audit.main(argv, opener=opener)
            return rc, json.loads(out_buf.getvalue()), err_buf.getvalue()

        # 1. --health works without API key
        os.environ.pop(opr.API_KEY_ENV, None)

        def health_opener(request, timeout=15.0):
            return _FakeHttpResponse({"status": "ok", "as_of": "2026-11-01", "redis": "ok"})

        rc, env, err = run_cli(["--envelope", "authority", "--health"], health_opener)
        self.assertEqual(rc, 0, err)
        self.assertEqual(validate_envelope(env), [])
        self.assertTrue(env["ok"])
        self.assertEqual(env["command"], "web.seo_audit_authority")
        self.assertEqual(env["data"]["action"], "health")
        self.assertEqual(env["data"]["as_of"], "2026-11-01")

        # 2. --usage requires API key and checks quota
        os.environ[opr.API_KEY_ENV] = secret

        def usage_opener(request, timeout=15.0):
            self.assertEqual(request.headers.get("Authorization"), f"Bearer {secret}")
            return _FakeHttpResponse({
                "tier": "free",
                "monthly_domain_limit": 30000,
                "domains_used": 100,
                "domains_remaining": 29900,
                "resets_at": "2026-12-01T00:00:00+00:00",
                "requests_per_minute": 60,
            })

        rc, env, err = run_cli(["--envelope", "authority", "--usage"], usage_opener)
        self.assertEqual(rc, 0, err)
        self.assertEqual(validate_envelope(env), [])
        self.assertEqual(env["data"]["action"], "usage")
        self.assertEqual(env["data"]["domains_remaining"], 29900)

        # 3. 403 IPv4 error envelope includes actionable hint and redacts any echoed secret
        def forbidden_opener(request, timeout=15.0):
            raise _make_http_error(
                request.full_url,
                403,
                {"error": {"type": "address_error", "message": f"IP mismatch for {secret}"}},
            )

        rc, env, err = run_cli(["--envelope", "authority", "--no-cache", "--", "claiire.fr"], forbidden_opener)
        self.assertEqual(rc, 1)
        self.assertEqual(validate_envelope(env), [])
        self.assertFalse(env["ok"])
        self.assertEqual(env["error"]["code"], "PERMISSION_DENIED")
        self.assertNotIn(secret, json.dumps(env))
        self.assertNotIn(secret, err)
        self.assertTrue(any("IPv4" in h for h in env["hints"]["operator_actions"]))

        # 4. Mutually exclusive CLI flags -> INVALID_PARAM exit code 2
        for bad_argv in (
            ["--envelope", "authority", "--health", "--usage"],
            ["--envelope", "authority", "--health", "--", "claiire.fr"],
            ["--envelope", "authority", "--no-cache", "--cache-only", "--", "claiire.fr"],
            ["--envelope", "authority"],
        ):
            rc, env, _ = run_cli(bad_argv, health_opener)
            self.assertEqual(rc, 1)
            self.assertEqual(env["error"]["code"], "INVALID_PARAM")

        with patch("sys.stderr", io.StringIO()):
            rc_legacy = seo_audit._legacy_main(["authority", "--health", "--usage"], opener=health_opener)
        self.assertEqual(rc_legacy, 2)


if __name__ == "__main__":
    unittest.main()
