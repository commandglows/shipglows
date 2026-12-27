#!/usr/bin/env python3
"""Contract checks for conversion pages and strict commercial copy approval doctrine."""

from __future__ import annotations

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
DOCTRINE = ROOT / "skills" / "references" / "conversion-pages-and-copy-approval-doctrine.md"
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
    "skills/references/offer-and-gtm-growth-doctrine.md",
    "skills/202-sg-emailing/SKILL.md",
    "skills/emailing/SKILL.md",
    "skills/200-sg-redact/references/redaction-drafting-and-optimization.md",
    "skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md",
    "skills/007-sg-content/references/content-governance-and-quality.md",
)
APPROVAL_GUARD_CONSUMERS = (
    "skills/009-sg-marketing/references/copywriting-audit-playbook.md",
    "skills/009-sg-marketing/references/copy-audit-playbook.md",
    "skills/009-sg-marketing/references/gtm-audit-playbook.md",
    "skills/references/landing-page-copywriting-framework.md",
    "skills/references/offer-and-gtm-growth-doctrine.md",
    "skills/202-sg-emailing/SKILL.md",
    "skills/emailing/SKILL.md",
    "skills/200-sg-redact/references/redaction-drafting-and-optimization.md",
    "skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md",
    "skills/007-sg-content/references/content-governance-and-quality.md",
)
SIBLING_REF_RE = re.compile(r"skills/0\d{2}-[^/\s]+/references/[^`\s]+\.md")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class ConversionPagesAndCopyApprovalDoctrineContractTests(unittest.TestCase):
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

    def test_doctrine_covers_approval_lock_hero_faq_pricing_safety_and_scenarios(self) -> None:
        for marker in (
            "Non-Negotiable Commercial Copy Approval Guardrail",
            "single word",
            "before/after",
            "Mandatory Before/After Table",
            "Section / emplacement | Avant | Après | Pourquoi / impact",
            "raw git diffs",
            "Zero silent rewrites",
            "purely informational editorial prose",
            "First Screen (Hero) — Immediate Clarity",
            "primary CTA",
            "soft secondary path",
            "Transforming FAQs Into Real Objection Handling",
            "Pricing Page Copywriting",
            "2 to 3 tiers max",
            "portfolio-commercial-catalog-contract.md",
            "Under-Price Friction Relief",
            "Sensitive-Domain Strict Rule",
            "health",
            "addiction",
            "needs proof",
            "claim mismatch",
            "CPC-001",
            "CPC-002",
            "CPC-003",
            "CPC-004",
            "CPC-005",
        ):
            self.assertIn(marker, self.body)

    def test_consumers_wire_doctrine_and_before_after_lock_without_chaining_offer_leaf(self) -> None:
        for rel in WIRED_CONSUMERS:
            text = _read(rel)
            self.assertIn("conversion-pages-and-copy-approval-doctrine.md", text, rel)

        for rel in APPROVAL_GUARD_CONSUMERS:
            text = _read(rel).lower()
            self.assertIn("before/after", text, rel)
            self.assertIn("table", text, rel)
            self.assertIn("zero silent rewrites", text, rel) if rel != "skills/references/offer-and-gtm-growth-doctrine.md" else None

        offer_text = OFFER_DOCTRINE.read_text(encoding="utf-8")
        offer_body = offer_text.split("\n---\n", 1)[1]
        for marker in (
            "conversion-pages-and-copy-approval-doctrine.md",
            "1–3 tiers max",
            "under-price friction relief",
            "Before/After table",
        ):
            self.assertIn(marker, offer_body)
        self.assertIsNone(
            SIBLING_REF_RE.search(offer_body),
            "offer-and-gtm-growth-doctrine body must not chain",
        )

    def test_cross_domain_consumers_wire_doctrine_and_before_after_table(self) -> None:
        table_consumers = (
            "skills/006-sg-design/references/design-lifecycle-routing.md",
            "skills/references/landing-page-experience-coherence.md",
            "skills/references/astro-site-playbook.md",
            "skills/407-sg-translate/references/sync-playbook.md",
        )
        for rel in table_consumers:
            text = _read(rel)
            self.assertIn("conversion-pages-and-copy-approval-doctrine.md", text, rel)
            lower = text.lower()
            self.assertIn("before/after", lower, rel)
            self.assertIn("table", lower, rel)
        router = _read("skills/references/entrypoint-routing.md")
        self.assertIn("conversion-pages-and-copy-approval-doctrine.md", router)

    def test_email_entrypoints_stay_aligned_and_within_budget(self) -> None:
        for path in EMAIL_ENTRYPOINTS:
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
            self.assertIn("conversion-pages-and-copy-approval-doctrine.md", text, str(path))
            self.assertIn("even 1 word", text, str(path))
            self.assertIn("before/after table", text, str(path))
            self.assertIn("zero silent rewrites", text, str(path))
            self.assertLessEqual(len(text), 9000, f"{path} exceeds 9000-char entry cap")


if __name__ == "__main__":
    unittest.main()
