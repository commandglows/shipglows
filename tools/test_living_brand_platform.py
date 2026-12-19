"""Keep the Core examples and skill contracts usable by the project brief."""

from pathlib import Path
import unittest

from tools.shipglows_content_audit import parse_yaml_subset


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def metadata(path):
    return parse_yaml_subset(read(path).split("---\n", 2)[1])


class LivingBrandTests(unittest.TestCase):
    def test_scoped_briefs_keep_sibling_offers_separate(self):
        for reference in ("business-context-mesh", "guided-business-product-discovery"):
            guide = read(f"skills/references/{reference}.md")
            for term in ("brand_surfaces", "brand_promise", "surface", "topic"):
                self.assertIn(term, guide)
        discovery = read("skills/references/guided-business-product-discovery.md")
        for term in ("product/<slug>/product.md", "business/<slug>", "gtm/<slug>/gtm.md",
                     "confirmed absence", "Never use GTM `offer`"):
            self.assertIn(term, discovery)

    def test_partial_projects_do_not_inherit_a_demo_or_a_required_topic(self):
        for owner in ("product", "gtm"):
            path = f"templates/{owner}_context.md"
            self.assertFalse(metadata(path).get("brand_claims"))
            self.assertIn("brand_claims", read(path))
        discovery = read("skills/references/guided-business-product-discovery.md")
        self.assertIn("stable topic ID", discovery)
        self.assertIn("optional", discovery)

    def test_stage_conflict_or_missing_proof_cannot_authorize_a_promise(self):
        mesh = read("skills/references/business-context-mesh.md")
        for term in ("brand_claims", "development", "available", "missing evidence",
                     "context_conflict", "affected touchpoints", "unreadable"):
            self.assertIn(term, mesh)

    def test_marketing_learning_stays_separate_from_activation(self):
        growth = read("skills/references/offer-and-gtm-growth-doctrine.md")
        for term in ("brand_claims", "question", "action", "metric",
                     "hypothesis", "human-only activation", "missing data"):
            self.assertIn(term, growth)

    def test_cockpit_development_is_not_a_commercial_offer(self):
        product, message = [
            metadata(f"shipglows_data/business/{name}.md")["brand_claims"]["cockpit"]
            for name in ("product", "gtm")
        ]
        self.assertEqual(set(product), {"stage", "evidence"})
        self.assertEqual(set(message), {"stage", "question", "action", "metric"})
        self.assertEqual(product["stage"], "development")
        self.assertEqual(message["stage"], product["stage"])
        self.assertIn("2026-12", product["evidence"])
        self.assertIn("?", message["question"])
        self.assertIn("hypoth", message["question"].lower())
        for value in (*product.values(), *message.values()):
            self.assertIsInstance(value, str)
            self.assertTrue(value.strip())
        for name in ("business", "product", "gtm"):
            body = read(f"shipglows_data/business/{name}.md").split("---\n", 2)[2]
            self.assertIn("in development", body)
            self.assertNotRegex(body, r"(?i)cockpit[^\n]*does not exist|unbuilt Cockpit")
        catalog = read("shipglows_data/business/commercial-offer-catalog.md")
        self.assertIn('"authorityStatus": "not_monetized"', catalog)
