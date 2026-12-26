#!/usr/bin/env python3
"""Behavioral tests for root-local ShipGlows blitz claims."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.shipglows_blitz_claim import (
    ClaimError,
    acquire_claim,
    complete_claim,
    list_claims,
    main,
    prune_claim,
    record_handoff,
    record_audit_pass,
    release_claim,
    show_handoff,
)


def _can_symlink() -> bool:
    """Windows without Developer Mode or admin rights cannot create symlinks."""
    with tempfile.TemporaryDirectory() as temporary:
        try:
            os.symlink(temporary, os.path.join(temporary, "probe"), target_is_directory=True)
        except (OSError, NotImplementedError):
            return False
    return True


CAN_SYMLINK = _can_symlink()


class ShipGlowsAutoClaimTests(unittest.TestCase):
    def make_repo(self, parent: str | None = None) -> Path:
        root = Path(tempfile.mkdtemp(dir=parent))
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / ".gitignore").write_text("/.shipglows-blitz/\n", encoding="utf-8")
        (root / "work.md").write_text("work\n", encoding="utf-8")
        (root / "src").mkdir()
        return root

    def test_audit_pass_idempotent_and_requires_reviewed_work(self):
        with tempfile.TemporaryDirectory() as parent:
            root = self.make_repo(parent)
            record_handoff(root, "blitz", "work.md", "ux", "audit_only", "sg-experience")
            record_handoff(root, "blitz", "work.md", "skip", "skipped", "sg-design")
            args = (root, "blitz", "experience", "app", "Onboarding")
            with self.assertRaises(ClaimError):
                record_audit_pass(*args, "Mobile", ["skip"])
            for gap in ["Mobile", "Keyboard"]:
                record_audit_pass(*args, gap, ["ux"])
            text = (root / "shipglows_data/workflow/AUDIT_LOG.md").read_text(encoding="utf-8")
            self.assertEqual(1, text.count("coverage: partial"))
            self.assertIn("remaining: Keyboard", text)
            self.assertNotIn("next_due", text)

    def test_same_candidate_race_has_exactly_one_winner(self) -> None:
        root = self.make_repo()

        def attempt(owner: str) -> str:
            try:
                acquire_claim(root, "work.md", "task-1", owner, ["src/a.py"])
                return "ok"
            except ClaimError as exc:
                return exc.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt, ("run-a", "run-b")))
        self.assertEqual(1, outcomes.count("ok"))
        self.assertEqual(1, outcomes.count("already_claimed"))

    def test_equivalent_work_item_paths_share_one_key(self) -> None:
        root = self.make_repo()
        first = acquire_claim(root, "work.md", "task-1", "run-a", ["src/a.py"])
        with self.assertRaises(ClaimError) as raised:
            acquire_claim(root, "src/../work.md", "task-1", "run-b", ["src/b.py"])
        self.assertEqual("already_claimed", raised.exception.code)
        self.assertEqual(24, len(first["claim_key"]))

    def test_same_candidate_is_independent_across_roots(self) -> None:
        first_root = self.make_repo()
        second_root = self.make_repo()
        first = acquire_claim(first_root, "work.md", "task-1", "run-a", ["src/a.py"])
        second = acquire_claim(second_root, "work.md", "task-1", "run-b", ["src/a.py"])
        self.assertEqual(first["claim_key"], second["claim_key"])
        self.assertNotEqual(first["captured_git_root"], second["captured_git_root"])

    def test_launch_from_subdirectory_captures_git_top_level(self) -> None:
        root = self.make_repo()
        nested = root / "src" / "nested"
        nested.mkdir()
        claim = acquire_claim(nested, "work.md", "task-1", "run-a", ["src/a.py"])
        self.assertEqual(str(root.resolve()), claim["captured_git_root"])

    @unittest.skipUnless(CAN_SYMLINK, "symlink creation is not permitted on this host")
    def test_symlink_escape_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as parent:
            root = self.make_repo(parent)
            outside = Path(parent) / "outside"
            outside.mkdir()
            os.symlink(outside, root / "escape")
            with self.assertRaises(ClaimError) as raised:
                acquire_claim(root, "work.md", "task-1", "run-a", ["escape/a.py"])
            self.assertEqual("path_escape", raised.exception.code)

    @unittest.skipUnless(CAN_SYMLINK, "symlink creation is not permitted on this host")
    def test_lock_symlink_escape_is_rejected_without_external_write(self) -> None:
        with tempfile.TemporaryDirectory() as parent:
            root = self.make_repo(parent)
            claims = root / ".shipglows-blitz" / "claims"
            claims.mkdir(parents=True)
            outside = Path(parent) / "outside-lock"
            outside.write_bytes(b"unchanged")
            os.symlink(outside, claims / ".lock")
            with self.assertRaises(ClaimError) as raised:
                acquire_claim(root, "work.md", "task-1", "run-a", ["src/a.py"])
            self.assertEqual("unsafe_claim_storage", raised.exception.code)
            self.assertEqual(b"unchanged", outside.read_bytes())

    def test_non_git_root_cannot_claim(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ClaimError) as raised:
                acquire_claim(root, "work.md", "task-1", "run-a", ["src/a.py"])
            self.assertEqual("unresolved_git_root", raised.exception.code)

    def test_child_cannot_complete_parent_claim(self) -> None:
        root = self.make_repo()
        claim = acquire_claim(root, "work.md", "task-1", "parent", ["src/a.py"])
        with self.assertRaises(ClaimError) as raised:
            complete_claim(root, str(claim["claim_key"]), "child")
        self.assertEqual("owner_mismatch", raised.exception.code)
        completed = complete_claim(root, str(claim["claim_key"]), "parent")
        self.assertEqual("completed", completed["status"])

    def test_complete_rejects_claim_key_path_traversal(self) -> None:
        root = self.make_repo()
        with self.assertRaises(ClaimError) as raised:
            complete_claim(root, "../../outside", "run-a")
        self.assertEqual("invalid_claim_key", raised.exception.code)

    def test_abandoned_claim_is_never_reclaimed_silently(self) -> None:
        root = self.make_repo()
        acquire_claim(root, "work.md", "task-1", "abandoned", ["src/a.py"])
        with self.assertRaises(ClaimError) as raised:
            acquire_claim(root, "work.md", "task-1", "new-run", ["src/a.py"])
        self.assertEqual("already_claimed", raised.exception.code)

    def test_different_candidates_cannot_claim_overlapping_paths(self) -> None:
        root = self.make_repo()
        (root / "other.md").write_text("other\n", encoding="utf-8")
        acquire_claim(root, "work.md", "task-1", "run-a", ["src"])
        with self.assertRaises(ClaimError) as raised:
            acquire_claim(root, "other.md", "task-2", "run-b", ["src/a.py"])
        self.assertEqual("path_conflict", raised.exception.code)

    def make_unignored_repo(self, parent: str | None = None) -> Path:
        root = Path(tempfile.mkdtemp(dir=parent))
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
        (root / "work.md").write_text("work\n", encoding="utf-8")
        (root / "src").mkdir()
        subprocess.run(["git", "-C", str(root), "add", "work.md"], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "init"], check=True)
        return root

    def test_auto_local_exclude_keeps_git_status_clean(self) -> None:
        root = self.make_unignored_repo()
        claim = acquire_claim(root, "work.md", "task-1", "run-a", ["src/a.py"])
        self.assertIn("created_at", claim)
        self.assertEqual(claim["created_at"], claim["updated_at"])
        exclude_text = (root / ".git" / "info" / "exclude").read_text(encoding="utf-8")
        self.assertIn("/.shipglows-blitz/", exclude_text)
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual("", status.stdout.strip())
        # Second claim does not duplicate exclude entry.
        acquire_claim(root, "work.md", "task-2", "run-a", ["src/b.py"])
        exclude_lines = (root / ".git" / "info" / "exclude").read_text(encoding="utf-8").splitlines()
        self.assertEqual(1, exclude_lines.count("/.shipglows-blitz/"))

    def test_list_claims_is_readonly_and_detects_stale(self) -> None:
        root = self.make_unignored_repo()
        empty = list_claims(root)
        self.assertEqual([], empty["active"])
        self.assertFalse((root / ".shipglows-blitz").exists())
        exclude_path = root / ".git" / "info" / "exclude"
        if exclude_path.exists():
            self.assertNotIn("/.shipglows-blitz/", exclude_path.read_text(encoding="utf-8"))

        claim = acquire_claim(root, "work.md", "task-1", "run-a", ["src/a.py"])
        old_ts = (datetime.now(timezone.utc) - timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
        claim_path = root / ".shipglows-blitz" / "claims" / "active" / f"{claim['claim_key']}.json"
        payload = json.loads(claim_path.read_text(encoding="utf-8"))
        payload["created_at"] = old_ts
        claim_path.write_text(json.dumps(payload) + "\n", encoding="utf-8")

        listing = list_claims(root, stale_hours=12.0)
        self.assertEqual(1, len(listing["active"]))
        self.assertTrue(listing["active"][0]["stale"])
        self.assertGreaterEqual(listing["active"][0]["age_hours"], 24.9)

        with self.assertRaises(ClaimError) as raised:
            list_claims(root, stale_hours=-1.0)
        self.assertEqual("invalid_stale_hours", raised.exception.code)

    def test_owner_release_unlocks_candidate_and_rejects_non_owner(self) -> None:
        root = self.make_repo()
        claim = acquire_claim(root, "work.md", "task-1", "run-a", ["src/a.py"])
        with self.assertRaises(ClaimError) as raised:
            release_claim(root, str(claim["claim_key"]), "run-b", "skipped because blocked")
        self.assertEqual("owner_mismatch", raised.exception.code)

        with self.assertRaises(ClaimError) as secret_err:
            release_claim(root, str(claim["claim_key"]), "run-a", "token=supersecretvalue123")
        self.assertEqual("secret_detected", secret_err.exception.code)

        released = release_claim(root, str(claim["claim_key"]), "run-a", "needs runtime proof")
        self.assertEqual("released", released["status"])
        self.assertEqual("needs runtime proof", released["release_reason"])

        reclaimed = acquire_claim(root, "work.md", "task-1", "run-b", ["src/a.py"])
        self.assertEqual("active", reclaimed["status"])
        self.assertEqual("run-b", reclaimed["owner"])
        listing = list_claims(root, include_released=True)
        self.assertEqual(1, len(listing["released"]))

    def test_prune_requires_operator_approval(self) -> None:
        root = self.make_repo()
        claim = acquire_claim(root, "work.md", "task-1", "abandoned", ["src/a.py"])
        with self.assertRaises(ClaimError) as denied:
            prune_claim(root, str(claim["claim_key"]), operator_approved=False, reason="stale claim")
        self.assertEqual("operator_approval_required", denied.exception.code)
        self.assertEqual(1, len(list_claims(root)["active"]))

        pruned = prune_claim(root, str(claim["claim_key"]), operator_approved=True, reason="confirmed dead run")
        self.assertEqual("pruned", pruned["status"])
        self.assertEqual("confirmed dead run", pruned["prune_reason"])
        self.assertEqual(0, len(list_claims(root)["active"]))
        self.assertEqual(1, len(list_claims(root, include_released=True)["released"]))

    def test_handoff_record_upsert_validation_and_readonly_show(self) -> None:
        root = self.make_unignored_repo()
        with self.assertRaises(ClaimError) as missing:
            show_handoff(root, "blitz-20261226")
        self.assertEqual("handoff_not_found", missing.exception.code)
        self.assertFalse((root / ".shipglows-blitz").exists())

        with self.assertRaises(ClaimError) as escape:
            record_handoff(
                root,
                "blitz-20261226",
                "work.md",
                "s1",
                "applied_unverified",
                "sg-engineering",
                changed_paths=["../outside.py"],
            )
        self.assertEqual("path_escape", escape.exception.code)

        with self.assertRaises(ClaimError) as sec:
            record_handoff(
                root,
                "blitz-20261226",
                "work.md",
                "s1",
                "applied_unverified",
                "sg-engineering",
                notes="api_key=" + "sk_" + "live_" + "abcdefghijklmno",
            )
        self.assertEqual("secret_detected", sec.exception.code)

        record_handoff(
            root,
            "blitz-20261226",
            "work.md",
            "s1",
            "applied_unverified",
            "sg-engineering",
            changed_paths=["src/a.py"],
            deferred_commands=["pytest tests/test_a.py"],
            review_status="pass",
            notes="static slice complete",
        )
        # Upsert same (work_item, slice)
        updated = record_handoff(
            root,
            "blitz-20261226",
            "work.md",
            "s1",
            "applied_unverified",
            "sg-engineering",
            changed_paths=["src/a.py", "src/b.py"],
            deferred_commands=["pytest tests/test_a.py"],
            review_status="pass_with_risks",
            notes="added test file",
        )
        self.assertEqual(1, len(updated["entries"]))
        self.assertEqual(["src/a.py", "src/b.py"], updated["entries"][0]["changed_paths"])
        self.assertEqual("pass_with_risks", updated["entries"][0]["review_status"])

        shown = show_handoff(root, "blitz-20261226")
        self.assertEqual(updated, shown)
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual("", status.stdout.strip())

    def test_cli_list_release_prune_and_handoff(self) -> None:
        root = self.make_repo()
        self.assertEqual(0, main(["list", "--root", str(root)]))
        self.assertEqual(
            0,
            main(
                [
                    "handoff-record",
                    "--root",
                    str(root),
                    "--run-id",
                    "cli-run-1",
                    "--work-item",
                    "work.md",
                    "--slice",
                    "s1",
                    "--status",
                    "skipped",
                    "--owner-skill",
                    "sg-bug",
                    "--notes",
                    "needs runtime repro",
                ]
            ),
        )
        self.assertEqual(0, main(["handoff-show", "--root", str(root), "--run-id", "cli-run-1"]))


if __name__ == "__main__":
    unittest.main()
