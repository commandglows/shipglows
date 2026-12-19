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


if __name__ == "__main__":
    unittest.main()
