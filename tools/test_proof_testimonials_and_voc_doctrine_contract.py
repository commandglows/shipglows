#!/usr/bin/env python3
"""Contract checks for the shared proof, testimonials, and VoC doctrine."""

from __future__ import annotations

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
DOCTRINE = ROOT / "skills" / "references" / "proof-testimonials-and-voc-doctrine.md"
OFFER_DOCTRINE = ROOT / "skills" / "references" / "offer-and-gtm-growth-doctrine.md"
EMAIL_ENTRYPOINTS = (
    ROOT / "skills" / "202-sg-emailing" / "SKILL.md",
    ROOT / "skills" / "emailing" / "SKILL.md",
)
WIRED_CONSUMERS = (
    "skills/009-sg-marketing/references/copywriting-audit-playbook.md",
    "skills/009-sg-marketing/references/copy-audit-playbook.md",
    "skills/009-sg-marketing/references/gtm-audit-playbook.md",
    "skills/009-sg-marketing/references/market-study-playbook.md",
    "skills/references/landing-page-copywriting-framework.md",
    "skills/references/offer-and-gtm-growth-doctrine.md",
    "skills/202-sg-emailing/SKILL.md",
    "skills/emailing/SKILL.md",
    "skills/200-sg-redact/references/redaction-drafting-and-optimization.md",
    "skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md",
    "skills/007-sg-content/references/content-governance-and-quality.md",
    "skills/008-sg-customer/references/onboarding-playbook.md",
)
SIBLING_REF_RE = re.compile(r"skills/0\d{2}-[^/\s]+/references/[^`\s]+\.md")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class ProofTestimonialsAndVocDoctrineContractTests(unittest.TestCase):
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

    def test_doctrine_covers_proof_testimonials_voc_safety_and_scenarios(self) -> None:
        for marker in (
            "Proof Strength Hierarchy",
            "Objection-to-Proof Mapping",
            "High-Signal Trigger Moments",
            "High-Signal Question Set",
            "Explicit Consent",
            "Launch-Stage Replacement Proofs",
            "Voice Of Customer (VoC) Capture & Reinjection",
            "Pain phrases",
            "Desired outcomes",
            "Objections & anxieties",
            "Sensitive-Domain Strict Rule",
            "health",
            "addiction",
            "voluntary",
            "anonymized",
            "Forbidden Patterns And Claim Safety",
            "needs proof",
            "claim mismatch",
            "PTV-001",
            "PTV-002",
            "PTV-003",
            "PTV-004",
            "PTV-005",
        ):
            self.assertIn(marker, self.body)

    def test_consumers_wire_doctrine_without_breaking_offer_leaf(self) -> None:
        for rel in WIRED_CONSUMERS:
            text = _read(rel)
            self.assertIn("proof-testimonials-and-voc-doctrine.md", text, rel)

        offer_text = OFFER_DOCTRINE.read_text(encoding="utf-8")
        offer_body = offer_text.split("\n---\n", 1)[1]
        for marker in (
            "launch-stage replacement proofs",
            "post-first-success",
            "anonymized VoC phrasing",
            "sensitive health or addiction audiences",
        ):
            self.assertIn(marker, offer_body)
        self.assertIsNone(
            SIBLING_REF_RE.search(offer_body),
            "offer-and-gtm-growth-doctrine body must not chain",
        )

    def test_entrypoint_routing_wires_doctrine(self) -> None:
        router = _read("skills/references/entrypoint-routing.md")
        self.assertIn("proof-testimonials-and-voc-doctrine.md", router)

    def test_email_entrypoints_stay_aligned_and_within_budget(self) -> None:
        for path in EMAIL_ENTRYPOINTS:
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
            self.assertIn("proof-testimonials-and-voc-doctrine.md", text, str(path))
            self.assertIn("no intrusive solicitation on sensitive health or addiction audiences", text, str(path))
            self.assertLessEqual(len(text), 9000, f"{path} exceeds 9000-char entry cap")


if __name__ == "__main__":
    unittest.main()
