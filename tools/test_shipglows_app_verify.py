#!/usr/bin/env python3
"""Unit and anti-cheat contract tests for tools/shipglows_app_verify.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import shipglows_app_verify as av

ROOT = Path(__file__).resolve().parents[1]
SPEC_MIN = "---\nartifact: spec\n---\n# Spec Change\n"


def _atlas_payload(*, design_quality: str = "gold") -> dict:
    return {
        "format_version": "2.0",
        "project": "demo-app",
        "updated_at": "2026-12-05T00:00:00Z",
        "surfaces": [
            {
                "surface_id": "home.hero",
                "target_id": "home.hero.primary",
                "label": "Hero banner",
                "route_patterns": ["/"],
                "selectors": {"stable": "[data-sg-target='home.hero.primary']"},
                "assessments": {
                    "copy": {"quality": "silver", "focus": False, "approval": None},
                    "design": {"quality": design_quality, "focus": False, "approval": None},
                },
                "function_ids": ["ordering.start"],
            }
        ],
        "functions": [
            {
                "function_id": "ordering.start",
                "label": "Start ordering flow",
                "kind": "interaction",
                "operator_observable": True,
                "surface_ids": ["home.hero"],
                "dependencies": {"frontend": [], "backend": []},
                "assessment": {"quality": "unknown", "focus": False, "approval": None},
            }
        ],
        "import_history": [],
    }


def _valid_harness(
    slug: str = "home-hero",
    *,
    assertions: list[str] | None = None,
    atlas_surfaces: list[str] | None = None,
    atlas_functions: list[str] | None = None,
) -> str:
    sids = atlas_surfaces if atlas_surfaces is not None else ["home.hero"]
    fids = atlas_functions if atlas_functions is not None else ["ordering.start"]
    rows = assertions or [
        f"- [ ] VER-{slug.upper()}-001 [MUST] Hero headline and primary button are visible without clipping.",
        f"- [ ] VER-{slug.upper()}-002 [MUST] Clicking CTA navigates to onboarding cleanly.",
    ]
    return "\n".join(
        [
            "---",
            "artifact: verification_harness",
            f"surface_id: {slug}",
            f"atlas_surface_ids: {json.dumps(sids)}",
            f"atlas_function_ids: {json.dumps(fids)}",
            "status: active",
            'updated: "2026-12-05"',
            "---",
            "",
            f"# Verification Harness: {slug}",
            "",
            "## Routes",
            "",
            "- `/`",
            "",
            "## Preconditions",
            "",
            "- Seed user session cleanly.",
            "",
            "## Assertions",
            "",
            *rows,
            "",
            "## Evidence Commands",
            "",
            "```text",
            "npm test",
            "```",
            "",
        ]
    )


class ShipGlowsAppVerifyTests(unittest.TestCase):
    def _run_cli(self, project: Path, *argv: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "shipglows_app_verify.py"), "--project-root", str(project), "--format", "json", *argv],
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {"error": proc.stderr}
        return proc.returncode, payload

    def test_scaffold_without_and_with_atlas_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            code, payload = self._run_cli(project, "scaffold", "--surface", "checkout")
            self.assertEqual(0, code, payload)
            self.assertEqual(["shipglows_data/workflow/verification/checkout.md"], payload["created"])
            self.assertFalse(payload["atlas_used"])

            code, val = self._run_cli(project, "validate")
            self.assertEqual(0, code, val)
            self.assertEqual(1, val["files_checked"])

            atlas_path = project / av.ATLAS_REL
            atlas_path.parent.mkdir(parents=True, exist_ok=True)
            atlas_bytes = json.dumps(_atlas_payload()).encode("utf-8")
            atlas_path.write_bytes(atlas_bytes)

            code, payload = self._run_cli(project, "scaffold", "--from-atlas")
            self.assertEqual(0, code, payload)
            self.assertIn("shipglows_data/workflow/verification/home-hero.md", payload["created"])
            self.assertTrue(payload["atlas_used"])
            self.assertEqual(atlas_bytes, atlas_path.read_bytes())

            # Second run without --force preserves existing harness.
            hero_path = project / "shipglows_data/workflow/verification/home-hero.md"
            hero_path.write_text(_valid_harness("home-hero"), encoding="utf-8")
            code, again = self._run_cli(project, "scaffold", "--from-atlas")
            self.assertEqual(0, code, again)
            self.assertIn("shipglows_data/workflow/verification/home-hero.md", again["skipped_existing"])
            self.assertIn("VER-HOME-HERO-002", hero_path.read_text(encoding="utf-8"))

    def test_validate_rejects_malformed_duplicates_skips_secrets_size_and_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            vdir = project / av.VERIFICATION_DIR_REL
            vdir.mkdir(parents=True, exist_ok=True)

            # Duplicate assertion ID and skip marker.
            bad_harness = _valid_harness(
                "login",
                assertions=[
                    "- [ ] VER-LOGIN-001 [MUST] User can submit email form.",
                    "- [ ] VER-LOGIN-001 [MUST] Duplicate ID breaks uniqueness check.",
                    "- [ ] VER-LOGIN-002 [MUST] skip temporary check for now.",
                ],
                atlas_surfaces=[],
                atlas_functions=[],
            )
            (vdir / "login.md").write_text(bad_harness, encoding="utf-8")
            code, res = self._run_cli(project, "validate", "--surface", "login")
            self.assertEqual(1, code)
            joined = "\n".join(res["errors"])
            self.assertIn("duplicate assertion ID", joined)
            self.assertIn("skip/placeholder marker", joined)

            # Secret leak rejection.
            (vdir / "login.md").write_text(
                _valid_harness(
                    "login",
                    assertions=["- [ ] VER-LOGIN-001 [MUST] Token sk_live_1234567890abcdef fails safely."],
                    atlas_surfaces=[],
                    atlas_functions=[],
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "validate", "--surface", "login")
            self.assertEqual(1, code)
            self.assertIn("secret", "\n".join(res["errors"]).lower())

            # Oversized harness (> 512 KiB).
            (vdir / "login.md").write_text("x" * (av.MAX_FILE_BYTES + 32), encoding="utf-8")
            code, res = self._run_cli(project, "validate", "--surface", "login")
            self.assertEqual(1, code)
            self.assertEqual("file_too_large", res.get("error_code"))

            # Path traversal rejected cleanly.
            code, res = self._run_cli(project, "audit-diff", "--before", "../escape.md", "--after", "shipglows_data/workflow/verification/login.md")
            self.assertEqual(1, code)
            self.assertIn(res.get("error_code"), {"path_escape", "invalid_slug", "missing_file"})

    def test_sync_check_atlas_coverage_and_stale_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            # Missing Atlas passes by default, fails with --require-atlas.
            code, res = self._run_cli(project, "sync-check")
            self.assertEqual(0, code, res)
            self.assertFalse(res["atlas_present"])
            code, res = self._run_cli(project, "sync-check", "--require-atlas")
            self.assertEqual(1, code)

            # Add gold surface without harness -> fails sync-check.
            atlas_path = project / av.ATLAS_REL
            atlas_path.parent.mkdir(parents=True, exist_ok=True)
            atlas_path.write_text(json.dumps(_atlas_payload(design_quality="gold")), encoding="utf-8")
            code, res = self._run_cli(project, "sync-check")
            self.assertEqual(1, code)
            self.assertEqual(["home.hero"], res["uncovered_protected_surfaces"])

            # Add valid harness covering home.hero + stale ref -> fails stale check; clean ref -> passes.
            vdir = project / av.VERIFICATION_DIR_REL
            vdir.mkdir(parents=True, exist_ok=True)
            harness = vdir / "home-hero.md"
            harness.write_text(_valid_harness("home-hero", atlas_surfaces=["home.hero", "ghost.page"]), encoding="utf-8")
            code, res = self._run_cli(project, "sync-check")
            self.assertEqual(1, code)
            self.assertTrue(any("ghost.page" in msg for msg in res["stale_atlas_refs"]))

            harness.write_text(_valid_harness("home-hero"), encoding="utf-8")
            code, res = self._run_cli(project, "sync-check", "--strict")
            self.assertEqual(0, code, res)

    def test_audit_diff_before_after_blocks_cheat_and_allows_authorized_spec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            vdir = project / av.VERIFICATION_DIR_REL
            vdir.mkdir(parents=True, exist_ok=True)
            before = vdir / "before.md"
            after = vdir / "after.md"
            spec = project / "shipglows_data/workflow/specs/relax-hero.md"
            spec.parent.mkdir(parents=True, exist_ok=True)
            spec.write_text(SPEC_MIN, encoding="utf-8")

            before.write_text(_valid_harness("after"), encoding="utf-8")

            # Additive assertion is permitted cleanly.
            after.write_text(
                _valid_harness(
                    "after",
                    assertions=[
                        "- [ ] VER-AFTER-001 [MUST] Hero headline and primary button are visible without clipping.",
                        "- [ ] VER-AFTER-002 [MUST] Clicking CTA navigates to onboarding cleanly.",
                        "- [ ] VER-AFTER-003 [SHOULD] Secondary link focuses cleanly on Tab navigation.",
                    ],
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "audit-diff", "--before", "shipglows_data/workflow/verification/before.md", "--after", "shipglows_data/workflow/verification/after.md")
            self.assertEqual(0, code, res)

            # Removing an assertion or downgrading [MUST] fails without spec auth.
            after.write_text(
                _valid_harness(
                    "after",
                    assertions=["- [ ] VER-AFTER-001 [SHOULD] Hero headline and primary button are visible without clipping."],
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "audit-diff", "--before", "shipglows_data/workflow/verification/before.md", "--after", "shipglows_data/workflow/verification/after.md")
            self.assertEqual(1, code)
            joined = "\n".join(res["violations"])
            self.assertIn("VER-AFTER-002", joined)
            self.assertIn("downgraded from [MUST] to [SHOULD]", joined)

            # Authorized spec change permits assertion removal/downgrade.
            code, res = self._run_cli(
                project,
                "audit-diff",
                "--before",
                "shipglows_data/workflow/verification/before.md",
                "--after",
                "shipglows_data/workflow/verification/after.md",
                "--allow-spec-change",
                "shipglows_data/workflow/specs/relax-hero.md",
            )
            self.assertEqual(0, code, res)
            self.assertEqual("shipglows_data/workflow/specs/relax-hero.md", res["authorized_spec"])

            # Nonexistent spec path fails cleanly.
            code, _ = self._run_cli(
                project,
                "audit-diff",
                "--before",
                "shipglows_data/workflow/verification/before.md",
                "--after",
                "shipglows_data/workflow/verification/after.md",
                "--allow-spec-change",
                "shipglows_data/workflow/specs/missing.md",
            )
            self.assertEqual(1, code)

            # Secret leaks are NEVER bypassed even when --allow-spec-change is passed.
            after.write_text(
                _valid_harness(
                    "after",
                    assertions=["- [ ] VER-AFTER-001 [MUST] Uses secret sk_live_abcdefghijklmnop in assertion."],
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(
                project,
                "audit-diff",
                "--before",
                "shipglows_data/workflow/verification/before.md",
                "--after",
                "shipglows_data/workflow/verification/after.md",
                "--allow-spec-change",
                "shipglows_data/workflow/specs/relax-hero.md",
            )
            self.assertEqual(1, code)
            self.assertIn("secret", "\n".join(res["violations"]).lower())

    def test_audit_diff_git_repo_blocks_removed_and_deleted_harness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            vdir = project / av.VERIFICATION_DIR_REL
            vdir.mkdir(parents=True, exist_ok=True)
            harness = vdir / "home-hero.md"
            harness.write_text(_valid_harness("home-hero"), encoding="utf-8")
            spec = project / "shipglows_data/workflow/specs/drop-hero.md"
            spec.parent.mkdir(parents=True, exist_ok=True)
            spec.write_text(SPEC_MIN, encoding="utf-8")

            for cmd in (
                ("git", "init"),
                ("git", "config", "user.email", "tests@example.test"),
                ("git", "config", "user.name", "App Verify Tests"),
                ("git", "add", "."),
                ("git", "commit", "-m", "baseline harness"),
            ):
                proc = subprocess.run(["git", "-C", str(project), *cmd[1:]], text=True, capture_output=True, check=False)
                self.assertEqual(0, proc.returncode, proc.stderr)

            # Delete an assertion in working tree -> audit-diff --base HEAD fails.
            harness.write_text(
                _valid_harness(
                    "home-hero",
                    assertions=["- [ ] VER-HOME-HERO-001 [MUST] Hero headline and primary button are visible without clipping."],
                ),
                encoding="utf-8",
            )
            code, res = self._run_cli(project, "audit-diff", "--base", "HEAD")
            self.assertEqual(1, code)
            self.assertIn("VER-HOME-HERO-002", "\n".join(res["violations"]))

            # Deleting whole harness file fails without spec authorization and passes with spec change.
            harness.unlink()
            code, res = self._run_cli(project, "audit-diff", "--base", "HEAD")
            self.assertEqual(1, code)
            self.assertTrue(any("deleted" in v for v in res["violations"]))

            code, res = self._run_cli(
                project,
                "audit-diff",
                "--base",
                "HEAD",
                "--allow-spec-change",
                "shipglows_data/workflow/specs/drop-hero.md",
            )
            self.assertEqual(0, code, res)


if __name__ == "__main__":
    unittest.main()
