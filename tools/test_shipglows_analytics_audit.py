#!/usr/bin/env python3
"""Unit tests for tools/shipglows_analytics_audit.py."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import shipglows_analytics_audit as audit  # noqa: E402

FIXED_NOW = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)


def _write_files(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return root


class ShipGlowsAnalyticsAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="sg-analytics-audit-test-")
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_compliant_site_scores_100_ready(self) -> None:
        repo = _write_files(
            self.root / "compliant",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "compliant",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics",
                            "@vercel/speed-insights": "^1.0.0",
                        },
                    }
                ),
                "site/astro.config.mjs": (
                    'import { shipglowsAnalyticsGate } from "@shipglows/astro-analytics/verify";\n'
                    "export default { integrations: [shipglowsAnalyticsGate()] };\n"
                ),
                "site/vercel.json": json.dumps(
                    {
                        "headers": [
                            {
                                "source": "/(.*)",
                                "headers": [
                                    {
                                        "key": "Content-Security-Policy",
                                        "value": "default-src 'self'; connect-src 'self' https://api.contentglows.com",
                                    }
                                ],
                            }
                        ]
                    }
                ),
                "site/src/layouts/BaseLayout.astro": (
                    "---\nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';\n---\n"
                    "<Analytics /><a href='https://www.commandglows.com/api/checkout/start' data-sg-checkout>Buy</a>\n"
                ),
                "site/src/pages/confidentialite.astro": (
                    "---\nimport AnalyticsPrivacyNotice from '@shipglows/astro-analytics/AnalyticsPrivacyNotice.astro';\n---\n"
                    "<AnalyticsPrivacyNotice siteName='Compliant' locale='fr' hasCheckoutAttribution />\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["compliance_score"], 100)
        self.assertEqual(report["status"], "ready")
        self.assertTrue(report["uses_analytics_component"])
        self.assertTrue(report["uses_opt_out"])
        self.assertTrue(report["uses_privacy_notice"])
        self.assertTrue(report["uses_checkout_attribution"])
        self.assertTrue(report["uses_build_gate"])
        self.assertTrue(report["has_vercel_speed_insights"])
        self.assertFalse(report["has_vercel_analytics"])
        self.assertEqual(report["csp_status"], "ready")
        self.assertEqual(report["third_party_trackers"], {})

    def test_sensitive_site_with_ontheio_and_contradiction_is_critical(self) -> None:
        repo = _write_files(
            self.root / "sensitive",
            {
                "site/package.json": json.dumps({"name": "sensitive", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/layouts/FormationModulePrivateLayout.astro": "<html></html>\n",
                "site/src/layouts/BaseLayout.astro": (
                    "<script>s.src = 'https://cdn.onthe.io/io.js/abc';</script>\n"
                ),
                "site/src/pages/confidentialite.astro": (
                    "<p>Ce site n'utilise aucun cookie publicitaire ni cookie de suivi tiers.</p>\n"
                    "<!-- À faire relire (juridique) -->\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["status"], "critical")
        self.assertTrue(report["is_sensitive_site"])
        self.assertIn("onthe.io", report["third_party_trackers"])
        self.assertTrue(report["privacy_contradiction"])
        self.assertTrue(report["privacy_has_todo"])
        self.assertLessEqual(report["compliance_score"], 25)

    def test_vercel_analytics_imported_as_Analytics_is_not_confused_with_shared_package(self) -> None:
        repo = _write_files(
            self.root / "vercel-only",
            {
                "site/package.json": json.dumps(
                    {"name": "vercel-only", "dependencies": {"astro": "^7.5.2", "@vercel/analytics": "^1.5.0"}}
                ),
                "site/src/layouts/Layout.astro": (
                    "---\nimport Analytics from '@vercel/analytics/astro';\n---\n<Analytics />\n"
                ),
                "site/src/pages/privacy.astro": "<p>Privacy</p>\n",
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertFalse(report["uses_analytics_component"])
        self.assertTrue(report["has_vercel_analytics"])

    def test_ignores_ontheio_in_test_files_and_comments_and_handles_open_vs_dynamic_csp(self) -> None:
        open_csp = _write_files(
            self.root / "open-csp",
            {
                "site/package.json": json.dumps({"name": "open-csp", "dependencies": {"astro": "^7.5.2"}}),
                "site/vercel.json": json.dumps(
                    {
                        "headers": [
                            {
                                "source": "/(.*)",
                                "headers": [
                                    {
                                        "key": "Content-Security-Policy",
                                        "value": "frame-ancestors 'self'; form-action 'self' https://checkout.stripe.com",
                                    },
                                    {"key": "Referrer-Policy", "value": "no-referrer"},
                                ],
                            }
                        ]
                    }
                ),
                "site/tests/security/headers.test.mjs": "const forbidden = 'cdn.onthe.io';\n",
                "site/src/layouts/Base.astro": "<!-- https://cdn.onthe.io/io.js/old -->\n<html></html>\n",
                "site/src/pages/confidentialite.astro": "<p>Ok</p>\n",
            },
        )
        r_open = audit.audit_site(open_csp, now=FIXED_NOW)
        self.assertEqual(r_open["third_party_trackers"], {})
        self.assertEqual(r_open["csp_status"], "open")
        self.assertTrue(r_open["is_sensitive_site"])

        dyn_csp = _write_files(
            self.root / "dyn-csp",
            {
                "site/package.json": json.dumps({"name": "dyn-csp", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/lib/request-security.ts": (
                    "const headers = { 'Content-Security-Policy': \"default-src 'self'; connect-src 'self'\" };\n"
                ),
                "site/src/pages/confidentialite.astro": "<p>Ok</p>\n",
            },
        )
        r_dyn = audit.audit_site(dyn_csp, now=FIXED_NOW)
        self.assertEqual(r_dyn["csp_status"], "dynamic")

        blocked_csp = _write_files(
            self.root / "blocked-csp",
            {
                "site/package.json": json.dumps({"name": "blocked-csp", "dependencies": {"astro": "^7.5.2"}}),
                "site/vercel.json": json.dumps(
                    {
                        "headers": [
                            {
                                "source": "/(.*)",
                                "headers": [
                                    {
                                        "key": "Content-Security-Policy",
                                        "value": "default-src 'self'; connect-src 'self' https://cdn.onthe.io",
                                    }
                                ],
                            }
                        ]
                    }
                ),
                "site/src/pages/confidentialite.astro": "<p>Ok</p>\n",
            },
        )
        r_blocked = audit.audit_site(blocked_csp, now=FIXED_NOW)
        self.assertEqual(r_blocked["csp_status"], "blocked")
        self.assertTrue(r_blocked["csp_allows_legacy_third_party"])

    def test_portfolio_ranking_matrix_markdown_and_snapshot_persistence(self) -> None:
        ws = self.root / "ws"
        _write_files(
            ws / "alpha",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "alpha",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics",
                        },
                    }
                ),
                "site/src/layouts/Layout.astro": "import A from '@shipglows/astro-analytics/Analytics.astro';\n<A />\n",
                "site/src/pages/privacy.astro": "import P from '@shipglows/astro-analytics/AnalyticsPrivacyNotice.astro';\n<P />\n",
            },
        )
        _write_files(
            ws / "zeta",
            {
                "site/package.json": json.dumps({"name": "zeta", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/layouts/Layout.astro": (
                    "<script src='https://cdn.onthe.io/io.js/x'></script>"
                    "<script src='https://api.contentglows.com/a/s.js'></script>\n"
                ),
            },
        )

        snapshot_file = self.root / "history" / "analytics-audit.v1.json"
        old_env = os.environ.get(audit.ANALYTICS_AUDIT_HISTORY_ENV)
        os.environ[audit.ANALYTICS_AUDIT_HISTORY_ENV] = str(snapshot_file)
        try:
            rc_no_save = audit._legacy_main(["portfolio", "--workspace", str(ws), "--no-save"], now=FIXED_NOW)
            self.assertEqual(rc_no_save, 0)
            self.assertFalse(snapshot_file.exists())

            rc_save = audit._legacy_main(["portfolio", "--workspace", str(ws)], now=FIXED_NOW)
            self.assertEqual(rc_save, 0)
            self.assertTrue(snapshot_file.is_file())
            saved = json.loads(snapshot_file.read_text(encoding="utf-8"))
            self.assertEqual(saved["schema"], audit.PORTFOLIO_SCHEMA)
            self.assertEqual([s["name"] for s in saved["sites"]], ["zeta", "alpha"])
            self.assertEqual(len(saved["adoption_matrix"]), 8)

            md = audit._render_portfolio_markdown(saved)
            self.assertIn("Audience & CNIL Compliance Portfolio Audit", md)
            self.assertIn("zeta", md)
            self.assertIn("Shared Bricks Adoption", md)

            # Upsert single site preserves sibling
            single = audit.audit_site(ws / "alpha", now=FIXED_NOW)
            audit.upsert_site_snapshot(single)
            after_upsert = json.loads(snapshot_file.read_text(encoding="utf-8"))
            self.assertEqual(len(after_upsert["sites"]), 2)
        finally:
            if old_env is None:
                os.environ.pop(audit.ANALYTICS_AUDIT_HISTORY_ENV, None)
            else:
                os.environ[audit.ANALYTICS_AUDIT_HISTORY_ENV] = old_env

    def test_detects_vercel_adapter_web_analytics_and_ignores_api_csp(self) -> None:
        repo = _write_files(
            self.root / "vercel_adapter",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "vercel-adapter",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics",
                        },
                    }
                ),
                "site/astro.config.mjs": (
                    "import vercel from '@astrojs/vercel';\n"
                    "export default { adapter: vercel({ webAnalytics: { enabled: true } }) };\n"
                ),
                "site/vercel.json": json.dumps(
                    {
                        "headers": [
                            {
                                "source": "/api/(.*)",
                                "headers": [
                                    {"key": "Content-Security-Policy", "value": "default-src 'none'"}
                                ],
                            },
                            {
                                "source": "/(.*)",
                                "headers": [
                                    {
                                        "key": "Content-Security-Policy",
                                        "value": "default-src 'self'; connect-src 'self' https://api.contentglows.com",
                                    }
                                ],
                            },
                        ]
                    }
                ),
                "site/src/layouts/BaseLayout.astro": (
                    "---\nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';\n---\n"
                    "<Analytics />\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertTrue(report["has_vercel_analytics"])
        self.assertEqual(report["csp_status"], "ready")

    def test_compliant_site_with_privacy_todo_is_warning_at_95(self) -> None:
        repo = _write_files(
            self.root / "compliant-todo",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "compliant-todo",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics",
                        },
                    }
                ),
                "site/astro.config.mjs": (
                    'import { shipglowsAnalyticsGate } from "@shipglows/astro-analytics/verify";\n'
                    "export default { integrations: [shipglowsAnalyticsGate()] };\n"
                ),
                "site/src/layouts/BaseLayout.astro": (
                    "---\nimport Analytics from '@shipglows/astro-analytics/Analytics.astro';\n---\n"
                    "<Analytics />\n"
                ),
                "site/src/pages/confidentialite.astro": (
                    "---\nimport AnalyticsPrivacyNotice from '@shipglows/astro-analytics/AnalyticsPrivacyNotice.astro';\n---\n"
                    "<!-- À faire relire (juridique) -->\n"
                    "<AnalyticsPrivacyNotice siteName='Compliant' locale='fr' />\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertEqual(report["compliance_score"], 95)
        self.assertTrue(report["privacy_has_todo"])
        self.assertEqual(report["status"], "warning")
        self.assertIn("confirmer/relire", report["insight"])

    def test_ignores_vercel_speed_insights_cdn_url_as_analytics_duplicate(self) -> None:
        repo = _write_files(
            self.root / "speed-only",
            {
                "site/package.json": json.dumps(
                    {
                        "name": "speed-only",
                        "dependencies": {
                            "astro": "^7.5.2",
                            "@shipglows/astro-analytics": "link:../../shipglows-astro-engine/packages/analytics",
                            "@vercel/speed-insights": "^2.1.1",
                        },
                    }
                ),
                "site/src/layouts/BaseLayout.astro": (
                    "<script>const s = 'https://va.vercel-scripts.com/v1/speed-insights/script.js';</script>\n"
                ),
            },
        )
        report = audit.audit_site(repo, now=FIXED_NOW)
        self.assertTrue(report["has_vercel_speed_insights"])
        self.assertFalse(report["has_vercel_analytics"])

        # Real Vercel Web Analytics script URL must still be detected.
        repo_va = _write_files(
            self.root / "va-url",
            {
                "site/package.json": json.dumps({"name": "va-url", "dependencies": {"astro": "^7.5.2"}}),
                "site/src/layouts/BaseLayout.astro": (
                    "<script src='https://va.vercel-scripts.com/v1/script.js'></script>\n"
                ),
            },
        )
        report_va = audit.audit_site(repo_va, now=FIXED_NOW)
        self.assertTrue(report_va["has_vercel_analytics"])


if __name__ == "__main__":
    unittest.main()
