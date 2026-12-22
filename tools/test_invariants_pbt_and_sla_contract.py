#!/usr/bin/env python3
"""Contract checks for executable invariants/PBT and SLA/SLO/SLI quality gates."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from tools.skill_activation_budget import audit_scenarios


ROOT = Path(__file__).resolve().parents[1]
INVARIANTS_REF = ROOT / "skills" / "references" / "executable-invariants-and-property-testing.md"
SLA_REF = ROOT / "skills" / "references" / "sla-slo-sli-quality-gates.md"
REGISTRY = ROOT / "skills" / "references" / "skill-invocation-registry.json"

INVARIANTS_SCENARIOS = (
    "LAW-WEAKENED-TO-PASS",
    "PBT-EXAMPLE-ONLY-BLINDNESS",
    "PBT-FLAKY-UNPINNED-SEED",
    "PROOF-BOUNDARY-OVERCLAIM",
    "PBT-UNAPPROVED-INSTALL",
    "PBT-PROPORTIONAL-SKIP",
    "PBT-VACUOUSLY-TRUE",
    "CONCURRENCY-LIVENESS-AND-LINEARIZABILITY",
)

SLA_SCENARIOS = (
    "SLA-MEAN-HIDES-TAIL",
    "SLA-INVENTED-CONTRACT",
    "SLA-SINGLE-NOISY-RUN",
    "SLA-SLO-WITHOUT-REMEDIATION",
    "SLA-AUTO-CI-VIOLATION",
)


class InvariantsPbtAndSlaContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.invariants = INVARIANTS_REF.read_text(encoding="utf-8")
        cls.sla = SLA_REF.read_text(encoding="utf-8")
        cls.registry = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_direct_leaf_references_chain_nothing_and_keep_inspiration_boundaries(self) -> None:
        for path, text in ((INVARIANTS_REF, self.invariants), (SLA_REF, self.sla)):
            self.assertIn("Direct leaf reference; it loads nothing else.", text, str(path))
            self.assertIn('metadata_schema_version: "1.0"', text, str(path))
            self.assertIn("status: active", text, str(path))
            self.assertIsNone(
                re.search(r"load\s+[`\"'$A-Za-z0-9_./-]+\.md", text, re.IGNORECASE),
                f"{path} must not contain a markdown load directive",
            )

        for marker in (
            "https://github.com/bendlang/bend",
            "https://fast-check.dev/",
            "Never install `fast-check`, `hypothesis`, `proptest`, `quickcheck`, or `glados` without",
            "Invariant & Property Gate:",
            "Round-trip / Invertibility",
            "Differential Oracle / Reference Model",
            "Stateful / Model-Based Commands",
            "Checked boundary:",
            "Unchecked boundary:",
            "Safety vs Liveness & Deadlock Freedom",
            "Linearizability",
            "Non-Vacuity Guard",
            "vacuously true",
            *INVARIANTS_SCENARIOS,
        ):
            self.assertIn(marker, self.invariants, marker)

        for marker in (
            "gates/perf.ts",
            "never fabricate legal/commercial SLAs",
            "proposed internal SLO (hypothesis)",
            "sla=undeclared",
            "median of at least 3 comparable runs",
            "Service-Level Quality Gate:",
            "p95",
            "p99",
            "workflow_dispatch",
            *SLA_SCENARIOS,
        ):
            self.assertIn(marker, self.sla, marker)

    def test_invariants_reference_is_wired_into_specs_dev_review_and_playbooks(self) -> None:
        consumers = (
            "skills/010-sg-technical/references/technical-audit-protocol.md",
            "skills/100-sg-spec/SKILL.md",
            "skills/100-sg-spec/references/spec-contract-authoring.md",
            "skills/101-sg-ready/references/readiness-risk-review.md",
            "skills/102-sg-start/references/implementation-and-proof.md",
            "skills/103-sg-verify/references/verification-baseline.md",
            "skills/103-sg-verify/references/verification-excellence.md",
            "skills/106-sg-fix/references/bug-fix-workflow.md",
            "skills/400-sg-audit/references/audit-consolidation-and-proof.md",
            "skills/references/adversarial-code-review-playbook.md",
            "skills/references/implementation-excellence-preflight.md",
            "skills/references/spec-driven-development-discipline.md",
            "skills/references/zombies-edge-case-heuristic.md",
            "shipglows_data/workflow/playbooks/technical-project-readiness-and-operations-playbook.md",
            "shipglows_data/workflow/checklists/technical-project-readiness-and-operations-checklist.md",
        )
        for rel_path in consumers:
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            self.assertIn("executable-invariants-and-property-testing.md", text, rel_path)

    def test_sla_reference_is_wired_into_bug_perf_prod_verify_and_playbooks(self) -> None:
        consumers = (
            "skills/002-sg-maintain/references/maintenance-playbooks.md",
            "skills/003-sg-bug/references/bug-state-routing.md",
            "skills/004-sg-deploy/references/release-confidence-workflow.md",
            "skills/004-sg-deploy/references/release-rollback-recovery.md",
            "skills/010-sg-technical/references/performance-audit-playbook.md",
            "skills/010-sg-technical/references/technical-audit-protocol.md",
            "skills/100-sg-spec/SKILL.md",
            "skills/100-sg-spec/references/spec-contract-authoring.md",
            "skills/101-sg-ready/references/readiness-risk-review.md",
            "skills/102-sg-start/references/implementation-and-proof.md",
            "skills/103-sg-verify/references/verification-baseline.md",
            "skills/103-sg-verify/references/verification-excellence.md",
            "skills/400-sg-audit/references/audit-consolidation-and-proof.md",
            "skills/405-sg-prod/references/prod-health-and-proof.md",
            "skills/references/adversarial-code-review-playbook.md",
            "skills/references/spec-driven-development-discipline.md",
            "shipglows_data/workflow/playbooks/maintenance-freshness-and-dependency-operations-playbook.md",
            "shipglows_data/workflow/checklists/maintenance-freshness-and-dependency-operations-checklist.md",
            "shipglows_data/workflow/playbooks/performance-project-readiness-and-monitoring-playbook.md",
            "shipglows_data/workflow/checklists/performance-project-readiness-and-monitoring-checklist.md",
            "shipglows_data/workflow/playbooks/production-health-and-operations-playbook.md",
            "shipglows_data/workflow/checklists/production-health-and-operations-checklist.md",
            "shipglows_data/workflow/playbooks/technical-project-readiness-and-operations-playbook.md",
            "shipglows_data/workflow/checklists/technical-project-readiness-and-operations-checklist.md",
        )
        for rel_path in consumers:
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            self.assertIn("sla-slo-sli-quality-gates.md", text, rel_path)

    def test_checklists_and_spec_template_keep_legacy_items_and_add_new_gates(self) -> None:
        perf_cl = (
            ROOT / "shipglows_data/workflow/checklists/performance-project-readiness-and-monitoring-checklist.md"
        ).read_text(encoding="utf-8")
        for item in (
            "performance-baseline",
            "performance-pinned-median-baseline",
            "performance-sli-slo-sla",
            "performance-tail-latency-and-load",
        ):
            self.assertIn(f"`{item}`", perf_cl)

        prod_cl = (
            ROOT / "shipglows_data/workflow/checklists/production-health-and-operations-checklist.md"
        ).read_text(encoding="utf-8")
        for item in ("production-alerts", "production-sli-slo-sla"):
            self.assertIn(f"`{item}`", prod_cl)

        tech_cl = (
            ROOT / "shipglows_data/workflow/checklists/technical-project-readiness-and-operations-checklist.md"
        ).read_text(encoding="utf-8")
        for item in (
            "technical-tests",
            "technical-executable-invariants",
            "technical-service-level-gates",
        ):
            self.assertIn(f"`{item}`", tech_cl)

        maint_cl = (
            ROOT / "shipglows_data/workflow/checklists/maintenance-freshness-and-dependency-operations-checklist.md"
        ).read_text(encoding="utf-8")
        for item in ("maintenance-performance", "maintenance-sli-slo-sla"):
            self.assertIn(f"`{item}`", maint_cl)

        spec_tmpl = (ROOT / "templates" / "spec.md").read_text(encoding="utf-8")
        for marker in (
            "Protected executable law & proof boundary:",
            "SLI / SLO / SLA:",
            "Property / Invariant:",
        ):
            self.assertIn(marker, spec_tmpl)

        bug_tmpl = (ROOT / "templates" / "bug_record.md").read_text(encoding="utf-8")
        for marker in (
            "Dev SLA target:",
            "Property/generative replay (if applicable):",
        ):
            self.assertIn(marker, bug_tmpl)

        verify_tmpl = (ROOT / "templates" / "verification_report.md").read_text(encoding="utf-8")
        for marker in (
            "| Invariant & Property Gate |",
            "| Service-Level Quality Gate |",
            "Proof boundary (checked vs unchecked):",
        ):
            self.assertIn(marker, verify_tmpl)

    def test_activation_registry_registers_conditional_gates_and_preserves_budgets(self) -> None:
        profiles = self.registry["activation_profiles"]["skills"]
        for skill_id in ("010-sg-technical", "103-sg-verify"):
            gates = profiles[skill_id]["gates"]
            self.assertEqual(
                gates["executable-invariants-and-property-testing"],
                ["skills/references/executable-invariants-and-property-testing.md"],
                skill_id,
            )
            self.assertEqual(
                gates["sla-slo-sli-quality-gates"],
                ["skills/references/sla-slo-sli-quality-gates.md"],
                skill_id,
            )
        self.assertEqual(5, len(profiles["405-sg-prod"]["gates"]))

        scenario_report = audit_scenarios(self.registry, ROOT)
        self.assertEqual("valid", scenario_report["status"], scenario_report)
        for name, item in scenario_report["scenarios"].items():
            self.assertEqual("valid", item["structural_status"], f"{name}: {item}")
            self.assertEqual("within_budget", item["budget_status"], f"{name}: {item}")


if __name__ == "__main__":
    unittest.main()
