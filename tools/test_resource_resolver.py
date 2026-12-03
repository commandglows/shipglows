#!/usr/bin/env python3
"""Scenario tests for deterministic ShipGlows resource discovery."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import resource_resolver
from tools.markdown_sections import parse_sections
from tools.resource_resolver import (
    DEFAULT_MAX_TOKENS,
    Resource,
    ResolverError,
    _bounded_pack,
    build_catalog,
    expand_resource,
    get_resource,
    resolve_resource_pack,
    resolve_resources,
)


ROOT = Path(__file__).resolve().parents[1]


class ResourceResolverTests(unittest.TestCase):
    def test_landing_copywriting_intent_returns_shared_framework_and_local_playbook(self) -> None:
        results = resolve_resources(
            root=ROOT,
            skill="009-sg-marketing",
            mode="copywriting",
            intent="improve a landing page section flow and remove repetition",
            limit=8,
        )
        ids = [item.resource_id for item in results]
        self.assertIn("shared:landing-page-copywriting-framework", ids)
        self.assertIn("009-sg-marketing:copywriting-audit-playbook", ids)
        self.assertEqual(
            set(ids[:2]),
            {
                "shared:landing-page-copywriting-framework",
                "009-sg-marketing:copywriting-audit-playbook",
            },
        )
        for item in results:
            self.assertTrue(item.reasons)
            self.assertTrue(item.path.is_absolute())

    def test_unrelated_technical_intent_does_not_surface_landing_framework(self) -> None:
        results = resolve_resources(
            root=ROOT,
            skill="010-sg-technical",
            mode="deps",
            intent="audit dependency supply chain and outdated packages",
            limit=5,
        )
        self.assertNotIn(
            "shared:landing-page-copywriting-framework",
            [item.resource_id for item in results],
        )

    def test_expand_landing_framework_returns_declared_neighbors(self) -> None:
        results = expand_resource(
            root=ROOT,
            resource_id="shared:landing-page-copywriting-framework",
            limit=10,
        )
        ids = [item.resource_id for item in results]
        self.assertIn("009-sg-marketing:copywriting-audit-playbook", ids)
        self.assertIn("shared:decision-quality-contract", ids)

    def test_stable_id_resolves_one_exact_resource_path(self) -> None:
        resource = get_resource(ROOT, "shared:decision-quality-contract")
        self.assertEqual(resource.resource_id, "shared:decision-quality-contract")
        self.assertEqual(resource.relative_path, "skills/references/decision-quality-contract.md")

    def test_semantic_discovery_id_used_by_help_and_core_resolves(self) -> None:
        resource = get_resource(ROOT, "shared:resource-discovery")
        self.assertEqual(resource.status, "active")
        for skill in ("302-sg-help", "900-shipglows-core"):
            contract = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("shared:resource-discovery", contract)

    def test_results_are_deterministic_and_bounded(self) -> None:
        kwargs = {
            "root": ROOT,
            "skill": "009-sg-marketing",
            "mode": "copywriting",
            "intent": "landing page proof objections CTA sequence",
            "limit": 4,
        }
        first = resolve_resources(**kwargs)
        second = resolve_resources(**kwargs)
        self.assertEqual(
            [(item.resource_id, item.score) for item in first],
            [(item.resource_id, item.score) for item in second],
        )
        self.assertLessEqual(len(first), 4)
        self.assertLessEqual(sum(item.estimated_tokens for item in first), DEFAULT_MAX_TOKENS)

    def test_pack_respects_token_cap_and_reports_oversize_resource(self) -> None:
        pack = resolve_resource_pack(
            root=ROOT,
            skill="009-sg-marketing",
            mode="copywriting",
            intent="landing page proof objections CTA sequence",
            limit=8,
            max_tokens=5_000,
        )
        self.assertLessEqual(pack.estimated_tokens, 5_000)
        self.assertLessEqual(len(pack.resources), 8)
        self.assertTrue(pack.skipped)
        self.assertTrue(
            all(exclusion.reason == "estimated token budget exceeded" for exclusion in pack.skipped)
        )
        for exclusion in pack.skipped:
            self.assertGreater(exclusion.resource.estimated_tokens, 0)
            self.assertTrue(exclusion.resource.status)

    def test_oversize_first_candidate_does_not_block_smaller_candidate(self) -> None:
        resource = get_resource(ROOT, "shared:landing-page-copywriting-framework")
        oversized = Resource(
            **{
                **resource.__dict__,
                "resource_id": "shared:oversized",
                "estimated_tokens": 100,
                "score": 100,
            }
        )
        smaller = Resource(
            **{
                **resource.__dict__,
                "resource_id": "shared:smaller",
                "path": ROOT / "skills/references/decision-quality-contract.md",
                "estimated_tokens": 10,
                "score": 90,
            }
        )
        pack = _bounded_pack((oversized, smaller), limit=2, max_tokens=50)
        self.assertEqual([item.resource_id for item in pack.resources], ["shared:smaller"])
        self.assertEqual(pack.skipped[0].resource.resource_id, "shared:oversized")

    def test_duplicate_canonical_resource_is_selected_once_and_reported(self) -> None:
        resource = get_resource(ROOT, "shared:decision-quality-contract")
        duplicate = Resource(
            **{
                **resource.__dict__,
                "resource_id": "shared:decision-quality-contract-alias",
                "score": 90,
            }
        )
        pack = _bounded_pack((resource, duplicate), limit=2, max_tokens=50_000)
        self.assertEqual(len(pack.resources), 1)
        self.assertEqual(pack.skipped[0].reason, "duplicate canonical resource")

    def test_statuses_remain_visible_and_reviewed_is_not_rewritten(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            shared = root / "skills/references"
            shared.mkdir(parents=True)
            skill = root / "skills/009-sg-marketing"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: 009-sg-marketing\n---\n", encoding="utf-8")
            for status in ("active", "draft", "unknown", "reviewed"):
                (shared / f"{status}.md").write_text(
                    "---\nartifact: contract\n"
                    f"status: {status}\n"
                    "scope: status-check\n---\n# Status Check\nstatus terms\n",
                    encoding="utf-8",
                )
            pack = resolve_resource_pack(
                root,
                "009-sg-marketing",
                mode="status",
                intent="status check",
                limit=4,
                max_tokens=1_000,
            )
            statuses = {item.status for item in pack.resources}
            self.assertEqual(statuses, {"active", "draft", "unknown", "reviewed"})
            reasons = {item.status: item.reasons for item in pack.resources}
            self.assertIn("status: reviewed", reasons["reviewed"])
            self.assertIn("status: unknown", reasons["unknown"])

    def test_invalid_token_cap_fails_visibly(self) -> None:
        with self.assertRaisesRegex(ResolverError, "max_tokens must be at least 1"):
            resolve_resource_pack(ROOT, "009-sg-marketing", "copywriting", "landing", max_tokens=0)

    def test_unknown_skill_and_resource_fail_without_guessing(self) -> None:
        with self.assertRaises(ResolverError):
            resolve_resources(ROOT, "999-sg-imaginary", "audit", "anything", 5)
        with self.assertRaises(ResolverError):
            expand_resource(ROOT, "shared:not-a-real-resource", 5)

    def test_inactive_resources_are_excluded_by_default(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            shared = root / "skills/references"
            shared.mkdir(parents=True)
            (root / "skills/009-sg-marketing").mkdir(parents=True)
            (root / "skills/009-sg-marketing/SKILL.md").write_text("---\nname: 009-sg-marketing\n---\n", encoding="utf-8")
            (shared / "active.md").write_text(
                "---\nartifact: contract\nstatus: active\nscope: landing-copy\n---\n# Landing Copy\n",
                encoding="utf-8",
            )
            (shared / "retired.md").write_text(
                "---\nartifact: contract\nstatus: retired\nscope: landing-copy\n---\n# Landing Copy\n",
                encoding="utf-8",
            )
            catalog = build_catalog(root)
            self.assertIn("shared:active", catalog)
            self.assertNotIn("shared:retired", catalog)

GUIDE_TEXT = """---
artifact: contract
status: active
scope: fixture-guide
---
# Guide

Intro line.

## Setup

Setup body.

### Windows

Windows body.

## Dépendances

Deps body.

## Release notes

Release body.

## Release notes archive

Archive body.
"""


class ResourceSectionCliTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temporary = Path(temporary.name).resolve()
        self.root = self.temporary / "with-version"
        _write_guide_fixture(self.root, with_version=True)
        self.guide_bytes = (self.root / "skills/references/guide.md").read_bytes()

    def _run(self, *argv: str, root: Path | None = None) -> tuple[int, str, str]:
        stdout, stderr = StringIO(), StringIO()
        with (
            patch.object(resource_resolver, "ROOT", root or self.root),
            patch.object(sys, "argv", ["resource_resolver.py", *argv]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            code = resource_resolver.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_json_result_carries_raw_file_sha256_and_runtime_version(self) -> None:
        code, out, _ = self._run("--get", "shared:guide")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["results"][0]["sha256"], hashlib.sha256(self.guide_bytes).hexdigest())
        self.assertEqual(payload["runtime"], {"root": str(self.root), "version": "9.9.9"})

    def test_runtime_version_is_null_when_version_file_is_absent(self) -> None:
        bare = self.temporary / "without-version"
        _write_guide_fixture(bare, with_version=False)
        code, out, _ = self._run("--get", "shared:guide", root=bare)
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["runtime"], {"root": str(bare), "version": None})

    def test_outline_lists_every_section_with_line_path_and_tokens(self) -> None:
        code, out, _ = self._run("--get", "shared:guide", "--outline")
        sections = json.loads(out)["results"][0]["sections"]
        lines = GUIDE_TEXT.splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(
            [section["slug"] for section in sections],
            ["guide", "setup", "windows", "dependances", "release-notes", "release-notes-archive"],
        )
        windows = sections[2]
        self.assertEqual(windows["path"], "guide/setup/windows")
        self.assertEqual(windows["level"], 3)
        self.assertEqual(windows["line"], lines.index("### Windows") + 1)
        self.assertGreaterEqual(windows["estimated_tokens"], 1)
        self.assertNotIn("content", windows)

    def test_section_returns_only_the_selected_section_content(self) -> None:
        code, out, _ = self._run("--get", "shared:guide", "--section", "windows")
        section = json.loads(out)["results"][0]["sections"][0]
        self.assertEqual(code, 0)
        self.assertEqual(section["content"], "### Windows\n\nWindows body.\n\n")
        self.assertEqual(section["path"], "guide/setup/windows")
        self.assertEqual(section["sha256"], hashlib.sha256(section["content"].encode("utf-8")).hexdigest())

    def test_parent_section_includes_children_but_not_siblings(self) -> None:
        _, out, _ = self._run("--get", "shared:guide", "--section", "setup")
        content = json.loads(out)["results"][0]["sections"][0]["content"]
        self.assertIn("### Windows", content)
        self.assertNotIn("Deps body.", content)

    def test_repeated_section_flags_keep_query_order_and_drop_duplicates(self) -> None:
        code, out, _ = self._run(
            "--get", "shared:guide",
            "--section", "dependances",
            "--section", "windows",
            "--section", "Dependances",
        )
        sections = json.loads(out)["results"][0]["sections"]
        self.assertEqual(code, 0)
        self.assertEqual([section["slug"] for section in sections], ["dependances", "windows"])

    def test_unknown_section_exits_one_with_json_error_and_candidates(self) -> None:
        code, out, err = self._run("--get", "shared:guide", "--section", "missing")
        error = json.loads(err)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(error["status"], "error")
        self.assertEqual(error["code"], "sectionNotFound")
        self.assertEqual(error["query"], "missing")
        self.assertIn("guide/setup/windows", error["candidates"])

    def test_ambiguous_section_exits_one_with_json_error_and_candidates(self) -> None:
        code, out, err = self._run("--get", "shared:guide", "--section", "release")
        error = json.loads(err)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(error["code"], "sectionAmbiguous")
        self.assertEqual(error["candidates"], ["guide/release-notes", "guide/release-notes-archive"])

    def test_section_and_outline_require_get_and_are_mutually_exclusive(self) -> None:
        for flag in (("--section", "windows"), ("--outline",)):
            code, out, err = self._run("--skill", "009-sg-marketing", "--intent", "landing", *flag)
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertEqual(json.loads(err)["status"], "error")
        code, _, err = self._run("--get", "shared:guide", "--outline", "--section", "windows")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(err)["status"], "error")

    def test_text_format_prints_section_header_then_exact_content(self) -> None:
        code, out, _ = self._run("--get", "shared:guide", "--section", "windows", "--format", "text")
        header, _, body = out.partition("\n")
        self.assertEqual(code, 0)
        self.assertRegex(header, r"^shared:guide § guide/setup/windows sha256=[0-9a-f]{12}$")
        self.assertEqual(body, "### Windows\n\nWindows body.\n\n")

    def test_text_format_outline_header_and_indented_sections(self) -> None:
        code, out, _ = self._run("--get", "shared:guide", "--outline", "--format", "text")
        lines = out.splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(lines[0], f"shared:guide sha256={hashlib.sha256(self.guide_bytes).hexdigest()[:12]}")
        self.assertRegex(lines[1], r"^Guide \[guide\] ~\d+ tokens$")
        self.assertRegex(lines[2], r"^  Setup \[guide/setup\] ~\d+ tokens$")
        self.assertRegex(lines[3], r"^    Windows \[guide/setup/windows\] ~\d+ tokens$")


class ResourceSectionRealRepoTests(unittest.TestCase):
    RESOURCE_ID = "shared:decision-quality-contract"
    RELATIVE = "skills/references/decision-quality-contract.md"

    def _cli(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "tools/resource_resolver.py"), "--get", self.RESOURCE_ID, *argv],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_real_contract_outline_and_section_via_subprocess(self) -> None:
        raw = (ROOT / self.RELATIVE).read_bytes()
        sections = parse_sections(raw.decode("utf-8"))

        outline = self._cli("--outline")
        self.assertEqual(outline.returncode, 0, outline.stderr)
        payload = json.loads(outline.stdout)
        self.assertEqual(payload["results"][0]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(payload["runtime"]["root"], str(ROOT))
        self.assertEqual(len(payload["results"][0]["sections"]), len(sections))

        section = self._cli("--section", "Safety Gate")
        self.assertEqual(section.returncode, 0, section.stderr)
        selected = json.loads(section.stdout)["results"][0]["sections"][0]
        self.assertEqual(selected["slug"], "safety-gate")
        self.assertTrue(selected["content"].startswith("## Safety Gate\n"))
        self.assertNotIn("## Product Gate", selected["content"])


def _write_guide_fixture(root: Path, with_version: bool) -> None:
    references = root / "skills" / "references"
    references.mkdir(parents=True)
    (references / "guide.md").write_text(GUIDE_TEXT, encoding="utf-8")
    if with_version:
        (root / "shipglows-version.json").write_text(
            json.dumps({"schemaVersion": 1, "version": "9.9.9"}), encoding="utf-8"
        )



if __name__ == "__main__":
    unittest.main()
