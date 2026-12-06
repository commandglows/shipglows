#!/usr/bin/env python3
"""Contract checks for the 6-axis engineering rigor integration across probes, templates, and doctrine."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _read(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8")


class EngineeringRigorIntegrationContractTests(unittest.TestCase):
    def test_axis_1_templates_lookup_maps_root_budget_and_same_commit_memory(self) -> None:
        required_markers = {
            "templates/project_claude.md": (
                "Where Things Live",
                "Failure Log",
                "packages/contracts/",
                "<= 500 lines and <= 12,000 chars",
                "append-only",
                "SELECT *",
                "{ error: { code, message, details? } }",
            ),
            "templates/agent_entrypoint.md": (
                "Where Things Live",
                "Failure Log",
                "shipglows_data/",
            ),
            "templates/context.md": (
                "| You need | Look in |",
                "search across multiple files",
            ),
            "skills/references/project-governance-rules.md": (
                "<= 500",
                "12,000",
                "Root cleanliness",
                "Self-maintaining lookup maps",
            ),
            "skills/300-sg-docs/references/bootstrap-starter-templates.md": (
                "templates/agent_entrypoint.md",
                "templates/project_claude.md",
                "Failure Log",
            ),
            "skills/305-sg-init/references/bootstrap-entrypoint-and-dev-mode.md": (
                "templates/project_claude.md",
                "templates/agent_entrypoint.md",
                "Failure Log",
            ),
            "skills/references/zone-memory-and-impact-gate.md": (
                "Same-Commit Failure Capture",
                "## Failure Log",
                "in the same commit",
            ),
            "skills/references/post-chantier-zone-reflection.md": (
                "Reconcile and deduplicate",
                "## Failure Log",
            ),
            "skills/references/git-milestone-delivery-contract.md": (
                "## Failure Log",
                "milestone commit",
            ),
        }
        for rel_path, markers in required_markers.items():
            text = _read(rel_path)
            for marker in markers:
                with self.subTest(path=rel_path, marker=marker):
                    self.assertIn(marker, text)

    def test_axes_2_and_3_backend_hygiene_contracts_strictness_errors_and_logging(self) -> None:
        required_markers = {
            "templates/technical_guidelines.md": (
                "## Domain Vocabulary",
                "| Concept | Use | Never |",
                "## Backend, Data & Error Contracts",
                "EXPLAIN ANALYZE",
                "p95 <= 200 ms",
            ),
            "skills/references/implementation-excellence-preflight.md": (
                "contract-first order",
                "route -> service -> repo",
                "strictly append-only",
                "SELECT *",
                "EXPLAIN ANALYZE",
                "data-read performance pass",
                "log_and_swallow",
                "422",
                "5xx",
                "requestId",
                "Something went wrong",
                "sentence case",
                "noUncheckedIndexedAccess",
                "exactOptionalPropertyTypes",
                "verbatimModuleSyntax",
                "disabled_or_focused_tests",
                "Concept | Use | Never",
            ),
            "skills/references/clean-code-quality-contract.md": (
                "Concept | Use | Never",
                "`create`/`get`/`list`/`update`/`delete`",
                "log_and_swallow",
                "write-loose-then-patch",
                "@ts-expect-error",
                "disabled_or_focused_tests",
                "right behavioral reason",
            ),
            "skills/references/code-antipattern-audit-playbook.md": (
                "log_and_swallow",
                "unjustified_ts_expect_error",
                "explicit_any_annotation",
                "disabled_or_focused_tests",
                "remove-test-filter-or-justify",
            ),
            "skills/references/adversarial-code-review-playbook.md": (
                "disabled_or_focused_tests",
                "log_and_swallow",
                "remove-test-filter-or-justify",
                "SELECT *",
                "EXPLAIN ANALYZE",
            ),
            "skills/010-sg-technical/references/performance-audit-playbook.md": (
                "4.0 SQL / Relational & REST API Query Hygiene",
                "SELECT *",
                "EXPLAIN ANALYZE",
                "data-read performance pass",
                "p95 <= 200ms",
            ),
            "skills/references/sla-slo-sli-quality-gates.md": (
                "p95 <= 200 ms",
                "proposed internal SLO (hypothesis)",
                "data-read performance pass",
            ),
            "skills/references/interface-voice-and-care.md": (
                "Something went wrong",
                "Une erreur est survenue",
                "sentence case",
            ),
        }
        for rel_path, markers in required_markers.items():
            text = _read(rel_path)
            for marker in markers:
                with self.subTest(path=rel_path, marker=marker):
                    self.assertIn(marker, text)

    def test_axes_4_5_and_6_ask_first_deps_e2e_visual_qa_and_docs_map(self) -> None:
        required_markers = {
            "skills/references/question-contract.md": (
                "public API shape, DB schema, shared cross-surface contracts",
                "at the top of the summary",
            ),
            "skills/references/mutation-plan-approval.md": (
                "public API shape, DB schema, or shared cross-surface contract",
                "adjacent out-of-scope defects",
                "do not fix them unprompted",
            ),
            "skills/references/decision-quality-implementation-discipline.md": (
                "adjacent out-of-scope defects",
                "do not fix them unprompted",
                ">100k weekly downloads",
                "6 months",
                ">1 maintainer",
                "authentication, cryptography, networking, or file I/O",
            ),
            "skills/010-sg-technical/references/dependency-audit-playbook.md": (
                "New-Dependency Vetting Bar",
                ">100k weekly downloads",
                "<6 months",
                ">1 maintainer",
                "auth, cryptography, networking, or file I/O",
                "side effect",
            ),
            "skills/108-sg-browser/references/browser-proof-playbook.md": (
                "authoritative persistence",
                "force-quit mid-flow",
                "never work around a broken UI step",
                "extreme-condition triad",
                "200% zoom",
                "dark/light theme parity",
                "Test User",
                "safe-area/keyboard-inset collisions",
            ),
            "skills/102-sg-start/references/implementation-and-proof.md": (
                "out-of-scope adjacent defect",
                "## Failure Log",
                "data-read performance pass",
                "disabled_or_focused_tests",
                "log_and_swallow",
            ),
            "skills/103-sg-verify/references/verification-baseline.md": (
                "disabled_or_focused_tests",
                "without working around failed steps",
                "EXPLAIN ANALYZE",
            ),
            "skills/106-sg-fix/references/bug-fix-workflow.md": (
                "log_and_swallow",
                "disabled_or_focused_tests",
                "## Failure Log",
            ),
            "shipglows_data/technical/code-docs-map.md": (
                "templates/{project_claude,agent_entrypoint}.md",
                "tools/test_engineering_rigor_integration_contract.py",
            ),
        }
        for rel_path, markers in required_markers.items():
            text = _read(rel_path)
            for marker in markers:
                with self.subTest(path=rel_path, marker=marker):
                    self.assertIn(marker, text)


if __name__ == "__main__":
    unittest.main()
