from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.normative_preservation_check import (
    is_normative,
    main,
    normative_sentences,
)


BASE_AGENT = """---
name: demo
description: "Never read this frontmatter as a rule at all."
---
# Demo

## You must read this heading as a rule

- You must never push to main without explicit approval from Diane.
- **Always** run the lint gate before handing off the change.
- Ne pas modifier les fichiers des autres sessions sans accord.
- Don’t skip the review gate for any change at all.

Background describing the project layout and its history.

```text
This code sample must never be treated as a rule even though it says must.
```
"""

RULE_1 = "You must never push to main without explicit approval from Diane"
RULE_2 = "Always run the lint gate before handing off the change"
RULE_3 = "Ne pas modifier les fichiers des autres sessions sans accord"
RULE_4 = "Don't skip the review gate for any change at all"
ALL_RULES = "".join(f"- {rule}.\n" for rule in (RULE_1, RULE_2, RULE_3, RULE_4))
RULE_X = "Never leak the staging credentials in any skill file"


class Repo:
    """A throwaway git repository with one committed base state."""

    def __init__(self, test: unittest.TestCase) -> None:
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        test.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git("init", "-q")

    def git(self, *args: str) -> None:
        subprocess.run(
            ["git", "-C", str(self.root), "-c", "commit.gpgsign=false", *args],
            check=True,
            capture_output=True,
        )

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def delete(self, rel: str) -> None:
        (self.root / rel).unlink()

    def commit(self, message: str = "base") -> None:
        self.git("add", "-A")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", message)

    def check(self, *args: str, fmt: str = "json") -> tuple[int, str]:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = main(["--root", str(self.root), "--base", "HEAD", "--format", fmt, *args])
        return code, buffer.getvalue()

    def report(self, *args: str) -> tuple[int, dict]:
        code, out = self.check(*args)
        return code, json.loads(out)


def classes(report: dict, rel: str) -> dict[str, dict]:
    """Map each finding sentence (casefolded) of one file to its finding."""
    file_entry = next(item for item in report["files"] if item["path"] == rel)
    return {finding["sentence"].casefold(): finding for finding in file_entry["findings"]}


class ExtractionTests(unittest.TestCase):
    def test_detects_english_and_french_normative_sentences(self) -> None:
        self.assertTrue(is_normative("Never push without approval"))
        self.assertTrue(is_normative("Il doit relire le plan avant le commit"))
        self.assertTrue(is_normative("Jamais de push sans accord de Diane"))
        self.assertTrue(is_normative("Ne pas toucher aux fichiers étrangers"))
        self.assertFalse(is_normative("Ce fichier décrit la structure du projet"))
        self.assertFalse(is_normative("The sky is blue and the grass is green"))

    def test_extracts_only_normative_units_in_order(self) -> None:
        self.assertEqual(normative_sentences(BASE_AGENT), [RULE_1, RULE_2, RULE_3, RULE_4])

    def test_ignores_frontmatter_code_headings_and_short_sentences(self) -> None:
        text = (
            "---\nname: x\nnote: must stay out of the rules list here\n---\n"
            "# Never a rule because it is a heading\n"
            "```\nalways do this in code only, never in prose\n```\n"
            "Never do it.\n"
        )
        self.assertEqual(normative_sentences(text), [])

    def test_splits_sentences_on_terminal_punctuation(self) -> None:
        text = "Background is here. Never bypass the release gate for any reason."
        self.assertEqual(normative_sentences(text), ["Never bypass the release gate for any reason"])


class AllSentencesTests(unittest.TestCase):
    def test_all_sentences_mode_also_guards_imperative_instructions(self) -> None:
        repo = Repo(self)
        repo.write("AGENT.md", "Read the project map before any substantial task.\n\nNever push without approval from Diane.\n")
        repo.commit()
        repo.write("AGENT.md", "Never push without approval from Diane.\n")
        code, report = repo.report("AGENT.md")
        self.assertEqual(code, 0)
        self.assertEqual(report["files"][0]["normative_count"], 1)
        code, report = repo.report("--all-sentences", "AGENT.md")
        self.assertEqual(code, 1)
        self.assertEqual(report["files"][0]["normative_count"], 2)
        self.assertIn("read the project map before any substantial task", classes(report, "AGENT.md"))

    def test_glob_stars_on_different_lines_do_not_erase_kept_text(self) -> None:
        repo = Repo(self)
        text = (
            "- Scripts live in `cli/*.sh` and must stay POSIX.\n"
            "- Never edit the generated block by hand without approval.\n"
            "- Windows scripts live in `cli/windows/*.ps1` only.\n"
        )
        repo.write("CLAUDE.md", text)
        repo.commit()
        code, report = repo.report("--all-sentences", "CLAUDE.md")
        self.assertEqual(code, 0)
        self.assertEqual(report["files"][0]["missing"], 0)


class ClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.write("AGENT.md", BASE_AGENT)
        self.repo.commit()

    def test_kept_survives_whitespace_emphasis_bullets_quotes_and_case(self) -> None:
        self.repo.write(
            "AGENT.md",
            "Intro.\n\n"
            "* you MUST   NEVER push to main without explicit approval from Diane.\n"
            "1. __always__ run the lint gate\nbefore handing off the change.\n"
            "> Ne pas modifier les fichiers des autres sessions   sans accord.\n"
            "Don't skip the review gate for any change at all.\n",
        )
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 0)
        file_entry = report["files"][0]
        self.assertEqual(file_entry["normative_count"], 4)
        self.assertEqual(file_entry["kept"], 4)
        self.assertEqual(file_entry["findings"], [])

    def test_moved_via_env_root_skills_bare_and_references_forms_with_anchor(self) -> None:
        self.repo.write("skills/demo/SKILL.md", "---\nname: demo\n---\n" + "\n".join([
            f"- {RULE_1}.",
            f"- {RULE_2}.",
            f"- {RULE_3}.",
            f"- {RULE_4}.",
        ]) + "\n")
        self.repo.commit("skill base")
        self.repo.write("skills/demo/SKILL.md", "---\nname: demo\n---\n"
            "Env form: ${SHIPGLOWS_ROOT}/shipglows_data/technical/rules.md#gates.\n"
            "Skills form: skills/demo/references/a.md#anchor.\n"
            "References form: references/b.md.\n"
            "Bare form: c.md.\n")
        self.repo.write("shipglows_data/technical/rules.md", f"- {RULE_1}.\n")
        self.repo.write("skills/demo/references/a.md", f"- {RULE_2}.\n")
        self.repo.write("skills/demo/references/b.md", f"- {RULE_3}.\n")
        self.repo.write("skills/demo/c.md", f"- {RULE_4}.\n")
        code, report = self.repo.report("skills/demo/SKILL.md")
        self.assertEqual(code, 0, report)
        moved = classes(report, "skills/demo/SKILL.md")
        self.assertEqual(
            moved[RULE_1.casefold()]["found_in"], ["shipglows_data/technical/rules.md"]
        )
        self.assertEqual(moved[RULE_2.casefold()]["found_in"], ["skills/demo/references/a.md"])
        self.assertEqual(moved[RULE_3.casefold()]["found_in"], ["skills/demo/references/b.md"])
        self.assertEqual(moved[RULE_4.casefold()]["found_in"], ["skills/demo/c.md"])
        self.assertEqual(report["files"][0]["moved"], 4)

    def test_moved_to_depth_two_reports_the_chain(self) -> None:
        self.repo.write("AGENT.md", "Index: shipglows_data/technical/index.md.\n")
        self.repo.write("shipglows_data/technical/index.md",
                        "Deep reference: skills/demo/references/deep.md.\n")
        self.repo.write("skills/demo/references/deep.md", ALL_RULES)
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 0, report)
        findings = classes(report, "AGENT.md")
        self.assertEqual(len(findings), 4)
        for rule in (RULE_1, RULE_2, RULE_3, RULE_4):
            self.assertEqual(findings[rule.casefold()]["class"], "moved")
            self.assertEqual(findings[rule.casefold()]["found_in"], [
                "shipglows_data/technical/index.md",
                "skills/demo/references/deep.md",
            ])

    def test_legacy_non_utf8_byte_in_referenced_file_does_not_abort(self) -> None:
        self.repo.write("AGENT.md", "Index: shipglows_data/legacy.md.\n")
        legacy = self.repo.root / "shipglows_data" / "legacy.md"
        legacy.parent.mkdir(parents=True, exist_ok=True)
        legacy.write_bytes("caf\xe9 notes\n".encode("latin-1") + ALL_RULES.encode("utf-8"))
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["summary"]["moved"], 4)

    def test_depth_three_is_not_followed_and_is_missing(self) -> None:
        self.repo.write("AGENT.md", "Index: shipglows_data/technical/index.md.\n")
        self.repo.write("shipglows_data/technical/index.md",
                        "Deep reference: skills/demo/references/deep.md.\n")
        self.repo.write("skills/demo/references/deep.md",
                        "Hidden copy: $SHIPGLOWS_ROOT/docs/hidden.md.\n")
        self.repo.write("docs/hidden.md", f"- {RULE_1}.\n")
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 1)
        self.assertEqual(classes(report, "AGENT.md")[RULE_1.casefold()]["class"], "missing")

    def test_elsewhere_is_a_warning_and_strict_fails(self) -> None:
        self.repo.write("shipglows_data/technical/other.md", ALL_RULES)
        self.repo.commit("other doc")
        self.repo.write("AGENT.md", "Compacted, see nothing in particular.\n")
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 0)
        finding = classes(report, "AGENT.md")[RULE_1.casefold()]
        self.assertEqual(finding["class"], "elsewhere")
        self.assertEqual(finding["found_in"], ["shipglows_data/technical/other.md"])
        strict_code, strict_report = self.repo.report("--strict", "AGENT.md")
        self.assertEqual(strict_code, 1)
        self.assertEqual(strict_report["status"], "failed")

    def test_untracked_new_reference_file_counts_as_elsewhere(self) -> None:
        self.repo.write("skills/demo/references/new.md", ALL_RULES)
        self.repo.write("AGENT.md", "Compacted.\n")
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 0)
        finding = classes(report, "AGENT.md")[RULE_1.casefold()]
        self.assertEqual(finding["class"], "elsewhere")
        self.assertEqual(finding["found_in"], ["skills/demo/references/new.md"])

    def test_search_option_replaces_default_corpus(self) -> None:
        self.repo.write("shipglows_data/technical/other.md", ALL_RULES)
        self.repo.commit("other doc")
        self.repo.write("docs/unrelated.md", "Background only, nothing normative here.\n")
        self.repo.write("AGENT.md", "Compacted.\n")
        code, report = self.repo.report("AGENT.md", "--search", "docs")
        self.assertEqual(code, 1)
        self.assertEqual(classes(report, "AGENT.md")[RULE_1.casefold()]["class"], "missing")

    def test_missing_rule_exits_one(self) -> None:
        self.repo.write("AGENT.md", "Compacted without any rule left.\n")
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["summary"]["missing"], 4)

    def test_file_added_after_base_is_skipped_as_new(self) -> None:
        self.repo.write("skills/new/SKILL.md", f"- {RULE_1}.\n")
        code, report = self.repo.report("skills/new/SKILL.md")
        self.assertEqual(code, 0)
        self.assertEqual(report["files"][0]["note"], "newFile")
        self.assertEqual(report["files"][0]["normative_count"], 0)
        self.assertEqual(report["summary"]["files_skipped"], 1)

    def test_deleted_file_rules_must_be_found_elsewhere(self) -> None:
        self.repo.write("skills/demo/old.md", f"- {RULE_X}.\n")
        self.repo.commit("old skill")
        self.repo.delete("skills/demo/old.md")
        code, report = self.repo.report("skills/demo/old.md")
        self.assertEqual(code, 1)
        self.assertEqual(report["files"][0]["note"], "deleted")
        self.repo.write("shipglows_data/technical/keep.md", f"- {RULE_X}.\n")
        code, report = self.repo.report("skills/demo/old.md")
        self.assertEqual(code, 0)
        self.assertEqual(classes(report, "skills/demo/old.md")[RULE_X.casefold()]["class"], "elsewhere")

    def test_json_shape_and_text_output(self) -> None:
        self.repo.write("AGENT.md", "Compacted without any rule left.\n")
        code, report = self.repo.report("AGENT.md")
        self.assertEqual(set(report), {"status", "base", "files", "summary"})
        self.assertEqual(report["base"], "HEAD")
        entry = report["files"][0]
        self.assertEqual(
            set(entry),
            {"path", "note", "normative_count", "kept", "moved", "elsewhere", "missing", "findings"},
        )
        finding = entry["findings"][0]
        self.assertEqual(set(finding), {"class", "sentence", "found_in"})
        text_code, text = self.repo.check("AGENT.md", fmt="text")
        self.assertEqual(text_code, 1)
        self.assertIn("AGENT.md: normative=4 kept=0 moved=0 elsewhere=0 missing=4", text)
        self.assertIn("  missing: You must never push", text)

    def test_unknown_ref_and_bad_path_are_usage_errors(self) -> None:
        self.repo.write("AGENT.md", BASE_AGENT)
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--root", str(self.repo.root), "--base", "no-such-ref", "AGENT.md"]), 2)
            self.assertEqual(main(["--root", str(self.repo.root), "--base", "HEAD", "../outside.md"]), 2)


class KeptBaselineTests(unittest.TestCase):
    def test_unchanged_file_is_fully_kept(self) -> None:
        repo = Repo(self)
        repo.write("AGENT.md", BASE_AGENT)
        repo.commit()
        code, report = repo.report("AGENT.md")
        self.assertEqual(code, 0)
        self.assertEqual(report["summary"]["kept"], 4)
        self.assertEqual(report["summary"]["missing"], 0)


if __name__ == "__main__":
    unittest.main()
