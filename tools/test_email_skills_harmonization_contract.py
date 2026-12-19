#!/usr/bin/env python3
"""Contract checks verifying ShipGlows skills and playbooks align on @shipglows/astro-email."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class EmailSkillsHarmonizationContractTests(unittest.TestCase):
    def test_owner_skill_and_alias_stay_aligned(self) -> None:
        for rel in (
            "skills/202-sg-emailing/SKILL.md",
            "skills/emailing/SKILL.md",
        ):
            text = _read(rel)
            for marker in (
                "newsletter-components-playbook.md",
                "identity-consent-access-contract.md",
                "@shipglows/astro-email",
                "shipglows-email-audit",
            ):
                self.assertIn(marker, text, f"{rel} missing {marker!r}")
            self.assertNotIn("resend-first-platform-standard.md", text, rel)

    def test_email_core_docs_and_astro_references_align(self) -> None:
        for rel in (
            "skills/202-sg-emailing/references/postmark-first-platform-standard.md",
            "skills/202-sg-emailing/references/newsletter-components-playbook.md",
            "skills/references/email-work-routing.md",
            "skills/references/astro-site-playbook.md",
            "skills/app-blueprints/astro-public-site/blueprint.md",
            "skills/references/client-measurement-clis.md",
        ):
            text = _read(rel)
            self.assertIn("@shipglows/astro-email", text, rel)
            self.assertIn("shipglows-email-audit", text, rel)

        for rel in (
            "skills/202-sg-emailing/references/postmark-first-platform-standard.md",
            "skills/202-sg-emailing/references/newsletter-components-playbook.md",
            "skills/references/astro-site-playbook.md",
            "skills/app-blueprints/astro-public-site/blueprint.md",
        ):
            text = _read(rel)
            for marker in (
                "resolveNewsletterConfig",
                "NewsletterSection",
                "shipglowsEmailGate",
            ):
                self.assertIn(marker, text, f"{rel} missing {marker!r}")

        clis_text = _read("skills/references/client-measurement-clis.md")
        email_section = clis_text.split("## Deterministic Newsletter & Central Email Audit", 1)[1].split(
            "## ", 1
        )[0]
        self.assertIn("sg-content", email_section)
        self.assertNotIn("sg-marketing", email_section)

    def test_audit_deploy_marketing_and_launch_docs_reference_email_audit(self) -> None:
        for rel in (
            "skills/002-sg-maintain/references/maintenance-playbooks.md",
            "skills/010-sg-technical/references/technical-project-audit.md",
            "skills/004-sg-deploy/references/release-confidence-workflow.md",
            "skills/009-sg-marketing/references/gtm-audit-playbook.md",
            "skills/references/pre-gtm-launch-readiness-gate.md",
            "shipglows_data/workflow/checklists/site-launch-checklist.md",
        ):
            text = _read(rel)
            self.assertIn("shipglows-email-audit", text, rel)
            self.assertIn("@shipglows/astro-email", text, rel)

    def test_code_docs_map_registers_email_audit_and_contract(self) -> None:
        text = _read("shipglows_data/technical/code-docs-map.md")
        self.assertIn("tools/shipglows_email_audit.py", text)
        self.assertIn("tools/test_email_skills_harmonization_contract.py", text)


if __name__ == "__main__":
    unittest.main()
