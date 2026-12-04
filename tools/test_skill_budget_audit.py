#!/usr/bin/env python3
"""Scenario-first tests for the ShipGlows skill discovery budget audit."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import skill_budget_audit as audit


BLOCK_BEGIN = "# >>> ShipGlows development environment >>>"
BLOCK_END = "# <<< ShipGlows development environment <<<"
ENTRY_DEFAULT_SIZES: dict[str, int | None] = {
    "AGENT.md": 100,
    "CLAUDE.md": 100,
    "injected-block": 500,
    "skills/000-shipglows/SKILL.md": 100,
    "plugins/shipglows/skills/shipglows/SKILL.md": 100,
    "skills/sg-alpha/SKILL.md": 100,
}


def sized_skill_text(name: str, chars: int) -> str:
    """A valid SKILL.md of exactly chars characters (LF newlines)."""

    head = f"---\nname: {name}\ndescription: Route {name} work.\n---\n\n# {name}\n\n"
    return head + "y" * (chars - len(head) - 1) + "\n"


class SkillBudgetAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def make_skill(
        self,
        skills_root: Path,
        name: str,
        *,
        description: str | None = None,
        implicit: bool | str | None = None,
    ) -> Path:
        skill_dir = skills_root / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(
            "---\n"
            f"name: {name}\n"
            f"description: {description or f'Route {name} work.'}\n"
            "---\n\n"
            f"# {name}\n",
            encoding="utf-8",
        )
        if implicit is not None:
            agents_dir = skill_dir / "agents"
            agents_dir.mkdir()
            value = str(implicit).lower() if isinstance(implicit, bool) else implicit
            (agents_dir / "openai.yaml").write_text(
                "policy:\n"
                f"  allow_implicit_invocation: {value}\n",
                encoding="utf-8",
            )
        return skill_file

    def make_registry(
        self,
        skills_root: Path,
        *,
        public: tuple[str, ...] = ("sg-alpha",),
        router: str = "shipglows",
        include_all: bool = True,
    ) -> tuple[Path, dict[str, object]]:
        registry: dict[str, object] = {
            "format_version": "test",
            "public_catalog": {
                "domains": [
                    {
                        "id": "test",
                        "skills": [
                            {
                                "public_skill": name,
                                "runtime_skill": f"engine-{index}",
                                "internal_engines": [f"helper-{index}"],
                            }
                            for index, name in enumerate(public)
                        ],
                    }
                ],
                "router": {
                    "public_skill": router,
                    "runtime_skill": "000-router",
                },
            },
            "codex_expert_aliases": {
                "expert": {"runtime_engine": "alias-engine"},
            },
            "internal_catalog": {"include_all_runtime_skills": include_all},
        }
        registry_path = skills_root / "references" / "skill-invocation-registry.json"
        registry_path.parent.mkdir(parents=True, exist_ok=True)
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        return registry_path, registry

    def test_discovery_catalogs_are_derived_from_registry(self) -> None:
        available = {"sg-alpha", "shipglows", "engine-0", "helper-0", "orphan"}
        _, registry = self.make_registry(self.root / "skills")

        catalogs = audit.build_catalogs(registry, available)

        self.assertEqual(catalogs.public, frozenset({"sg-alpha", "shipglows"}))
        self.assertEqual(catalogs.expert, frozenset({"engine-0", "helper-0", "orphan"}))
        self.assertEqual(catalogs.all, frozenset(available))
        self.assertEqual(catalogs.errors, ())

    def test_declared_expert_catalog_is_used_when_include_all_is_disabled(self) -> None:
        available = {"sg-alpha", "shipglows", "engine-0", "helper-0", "alias-engine", "orphan"}
        _, registry = self.make_registry(self.root / "skills", include_all=False)

        catalogs = audit.build_catalogs(registry, available)

        self.assertEqual(
            catalogs.expert,
            frozenset({"engine-0", "helper-0", "000-router", "alias-engine"})
            & available,
        )
        self.assertNotIn("orphan", catalogs.all)

    def test_implicit_mode_filters_experts_but_installed_mode_keeps_them(self) -> None:
        skills_root = self.root / "skills"
        self.make_skill(skills_root, "sg-alpha", implicit=True)
        self.make_skill(skills_root, "shipglows")
        self.make_skill(skills_root, "engine", implicit=False)
        _, registry = self.make_registry(skills_root)
        audits = audit.audit_all(skills_root, batch_size=8)
        catalogs = audit.build_catalogs(registry, {item.name for item in audits})

        implicit = audit.select_audits(audits, catalogs, "all", "implicit")
        installed = audit.select_audits(audits, catalogs, "all", "installed")

        self.assertEqual({item.name for item in implicit}, {"sg-alpha", "shipglows"})
        self.assertEqual({item.name for item in installed}, {"sg-alpha", "shipglows", "engine"})

    def test_portable_verdict_is_clone_depth_invariant(self) -> None:
        shallow = self.root / "a" / "skills"
        deep = self.root / "a" / "much" / "deeper" / "checkout" / "skills"
        for skills_root in (shallow, deep):
            self.make_skill(skills_root, "sg-alpha")
            self.make_skill(skills_root, "shipglows")
            self.make_registry(skills_root)

        shallow_audits = audit.audit_all(shallow, 8)
        deep_audits = audit.audit_all(deep, 8)
        registry = audit.load_registry(shallow / "references" / "skill-invocation-registry.json")
        shallow_catalogs = audit.build_catalogs(registry, {item.name for item in shallow_audits})
        deep_catalogs = audit.build_catalogs(registry, {item.name for item in deep_audits})
        shallow_selected = audit.select_audits(shallow_audits, shallow_catalogs, "all", "implicit")
        deep_selected = audit.select_audits(deep_audits, deep_catalogs, "all", "implicit")

        self.assertEqual(
            audit.summary(shallow_selected)["relative_budget"],
            audit.summary(deep_selected)["relative_budget"],
        )
        self.assertNotEqual(
            audit.summary(shallow_selected)["absolute_budget"],
            audit.summary(deep_selected)["absolute_budget"],
        )
        portable = int(audit.summary(shallow_selected)["relative_budget"])
        self.assertEqual(audit.source_budget_errors(deep_selected, deep_catalogs, portable), [])
        self.assertGreater(int(audit.summary(deep_selected)["absolute_budget"]), portable)

    def test_source_absolute_overage_is_reported_as_non_blocking_diagnostic(self) -> None:
        skills_root = self.root / "very" / "deep" / "source" / "skills"
        self.make_skill(skills_root, "sg-alpha")
        self.make_skill(skills_root, "shipglows")
        _, registry = self.make_registry(skills_root)
        audits = audit.audit_all(skills_root, 8)
        catalogs = audit.build_catalogs(registry, {item.name for item in audits})
        selected = audit.select_audits(audits, catalogs, "all", "implicit")
        portable = int(audit.summary(selected)["relative_budget"])

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            audit.print_text(audits, selected, "all", "implicit", portable, [], [])

        self.assertIn("Repo-relative estimate (portable verdict)", output.getvalue())
        self.assertIn("Absolute estimate (source diagnostic only)", output.getvalue())
        self.assertEqual(audit.source_budget_errors(selected, catalogs, portable), [])

    def test_runtime_paths_are_lexical_and_runtime_overage_blocks(self) -> None:
        runtime_root = self.root / "runtime" / "skills"
        self.make_skill(runtime_root, "sg-alpha")
        self.make_skill(runtime_root, "shipglows")
        _, registry = self.make_registry(runtime_root)

        with mock.patch.object(Path, "resolve", side_effect=AssertionError("resolve must not run")):
            report = audit.audit_runtime(runtime_root, registry, "all", "implicit", 8, budget=1)

        expected = sum(
            len(str(audit.lexical_absolute(item.path))) + len(item.name) + len(item.description)
            for item in report.selected
        )
        self.assertEqual(report.root, audit.lexical_absolute(runtime_root))
        self.assertEqual(report.lexical_budget, expected)
        self.assertTrue(any("runtime lexical aggregate estimate exceeds" in error for error in report.errors))

    def test_repeated_runtime_roots_are_preserved_by_cli_parser(self) -> None:
        args = audit.parse_args(
            [
                "--runtime-skills-root",
                "first",
                "--runtime-skills-root",
                "second",
            ]
        )
        self.assertEqual(args.runtime_skills_root, ["first", "second"])

    def test_malformed_policy_is_a_hard_diagnostic_even_outside_selected_catalog(self) -> None:
        skills_root = self.root / "skills"
        self.make_skill(skills_root, "sg-alpha")
        self.make_skill(skills_root, "shipglows")
        self.make_skill(skills_root, "engine", implicit="sometimes")
        registry_path, _ = self.make_registry(skills_root)
        args = audit.parse_args(
            [
                "--skills-root",
                str(skills_root),
                "--registry",
                str(registry_path),
                "--catalog",
                "public",
            ]
        )

        with contextlib.redirect_stdout(io.StringIO()):
            exit_code = audit.run(args)

        engine = next(item for item in audit.audit_all(skills_root, 8) if item.name == "engine")
        self.assertTrue(any("must be true or false" in error for error in engine.errors))
        self.assertEqual(exit_code, 1)

    def test_missing_and_malformed_inputs_fail_actionably(self) -> None:
        with self.assertRaisesRegex(audit.AuditInputError, "skills root not found"):
            audit.iter_skill_files(self.root / "missing")

        skills_root = self.root / "skills"
        self.make_skill(skills_root, "sg-alpha")
        with self.assertRaisesRegex(audit.AuditInputError, "registry not found"):
            audit.load_registry(skills_root / "missing.json")

        malformed = skills_root / "registry.json"
        malformed.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(audit.AuditInputError, "cannot read registry"):
            audit.load_registry(malformed)

    def test_invalid_budget_is_rejected(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                audit.parse_args(["--budget", "0"])
        self.assertEqual(raised.exception.code, 2)

    def test_public_catalog_missing_skill_is_a_blocking_error(self) -> None:
        skills_root = self.root / "skills"
        self.make_skill(skills_root, "sg-alpha")
        _, registry = self.make_registry(skills_root)

        catalogs = audit.build_catalogs(registry, {"sg-alpha"})

        self.assertEqual(catalogs.errors, ("public catalog skill missing on disk: shipglows",))

    def test_root_context_measures_present_files_and_skips_missing_home(self) -> None:
        repo = self.root / "repo"
        repo.mkdir()
        (repo / "CLAUDE.md").write_text("a" * 100, encoding="utf-8")
        (repo / "AGENT.md").write_text("b" * 50, encoding="utf-8")
        home = self.root / "home-without-claude"
        home.mkdir()

        report = audit.audit_root_context(repo, home)

        self.assertEqual(report.total_chars, 150)
        self.assertEqual(report.warnings, [])
        labels = {item.label: item.present for item in report.files}
        self.assertEqual(labels, {"~/.claude/CLAUDE.md": False, "CLAUDE.md": True, "AGENT.md": True})

    def test_root_context_warns_per_file_and_on_aggregate(self) -> None:
        repo = self.root / "repo"
        repo.mkdir()
        (repo / "CLAUDE.md").write_text("a" * 40, encoding="utf-8")
        home = self.root / "home"
        (home / ".claude").mkdir(parents=True)
        (home / ".claude" / "CLAUDE.md").write_text("g" * 80, encoding="utf-8")

        report = audit.audit_root_context(repo, home, file_warning=60, aggregate_warning=100)

        self.assertEqual(len(report.warnings), 2)
        self.assertIn("~/.claude/CLAUDE.md", report.warnings[0])
        self.assertIn("aggregate", report.warnings[1])

    def test_root_context_warning_fails_only_in_strict_mode(self) -> None:
        skills_root = self.root / "repo" / "skills"
        self.make_skill(skills_root, "sg-alpha")
        self.make_skill(skills_root, "shipglows")
        registry_path, _ = self.make_registry(skills_root)
        self.write_injected_source(skills_root.parent)
        base = ["--skills-root", str(skills_root), "--registry", str(registry_path)]
        home = self.root / "home"
        (home / ".claude").mkdir(parents=True)
        (home / ".claude" / "CLAUDE.md").write_text(
            "g" * (audit.ROOT_CONTEXT_FILE_WARNING + 1), encoding="utf-8"
        )

        with mock.patch.object(Path, "home", return_value=home):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                relaxed = audit.run(audit.parse_args(base))
            with contextlib.redirect_stdout(io.StringIO()):
                strict = audit.run(audit.parse_args([*base, "--strict"]))
                skipped = audit.run(audit.parse_args([*base, "--strict", "--no-root-context"]))

        self.assertIn("Root context (always loaded)", output.getvalue())
        self.assertIn(f"~/.claude/CLAUDE.md: {audit.ROOT_CONTEXT_FILE_WARNING + 1} chars", output.getvalue())
        self.assertEqual((relaxed, strict, skipped), (0, 1, 0))

    def write_injected_source(self, repo: Path, block_chars: int = 500) -> None:
        """Write the agent instruction module with one injected block of exactly block_chars."""

        body = "x" * (block_chars - len(BLOCK_BEGIN) - len(BLOCK_END) - 3) + "\n"
        module = "Set-StrictMode -Version Latest\n" + BLOCK_BEGIN + "\n" + body + BLOCK_END + "\n"
        path = repo / "cli" / "windows" / "ShipGlows.AgentInstructions.psm1"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(module.encode("utf-8"))

    def make_entry_repo(self, sizes: dict[str, int | None], name: str = "entry-repo") -> tuple[Path, Path]:
        """Fixture repo whose entry files have exact sizes; a None size omits the file."""

        repo = self.root / name
        skills_root = repo / "skills"
        values = {**ENTRY_DEFAULT_SIZES, **sizes}

        def put(rel: str, text: str) -> None:
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

        if values["AGENT.md"] is not None:
            put("AGENT.md", "a" * values["AGENT.md"])
        if values["CLAUDE.md"] is not None:
            put("CLAUDE.md", "a" * values["CLAUDE.md"])
        if values["injected-block"] is not None:
            self.write_injected_source(repo, values["injected-block"])
        if values["skills/000-shipglows/SKILL.md"] is not None:
            put("skills/000-shipglows/SKILL.md", sized_skill_text("000-shipglows", values["skills/000-shipglows/SKILL.md"]))
        if values["plugins/shipglows/skills/shipglows/SKILL.md"] is not None:
            put(
                "plugins/shipglows/skills/shipglows/SKILL.md",
                sized_skill_text("shipglows", values["plugins/shipglows/skills/shipglows/SKILL.md"]),
            )
        put("skills/sg-alpha/SKILL.md", sized_skill_text("sg-alpha", values["skills/sg-alpha/SKILL.md"]))
        self.make_skill(skills_root, "shipglows")
        registry_path, _ = self.make_registry(skills_root)
        return repo, registry_path

    def run_audit(self, argv: list[str]) -> tuple[int, str]:
        output = io.StringIO()
        with mock.patch.object(Path, "home", return_value=self.root / "no-home"):
            with contextlib.redirect_stdout(output):
                code = audit.run(audit.parse_args(argv))
        return code, output.getvalue()

    def run_entry_audit(self, repo: Path, registry: Path, *extra: str) -> tuple[int, str]:
        return self.run_audit(["--skills-root", str(repo / "skills"), "--registry", str(registry), *extra])

    def test_entry_caps_pass_at_cap_with_and_without_no_root_context(self) -> None:
        repo, registry = self.make_entry_repo(
            {
                "AGENT.md": audit.AGENT_ENTRY_CAP,
                "CLAUDE.md": audit.CLAUDE_ENTRY_CAP,
                "injected-block": audit.INJECTED_BLOCK_ENTRY_CAP,
                "skills/000-shipglows/SKILL.md": audit.ROUTER_ENTRY_CAP,
                "plugins/shipglows/skills/shipglows/SKILL.md": audit.PLUGIN_ROUTER_ENTRY_CAP,
                "skills/sg-alpha/SKILL.md": audit.SKILL_ENTRY_CAP,
            },
            name="at-cap",
        )
        for extra in ([], ["--no-root-context"]):
            with self.subTest(extra=extra):
                code, output = self.run_entry_audit(repo, registry, *extra)
                self.assertEqual(code, 0, output)
                self.assertNotIn("ERROR", output)

    def test_each_entry_cap_is_a_hard_error_one_char_over(self) -> None:
        cases = {
            "AGENT.md": ("AGENT.md", audit.AGENT_ENTRY_CAP),
            "CLAUDE.md": ("CLAUDE.md", audit.CLAUDE_ENTRY_CAP),
            "injected-block": ("injected-block", audit.INJECTED_BLOCK_ENTRY_CAP),
            "skills/000-shipglows/SKILL.md": ("skills/000-shipglows/SKILL.md", audit.ROUTER_ENTRY_CAP),
            "plugins/shipglows/skills/shipglows/SKILL.md": (
                "plugins/shipglows/skills/shipglows/SKILL.md",
                audit.PLUGIN_ROUTER_ENTRY_CAP,
            ),
            "skills/sg-alpha/SKILL.md": ("skills/sg-alpha/SKILL.md", audit.SKILL_ENTRY_CAP),
        }
        for key, (error_id, cap) in cases.items():
            for extra in ([], ["--no-root-context"]):
                with self.subTest(file=key, extra=extra):
                    repo, registry = self.make_entry_repo({key: cap + 1}, name=f"over-{error_id.replace('/', '_')}-{len(extra)}")
                    code, output = self.run_entry_audit(repo, registry, *extra)
                    self.assertEqual(code, 1, output)
                    self.assertIn(f"entry-cap:{error_id}: {cap + 1} chars exceeds cap {cap}", output)

    def test_missing_injected_block_is_a_hard_error(self) -> None:
        repo, registry = self.make_entry_repo({"injected-block": None}, name="no-module")
        code, output = self.run_entry_audit(repo, registry, "--no-root-context")
        self.assertEqual(code, 1, output)
        self.assertIn("entry-cap:injected-block-missing", output)

        repo, registry = self.make_entry_repo({}, name="no-markers")
        (repo / audit.INJECTED_SOURCE).write_bytes(b"Set-StrictMode -Version Latest\n")
        code, output = self.run_entry_audit(repo, registry, "--no-root-context")
        self.assertEqual(code, 1, output)
        self.assertIn("entry-cap:injected-block-missing", output)

    def test_absent_optional_entry_files_are_skipped(self) -> None:
        repo, registry = self.make_entry_repo(
            {
                "AGENT.md": None,
                "CLAUDE.md": None,
                "skills/000-shipglows/SKILL.md": None,
                "plugins/shipglows/skills/shipglows/SKILL.md": None,
            },
            name="optional-absent",
        )
        code, output = self.run_entry_audit(repo, registry, "--no-root-context")
        self.assertEqual(code, 0, output)
        self.assertEqual(output.count("absent (skipped)"), 4)

    def test_entry_caps_count_lf_normalized_characters(self) -> None:
        repo, _ = self.make_entry_repo({}, name="crlf")
        (repo / "AGENT.md").write_bytes(("a" * (audit.AGENT_ENTRY_CAP - 1) + "\r\n").encode("utf-8"))

        report = audit.audit_entry_caps(repo)

        row = next(item for item in report.rows if item.label == "AGENT.md")
        self.assertEqual(row.chars, audit.AGENT_ENTRY_CAP)
        self.assertEqual(row.status, "ok")
        self.assertEqual(report.errors, [])

    def test_entry_caps_table_renders_in_text_and_markdown(self) -> None:
        repo, registry = self.make_entry_repo({}, name="render")
        code, text = self.run_entry_audit(repo, registry, "--no-root-context")
        self.assertEqual(code, 0, text)
        self.assertIn("Entry caps (hard, LF-normalized chars):", text)
        code, markdown = self.run_entry_audit(repo, registry, "--no-root-context", "--format", "markdown")
        self.assertEqual(code, 0, markdown)
        self.assertIn("### Entry caps", markdown)
        self.assertIn("| `AGENT.md` | 100 | 6000 | ok |", markdown)

    def test_real_repository_passes_entry_caps_and_skill_budget(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        code, output = self.run_audit(["--skills-root", str(repo / "skills"), "--no-root-context"])
        self.assertEqual(code, 0, output)
        self.assertIn("AGENT.md", output)



if __name__ == "__main__":
    unittest.main()
