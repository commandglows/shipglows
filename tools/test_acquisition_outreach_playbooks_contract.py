#!/usr/bin/env python3
"""Contract checks for conditional acquisition & outreach operational playbooks (O1)."""

from __future__ import annotations

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]

EDITORIAL_PR_REF = ROOT / "skills" / "references" / "editorial-pr-and-authority-outreach-playbook.md"
DIRECT_PAID_REF = ROOT / "skills" / "references" / "direct-acquisition-communities-and-paid-playbook.md"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class AcquisitionOutreachPlaybooksContractTests(unittest.TestCase):
    def test_playbooks_exist_are_active_technical_guidelines_and_do_not_chain(self) -> None:
        sibling_ref_re = re.compile(r"skills/0\d{2}-[^/\s]+/references/[^`\s]+\.md")
        pairs = (
            (EDITORIAL_PR_REF, "direct-acquisition-communities-and-paid-playbook.md"),
            (DIRECT_PAID_REF, "editorial-pr-and-authority-outreach-playbook.md"),
        )
        for path, peer_name in pairs:
            self.assertTrue(path.is_file(), f"missing shared playbook: {path}")
            text = path.read_text(encoding="utf-8")
            self.assertIn("artifact: technical_guidelines", text, path.name)
            self.assertIn("status: active", text, path.name)
            self.assertIn("Direct conditional leaf; it chains to no skill-local sibling references.", text, path.name)
            body = text.split("\n---\n", 1)[1]
            self.assertIsNone(sibling_ref_re.search(body), f"sibling chaining found in {path.name}")
            self.assertNotIn(peer_name, text, f"cross-leaf reference found in {path.name}")

    def test_editorial_pr_and_authority_playbook_covers_all_required_levers_and_guardrails(self) -> None:
        text = EDITORIAL_PR_REF.read_text(encoding="utf-8")
        for marker in (
            "Offer-Before-Growth",
            "offer-and-gtm-growth-doctrine.md",
            "pre-gtm-launch-readiness-gate.md",
            "claim-register.md",
            "public-author-and-social-identity-contract.md",
            "Draft-only / Human-send rule",
            "Listicle & Comparison-Article Outreach",
            "Identify real authors/editors",
            "one single short hand-written email",
            "free product access",
            "10-minute founder walkthrough call",
            "Zero mass blasting & zero aggressive follow-up",
            "Reactive PR & Journalist Queries",
            "HARO",
            "Featured",
            "SOS",
            "Press Ranger Pro + MCP",
            "drafts only",
            "human-only send/submission",
            "Podcast Guesting & Founder Interviews",
            "2–3 concrete angles",
            "Directories, Comparators, Alternative Pages & Niche Newsletter Partnerships",
            "Alternative to X",
            "affiliate-programs.md",
            "Press Release & Newswire Guardrails",
            "nofollow",
            "Wholesale PR",
            "AIWire",
            "Market & Language Fit Gate",
            "Claiire",
            "NoCocaine",
            "WIP-3",
            "Kill / Improve / Keep",
            "never automate cold pitches",
        ):
            self.assertIn(marker, text, f"editorial PR playbook missing {marker!r}")

    def test_direct_acquisition_communities_and_paid_playbook_covers_all_required_levers_and_guardrails(self) -> None:
        text = DIRECT_PAID_REF.read_text(encoding="utf-8")
        for marker in (
            "offer-and-gtm-growth-doctrine.md",
            "pre-gtm-launch-readiness-gate.md",
            "Human-only sends, posts, and spend",
            "Ethical 1-to-1 Prospecting",
            "202-sg-emailing",
            "Warm triggers before cold outreach",
            "claim-register.md",
            "FR/EU RGPD",
            "opt-out",
            "Community Launches & Seeding",
            "Value-first seeding",
            "zero astroturfing",
            "Claiire",
            "NoCocaine",
            "Referral & Affiliate Loops",
            "first_success",
            "affiliate-programs.md",
            "Paid Acquisition Test Cards & Landing Readiness Guardrails",
            "Mandatory Paid Test Card",
            "1 `changed_variable`",
            "Hard spend cap & window",
            "UTM -> signup -> first_success -> purchase",
            "Stop-loss thresholds",
            "WIP-3",
            "Kill / Improve / Keep",
            "automate proven winners ONLY",
        ):
            self.assertIn(marker, text, f"direct/paid playbook missing {marker!r}")

    def test_owner_surfaces_wire_conditional_playbooks_within_marketing_and_budget_contracts(self) -> None:
        expectations = {
            "skills/009-sg-marketing/SKILL.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
                'argument-hint: "<market|gtm|copy|copywriting> <target> | audit <gtm|copy|copywriting> <target> | help"',
            ),
            "skills/009-sg-marketing/references/gtm-audit-playbook.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
                "Press Ranger Pro MCP",
                "draft-only and human-executed",
            ),
            "skills/references/operator-roles/traffic-manager.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
                "draft-only and operator-approved",
            ),
            "skills/406-sg-seo/references/seo-ai-visibility-review.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "nofollow",
                "read-only",
            ),
            "skills/406-sg-seo/references/seo-project-audit.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "read-only",
            ),
            "skills/202-sg-emailing/SKILL.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
                "009-sg-marketing gtm",
            ),
            "skills/emailing/SKILL.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
                "009-sg-marketing gtm",
            ),
            "skills/references/content-owner-handoffs.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
            ),
            "skills/references/entrypoint-routing.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
            ),
            "shipglows_data/workflow/playbooks/marketing-go-to-market-readiness-playbook.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
                "nofollow",
            ),
            "shipglows_data/workflow/checklists/marketing-go-to-market-readiness-checklist.md": (
                "marketing-outreach-guardrails",
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
            ),
            "templates/gtm_context.md": (
                "editorial-pr-and-authority-outreach-playbook.md",
                "direct-acquisition-communities-and-paid-playbook.md",
            ),
        }
        for rel, markers in expectations.items():
            text = read(rel)
            for marker in markers:
                self.assertIn(marker, text, f"{rel} missing {marker!r}")

    def test_009_sg_marketing_skill_body_stays_under_9000_char_cap(self) -> None:
        raw = read("skills/009-sg-marketing/SKILL.md").replace("\r\n", "\n")
        self.assertLessEqual(len(raw), 9000, f"009-sg-marketing SKILL.md exceeds 9000 chars ({len(raw)})")


if __name__ == "__main__":
    unittest.main()
