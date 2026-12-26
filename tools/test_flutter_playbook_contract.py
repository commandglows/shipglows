#!/usr/bin/env python3
"""Contract checks for updated Flutter and Dart playbooks (late-2026 / 3.47 -> 3.50 transition)."""

from __future__ import annotations

from pathlib import Path
import unittest

from tools import shipglows_metadata_lint


ROOT = Path(__file__).resolve().parents[1]
FLUTTER_ENG = ROOT / "skills/references/flutter-engineering-playbook.md"
FLUTTER_QA = ROOT / "skills/references/flutter-quality-playbook.md"
FLUTTER_PLATFORM = ROOT / "shipglows_data/technical/external-platforms/flutter.md"
DART_PLATFORM = ROOT / "shipglows_data/technical/external-platforms/dart.md"


class FlutterPlaybookContractTests(unittest.TestCase):
    def test_metadata_lint_passes_on_all_four_documents(self) -> None:
        for path in (FLUTTER_ENG, FLUTTER_QA, FLUTTER_PLATFORM, DART_PLATFORM):
            with self.subTest(path=str(path.relative_to(ROOT))):
                fields, initial_errors = shipglows_metadata_lint.read_frontmatter(path)
                errors = shipglows_metadata_lint.validate(path, fields, initial_errors)
                self.assertEqual([], errors, f"{path}: {errors}")

    def test_flutter_engineering_playbook_covers_2026_rules_and_fixes_stale_lint_claim(self) -> None:
        text = FLUTTER_ENG.read_text(encoding="utf-8")
        for marker in (
            "material_ui",
            "MaterialUiCompatibilityBridge",
            "ffigen",
            "jnigen",
            "--web-content-hash",
            "--no-deprecated-js-interop",
            "primary constructors",
            "dart migrate",
            "ProviderDisposedException",
            "ScrollCacheExtent",
            "useLogicalCacheSize",
            "FE-BOOT-11",
            "FLUTTER-ENG-004",
        ):
            self.assertIn(marker, text, marker)
        self.assertNotIn("Lint and analyze do not run automatically", text)

    def test_flutter_quality_playbook_covers_2026_rules_and_fixes_stale_claims(self) -> None:
        text = FLUTTER_QA.read_text(encoding="utf-8")
        for marker in (
            "ProviderContainer.test",
            "headingLevel",
            "reduceMotion",
            "Widget Previews",
            "viewport-fit=cover",
            "Swift Package Manager",
        ):
            self.assertIn(marker, text, marker)
        self.assertNotIn("iOS-only and always false on Android", text)
        self.assertNotIn("No builds unless the operator asks", text)

    def test_external_platform_notes_have_required_sections_and_2026_baselines(self) -> None:
        flutter_text = FLUTTER_PLATFORM.read_text(encoding="utf-8")
        for marker in (
            "3.50",
            "9.1.1",
            "9.3.1",
            "material_ui",
            "Freshness Gate Use",
            "ShipGlows Decision Rules",
            "Security Notes",
            "Maintenance Rule",
        ):
            self.assertIn(marker, flutter_text, marker)

        dart_text = DART_PLATFORM.read_text(encoding="utf-8")
        for marker in (
            "3.14",
            "primary constructors",
            "dot shorthands",
            "dart migrate",
            "analysis_server_plugin",
            "Freshness Gate Use",
            "ShipGlows Decision Rules",
            "Maintenance Rule",
        ):
            self.assertIn(marker, dart_text, marker)


if __name__ == "__main__":
    unittest.main()
