#!/usr/bin/env python3
"""Stdlib-only contract and security tests for reusable GitHub Actions workflows."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = ROOT / ".github" / "workflows"
REUSABLE_WORKFLOWS = (
    "reusable-check-pins-and-sync.yml",
    "reusable-flutter-android-apk.yml",
    "reusable-flutter-windows-installer.yml",
)
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
INPUT_EXPR_RE = re.compile(r"\$\{\{\s*inputs\.")
SECRETS_INHERIT_RE = re.compile(r"secrets\s*:\s*inherit\b", re.IGNORECASE)
SECRET_EXPR_RE = re.compile(r"\$\{\{\s*secrets\.")
USES_LINE_RE = re.compile(r"^\s*(?:-\s*)?uses\s*:\s*([^\s#]+)")
RUN_LINE_RE = re.compile(r"^(\s*)(?:-\s*)?run\s*:\s*(.*)$")


def _top_level_blocks(raw: str) -> dict[str, list[str]]:
    """Split a YAML document into top-level key -> indented lines (rejecting tabs)."""
    blocks: dict[str, list[str]] = {}
    current_key: str | None = None
    for idx, line in enumerate(raw.splitlines(), start=1):
        if "\t" in line:
            raise AssertionError(f"Line {idx} contains a tab character (invalid YAML indentation)")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            m = re.match(r'^("?on"?|[A-Za-z0-9_-]+)\s*:(.*)$', line)
            if not m:
                raise AssertionError(f"Line {idx} is not a valid top-level YAML key: {line!r}")
            key = m.group(1).strip('"')
            current_key = key
            blocks[key] = [m.group(2).strip()] if m.group(2).strip() else []
        elif current_key is not None:
            blocks[current_key].append(line)
    return blocks


def _iter_run_scripts(raw: str) -> list[str]:
    scripts: list[str] = []
    lines = raw.splitlines()
    i = 0
    while i < len(lines):
        m = RUN_LINE_RE.match(lines[i])
        if not m:
            i += 1
            continue
        base_indent = len(m.group(1))
        rhs = m.group(2).strip()
        if rhs in {"|", "|-", "|+", ">", ">-", ">+"}:
            block: list[str] = []
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= base_indent:
                    break
                block.append(nxt)
                i += 1
            scripts.append("\n".join(block))
            continue
        if rhs:
            scripts.append(rhs)
        i += 1
    return scripts


class ReusableWorkflowContractTests(unittest.TestCase):
    def test_all_reusable_workflows_exist_and_follow_supply_chain_rules(self) -> None:
        for name in REUSABLE_WORKFLOWS:
            path = WORKFLOWS_DIR / name
            with self.subTest(workflow=name):
                self.assertTrue(path.is_file(), f"Missing reusable workflow: {path}")
                raw = path.read_text(encoding="utf-8")
                blocks = _top_level_blocks(raw)

                # Must trigger ONLY via workflow_call
                on_keys = [
                    line.split(":", 1)[0].strip()
                    for line in blocks.get("on", [])
                    if re.match(r"^  [A-Za-z0-9_-]+\s*:", line)
                ]
                self.assertEqual(on_keys, ["workflow_call"], f"{name} must trigger on workflow_call only")

                # Least-privilege top-level permissions
                perm_lines = [line.strip() for line in blocks.get("permissions", [])]
                self.assertEqual(perm_lines, ["contents: read"], f"{name} permissions must be contents: read only")

                # No secrets: inherit anywhere and no secrets in top-level env
                self.assertIsNone(SECRETS_INHERIT_RE.search(raw))
                for line in blocks.get("env", []):
                    self.assertIsNone(
                        SECRET_EXPR_RE.search(line),
                        f"Top-level env in {name} must not reference secrets: {line!r}",
                    )

                # Every external uses: must be pinned to 40-char SHA, and checkout must disable persist-credentials
                lines = raw.splitlines()
                for idx, line in enumerate(lines):
                    if line.lstrip().startswith("#"):
                        continue
                    um = USES_LINE_RE.match(line)
                    if not um:
                        continue
                    target = um.group(1)
                    if target.startswith("./") or target.startswith("docker://"):
                        continue
                    self.assertIn("@", target, f"Action must be pinned by SHA: {target}")
                    action_repo, ref = target.split("@", 1)
                    self.assertRegex(ref, SHA40_RE, f"Action not pinned to 40-char SHA: {target}")
                    if action_repo == "actions/checkout":
                        step_block = "\n".join(lines[idx : min(len(lines), idx + 12)])
                        self.assertRegex(
                            step_block,
                            r"\bpersist-credentials\s*:\s*false\b",
                            f"actions/checkout in {name} must set persist-credentials: false",
                        )

                # Zero direct inputs.* interpolation inside run: shell scripts
                for script in _iter_run_scripts(raw):
                    self.assertIsNone(
                        INPUT_EXPR_RE.search(script),
                        f"Direct inputs.* interpolation inside run script in {name}",
                    )

    def test_security_pattern_probe_reports_zero_critical_or_high(self) -> None:
        rel_paths = [f".github/workflows/{name}" for name in REUSABLE_WORKFLOWS]
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "security_pattern_probe.py"),
                "--project-root",
                str(ROOT),
                "scan",
                "--paths",
                *rel_paths,
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        report = json.loads(proc.stdout)
        summary = report.get("summary") or {}
        self.assertEqual(summary.get("critical", 0), 0, json.dumps(report.get("findings"), indent=2))
        self.assertEqual(summary.get("high", 0), 0, json.dumps(report.get("findings"), indent=2))

    def test_reusable_check_pins_inline_script_accepts_clean_and_rejects_broken(self) -> None:
        wf_text = (WORKFLOWS_DIR / "reusable-check-pins-and-sync.yml").read_text(encoding="utf-8")
        marker = "          python3 - <<'PY'\n"
        start = wf_text.index(marker) + len(marker)
        end = wf_text.index("\n          PY", start)
        snippet = textwrap.dedent(wf_text[start:end])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site = root / "site"
            site.mkdir()
            (site / "package.json").write_text(
                json.dumps({
                    "packageManager": "pnpm@10.0.0",
                    "dependencies": {"@shipglows/astro": "link:../../shipglows-astro-engine/packages/content"},
                }),
                encoding="utf-8",
            )
            (site / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
            (site / "engine-refs").write_text(f"astro-engine {'a' * 40}\n", encoding="utf-8")

            ok = subprocess.run([sys.executable, "-c", snippet], cwd=root, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)
            self.assertIn("OK", ok.stdout)

            # Break SHA and add duplicate lockfile
            (site / "engine-refs").write_text("astro-engine main\n", encoding="utf-8")
            (site / "package-lock.json").write_text("{}\n", encoding="utf-8")
            bad = subprocess.run([sys.executable, "-c", snippet], cwd=root, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("invalid SHA", bad.stderr)
            self.assertIn("multiple lockfiles", bad.stderr)


if __name__ == "__main__":
    unittest.main()
