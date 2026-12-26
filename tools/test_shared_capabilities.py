#!/usr/bin/env python3
"""Synthetic unit and security tests for tools/shared_capabilities.py and dynamic check_pins merge."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import check_pins, shared_capabilities as sc


def _init_git_repo(repo_dir: Path, remote_url: str | None = None) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo_dir)], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "config", "user.name", "Test User"], check=True)
    if remote_url:
        subprocess.run(["git", "-C", str(repo_dir), "remote", "add", "origin", remote_url], check=True)
    (repo_dir / ".keep").write_text("ok\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo_dir), "add", ".keep"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", "init"], check=True)
    sha = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    subprocess.run(["git", "-C", str(repo_dir), "update-ref", "refs/remotes/origin/main", sha], check=True)
    return sha


def _build_synthetic_workspace(base: Path) -> tuple[Path, str, str]:
    ws = base / "ws"
    ws.mkdir()

    # Engine 1: shipglows-app-engine (Dart/Flutter layers, analyzer plugin, TS, shared contract, demo)
    eng_app = ws / "shipglows-app-engine"
    sha_app = _init_git_repo(eng_app, "https://user:secret_tok@github.com/org/app-engine.git")
    # Umbrella workspace root (must be skipped)
    (eng_app / "flutter").mkdir(parents=True)
    (eng_app / "flutter" / "pubspec.yaml").write_text(
        "name: _app_engine_flutter\npublish_to: 'none'\nworkspace:\n  - core/alpha_core\n",
        encoding="utf-8",
    )
    # Foundation package
    theme = eng_app / "flutter" / "foundation" / "alpha_theme"
    theme.mkdir(parents=True)
    (theme / "pubspec.yaml").write_text(
        "name: alpha_theme\n"
        "description: >\n"
        "  Shared semantic theme roles\n"
        "  and typography tokens.\n"
        "version: 1.0.0\n"
        "dependencies:\n"
        "  flutter:\n"
        "    sdk: flutter\n",
        encoding="utf-8",
    )
    # Component depending on alpha_theme
    cal = eng_app / "flutter" / "components" / "alpha_calendar"
    cal.mkdir(parents=True)
    (cal / "pubspec.yaml").write_text(
        "name: alpha_calendar\n"
        "description: |\n"
        "  Reusable calendar views and agenda widgets.\n"
        "version: 0.2.0\n"
        "dependencies:\n"
        "  flutter:\n"
        "    sdk: flutter\n"
        "  alpha_theme:\n"
        "    path: ../../foundation/alpha_theme\n",
        encoding="utf-8",
    )
    # Duplicate window package
    win_a = eng_app / "flutter" / "desktop" / "alpha_window"
    win_a.mkdir(parents=True)
    (win_a / "pubspec.yaml").write_text(
        'name: alpha_window\ndescription: "Shared custom desktop title bar."\nversion: 0.1.0\n',
        encoding="utf-8",
    )
    # Unused package
    unused = eng_app / "flutter" / "core" / "alpha_unused"
    unused.mkdir(parents=True)
    (unused / "pubspec.yaml").write_text(
        "name: alpha_unused\ndescription: Unused helper package.\nversion: 0.1.0\n",
        encoding="utf-8",
    )
    # Analyzer plugin
    ap = eng_app / "analyzer_plugins" / "alpha_lints"
    ap.mkdir(parents=True)
    (ap / "pubspec.yaml").write_text(
        "name: alpha_lints\ndescription: Accessibility lint rules.\nversion: 0.1.0\n",
        encoding="utf-8",
    )
    # Demo / gallery (excluded from default search and unused_capabilities)
    gal = eng_app / "gallery"
    gal.mkdir(parents=True)
    (gal / "pubspec.yaml").write_text(
        "name: alpha_gallery\ndescription: Calendar gallery demo.\nversion: 0.1.0\n",
        encoding="utf-8",
    )
    # Shared contract
    shared_upd = eng_app / "shared" / "updates"
    shared_upd.mkdir(parents=True)
    (shared_upd / "updates.schema.json").write_text(
        json.dumps({"title": "Updates Schema", "version": 1}),
        encoding="utf-8",
    )
    # Optional declarative sidecar for central service
    (eng_app / "shipglows.capabilities.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "capabilities": [
                    {
                        "name": "central-email-service",
                        "ecosystem": "service",
                        "layer": "service",
                        "path": ".",
                        "description": "Central double opt-in newsletter service.",
                        "keywords": ["email", "newsletter"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    # Engine 2: shipglows-astro-engine (umbrella root skipped + Astro packages + drifted contract mirror)
    eng_astro = ws / "shipglows-astro-engine"
    sha_astro = _init_git_repo(eng_astro, "git@github.com:org/astro-engine.git")
    (eng_astro / "package.json").write_text(
        json.dumps({"name": "astro-monorepo", "private": True, "workspaces": ["packages/*"]}),
        encoding="utf-8",
    )
    seo_pkg = eng_astro / "packages" / "seo"
    seo_pkg.mkdir(parents=True)
    (seo_pkg / "package.json").write_text(
        json.dumps(
            {
                "name": "@shipglows/astro-seo",
                "version": "1.0.0",
                "description": "SEO head, JSON-LD schema, breadcrumbs and sitemap.",
                "exports": {"./head": "./head.astro", "./schema": "./schema.ts"},
            }
        ),
        encoding="utf-8",
    )
    upd_pkg = eng_astro / "packages" / "updates"
    (upd_pkg / "contract").mkdir(parents=True)
    (upd_pkg / "package.json").write_text(
        json.dumps(
            {
                "name": "@shipglows/astro-updates",
                "version": "1.0.0",
                "description": "Product updates changelog collection and Atom feed.",
            }
        ),
        encoding="utf-8",
    )
    # Intentionally drifted mirror
    (upd_pkg / "contract" / "updates.schema.json").write_text(
        json.dumps({"title": "Updates Schema", "version": 2}),
        encoding="utf-8",
    )

    # Engine 3: shipglows-window-engine (duplicate alpha_window + orphan engine)
    eng_win = ws / "shipglows-window-engine"
    _init_git_repo(eng_win, "https://github.com/org/window-engine.git")
    win_b = eng_win / "flutter" / "alpha_window"
    win_b.mkdir(parents=True)
    (win_b / "pubspec.yaml").write_text(
        "name: alpha_window\ndescription: Standalone duplicate window chrome.\nversion: 0.1.0\n",
        encoding="utf-8",
    )

    # Engine 4: custom-py-engine discovered via shipglows.engine.json + pyproject.toml
    eng_py = ws / "custom-py-engine"
    _init_git_repo(eng_py, "https://github.com/org/custom-py-engine.git")
    (eng_py / "shipglows.engine.json").write_text(json.dumps({"slug": "py-engine"}), encoding="utf-8")
    (eng_py / "pyproject.toml").write_text(
        '[project]\nname = "alpha-py-helper"\nversion = "0.3.0"\ndescription = "Shared Python helper."\n',
        encoding="utf-8",
    )

    # Consumer project A: consumes alpha_calendar (transitive -> alpha_theme) and @shipglows/astro-seo
    proj_a = ws / "product-a"
    _init_git_repo(proj_a, "https://github.com/org/product-a.git")
    (proj_a / "shipglows_data").mkdir()
    (proj_a / "shipglows_data" / "stack.json").write_text(
        json.dumps({"schema_version": 1, "technologies": []}), encoding="utf-8"
    )
    (proj_a / "shipglows_data" / "memory").mkdir()
    (proj_a / "shipglows_data" / "memory" / "rule.md").write_text("# Rule\n", encoding="utf-8")
    (proj_a / "app").mkdir()
    (proj_a / "app" / "pubspec.yaml").write_text(
        "name: product_a_app\n"
        "dependencies:\n"
        "  alpha_calendar:\n"
        "    path: ../../shipglows-app-engine/flutter/components/alpha_calendar\n",
        encoding="utf-8",
    )
    (proj_a / "app" / "analysis_options.yaml").write_text(
        "plugins:\n  alpha_lints:\n    path: ../../shipglows-app-engine/analyzer_plugins/alpha_lints\n",
        encoding="utf-8",
    )
    (gal / "analysis_options.yaml").write_text(
        "plugins:\n  alpha_lints:\n    path: ../analyzer_plugins/alpha_lints\n", encoding="utf-8",
    )
    (proj_a / "app" / "engine-refs").write_text(f"app-engine {sha_app}\n", encoding="utf-8")
    (proj_a / "site").mkdir()
    (proj_a / "site" / "package.json").write_text(
        json.dumps(
            {
                "name": "product-a-site",
                "dependencies": {
                    "@shipglows/astro-seo": "link:../../shipglows-astro-engine/packages/seo",
                    "@shipglows/astro-updates": "link:../../shipglows-astro-engine/packages/updates",
                },
            }
        ),
        encoding="utf-8",
    )
    # Missing engine-refs on site -> pin_drift_consumers

    # Consumer project B: consumes alpha_theme directly and lacks stack.json
    proj_b = ws / "product-b"
    _init_git_repo(proj_b)
    (proj_b / "app").mkdir()
    (proj_b / "app" / "pubspec.yaml").write_text(
        "name: product_b_app\n"
        "dependencies:\n"
        "  alpha_theme:\n"
        "    path: ../../shipglows-app-engine/flutter/foundation/alpha_theme\n",
        encoding="utf-8",
    )
    (proj_b / "app" / "engine-refs").write_text(f"app-engine {'0' * 40}\n", encoding="utf-8")

    return ws, sha_app, sha_astro


class SharedCapabilitiesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.ws, self.sha_app, self.sha_astro = _build_synthetic_workspace(self.base)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_parse_pubspec_multiline_descriptions(self) -> None:
        folded = sc.parse_pubspec_fields(
            "name: pkg_a\n"
            "description: >-\n"
            "  First line\n"
            "  second line.\n"
            "version: 1.2.3\n"
        )
        self.assertEqual(folded["name"], "pkg_a")
        self.assertEqual(folded["description"], "First line second line.")

        literal = sc.parse_pubspec_fields(
            "name: pkg_b\n"
            "description: |\n"
            "  Line one.\n"
            "  Line two.\n"
        )
        self.assertEqual(literal["description"], "Line one. Line two.")

        quoted = sc.parse_pubspec_fields('name: pkg_c\ndescription: "Quoted description."\n')
        self.assertEqual(quoted["description"], "Quoted description.")

    def test_scan_covers_all_ecosystems_and_audit_findings(self) -> None:
        operator = self.ws / "shipglows-app-engine" / "app"
        (operator / "lib").mkdir(parents=True)
        (operator / "lib" / "main.dart").write_text("void main() {}", encoding="utf-8")
        (operator / "pubspec.yaml").write_text(
            "name: operator_app\ndependencies:\n  flutter:\n    sdk: flutter\n", encoding="utf-8",
        )
        with mock.patch.object(check_pins, "_git_head", return_value="a" * 40):
            reg = sc.scan_workspace(self.ws)
        app_pin = next(d for d in reg["audit"]["pin_drift_consumers"]
                       if d["project"] == "product-a" and d["surface"] == "app")
        self.assertEqual(app_pin["state"], "behind_head")
        self.assertEqual(app_pin["remote_tracking"], "current")
        self.assertEqual(reg["schema_version"], 1)
        cap_ids = {c["id"] for c in reg["capabilities"]}

        # Umbrella roots skipped
        self.assertFalse(any("_app_engine_flutter" in cid for cid in cap_ids))
        self.assertFalse(any("astro-monorepo" in cid for cid in cap_ids))

        # All expected ecosystems discovered
        self.assertIn("app-engine:flutter:alpha_theme", cap_ids)
        self.assertIn("app-engine:flutter:alpha_calendar", cap_ids)
        self.assertIn("app-engine:analyzer_plugin:alpha_lints", cap_ids)
        self.assertIn("app-engine:contract:updates", cap_ids)
        self.assertIn("app-engine:service:central-email-service", cap_ids)
        self.assertIn("astro-engine:astro:@shipglows/astro-seo", cap_ids)
        self.assertIn("py-engine:python:alpha-py-helper", cap_ids)

        # Credentials stripped from GitHub remote URL
        app_eng = next(e for e in reg["engines"] if e["slug"] == "app-engine")
        self.assertEqual(app_eng["github_repo"], "org/app-engine")
        self.assertNotIn("secret_tok", json.dumps(reg))

        # Demo flagged properly
        gal = next(c for c in reg["capabilities"] if c["name"] == "alpha_gallery")
        self.assertTrue(gal["is_demo"])

        # Audit findings
        audit = reg["audit"]
        dup_names = {d["name"] for d in audit["duplicate_capabilities"]}
        self.assertIn("alpha_window", dup_names)
        self.assertIn("window-engine", audit["orphan_engines"])
        self.assertIn("app-engine:dart:alpha_unused", audit["unused_capabilities"])
        self.assertIn("app-engine:flutter:operator_app", cap_ids)
        self.assertNotIn("app-engine:flutter:operator_app", audit["unused_capabilities"])
        self.assertNotIn("app-engine:flutter:alpha_gallery", audit["unused_capabilities"])
        self.assertEqual(len(audit["contract_mirror_drifts"]), 1)
        self.assertEqual(audit["contract_mirror_drifts"][0]["mirror_package"], "@shipglows/astro-updates")
        self.assertIn("product-b", audit["projects_missing_stack_json"])
        self.assertNotIn("product-a", audit["projects_missing_stack_json"])

        plugin = next(c for c in reg["capabilities"] if c["name"] == "alpha_lints")
        self.assertEqual(plugin["development_consumers"], ["product-a"])
        self.assertEqual(plugin["development_dependents"], [gal["id"]])
        self.assertNotIn(plugin["id"], audit["unused_capabilities"])

        # Pin drift captured
        drift_keys = {(d["project"], d["surface"], d["engine"]) for d in audit["pin_drift_consumers"]}
        self.assertIn(("product-a", "site", "astro-engine"), drift_keys)
        self.assertIn(("product-b", "app", "app-engine"), drift_keys)

    def test_no_absolute_paths_in_registry_or_index(self) -> None:
        reg = sc.scan_workspace(self.ws)
        raw_json = json.dumps(reg, ensure_ascii=False)
        raw_md = sc.render_index_markdown(reg)
        self.assertNotIn(str(self.base), raw_json)
        self.assertNotIn(str(self.base).replace("\\", "/"), raw_json)
        self.assertNotIn(str(self.base), raw_md)
        self.assertIsNone(sc._ABS_PATH_RE.search(raw_json))
        self.assertIsNone(sc._ABS_PATH_RE.search(raw_md))

    def test_bilingual_search_and_filters(self) -> None:
        reg = sc.scan_workspace(self.ws)
        fr_res = sc.search_capabilities(reg, "calendrier", lexical_only=True)
        self.assertTrue(fr_res["matches"])
        self.assertEqual(fr_res["matches"][0]["name"], "alpha_calendar")
        # Demo gallery excluded by default
        self.assertFalse(any(m["name"] == "alpha_gallery" for m in fr_res["matches"]))

        with_demo = sc.search_capabilities(reg, "calendrier", include_demos=True, lexical_only=True)
        self.assertTrue(any(m["name"] == "alpha_gallery" for m in with_demo["matches"]))

        eco_res = sc.search_capabilities(reg, "seo", ecosystem="astro", lexical_only=True)
        self.assertEqual([m["name"] for m in eco_res["matches"]], ["@shipglows/astro-seo"])

    def test_impact_transitive_and_duplicate_warning(self) -> None:
        reg = sc.scan_workspace(self.ws)
        impact = sc.compute_impact(reg, "alpha_theme")
        self.assertEqual(impact["match_count"], 1)
        entry = impact["results"][0]
        self.assertIn("app-engine:flutter:alpha_calendar", entry["direct_dependent_capabilities"])
        self.assertEqual(entry["direct_consumer_projects"], ["product-b"])
        self.assertEqual(entry["transitive_consumer_projects"], ["product-a"])
        self.assertEqual(entry["all_consumer_project_count"], 2)

        dup_impact = sc.compute_impact(reg, "alpha_window")
        self.assertEqual(dup_impact["match_count"], 2)
        self.assertTrue(dup_impact["warnings"])

    def test_sync_dry_run_check_and_private_namespace_gating(self) -> None:
        priv = self.base / "private-data"
        priv.mkdir()
        out_dir = priv / "capabilities"
        with mock.patch.dict(os.environ, {"SHIPGLOWS_PRIVATE_DATA_DIR": str(priv)}):
            # Missing manifest -> refused
            with self.assertRaises(sc.CapabilitiesError):
                sc.run_sync(workspace=self.ws, output_dir=out_dir)

            # Manifest lacking write -> refused
            (priv / ".shipglows-private-data.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "namespaces": {"capabilities": {"path": "capabilities", "retention": "durable", "operations": ["read"]}},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(sc.CapabilitiesError):
                sc.run_sync(workspace=self.ws, output_dir=out_dir)

            # Grant write -> dry-run writes nothing
            (priv / ".shipglows-private-data.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "namespaces": {"capabilities": {"path": "capabilities", "retention": "durable", "operations": ["read", "write"]}},
                    }
                ),
                encoding="utf-8",
            )
            rc_dry, _ = sc.run_sync(workspace=self.ws, output_dir=out_dir, dry_run=True)
            self.assertEqual(rc_dry, 0)
            self.assertFalse((out_dir / "registry.json").exists())

            # Check before sync -> exit 1 missing
            rc_miss, miss_res = sc.run_sync(workspace=self.ws, output_dir=out_dir, check_only=True)
            self.assertEqual(rc_miss, 1)
            self.assertEqual(miss_res["status"], "missing")

            # Real sync -> atomic files created
            rc_sync, _ = sc.run_sync(workspace=self.ws, output_dir=out_dir)
            self.assertEqual(rc_sync, 0)
            self.assertTrue((out_dir / "registry.json").is_file())
            self.assertTrue((out_dir / "index.md").is_file())

            # Check after sync -> exit 0 in_sync
            rc_chk, chk_res = sc.run_sync(workspace=self.ws, output_dir=out_dir, check_only=True)
            self.assertEqual(rc_chk, 0)
            self.assertEqual(chk_res["status"], "in_sync")

    def test_secret_and_sidecar_traversal_rejected(self) -> None:
        fake_secret = "ghp_" + "A" * 24
        with self.assertRaises(sc.CapabilitiesError):
            sc._sanitize_text(f"token is {fake_secret}", "test")
        with self.assertRaises(sc.CapabilitiesError):
            sc._validate_sidecar(
                {
                    "schema_version": 1,
                    "capabilities": [{"name": "bad", "ecosystem": "service", "path": "../escape"}],
                },
                "test-eng",
            )

    def test_symlink_escape_rejected(self) -> None:
        outside = self.base / "outside_dir"
        outside.mkdir()
        link = self.ws / "shipglows-link-engine"
        try:
            os.symlink(outside, link)
        except OSError as exc:
            self.skipTest(f"OS does not permit symlinks: {exc}")
        with self.assertRaises(sc.CapabilitiesError):
            sc._assert_contained_dir(self.ws, link, "engine shipglows-link-engine")

    def test_check_pins_merges_registry_engines_safely(self) -> None:
        priv = self.base / "priv_pins"
        cap_dir = priv / "capabilities"
        cap_dir.mkdir(parents=True)
        (cap_dir / "registry.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "engines": [{"repo_dir": "custom-extra-engine", "slug": "extra-engine"}],
                }
            ),
            encoding="utf-8",
        )
        with mock.patch.dict(os.environ, {"SHIPGLOWS_PRIVATE_DATA_DIR": str(priv)}):
            merged = check_pins.known_engine_dir_to_repo()
            self.assertEqual(merged.get("custom-extra-engine"), "extra-engine")
            self.assertEqual(merged.get("shipglows-app-engine"), "app-engine")

        # Invalid JSON falls back safely to ENGINE_DIR_TO_REPO
        (cap_dir / "registry.json").write_text("{broken", encoding="utf-8")
        with mock.patch.dict(os.environ, {"SHIPGLOWS_PRIVATE_DATA_DIR": str(priv)}):
            fallback = check_pins.known_engine_dir_to_repo()
            self.assertEqual(fallback, dict(check_pins.ENGINE_DIR_TO_REPO))

    def test_parse_pubspec_environment_sdk_ignores_flutter_dep_sdk(self) -> None:
        parsed = sc.parse_pubspec_fields(
            "name: sdk_pkg\n"
            "description: Valid package description.\n"
            "environment:\n"
            "  sdk: '^3.11.3' # pinned\n"
            "dependencies:\n"
            "  flutter:\n"
            "    sdk: flutter\n"
        )
        self.assertEqual(parsed["sdk_constraint"], "^3.11.3")

        range_sdk = sc.parse_pubspec_fields(
            "name: range_pkg\n"
            "environment:\n"
            "  sdk: '>=3.10.0 <4.0.0'\n"
        )
        self.assertEqual(range_sdk["sdk_constraint"], ">=3.10.0 <4.0.0")

        missing = sc.parse_pubspec_fields(
            "name: no_sdk_pkg\n"
            "dependencies:\n"
            "  flutter:\n"
            "    sdk: flutter\n"
        )
        self.assertEqual(missing["sdk_constraint"], "")

    def test_mechanical_quality_rules_exemptions_and_filters(self) -> None:
        def max_depth(node: object, depth: int = 0) -> int:
            if isinstance(node, dict):
                return max((max_depth(v, depth + 1) for v in node.values()), default=depth)
            if isinstance(node, list):
                return max((max_depth(v, depth + 1) for v in node), default=depth)
            return depth

        with tempfile.TemporaryDirectory() as tmp:
            qws = Path(tmp) / "ws"
            qws.mkdir()

            eng = qws / "shipglows-app-engine"
            _init_git_repo(eng, "https://github.com/org/app-engine.git")

            # 1. Dominant SDK packages (2x ^3.11.3) + clean theme package (raw color exempt)
            theme = eng / "flutter" / "foundation" / "shipglows_theme"
            (theme / "lib").mkdir(parents=True)
            (theme / "test").mkdir(parents=True)
            (theme / "pubspec.yaml").write_text(
                "name: shipglows_theme\n"
                "description: Shared semantic theme roles and palette tokens.\n"
                "version: 1.0.0\n"
                "environment:\n"
                "  sdk: ^3.11.3\n"
                "dependencies:\n"
                "  flutter:\n"
                "    sdk: flutter\n",
                encoding="utf-8",
            )
            (theme / "README.md").write_text("# shipglows_theme\n\nSemantic palette tokens for ShipGlows apps.\n", encoding="utf-8")
            (theme / "lib" / "palette.dart").write_text(
                "const c = Color(0xFF112233);\n"
                "// Semantics(header: true)\n"
                "/* WillPopScope */\n",
                encoding="utf-8",
            )
            (theme / "test" / "palette_test.dart").write_text("void main() {}\n", encoding="utf-8")

            # 2. YAML-only lint package (no dart lib files -> must NOT flag missing tests)
            lints = eng / "flutter" / "foundation" / "shipglows_lints"
            lints.mkdir(parents=True)
            (lints / "pubspec.yaml").write_text(
                "name: shipglows_lints\n"
                "description: Shared analyzer lint rules configuration.\n"
                "version: 1.0.0\n"
                "environment:\n"
                "  sdk: ^3.11.3\n",
                encoding="utf-8",
            )
            (lints / "README.md").write_text("# shipglows_lints\n\nAnalyzer rules shared across packages.\n", encoding="utf-8")

            # 3. Core package with DateTime.now() and SDK drift (^3.12.0) + missing tests
            core_pkg = eng / "flutter" / "core" / "alpha_core"
            (core_pkg / "lib").mkdir(parents=True)
            (core_pkg / "pubspec.yaml").write_text(
                "name: alpha_core\n"
                "description: Pure domain calculations for tasks.\n"
                "version: 0.1.0\n"
                "environment:\n"
                "  sdk: ^3.12.0\n",
                encoding="utf-8",
            )
            (core_pkg / "README.md").write_text("# alpha_core\n\nPure domain core package.\n", encoding="utf-8")
            (core_pkg / "lib" / "clock_bug.dart").write_text("DateTime now() => DateTime.now();\n", encoding="utf-8")

            # 4. Bad Flutter package hitting all 7 deprecations, empty catch, secure storage, raw color, missing README, missing SDK
            bad = eng / "flutter" / "features" / "alpha_bad"
            (bad / "lib").mkdir(parents=True)
            (bad / "test").mkdir(parents=True)
            (bad / "pubspec.yaml").write_text(
                "name: alpha_bad\n"
                "description: A new Flutter package project.\n"
                "version: 0.1.0\n"
                "dependencies:\n"
                "  flutter:\n"
                "    sdk: flutter\n"
                "  flutter_riverpod: ^3.5.0\n"
                "  flutter_secure_storage: ^9.0.0\n",
                encoding="utf-8",
            )
            (bad / "lib" / "bad.dart").write_text(
                "import 'dart:html';\n"
                "import 'package:js/js.dart';\n"
                "import 'package:flutter_secure_storage/flutter_secure_storage.dart';\n"
                "void f(dynamic s, dynamic v) {\n"
                "  Semantics(header: true, ignoringSemantics: true);\n"
                "  final t = s.textScaleFactor;\n"
                "  final w = s.withClampedTextScaling(maxScaleFactor: 1.2);\n"
                "  final p = WillPopScope(onWillPop: () async => true);\n"
                "  final x = v.valueOrNull;\n"
                "  try { s.deleteAll(); } catch (_) {}\n"
                "  final opt = AndroidOptions(resetOnError: true);\n"
                "  final col = Colors.red;\n"
                "  final dt = DateTime.now();\n"
                "}\n",
                encoding="utf-8",
            )
            (bad / "lib" / "unrelated_cache.dart").write_text(
                "void clearCache(dynamic cache) { cache.deleteAll(); }\n",
                encoding="utf-8",
            )
            (bad / "test" / "bad_test.dart").write_text("void main() {}\n", encoding="utf-8")

            # 5. Clean-except-exempt Flutter package: Colors.transparent, non-secure deleteAll(), malformed README
            exempt = eng / "flutter" / "features" / "alpha_exempt"
            (exempt / "lib").mkdir(parents=True)
            (exempt / "test").mkdir(parents=True)
            (exempt / "pubspec.yaml").write_text(
                "name: alpha_exempt\n"
                "description: Notification inbox controller and view.\n"
                "version: 0.1.0\n"
                "environment:\n"
                "  sdk: ^3.11.3\n"
                "dependencies:\n"
                "  flutter:\n"
                "    sdk: flutter\n",
                encoding="utf-8",
            )
            (exempt / "README.md").write_text("# alpha_exempt\n\n![badge](https://example.test/b.svg)\n", encoding="utf-8")
            (exempt / "lib" / "view.dart").write_text(
                "// /* do not swallow subsequent code\n"
                "const note = 'WillPopScope Colors.red .valueOrNull';\n"
                "const glob = 'assets/*'; const other = 'docs/*';\n"
                "final c = Colors.transparent;\n"
                "void clear(dynamic controller) { controller.deleteAll(); }\n"
                "dynamic readOpt(dynamic subject) => subject.valueOrNull;\n"
                "DateTime now() => DateTime.now();\n",
                encoding="utf-8",
            )
            (exempt / "test" / "view_test.dart").write_text("void main() {}\n", encoding="utf-8")

            # 6. Astro/TS engine: empty catch, missing tests, HTML comment ignored
            astro_eng = qws / "shipglows-astro-engine"
            _init_git_repo(astro_eng, "https://github.com/org/astro-engine.git")
            (astro_eng / "package.json").write_text(
                json.dumps({"name": "astro-root", "private": True, "workspaces": ["packages/*"]}),
                encoding="utf-8",
            )
            ts_pkg = astro_eng / "packages" / "ui"
            (ts_pkg / "src").mkdir(parents=True)
            (ts_pkg / "package.json").write_text(
                json.dumps({"name": "@shipglows/astro-ui", "version": "1.0.0", "description": "Shared Astro UI primitives and tokens."}),
                encoding="utf-8",
            )
            (ts_pkg / "README.md").write_text("# @shipglows/astro-ui\n\nShared Astro components and CSS tokens.\n", encoding="utf-8")
            (ts_pkg / "src" / "widget.astro").write_text(
                "---\n"
                "try { work(); } catch {}\n"
                "---\n"
                "<!-- catch {} -->\n",
                encoding="utf-8",
            )

            # 7. Archived engine on disk
            arch = qws / "shipglows-window-engine"
            _init_git_repo(arch, "https://github.com/org/window-engine.git")
            (arch / "README.md").write_text("# Window Engine (archived)\n\nMerged into app-engine.\n", encoding="utf-8")

            reg = sc.scan_workspace(qws)
            self.assertEqual(reg["schema_version"], 1)
            self.assertLessEqual(max_depth(reg), 6)
            self.assertIsNone(sc._ABS_PATH_RE.search(json.dumps(reg)))

            audit = reg["audit"]
            alerts = audit["quality_alerts"]
            by_pkg: dict[str, set[str]] = {}
            for a in alerts:
                key = a["package"] or a["engine"]
                by_pkg.setdefault(key, set()).add(a["code"])

            # Theme & lints are clean
            self.assertNotIn("shipglows_theme", by_pkg)
            self.assertNotIn("shipglows_lints", by_pkg)

            # Core flags DateTime.now(), missing tests, SDK drift
            self.assertTrue(
                {"dart-core-datetime-now", "package-missing-tests", "dart-sdk-constraint-drift"} <= by_pkg["alpha_core"],
                by_pkg["alpha_core"],
            )

            # Bad flags all 7 deprecations + empty catch + secure storage + raw color + hygiene (NOT core datetime)
            expected_bad = {
                "flutter-semantics-header-deprecated",
                "flutter-ignoring-semantics-removed",
                "flutter-text-scale-factor-deprecated",
                "flutter-clamped-text-scaling",
                "flutter-will-pop-scope-removed",
                "flutter-async-value-or-null-removed",
                "flutter-legacy-js-interop",
                "dart-empty-catch",
                "flutter-secure-storage-delete-all",
                "flutter-secure-storage-reset-on-error",
                "flutter-raw-color-outside-theme",
                "package-missing-readme",
                "package-malformed-summary",
                "dart-sdk-constraint-missing",
            }
            self.assertTrue(expected_bad <= by_pkg["alpha_bad"], expected_bad - by_pkg["alpha_bad"])
            self.assertNotIn("dart-core-datetime-now", by_pkg["alpha_bad"])

            # Exempt flags malformed README only (no raw color for transparent, no deleteAll, no core datetime)
            self.assertEqual(by_pkg["alpha_exempt"], {"package-malformed-summary"})

            # Astro UI flags ts-empty-catch and package-missing-tests
            self.assertEqual(by_pkg["@shipglows/astro-ui"], {"ts-empty-catch", "package-missing-tests"})

            # Archived engine surfaced
            self.assertIn("shipglows-window-engine", audit["archived_engines"])
            self.assertEqual(by_pkg["shipglows-window-engine"], {"engine-archived-on-disk"})

            # Check shipglows_app compatibility alias keys and same-file secure-storage scoping
            bad_del = next(a for a in alerts if a.get("package") == "alpha_bad" and a["code"] == "flutter-secure-storage-delete-all")
            self.assertEqual(bad_del["rule"], "flutter-secure-storage-delete-all")
            self.assertEqual(bad_del["files"], ["flutter/features/alpha_bad/lib/bad.dart"])
            self.assertEqual(reg["stats"]["critical_quality_alert_count"], reg["stats"]["quality_error_count"])
            self.assertEqual(reg["stats"]["warning_quality_alert_count"], reg["stats"]["quality_warn_count"])

            # Engine health summaries present
            eh_by_name = {e["engine"]: e for e in audit["engine_health"]}
            self.assertEqual(eh_by_name["app-engine"]["status"], "critical")
            self.assertEqual(eh_by_name["app-engine"]["dominant_dart_sdk"], "^3.11.3")
            self.assertEqual(eh_by_name["app-engine"]["warning_count"], eh_by_name["app-engine"]["warn_count"])
            self.assertEqual(eh_by_name["app-engine"]["critical_count"], eh_by_name["app-engine"]["error_count"])
            self.assertEqual(eh_by_name["app-engine"]["packages_without_tests_count"], 1)
            self.assertEqual(eh_by_name["app-engine"]["packages_without_readme_count"], 1)
            self.assertEqual(eh_by_name["astro-engine"]["status"], "warning")
            self.assertEqual(eh_by_name["shipglows-window-engine"]["status"], "archived")

            # Filtering works without mutating original registry
            orig_alert_count = len(audit["quality_alerts"])
            unfiltered = sc.build_audit_output(reg)
            self.assertEqual(len(unfiltered["audit"]["quality_alerts"]), orig_alert_count)

            sec_only = sc.build_audit_output(reg, engine="app-engine", severity="error", category="security")
            self.assertEqual(
                {a["code"] for a in sec_only["audit"]["quality_alerts"]},
                {"flutter-secure-storage-delete-all", "flutter-secure-storage-reset-on-error"},
            )
            self.assertEqual(sec_only["stats"]["quality_error_count"], 2)
            self.assertEqual(sec_only["stats"]["quality_warn_count"], 0)
            self.assertEqual(len(sec_only["audit"]["package_health"]), 1)
            self.assertEqual(len(reg["audit"]["quality_alerts"]), orig_alert_count)

            # Text and Markdown renderers include health summary
            text_out = sc._format_audit_text(unfiltered["audit"], unfiltered["stats"])
            self.assertIn("quality_alerts=", text_out)
            self.assertIn("[archived_engine] shipglows-window-engine", text_out)
            md_out = sc.render_index_markdown(reg)
            self.assertIn("## Engine Quality Health", md_out)
            self.assertIn("## Archived Engines on Disk", md_out)

    def test_package_kind_classification_and_kind_filter(self) -> None:
        def max_depth(obj: object, depth: int = 0) -> int:
            if isinstance(obj, dict):
                return max((max_depth(v, depth + 1) for v in obj.values()), default=depth)
            if isinstance(obj, list):
                return max((max_depth(v, depth + 1) for v in obj), default=depth)
            return depth

        with tempfile.TemporaryDirectory() as tmp:
            kws = Path(tmp) / "kws"
            eng = kws / "shipglows-app-engine"
            _init_git_repo(eng, "https://github.com/org/app-engine.git")

            def make_dart(rel: str, name: str, desc: str, deps: str = "") -> Path:
                d = eng / rel
                d.mkdir(parents=True, exist_ok=True)
                (d / "lib").mkdir(exist_ok=True)
                (d / "lib" / "a.dart").write_text("int ok() => 1;\n", encoding="utf-8")
                (d / "pubspec.yaml").write_text(
                    f"name: {name}\nversion: 1.0.0\ndescription: {desc}\n{deps}",
                    encoding="utf-8",
                )
                return d

            make_dart("flutter/services/shipglows_clerk_auth", "shipglows_clerk_auth", "Clerk OIDC auth.")
            make_dart("flutter/desktop/shipglows_overlay", "shipglows_overlay", "Native overlay window.")
            make_dart("flutter/core/shipglows_storage", "shipglows_storage", "S3 storage client.")
            make_dart("flutter/foundation/shipglows_theme", "shipglows_theme", "Semantic theme tokens.")
            make_dart("flutter/components/shipglows_calendar", "shipglows_calendar", "Calendar widget.")
            make_dart("flutter/core/shipglows_daily_quotes", "shipglows_daily_quotes", "A vetted bank of short daily quotes.")
            make_dart("flutter/core/shipglows_emojis", "shipglows_emojis", "Shared emoji bank.")
            make_dart("flutter/core/custom_word_bank", "custom_word_bank", "A static bank of prompts for users.")
            make_dart("flutter/foundation/shipglows_lints", "shipglows_lints", "Shared analyzer lints.")
            make_dart("analyzer_plugins/shipglows_a11y_lints", "shipglows_a11y_lints", "A11y lint plugin.")
            make_dart("gallery", "shipglows_gallery", "Showcase gallery demo.")
            native_dir = make_dart("flutter/components/custom_native_box", "custom_native_box", "Box with C++ bridge.")
            (native_dir / "windows").mkdir(exist_ok=True)
            (native_dir / "windows" / "bridge.cpp").write_text("int x = 0;\n", encoding="utf-8")

            shared_dir = eng / "shared" / "updates"
            shared_dir.mkdir(parents=True)
            (shared_dir / "updates.schema.json").write_text('{"title":"Updates"}\n', encoding="utf-8")

            (eng / "shipglows.capabilities.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "capabilities": [{
                        "name": "override_bank",
                        "ecosystem": "dart",
                        "path": "shared/override",
                        "description": "Explicitly overridden static bank.",
                        "package_kind": "data_bank",
                    }],
                }),
                encoding="utf-8",
            )

            astro = kws / "shipglows-astro-engine"
            _init_git_repo(astro, "https://github.com/org/astro-engine.git")
            for sub, pkg, desc in (
                ("packages/email", "@shipglows/astro-email", "Email signup and CSP."),
                ("packages/ui", "@shipglows/astro-ui", "Shared Astro UI tokens."),
            ):
                pdir = astro / sub
                (pdir / "src").mkdir(parents=True)
                (pdir / "src" / "index.ts").write_text("export const ok = true;\n", encoding="utf-8")
                (pdir / "package.json").write_text(
                    json.dumps({"name": pkg, "version": "1.0.0", "description": desc}),
                    encoding="utf-8",
                )

            reg = sc.scan_workspace(kws)
            self.assertLessEqual(max_depth(reg), 6)
            self.assertIsNone(sc._ABS_PATH_RE.search(json.dumps(reg)))

            by_name = {c["name"]: c for c in reg["capabilities"]}
            for critical_name in (
                "shipglows_clerk_auth",
                "shipglows_overlay",
                "shipglows_storage",
                "custom_native_box",
                "@shipglows/astro-email",
            ):
                self.assertEqual(by_name[critical_name]["package_kind"], "critical_code", critical_name)
                self.assertEqual(by_name[critical_name]["audit_profile"], "security_reliability")
                self.assertTrue(by_name[critical_name]["security_audit_required"])

            for ui_name in ("shipglows_theme", "shipglows_calendar", "@shipglows/astro-ui"):
                self.assertEqual(by_name[ui_name]["package_kind"], "ui_interface", ui_name)
                self.assertEqual(by_name[ui_name]["audit_profile"], "ui_quality")
                self.assertFalse(by_name[ui_name]["security_audit_required"])

            for bank_name in ("shipglows_daily_quotes", "shipglows_emojis", "custom_word_bank", "override_bank"):
                self.assertEqual(by_name[bank_name]["package_kind"], "data_bank", bank_name)
                self.assertEqual(by_name[bank_name]["audit_profile"], "content_hygiene")
                self.assertFalse(by_name[bank_name]["security_audit_required"])

            for tool_name in ("shipglows_lints", "shipglows_a11y_lints", "updates", "shipglows_gallery"):
                self.assertEqual(by_name[tool_name]["package_kind"], "contract_tooling", tool_name)
                self.assertEqual(by_name[tool_name]["audit_profile"], "contract_tooling")
                self.assertFalse(by_name[tool_name]["security_audit_required"])

            orig_pkgs = len(reg["audit"]["package_health"])
            filtered = sc.build_audit_output(reg, kind="critical_code")
            self.assertEqual(len(reg["audit"]["package_health"]), orig_pkgs)
            self.assertTrue(filtered["audit"]["package_health"])
            self.assertTrue(all(p["package_kind"] == "critical_code" for p in filtered["audit"]["package_health"]))
            self.assertEqual(filtered["stats"]["data_bank_package_count"], 0)
            self.assertEqual(filtered["stats"]["ui_interface_package_count"], 0)
            self.assertEqual(filtered["stats"]["contract_tooling_package_count"], 0)
            self.assertEqual(filtered["stats"]["critical_code_package_count"], len(filtered["audit"]["package_health"]))
            self.assertEqual(filtered["audit"]["archived_engines"], [])

            with self.assertRaises(sc.CapabilitiesError):
                sc.build_audit_output(reg, kind="unknown_kind")

            with self.assertRaises(sc.CapabilitiesError):
                sc._validate_sidecar(
                    {
                        "schema_version": 1,
                        "capabilities": [{"name": "bad", "package_kind": "bogus"}],
                    },
                    "demo-engine",
                )

            md = sc.render_index_markdown(reg)
            self.assertIn("Package kinds (non-demo):", md)
            self.assertIn("| Name | Ecosystem | Layer | Kind | Consumers | Role |", md)


if __name__ == "__main__":
    unittest.main()
