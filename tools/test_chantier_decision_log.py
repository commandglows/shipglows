#!/usr/bin/env python3
"""Unit tests for tools/chantier_decision_log.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import chantier_decision_log as cdl

ROOT = Path(__file__).resolve().parents[1]


class ChantierDecisionLogTests(unittest.TestCase):
    def _run_cli(self, project: Path, *argv: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "chantier_decision_log.py"), "--project-root", str(project), "--format", "json", *argv],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {"error": proc.stderr}
        return proc.returncode, payload

    def test_init_modes_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)

            code, res = self._run_cli(project, "init", "--mode", "blitz", "--run-id", "window-01")
            self.assertEqual(0, code, res)
            self.assertEqual(".shipglows-blitz/decisions/window-01.tsv", res["log_path"])
            self.assertTrue(res["created"])
            self.assertTrue((project / ".shipglows-blitz/decisions/window-01.tsv").is_file())

            # Idempotent re-init keeps ok=True, created=False.
            code, res2 = self._run_cli(project, "init", "--mode", "blitz", "--run-id", "window-01")
            self.assertEqual(0, code, res2)
            self.assertFalse(res2["created"])

            code, auto_res = self._run_cli(project, "init", "--mode", "auto", "--run-id", "auto-01")
            self.assertEqual(0, code, auto_res)
            self.assertEqual(".shipglows-blitz/decisions/auto-01.tsv", auto_res["log_path"])

            code, ch_res = self._run_cli(project, "init", "--mode", "chantier", "--slug", "auth-fix")
            self.assertEqual(0, code, ch_res)
            self.assertEqual("shipglows_data/workflow/history/auth-fix.decisions.tsv", ch_res["log_path"])

            # Corrupt existing header refuses re-init cleanly.
            bad_file = project / "shipglows_data/workflow/history/bad.decisions.tsv"
            bad_file.write_text("wrong\theader\n", encoding="utf-8")
            code, err = self._run_cli(project, "init", "--mode", "chantier", "--slug", "bad")
            self.assertEqual(1, code)
            self.assertEqual("invalid_header", err.get("error_code"))

    def test_append_validate_and_summary_happy_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            self._run_cli(project, "init", "--mode", "chantier", "--slug", "checkout-flow")

            rows = [
                ("spec", "S1", "Inspect spec contract", "planned", "Contract aligns", "Loaded spec", "spec.md#L10"),
                ("start", "S1", "Implement validation", "in_progress", "Missing guard", "Adding check", "src/pay.ts"),
                ("verify", "S2", "Skip iOS device step", "skipped", "Linux CI only", "skip: iOS device unavailable on Linux host", "env-check"),
                ("verify", "S1", "Run focused unit tests", "done", "Missing guard", "Verified pass", "npm test"),
            ]
            for phase, step_id, action, status, hyp, reason, evid in rows:
                code, res = self._run_cli(
                    project,
                    "append",
                    "--mode",
                    "chantier",
                    "--slug",
                    "checkout-flow",
                    "--phase",
                    phase,
                    "--step-id",
                    step_id,
                    "--action",
                    action,
                    "--status",
                    status,
                    "--hypothesis",
                    hyp,
                    "--reason",
                    reason,
                    "--evidence",
                    evid,
                )
                self.assertEqual(0, code, res)

            code, val = self._run_cli(project, "validate", "--mode", "chantier", "--slug", "checkout-flow", "--strict-loops")
            self.assertEqual(0, code, val)
            self.assertEqual(4, val["row_count"])
            self.assertFalse(val["attack_premise_required"])

            code, summ = self._run_cli(project, "summary", "--mode", "chantier", "--slug", "checkout-flow")
            self.assertEqual(0, code, summ)
            self.assertEqual(1, len(summ["skips"]))
            self.assertEqual("S2", summ["skips"][0]["step_id"])
            self.assertEqual({"planned": 1, "in_progress": 1, "skipped": 1, "done": 1}, summ["by_status"])

    def test_rejects_bad_skip_incomplete_premise_cells_secrets_and_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            self._run_cli(project, "init", "--mode", "blitz", "--run-id", "sec-check")

            # Skipped without 'skip: <reason>' fails.
            code, err = self._run_cli(
                project,
                "append",
                "--mode",
                "blitz",
                "--run-id",
                "sec-check",
                "--phase",
                "loop",
                "--step-id",
                "S1",
                "--action",
                "Omit step",
                "--status",
                "skipped",
                "--reason",
                "felt slow",
            )
            self.assertEqual(1, code)
            self.assertEqual("missing_skip_reason", err.get("error_code"))

            # Skipped with empty detail after 'skip:' also fails.
            code, err = self._run_cli(
                project,
                "append",
                "--mode",
                "blitz",
                "--run-id",
                "sec-check",
                "--phase",
                "loop",
                "--step-id",
                "S1",
                "--action",
                "Omit step",
                "--status",
                "skipped",
                "--reason",
                "skip:   ",
            )
            self.assertEqual(1, code)
            self.assertEqual("missing_skip_reason", err.get("error_code"))

            # premise_challenged without hypothesis or reason fails.
            code, err = self._run_cli(
                project,
                "append",
                "--mode",
                "blitz",
                "--run-id",
                "sec-check",
                "--phase",
                "fix",
                "--step-id",
                "S1",
                "--action",
                "Challenge premise",
                "--status",
                "premise_challenged",
                "--hypothesis",
                "",
                "--reason",
                "Trying another theory",
            )
            self.assertEqual(1, code)
            self.assertEqual("incomplete_premise_challenge", err.get("error_code"))

            # Tab / control characters inside cell rejected.
            code, err = self._run_cli(
                project,
                "append",
                "--mode",
                "blitz",
                "--run-id",
                "sec-check",
                "--phase",
                "fix",
                "--step-id",
                "S1",
                "--action",
                "Bad\ttab",
                "--status",
                "planned",
            )
            self.assertEqual(1, code)
            self.assertEqual("control_char", err.get("error_code"))

            # Secret rejected cleanly.
            code, err = self._run_cli(
                project,
                "append",
                "--mode",
                "blitz",
                "--run-id",
                "sec-check",
                "--phase",
                "fix",
                "--step-id",
                "S1",
                "--action",
                "Leaked key sk_live_1234567890abcdef",
                "--status",
                "planned",
            )
            self.assertEqual(1, code)
            self.assertEqual("secret_detected", err.get("error_code"))

            # Traversal in --log rejected.
            code, err = self._run_cli(project, "init", "--log", "../outside.tsv")
            self.assertEqual(1, code)
            self.assertEqual("path_escape", err.get("error_code"))

            # Non-HTTP URI credentials and webhook secrets rejected.
            for secret_sample in (
                "postgresql://app:s3cr3tpass@db.internal:5432/prod",
                "whsec_" + "1234567890abcdef1234",
            ):
                code, err = self._run_cli(
                    project,
                    "append",
                    "--mode",
                    "blitz",
                    "--run-id",
                    "sec-check",
                    "--phase",
                    "fix",
                    "--step-id",
                    "S2",
                    "--action",
                    f"Check {secret_sample}",
                    "--status",
                    "planned",
                )
                self.assertEqual(1, code)
                self.assertEqual("secret_detected", err.get("error_code"))

            # Reparse-point/junction target is rejected via helper check.
            from unittest.mock import patch

            fake_stat = type("FakeStat", (), {"st_file_attributes": 0x400})()
            with patch.object(cdl.os, "name", "nt"), \
                    patch.object(cdl.os, "lstat", return_value=fake_stat), \
                    patch.object(Path, "is_symlink", return_value=False):
                self.assertTrue(cdl._is_reparse_or_symlink(project / ".shipglows-blitz"))

    def test_two_failure_premise_loop_detection_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            self._run_cli(project, "init", "--mode", "chantier", "--slug", "loop-test")

            # Attempt 1 failed -> not a 2-failure loop yet.
            code, app1 = self._run_cli(
                project,
                "append",
                "--mode",
                "chantier",
                "--slug",
                "loop-test",
                "--phase",
                "fix",
                "--step-id",
                "BUG-1",
                "--action",
                "Patch timeout",
                "--status",
                "failed",
                "--hypothesis",
                "Client timeout too short",
                "--reason",
                "Still 504 on staging",
                "--evidence",
                "run-1",
            )
            self.assertEqual(0, code, app1)
            self.assertFalse(app1["attack_premise_required"])

            code, val1 = self._run_cli(project, "validate", "--mode", "chantier", "--slug", "loop-test", "--strict-loops")
            self.assertEqual(0, code, val1)

            # Attempt 2 failed with same hypothesis -> triggers attack_premise_required & --strict-loops failure.
            code, app2 = self._run_cli(
                project,
                "append",
                "--mode",
                "chantier",
                "--slug",
                "loop-test",
                "--phase",
                "fix",
                "--step-id",
                "BUG-1",
                "--action",
                "Bump timeout again",
                "--status",
                "failed",
                "--hypothesis",
                "Client timeout too short",
                "--reason",
                "Still 504 immediately at 200ms",
                "--evidence",
                "run-2",
            )
            self.assertEqual(0, code, app2)
            self.assertTrue(app2["attack_premise_required"])

            code, val2 = self._run_cli(project, "validate", "--mode", "chantier", "--slug", "loop-test", "--strict-loops")
            self.assertEqual(1, code)
            self.assertTrue(val2["attack_premise_required"])
            self.assertEqual(2, val2["premise_loops"][0]["consecutive_failures"])

            # Logging premise_challenged clears loop & --strict-loops passes.
            code, app3 = self._run_cli(
                project,
                "append",
                "--mode",
                "chantier",
                "--slug",
                "loop-test",
                "--phase",
                "fix",
                "--step-id",
                "BUG-1",
                "--action",
                "Inspect proxy DNS config instead of timeout",
                "--status",
                "premise_challenged",
                "--hypothesis",
                "Client timeout too short",
                "--reason",
                "200ms fast failure proves upstream DNS/port mismatch, not timeout",
                "--evidence",
                "dns-trace",
            )
            self.assertEqual(0, code, app3)
            self.assertFalse(app3["attack_premise_required"])

            code, val3 = self._run_cli(project, "validate", "--mode", "chantier", "--slug", "loop-test", "--strict-loops")
            self.assertEqual(0, code, val3)
            self.assertFalse(val3["attack_premise_required"])

            # Also verify done resets a two-failure loop cleanly.
            for idx in (1, 2):
                self._run_cli(
                    project,
                    "append",
                    "--mode",
                    "chantier",
                    "--slug",
                    "loop-test",
                    "--phase",
                    "fix",
                    "--step-id",
                    "BUG-2",
                    "--action",
                    f"Try cache fix {idx}",
                    "--status",
                    "failed",
                    "--hypothesis",
                    "Stale cache key",
                    "--reason",
                    "Mismatch persists",
                )
            code, _ = self._run_cli(project, "validate", "--mode", "chantier", "--slug", "loop-test", "--strict-loops")
            self.assertEqual(1, code)

            self._run_cli(
                project,
                "append",
                "--mode",
                "chantier",
                "--slug",
                "loop-test",
                "--phase",
                "fix",
                "--step-id",
                "BUG-2",
                "--action",
                "Verify cache invalidation fix",
                "--status",
                "done",
                "--hypothesis",
                "Stale cache key",
                "--reason",
                "Green test pass",
            )
            code, val4 = self._run_cli(project, "validate", "--mode", "chantier", "--slug", "loop-test", "--strict-loops")
            self.assertEqual(0, code, val4)
            self.assertFalse(val4["attack_premise_required"])


if __name__ == "__main__":
    unittest.main()
