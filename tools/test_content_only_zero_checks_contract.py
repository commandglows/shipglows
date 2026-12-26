#!/usr/bin/env python3
"""Contract checks enforcing zero automated checks on content-only changes."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

from tools import pre_push_gate as gate

ROOT = Path(__file__).resolve().parents[1]

UPDATED_ZERO_CHECK_FILES = {
    "cli/windows/ShipGlows.AgentInstructions.psm1": "ZERO build, test, lint, type/schema check or astro sync (even before push)",
    "skills/000-shipglows/SKILL.md": "zero build, test, lint, type/schema check, or astro sync",
    "skills/000-shipglows/references/router-routing.md": "never trigger any build, compilation, test, lint, type/schema check, `astro sync`, or automated",
    "skills/007-sg-content/SKILL.md": "run zero build, test, lint, type/schema check, astro sync, or automated check",
    "skills/007-sg-content/references/content-delivery-and-proof.md": "never trigger a build, compilation, type check, lint, test, `astro sync`, or automated technical check",
    "skills/200-sg-redact/SKILL.md": "run zero build, compilation, test, lint, type/schema check, `astro sync`, or automated check",
    "skills/200-sg-redact/references/redaction-quality-and-reporting.md": "run zero build, compilation, test, lint, type/schema check, or `astro sync`",
    "skills/201-sg-enrich/SKILL.md": "run zero build, compilation, test, lint, type/schema check, `astro sync`, or automated check",
    "skills/201-sg-enrich/references/enrichment-quality-and-reporting.md": "run zero build, compilation, test, lint, type/schema check, or `astro sync`",
    "skills/406-sg-seo/SKILL.md": "run zero build, compilation, test, lint, type/schema check, `astro sync`, or automated technical check",
    "skills/references/astro-site-playbook.md": "Never run them (nor `astro sync`) for content-only edits.",
    "skills/references/content-tree-model.md": "run zero build, test, `astro sync`, or automated check",
    "skills/005-sg-ship/references/ship-execution-playbook.md": "use no extra automated check for a low-risk doc-only or content-only change",
    "skills/103-sg-verify/references/verification-coherence.md": "with zero build, test, `astro sync`, or automated technical check",
    "skills/709-sg-auto/references/auto-improvement-loop.md": "run zero build, test, lint,\n   type/schema check, or `astro sync`",
    "skills/references/operator-roles/astro-specialist.md": "run zero build, test, lint, `astro check`, or `astro sync`",
}

REMOVED_LOOPHOLES = (
    "schemas validate before push",
    "Validate the project content schema or build when practical",
    "also runs on `site/` content edits before any push",
)


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), "-c", "core.hooksPath=.git/hooks-disabled", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout.strip()


class ContentOnlyZeroChecksContractTests(unittest.TestCase):
    def test_all_updated_surfaces_state_zero_checks_and_remove_loopholes(self) -> None:
        for rel_path, expected in UPDATED_ZERO_CHECK_FILES.items():
            text = (ROOT / rel_path).read_text(encoding="utf-8").replace("\r\n", "\n")
            with self.subTest(file=rel_path):
                self.assertIn(expected, text)
                for loophole in REMOVED_LOOPHOLES:
                    self.assertNotIn(loophole, text)

    def test_pre_push_gate_runs_zero_commands_on_content_only_astro_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "site_repo"
            repo.mkdir()
            _git(repo, "init", "-b", "main")
            _git(repo, "config", "user.email", "test@example.com")
            _git(repo, "config", "user.name", "Test User")
            site = repo / "site"
            site.mkdir()
            (site / "package.json").write_text(
                json.dumps(
                    {
                        "name": "site",
                        "scripts": {"check": "astro check"},
                        "dependencies": {"astro": "^7.5.2"},
                    }
                ),
                encoding="utf-8",
            )
            (site / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "init")

            called: list[tuple[list[str], Path]] = []

            def fake_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
                called.append((list(cmd), cwd))
                return (0, "", "")

            for changed in (
                ["site/src/content/articles/fr/a.md"],
                ["site/src/content/taxonomy.yaml"],
                ["site/src/content/redirects.json"],
            ):
                called.clear()
                rc, errs = gate.run_check(
                    repo, explicit_changed_files=changed, runner=fake_runner
                )
                with self.subTest(changed=changed):
                    self.assertEqual(rc, 0, errs)
                    self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
