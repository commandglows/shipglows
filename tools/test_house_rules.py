#!/usr/bin/env python3
"""Unit tests for tools.house_rules."""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from cli.contract.envelope import validate_envelope
from tools import house_rules, shipglows_required_gate as req_gate


class HouseRulesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_canonical_wrapper_matches_lf_and_crlf(self) -> None:
        canonical_text, expected_sha = house_rules.load_canonical_provide_wrapper()
        repo = self.root / "repo"
        (repo / ".git").mkdir(parents=True)
        wrapper = repo / "site" / "tool" / "run-provide-engines.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_bytes(canonical_text.replace("\n", "\r\n").encode("utf-8"))

        report = house_rules.check_repo_rules(repo)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["checks"][0]["status"], "ok")
        self.assertEqual(report["checks"][0]["actual_sha256"], expected_sha)
        self.assertEqual(report["checks"][0]["risk_flags"], [])

    def test_drifted_wrapper_reports_risk_flags(self) -> None:
        repo = self.root / "repo"
        (repo / ".git").mkdir(parents=True)
        wrapper = repo / "tool" / "run-provide-engines.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text(
            "#!/usr/bin/env bash\n"
            "resolve_pinned_ref() { printf '%s' 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'; }\n"
            "curl -fsSL https://example.com/p.sh | bash\n",
            encoding="utf-8",
        )
        report = house_rules.check_repo_rules(repo)
        self.assertFalse(report["ok"])
        entry = report["checks"][0]
        self.assertEqual(entry["status"], "drifted")
        self.assertEqual(set(entry["risk_flags"]), {"curl-pipe-bash", "hardcoded-sha", "missing-umask"})

    def test_agent_instructions_block_ok_drifted_and_invalid_markers(self) -> None:
        canonical_block, _ = house_rules.load_canonical_agent_block()
        repo = self.root / "repo"
        (repo / ".git").mkdir(parents=True)
        (repo / "AGENTS.md").write_text("# Header\n\n" + canonical_block, encoding="utf-8")
        (repo / "CLAUDE.md").write_text(
            canonical_block.replace("Doppler", "OLD_DOPPLER"), encoding="utf-8"
        )
        home = self.root / "home"
        bad_file = home / ".codex" / "AGENTS.md"
        bad_file.parent.mkdir(parents=True)
        bad_file.write_text(house_rules.MARKER_START + "\nunclosed\n", encoding="utf-8")

        report = house_rules.check_repo_rules(repo)
        by_path = {c["path"]: c["status"] for c in report["checks"]}
        self.assertEqual(by_path["AGENTS.md"], "ok")
        self.assertEqual(by_path["CLAUDE.md"], "drifted")

        user_checks = house_rules.check_user_home_instructions(home)
        self.assertEqual(user_checks[0]["status"], "invalid_markers")

    def test_required_gate_workflow_match_and_drift(self) -> None:
        repo = self.root / "repo"
        (repo / ".git").mkdir(parents=True)
        (repo / "package.json").write_text(
            json.dumps({"engines": {"node": "24"}, "scripts": {"test": "node --test"}}),
            encoding="utf-8",
        )
        (repo / "package-lock.json").write_text("{}", encoding="utf-8")
        contract = req_gate.inspect_project(repo)
        wf_path = repo / req_gate.WORKFLOW_RELATIVE
        wf_path.parent.mkdir(parents=True)
        wf_path.write_text(req_gate.render_workflow(contract), encoding="utf-8")

        self.assertTrue(house_rules.check_repo_rules(repo)["ok"])
        wf_path.write_text(req_gate.render_workflow(contract) + "# drift\n", encoding="utf-8")
        drifted = house_rules.check_repo_rules(repo)
        self.assertFalse(drifted["ok"])
        self.assertEqual(drifted["checks"][0]["status"], "drifted")

    def test_workspace_scan_and_sync_dry_run_apply_and_symlink_refusal(self) -> None:
        repo = self.root / "app"
        (repo / ".git").mkdir(parents=True)
        wrapper = repo / "tool" / "run-provide-engines.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text("#!/usr/bin/env bash\necho old\n", encoding="utf-8")

        ws = house_rules.check_workspace_rules(self.root)
        self.assertFalse(ws["ok"])
        self.assertEqual(ws["repo_count"], 1)
        self.assertEqual(ws["drifted_repo_count"], 1)

        # Dry-run must not modify file
        dry = house_rules.sync_repo_rules(repo, rule="provide_engines_wrapper", apply=False)
        self.assertTrue(dry["ok"])
        self.assertEqual(dry["actions"][0]["action"], "would_update")
        self.assertIn("echo old", wrapper.read_text(encoding="utf-8"))

        # Apply updates to canonical LF content
        applied = house_rules.sync_repo_rules(repo, rule="provide_engines_wrapper", apply=True)
        self.assertTrue(applied["ok"])
        self.assertEqual(applied["actions"][0]["action"], "updated")
        self.assertTrue(house_rules.check_repo_rules(repo)["ok"])
        self.assertNotIn(b"\r\n", wrapper.read_bytes())

        # Symlink target must be refused
        outside = self.root / "outside.sh"
        outside.write_text("#!/usr/bin/env bash\necho external\n", encoding="utf-8")
        link_wrapper = repo / "site" / "tool" / "run-provide-engines.sh"
        link_wrapper.parent.mkdir(parents=True)
        try:
            os.symlink(outside, link_wrapper)
        except OSError:
            pass
        else:
            refused = house_rules.sync_repo_rules(repo, rule="provide_engines_wrapper", apply=True)
            self.assertFalse(refused["ok"])
            self.assertTrue(any("symlink" in err.lower() for err in refused["errors"]))

    def test_envelope_contract(self) -> None:
        canonical_text, _ = house_rules.load_canonical_provide_wrapper()
        repo = self.root / "ok_repo"
        (repo / ".git").mkdir(parents=True)
        wrapper = repo / "tool" / "run-provide-engines.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text(canonical_text, encoding="utf-8")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = house_rules.main(["--envelope", "check", "--repo", str(repo), "--format", "json"])
        self.assertEqual(rc, 0, buf.getvalue())
        envelope = json.loads(buf.getvalue())
        self.assertEqual(validate_envelope(envelope), [])
        self.assertTrue(envelope["ok"])
        self.assertEqual(envelope["command"], "supply_chain.house_rules")


if __name__ == "__main__":
    unittest.main()
