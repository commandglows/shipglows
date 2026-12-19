#!/usr/bin/env python3
"""Contract checks verifying ShipGlows skills, playbooks, blueprints, and checklists align on product lifecycle."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class ProductLifecycleSkillsHarmonizationContractTests(unittest.TestCase):
    def test_astro_and_content_references_and_blueprint_are_aligned(self) -> None:
        for rel in (
            "skills/references/astro-site-playbook.md",
            "skills/references/content-tree-model.md",
            "skills/app-blueprints/astro-public-site/blueprint.md",
        ):
            text = _read(rel)
            for marker in (
                "@shipglows/astro-updates",
                "@shipglows/astro-roadmap",
                "shipglowsProductLifecycleGate",
                "includeUpdatesCors",
                "includeRoadmapCors",
                "shipglows-product-audit",
            ):
                self.assertIn(marker, text, f"{rel} missing {marker!r}")

    def test_flutter_playbook_and_blueprint_reference_unified_facade(self) -> None:
        for rel in (
            "skills/references/flutter-engineering-playbook.md",
            "skills/app-blueprints/flutter-crud-content/blueprint.md",
        ):
            text = _read(rel)
            for marker in (
                "shipglows_product_lifecycle",
                "ShipglowsProductLifecycle",
                "shipglows-product-audit",
            ):
                self.assertIn(marker, text, f"{rel} missing {marker!r}")

    def test_lifecycle_audit_and_governance_skills_reference_product_audit_cli(self) -> None:
        for rel in (
            "skills/008-sg-customer/references/customer-audit-playbook.md",
            "skills/304-sg-changelog/SKILL.md",
            "skills/004-sg-deploy/references/release-confidence-workflow.md",
            "skills/002-sg-maintain/references/maintenance-playbooks.md",
            "skills/010-sg-technical/references/technical-project-audit.md",
            "skills/010-sg-technical/references/technical-global-audit.md",
            "skills/602-sg-platform-parity/references/platform-parity-matrix.md",
            "skills/references/context-history-and-head.md",
            "skills/references/documentation-reflection-gate.md",
            "shipglows_data/workflow/checklists/site-launch-checklist.md",
        ):
            text = _read(rel)
            self.assertIn("shipglows-product-audit", text, rel)

    def test_triage_skill_and_docs_cover_comment_moderation(self) -> None:
        customer = _read("skills/008-sg-customer/SKILL.md")
        self.assertIn("pending comments", customer)
        for rel in (
            "skills/references/product-feedback-triage.md",
            "shipglows_data/technical/product-feedback-triage.md",
        ):
            text = _read(rel)
            for action in ("approve-comment", "reject-comment", "delete-comment", "team-comment"):
                self.assertIn(action, text, f"{rel} missing {action!r}")

    def test_code_docs_map_registers_product_audit_and_harmonization_test(self) -> None:
        text = _read("shipglows_data/technical/code-docs-map.md")
        self.assertIn("tools/shipglows_product_audit.py", text)
        self.assertIn("tools/test_product_lifecycle_skills_harmonization_contract.py", text)
        self.assertIn("triageListComments", text)


if __name__ == "__main__":
    unittest.main()
