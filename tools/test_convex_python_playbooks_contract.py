#!/usr/bin/env python3
"""Contract checks for Convex and Python engineering playbooks and updated Python docs."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONVEX_PLAYBOOK = ROOT / "skills/references/convex-engineering-playbook.md"
PYTHON_PLAYBOOK = ROOT / "skills/references/python-engineering-playbook.md"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class ConvexPythonPlaybooksContractTests(unittest.TestCase):
    def test_convex_engineering_playbook_rules_and_no_react(self) -> None:
        text = _read("skills/references/convex-engineering-playbook.md")
        for marker in (
            'artifact_version: "1.1.0"',
            "status: active",
            "1.52.0",
            "1.51.2",
            "Node 22+",
            "signJwt",
            "ctx.auth.signJwt",
            "v.function()",
            "no-time-or-random-in-queries",
            "ai-files disable",
            "--cautiously-allow-production-pii",
            "--dangerously-enable-production-deployments",
            "two_account_isolation_test_playbook.md",
            "CONVEX-ENG-001",
            "CONVEX-ENG-005",
        ):
            self.assertIn(marker, text)
        self.assertIsNone(re.search(r"\b(?:React|Next\.js|ConvexProviderWithClerk|useConvexAuth)\b", text))

    def test_python_engineering_playbook_rules(self) -> None:
        text = _read("skills/references/python-engineering-playbook.md")
        for marker in (
            'artifact_version: "1.1.0"',
            "status: active",
            "uv.lock",
            "exclude-newer",
            "ruff check",
            "ruff format",
            "requires-python",
            "PEP 686",
            "lazy import",
            "frozendict",
            "sentinel",
            "profiling.sampling",
            "shell=True",
            "is_relative_to",
            "yaml.safe_load",
            "PY-ENG-001",
            "PY-ENG-005",
        ):
            self.assertIn(marker, text)

    def test_specialist_roles_and_routes_wired(self) -> None:
        convex_role = _read("skills/references/operator-roles/convex-specialist.md")
        self.assertIn("status: draft", convex_role)
        self.assertIn("skills/references/convex-engineering-playbook.md", convex_role)
        self.assertIn('artifact_version: "0.3.0"', convex_role)

        python_role = _read("skills/references/operator-roles/python-specialist.md")
        self.assertIn("status: draft", python_role)
        self.assertIn("skills/references/python-engineering-playbook.md", python_role)
        self.assertIn('artifact_version: "0.3.0"', python_role)

        build_route = _read("skills/001-sg-build/references/build-readiness-route.md")
        self.assertIn("skills/references/convex-engineering-playbook.md", build_route)
        self.assertIn("skills/references/python-engineering-playbook.md", build_route)

        tech_skill = _read("skills/010-sg-technical/SKILL.md")
        self.assertIn("convex-engineering-playbook.md", tech_skill)
        self.assertIn("python-engineering-playbook.md", tech_skill)

        tree_model = _read("skills/references/project-tree-model.md")
        self.assertIn("convex-engineering-playbook.md", tree_model)
        self.assertIn("python-engineering-playbook.md", tree_model)

    def test_updated_python_playbooks_aligned_for_2026(self) -> None:
        deps = _read("skills/010-sg-technical/references/dependency-audit-playbook.md")
        for marker in ("uv.lock", "exclude-newer", "uv pip list --outdated", "python-engineering-playbook.md"):
            self.assertIn(marker, deps)

        migrate = _read("skills/010-sg-technical/references/migration-playbook.md")
        for marker in ("requires-python", "uv.lock", "uv lock --upgrade", "lazy import", "python-engineering-playbook.md"):
            self.assertIn(marker, migrate)

        check = _read("skills/105-sg-check/references/check-execution-playbook.md")
        for marker in ("uv run", "ruff check", "uv.lock", "python-engineering-playbook.md"):
            self.assertIn(marker, check)

        py_convex = _read("skills/109-sg-auth-debug/references/python-convex.md")
        for marker in ("0.8.1", "uv.lock", "1.52.0", "signJwt", "convex-engineering-playbook.md", "python-engineering-playbook.md"):
            self.assertIn(marker, py_convex)
        self.assertFalse(py_convex.startswith("---"))


if __name__ == "__main__":
    unittest.main()
