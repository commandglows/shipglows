#!/usr/bin/env python3
"""Unit tests for tools/shipglows_product_audit.py."""

from __future__ import annotations

from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
import urllib.error

from tools import shipglows_product_audit as pa

FIXED_NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _make_healthy_repo(root: Path) -> Path:
    _write(
        root / ".shipglows.product-updates.json",
        json.dumps({"schema": "shipglows.product-updates/v1", "sites": [{"root": "site", "products": ["alpha"]}]}),
    )
    site = root / "site"
    _write(
        site / "package.json",
        json.dumps({
            "dependencies": {
                "astro": "^7.5.2",
                "@shipglows/astro-updates": "link:../e/updates",
                "@shipglows/astro-roadmap": "link:../e/roadmap",
                "@shipglows/feedback-convex": "link:../e/fb",
            }
        }),
    )
    _write(
        site / "astro.config.mjs",
        "import { shipglowsProductLifecycleGate } from '@shipglows/astro-roadmap/integration';\n"
        "export default { site: 'https://alpha.example', integrations: [shipglowsProductLifecycleGate()] };\n",
    )
    _write(
        site / "vercel.json",
        json.dumps({
            "headers": [
                {"source": "/updates.json", "headers": [{"key": "Access-Control-Allow-Origin", "value": "*"}]},
                {"source": "/roadmap.json", "headers": [{"key": "Access-Control-Allow-Origin", "value": "*"}]},
            ]
        }),
    )
    _write(site / "src/pages/updates.json.ts", "export const GET = createUpdatesJsonEndpoint({});\n")
    _write(site / "src/pages/updates/feed.xml.ts", "export const GET = createUpdatesFeedEndpoint({});\n")
    _write(site / "src/pages/roadmap.json.ts", "export const GET = createRoadmapJsonEndpoint({});\n")
    _write(
        site / "src/content/updates/fr/v1-2-0.md",
        "---\n"
        "title: Release 1.2\n"
        "publishedAt: 2026-12-10\n"
        "version: 1.2.0\n"
        "status: published\n"
        "relatedRoadmap: [fast-sync]\n"
        "inApp:\n"
        "  highlight: true\n"
        "---\nNotes\n",
    )
    _write(
        site / "src/content/updates/en/v1-2-0.md",
        "---\n"
        "title: Release 1.2\n"
        "publishedAt: 2026-12-10\n"
        "version: 1.2.0\n"
        "status: published\n"
        "relatedRoadmap: [fast-sync]\n"
        "inApp:\n"
        "  highlight: true\n"
        "---\nNotes\n",
    )
    _write(
        site / "src/content/roadmap/fr/fast-sync.md",
        "---\ntitle: Sync rapide\nstatus: shipped\nvisibility: public\nshippedIn: v1-2-0\n---\n",
    )
    _write(
        site / "src/content/roadmap/en/fast-sync.md",
        "---\ntitle: Fast sync\nstatus: shipped\nvisibility: public\nshippedIn: v1-2-0\n---\n",
    )
    _write(
        root / "app/pubspec.yaml",
        "name: alpha_app\nversion: 1.2.0+4\ndependencies:\n  shipglows_product_lifecycle: ^0.1.0\n",
    )
    _write(
        root / "app/lib/main.dart",
        "import 'package:shipglows_product_lifecycle/shipglows_product_lifecycle.dart';\n"
        "final view = RoadmapVotesView;\n",
    )
    return root


def _make_broken_repo(root: Path) -> Path:
    _write(
        root / ".shipglows.product-updates.json",
        json.dumps({"schema": "shipglows.product-updates/v1", "sites": [{"root": "site", "products": ["beta"]}]}),
    )
    site = root / "site"
    _write(
        site / "package.json",
        json.dumps({
            "dependencies": {
                "astro": "^7.5.2",
                "@shipglows/astro-updates": "link:../e/updates",
                "@shipglows/astro-roadmap": "link:../e/roadmap",
            }
        }),
    )
    _write(site / "astro.config.mjs", "export default { site: 'https://beta.example' };\n")
    _write(site / "src/pages/updates.json.ts", "export function GET() { return new Response('[]'); }\n")
    _write(
        site / "src/content/updates/fr/v0-1-0.md",
        "---\n"
        "title: Old release\n"
        "publishedAt: 2026-08-01\n"
        "version: 0.1.0\n"
        "status: published\n"
        "relatedRoadmap: [ghost-item]\n"
        "actionRequired:\n"
        "  deadline: 2026-10-01\n"
        "---\nOld\n",
    )
    _write(
        site / "src/content/updates/en/draft-1.md",
        "---\ntitle: Draft\npublishedAt: 2026-12-15\nstatus: draft\n---\nDraft\n",
    )
    _write(
        site / "src/content/roadmap/fr/unlinked.md",
        "---\ntitle: Unlinked\nstatus: shipped\nvisibility: public\n---\n",
    )
    _write(
        site / "src/content/roadmap/fr/bad-link.md",
        "---\ntitle: Bad link\nstatus: shipped\nvisibility: hidden\nshippedIn: missing-update\n---\n",
    )
    _write(root / "app/pubspec.yaml", "name: beta_app\nversion: 0.2.0+5\n")
    _write(root / "app/lib/feedback_screen.dart", "class LegacyFeedback extends StatelessWidget {}\n")
    return root


class ProductAuditTests(unittest.TestCase):
    def test_healthy_vs_broken_site_metrics_and_score(self) -> None:
        with TemporaryDirectory() as tmp:
            ws = Path(tmp)
            healthy = pa.audit_site(_make_healthy_repo(ws / "alpha"), now=FIXED_NOW)
            broken = pa.audit_site(_make_broken_repo(ws / "beta"), now=FIXED_NOW)

            self.assertEqual(healthy["health_score"], 100)
            self.assertEqual(healthy["total_issues"], 0)
            self.assertEqual(healthy["app_parity"]["version_parity"], "aligned")
            self.assertTrue(healthy["endpoints"]["roadmap_cors"])
            self.assertTrue(healthy["shared_helpers"]["lifecycle_gate"])
            self.assertEqual(healthy["updates"]["highlights_count"], 1)
            self.assertIn("sain", healthy["insight"])

            self.assertLess(broken["health_score"], 50)
            self.assertEqual(broken["app_parity"]["version_parity"], "drift")
            self.assertTrue(broken["app_parity"]["legacy_feedback_screen"])
            self.assertEqual(broken["updates"]["freshness"], "very_stale")
            self.assertEqual(broken["updates"]["expired_deadlines_count"], 1)
            self.assertEqual(broken["updates"]["draft_count"], 1)
            self.assertEqual(broken["roadmap"]["shipped_unlinked_count"], 1)
            self.assertEqual(broken["roadmap"]["broken_shipped_in_count"], 1)
            self.assertEqual(broken["roadmap"]["broken_related_roadmap_count"], 1)
            self.assertFalse(broken["endpoints"]["roadmap_json"])
            self.assertFalse(broken["endpoints"]["updates_cors"])

    def test_portfolio_discovery_ranking_adoption_and_snapshot(self) -> None:
        with TemporaryDirectory() as tmp:
            ws = Path(tmp)
            _make_healthy_repo(ws / "alpha")
            _make_broken_repo(ws / "beta")
            _write(ws / "marketing/site/package.json", json.dumps({"dependencies": {"astro": "^7.5.2"}}))
            snapshot_file = ws / "history" / "product-audit.v1.json"

            with mock.patch.dict(os.environ, {pa.HISTORY_ENV: str(snapshot_file)}):
                buf = StringIO()
                with redirect_stdout(buf):
                    code = pa._legacy_main(
                        ["portfolio", "--workspace", str(ws), "--format", "json", "--save"],
                        now=FIXED_NOW,
                    )
                self.assertEqual(code, 0)
                payload = json.loads(buf.getvalue())
                self.assertEqual(payload["schema"], pa.PORTFOLIO_SCHEMA)
                self.assertEqual([s["name"] for s in payload["sites"]], ["beta", "alpha"])
                self.assertEqual(payload["summary"]["total_products"], 2)
                self.assertEqual(payload["summary"]["version_drift_count"], 1)
                self.assertEqual([u["name"] for u in payload["non_product_astro_sites"]], ["marketing"])
                self.assertTrue(snapshot_file.is_file())

                # Verify --no-save does not touch a missing snapshot path.
                nosave_file = ws / "history" / "nosave.json"
                with mock.patch.dict(os.environ, {pa.HISTORY_ENV: str(nosave_file)}):
                    md_buf = StringIO()
                    with redirect_stdout(md_buf):
                        code = pa._legacy_main(
                            ["portfolio", "--workspace", str(ws), "--format", "markdown", "--no-save"],
                            now=FIXED_NOW,
                        )
                    self.assertEqual(code, 0)
                    self.assertIn("# Product Lifecycle Portfolio Audit", md_buf.getvalue())
                    self.assertIn("| beta |", md_buf.getvalue())
                    self.assertFalse(nosave_file.exists())

    def test_live_probe_and_gh_releases_degrade_gracefully(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = _make_healthy_repo(Path(tmp) / "alpha")

            class _FakeResponse:
                status = 200
                headers = {"Access-Control-Allow-Origin": "*"}

                def __enter__(self) -> "_FakeResponse":
                    return self

                def __exit__(self, *args: object) -> None:
                    return None

                def read(self, _limit: int = -1) -> bytes:
                    return json.dumps([{"id": "u1"}, {"id": "u2"}]).encode("utf-8")

                def getcode(self) -> int:
                    return 200

            def _fake_open(_self: object, req: object, timeout: int = 8) -> _FakeResponse:
                url = req.full_url  # type: ignore[attr-defined]
                if "updates.json" in url:
                    return _FakeResponse()
                raise urllib.error.URLError("DNS lookup failed")

            fake_proc = mock.Mock(
                returncode=0,
                stdout=json.dumps([
                    {"tagName": "alpha-v1.2.0", "publishedAt": "2026-12-10T00:00:00Z"},
                    {"tagName": "other-v0.1.0", "publishedAt": "2026-12-01T00:00:00Z"},
                ]),
            )
            fake_addr = [(2, 1, 6, "", ("93.184.216.34", 443))]
            with (
                mock.patch("socket.getaddrinfo", return_value=fake_addr),
                mock.patch("urllib.request.OpenerDirector.open", _fake_open),
                mock.patch("shutil.which", return_value="gh"),
                mock.patch("subprocess.run", return_value=fake_proc),
            ):
                report = pa.audit_site(repo, live=True, now=FIXED_NOW)

            live = report["live"]
            self.assertTrue(live["updates_json"]["reachable"])
            self.assertEqual(live["updates_json"]["status"], 200)
            self.assertEqual(live["updates_json"]["cors_origin"], "*")
            self.assertEqual(live["updates_json"]["item_count"], 2)
            self.assertFalse(live["roadmap_json"]["reachable"])
            self.assertIn("DNS lookup failed", live["roadmap_json"]["error"])
            self.assertEqual([r["tagName"] for r in live["releases"]], ["alpha-v1.2.0"])
            self.assertEqual(len(report["live_issues"]), 1)
            self.assertLess(report["health_score"], 100)

            md = pa._render_site_markdown(report)
            self.assertIn("## Live Probe", md)
            self.assertIn("unreachable", md)

    def test_ssrf_guard_env_fallback_adoption_matrix_drafts_and_surfaces(self) -> None:
        self.assertIsNotNone(pa._validate_live_url("http://example.com/updates.json"))
        self.assertIsNotNone(pa._validate_live_url("https://user:pass@example.com/updates.json"))
        self.assertIsNotNone(pa._validate_live_url("https://example.com/updates.json?a=1"))
        with mock.patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            self.assertIn("blocked non-public IP", pa._validate_live_url("https://loopback.example/updates.json") or "")

        with TemporaryDirectory() as tmp:
            repo = Path(tmp) / "gamma"
            _write(
                repo / ".shipglows.product-updates.json",
                json.dumps({"schema": "shipglows.product-updates/v1", "sites": [{"root": "site", "products": ["gamma"]}]}),
            )
            site = repo / "site"
            _write(site / "package.json", json.dumps({"dependencies": {"astro": "^7.5.2", "@shipglows/astro-roadmap": "link:../e/r"}}))
            _write(
                site / "astro.config.mjs",
                "const site = (process.env.PUBLIC_SITE_URL ?? 'https://gamma.example');\nexport default { site };\n",
            )
            _write(site / "src/pages/updates.json.ts", "export function GET() { return new Response('[]'); }\n")
            _write(site / "src/pages/roadmap.json.ts", "export function GET() { return new Response('{}'); }\n")
            _write(
                site / "src/content/updates/fr/v1-2-0.md",
                "---\ntitle: v1.2\npublishedAt: 2026-12-10\nversion: 1.2.0\nstatus: published\n---\n",
            )
            _write(
                site / "src/content/updates/fr/v1-10-0.md",
                "---\ntitle: v1.10\npublishedAt: 2026-12-10\nversion: 1.10.0\nstatus: published\n---\n",
            )
            _write(
                site / "src/content/updates/fr/draft-sleep.md",
                "---\ntitle: Draft\npublishedAt: 2026-12-12\nstatus: draft\nrelatedRoadmap: [sleep]\n---\n",
            )
            _write(
                site / "src/content/roadmap/fr/sleep.md",
                "---\ntitle: Sleep\nstatus: shipped\nvisibility: public\n---\n",
            )
            _write(
                site / "src/content/roadmap/fr/teaser-item.md",
                "---\ntitle: Teaser\nstatus: planned\nvisibility: teaser\n---\n",
            )
            _write(
                site / "src/content/roadmap/fr/draft-linked.md",
                "---\ntitle: Draft linked\nstatus: shipped\nvisibility: public\nshippedIn: [draft-sleep]\n---\n",
            )
            _write(repo / "desktop/src-tauri/tauri.conf.json", json.dumps({"version": "1.10.0"}))
            _write(
                repo / "app/pubspec.yaml",
                "name: gamma_app\nversion: 1.10.0+1\ndependencies:\n  # shipglows_updater: ^0.1.0\n  shipglows_product_lifecycle: ^0.1.0\n",
            )
            _write(
                repo / "app/lib/main.dart",
                "import 'package:shipglows_product_lifecycle/shipglows_product_lifecycle.dart';\n"
                "final s = ShipglowsProductLifecycleSettingsSection;\n",
            )
            _write(repo / "app/lib/haptic_feedback.dart", "void buzz() {}\n")
            _write(repo / "app/lib/legacy_feedback_screen.dart", "class LegacyFeedbackScreen extends StatelessWidget {}\n")

            rep = pa.audit_site(repo, now=FIXED_NOW)
            self.assertEqual(rep["site_url"], "https://gamma.example")
            self.assertEqual(rep["updates"]["latest_version"], "1.10.0")
            self.assertEqual(rep["roadmap"]["by_visibility"]["teaser"], 1)
            self.assertEqual(rep["roadmap"]["one_way_links_count"], 0)
            self.assertEqual(rep["roadmap"]["shipped_to_draft_count"], 1)
            self.assertTrue(rep["endpoints"]["updates_json"])
            self.assertFalse(rep["adoption"]["updates_json_endpoint"])
            self.assertTrue(rep["app_parity"]["roadmap_votes_wired"])
            self.assertFalse(rep["app_parity"]["updater_wired"])
            self.assertTrue(rep["app_parity"]["legacy_feedback_screen"])
            self.assertEqual(rep["app_parity"]["other_surfaces"][0]["kind"], "tauri")

            matrix = {m["key"]: m for m in pa._compute_adoption_matrix([rep])}
            self.assertEqual(matrix["updates_json_endpoint"]["adopted_count"], 0)
            self.assertEqual(matrix["updates_json_endpoint"]["custom_count"], 1)

            with self.assertRaises(pa.ProductAuditError):
                pa._validate_thresholds(mock.Mock(stale_days=90, very_stale_days=45))

    def test_detects_const_site_url_and_parent_vercel_cors(self) -> None:
        with TemporaryDirectory() as tmp:
            repo = Path(tmp) / "delta"
            site = repo / "site"
            _write(
                site / "package.json",
                json.dumps({"name": "delta-site", "dependencies": {"astro": "^7.5.2"}}),
            )
            _write(
                site / "astro.config.mjs",
                'const SITE_URL = process.env.SITE_URL || "https://delta.example";\n'
                "export default { site: SITE_URL };\n",
            )
            _write(
                repo / "vercel.json",
                json.dumps(
                    {
                        "headers": [
                            {
                                "source": "/updates.json",
                                "headers": [
                                    {"key": "Access-Control-Allow-Origin", "value": "*"},
                                ],
                            }
                        ]
                    }
                ),
            )
            self.assertEqual(pa._detect_astro_site_url(site), "https://delta.example")
            self.assertTrue(pa._has_vercel_cors(site, "/updates.json"))
            self.assertFalse(pa._has_vercel_cors(site, "/roadmap.json"))


if __name__ == "__main__":
    unittest.main()
