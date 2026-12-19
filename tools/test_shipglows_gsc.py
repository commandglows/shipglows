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

    def test_monthly_report_marks_partial_and_missing_data(self):
        class Args:
            profile="default"
            site="sc-domain:example.com"; start_date="2026-11-03"; end_date="2026-11-30"
            search_type="web"; row_limit=1000; high_impressions=100; low_ctr=0.01
        responses=iter([{"rows": [{"clicks": 10, "impressions": 1000}]}, {"rows": []}])
        with mock.patch.object(gsc, "command_performance", side_effect=lambda _args: next(responses)):
            result=gsc.command_report_monthly(Args())
        self.assertFalse(result["period"]["complete_calendar_month"])
        self.assertTrue(result["period"]["generative_ai_history_complete"])
        self.assertFalse(result["generative_ai"]["data_available"])
        self.assertEqual(result["generative_ai"]["click_share_of_web_clicks"], 0)
        self.assertTrue(result["notes"])

    def test_monthly_report_marks_pre_cutoff_ai_history_incomplete(self):
        class Args:
            profile="default"
            site="sc-domain:example.com"; start_date="2026-05-01"; end_date="2026-05-31"
            search_type="web"; row_limit=1000; high_impressions=100; low_ctr=0.01
        responses=iter([{"rows": []}, {"rows": []}])
        with mock.patch.object(gsc, "command_performance", side_effect=lambda _args: next(responses)):
            result=gsc.command_report_monthly(Args())
        self.assertFalse(result["period"]["generative_ai_history_complete"])

    def test_monthly_report_lists_high_impression_low_ctr_pages(self):
        class Args:
            profile="default"
            site="sc-domain:example.com"; start_date="2026-11-01"; end_date="2026-11-30"
            search_type="web"; row_limit=1000; high_impressions=100; low_ctr=0.01
        responses=iter([{"rows": [{"clicks": 40, "impressions": 1000}]}, {"rows": [{"keys": ["https://example.com/a"], "clicks": 2, "impressions": 500, "ctr": .004}]}])
        with mock.patch.object(gsc, "command_performance", side_effect=lambda _args: next(responses)):
            result=gsc.command_report_monthly(Args())
        self.assertTrue(result["period"]["complete_calendar_month"])
        self.assertEqual(result["generative_ai"]["click_share_of_web_clicks"], .05)
        self.assertEqual(result["generative_ai"]["high_impressions_low_clicks"][0]["page"], "https://example.com/a")


if __name__ == "__main__":
    unittest.main()
