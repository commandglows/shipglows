#!/usr/bin/env python3
"""Contract checks verifying ShipGlows skills and playbooks align on @shipglows/astro-analytics."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class AnalyticsSkillsHarmonizationContractTests(unittest.TestCase):
    def test_analytics_playbook_and_checklist_are_active_and_aligned(self) -> None:
        for rel in (
            "shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md",
            "shipglows_data/workflow/checklists/analytics-measurement-readiness-and-quality-checklist.md",
        ):
            text = _read(rel)
            self.assertIn("status: active", text, rel)
            for marker in (
                "@shipglows/astro-analytics",
                "AnalyticsOptOut",
                "data-sg-checkout",
                "shipglows-analytics-audit",
                "api.contentglows.com",
            ):
                self.assertIn(marker, text, f"{rel} missing {marker!r}")

    def test_audit_and_launch_skills_reference_analytics_audit_cli(self) -> None:
        for rel in (
            "skills/406-sg-seo/references/seo-audit-protocol.md",
            "skills/406-sg-seo/references/seo-project-audit.md",
            "skills/010-sg-technical/references/technical-project-audit.md",
            "skills/002-sg-maintain/references/maintenance-playbooks.md",
            "skills/009-sg-marketing/references/gtm-audit-playbook.md",
            "skills/references/pre-gtm-launch-readiness-gate.md",
            "shipglows_data/workflow/checklists/site-launch-checklist.md",
            "skills/004-sg-deploy/references/release-confidence-workflow.md",
        ):
            text = _read(rel)
            self.assertIn("shipglows-analytics-audit", text, rel)

    def test_vercel_policies_forbid_web_analytics_duplicate_on_astro_sites(self) -> None:
        for rel in (
            "skills/references/vercel-cost-conscious-operations.md",
            "skills/references/project-development-mode.md",
            "skills/002-sg-maintain/references/maintenance-playbooks.md",
            "skills/004-sg-deploy/references/release-confidence-workflow.md",
        ):
            text = _read(rel)
            self.assertIn("@shipglows/astro-analytics", text, rel)
            self.assertIn("Speed Insights", text, rel)
            self.assertRegex(
                text,
                r"(?i)(?:never|do not)\s+(?:enable|recommend|add)\s+Vercel Web Analytics",
                f"{rel} must forbid Vercel Web Analytics on Astro sites",
            )

    def test_code_docs_map_registers_analytics_audit(self) -> None:
        text = _read("shipglows_data/technical/code-docs-map.md")
        self.assertIn("tools/shipglows_analytics_audit.py", text)


if __name__ == "__main__":
    unittest.main()
