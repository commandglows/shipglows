#!/usr/bin/env python3
"""Contract checks for Code & Test Suite Tidy playbook and lifecycle wiring."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK = ROOT / "skills" / "references" / "code-and-test-tidy-playbook.md"
REGISTRY = ROOT / "skills" / "references" / "skill-invocation-registry.json"


class CodeAndTestTidyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.playbook = PLAYBOOK.read_text(encoding="utf-8")
        cls.registry = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_playbook_is_active_direct_leaf_with_taxonomy_guards_triage_and_scenarios(self) -> None:
        self.assertTrue(PLAYBOOK.is_file())
        self.assertIn('metadata_schema_version: "1.0"', self.playbook)
        self.assertIn("status: active", self.playbook)
        self.assertIn("Direct leaf reference; it loads no sibling leaves.", self.playbook)
        self.assertIsNone(
            re.search(r"load\s+[`\"'$A-Za-z0-9_./-]+\.md", self.playbook, re.IGNORECASE),
            "Direct leaf playbook must not contain a markdown load directive",
        )

        for marker in (
            "shipglows tidy",
            "shipglows tidy code",
            "shipglows tidy tests",
            "confirmed unused",
            "confirmed obsolete",
            "cosmetic_tests",
            "type_redundant_tests",
            "framework_or_runtime_trivia",
            "timer_sleep_flaky_tests",
            "over_mocked_and_module_mocked",
            "duplicate_or_overlapping_cases",
            "retired_behavior_tests",
            "Hard Protection List",
            "*.laws.*",
            "BUG-ID",
            "app-verification-harness.md",
            "`keep`",
            "`merge`",
            "`stabilize`",
            "`delete`",
            "one consolidated approval packet",
            "Dismissed / Retained",
            "one dedicated commit per lane",
            "Code & Test Tidy Gate:",
            "TIDY-NO-QUOTA-PURGE",
            "TIDY-PROTECTED-LAWS-INTACT",
            "TIDY-STABILIZE-BEFORE-DELETE",
            "TIDY-SCOUTS-READ-ONLY",
            "TIDY-MEASURED-BEFORE-AFTER",
            "TIDY-TYPE-BOUNDARY-EXCEPTION",
            "vacuously true",
        ):
            self.assertIn(marker, self.playbook, marker)

    def test_registry_and_wired_surfaces_expose_code_and_test_tidy(self) -> None:
        for skill_id in ("010-sg-technical", "103-sg-verify"):
            self.assertEqual(
                self.registry["activation_profiles"]["skills"][skill_id]["gates"]["code-and-test-tidy"],
                ["skills/references/code-and-test-tidy-playbook.md"],
                skill_id,
            )

        wired_markers = {
            "skills/sg-maintenance/SKILL.md": ("tidy code", "tidy tests", "dead code"),
            "skills/002-sg-maintain/SKILL.md": ("code-and-test-tidy-playbook.md", "tidy [code|tests|docs|git]"),
            "skills/002-sg-maintain/references/maintenance-playbooks.md": (
                "Lane 5 — Code & Test Suite Tidy",
                "code-and-test-tidy-playbook.md",
                "tidy code",
                "tidy tests",
                "flaky_timer_tests",
                "type_redundant_tests",
            ),
            "skills/references/code-antipattern-audit-playbook.md": (
                "`flaky_timer_tests`",
                "`type_redundant_tests`",
                "`stabilize-or-prune-test`",
                "`prune-or-strengthen-test`",
                "code-and-test-tidy-playbook.md",
            ),
            "skills/references/clean-code-quality-contract.md": (
                "wall-clock timer/sleep flakiness",
                "framework/runtime trivia",
                "type-redundant assertions",
                "code-and-test-tidy-playbook.md",
            ),
            "skills/references/implementation-excellence-preflight.md": (
                "`flaky_timer_tests`",
                "`type_redundant_tests`",
                "code-and-test-tidy-playbook.md",
            ),
            "skills/references/adversarial-code-review-playbook.md": (
                "flaky_timer_tests",
                "type_redundant_tests",
                "stabilize-or-prune-test",
                "prune-or-strengthen-test",
                "code-and-test-tidy-playbook.md",
            ),
            "skills/010-sg-technical/references/technical-audit-protocol.md": (
                "flaky_timer_tests",
                "type_redundant_tests",
                "code-and-test-tidy-playbook.md",
                "Code & Test Tidy Gate",
            ),
            "skills/010-sg-technical/references/technical-project-audit.md": (
                "flaky_timer_tests",
                "type_redundant_tests",
                "code-and-test-tidy-playbook.md",
                "Code & Test Tidy Gate",
            ),
            "skills/010-sg-technical/references/technical-file-audit.md": (
                "flaky_timer_tests",
                "type_redundant_tests",
                "code-and-test-tidy-playbook.md",
                "Code & Test Tidy Gate",
            ),
            "skills/references/expert-mode-aliases.md": (
                "code-and-test-tidy-playbook.md",
                "tidy code",
                "tidy tests",
            ),
            "skills/references/entrypoint-routing.md": (
                "sg-maintenance tidy [code|tests]",
                "002-sg-maintain tidy",
                "code-and-test-tidy-playbook.md",
            ),
            "shipglows_data/technical/operator-guides/skill-launch-cheatsheet.md": (
                "shipglows tidy code",
                "shipglows tidy tests",
                "code-and-test-tidy-playbook.md",
            ),
            "shipglows_data/technical/code-docs-map.md": (
                "skills/references/code-and-test-tidy-playbook.md",
                "tools/test_code_and_test_tidy_contract.py",
            ),
        }
        for rel_path, markers in wired_markers.items():
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, text, f"{rel_path}: missing {marker}")


if __name__ == "__main__":
    unittest.main()
