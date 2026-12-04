#!/usr/bin/env python3
"""Contract checks for aligning core skill docs with task capture and order bridge."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.skill_activation_budget import audit_scenarios


ROOT = Path(__file__).resolve().parents[1]
RECORD_FORMAT = ROOT / "skills" / "references" / "operational-record-format.md"
NEXT_OUTCOME = ROOT / "skills" / "references" / "next-outcome-selection.md"
TASKS_PLAYBOOK = ROOT / "skills" / "011-sg-pilotage" / "references" / "tasks-playbook.md"
PRIORITIES_PLAYBOOK = (
    ROOT / "skills" / "011-sg-pilotage" / "references" / "priorities-playbook.md"
)
CLOSURE_PLAYBOOK = (
    ROOT / "skills" / "104-sg-end" / "references" / "closure-bookkeeping-playbook.md"
)
REGISTRY = ROOT / "skills" / "references" / "skill-invocation-registry.json"


class TasksCaptureBridgeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.record_format = RECORD_FORMAT.read_text(encoding="utf-8")
        cls.next_outcome = NEXT_OUTCOME.read_text(encoding="utf-8")
        cls.tasks_playbook = TASKS_PLAYBOOK.read_text(encoding="utf-8")
        cls.priorities_playbook = PRIORITIES_PLAYBOOK.read_text(encoding="utf-8")
        cls.closure_playbook = CLOSURE_PLAYBOOK.read_text(encoding="utf-8")
        cls.registry = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_operational_record_format_documents_scheduling_hidden_keys_and_siblings(
        self,
    ) -> None:
        """Operational record grammar covers scheduling, hide_keys, and sibling files."""
        for token in (
            "`pri`",
            "`due`",
            "`rec`",
            "`t`",
            "`waiting`",
            "hide_keys",
            "INBOX.md",
            "TASKS_DONE.md",
            "inbox.staging",
            "never copying `order_id`, `run_id`, or `signal_id`",
            "never launching an agent",
        ):
            self.assertIn(token, self.record_format)

    def test_pilotage_and_next_outcome_exclude_deferred_and_waiting_tasks(self) -> None:
        """Pilotage and SUITE selection exclude future thresholds and open approvals."""
        for marker in (
            "INBOX.md",
            "inbox.staging",
            "TASKS_DONE.md",
            "`t:`",
            "`status: waiting`",
            "`rec:`",
            "without copying `order_id`, `run_id`, or `signal_id`",
        ):
            self.assertIn(marker, self.tasks_playbook)

        for marker in ("`t:`", "`status: waiting`", "immediately actionable candidates"):
            self.assertIn(marker, self.priorities_playbook)

        for marker in ("`t:`", "`waiting`"):
            self.assertIn(marker, self.next_outcome)

    def test_closure_playbook_keeps_waiting_approvals_and_passive_recurrence(
        self,
    ) -> None:
        """Closure preserves waiting status and spawns recurring follow-ups passively."""
        for marker in (
            "`status: waiting`",
            "`rec:`",
            "without copying `order_id`, `run_id`, or `signal_id`",
            "without launching an agent",
            "TASKS_DONE.md",
        ):
            self.assertIn(marker, self.closure_playbook)

    def test_activation_budgets_remain_valid_and_within_budget(self) -> None:
        """Edited reference docs preserve planning-task-capture and core-help token budgets."""
        result = audit_scenarios(self.registry, ROOT)
        self.assertEqual(result["status"], "valid", result)
        for scenario_name in ("planning-task-capture", "core-help"):
            scenario = result["scenarios"][scenario_name]
            self.assertEqual(scenario["structural_status"], "valid", scenario)
            self.assertEqual(scenario["budget_status"], "within_budget", scenario)


if __name__ == "__main__":
    unittest.main()
