#!/usr/bin/env python3
"""Contract checks for updated Astro playbooks, platform note, specialist, and blueprint (Astro 7.5.3 / Vercel v12)."""

from __future__ import annotations

from pathlib import Path
import unittest

from tools import shipglows_metadata_lint


ROOT = Path(__file__).resolve().parents[1]
ASTRO_PLAYBOOK = ROOT / "skills/references/astro-site-playbook.md"
ASTRO_PLATFORM = ROOT / "shipglows_data/technical/external-platforms/astro.md"
ASTRO_SPECIALIST = ROOT / "skills/references/operator-roles/astro-specialist.md"
ASTRO_BLUEPRINT = ROOT / "skills/app-blueprints/astro-public-site/blueprint.md"


class AstroPlaybookContractTests(unittest.TestCase):
    def test_metadata_lint_passes_on_artifact_documents(self) -> None:
        for path in (ASTRO_PLAYBOOK, ASTRO_PLATFORM, ASTRO_SPECIALIST):
            with self.subTest(path=str(path.relative_to(ROOT))):
                fields, initial_errors = shipglows_metadata_lint.read_frontmatter(path)
                errors = shipglows_metadata_lint.validate(path, fields, initial_errors)
                self.assertEqual([], errors, f"{path}: {errors}")

    def test_astro_site_playbook_covers_astro_75_vercel_12_and_fixes_stale_claims(self) -> None:
        text = ASTRO_PLAYBOOK.read_text(encoding="utf-8")
        for marker in (
            "7.5.3",
            "12.0.3",
            "22.22.0",
            "nodejs26.x",
            "session: false",
            "security.allowedDomains",
            "strict-dynamic",
            "script-src-elem",
            "experimental_AstroContainer",
            "getViteConfig",
            "createSatteriMarkdownProcessor",
            "experimental.incrementalBuild",
            "experimental.parallelPrerender",
            "serverIslands.routePrefix",
            "VERCEL_SKEW_PROTECTION_ENABLED",
        ):
            self.assertIn(marker, text, marker)
        for stale in (
            "the older ViewTransitions name is unverified in this pass",
            "that assertion runs only when the operator asks for a build",
            "CSP proof needs a build or hosted preview, which requires operator approval",
            "the operator must approve a build or preview",
        ):
            self.assertNotIn(stale, text, stale)

    def test_external_platform_specialist_and_blueprint_stay_aligned(self) -> None:
        platform_text = ASTRO_PLATFORM.read_text(encoding="utf-8")
        for marker in (
            "7.5.3",
            "12.0.3",
            "22.22.0",
            "nodejs26.x",
            "session: false",
            "security.allowedDomains",
            "experimental_AstroContainer",
            "Freshness Gate Use",
            "ShipGlows Decision Rules",
            "Security Notes",
            "Maintenance Rule",
        ):
            self.assertIn(marker, platform_text, marker)

        specialist_text = ASTRO_SPECIALIST.read_text(encoding="utf-8")
        for marker in (
            "astro-site-playbook.md",
            "astro-public-site/blueprint.md",
            "performance-audit-playbook.md",
        ):
            self.assertIn(marker, specialist_text, marker)

        blueprint_text = ASTRO_BLUEPRINT.read_text(encoding="utf-8")
        for marker in ("7.5.3", "12.0.3", "24.x", "session: false"):
            self.assertIn(marker, blueprint_text, marker)


if __name__ == "__main__":
    unittest.main()
