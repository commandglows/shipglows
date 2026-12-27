#!/usr/bin/env python3
"""Unit and CLI tests for the semantic document patch tool.

Run from the repository root: python -m unittest tools.test_doc_patch
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import doc_patch
from tools.doc_patch import (
    PatchRefused,
    apply_operations,
    apply_patch,
    validate_result,
)
from tools.markdown_sections import text_sha256
from tools.shipglows_metadata_lint import read_frontmatter, validate as lint_validate
from tools.spec_delta_merge import validate_capability_text


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "doc_patch.py"

GUIDE = (
    "# Guide\n"
    "\n"
    "Intro.\n"
    "\n"
    "## Setup\n"
    "\n"
    "Setup body.\n"
    "\n"
    "### Windows\n"
    "\n"
    "Windows body.\n"
    "\n"
    "## Dependencies\n"
    "\n"
    "Deps body.\n"
)

VALID_SPEC = """---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "0.1.0"
project: "ShipGlows"
created: "2026-12-01"
updated: "2026-12-01"
status: draft
source_skill: sg-spec
scope: feature
owner: "Diane"
user_story: "En tant que lecteur, je veux relire la spec, afin de comprendre."
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems: []
depends_on: []
supersedes: []
evidence:
  - "test fixture"
next_step: "none"
---

# Spec: Demo

## Problem

Old problem text.

## Solution

Keep the solution.
"""

VALID_CAPABILITY = """---
artifact: capability_spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "ShipGlows"
created: "2026-12-01"
updated: "2026-12-01"
status: active
source_skill: sg-spec
scope: capability-demo
owner: "Diane"
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems: []
depends_on: []
supersedes: []
evidence:
  - "test fixture"
next_step: "none"
---

# Capability: demo

## Purpose

Demo purpose.

## Requirements

### Requirement: Demo rule

The system SHALL answer demo questions.

#### Scenario: Happy path

- **WHEN** a question is asked
- **THEN** the system answers it

## Change History

| Date | Change spec | Operation | Requirement | Reason |
|------|-------------|-----------|-------------|--------|
"""


def ops_doc(*operations):
    return {"schemaVersion": doc_patch.SCHEMA_VERSION, "operations": list(operations)}


def sha_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FixtureMixin:
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def make(self, name, data, folder="docs"):
        path = self.root / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return path

    def listing(self, path):
        return sorted(os.listdir(path.parent))


class FixtureIsValidTests(FixtureMixin, unittest.TestCase):
    def test_valid_spec_fixture_passes_metadata_lint(self):
        path = self.make("spec.md", VALID_SPEC)
        fields, initial = read_frontmatter(path)
        self.assertEqual(lint_validate(path, fields, initial), [])

    def test_valid_capability_fixture_passes_capability_validation(self):
        self.assertEqual(validate_capability_text(VALID_CAPABILITY), [])


class OperationTests(unittest.TestCase):
    def test_replace_section_keeps_heading_and_replaces_subsections(self):
        result = apply_operations(GUIDE, [{"op": "replaceSection", "section": "Setup", "body": "New setup."}])
        self.assertEqual(result, "# Guide\n\nIntro.\n\n## Setup\n\nNew setup.\n\n## Dependencies\n\nDeps body.\n")

    def test_replace_section_with_empty_body_keeps_only_heading(self):
        result = apply_operations(GUIDE, [{"op": "replaceSection", "section": "Windows", "body": ""}])
        self.assertIn("### Windows\n\n## Dependencies", result)
        self.assertNotIn("Windows body.", result)

    def test_append_adds_one_blank_line_before_next_heading(self):
        result = apply_operations(GUIDE, [{"op": "appendToSection", "section": "Setup", "text": "Appended."}])
        self.assertEqual(
            result,
            "# Guide\n\nIntro.\n\n## Setup\n\nSetup body.\n\n### Windows\n\nWindows body.\n\nAppended.\n\n"
            "## Dependencies\n\nDeps body.\n",
        )

    def test_append_at_end_of_document_has_no_trailing_blank_line(self):
        result = apply_operations(GUIDE, [{"op": "appendToSection", "section": "Dependencies", "text": "Last."}])
        self.assertTrue(result.endswith("Deps body.\n\nLast.\n"))

    def test_insert_section_after_a_section(self):
        result = apply_operations(
            GUIDE,
            [{"op": "insertSection", "heading": "## Security", "body": "Secrets stay private.", "after": "Setup"}],
        )
        self.assertEqual(
            result,
            "# Guide\n\nIntro.\n\n## Setup\n\nSetup body.\n\n### Windows\n\nWindows body.\n\n"
            "## Security\n\nSecrets stay private.\n\n## Dependencies\n\nDeps body.\n",
        )

    def test_insert_section_at_end_when_after_is_omitted_or_null(self):
        for extra in ({}, {"after": None}):
            op = {"op": "insertSection", "heading": "## Appendix", "body": "Tail."}
            op.update(extra)
            result = apply_operations(GUIDE, [op])
            self.assertTrue(result.endswith("Deps body.\n\n## Appendix\n\nTail.\n"), result)

    def test_insert_child_heading_under_parent_is_not_a_collision(self):
        result = apply_operations(
            GUIDE, [{"op": "insertSection", "heading": "### Setup", "body": "Nested.", "after": "Dependencies"}]
        )
        self.assertIn("### Setup\n\nNested.", result)

    def test_remove_section_removes_heading_body_and_subsections(self):
        result = apply_operations(GUIDE, [{"op": "removeSection", "section": "Setup"}])
        self.assertEqual(result, "# Guide\n\nIntro.\n\n## Dependencies\n\nDeps body.\n")

    def test_set_frontmatter_replaces_existing_scalar_and_appends_new_field(self):
        text = "---\nstatus: draft\nartifact: spec\n---\n# A\n"
        result = apply_operations(
            text,
            [
                {"op": "setFrontmatter", "field": "status", "value": "reviewed"},
                {"op": "setFrontmatter", "field": "score", "value": 3},
            ],
        )
        self.assertEqual(result, "---\nstatus: reviewed\nartifact: spec\nscore: 3\n---\n# A\n")

    def test_set_frontmatter_quotes_only_when_needed(self):
        text = "---\nname: x\n---\n"
        cases = {
            "plain": "plain",
            "a: b": '"a: b"',
            "true": '"true"',
            "12": '"12"',
            "": '""',
            " padded ": '" padded "',
            "2026-12-03": '"2026-12-03"',
            "line\nbreak": '"line\\nbreak"',
        }
        for value, expected in cases.items():
            result = apply_operations(text, [{"op": "setFrontmatter", "field": "name", "value": value}])
            self.assertEqual(result, f"---\nname: {expected}\n---\n", value)

    def test_set_frontmatter_writes_bool_and_float_bare(self):
        result = apply_operations(
            "---\nx: 1\n---\n",
            [
                {"op": "setFrontmatter", "field": "flag", "value": False},
                {"op": "setFrontmatter", "field": "ratio", "value": 0.5},
            ],
        )
        self.assertEqual(result, "---\nx: 1\nflag: false\nratio: 0.5\n---\n")

    def test_sequential_operations_see_earlier_results(self):
        result = apply_operations(
            GUIDE,
            [
                {"op": "insertSection", "heading": "## Security", "body": "Created.", "after": "Setup"},
                {"op": "appendToSection", "section": "Security", "text": "Appended to new section."},
            ],
        )
        self.assertIn("## Security\n\nCreated.\n\nAppended to new section.\n\n## Dependencies", result)

    def test_removed_section_is_not_found_by_a_later_operation(self):
        with self.assertRaises(PatchRefused) as ctx:
            apply_operations(
                GUIDE,
                [
                    {"op": "removeSection", "section": "Setup"},
                    {"op": "replaceSection", "section": "Windows", "body": "x"},
                ],
            )
        self.assertEqual(ctx.exception.code, "sectionNotFound")
        self.assertEqual(ctx.exception.extra["operationIndex"], 1)


class InvalidOperationTests(unittest.TestCase):
    def assertInvalid(self, operations, text=GUIDE):
        with self.assertRaises(PatchRefused) as ctx:
            apply_operations(text, operations)
        self.assertEqual(ctx.exception.code, "invalidOperation", ctx.exception.message)
        return ctx.exception

    def test_bad_schema_version_unknown_top_level_and_empty_list(self):
        with self.assertRaises(PatchRefused) as ctx:
            doc_patch.normalize_operations({"schemaVersion": "v0", "operations": []})
        self.assertEqual(ctx.exception.code, "invalidOperation")
        with self.assertRaises(PatchRefused):
            doc_patch.normalize_operations({"schemaVersion": doc_patch.SCHEMA_VERSION, "operations": [], "x": 1})
        with self.assertRaises(PatchRefused):
            doc_patch.normalize_operations(ops_doc())

    def test_unknown_operation_and_unknown_or_missing_fields(self):
        self.assertInvalid([{"op": "deleteEverything", "section": "Setup"}])
        self.assertInvalid([{"op": "removeSection", "section": "Setup", "force": True}])
        self.assertInvalid([{"op": "replaceSection", "section": "Setup"}])

    def test_bad_heading_is_refused(self):
        self.assertInvalid([{"op": "insertSection", "heading": "No hashes", "body": "x"}])
        self.assertInvalid([{"op": "insertSection", "heading": "## A\n## B", "body": "x"}])
        self.assertInvalid([{"op": "insertSection", "heading": "## #", "body": "x"}])

    def test_slug_collision_at_same_parent_is_refused(self):
        error = self.assertInvalid([{"op": "insertSection", "heading": "## Setup", "body": "x"}])
        self.assertEqual(error.extra["operationIndex"], 0)

    def test_list_object_and_null_values_are_refused(self):
        self.assertInvalid([{"op": "setFrontmatter", "field": "x", "value": ["a"]}], "---\nx: 1\n---\n# A\n")
        self.assertInvalid([{"op": "setFrontmatter", "field": "x", "value": None}], "---\nx: 1\n---\n# A\n")
        self.assertInvalid([{"op": "setFrontmatter", "field": "x", "value": {"a": 1}}], "---\nx: 1\n---\n# A\n")

    def test_frontmatter_op_needs_a_frontmatter_block(self):
        self.assertInvalid([{"op": "setFrontmatter", "field": "x", "value": "1"}])

    def test_frontmatter_op_refuses_multiline_value(self):
        text = VALID_SPEC
        self.assertInvalid([{"op": "setFrontmatter", "field": "evidence", "value": "one"}], text)

    def test_frontmatter_field_name_must_match_pattern(self):
        self.assertInvalid([{"op": "setFrontmatter", "field": "bad-name", "value": "1"}], "---\na: 1\n---\n")

    def test_more_than_fifty_operations_is_refused(self):
        operations = [{"op": "appendToSection", "section": "Setup", "text": "x"}] * 51
        with self.assertRaises(PatchRefused) as ctx:
            doc_patch.normalize_operations(ops_doc(*operations))
        self.assertEqual(ctx.exception.code, "invalidOperation")

    def test_fifty_operations_are_accepted(self):
        operations = [{"op": "appendToSection", "section": "Setup", "text": "x"}] * 50
        self.assertEqual(len(doc_patch.normalize_operations(ops_doc(*operations))), 50)

    def test_empty_append_text_is_refused(self):
        self.assertInvalid([{"op": "appendToSection", "section": "Setup", "text": "   "}])


class SectionErrorTests(unittest.TestCase):
    def test_section_not_found_reports_operation_index(self):
        with self.assertRaises(PatchRefused) as ctx:
            apply_operations(
                GUIDE,
                [
                    {"op": "appendToSection", "section": "Setup", "text": "ok"},
                    {"op": "replaceSection", "section": "Nope", "body": "x"},
                ],
            )
        self.assertEqual(ctx.exception.code, "sectionNotFound")
        self.assertEqual(ctx.exception.extra["operationIndex"], 1)
        self.assertEqual(ctx.exception.extra["query"], "Nope")
        self.assertIn("guide/setup", ctx.exception.extra["candidates"])

    def test_ambiguous_section_reports_candidates(self):
        text = "# G\n\n## Setup\n\nA\n\n### Setup\n\nB\n"
        with self.assertRaises(PatchRefused) as ctx:
            apply_operations(text, [{"op": "removeSection", "section": "Setu"}])
        self.assertEqual(ctx.exception.code, "sectionAmbiguous")
        self.assertEqual(ctx.exception.extra["operationIndex"], 0)
        self.assertEqual(len(ctx.exception.extra["candidates"]), 2)


class ApplyPatchTests(FixtureMixin, unittest.TestCase):
    def test_stale_base_refuses_and_leaves_bytes_unchanged(self):
        path = self.make("guide.md", GUIDE)
        before = path.read_bytes()
        with self.assertRaises(PatchRefused) as ctx:
            apply_patch(path, "0" * 64, ops_doc({"op": "appendToSection", "section": "Setup", "text": "x"}))
        self.assertEqual(ctx.exception.code, "staleBase")
        self.assertEqual(ctx.exception.extra["currentSha256"], sha_of(before))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.listing(path), ["guide.md"])

    def test_change_between_validation_and_replace_is_refused(self):
        path = self.make("guide.md", GUIDE)
        base = sha_of(path.read_bytes())
        real_validate = doc_patch.validate_result

        def mutate_then_validate(target, original, result):
            Path(target).write_bytes(b"# someone else\n")
            return real_validate(target, original, result)

        with patch.object(doc_patch, "validate_result", mutate_then_validate):
            with self.assertRaises(PatchRefused) as ctx:
                apply_patch(path, base, ops_doc({"op": "appendToSection", "section": "Setup", "text": "x"}))
        self.assertEqual(ctx.exception.code, "staleBase")
        self.assertEqual(path.read_bytes(), b"# someone else\n")
        self.assertEqual(self.listing(path), ["guide.md"])

    def test_successful_apply_writes_and_reports_new_sha(self):
        path = self.make("guide.md", GUIDE)
        base = sha_of(path.read_bytes())
        result = apply_patch(
            path, base, ops_doc({"op": "replaceSection", "section": "Setup", "body": "Changed."})
        )
        new_bytes = path.read_bytes()
        self.assertEqual(result["sha256"], sha_of(new_bytes))
        self.assertEqual(result["previousSha256"], base)
        self.assertTrue(result["written"])
        self.assertTrue(result["changed"])
        self.assertEqual(result["operations"], 1)
        self.assertEqual(result["warnings"], [])
        self.assertIn(b"Changed.", new_bytes)
        self.assertEqual(self.listing(path), ["guide.md"])

    def test_identical_output_is_ok_without_write(self):
        path = self.make("guide.md", "# A\n\n## B\n\nText.\n")
        before = path.read_bytes()
        base = sha_of(before)
        result = apply_patch(path, base, ops_doc({"op": "replaceSection", "section": "B", "body": "Text."}))
        self.assertTrue(result["status"] == "ok")
        self.assertFalse(result["changed"])
        self.assertFalse(result["written"])
        self.assertEqual(result["sha256"], base)
        self.assertEqual(path.read_bytes(), before)

    def test_check_writes_nothing_and_reports_would_be_sha(self):
        path = self.make("guide.md", GUIDE)
        before = path.read_bytes()
        base = sha_of(before)
        operations = ops_doc({"op": "replaceSection", "section": "Setup", "body": "Changed."})
        checked = apply_patch(path, base, operations, check=True)
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(checked["written"])
        self.assertTrue(checked["changed"])
        applied_copy = self.make("copy.md", GUIDE)
        applied = apply_patch(applied_copy, sha_of(GUIDE.encode()), operations)
        self.assertEqual(checked["sha256"], applied["sha256"])
        self.assertEqual(checked["sha256"], sha_of(applied_copy.read_bytes()))

    def test_crlf_and_bom_are_preserved(self):
        original = "﻿# T\r\n\r\n## A\r\n\r\nold\r\n".encode("utf-8")
        path = self.make("crlf.md", original)
        apply_patch(
            path,
            sha_of(original),
            ops_doc({"op": "replaceSection", "section": "A", "body": "new\nlines"}),
        )
        self.assertEqual(path.read_bytes(), "﻿# T\r\n\r\n## A\r\n\r\nnew\r\nlines\r\n".encode("utf-8"))

    def test_lf_file_stays_lf_when_body_has_crlf(self):
        path = self.make("lf.md", "# T\n\n## A\n\nold\n")
        apply_patch(path, sha_of(path.read_bytes()), ops_doc({"op": "replaceSection", "section": "A", "body": "a\r\nb"}))
        self.assertEqual(path.read_bytes(), b"# T\n\n## A\n\na\nb\n")

    def test_unterminated_fence_is_refused_and_nothing_written(self):
        path = self.make("guide.md", GUIDE)
        before = path.read_bytes()
        with self.assertRaises(PatchRefused) as ctx:
            apply_patch(
                path,
                sha_of(before),
                ops_doc({"op": "appendToSection", "section": "Setup", "text": "```python\nprint(1)"}),
            )
        self.assertEqual(ctx.exception.code, "invalidResult")
        self.assertIn(doc_patch.FENCE_UNTERMINATED, ctx.exception.extra["errors"])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.listing(path), ["guide.md"])

    def test_closed_fence_is_accepted(self):
        path = self.make("guide.md", GUIDE)
        apply_patch(
            path,
            sha_of(path.read_bytes()),
            ops_doc({"op": "appendToSection", "section": "Setup", "text": "```python\nprint(1)\n```"}),
        )
        self.assertIn(b"```python\nprint(1)\n```", path.read_bytes())

    def test_losing_the_frontmatter_block_is_a_new_structural_error(self):
        # No operation removes frontmatter, so the structural rule is exercised on the result text.
        path = self.make("spec.md", VALID_SPEC)
        body_only = VALID_SPEC.split("---\n", 2)[2]
        new_errors, _ = validate_result(path, VALID_SPEC, body_only)
        self.assertIn(doc_patch.FRONTMATTER_LOST, new_errors)
        self.assertEqual(validate_result(path, body_only, body_only), ([], []))

    def test_metadata_break_is_refused_with_new_errors(self):
        path = self.make("spec.md", VALID_SPEC)
        before = path.read_bytes()
        for field, value in (("artifact", "bug_record"), ("status", "bogus"), ("metadata_schema_version", 2)):
            with self.subTest(field=field):
                with self.assertRaises(PatchRefused) as ctx:
                    apply_patch(path, sha_of(before), ops_doc({"op": "setFrontmatter", "field": field, "value": value}))
                self.assertEqual(ctx.exception.code, "invalidResult")
                self.assertTrue(ctx.exception.extra["errors"])
                self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.listing(path), ["spec.md"])

    def test_pre_existing_error_is_only_a_warning(self):
        text = VALID_SPEC.replace("status: draft", "status: bogus")
        path = self.make("spec.md", text)
        result = apply_patch(
            path,
            sha_of(path.read_bytes()),
            ops_doc({"op": "replaceSection", "section": "Solution", "body": "Changed solution."}),
        )
        self.assertTrue(result["written"])
        self.assertTrue(any("status must be one of" in warning for warning in result["warnings"]))
        self.assertIn(b"Changed solution.", path.read_bytes())

    def test_capability_spec_break_is_refused(self):
        path = self.make("capabilities/demo.md", VALID_CAPABILITY, folder="workflow/specs")
        before = path.read_bytes()
        with self.assertRaises(PatchRefused) as ctx:
            apply_patch(
                path,
                sha_of(before),
                ops_doc({"op": "replaceSection", "section": "Happy path", "body": "- **WHEN** a question is asked\n"}),
            )
        self.assertEqual(ctx.exception.code, "invalidResult")
        self.assertTrue(any("THEN" in error for error in ctx.exception.extra["errors"]))
        self.assertEqual(path.read_bytes(), before)

    def test_capability_spec_valid_change_is_written(self):
        path = self.make("capabilities/demo.md", VALID_CAPABILITY, folder="workflow/specs")
        apply_patch(
            path,
            sha_of(path.read_bytes()),
            ops_doc({"op": "replaceSection", "section": "Purpose", "body": "Updated purpose."}),
        )
        self.assertIn(b"Updated purpose.", path.read_bytes())
        self.assertEqual(validate_capability_text(path.read_text(encoding="utf-8")), [])

    def test_validate_result_reports_new_and_pre_existing_separately(self):
        original = VALID_SPEC.replace("status: draft", "status: bogus")
        result = original.replace("Keep the solution.", "Changed.").replace("artifact: spec", "artifact: bug_record")
        path = self.make("spec.md", original)
        new_errors, warnings = validate_result(path, original, result)
        self.assertTrue(any("missing bug_record fields" in error for error in new_errors))
        self.assertTrue(any("status must be one of" in warning for warning in warnings))
        self.assertEqual(self.listing(path), ["spec.md"])

    def test_no_temp_files_left_after_success_or_refusal(self):
        path = self.make("guide.md", GUIDE)
        apply_patch(path, sha_of(path.read_bytes()), ops_doc({"op": "appendToSection", "section": "Setup", "text": "x"}))
        self.assertEqual(self.listing(path), ["guide.md"])
        with self.assertRaises(PatchRefused):
            apply_patch(path, "f" * 64, ops_doc({"op": "appendToSection", "section": "Setup", "text": "x"}))
        self.assertEqual(self.listing(path), ["guide.md"])

    def test_non_markdown_symlink_and_missing_files_are_usage_errors(self):
        text_file = self.make("notes.txt", "x")
        with self.assertRaises(doc_patch.DocPatchUsageError):
            apply_patch(text_file, sha_of(b"x"), ops_doc({"op": "appendToSection", "section": "a", "text": "x"}))
        with self.assertRaises(doc_patch.DocPatchUsageError):
            apply_patch(self.root / "missing.md", "0" * 64, ops_doc({"op": "appendToSection", "section": "a", "text": "x"}))

    def test_non_utf8_file_is_an_io_error(self):
        path = self.make("bad.md", b"# T\n\xff\xfe\n")
        with self.assertRaises(doc_patch.DocPatchUsageError) as ctx:
            apply_patch(path, sha_of(path.read_bytes()), ops_doc({"op": "appendToSection", "section": "T", "text": "x"}))
        self.assertEqual(ctx.exception.code, "io")

    def test_malformed_base_sha_is_usage_error(self):
        path = self.make("guide.md", GUIDE)
        with self.assertRaises(doc_patch.DocPatchUsageError):
            apply_patch(path, "not-a-sha", ops_doc({"op": "appendToSection", "section": "Setup", "text": "x"}))


class InspectTests(FixtureMixin, unittest.TestCase):
    def test_inspect_outline_and_sections(self):
        path = self.make("guide.md", GUIDE)
        payload = doc_patch.inspect_file(path)
        self.assertEqual(payload["sha256"], sha_of(path.read_bytes()))
        self.assertFalse(payload["frontmatter"])
        self.assertEqual([s["slug"] for s in payload["sections"]], ["guide", "setup", "windows", "dependencies"])
        self.assertEqual(payload["sections"][2]["path"], "guide/setup/windows")
        self.assertEqual(payload["sections"][2]["line"], 9)
        self.assertNotIn("content", payload["sections"][0])

    def test_inspect_requested_section_carries_hash_and_content(self):
        path = self.make("guide.md", GUIDE)
        payload = doc_patch.inspect_file(path, ["Dependencies"])
        self.assertEqual(len(payload["sections"]), 1)
        entry = payload["sections"][0]
        self.assertEqual(entry["content"], "## Dependencies\n\nDeps body.\n")
        self.assertEqual(entry["sha256"], text_sha256(entry["content"]))

    def test_inspect_unknown_section_is_refused(self):
        path = self.make("guide.md", GUIDE)
        with self.assertRaises(PatchRefused) as ctx:
            doc_patch.inspect_file(path, ["Nope"])
        self.assertEqual(ctx.exception.code, "sectionNotFound")


class CliTests(FixtureMixin, unittest.TestCase):
    def run_cli(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=str(ROOT),
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_inspect_json_and_section(self):
        path = self.make("guide.md", GUIDE)
        outline = self.run_cli("inspect", str(path))
        self.assertEqual(outline.returncode, 0, outline.stderr)
        payload = json.loads(outline.stdout)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["sha256"], sha_of(path.read_bytes()))
        section = self.run_cli("inspect", str(path), "--section", "Dependencies")
        self.assertEqual(section.returncode, 0, section.stderr)
        entry = json.loads(section.stdout)["sections"][0]
        self.assertEqual(entry["sha256"], text_sha256("## Dependencies\n\nDeps body.\n"))

    def test_inspect_text_format_has_header_and_outline(self):
        path = self.make("guide.md", GUIDE)
        result = self.run_cli("inspect", str(path), "--format", "text")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertTrue(lines[0].endswith(f"sha256={sha_of(path.read_bytes())[:12]}"))
        self.assertIn("    Windows [guide/setup/windows] ~", result.stdout)

    def test_apply_ok_stale_and_usage_exit_codes(self):
        path = self.make("guide.md", GUIDE)
        ops = self.make("ops.json", json.dumps(ops_doc({"op": "appendToSection", "section": "Setup", "text": "CLI."})), folder="ops")
        base = sha_of(path.read_bytes())

        stale = self.run_cli("apply", str(path), "--base-sha256", "0" * 64, "--ops", str(ops))
        self.assertEqual(stale.returncode, 1, stale.stderr)
        self.assertEqual(json.loads(stale.stderr)["code"], "staleBase")
        self.assertEqual(sha_of(path.read_bytes()), base)

        check = self.run_cli("apply", str(path), "--base-sha256", base, "--ops", str(ops), "--check")
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertFalse(json.loads(check.stdout)["written"])
        self.assertEqual(sha_of(path.read_bytes()), base)

        applied = self.run_cli("apply", str(path), "--base-sha256", base, "--ops", "-", stdin=ops.read_text(encoding="utf-8"))
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertEqual(json.loads(applied.stdout)["sha256"], sha_of(path.read_bytes()))
        self.assertIn(b"CLI.", path.read_bytes())

        bad_json = self.make("bad.json", "{not json", folder="ops")
        usage = self.run_cli("apply", str(path), "--base-sha256", sha_of(path.read_bytes()), "--ops", str(bad_json))
        self.assertEqual(usage.returncode, 2)
        self.assertEqual(json.loads(usage.stderr)["status"], "error")

        text_file = self.make("notes.txt", "x")
        wrong_type = self.run_cli("apply", str(text_file), "--base-sha256", sha_of(b"x"), "--ops", str(ops))
        self.assertEqual(wrong_type.returncode, 2)

    def test_short_options_are_rejected(self):
        path = self.make("guide.md", GUIDE)
        result = self.run_cli("inspect", str(path), "-s", "Setup")
        self.assertEqual(result.returncode, 2)

    def test_load_operations_rejects_oversized_and_symlinked_file(self):
        oversized = self.make("big.json", " " * (doc_patch.MAX_OPS_BYTES + 1), folder="ops")
        with self.assertRaises(doc_patch.DocPatchUsageError):
            doc_patch._load_operations(str(oversized))
        real_ops = self.make("real.json", json.dumps(ops_doc({"op": "removeSection", "section": "Setup"})), folder="ops")
        link = real_ops.parent / "link.json"
        try:
            os.symlink(real_ops, link)
        except OSError as exc:
            self.skipTest(f"OS does not permit symlinks without elevation: {exc}")
        with self.assertRaises(doc_patch.DocPatchUsageError):
            doc_patch._load_operations(str(link))


if __name__ == "__main__":
    unittest.main()
