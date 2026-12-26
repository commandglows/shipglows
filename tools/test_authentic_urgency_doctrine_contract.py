#!/usr/bin/env python3
"""Contract checks for the shared authentic urgency doctrine."""

from __future__ import annotations

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
DOCTRINE = ROOT / "skills" / "references" / "authentic-urgency-doctrine.md"
OFFER_DOCTRINE = ROOT / "skills" / "references" / "offer-and-gtm-growth-doctrine.md"
EMAIL_ENTRYPOINTS = (
    ROOT / "skills" / "202-sg-emailing" / "SKILL.md",
    ROOT / "skills" / "emailing" / "SKILL.md",
)
WIRED_CONSUMERS = (
    "skills/009-sg-marketing/references/copywriting-audit-playbook.md",
    "skills/009-sg-marketing/references/copy-audit-playbook.md",
    "skills/009-sg-marketing/references/gtm-audit-playbook.md",
    "skills/references/landing-page-copywriting-framework.md",
    "skills/202-sg-emailing/SKILL.md",
    "skills/emailing/SKILL.md",
    "skills/200-sg-redact/references/redaction-drafting-and-optimization.md",
    "skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md",
    "skills/007-sg-content/references/content-governance-and-quality.md",
)
SIBLING_REF_RE = re.compile(r"skills/0\d{2}-[^/\s]+/references/[^`\s]+\.md")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class AuthenticUrgencyDoctrineContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not DOCTRINE.is_file():
            raise AssertionError(f"missing canonical doctrine: {DOCTRINE}")
        cls.doctrine = DOCTRINE.read_text(encoding="utf-8")
        cls.body = cls.doctrine.split("\n---\n", 1)[1]

    def test_doctrine_is_active_non_chaining_leaf(self) -> None:
        self.assertIn("artifact: technical_guidelines", self.doctrine)
        self.assertIn("status: active", self.doctrine)
        self.assertIn("Direct conditional leaf", self.body)
        self.assertIsNone(
            SIBLING_REF_RE.search(self.body),
            "doctrine body must not chain to skill-local sibling references",
        )

    def test_doctrine_covers_levers_boundaries_safety_and_scenarios(self) -> None:
        for marker in (
            "Cost of Status Quo / Cost of Inaction",
            "Situational Buyer Trigger / Readiness Moment",
            "Real, Verifiable, Kept Offer Window",
            "progressive-clarity-and-agency-contract.md",
            "Sensitive-Domain Strict Rule",
            "health",
            "addiction",
            "promotional urgency",
            "countdown timers",
            "FOMO",
            "Forbidden Patterns And Claim Safety",
            "needs proof",
            "claim mismatch",
            "AU-001",
            "AU-002",
            "AU-003",
            "AU-004",
            "AU-005",
        ):
            self.assertIn(marker, self.body)

    def test_consumers_wire_doctrine_without_breaking_offer_leaf(self) -> None:
        for rel in WIRED_CONSUMERS:
            text = _read(rel)
            self.assertIn("authentic-urgency-doctrine.md", text, rel)

        offer_text = OFFER_DOCTRINE.read_text(encoding="utf-8")
        offer_body = offer_text.split("\n---\n", 1)[1]
        for marker in (
            "Genuine offer timing",
            "cost of inaction",
            "sensitive health or addiction audiences",
        ):
            self.assertIn(marker, offer_body)
        self.assertIsNone(
            SIBLING_REF_RE.search(offer_body),
            "offer-and-gtm-growth-doctrine body must not chain",
        )

    def test_email_entrypoints_stay_aligned_and_within_budget(self) -> None:
        for path in EMAIL_ENTRYPOINTS:
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
            self.assertIn("authentic-urgency-doctrine.md", text, str(path))
            self.assertIn("sensitive health or addiction audiences", text, str(path))
            self.assertLessEqual(len(text), 9000, f"{path} exceeds 9000-char entry cap")


if __name__ == "__main__":
    unittest.main()
