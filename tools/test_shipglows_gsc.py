import json
import os
import stat
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from urllib.parse import unquote

from tools import shipglows_gsc as gsc


class GscTests(unittest.TestCase):
    @staticmethod
    def alert_args(*options):
        return gsc.parser().parse_args(["ctr-alerts", "--site", "sc-domain:example.com", *options])

    @mock.patch.object(gsc, "command_performance")
    def test_ctr_alerts_compare_full_weeks_and_strict_thresholds(self, fetch):
        def row(page, clicks=10, impressions=100, position=4):
            return dict(keys=[page], clicks=clicks, impressions=impressions, position=position)

        fetch.side_effect = [
            {"rows": [{"keys": ["2026-03-01"]}, {"keys": ["2026-02-28"]}]},
            {"rows": [row(k) for k in "abcdefg"] + [row("h", 0)]},
            {"rows": [row("a", 7, 90, 5), row("b", 8), row("c", 1, 111),
                      row("d", 0, 100, 2.9), row("e", 0, 110, 3), row("f", 0, 89),
                      row("h", 0), row("i", 1)]},
        ]
        report = gsc.command_ctr_alerts(self.alert_args("--row-limit", "8"))
        self.assertEqual(report["previous"], {"startDate": "2026-01-05", "endDate": "2026-02-01"})
        self.assertEqual(report["current"], {"startDate": "2026-02-02", "endDate": "2026-03-01"})
        self.assertEqual(report["comparedPages"], 7)
        self.assertTrue(report["truncated"])
        self.assertEqual([x["page"] for x in report["alerts"]], ["e", "a"])
        self.assertEqual(report["alerts"][0]["lostClicks"], 10)
        self.assertEqual(report["alerts"][0]["ctrChangePct"], -100)
        self.assertEqual([c.args[0].dimension for c in fetch.call_args_list], [["date"], ["page"], ["page"]])

    @mock.patch.object(gsc, "command_performance")
    def test_ctr_alerts_never_interpret_missing_data_as_zero(self, fetch):
        fetch.return_value = {}
        with self.assertRaises(gsc.GscError):
            gsc.command_ctr_alerts(self.alert_args())
        fetch.side_effect = [{"rows": [{"keys": ["a"], "position": 3, "clicks": 9, "impressions": 98}]}, {}]
        report = gsc.command_ctr_alerts(self.alert_args("--end-date", "2026-09-01"))
        self.assertEqual(report["comparedPages"], 0)
        self.assertEqual(report["alerts"], [])
        self.assertFalse(report["truncated"])

    def test_property_url_is_encoded(self):
        self.assertIn("sc-domain%3Aexample.com", gsc.api_url("sc-domain:example.com"))
        self.assertIn("https%3A%2F%2Fexample.com%2F", gsc.api_url("https://example.com/"))

    def test_date_validation(self):
        self.assertEqual(gsc.require_date("2026-07-14"), "2026-07-14")
        with self.assertRaises(Exception): gsc.require_date("14/07/2026")

    def test_private_json_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            gsc.write_private_json(path, {"refresh_token": "test"})
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            else:
                # Windows uses ACLs; its emulated mode bits cannot prove 0600.
                self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text())["refresh_token"], "test")

    def test_invalid_profile_is_rejected(self):
        with self.assertRaises(gsc.GscError): gsc.token_path("../bad")

    def test_inspect_requires_absolute_url(self):
        class Args: profile="default"; site="sc-domain:example.com"; url="/relative"
        with self.assertRaises(gsc.GscError): gsc.command_inspect(Args())

    def test_performance_generative_ai_adds_scope_and_rejects_queries(self):
        class Args:
            profile="default"
            site="sc-domain:example.com"; start_date="2026-11-01"; end_date="2026-11-30"
            dimension=["page"]; search_type="web"; scope="generativeAi"; row_limit=100
        seen = {}
        def fake(url, method="GET", data=None, token=None):
            seen.update(data)
            return {"rows": []}
        with mock.patch.object(gsc, "refresh_token", return_value="token"), mock.patch.object(gsc, "request_json", side_effect=fake):
            gsc.command_performance(Args())
        self.assertEqual(seen["scope"], "generativeAi")
        Args.dimension=["query"]
        with self.assertRaises(gsc.GscError): gsc.command_performance(Args())

    def report(self, start, end, web, ai, pages):
        class Args:
            profile = "default"
            site = "sc-domain:example.com"
            start_date, end_date = start, end
            row_limit, high_impressions, low_ctr = 1, 100, 0.01

        with mock.patch.object(gsc, "command_performance", side_effect=[{"rows": rows} for rows in (web, ai, pages)]) as fetch:
            result = gsc.command_report_monthly(Args())
            self.assertEqual(fetch.call_args_list[0].args[0].dimension, ["date"])
            self.assertEqual(fetch.call_args_list[1].args[0].row_limit, 25000)
            self.assertEqual(fetch.call_args_list[2].args[0].dimension, ["page"])
            return result

    def test_missing_data_is_not_zero(self):
        web = [{"keys": ["2026-11-03"], "clicks": 10, "impressions": 100}]
        month = self.report("2026-11-03", "2026-11-30", web, [], [])["months"][0]
        self.assertFalse(month["complete_calendar_month"])
        self.assertIsNone(month["generative_ai"]["clicks"])
        self.assertIsNone(month["click_share_of_web_clicks"])

    def test_no_ratio_across_history_cutoff(self):
        rows = [{"keys": ["2026-05-21"], "clicks": 2, "impressions": 100}]
        month = self.report("2026-05-01", "2026-05-31", rows, rows, [])["months"][0]
        self.assertFalse(month["generative_ai_history_complete"])
        self.assertIsNone(month["click_share_of_web_clicks"])

    def test_months_ignore_page_limit_and_keep_real_zero(self):
        web = [{"keys": [day], "clicks": 40, "impressions": 1000}
               for day in ("2026-10-15", "2026-11-15")]
        ai = [dict(web[0], clicks=2), dict(web[1], clicks=0)]
        pages = [{"keys": ["https://example.com/a"], "clicks": 1, "impressions": 500, "ctr": .002}]
        report = self.report("2026-10-01", "2026-11-30", web, ai, pages)
        self.assertEqual([m["click_share_of_web_clicks"] for m in report["months"]], [.05, 0])
        self.assertTrue(report["page_limit_reached"])
        self.assertEqual(report["high_impressions_low_clicks"][0]["page"], "https://example.com/a")

    def test_sitemaps_audit_classifies_statuses_and_handles_errors(self):
        self.assertEqual(gsc._resolve_gsc_command(["sitemaps-audit"]), "web.gsc_sitemaps_audit")

        def fake_request(url, method="GET", data=None, token=None):
            if url.endswith("/sites"):
                return {
                    "siteEntry": [
                        {"siteUrl": "sc-domain:ok.test", "permissionLevel": "siteOwner"},
                        {"siteUrl": "sc-domain:pending.test", "permissionLevel": "siteOwner"},
                        {"siteUrl": "sc-domain:missing.test", "permissionLevel": "siteOwner"},
                        {"siteUrl": "sc-domain:broken.test", "permissionLevel": "siteOwner"},
                        {"siteUrl": "sc-domain:boom.test", "permissionLevel": "siteOwner"},
                    ]
                }
            if "ok.test" in url:
                return {"sitemap": [{"path": "https://ok.test/sitemap-index.xml", "isPending": False, "lastDownloaded": "2026-12-20T00:00:00Z", "errors": "0", "warnings": "1"}]}
            if "pending.test" in url:
                return {"sitemap": [{"path": "https://pending.test/sitemap-index.xml", "isPending": True, "lastSubmitted": "2026-12-21T00:00:00Z", "errors": "0", "warnings": "0"}]}
            if "missing.test" in url:
                return {}
            if "broken.test" in url:
                return {"sitemap": [{"path": "https://broken.test/sitemap-index.xml", "isPending": False, "errors": "2", "warnings": "0"}]}
            raise gsc.GscError("Google API error (500): temporary")

        args = gsc.parser().parse_args(["sitemaps-audit"])
        with mock.patch.object(gsc, "refresh_token", return_value="tok"), mock.patch.object(gsc, "request_json", side_effect=fake_request):
            report = gsc.command_sitemaps_audit(args)

        self.assertEqual(report["summary"], {"total_sites": 5, "ok": 1, "pending": 1, "missing": 1, "error": 2})
        self.assertEqual(report["missing_sites"], ["sc-domain:missing.test"])
        self.assertEqual(report["error_sites"], ["sc-domain:boom.test", "sc-domain:broken.test"])
        by_url = {row["siteUrl"]: row for row in report["sites"]}
        self.assertEqual(by_url["sc-domain:ok.test"]["status"], "ok")
        self.assertEqual(by_url["sc-domain:ok.test"]["warnings"], 1)
        self.assertEqual(by_url["sc-domain:pending.test"]["status"], "pending")
        self.assertEqual(by_url["sc-domain:boom.test"]["status"], "error")

        filtered_args = gsc.parser().parse_args(["sitemaps-audit", "--site", "sc-domain:missing.test"])
        with mock.patch.object(gsc, "refresh_token", return_value="tok"), mock.patch.object(gsc, "request_json", side_effect=fake_request):
            filtered = gsc.command_sitemaps_audit(filtered_args)
        self.assertEqual(filtered["summary"]["total_sites"], 1)
        self.assertEqual(filtered["missing_sites"], ["sc-domain:missing.test"])

    def test_security_hardening_profile_redirect_size_and_symlinks(self):
        import io
        from urllib.error import HTTPError

        for bad_profile in ("CON", "NUL", "a" * 65, "../bad"):
            with self.subTest(profile=bad_profile):
                with self.assertRaises(gsc.GscError):
                    gsc.token_path(bad_profile)

        self.assertIsNone(gsc._NoRedirectHandler().redirect_request(None, None, 302, "Found", {}, "https://evil.test/"))

        class OversizedResp:
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return None

            def read(self, size=-1):
                return b"x" * (gsc.MAX_GSC_RESPONSE_BYTES + 1)

        with self.assertRaisesRegex(gsc.GscError, "size limit"):
            gsc.request_json("https://www.googleapis.com/webmasters/v3/sites", opener=lambda _r, timeout: OversizedResp())

        def raise_http_error(_r, timeout):
            raise HTTPError(
                "https://www.googleapis.com/webmasters/v3/sites",
                401,
                "Unauthorized",
                {},
                io.BytesIO(json.dumps({"error": {"message": "bad token supersecret123"}}).encode("utf-8")),
            )

        with self.assertRaises(gsc.GscError) as ctx:
            gsc.request_json("https://www.googleapis.com/webmasters/v3/sites", token="supersecret123", opener=raise_http_error)
        self.assertNotIn("supersecret123", str(ctx.exception))
        self.assertIn("[REDACTED]", str(ctx.exception))

        with tempfile.TemporaryDirectory() as directory:
            real_file = Path(directory) / "real.json"
            real_file.write_text("{}", encoding="utf-8")
            link = Path(directory) / "profile.json"
            try:
                os.symlink(real_file, link)
            except OSError:
                return
            with self.assertRaises(gsc.GscError):
                gsc.write_private_json(link, {"refresh_token": "x"})


if __name__ == "__main__":
    unittest.main()
