#!/usr/bin/env python3
"""Contract checks for the 4-outcome bug validation gate across bug skills."""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "skills" / "references" / "bug-validation-gate.md"
VERDICTS = ("PASS", "KILL", "CHAIN-REQUIRED", "DOWNGRADE")


class BugValidationGateContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gate = GATE.read_text(encoding="utf-8")

    def test_gate_reference_is_direct_leaf_with_credit_and_four_verdicts(self) -> None:
        self.assertIn("Claude-BugHunter", self.gate)
        self.assertIn("CC BY 4.0", self.gate)
        self.assertIn("Direct leaf reference; it loads nothing else.", self.gate)
        self.assertIn("Hypothesis Validated Before Writing", self.gate)
        for verdict in VERDICTS:
            self.assertIn(f"`{verdict}`", self.gate)
        self.assertIn("Never `KILL` or silently `DOWNGRADE` a verified security", self.gate)
        self.assertIn("Never waive rendered human validation", self.gate)
        self.assertIsNone(
            re.search(r"load\s+[`$A-Za-z0-9_./-]+\.md", self.gate, re.IGNORECASE),
        )

    def test_bug_skills_and_template_wire_the_gate(self) -> None:
        consumers = (
            ROOT / "skills" / "003-sg-bug" / "SKILL.md",
            ROOT / "skills" / "003-sg-bug" / "references" / "bug-evidence-routing.md",
            ROOT / "skills" / "106-sg-fix" / "SKILL.md",
            ROOT / "skills" / "106-sg-fix" / "references" / "bug-fix-workflow.md",
            ROOT / "skills" / "107-sg-test" / "SKILL.md",
            ROOT / "skills" / "107-sg-test" / "references" / "qa-records-and-routing.md",
        )
        for path in consumers:
            text = path.read_text(encoding="utf-8")
            self.assertIn("bug-validation-gate.md", text, str(path))
            for verdict in VERDICTS:
                self.assertIn(verdict, text, f"{path} missing {verdict}")

    def test_audits_wire_the_gate_before_recording_findings(self) -> None:
        self.assertIn("P1/P2 audit finding", self.gate)
        consumers = (
            ROOT / "skills" / "400-sg-audit" / "SKILL.md",
            ROOT / "skills" / "010-sg-technical" / "references" / "technical-audit-protocol.md",
        )
        for path in consumers:
            text = path.read_text(encoding="utf-8")
            self.assertIn("bug-validation-gate.md", text, str(path))
            for verdict in VERDICTS:
                self.assertIn(verdict, text, f"{path} missing {verdict}")

    def test_bug_template_records_the_verdict(self) -> None:
        template = (ROOT / "templates" / "bug_record.md").read_text(encoding="utf-8")
        self.assertIn("validation_verdict:", template)
        self.assertIn("chained_with:", template)
        for verdict in VERDICTS:
            self.assertIn(verdict, template)


if __name__ == "__main__":
    unittest.main()
