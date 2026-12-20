from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_favicon_audit as favicon_audit  # noqa: E402

SVG_OK = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" fill="#10b981"/></svg>'
PNG_1X1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c63f8cfc0f01f00050001ff89993d1d0000000049454e44ae426082"
)
ICO_MIN = b"\x00\x00\x01\x00\x01\x00\x10\x10\x00\x00\x01\x00\x20\x00\x00\x00\x00\x00\x16\x00\x00\x00"


def _write(root: Path, rel: str, data: str | bytes) -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        target.write_bytes(data)
    else:
        target.write_text(data, encoding="utf-8")
    return target


def _make_astro_site(root: Path, rel: str = "site") -> None:
    _write(root, f"{rel}/package.json", json.dumps({"name": "demo-site", "dependencies": {"astro": "^7.5.2"}}))


def _make_flutter_app(root: Path, rel: str = "app") -> None:
    _write(root, f"{rel}/pubspec.yaml", "name: demo_app\ndependencies:\n  flutter:\n    sdk: flutter\n")


def _make_tauri_app(root: Path, rel: str = "desktop") -> None:
    _write(root, f"{rel}/src-tauri/Cargo.toml", '[package]\nname = "demo"\n')


def _make_extension(root: Path, rel: str = "ext") -> None:
    _write(root, f"{rel}/manifest.json", json.dumps({"manifest_version": 3, "name": "Demo"}))


class ProjectFaviconAuditTests(unittest.TestCase):
    def test_stock_placeholder_registry_has_9_exact_digests(self) -> None:
        self.assertEqual(len(favicon_audit.STOCK_PLACEHOLDER_SHA256), 9)
        for digest, label in favicon_audit.STOCK_PLACEHOLDER_SHA256.items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertTrue(label.strip())

        runner_ts = Path(__file__).resolve().parents[2] / "shipglows_app" / "runner" / "src" / "projects" / "projectFavicon.ts"
        if runner_ts.is_file():
            text = runner_ts.read_text(encoding="utf-8")
            m = re.search(r"STOCK_PLACEHOLDER_SHA256[^=]*=\s*new Set\(\[(.*?)\]\)", text, re.S)
            self.assertIsNotNone(m)
            ts_hashes = set(re.findall(r'"([0-9a-f]{64})"', m.group(1)))
            self.assertEqual(set(favicon_audit.STOCK_PLACEHOLDER_SHA256.keys()), ts_hashes)

    def test_compliant_astro_and_flutter_monorepo_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_astro_site(root)
            _make_flutter_app(root)
            _write(root, "shipglows_data/branding/assets/logo/favicon.svg", SVG_OK)
            _write(root, "site/public/favicon.svg", SVG_OK)
            _write(root, "site/public/apple-touch-icon.png", PNG_1X1)
            _write(root, "site/public/favicon.ico", ICO_MIN)
            _write(root, "app/web/favicon.png", PNG_1X1)

            report = favicon_audit.audit_project(root)
            self.assertEqual(report["schema"], favicon_audit.FAVICON_AUDIT_SCHEMA)
            self.assertEqual(report["status"], "pass")
            self.assertTrue(report["has_real_favicon"])
            self.assertTrue(report["has_canonical_master"])
            self.assertEqual(report["master_path"], "shipglows_data/branding/assets/logo/favicon.svg")
            self.assertEqual(report["counts"], {"errors": 0, "warns": 0, "infos": 0})

    def test_legacy_icone_app_alias_is_tolerated_with_info(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_astro_site(root)
            _write(root, "shipglows_data/branding/assets/logo/icone-app.png", PNG_1X1)
            _write(root, "site/public/favicon.svg", SVG_OK)
            _write(root, "site/public/apple-touch-icon.png", PNG_1X1)
            _write(root, "site/public/favicon.ico", ICO_MIN)

            report = favicon_audit.audit_project(root)
            self.assertEqual(report["status"], "pass")
            self.assertFalse(report["has_canonical_master"])
            self.assertEqual(report["master_path"], "shipglows_data/branding/assets/logo/icone-app.png")
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("favicon-master-legacy-name", codes)

    def test_surface_without_master_emits_warning_and_strict_exits_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_astro_site(root)
            _write(root, "site/public/favicon.svg", SVG_OK)
            _write(root, "site/public/apple-touch-icon.png", PNG_1X1)
            _write(root, "site/public/favicon.ico", ICO_MIN)

            report = favicon_audit.audit_project(root)
            self.assertEqual(report["status"], "warn")
            self.assertTrue(report["has_real_favicon"])
            self.assertFalse(report["has_canonical_master"])
            self.assertIn("favicon-master-missing", [f["code"] for f in report["findings"]])
            self.assertEqual(favicon_audit.main(["project", str(root)]), 0)
            self.assertEqual(favicon_audit.main(["project", str(root), "--strict"]), 1)

    def test_mixed_repo_flags_stock_flutter_placeholder_even_with_valid_site_svg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_astro_site(root)
            _make_flutter_app(root)
            _write(root, "shipglows_data/branding/assets/logo/favicon.svg", SVG_OK)
            _write(root, "site/public/favicon.svg", SVG_OK)
            _write(root, "site/public/apple-touch-icon.png", PNG_1X1)
            _write(root, "site/public/favicon.ico", ICO_MIN)

            fake_stock = PNG_1X1 + b"stock-flutter-marker"
            fake_hash = hashlib.sha256(fake_stock).hexdigest()
            _write(root, "app/web/favicon.png", fake_stock)
            _write(root, "app/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png", fake_stock)

            with mock.patch.dict(favicon_audit.STOCK_PLACEHOLDER_SHA256, {fake_hash: "Flutter synthetic stock"}):
                report = favicon_audit.audit_project(root)

            self.assertEqual(report["status"], "fail")
            self.assertEqual(len(report["stock_placeholders"]), 2)
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("favicon-stock-placeholder", codes)
            self.assertIn("favicon-surface-missing", codes)

    def test_unsafe_svg_and_escaping_symlink_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            outside = base / "outside.png"
            outside.write_bytes(PNG_1X1)
            _make_astro_site(root)
            for bad in (
                '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
                '<svg xmlns="http://www.w3.org/2000/svg"><foreignObject/></svg>',
                '<svg xmlns="http://www.w3.org/2000/svg"><a href="javascript:alert(1)"/></svg>',
            ):
                _write(root, "site/public/favicon.svg", bad)
                report = favicon_audit.audit_project(root)
                self.assertEqual(report["status"], "fail")
                self.assertIn("favicon-invalid", [f["code"] for f in report["findings"]])

            (root / "site/public/favicon.svg").unlink()
            link = root / "site/public/favicon.png"
            try:
                link.symlink_to(outside)
            except OSError:
                return
            report = favicon_audit.audit_project(root)
            self.assertEqual(report["status"], "fail")
            self.assertIn("favicon-invalid", [f["code"] for f in report["findings"]])

    def test_missing_favicon_fails_for_all_ui_surfaces(self) -> None:
        for maker in (_make_astro_site, _make_flutter_app, _make_tauri_app, _make_extension):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                maker(root)
                report = favicon_audit.audit_project(root)
                self.assertEqual(report["status"], "fail")
                codes = [f["code"] for f in report["findings"]]
                self.assertIn("favicon-missing", codes)
                self.assertIn("favicon-surface-missing", codes)

    def test_non_public_repo_passes_with_or_without_master(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "pyproject.toml", '[project]\nname = "cli-tool"\n')
            empty_report = favicon_audit.audit_project(root)
            self.assertEqual(empty_report["status"], "pass")
            self.assertEqual(empty_report["surface_kinds"], ["no_public_surface"])
            self.assertIn("favicon-master-missing-non-public", [f["code"] for f in empty_report["findings"]])

            _write(root, "shipglows_data/branding/assets/logo/favicon.svg", SVG_OK)
            master_report = favicon_audit.audit_project(root)
            self.assertEqual(master_report["status"], "pass")
            self.assertEqual(master_report["counts"], {"errors": 0, "warns": 0, "infos": 0})

    def test_portfolio_orders_worst_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            p_pass = ws / "aaa-pass"
            _make_astro_site(p_pass)
            _write(p_pass, "shipglows_data/branding/assets/logo/favicon.svg", SVG_OK)
            _write(p_pass, "site/public/favicon.svg", SVG_OK)
            _write(p_pass, "site/public/apple-touch-icon.png", PNG_1X1)
            _write(p_pass, "site/public/favicon.ico", ICO_MIN)

            p_warn = ws / "bbb-warn"
            _make_astro_site(p_warn)
            _write(p_warn, "site/public/favicon.svg", SVG_OK)
            _write(p_warn, "site/public/apple-touch-icon.png", PNG_1X1)
            _write(p_warn, "site/public/favicon.ico", ICO_MIN)

            p_fail = ws / "ccc-fail"
            _make_astro_site(p_fail)

            payload = favicon_audit.audit_portfolio([], workspace=ws)
            self.assertEqual(payload["schema"], favicon_audit.FAVICON_PORTFOLIO_SCHEMA)
            self.assertEqual([r["name"] for r in payload["projects"]], ["ccc-fail", "bbb-warn", "aaa-pass"])
            self.assertEqual(payload["totals"]["fail_count"], 1)
            self.assertEqual(payload["totals"]["warn_count"], 1)
            self.assertEqual(payload["totals"]["pass_count"], 1)
            self.assertEqual(favicon_audit.main(["portfolio", "--workspace", str(ws), "--format", "markdown"]), 1)


if __name__ == "__main__":
    unittest.main()
