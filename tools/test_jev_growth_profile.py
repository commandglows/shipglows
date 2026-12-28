#!/usr/bin/env python3
"""Contract tests for the ShipGlows Core Jev growth catalog and project profile validator."""

from __future__ import annotations

import copy
import datetime as dt
import json
from pathlib import Path
import unittest

import validate_jev_growth_profile as validator


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "skills" / "references" / "jev-growth-actions-catalog.v1.json"
TEMPLATE_PATH = ROOT / "templates" / "jev_growth_profile.json"


class JevGrowthProfileContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        cls.template = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))

    def test_core_catalog_is_valid_and_preserves_legacy_signal_actions(self) -> None:
        self.assertEqual(validator.validate_catalog(self.catalog), [])
        ids = {action["id"] for action in self.catalog["actions"]}
        self.assertEqual(len(ids), 9)
        for legacy in (
            "content_create",
            "content_improve",
            "code_improve",
            "feature_idea",
            "directory_update",
            "incident_maintenance",
        ):
            self.assertIn(legacy, ids)

    def test_starter_template_is_valid_for_public_repo(self) -> None:
        errors, warnings = validator.validate_profile(
            self.template,
            self.catalog,
            public_repo=True,
            today=dt.date(2026, 12, 27),
        )
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_rejects_authority_or_autonomy_fields_in_git(self) -> None:
        for forbidden_key, value in (
            ("autonomy", "auto"),
            ("regime", "ahead"),
            ("auto_launch", True),
            ("permissions", ["push"]),
            ("budget", 999999),
            ("command", "rm -rf /"),
        ):
            bad = copy.deepcopy(self.template)
            bad[forbidden_key] = value
            errors, _ = validator.validate_profile(bad, self.catalog, today=dt.date(2026, 12, 27))
            self.assertTrue(
                any("Forbidden authority/secret key" in err for err in errors),
                f"Expected forbidden key error for {forbidden_key}, got {errors}",
            )

    def test_rejects_public_repo_with_private_only_visibility(self) -> None:
        private_profile = copy.deepcopy(self.template)
        private_profile["visibility"] = "private_only"
        errors, _ = validator.validate_profile(
            private_profile,
            self.catalog,
            public_repo=True,
            today=dt.date(2026, 12, 27),
        )
        self.assertTrue(any("public_safe" in err for err in errors))

    def test_rejects_custom_action_ceiling_and_core_id_collision(self) -> None:
        def make_custom(cid: str) -> dict[str, str]:
            return {
                "id": cid,
                "label": f"Action {cid}",
                "channel": "growth",
                "target_skill": "sg-marketing",
                "positive_criteria": "Critère positif précis et actionnable pour ce projet.",
                "negative_criteria": "Critère négatif précis écartant le bruit sans lien.",
            }

        too_many = copy.deepcopy(self.template)
        too_many["custom_actions"] = [make_custom(f"custom_one_{i}") for i in range(4)]
        errors, _ = validator.validate_profile(too_many, self.catalog, today=dt.date(2026, 12, 27))
        self.assertTrue(any("exceeds ceiling of 3" in err for err in errors))

        collision = copy.deepcopy(self.template)
        collision["custom_actions"] = [make_custom("seo_opportunity")]
        errors, _ = validator.validate_profile(collision, self.catalog, today=dt.date(2026, 12, 27))
        self.assertTrue(any("collides with a core catalog action id" in err for err in errors))

    def test_rejects_secrets_and_flags_stale_profile(self) -> None:
        leaky = copy.deepcopy(self.template)
        leaky["focus_themes"][0]["why_now"] = "Use key sk-testsecretvalue1234567890 for scraping."
        errors, _ = validator.validate_profile(leaky, self.catalog, today=dt.date(2026, 12, 27))
        self.assertTrue(any("Potential secret detected" in err for err in errors))

        stale = copy.deepcopy(self.template)
        stale["reviewed_at"] = "2026-10-01"
        stale["next_review"] = "2026-11-01"
        errors, warnings = validator.validate_profile(stale, self.catalog, today=dt.date(2026, 12, 27))
        self.assertEqual(errors, [])
        self.assertTrue(any(w.startswith("stale:") for w in warnings))


if __name__ == "__main__":
    unittest.main()
