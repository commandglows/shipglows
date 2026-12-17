#!/usr/bin/env python3
"""Regression tests for the executable Atlas operator shortcuts."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SHORTCUT = ROOT / "tools/shipglows_atlas_shortcut.py"
ATLAS_PATH = "atlas.json"


def atlas() -> dict:
    blank = {"quality": "unknown", "focus": False, "approval": None}
    return {
        "format_version": "2.0", "project": "test-atlas", "updated_at": "2026-08-02T00:00:00Z",
        "surfaces": [{"surface_id": "home.hero", "target_id": "home.hero.primary", "label": "Hero", "route_patterns": ["/"], "selectors": {"stable": "[data-sg-target=\"home.hero.primary\"]"}, "assessments": {"copy": dict(blank), "design": dict(blank)}, "function_ids": ["ordering.start"]}],
        "functions": [
            {"function_id": "ordering.start", "label": "Start order", "kind": "interaction", "operator_observable": True, "surface_ids": ["home.hero"], "dependencies": {"frontend": [], "backend": []}, "assessment": dict(blank)},
            {"function_id": "private.score", "label": "Private", "kind": "internal", "operator_observable": False, "surface_ids": [], "dependencies": {"backend": []}, "assessment": dict(blank)},
        ],
        "import_history": [],
    }


class AtlasShortcutTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.project = Path(self._temporary.name)
        self.atlas_path = self.project / ATLAS_PATH

    def git(self, *arguments: str) -> str:
        result = subprocess.run(["git", "-C", str(self.project), *arguments], text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def start(self, value: dict | None = None, *, commit: bool = True) -> None:
        self.atlas_path.write_text(json.dumps(value or atlas()), encoding="utf-8")
        if commit:
            self.git("init")
            self.git("config", "user.email", "atlas-tests@example.test")
            self.git("config", "user.name", "Atlas Tests")
            self.git("add", ATLAS_PATH)
            self.git("commit", "-m", "Atlas baseline")

    def run_shortcut(self, *tokens: str, dry_run: bool = False) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(SHORTCUT), *tokens, "--atlas", str(self.atlas_path), "--project-root", str(self.project)]
        if dry_run:
            command.append("--dry-run")
        return subprocess.run(command, text=True, capture_output=True, check=False)

    def stored(self) -> dict:
        return json.loads(self.atlas_path.read_text(encoding="utf-8"))

    def assert_refused(self, result: subprocess.CompletedProcess[str], *needles: str, code: int | None = None) -> dict:
        self.assertNotEqual(result.returncode, 0, result.stdout)
        if code is not None:
            self.assertEqual(result.returncode, code)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "refused")
        for needle in needles:
            self.assertIn(needle, report["error"])
        return report

    # --- forms applied (ATLAS-008 cycle, AC-17) -------------------------------------------------
    def test_atlas_008_each_form_applies_through_the_import_path(self) -> None:
        self.start()
        result = self.run_shortcut("sg-copy", ":bronze", "home.hero")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["target_id"], report["dimension"], report["previous_level"], report["new_level"], report["status"]), ("home.hero", "copy", "unknown", "bronze", "applied"))
        self.assertEqual(report["steps"], ["red", "bronze"])
        self.assertEqual(self.run_shortcut("sg-design", ":silver", "home.hero").returncode, 0)
        self.assertEqual(self.run_shortcut("sg-function", ":red", "ordering.start").returncode, 0)
        data = self.stored()
        self.assertEqual(data["surfaces"][0]["assessments"]["copy"]["quality"], "bronze")
        self.assertEqual(data["surfaces"][0]["assessments"]["design"]["quality"], "silver")
        self.assertEqual(data["functions"][0]["assessment"]["quality"], "red")
        self.assertEqual(data["functions"][1]["assessment"]["quality"], "unknown")
        self.assertEqual(len(data["import_history"]), 3)

    def test_same_level_is_a_noop_and_downgrade_follows_the_cycle(self) -> None:
        self.start()
        before = self.atlas_path.read_bytes()
        report = json.loads(self.run_shortcut("sg-copy", ":unknown", "home.hero").stdout)
        self.assertEqual(report["status"], "unchanged"); self.assertEqual(self.atlas_path.read_bytes(), before)
        self.assertEqual(self.run_shortcut("sg-copy", ":silver", "home.hero").returncode, 0)
        # Going back to red walks gold and diamond, so the importer's clean-worktree rule applies.
        self.assert_refused(self.run_shortcut("sg-copy", ":red", "home.hero"), "dirty repository")
        self.git("add", ATLAS_PATH); self.git("commit", "-m", "Silver copy")
        self.assertEqual(self.run_shortcut("sg-copy", ":red", "home.hero").returncode, 0)
        self.assertEqual(self.stored()["surfaces"][0]["assessments"]["copy"], {"quality": "red", "focus": False, "approval": None})

    def test_focus_is_preserved_when_the_quality_changes(self) -> None:
        value = atlas(); value["surfaces"][0]["assessments"]["design"]["focus"] = True
        self.start(value)
        self.assertEqual(self.run_shortcut("sg-design", ":red", "home.hero").returncode, 0)
        self.assertEqual(self.stored()["surfaces"][0]["assessments"]["design"], {"quality": "red", "focus": True, "approval": None})

    # --- Gold / Diamond: explicit instruction, import safeguards intact (AC-21, ATLAS-003) ----------
    def test_ac_21_gold_and_diamond_are_accepted_without_a_prompt(self) -> None:
        self.start()
        head = self.git("rev-parse", "HEAD")
        result = self.run_shortcut("sg-copy", ":gold", "home.hero")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertIn("explicit instruction", report["explicit_instruction"]); self.assertIn("home.hero", report["explicit_instruction"]); self.assertIn("copy", report["explicit_instruction"])
        approval = self.stored()["surfaces"][0]["assessments"]["copy"]["approval"]
        self.assertEqual(approval["commit"], head)
        self.git("add", ATLAS_PATH); self.git("commit", "-m", "Gold copy")
        result = self.run_shortcut("sg-copy", ":diamond", "home.hero")
        self.assertEqual(result.returncode, 0, result.stderr)
        renewed = self.stored()["surfaces"][0]["assessments"]["copy"]
        self.assertEqual(renewed["quality"], "diamond"); self.assertEqual(renewed["approval"]["previous_baseline_ref"], f"commit:{head}")
        self.assertEqual(self.stored()["surfaces"][0]["assessments"]["design"]["quality"], "unknown")

    def test_atlas_003_gold_function_uses_the_function_dimension_only(self) -> None:
        self.start()
        self.assertEqual(self.run_shortcut("sg-function", ":gold", "ordering.start").returncode, 0)
        data = self.stored()
        self.assertEqual(data["functions"][0]["assessment"]["quality"], "gold")
        self.assertEqual(data["surfaces"][0]["assessments"]["copy"]["quality"], "unknown")

    def test_gold_refuses_a_dirty_worktree_and_writes_nothing(self) -> None:
        self.start()
        (self.project / "uncommitted.txt").write_text("x", encoding="utf-8")
        before = self.atlas_path.read_bytes()
        for quality in ("gold", "diamond"):
            self.assert_refused(self.run_shortcut("sg-design", f":{quality}", "home.hero"), "dirty repository", code=1)
            self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_gold_refuses_a_missing_baseline_when_no_commit_exists(self) -> None:
        self.start(commit=False)
        subprocess.run(["git", "-C", str(self.project), "init"], capture_output=True, check=True)
        before = self.atlas_path.read_bytes()
        self.assert_refused(self.run_shortcut("sg-copy", ":gold", "home.hero"), "protected baseline", code=1)
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_gold_refuses_an_atlas_outside_the_repository(self) -> None:
        self.start()
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "atlas.json"; outside.write_text(json.dumps(atlas()), encoding="utf-8")
            before = outside.read_bytes()
            command = [sys.executable, str(SHORTCUT), "sg-copy", ":gold", "home.hero", "--atlas", str(outside), "--project-root", str(self.project)]
            result = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assert_refused(result, "inside the protected baseline project root")
            self.assertEqual(outside.read_bytes(), before)

    def test_gold_refuses_an_invalid_atlas_bundle(self) -> None:
        broken = atlas(); broken["surfaces"][0]["assessments"]["design"]["quality"] = "gold"
        self.start(broken)
        before = self.atlas_path.read_bytes()
        self.assert_refused(self.run_shortcut("sg-copy", ":red", "home.hero"), "approval baseline")
        self.assertEqual(self.atlas_path.read_bytes(), before)

    # --- rejections (ATLAS-011, AC-2) ---------------------------------------------------------------
    def test_sg_surface_is_rejected_with_guidance(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        report = self.assert_refused(self.run_shortcut("sg-surface", ":gold", "home.hero"), "copy, design and function separately", code=2)
        self.assertNotIn("sg-surface :gold", report.get("patch", ""))
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_quality_vocabulary_is_exact(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        for bad in (":rough", ":Gold", ":", "gold", ":gold:gold"):
            self.assert_refused(self.run_shortcut("sg-copy", bad, "home.hero"), code=2)
        self.assert_refused(self.run_shortcut("sg-copy", ":rough", "home.hero"), "unknown, red, bronze, silver, gold, diamond", code=2)
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_atlas_011_unregistered_and_wrong_kind_targets_are_rejected(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        self.assert_refused(self.run_shortcut("sg-copy", ":red", "home.heroo"), "not registered", code=1)
        self.assert_refused(self.run_shortcut("sg-function", ":red", "home.hero"), "is a surface", code=1)
        self.assert_refused(self.run_shortcut("sg-copy", ":red", "ordering.start"), "is a function", code=1)
        self.assert_refused(self.run_shortcut("sg-design", ":red", "home.hero.primary"), "not registered", code=1)
        report = self.assert_refused(self.run_shortcut("sg-function", ":red", "private.score"), "not an operator-observable function", code=1)
        self.assertNotIn("payments", json.dumps(report))
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_malformed_input_prints_the_usage_line(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        for tokens in ((), ("sg-copy",), ("sg-copy", ":red"), ("sg-copy", ":red", "home.hero", "extra"), ("sg-copy", ":red", ":bronze", "home.hero"), ("sg-copyy", ":red", "home.hero"), ("SG-COPY", ":red", "home.hero")):
            report = self.assert_refused(self.run_shortcut(*tokens), code=2)
            self.assertIn("sg-function :<quality> <function-id>", report["error"])
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_focus_forms_are_recognised_but_not_executable(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        for tokens in ((":focus", "home.hero"), ("sg-focus", "home.hero")):
            self.assert_refused(self.run_shortcut(*tokens), "focus is not executable", code=2)
        self.assertEqual(self.atlas_path.read_bytes(), before)

    # --- no-write guarantees (AC-24, ATLAS-013) -------------------------------------------------------
    def test_dry_run_prints_the_patch_and_leaves_the_atlas_byte_identical(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        for tokens in (("sg-copy", ":bronze", "home.hero"), ("sg-copy", ":gold", "home.hero")):
            result = self.run_shortcut(*tokens, dry_run=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "dry-run"); self.assertEqual(report["patch"]["kind"], "atlas_annotation_patch")
            self.assertEqual([item["annotation"]["quality"] for item in report["patch"]["annotations"]], report["steps"])
            self.assertEqual(self.atlas_path.read_bytes(), before)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_dry_run_reports_the_same_refusal_as_a_real_run(self) -> None:
        self.start(); (self.project / "dirty.txt").write_text("x", encoding="utf-8"); before = self.atlas_path.read_bytes()
        self.assert_refused(self.run_shortcut("sg-copy", ":gold", "home.hero", dry_run=True), "dirty repository")
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_atlas_013_a_failed_apply_leaves_the_atlas_byte_identical(self) -> None:
        self.start(); before = self.atlas_path.read_bytes()
        self.assert_refused(self.run_shortcut("sg-copy", ":red", "nope"))
        self.assertEqual(self.atlas_path.read_bytes(), before)
        missing = self.project / "missing.json"
        command = [sys.executable, str(SHORTCUT), "sg-copy", ":red", "home.hero", "--atlas", str(missing)]
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        self.assert_refused(result); self.assertFalse(missing.exists())
        self.assertEqual(self.atlas_path.read_bytes(), before)

    def test_stale_digest_cannot_happen_silently_the_patch_is_bound_to_the_current_atlas(self) -> None:
        self.start()
        self.assertEqual(self.run_shortcut("sg-copy", ":red", "home.hero").returncode, 0)
        self.assertEqual(self.run_shortcut("sg-copy", ":bronze", "home.hero").returncode, 0)
        self.assertEqual(self.stored()["surfaces"][0]["assessments"]["copy"]["quality"], "bronze")


if __name__ == "__main__":
    unittest.main()
