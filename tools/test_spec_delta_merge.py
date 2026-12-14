#!/usr/bin/env python3
"""Tests for the deterministic capability delta merge (tools/spec_delta_merge.py)."""

from __future__ import annotations

from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from tools import spec_delta_merge as sdm


DATE = "2026-11-22"


def requirement(name: str, verb: str = "SHALL", detail: str = "respond") -> str:
    return (
        f"### Requirement: {name}\n\n"
        f"The system {verb} {detail}.\n\n"
        f"#### Scenario: {name} nominal\n\n"
        f"- **WHEN** the operator triggers {name}\n"
        f"- **THEN** the system does {detail}\n"
    )


def living(*names: str, capability: str = "demo") -> str:
    blocks = "\n".join(requirement(name) for name in names)
    return (
        "---\n"
        "artifact: capability_spec\n"
        'artifact_version: "1.0.0"\n'
        'updated: "2026-01-01"\n'
        "---\n\n"
        f"# Capability: {capability}\n\n"
        "## Purpose\n\nDemo capability.\n\n"
        "## Requirements\n\n"
        f"{blocks}\n"
        "## Change History\n\n"
        "| Date | Change spec | Operation | Requirement | Reason |\n"
        "|------|-------------|-----------|-------------|--------|\n"
    )


def change(added: str = "", modified: str = "", removed: str = "", capability: str = "demo") -> str:
    return (
        "---\nartifact: spec\n---\n\n# Spec: demo change\n\n"
        "## Capability Delta\n\n"
        f"- Capability: `{capability}`\n\n"
        f"## ADDED Requirements\n\n{added or 'None'}\n\n"
        f"## MODIFIED Requirements\n\n{modified or 'None'}\n\n"
        f"## REMOVED Requirements\n\n{removed or 'None'}\n\n"
        "## Acceptance Criteria\n\n- [ ] AC 1: Given x, when y, then z.\n"
    )


def removal(name: str, reason: str = "Replaced by a simpler flow.") -> str:
    return f"### Requirement: {name}\n\n**Reason**: {reason}\n"


class Workspace:
    """A temporary specs directory holding one change spec and living specs."""

    def __init__(self, test: unittest.TestCase) -> None:
        temporary = TemporaryDirectory()
        test.addCleanup(temporary.cleanup)
        self.specs = Path(temporary.name) / "specs"
        self.capabilities = self.specs / "capabilities"
        self.capabilities.mkdir(parents=True)
        self.spec = self.specs / "demo-change.md"

    def write_living(self, text: str, capability: str = "demo") -> Path:
        path = self.capabilities / f"{capability}.md"
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def write_change(self, text: str) -> Path:
        self.spec.write_text(text, encoding="utf-8", newline="\n")
        return self.spec

    def merge(self, **options: object) -> "sdm.MergeResult":
        return sdm.merge_change_spec(self.spec, date=DATE, **options)


class MissingTargetRefusalTests(unittest.TestCase):
    """Critical rule: a MODIFIED or REMOVED delta without a matching requirement is refused."""

    def test_modified_without_matching_requirement_is_refused(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login"))
        before = target.read_bytes()
        ws.write_change(change(modified=requirement("Logout", detail="end the session")))
        with self.assertRaises(sdm.DeltaError) as caught:
            ws.merge()
        self.assertIn("MODIFIED", str(caught.exception))
        self.assertIn("Logout", str(caught.exception))
        self.assertEqual(before, target.read_bytes())

    def test_removed_without_matching_requirement_is_refused(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login"))
        before = target.read_bytes()
        ws.write_change(change(removed=removal("Logout")))
        with self.assertRaises(sdm.DeltaError) as caught:
            ws.merge()
        self.assertIn("REMOVED", str(caught.exception))
        self.assertIn("Logout", str(caught.exception))
        self.assertEqual(before, target.read_bytes())

    def test_modified_or_removed_against_missing_capability_file_is_refused(self) -> None:
        for delta in (change(modified=requirement("Login")), change(removed=removal("Login"))):
            ws = Workspace(self)
            ws.write_change(delta)
            with self.assertRaises(sdm.DeltaError):
                ws.merge(create=True)
            self.assertEqual([], list(ws.capabilities.iterdir()))

    def test_one_missing_target_blocks_the_whole_merge(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login", "Export"))
        before = target.read_bytes()
        ws.write_change(change(
            added=requirement("Import"),
            modified=requirement("Login", detail="require a second factor"),
            removed=removal("Ghost"),
        ))
        with self.assertRaises(sdm.DeltaError):
            ws.merge()
        self.assertEqual(before, target.read_bytes())

    def test_cli_exits_nonzero_and_leaves_living_spec_untouched(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login"))
        before = target.read_bytes()
        ws.write_change(change(removed=removal("Ghost")))
        self.assertEqual(1, sdm.main([str(ws.spec), "--date", DATE]))
        self.assertEqual(before, target.read_bytes())

    def test_property_any_unmatched_modified_or_removed_is_refused(self) -> None:
        rng = random.Random(20261122)
        pool = [f"Req {index}" for index in range(12)]
        for _ in range(200):
            existing = rng.sample(pool, rng.randint(0, 6))
            absent = [name for name in pool if name not in existing]
            ghost = rng.choice(absent)
            operation = rng.choice(("modified", "removed"))
            valid_modified = rng.sample(existing, rng.randint(0, len(existing)))
            valid_removed = [name for name in existing if name not in valid_modified and rng.random() < 0.5]
            added = [name for name in absent if name != ghost and rng.random() < 0.3]
            modified_names = valid_modified + ([ghost] if operation == "modified" else [])
            removed_names = valid_removed + ([ghost] if operation == "removed" else [])
            rng.shuffle(modified_names)
            rng.shuffle(removed_names)
            ws = Workspace(self)
            target = ws.write_living(living(*existing))
            before = target.read_bytes()
            ws.write_change(change(
                added="\n".join(requirement(name) for name in added),
                modified="\n".join(requirement(name, detail="change") for name in modified_names),
                removed="\n".join(removal(name) for name in removed_names),
            ))
            with self.assertRaises(sdm.DeltaError, msg=f"{operation} {ghost} over {existing}") as caught:
                ws.merge()
            self.assertIn(ghost, str(caught.exception))
            self.assertEqual(before, target.read_bytes())


class MergeBehaviourTests(unittest.TestCase):
    def test_added_appends_modified_replaces_removed_deletes(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login", "Export", "Legacy sync"))
        ws.write_change(change(
            added=requirement("Import", verb="MUST", detail="accept CSV"),
            modified=requirement("Login", detail="require a second factor"),
            removed=removal("Legacy sync", reason="Superseded by Import."),
        ))
        result = ws.merge()
        merged = target.read_text(encoding="utf-8")
        document = sdm.parse_capability(merged)
        self.assertEqual(["Login", "Export", "Import"], [item.name for item in document.requirements])
        self.assertIn("require a second factor", merged)
        self.assertNotIn("The system SHALL respond.\n\n#### Scenario: Login nominal", merged)
        self.assertNotIn("### Requirement: Legacy sync", merged)
        self.assertIn("| 2026-11-22 | demo-change | REMOVED | Legacy sync | Superseded by Import. |", merged)
        self.assertIn("| 2026-11-22 | demo-change | MODIFIED | Login |", merged)
        self.assertIn("| 2026-11-22 | demo-change | ADDED | Import |", merged)
        self.assertIn('updated: "2026-11-22"', merged)
        self.assertEqual([target], result.written)
        self.assertEqual([], sdm.validate_capability_text(merged))

    def test_merge_is_deterministic(self) -> None:
        outputs = []
        for _ in range(2):
            ws = Workspace(self)
            target = ws.write_living(living("Login", "Export"))
            ws.write_change(change(added=requirement("Import"), modified=requirement("Export", detail="stream")))
            ws.merge()
            outputs.append(target.read_bytes())
        self.assertEqual(outputs[0], outputs[1])

    def test_second_merge_of_same_change_is_refused(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login"))
        ws.write_change(change(modified=requirement("Login", detail="require a second factor")))
        ws.merge()
        after_first = target.read_bytes()
        with self.assertRaises(sdm.DeltaError) as caught:
            ws.merge()
        self.assertIn("already merged", str(caught.exception))
        self.assertEqual(after_first, target.read_bytes())

    def test_check_mode_validates_without_writing(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login"))
        before = target.read_bytes()
        ws.write_change(change(added=requirement("Import")))
        result = ws.merge(check=True)
        self.assertEqual(before, target.read_bytes())
        self.assertEqual([], result.written)
        self.assertEqual([("demo", "ADDED", "Import")], result.operations)

    def test_added_existing_requirement_is_refused(self) -> None:
        ws = Workspace(self)
        ws.write_living(living("Login"))
        ws.write_change(change(added=requirement("login")))
        with self.assertRaises(sdm.DeltaError) as caught:
            ws.merge()
        self.assertIn("ADDED", str(caught.exception))

    def test_new_capability_requires_create_flag(self) -> None:
        ws = Workspace(self)
        ws.write_change(change(added=requirement("Import"), capability="imports"))
        with self.assertRaises(sdm.DeltaError):
            ws.merge()
        result = ws.merge(create=True)
        created = ws.capabilities / "imports.md"
        self.assertEqual([created], result.written)
        text = created.read_text(encoding="utf-8")
        self.assertIn("# Capability: imports", text)
        self.assertEqual([], sdm.validate_capability_text(text))

    def test_two_capabilities_merge_atomically(self) -> None:
        ws = Workspace(self)
        first = ws.write_living(living("Login"), "auth")
        second = ws.write_living(living("Export", capability="exports"), "exports")
        before = (first.read_bytes(), second.read_bytes())
        spec = (
            "# Spec: two\n\n"
            "## Capability Delta\n\n- Capability: `auth`\n\n"
            f"## ADDED Requirements\n\n{requirement('Logout')}\n"
            "## Capability Delta\n\n- Capability: `exports`\n\n"
            f"## REMOVED Requirements\n\n{removal('Ghost')}\n"
        )
        ws.write_change(spec)
        with self.assertRaises(sdm.DeltaError):
            ws.merge()
        self.assertEqual(before, (first.read_bytes(), second.read_bytes()))
        ws.write_change(spec.replace("Ghost", "Export"))
        result = ws.merge()
        self.assertEqual({first, second}, set(result.written))
        self.assertIn("### Requirement: Logout", first.read_text(encoding="utf-8"))
        self.assertNotIn("### Requirement: Export", second.read_text(encoding="utf-8"))

    def test_spec_without_delta_is_a_clean_no_op(self) -> None:
        ws = Workspace(self)
        ws.write_change("# Spec: docs only\n\n## Capability Delta\n\n- Capability: none, because docs only.\n\n"
                        "## ADDED Requirements\n\nNone\n")
        result = ws.merge()
        self.assertEqual([], result.operations)
        self.assertEqual(0, sdm.main([str(ws.spec), "--date", DATE]))

    def test_delta_without_capability_is_refused(self) -> None:
        ws = Workspace(self)
        ws.write_change(f"# Spec\n\n## ADDED Requirements\n\n{requirement('Import')}")
        with self.assertRaises(sdm.DeltaError) as caught:
            ws.merge()
        self.assertIn("Capability", str(caught.exception))

    def test_unsafe_capability_name_is_refused(self) -> None:
        ws = Workspace(self)
        ws.write_change(change(added=requirement("Import"), capability="../escape"))
        with self.assertRaises(sdm.DeltaError):
            ws.merge(create=True)
        self.assertFalse((ws.specs / "escape.md").exists())

    def test_headings_inside_code_fences_are_ignored(self) -> None:
        ws = Workspace(self)
        target = ws.write_living(living("Login"))
        fenced = "```markdown\n## REMOVED Requirements\n\n### Requirement: Ghost\n```\n"
        ws.write_change(change(added=requirement("Import")) + "\n## Notes\n\n" + fenced)
        ws.merge()
        self.assertIn("### Requirement: Import", target.read_text(encoding="utf-8"))


class RequirementShapeTests(unittest.TestCase):
    def assert_refused(self, spec: str, needle: str) -> None:
        ws = Workspace(self)
        ws.write_living(living("Login"))
        ws.write_change(spec)
        with self.assertRaises(sdm.DeltaError) as caught:
            ws.merge()
        self.assertIn(needle, str(caught.exception))

    def test_requirement_needs_shall_or_must(self) -> None:
        weak = requirement("Import").replace("SHALL", "should")
        self.assert_refused(change(added=weak), "SHALL or MUST")

    def test_requirement_needs_a_scenario(self) -> None:
        self.assert_refused(change(added="### Requirement: Import\n\nThe system SHALL import.\n"), "Scenario")

    def test_scenario_needs_when_and_then(self) -> None:
        no_then = requirement("Import").replace("- **THEN** the system does respond\n", "")
        self.assert_refused(change(added=no_then), "THEN")
        no_when = requirement("Import").replace("- **WHEN** the operator triggers Import\n", "")
        self.assert_refused(change(added=no_when), "WHEN")

    def test_removed_needs_a_reason(self) -> None:
        self.assert_refused(change(removed="### Requirement: Login\n"), "Reason")

    def test_same_requirement_in_two_operations_is_refused(self) -> None:
        self.assert_refused(
            change(modified=requirement("Login", detail="change"), removed=removal("Login")),
            "more than one",
        )

    def test_validate_capability_reports_structural_errors(self) -> None:
        duplicated = living("Login", "Login")
        errors = sdm.validate_capability_text(duplicated)
        self.assertTrue(any("duplicate" in error for error in errors))
        missing_section = "# Capability: demo\n\nNo requirements section.\n"
        self.assertTrue(sdm.validate_capability_text(missing_section))

    def test_cli_validate_mode(self) -> None:
        ws = Workspace(self)
        good = ws.write_living(living("Login"))
        self.assertEqual(0, sdm.main(["--validate", str(good)]))
        bad = ws.write_living(living("Login").replace("SHALL", "may"), "bad")
        self.assertEqual(1, sdm.main(["--validate", str(bad)]))


ROOT = Path(__file__).resolve().parents[1]
CAPABILITIES = ROOT / "shipglows_data" / "workflow" / "specs" / "capabilities"


def dated(body: str, created: str = "2026-12-01") -> str:
    return f'---\nartifact: spec\ncreated: "{created}"\n---\n\n# Spec: demo change\n\n{body}'


class RequireDeltaTests(unittest.TestCase):
    """Readiness gate: a change spec must declare its capability delta or `none, because ...`."""

    def run_gate(self, text: str) -> int:
        ws = Workspace(self)
        ws.write_change(text)
        self.ws = ws
        return sdm.main([str(ws.spec), "--require-delta", "--date", DATE])

    def test_spec_without_delta_section_is_refused(self) -> None:
        text = dated("## Acceptance Criteria\n\n- [ ] AC 1: Given x, when y, then z.\n")
        self.assertIn("## Capability Delta", " ".join(sdm.delta_declaration_errors(text)))
        self.assertEqual(1, self.run_gate(text))

    def test_spec_older_than_the_format_is_exempt(self) -> None:
        text = dated("## Acceptance Criteria\n\n- [ ] AC 1: Given x, when y, then z.\n", created="2026-11-21")
        self.assertEqual([], sdm.delta_declaration_errors(text))
        self.assertEqual(0, self.run_gate(text))

    def test_spec_without_created_date_is_not_exempt(self) -> None:
        self.assertEqual(1, self.run_gate("# Spec\n\n## Acceptance Criteria\n\n- [ ] AC 1\n"))

    def test_none_with_reason_passes_and_none_without_reason_is_refused(self) -> None:
        section = "## Capability Delta\n\n- Capability: none{reason}\n\n## ADDED Requirements\n\nNone\n"
        self.assertEqual(0, self.run_gate(dated(section.format(reason=", because documentation only."))))
        self.assertEqual(1, self.run_gate(dated(section.format(reason=""))))
        self.assertEqual(1, self.run_gate(dated(section.format(reason=", because"))))

    def test_named_capability_without_requirement_is_refused(self) -> None:
        body = change().split("# Spec: demo change\n\n", 1)[1]
        errors = sdm.delta_declaration_errors(dated(body))
        self.assertTrue(any("demo" in error and "requirement" in error for error in errors), errors)
        self.assertEqual(1, self.run_gate(dated(body)))

    def test_valid_delta_passes_without_writing_even_for_a_new_capability(self) -> None:
        body = change(added=requirement("Import")).split("# Spec: demo change\n\n", 1)[1]
        self.assertEqual(0, self.run_gate(dated(body)))
        self.assertEqual([], list(self.ws.capabilities.glob("*.md")))

    def test_delta_already_merged_at_closure_still_passes(self) -> None:
        body = change(added=requirement("Import")).split("# Spec: demo change\n\n", 1)[1]
        ws = Workspace(self)
        ws.write_living(living("Export"))
        ws.write_change(dated(body))
        ws.merge()
        merged = (ws.capabilities / "demo.md").read_text(encoding="utf-8")
        self.assertEqual(0, sdm.main([str(ws.spec), "--require-delta", "--date", DATE]))
        self.assertEqual(merged, (ws.capabilities / "demo.md").read_text(encoding="utf-8"))

    def test_infeasible_merge_is_refused(self) -> None:
        body = change(modified=requirement("Ghost")).split("# Spec: demo change\n\n", 1)[1]
        self.assertEqual(1, self.run_gate(dated(body)))


CLOSURE = (
    "\n## Skill Run History\n\n"
    "| Date | Skill | Model | Result | Notes |\n"
    "|------|-------|-------|--------|-------|\n"
    "| 2026-12-10 | 104-sg-end | model | closed | done |\n"
)


class AuditTests(unittest.TestCase):
    """Periodic health check of a project's specs directory (`--audit`)."""

    def setUp(self) -> None:
        self.ws = Workspace(self)
        self.ws.write_living(living("Export"))

    def audit(self) -> int:
        return sdm.main(["--audit", str(self.ws.specs)])

    def delta_spec(self, tail: str = "") -> str:
        body = change(added=requirement("Import")).split("# Spec: demo change\n\n", 1)[1]
        return dated(body) + tail

    def test_healthy_directory_passes(self) -> None:
        self.ws.write_change(self.delta_spec())
        self.assertEqual(([], 1, 1), sdm.audit_specs(self.ws.specs))
        self.assertEqual(0, self.audit())

    def test_missing_directory_is_nothing_to_audit(self) -> None:
        self.assertEqual(0, sdm.main(["--audit", str(self.ws.specs / "absent")]))

    def test_invalid_living_spec_is_a_finding(self) -> None:
        self.ws.write_living("# Capability: demo\n\nno sections\n")
        findings, _, _ = sdm.audit_specs(self.ws.specs)
        self.assertTrue(any(item.startswith("capabilities/demo.md:") for item in findings), findings)
        self.assertEqual(1, self.audit())

    def test_recent_spec_without_delta_is_a_finding(self) -> None:
        self.ws.write_change(dated("## Acceptance Criteria\n\n- [ ] AC 1\n"))
        findings, _, _ = sdm.audit_specs(self.ws.specs)
        self.assertTrue(any("demo-change.md" in item and "## Capability Delta" in item for item in findings), findings)
        self.assertEqual(1, self.audit())

    def test_closed_spec_with_unmerged_delta_is_a_finding_until_merged(self) -> None:
        for closure in (CLOSURE, ""):
            text = self.delta_spec(closure)
            if not closure:
                text = text.replace("artifact: spec\n", "artifact: spec\ndelivery: closed\n")
            self.ws.write_living(living("Export"))
            self.ws.write_change(text)
            findings, _, _ = sdm.audit_specs(self.ws.specs)
            self.assertTrue(any("closed" in item and "not merged" in item for item in findings), findings)
            self.assertEqual(1, self.audit())
            self.ws.merge()
            self.assertEqual(([], 1, 1), sdm.audit_specs(self.ws.specs))

    def test_open_spec_with_unmerged_delta_is_normal(self) -> None:
        self.ws.write_change(self.delta_spec())
        self.assertEqual(0, self.audit())

    def test_audit_never_writes(self) -> None:
        self.ws.write_change(self.delta_spec(CLOSURE))
        before = {path: path.read_bytes() for path in self.ws.specs.rglob("*.md")}
        self.audit()
        self.assertEqual(before, {path: path.read_bytes() for path in self.ws.specs.rglob("*.md")})

    def test_closure_evidence_matches_the_tidy_inventory(self) -> None:
        from tools import project_docs_tidy_audit as tidy

        self.assertEqual(tidy.CLOSURE_ROW.pattern, sdm.CLOSURE_ROW.pattern)
        self.assertEqual(tidy.CLOSURE_ROW.flags, sdm.CLOSURE_ROW.flags)


class RepositoryContractTests(unittest.TestCase):
    """The format is wired into the template, closure, verification, and seeded capabilities."""

    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_seeded_living_specs_are_valid(self) -> None:
        seeded = sorted(CAPABILITIES.glob("*.md"))
        self.assertGreaterEqual(len(seeded), 1)
        for path in seeded:
            text = path.read_text(encoding="utf-8")
            self.assertEqual([], sdm.validate_capability_text(text), path.name)
            self.assertTrue(sdm.parse_capability(text).requirements, path.name)
            self.assertIn(f"# Capability: {path.stem}", text)
        self.assertEqual(0, sdm.main(["--validate", str(CAPABILITIES)]))

    def test_template_carries_delta_blocks_and_keeps_acceptance_criteria(self) -> None:
        template = self.read("templates/spec.md")
        order = [
            "## Acceptance Criteria",
            "## Capability Delta",
            "## ADDED Requirements",
            "## MODIFIED Requirements",
            "## REMOVED Requirements",
            "## Test Strategy",
        ]
        positions = [template.index(heading) for heading in order]
        self.assertEqual(sorted(positions), positions)
        for marker in ("- [ ] AC 1: Given", "### Requirement:", "#### Scenario:", "- **WHEN**", "- **THEN**", "SHALL"):
            self.assertIn(marker, template)

    def test_unfilled_template_is_refused_and_filled_none_is_a_no_op(self) -> None:
        template = self.read("templates/spec.md")
        with self.assertRaises(sdm.DeltaError):
            sdm.parse_change_spec(template)
        placeholder = next(line for line in template.splitlines() if line.startswith("- Capability:"))
        filled = template.replace(placeholder, "- Capability: none, because documentation only.")
        self.assertEqual([], sdm.parse_change_spec(filled))

    def test_closure_and_verification_point_to_the_merge_and_living_spec(self) -> None:
        guard = self.read("skills/references/closure-archive-guard.md")
        for marker in ("## Capability Delta Merge", "spec_delta_merge.py", "capability-spec-delta.md", "--check"):
            self.assertIn(marker, guard)
        self.assertIn("capability delta merge", self.read("skills/104-sg-end/SKILL.md"))
        self.assertIn("spec_delta_merge.py", self.read("skills/104-sg-end/references/closure-bookkeeping-playbook.md"))
        verify = self.read("skills/103-sg-verify/SKILL.md")
        self.assertIn("loads `references/living-spec-conformance.md`", verify)
        leaf = self.read("skills/103-sg-verify/references/living-spec-conformance.md")
        for marker in ("not only the delta", "Living Spec Fit", "spec_delta_merge.py", "untouched requirement"):
            self.assertIn(marker, leaf)
        self.assertNotIn("verification-", leaf)
        reference = self.read("skills/references/capability-spec-delta.md")
        for marker in ("## ADDED Requirements", "## MODIFIED Requirements", "## REMOVED Requirements", "**Reason**"):
            self.assertIn(marker, reference)

    def test_every_change_spec_since_the_format_declares_its_delta(self) -> None:
        specs = sorted((ROOT / "shipglows_data" / "workflow" / "specs").glob("*.md"))
        self.assertTrue(specs)
        for path in specs:
            self.assertEqual([], sdm.delta_declaration_errors(path.read_text(encoding="utf-8")), path.name)

    def test_readiness_runs_the_require_delta_gate(self) -> None:
        baseline = self.read("skills/101-sg-ready/references/readiness-baseline.md")
        for marker in ("spec_delta_merge.py", "--require-delta", "not ready"):
            self.assertIn(marker, baseline)
        self.assertIn("--require-delta", self.read("skills/references/capability-spec-delta.md"))

    def test_repository_specs_pass_the_audit(self) -> None:
        self.assertEqual([], sdm.audit_specs(ROOT / "shipglows_data" / "workflow" / "specs")[0])

    def test_maintenance_and_docs_run_the_audit(self) -> None:
        command = "spec_delta_merge.py\" --audit shipglows_data/workflow/specs"
        for relative in (
            "skills/002-sg-maintain/references/maintenance-playbooks.md",
            "skills/300-sg-docs/references/governance-playbooks.md",
            "skills/references/capability-spec-delta.md",
        ):
            self.assertIn(command, self.read(relative), relative)
        tidy = self.read("skills/300-sg-docs/references/governance-playbooks.md").split("## TIDY MODE", 1)[1]
        self.assertIn("not merged", tidy.split("## AUDIT MODE", 1)[0])


if __name__ == "__main__":
    unittest.main()
