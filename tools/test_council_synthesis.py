#!/usr/bin/env python3
"""Unit and contract tests for tools/council_synthesis.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CouncilSynthesisTests(unittest.TestCase):
    def _run_cli(self, project: Path, *argv: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "council_synthesis.py"), "--project-root", str(project), "--format", "json", *argv],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {"error": proc.stderr}
        return proc.returncode, payload

    def test_plan_selects_cross_provider_and_falls_back_honestly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            # Review chooses distinct provider family first.
            code, res = self._run_cli(
                project,
                "plan",
                "--mode",
                "review",
                "--author-provider",
                "anthropic",
                "--author-model",
                "claude-sonnet-5-5",
                "--available",
                "anthropic:claude-opus-5-5,openai:gpt-6-astra",
            )
            self.assertEqual(0, code, res)
            self.assertEqual("cross_provider", res["cross_model_status"])
            self.assertEqual("openai", res["assignments"][0]["family"])
            self.assertTrue(res["read_only"])

            # Same provider distinct tier fallback.
            code, tier_res = self._run_cli(
                project,
                "plan",
                "--mode",
                "review",
                "--author-provider",
                "anthropic",
                "--author-model",
                "claude-sonnet-5-5",
                "--available",
                "anthropic:claude-opus-5-5",
            )
            self.assertEqual(0, code, tier_res)
            self.assertEqual("same_provider_distinct_tier", tier_res["cross_model_status"])

            # Single provider fallback + Arena multi-provider assignment.
            code, single_res = self._run_cli(
                project,
                "plan",
                "--mode",
                "review",
                "--author-provider",
                "google",
                "--author-model",
                "gemini-pro",
            )
            self.assertEqual(0, code, single_res)
            self.assertEqual("single_provider_fallback", single_res["cross_model_status"])

            code, arena_res = self._run_cli(
                project,
                "plan",
                "--mode",
                "arena",
                "--available",
                "google:gemini-pro,anthropic:claude-opus-5-5,openai:gpt-6-astra",
            )
            self.assertEqual(0, code, arena_res)
            self.assertEqual("cross_provider", arena_res["cross_model_status"])
            self.assertEqual(3, len(arena_res["assignments"]))
            self.assertEqual({"google", "anthropic", "openai"}, {a["family"] for a in arena_res["assignments"]})

            # Anti-loop limit rejects >1 debate round.
            code, err = self._run_cli(project, "plan", "--mode", "arena", "--max-rounds", "2")
            self.assertEqual(1, code)
            self.assertEqual("excessive_rounds", err.get("error_code"))

    def test_synthesize_merges_corroborated_findings_dissent_and_dismissed_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            ballot_file = project / "council.json"
            ballot_file.write_text(
                json.dumps(
                    {
                        "mode": "arena",
                        "scope": "payment-queue-architecture",
                        "ballots": [
                            {
                                "role": "architect",
                                "provider": "google",
                                "model": "gemini-pro",
                                "recommendation": "Use SQLite queue with outbox table",
                                "agreements": ["Keep retry idempotent"],
                                "findings": [
                                    {
                                        "severity": "P1",
                                        "target": "worker.py:42",
                                        "summary": "Missing idempotency key on webhook replay",
                                        "action": "add-idempotency-key",
                                    }
                                ],
                                "dismissed": [
                                    {"target": "helpers.py:12", "reason": "Called inside locked transaction only"}
                                ],
                                "dissent": "",
                            },
                            {
                                "role": "critic",
                                "provider": "anthropic",
                                "model": "claude-opus-5-5",
                                "recommendation": "Use existing Postgres worker queue instead",
                                "agreements": ["Keep retry idempotent"],
                                "findings": [
                                    {
                                        "severity": "P1",
                                        "target": "worker.py:42",
                                        "summary": "Replay can double-charge without unique key",
                                        "action": "add-idempotency-key",
                                    }
                                ],
                                "dismissed": [],
                                "dissent": "SQLite file locks risk contention under horizontal scale",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "synthesize", "--input", "council.json")
            self.assertEqual(0, code, res)
            self.assertEqual("cross_provider", res["cross_model_status"])
            self.assertFalse(res["consensus"])
            self.assertEqual(1, len(res["merged_findings"]))
            self.assertTrue(res["merged_findings"][0]["corroborated"])
            self.assertEqual(1, len(res["dismissed_ledger"]))
            self.assertTrue(any("SQLite file locks" in d["dissent"] for d in res["dissenting_views"]))

    def test_synthesize_blocks_non_dismissable_security_and_secrets_and_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            bad_dismiss = project / "bad_dismiss.json"
            bad_dismiss.write_text(
                json.dumps(
                    {
                        "mode": "review",
                        "ballots": [
                            {
                                "role": "challenger",
                                "provider": "openai",
                                "model": "gpt-6-astra",
                                "recommendation": "Fix before shipping",
                                "dismissed": [
                                    {
                                        "target": "auth.ts:18",
                                        "reason": "Too minor to fix today",
                                        "tags": ["auth", "security"],
                                    }
                                ],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "synthesize", "--input", "bad_dismiss.json")
            self.assertEqual(1, code)
            self.assertFalse(res["ok"])
            self.assertEqual(1, len(res["blocked_dismissals"]))

            secret_file = project / "secret.json"
            secret_file.write_text(
                json.dumps({"mode": "review", "ballots": [{"role": "c", "recommendation": "ghp_" + "A" * 24}]}),
                encoding="utf-8",
            )
            code, err = self._run_cli(project, "synthesize", "--input", "secret.json")
            self.assertEqual(1, code)
            self.assertEqual("secret_detected", err.get("error_code"))

            code, esc = self._run_cli(project, "synthesize", "--input", "../outside.json")
            self.assertEqual(1, code)
            self.assertEqual("path_escape", esc.get("error_code"))


if __name__ == "__main__":
    unittest.main()
