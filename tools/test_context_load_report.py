#!/usr/bin/env python3
"""Fixture-repo tests for the context load report."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools import context_load_report as clr


BLOCK_TEXT = (
    "# >>> ShipGlows development environment >>>\n"
    "Explicit operator rules take precedence over these defaults.\n"
    "\n"
    "- Host & tools: read the environment file before local-server work.\n"
    "# <<< ShipGlows development environment <<<\n"
)

PSM1 = (
    "Set-StrictMode -Version Latest\n"
    "\n"
    "function Get-SgAgentEnvironmentInstructionBlock {\n"
    "    return @'\n"
    + BLOCK_TEXT
    + "'@\n"
    "}\n"
)

ROUTER = (
    "---\n"
    "name: 000-shipglows\n"
    "description: Route ShipGlows requests.\n"
    "---\n"
    "\n"
    "# Router\n"
    "\n"
    "Route the request to the owning skill.\n"
)

LONG_SHARED = (
    "Always read the managed session environment file before starting any local server or "
    "tool-dependent step in this repository."
)


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def make_repo(root: Path) -> None:
    write(root, "AGENT.md", "# Agent\n\nIntro line.\n\n## Rules\n\n" + LONG_SHARED + "\n\n## Tail\n\nTail body.\n")
    write(root, "CLAUDE.md", "# CLAUDE\n\n" + LONG_SHARED + "\n")
    write(root, "AGENTS.md", "AGENT.md")
    write(root, clr.INJECTED_SOURCE, PSM1)
    write(root, clr.ROUTER_FILE, ROUTER)
    write(root, "skills/001-alpha/SKILL.md", "---\nname: 001-alpha\ndescription: Alpha skill.\n---\n\n# Alpha\n\nAlpha body.\n")
    write(root, "skills/002-beta/SKILL.md", "---\nname: 002-beta\ndescription: Beta skill.\n---\n\n# Beta\n\nBeta body.\n")
    write(root, "skills/001-alpha/references/deep.md", "# Deep\n\nDeep reference text.\n")
    write(root, "skills/002-beta/references/x.md", "# X\n\nX text.\n")
    write(root, "skills/002-beta/references/sub/y.md", "# Y\n\nY text.\n")


def build(root: Path, ref: str | None = None, top: int = 15, min_chars: int = 120) -> dict:
    source = clr.GitRefSource(root, ref) if ref else clr.WorkingTreeSource(root)
    return clr.build_report(source, root, ref, top=top, min_chars=min_chars)


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = clr.main(argv)
    return code, out.getvalue(), err.getvalue()


class TierClassificationTests(unittest.TestCase):
    def test_tiers_and_file_membership(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            report = build(root)
            tiers = report["tiers"]

            always_paths = [item["path"] for item in tiers["always"]["files"]]
            self.assertEqual(
                always_paths,
                ["AGENT.md", "AGENTS.md", "CLAUDE.md", clr.INJECTED_ENTRY],
            )
            self.assertEqual([item["path"] for item in tiers["router"]["files"]], [clr.ROUTER_FILE])
            self.assertEqual(
                [item["path"] for item in tiers["activation"]["files"]],
                ["skills/001-alpha/SKILL.md", "skills/002-beta/SKILL.md"],
            )
            self.assertEqual(tiers["on_demand"]["file_count"], 3)
            self.assertEqual(
                sorted(item["path"] for item in tiers["on_demand"]["largest"]),
                sorted(
                    [
                        "skills/001-alpha/references/deep.md",
                        "skills/002-beta/references/x.md",
                        "skills/002-beta/references/sub/y.md",
                    ]
                ),
            )
            self.assertEqual(report["schemaVersion"], clr.SCHEMA_VERSION)
            self.assertIsNone(report["ref"])

    def test_router_frontmatter_is_counted_and_reported_separately(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            router = build(root)["tiers"]["router"]
            frontmatter = ROUTER.split("---\n")[1]
            frontmatter_block = "---\n" + frontmatter + "---\n"
            self.assertEqual(router["frontmatter_chars"], len(frontmatter_block))
            self.assertEqual(router["files"][0]["chars"], len(ROUTER))
            self.assertEqual(router["total_chars"], len(ROUTER))

    def test_plugin_router_joins_router_tier_when_present(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            plugin_text = "---\nname: shipglows\ndescription: Plugin router.\n---\n\n# Plugin\n\nPlugin router body.\n"
            write(root, clr.PLUGIN_ROUTER_FILE, plugin_text)
            tiers = build(root)["tiers"]

            self.assertEqual(
                [item["path"] for item in tiers["router"]["files"]],
                [clr.ROUTER_FILE, clr.PLUGIN_ROUTER_FILE],
            )
            self.assertEqual(tiers["router"]["total_chars"], len(ROUTER) + len(plugin_text))
            plugin_frontmatter = "---\nname: shipglows\ndescription: Plugin router.\n---\n"
            router_frontmatter = "---\n" + ROUTER.split("---\n")[1] + "---\n"
            self.assertEqual(
                tiers["router"]["frontmatter_chars"],
                len(router_frontmatter) + len(plugin_frontmatter),
            )
            self.assertEqual(tiers["on_demand"]["file_count"], 3)
            self.assertNotIn(clr.PLUGIN_ROUTER_FILE, [item["path"] for item in tiers["on_demand"]["largest"]])
            self.assertNotIn(clr.PLUGIN_ROUTER_FILE, [item["path"] for item in tiers["activation"]["files"]])

    def test_missing_required_file_is_an_error(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            (root / "AGENT.md").unlink()
            with self.assertRaises(clr.ReportError):
                build(root)


class AliasAndInjectedBlockTests(unittest.TestCase):
    def test_agents_pointer_is_alias_and_not_double_counted(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            always = build(root)["tiers"]["always"]
            alias = next(item for item in always["files"] if item["path"] == "AGENTS.md")
            self.assertEqual(alias["alias_of"], "AGENT.md")
            self.assertEqual(alias["chars"], 0)
            agent_chars = len((root / "AGENT.md").read_bytes())
            claude_chars = len((root / "CLAUDE.md").read_bytes())
            self.assertEqual(always["total_chars"], agent_chars + claude_chars + len(BLOCK_TEXT))

    def test_agents_symlink_is_alias_and_not_double_counted(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            (root / "AGENTS.md").unlink()
            try:
                os.symlink("AGENT.md", root / "AGENTS.md")
            except OSError as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            always = build(root)["tiers"]["always"]
            alias = next(item for item in always["files"] if item["path"] == "AGENTS.md")
            self.assertEqual(alias["alias_of"], "AGENT.md")
            self.assertEqual(alias["chars"], 0)
            self.assertEqual(
                always["total_chars"],
                len((root / "AGENT.md").read_bytes()) + len((root / "CLAUDE.md").read_bytes()) + len(BLOCK_TEXT),
            )

    def test_injected_block_is_extracted_between_markers(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            always = build(root)["tiers"]["always"]
            block = next(item for item in always["files"] if item["path"] == clr.INJECTED_ENTRY)
            self.assertEqual(block["chars"], len(BLOCK_TEXT))
            self.assertEqual(block["sections"], [])
            self.assertEqual(clr.extract_injected_block(PSM1), BLOCK_TEXT)

    def test_missing_marker_exits_2_with_json_error(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            write(root, clr.INJECTED_SOURCE, "Set-StrictMode -Version Latest\n")
            code, out, err = run_cli(["--root", str(root)])
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            payload = json.loads(err)
            self.assertEqual(payload["status"], "error")
            self.assertIn("injected block markers", payload["error"])

    def test_usage_error_exits_2_with_json_error(self) -> None:
        code, out, err = run_cli(["--top", "0"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertEqual(json.loads(err)["status"], "error")


class SectionOutlineTests(unittest.TestCase):
    def test_level_two_sections_with_nested_subsections(self) -> None:
        text = "# Title\n\nintro\n\n## A\n\nbody a\n\n### sub\n\nx\n\n## B\n\nbody b\n"
        outlined = clr.outline(text)
        self.assertEqual([item["title"] for item in outlined], ["A", "B"])
        section_a = "## A\n\nbody a\n\n### sub\n\nx\n\n"
        self.assertEqual(outlined[0]["tokens"], clr.tokens_for(len(section_a)))

    def test_level_one_fallback_when_no_level_two(self) -> None:
        text = "---\nname: x\n---\n\n# One\n\ntext\n\n# Two\n\ntext2\n"
        self.assertEqual([item["title"] for item in clr.outline(text)], ["One", "Two"])

    def test_headings_inside_code_fences_are_ignored(self) -> None:
        text = "## Real\n\n```\n## Not a heading\n```\n"
        self.assertEqual([item["title"] for item in clr.outline(text)], ["Real"])


class UnitExtractionTests(unittest.TestCase):
    def test_paragraph_and_list_item_units(self) -> None:
        text = "First paragraph line one\ncontinues here.\n\n- list item one\n  continued item\n\n1. numbered item\n"
        units = clr.extract_units(text)
        self.assertEqual(
            units,
            ["First paragraph line one continues here.", "list item one continued item", "numbered item"],
        )

    def test_frontmatter_code_and_headings_are_excluded(self) -> None:
        text = (
            "---\ndescription: " + LONG_SHARED + "\n---\n"
            "# " + LONG_SHARED + "\n\n"
            "```\n" + LONG_SHARED + "\n```\n\n"
            "Body paragraph that is real.\n"
        )
        self.assertEqual(clr.extract_units(text), ["Body paragraph that is real."])

    def test_normalization_strips_emphasis_whitespace_and_case(self) -> None:
        self.assertEqual(
            clr.normalize_unit("**Always**   Read\tthe   Runbook__ "),
            "always read the runbook",
        )


class DuplicateTests(unittest.TestCase):
    def test_paragraph_duplicate_across_files_with_normalization(self) -> None:
        docs = [
            clr.Document("AGENT.md", clr.TIER_ALWAYS, "**Always** read the managed session environment file before every local server step in this repository now.\n"),
            clr.Document("skills/001-a/SKILL.md", clr.TIER_ACTIVATION, "always   READ the managed session environment file before every local server step in this repository now.\n"),
        ]
        groups = clr.find_duplicates(docs, min_chars=60)
        self.assertEqual(len(groups), 1)
        group = groups[0]
        self.assertEqual(group["files"], ["AGENT.md", "skills/001-a/SKILL.md"])
        self.assertEqual(group["occurrences"], 2)
        self.assertEqual(group["tiers"], [clr.TIER_ALWAYS, clr.TIER_ACTIVATION])
        self.assertEqual(group["redundant_tokens"], group["tokens"])
        self.assertTrue(group["text"].startswith("**Always** read"))

    def test_list_item_duplicate_matches_paragraph_elsewhere(self) -> None:
        docs = [
            clr.Document("AGENT.md", clr.TIER_ALWAYS, "- " + LONG_SHARED + "\n"),
            clr.Document("skills/001-a/references/r.md", clr.TIER_ON_DEMAND, LONG_SHARED + "\n"),
        ]
        groups = clr.find_duplicates(docs, min_chars=120)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["priority"], "always_or_router")

    def test_min_chars_threshold(self) -> None:
        short = "Short shared sentence that is under the threshold."
        docs = [
            clr.Document("AGENT.md", clr.TIER_ALWAYS, short + "\n"),
            clr.Document("CLAUDE.md", clr.TIER_ALWAYS, short + "\n"),
        ]
        self.assertEqual(clr.find_duplicates(docs, min_chars=120), [])
        self.assertEqual(len(clr.find_duplicates(docs, min_chars=10)), 1)

    def test_same_file_repetition_is_not_a_group(self) -> None:
        docs = [clr.Document("AGENT.md", clr.TIER_ALWAYS, LONG_SHARED + "\n\n" + LONG_SHARED + "\n")]
        self.assertEqual(clr.find_duplicates(docs, min_chars=120), [])

    def test_priority_ranking(self) -> None:
        always_text = "Always tier shared rule " + "a" * 130
        activation_text = "Activation shared rule " + "b" * 130
        on_demand_text = "On demand shared rule " + "c" * 130
        docs = [
            clr.Document("AGENT.md", clr.TIER_ALWAYS, always_text + "\n"),
            clr.Document("CLAUDE.md", clr.TIER_ALWAYS, always_text + "\n"),
            clr.Document("skills/001-a/SKILL.md", clr.TIER_ACTIVATION, activation_text * 5 + "\n"),
            clr.Document("skills/002-b/SKILL.md", clr.TIER_ACTIVATION, activation_text * 5 + "\n"),
            clr.Document("skills/001-a/references/x.md", clr.TIER_ON_DEMAND, on_demand_text * 20 + "\n"),
            clr.Document("skills/002-b/references/y.md", clr.TIER_ON_DEMAND, on_demand_text * 20 + "\n"),
        ]
        groups = clr.find_duplicates(docs, min_chars=120)
        priorities = [group["priority"] for group in groups]
        self.assertEqual(priorities, ["always_or_router", "activation_only", "on_demand"])
        self.assertGreater(groups[2]["redundant_tokens"], groups[0]["redundant_tokens"])

    def test_duplicates_in_report_are_limited_to_top(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            full = build(root, top=100, min_chars=20)["duplicates"]
            limited = build(root, top=1, min_chars=20)["duplicates"]
            self.assertEqual(limited["group_count"], full["group_count"])
            self.assertEqual(len(limited["top"]), min(1, full["group_count"]))

    def test_report_detects_shared_text_between_root_files(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            groups = build(root, min_chars=60)["duplicates"]["top"]
            texts = [group["files"] for group in groups]
            self.assertIn(["AGENT.md", "CLAUDE.md"], texts)


class RefModeTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "git is required for --ref tests")
    def test_ref_reads_committed_content_and_working_tree_differs(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            git = ["git", "-C", str(root)]
            subprocess.run([*git, "init", "-q"], check=True)
            subprocess.run([*git, "config", "core.autocrlf", "false"], check=True)
            subprocess.run([*git, "add", "-A"], check=True)
            subprocess.run(
                [*git, "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-q", "-m", "init"],
                check=True,
            )
            committed_agent = (root / "AGENT.md").read_bytes()

            write(root, "AGENT.md", "# Agent\n\n" + "Grown working tree text. " * 50 + "\n")
            write(root, "skills/003-gamma/SKILL.md", "---\nname: 003-gamma\ndescription: Gamma.\n---\n\n# Gamma\n\nNew.\n")

            ref_report = build(root, ref="HEAD")
            wt_report = build(root)

            self.assertEqual(ref_report["ref"], "HEAD")
            self.assertEqual(ref_report["tiers"]["always"]["files"][0]["chars"], len(committed_agent.decode("utf-8")))
            self.assertNotEqual(
                ref_report["tiers"]["always"]["files"][0]["chars"],
                wt_report["tiers"]["always"]["files"][0]["chars"],
            )
            ref_activation = [item["path"] for item in ref_report["tiers"]["activation"]["files"]]
            wt_activation = [item["path"] for item in wt_report["tiers"]["activation"]["files"]]
            self.assertNotIn("skills/003-gamma/SKILL.md", ref_activation)
            self.assertIn("skills/003-gamma/SKILL.md", wt_activation)

    @unittest.skipUnless(shutil.which("git"), "git is required for --ref tests")
    def test_invalid_ref_is_an_error(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            code, _, err = run_cli(["--root", str(root), "--ref", "refs/heads/does-not-exist"])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(err)["status"], "error")


class OutputTests(unittest.TestCase):
    def test_markdown_smoke(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            code, out, err = run_cli(["--root", str(root), "--format", "markdown", "--top", "3", "--min-chars", "60"])
            self.assertEqual(code, 0, err)
            self.assertIn("## Tier always", out)
            self.assertIn("## Tier activation", out)
            self.assertIn("## Tier on_demand", out)
            self.assertIn("## Duplicate groups", out)
            self.assertIn("| File | Chars | Tokens |", out)

    def test_markdown_lists_plugin_router_in_router_tier(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            write(root, clr.PLUGIN_ROUTER_FILE, "---\nname: shipglows\ndescription: Plugin router.\n---\n\n# Plugin\n\nPlugin router body.\n")
            code, out, err = run_cli(["--root", str(root), "--format", "markdown"])
            self.assertEqual(code, 0, err)
            self.assertIn(f"## Tier router: {clr.ROUTER_FILE}, {clr.PLUGIN_ROUTER_FILE}", out)

    def test_json_output_is_deterministic(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_repo(root)
            first = run_cli(["--root", str(root), "--min-chars", "60"])
            second = run_cli(["--root", str(root), "--min-chars", "60"])
            self.assertEqual(first[0], 0)
            self.assertEqual(first[1], second[1])
            payload = json.loads(first[1])
            self.assertEqual(payload["schemaVersion"], clr.SCHEMA_VERSION)
            self.assertEqual(list(payload.keys()), sorted(payload.keys()))


if __name__ == "__main__":
    unittest.main()
