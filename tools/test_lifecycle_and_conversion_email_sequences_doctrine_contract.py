#!/usr/bin/env python3
"""Contract checks for lifecycle and conversion email sequences doctrine."""

from __future__ import annotations

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
DOCTRINE = ROOT / "skills" / "references" / "lifecycle-and-conversion-email-sequences-doctrine.md"
EMAIL_ENTRYPOINTS = (
    ROOT / "skills" / "202-sg-emailing" / "SKILL.md",
    ROOT / "skills" / "emailing" / "SKILL.md",
)
WIRED_CONSUMERS = (
    "skills/202-sg-emailing/SKILL.md",
    "skills/emailing/SKILL.md",
    "skills/202-sg-emailing/references/accessible-email-writing-playbook.md",
    "skills/references/email-sequence-storage.md",
    "skills/references/email-work-routing.md",
    "skills/009-sg-marketing/references/copywriting-audit-playbook.md",
    "skills/009-sg-marketing/references/gtm-audit-playbook.md",
    "skills/008-sg-customer/references/onboarding-playbook.md",
    "skills/007-sg-content/references/content-governance-and-quality.md",
)
SIBLING_REF_RE = re.compile(r"skills/0\d{2}-[^/\s]+/references/[^`\s]+\.md")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class LifecycleAndConversionEmailSequencesDoctrineContractTests(unittest.TestCase):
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

    def test_doctrine_covers_sequences_rich_follow_up_safety_and_scenarios(self) -> None:
        for marker in (
            "Welcome Sequence",
            "Trial / Onboarding Activation Sequence",
            "Rich Gentle Follow-Up Sequence",
            "3–4 emails",
            "Rich Reactivation & Sunset Sequence",
            "Automatic Sunset",
            "One goal, one primary CTA per email",
            "Strict consent & transactional separation",
            "identity-consent-access-contract.md",
            "accessible-email-writing-playbook.md",
            "authentic-urgency-doctrine.md",
            "proof-testimonials-and-voc-doctrine.md",
            "conversion-pages-and-copy-approval-doctrine.md",
            "Before/After comparison table",
            "single word",
            "Zero silent rewrites",
            "Sensitive-Domain Strict Rule",
            "health",
            "addiction",
            "lock screen",
            "needs proof",
            "claim mismatch",
            "LCE-001",
            "LCE-002",
            "LCE-003",
            "LCE-004",
            "LCE-005",
        ):
            self.assertIn(marker, self.body)

    def test_consumers_wire_doctrine(self) -> None:
        for rel in WIRED_CONSUMERS:
            text = _read(rel)
            self.assertIn("lifecycle-and-conversion-email-sequences-doctrine.md", text, rel)

    def test_entrypoint_routing_wires_doctrine(self) -> None:
        router = _read("skills/references/entrypoint-routing.md")
        self.assertIn("lifecycle-and-conversion-email-sequences-doctrine.md", router)

    def test_email_entrypoints_stay_aligned_and_within_budget(self) -> None:
        for path in EMAIL_ENTRYPOINTS:
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
            self.assertIn("lifecycle-and-conversion-email-sequences-doctrine.md", text, str(path))
            self.assertIn("3–4 angle follow-up/reactivation", text, str(path))
            self.assertIn("zero sales pressure on health/addiction", text, str(path))
            self.assertLessEqual(len(text), 9000, f"{path} exceeds 9000-char entry cap")


if __name__ == "__main__":
    unittest.main()
