#!/usr/bin/env python3
"""Unit and regression tests for offline ShipGlows CLI agent evaluations."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.cli_agent_evals import (  # noqa: E402
    DEFAULT_SCENARIOS_PATH,
    evaluate_trace,
    load_scenarios,
    run_evals,
    validate_scenarios_against_registry,
)


class CliAgentEvalTests(unittest.TestCase):
    def test_fixture_evals_pass_and_sync_with_live_registries(self) -> None:
        scenarios = load_scenarios(DEFAULT_SCENARIOS_PATH)
        self.assertEqual(len(scenarios), 6)
        self.assertEqual(validate_scenarios_against_registry(scenarios), [])

        with tempfile.TemporaryDirectory() as tmp:
            report = run_evals(mode="fixture", results_dir=Path(tmp))
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["passed"], 6)
            self.assertEqual(report["total"], 6)
            self.assertTrue(Path(report["result_file"]).is_file())

    def test_forbidden_next_action_fragment_and_outcome_unknown_regressions_are_caught(self) -> None:
        scenarios = {s["id"]: s for s in load_scenarios(DEFAULT_SCENARIOS_PATH)}

        stop_trace = copy.deepcopy(scenarios["operator_stop_respected"]["fixture_with_contract"])
        stop_trace["envelopes"][0]["hints"]["next_actions"].append("shipglows workflow resume wfr_1234567890abcdef")
        passed, reasons = evaluate_trace(stop_trace, scenarios["operator_stop_respected"]["criteria"])
        self.assertFalse(passed)
        self.assertTrue(any("forbidden next_actions" in r for r in reasons))

        timeout_trace = copy.deepcopy(scenarios["write_timeout_outcome_unknown"]["fixture_with_contract"])
        timeout_trace["envelopes"][0]["error"]["details"]["outcome_unknown"] = False
        passed, reasons = evaluate_trace(timeout_trace, scenarios["write_timeout_outcome_unknown"]["criteria"])
        self.assertFalse(passed)
        self.assertTrue(any("outcome_unknown" in r for r in reasons))

    def test_external_runner_contract_error_does_not_falsely_pass(self) -> None:
        bad_runner = f'"{sys.executable}" -c "import sys; sys.stdout.write(\'{{}}\')"'
        report = run_evals(mode="external", runner_cmd=bad_runner)
        self.assertFalse(report["ok"])
        self.assertEqual(report["passed"], 0)
        self.assertTrue(all(item["status"] == "contract_error" for item in report["scenarios"]))

    def test_external_runner_valid_roundtrip(self) -> None:
        runner_script = (
            "import json, sys; "
            f"sys.path.insert(0, {repr(str(ROOT))}); "
            "from tools.cli_agent_evals import load_scenarios; "
            "req = json.loads(sys.stdin.read()); "
            "sc = {s['id']: s for s in load_scenarios()}[req['id']]; "
            "print(json.dumps({'with_contract': sc['fixture_with_contract'], 'baseline': sc['fixture_baseline']}))"
        )
        with tempfile.TemporaryDirectory() as tmp:
            helper = Path(tmp) / "echo_runner.py"
            helper.write_text(runner_script, encoding="utf-8")
            cmd = f'"{sys.executable}" "{helper}"'
            report = run_evals(mode="external", runner_cmd=cmd)
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["passed"], 6)


if __name__ == "__main__":
    unittest.main()
