#!/usr/bin/env python3
"""Regression scenarios for the anchored-reference lint."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.append(_TOOLS_DIR)

from markdown_sections import Section  # noqa: E402

from tools.reference_anchor_lint import (  # noqa: E402
    ROOT,
    Reference,
    check_reference,
    main,
    match_anchor,
)


GUIDE = "# Guide\n\n## Setup\n\n### Windows\n\n## Other\n\n### Windows\n\n## Modes\n"
SLUGS = ["guide", "setup", "windows", "other", "windows-2", "modes"]


class ReferenceAnchorLintTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()
        self.root = self.base / "repo"
        self.root.mkdir()

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def run_cli(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(list(args))
        return code, out.getvalue()

    def run_json(self, *args: str) -> tuple[int, dict]:
        code, out = self.run_cli("--root", str(self.root), "--format", "json", *args)
        return code, json.loads(out)

    def skill_with(self, *lines: str) -> None:
        self.write("skills/alpha/SKILL.md", "# Alpha\n\n" + "\n".join(lines) + "\n")
        self.write("skills/alpha/references/guide.md", GUIDE)

    def test_every_path_form_resolves(self) -> None:
        self.skill_with(
            "- `$SHIPGLOWS_ROOT/skills/alpha/references/guide.md#modes`",
            "- `${SHIPGLOWS_ROOT}/skills/alpha/references/guide.md#modes`",
            "- `skills/alpha/references/guide.md#modes`",
            "- `references/guide.md#modes`",
            "- `./sibling.md#modes`",
            "- `sibling.md#modes`",
            "- [link](references/guide.md#modes)",
            "- [up](./references/deep.md#modes)",
            "- `shipglows_data/technical/tech.md#modes`",
            "- `templates/t.md#modes`",
        )
        self.write("skills/alpha/sibling.md", GUIDE)
        self.write("skills/alpha/references/deep.md", "# Deep\n\n## Modes\n\n[up](../sibling.md#modes)\n")
        self.write("shipglows_data/technical/tech.md", GUIDE)
        self.write("templates/t.md", GUIDE)
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["checked"], 11)
        self.assertEqual(payload["findings"], [])

    def test_anchor_forms_slug_path_suffix_and_duplicate(self) -> None:
        self.skill_with(
            "`guide.md#setup`",
            "`references/guide.md#windows`",
            "`references/guide.md#windows-2`",
            "`references/guide.md#guide/setup/windows`",
            "`references/guide.md#setup/windows`",
            "`references/guide.md#other/windows-2`",
        )
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["checked"], 6)

    def test_bare_name_falls_back_to_shared_references(self) -> None:
        self.write("skills/alpha/SKILL.md", "# Alpha\n\n`shared.md#modes`\n`nowhere.md#modes`\n")
        self.write("skills/references/shared.md", GUIDE)
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        self.assertEqual(payload["checked"], 2)
        self.assertEqual(len(payload["findings"]), 1)
        finding = payload["findings"][0]
        self.assertEqual(finding["code"], "missingFile")
        self.assertEqual(finding["reference"], "nowhere.md#modes")
        self.assertEqual(len(finding["candidates"]), 3)

    def test_missing_file_is_flagged(self) -> None:
        self.skill_with("`skills/alpha/nope.md#modes`")
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        finding = payload["findings"][0]
        self.assertEqual(finding["code"], "missingFile")
        self.assertEqual(finding["resolved"], "skills/alpha/nope.md")

    def test_missing_anchor_lists_available_slugs(self) -> None:
        self.skill_with("`references/guide.md#absent`")
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        finding = payload["findings"][0]
        self.assertEqual(finding["code"], "missingAnchor")
        self.assertEqual(finding["candidates"], SLUGS)

    def test_missing_anchor_caps_candidates_at_ten(self) -> None:
        headings = "\n".join(f"## Heading {number}\n" for number in range(1, 13))
        self.write("skills/alpha/SKILL.md", "`references/long.md#absent`\n")
        self.write("skills/alpha/references/long.md", headings)
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        self.assertEqual(len(payload["findings"][0]["candidates"]), 10)

    def test_ambiguous_suffix_is_reported_by_check_reference(self) -> None:
        # parse_sections gives every slug a unique id, so a real document cannot
        # produce two suffix matches. Synthetic sections exercise the branch.
        self.skill_with("`references/guide.md#shared/leaf`")
        first = Section(slug="leaf", title="Leaf", level=3, start=0, end=1, path=("root", "a", "shared", "leaf"))
        second = Section(slug="leaf-2", title="Leaf", level=3, start=1, end=2, path=("root", "b", "shared", "leaf"))
        ref = Reference(
            source=(self.root / "skills/alpha/SKILL.md").resolve(),
            line=3,
            path="references/guide.md",
            anchor="shared/leaf",
            in_link=False,
        )
        self.assertEqual(len(match_anchor([first, second], "shared/leaf")), 2)
        found = check_reference(ref, self.root.resolve(), lambda _path: [first, second])
        self.assertIsNotNone(found)
        self.assertEqual(found.code, "ambiguousAnchor")
        self.assertEqual(found.candidates, ("root/a/shared/leaf", "root/b/shared/leaf"))

    def test_escape_outside_root_is_flagged(self) -> None:
        (self.base / "outside.md").write_text(GUIDE, encoding="utf-8")
        self.skill_with("`$SHIPGLOWS_ROOT/../outside.md#modes`")
        code, out = self.run_cli("--root", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("missingFile", out)
        self.assertIn("escapes the repository root", out)

    def test_fenced_code_is_ignored_and_inline_code_is_checked(self) -> None:
        self.skill_with(
            "```text",            # line 3
            "`skills/alpha/nope.md#modes`",
            "```",                # line 5
            "~~~",                # line 6
            "references/nope.md#modes",
            "~~~",                # line 8
            "`skills/alpha/nope.md#modes`",  # line 9
        )
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        self.assertEqual(payload["checked"], 1)
        self.assertEqual([finding["line"] for finding in payload["findings"]], [9])

    def test_urls_are_not_references(self) -> None:
        self.skill_with("See https://example.com/guide.md#modes for context.")
        code, payload = self.run_json()
        self.assertEqual(code, 0)
        self.assertEqual(payload["checked"], 0)

    def test_line_numbers_point_at_the_reference(self) -> None:
        self.skill_with(
            "plain line",
            "another line",
            "`references/guide.md#nope`",
            "",
            "`references/guide.md#modes`",
            "`references/guide.md#zzz`",
        )
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        # skill_with puts "# Alpha" and a blank line first, so the body starts at line 3.
        self.assertEqual(
            [(item["line"], item["code"]) for item in payload["findings"]],
            [(5, "missingAnchor"), (8, "missingAnchor")],
        )

    def test_plain_references_only_checked_with_flag(self) -> None:
        self.skill_with("`references/missing.md`")
        code, payload = self.run_json()
        self.assertEqual((code, payload["checked"], payload["findings"]), (0, 0, []))
        code, payload = self.run_json("--check-plain")
        self.assertEqual(code, 1)
        self.assertEqual(payload["checked"], 1)
        self.assertEqual(payload["findings"][0]["code"], "missingFile")

    def test_default_scan_set_and_explicit_paths(self) -> None:
        self.skill_with("`references/guide.md#modes`")
        self.write("AGENT.md", "`skills/alpha/references/guide.md#absent`\n")
        self.write("docs/x.md", "`skills/alpha/nope.md#modes`\n")
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        self.assertEqual([item["file"] for item in payload["findings"]], ["AGENT.md"])
        code, payload = self.run_json("docs")
        self.assertEqual(code, 1)
        self.assertEqual([item["file"] for item in payload["findings"]], ["docs/x.md"])

    def test_usage_errors_exit_two(self) -> None:
        code, _ = self.run_cli("--root", str(self.root), "does-not-exist")
        self.assertEqual(code, 2)
        code, _ = self.run_cli("--root", str(self.base / "missing-root"))
        self.assertEqual(code, 2)

    def test_real_repo_default_scan_exits_zero(self) -> None:
        result = subprocess.run(
            [sys.executable, "tools/reference_anchor_lint.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout.strip(), r"\d+ anchored references checked, 0 findings$")


if __name__ == "__main__":
    unittest.main()
