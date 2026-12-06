#!/usr/bin/env python3
"""Contract checks for AI-Native Product/Build/Growth playbook integration."""

from __future__ import annotations

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]

NEW_REFS = (
    ROOT / "skills" / "references" / "offer-and-gtm-growth-doctrine.md",
    ROOT / "skills" / "references" / "pre-gtm-launch-readiness-gate.md",
    ROOT / "skills" / "references" / "pre-build-prototype-and-dogfooding-gate.md",
)


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class MarketingGtmPlaybookIntegrationContractTests(unittest.TestCase):
    def test_new_shared_references_exist_are_active_and_do_not_chain(self) -> None:
        sibling_ref_re = re.compile(r"skills/0\d{2}-[^/\s]+/references/[^`\s]+\.md")
        for path in NEW_REFS:
            self.assertTrue(path.is_file(), f"missing shared reference: {path}")
            text = path.read_text(encoding="utf-8")
            self.assertIn("artifact: technical_guidelines", text, path.name)
            self.assertIn("status: active", text, path.name)
            self.assertIn("Direct conditional leaf", text, path.name)
            body = text.split("\n---\n", 1)[1]
            self.assertIsNone(sibling_ref_re.search(body), f"chaining found in body of {path.name}")

    def test_offer_and_gtm_growth_doctrine_covers_all_required_pillars(self) -> None:
        text = read("skills/references/offer-and-gtm-growth-doctrine.md")
        for marker in (
            "Offer-Before-Growth Gate",
            "Customer (ICP)",
            "Pain",
            "Outcome (`Outcomes > Features`)",
            "Mechanism",
            "Guarantee",
            "Proof & Pilot Strategy",
            "ROI-Anchored Pricing",
            "AI-compounding",
            "offer-gate: incomplete (soft-blocked)",
            "Product-Channel + Founder-Channel Fit",
            "1 primary channel",
            "30-day action plan",
            "Micro-Creators Acquisition Protocol",
            "warm-up",
            "personalized DM",
            "dedicated tracked signup/affiliate link",
            "free tools",
            "WIP-3",
            "Kill / Improve / Keep",
            "Automate proven winners ONLY",
            "contentglows",
            "propose_growth_experiment",
        ):
            self.assertIn(marker, text)

    def test_pre_gtm_and_pre_build_gates_cover_required_pillars_and_soft_locks(self) -> None:
        pre_gtm = read("skills/references/pre-gtm-launch-readiness-gate.md")
        for marker in (
            "Offer, Claims & Legal Coherence",
            "Real Payment & Fulfillment Proof",
            "Clean-Slate Real Customer Smoke Test",
            "Live Analytics & Funnel Verification",
            "Observability, Runtime & Indexation Readiness",
            "pre-gtm: ready",
            "pre-gtm: incomplete (soft-blocked)",
            "explicitly overrides the lock",
        ):
            self.assertIn(marker, pre_gtm)

        pre_build = read("skills/references/pre-build-prototype-and-dogfooding-gate.md")
        for marker in (
            "Real Copy Before Build",
            "Lorem ipsum",
            "Lightweight Prototype Validation",
            "pre-build-prototype: incomplete (soft-blocked)",
            "Milestone Dogfooding Gate",
            "Stage-Aligned Security Checkpoints",
        ):
            self.assertIn(marker, pre_build)

    def test_owner_playbooks_templates_and_router_wire_the_new_gates(self) -> None:
        expectations = {
            "skills/009-sg-marketing/SKILL.md": (
                "offer-and-gtm-growth-doctrine.md",
                "pre-gtm-launch-readiness-gate.md",
            ),
            "skills/009-sg-marketing/references/market-study-playbook.md": (
                "AI-compounding",
                "offer-and-gtm-growth-doctrine.md",
            ),
            "skills/009-sg-marketing/references/gtm-audit-playbook.md": (
                "Offer-Before-Growth Gate",
                "1 primary channel",
                "WIP-3",
                "Kill / Improve / Keep",
                "pre-gtm-launch-readiness-gate.md",
            ),
            "skills/009-sg-marketing/references/copywriting-audit-playbook.md": (
                "offer-and-gtm-growth-doctrine.md",
                "offer-gate: incomplete (soft-blocked)",
            ),
            "skills/references/operator-roles/traffic-manager.md": (
                "offer-and-gtm-growth-doctrine.md",
                "pre-gtm-launch-readiness-gate.md",
                "30-day action plan",
            ),
            "templates/gtm_context.md": (
                "7-component Offer",
                "1 primary channel",
                "WIP-3",
                "## Pre-GTM Readiness",
            ),
            "shipglows_data/workflow/playbooks/marketing-go-to-market-readiness-playbook.md": (
                "Offer-Before-Growth Gate",
                "Pre-GTM Readiness Gate",
                "WIP-3",
                "Kill / Improve / Keep",
            ),
            "shipglows_data/workflow/checklists/marketing-go-to-market-readiness-checklist.md": (
                "marketing-pre-gtm",
                "WIP-3",
                "Kill / Improve / Keep",
            ),
            "skills/004-sg-deploy/references/release-confidence-workflow.md": (
                "pre-gtm-launch-readiness-gate.md",
                "pre-gtm: incomplete (soft-blocked)",
            ),
            "skills/004-sg-deploy/references/release-proof-routing.md": (
                "Pre-GTM Customer Smoke Test",
                "pre-gtm-launch-readiness-gate.md",
            ),
            "skills/406-sg-seo/references/seo-ai-visibility-review.md": (
                "Free-Tool Acquisition Assets",
                "offer-and-gtm-growth-doctrine.md",
            ),
            "skills/406-sg-seo/references/seo-project-audit.md": (
                "free-tool",
                "offer-and-gtm-growth-doctrine.md",
            ),
            "skills/007-sg-content/references/content-governance-and-quality.md": (
                "Offer-Before-Growth Gate",
                "ContentGlows",
            ),
            "skills/references/content-owner-handoffs.md": (
                "ContentGlows",
                "offer-and-gtm-growth-doctrine.md",
            ),
            "skills/001-sg-build/references/build-greenfield-route.md": (
                "pre-build-prototype-and-dogfooding-gate.md",
                "offer-and-gtm-growth-doctrine.md",
            ),
            "skills/001-sg-build/references/build-readiness-route.md": (
                "pre-build-prototype-and-dogfooding-gate.md",
                "dogfooding",
            ),
            "skills/001-sg-build/references/build-delivery-route.md": (
                "dogfooding",
                "pre-gtm-launch-readiness-gate.md",
            ),
            "skills/006-sg-design/references/design-lifecycle-routing.md": (
                "pre-build-prototype-and-dogfooding-gate.md",
                "pre-build-prototype: incomplete (soft-blocked)",
            ),
            "skills/008-sg-customer/references/customer-flow-playbook.md": (
                "pre-build-prototype-and-dogfooding-gate.md",
                "dogfooding",
            ),
            "skills/008-sg-customer/references/onboarding-playbook.md": (
                "pre-gtm-launch-readiness-gate.md",
            ),
            "skills/011-sg-pilotage/references/priorities-playbook.md": (
                "## WIP-3 Focus Guard",
                "offer-and-gtm-growth-doctrine.md",
            ),
            "skills/011-sg-pilotage/references/review-playbook.md": (
                "## Kill / Improve / Keep Decision Grid",
                "automate proven winners ONLY",
            ),
            "skills/references/entrypoint-routing.md": (
                "### Product-To-Growth Stage Compass",
                "offer-and-gtm-growth-doctrine.md",
                "pre-gtm-launch-readiness-gate.md",
                "pre-build-prototype-and-dogfooding-gate.md",
            ),
            "shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md": (
                "pre-gtm-launch-readiness-gate.md",
                "UTM -> signup -> first_success -> conversion/purchase",
            ),
        }
        for rel, markers in expectations.items():
            text = read(rel)
            for marker in markers:
                self.assertIn(marker, text, f"{rel} missing {marker!r}")

    def test_site_launch_playbook_removes_hardcoded_claude_paths(self) -> None:
        text = read("shipglows_data/workflow/playbooks/site-launch-playbook.md")
        self.assertNotIn("/home/claude/shipglows/", text)
        self.assertIn("pre-gtm-launch-readiness-gate.md", text)


if __name__ == "__main__":
    unittest.main()
