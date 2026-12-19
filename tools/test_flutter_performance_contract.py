#!/usr/bin/env python3
"""Contract checks for the shared Flutter performance prevention guidance."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK = ROOT / "skills/references/flutter-engineering-playbook.md"
AUDIT = ROOT / "skills/010-sg-technical/references/performance-audit-playbook.md"
BLUEPRINT = ROOT / "skills/app-blueprints/flutter-crud-content/blueprint.md"
SCAFFOLD = ROOT / "skills/306-sg-scaffold/SKILL.md"
VERIFY_REFERENCE = ROOT / "skills/103-sg-verify/references/verification-security-ui-runtime.md"


class FlutterPerformanceContractTests(unittest.TestCase):
    def test_shared_prevention_baseline_is_canonical_and_concise(self):
        text = PLAYBOOK.read_text(encoding="utf-8")
        self.assertIn("## Performance Prevention Baseline", text)
        for concept in ("business scenario", "first useful-content", "growing lists", "Web and native", "measured cost"):
            self.assertIn(concept, text)

    def test_lifecycle_routes_load_the_shared_playbook(self):
        build_route = (ROOT / "skills/001-sg-build/references/build-readiness-route.md").read_text(encoding="utf-8")
        verify = VERIFY_REFERENCE.read_text(encoding="utf-8")
        audit = AUDIT.read_text(encoding="utf-8")
        scaffold = SCAFFOLD.read_text(encoding="utf-8")
        self.assertIn("skills/references/flutter-engineering-playbook.md", build_route)
        self.assertIn("skills/references/flutter-engineering-playbook.md", verify)
        self.assertIn("skills/references/flutter-engineering-playbook.md", audit)
        self.assertIn("skills/references/flutter-engineering-playbook.md", scaffold)

    def test_blueprint_and_scaffold_define_business_scenario_at_creation(self):
        blueprint = BLUEPRINT.read_text(encoding="utf-8")
        scaffold = SCAFFOLD.read_text(encoding="utf-8")
        self.assertIn("flutter-engineering-playbook.md#performance-prevention-baseline", blueprint)
        self.assertIn("realistic business scenario", blueprint.lower())
        self.assertIn("realistic business scenario", scaffold.lower())
        self.assertIn("optional external Flutter guides", blueprint)

    def test_audit_covers_target_specific_behavior_and_optional_external_guides(self):
        audit = AUDIT.read_text(encoding="utf-8")
        self.assertIn("compute` uses the current thread on Web", audit)
        self.assertIn("Chrome DevTools", audit)
        self.assertIn("`traceAction`", audit)
        self.assertIn("optional supplements", audit)
        self.assertIn("app-engine", audit)
        self.assertIn("shipglows_data/technical/flutter-performance.md", audit)

    def test_generic_skills_do_not_duplicate_performance_foundation(self):
        for rel in (
            "skills/001-sg-build/SKILL.md",
            "skills/103-sg-verify/SKILL.md",
            "skills/306-sg-scaffold/SKILL.md",
            "skills/400-sg-audit/SKILL.md",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            with self.subTest(skill=rel):
                self.assertNotIn("Flutter Performance Foundation", text)
                self.assertNotIn("traceAction", text)


if __name__ == "__main__":
    unittest.main()
