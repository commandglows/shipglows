#!/usr/bin/env python3
"""Deterministic contract proof for the 010-sg-technical consolidation."""

from pathlib import Path
import json
import re
import unittest

from tools.test_support import optional_public_site


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "010-sg-technical" / "SKILL.md"
ROUTER = ROOT / "skills" / "010-sg-technical" / "references" / "technical-router.md"
TRANSFER = ROOT / "skills" / "010-sg-technical" / "references" / "technical-contract-migration-evidence.md"
PLAYBOOKS = {
    "audit": ROOT / "skills" / "010-sg-technical" / "references" / "technical-audit-playbook.md",
    "deps": ROOT / "skills" / "010-sg-technical" / "references" / "dependency-audit-playbook.md",
    "performance": ROOT / "skills" / "010-sg-technical" / "references" / "performance-audit-playbook.md",
    "migrate": ROOT / "skills" / "010-sg-technical" / "references" / "migration-playbook.md",
    "github": ROOT / "skills" / "010-sg-technical" / "references" / "github-hygiene-playbook.md",
}
AUDIT_BRANCHES = {
    "protocol": ROOT / "skills" / "010-sg-technical" / "references" / "technical-audit-protocol.md",
    "file": ROOT / "skills" / "010-sg-technical" / "references" / "technical-file-audit.md",
    "project": ROOT / "skills" / "010-sg-technical" / "references" / "technical-project-audit.md",
    "global": ROOT / "skills" / "010-sg-technical" / "references" / "technical-global-audit.md",
}
DEAD_CODE_CONTRACT = ROOT / "skills" / "references" / "dead-code-obsolescence-audit.md"
ANTIPATTERN_PLAYBOOK = ROOT / "skills" / "references" / "code-antipattern-audit-playbook.md"
PLAYBOOK_NAMES = {path.name for path in PLAYBOOKS.values()}
PREDECESSORS = (
    "401-sg-audit-code",
    "402-sg-deps",
    "403-sg-perf",
    "404-sg-migrate",
)
PUBLIC_SITE = optional_public_site(ROOT)
PUBLIC_DIR = PUBLIC_SITE / "src/content/skills" if PUBLIC_SITE else None
CODE_INDEX = ROOT / "skills" / "references" / "skill-code-index.md"
CATALOG = ROOT / "plugins" / "shipglows" / "assets" / "pack-catalog.json"
PACK_DOC = ROOT / "plugins" / "shipglows" / "skills" / "shipglows" / "references" / "pack-catalog.md"
SPECS_DIR = ROOT / "shipglows_data" / "workflow" / "specs"
MAX_ACTIVATION_LINES = 180

PREDECESSOR_PATTERN = re.compile(
    r"(?<![A-Za-z0-9-])(?:"
    r"(?:401-)?sg-audit-code|"
    r"(?:402-)?sg-deps|"
    r"(?:403-)?sg-perf|"
    r"(?:404-)?sg-migrate"
    r")(?![A-Za-z0-9-])"
)

# Exact, reviewed historical/factual lines are the only predecessor occurrences
# permitted in the active specs corpus. Any wording change or new occurrence must
# be reviewed and added explicitly instead of hiding a directory or whole spec.
SPEC_PREDECESSOR_LINE_ALLOWLIST = {
    # Closed pre-consolidation contract snapshot: these exact owner routes are
    # retained as the shipped 310 pressure-scenario record, not current guidance.
    "shipglows-gitignore-and-repo-hygiene-hard-gates-for-agents-and-audits.md": frozenset(
        {
            '- "At spec creation on 2026-06-18, the former 401-sg-audit-code workflow checked only `.env` presence in `.gitignore`, which was too narrow for generated local-tool outputs and tracked transient artifacts."',
            "La preuve locale capturée le 2026-06-18 confirmait le problème: la worktree contenait une modification de `.gitignore` et des suppressions de fichiers `site/.playwright-mcp/*.yml`, signe qu'un outillage local avait déjà produit des artefacts suivis ou mal nettoyés. En parallèle, l'ancien `401-sg-audit-code` ne vérifiait mécaniquement que `.env` dans `.gitignore`, ce qui était trop étroit.",
        }
    ),
    # Closed pre-consolidation specs keep exact source-era inventories,
    # measurements, acceptance criteria, and run-history provenance only.
    "compact-shipglows-skill-instructions-phase-2.md": frozenset(
        {
            '- "skills/sg-audit-code/SKILL.md"',
            '- "Remaining >500-line skills: sg-init 718 lines, sg-audit-code 653 lines, sg-audit-copywriting 641 lines, sg-help 545 lines, sg-repurpose 523 lines, sg-audit-seo 507 lines."',
            "- System effect: `sg-init`, `sg-help`, `sg-audit-code`, `sg-audit-copywriting`, `sg-audit-seo`, and `sg-repurpose` either fall below 500 lines or have documented exceptions with safe substitutions or follow-up scope.",
            "- `skills/sg-audit-code/SKILL.md`",
            "- `skills/sg-audit-code/SKILL.md`: security and architecture guardrails must remain explicit; detailed phase checklists can move to local references.",
            "- `sg-audit-code`, `sg-audit-copywriting`, and `sg-audit-seo` have similar audit skeletons but different domains. Do not over-generalize them into one shared audit mega-reference.",
            "- [x] Task 4: Compact `sg-audit-code` with audit references",
            "- File: `skills/sg-audit-code/SKILL.md`",
            "- Action: Keep source-de-chantier behavior, findings-first report mode, mode detection, fix/report contract, and security stop conditions local; move long phase checklists and detailed audit criteria into `skills/sg-audit-code/references/*.md`.",
            '- Validate with: `rg -n "Chantier Potential|Report Modes|GLOBAL MODE|FILE MODE|PROJECT MODE|security|findings" skills/sg-audit-code/SKILL.md`',
            "- [ ] CA 6: Given `sg-audit-code` can surface security and data risks, when compacted, then security, permission, architecture, reliability, and fix/report gates are still present locally or in explicitly loaded references.",
        }
    ),
    "installer-supply-chain-and-codebase-risk-reduction.md": frozenset(
        {
            '- "sg-audit-code 2026-04-28 found install.sh uses live remote install scripts/direct downloads and needs pinned, verified install steps and strict failure behavior."',
            '- "sg-audit-code 2026-04-28 found lib.sh is 5900+ lines and spans lifecycle, publishing, dashboard, inspector, secrets, and metadata behavior."',
            "- Master/local trackers: implementation may close the audit rows created by `sg-audit-code`, but this spec itself does not edit trackers.",
            "| 2026-04-28 20:30:00 UTC | sg-spec | GPT-5 Codex | Created spec from sg-audit-code chantier potential for installer, dependency, test, and architecture risk reduction | draft saved | /sg-ready Installer supply-chain hardening and ShipGlows codebase risk reduction |",
        }
    ),
    "public-skill-categories.md": frozenset(
        {
            '- "sg-perf advisory 2026-04-27: recategorization has no material performance impact because Astro pages remain static and unhydrated."',
            "| `Audit & Improve` | Inspecter la qualite, trouver les risques, verifier ou ameliorer un systeme existant. | `sg-audit`, `sg-audit-a11y`, `sg-audit-code`, `sg-audit-components`, `sg-audit-copy`, `sg-audit-copywriting`, `sg-audit-design`, `sg-audit-design-tokens`, `sg-audit-gtm`, `sg-audit-seo`, `sg-audit-translate`, `sg-deps`, `sg-perf`, `sg-verify` |",
            "| `Operate & Ship` | Garder le projet exploitable, documente, verifie, deploye et pret a etre livre. | `sg-check`, `sg-changelog`, `sg-docs`, `sg-end`, `sg-migrate`, `sg-prod`, `sg-ship`, `sg-status`, `sg-tasks` |",
            "| 2026-04-27 20:31:18 UTC | sg-perf | GPT-5 Codex | Audited performance impact of public skill category recategorization on Astro catalog pages | advisory | /sg-spec Public skill categories |",
        }
    ),
    "skill-description-budget-compliance.md": frozenset(
        {
            "- File: `skills/continue/SKILL.md`, `skills/sg-audit-components/SKILL.md`, `skills/sg-audit/SKILL.md`, `skills/sg-audit-code/SKILL.md`, `skills/sg-design-playground/SKILL.md`, `skills/sg-auth-debug/SKILL.md`, `skills/sg-ready/SKILL.md`, `skills/sg-audit-design-tokens/SKILL.md`, `skills/sg-resume/SKILL.md`, `skills/sg-docs/SKILL.md`, `skills/sg-spec/SKILL.md`, `skills/sg-audit-copywriting/SKILL.md`, `skills/sg-audit-design/SKILL.md`, `skills/sg-test/SKILL.md`, `skills/sg-audit-a11y/SKILL.md`, `skills/sg-context/SKILL.md`, `skills/sg-repurpose/SKILL.md`, `skills/sg-redact/SKILL.md`, `skills/sg-skills-refresh/SKILL.md`, `skills/sg-veille/SKILL.md`, `skills/sg-verify/SKILL.md`, `skills/sg-model/SKILL.md`",
            "- File: `skills/sg-audit-design/SKILL.md`, `skills/sg-audit-code/SKILL.md`, `skills/sg-docs/SKILL.md`, `skills/sg-audit-copywriting/SKILL.md`, `skills/sg-init/SKILL.md`",
        }
    ),
    "specs-as-chantier-registry.md": frozenset(
        {
            "- Initial observed inventory on 2026-04-27: `skills/name/SKILL.md`, `skills/sg-audit-a11y/SKILL.md`, `skills/sg-audit-code/SKILL.md`, `skills/sg-audit-components/SKILL.md`, `skills/sg-audit-copy/SKILL.md`, `skills/sg-audit-copywriting/SKILL.md`, `skills/sg-audit-design-tokens/SKILL.md`, `skills/sg-audit-design/SKILL.md`, `skills/sg-audit-gtm/SKILL.md`, `skills/sg-audit-seo/SKILL.md`, `skills/sg-audit-translate/SKILL.md`, `skills/sg-audit/SKILL.md`, `skills/sg-auth-debug/SKILL.md`, `skills/sg-backlog/SKILL.md`, `skills/sg-changelog/SKILL.md`, `skills/sg-check/SKILL.md`, `skills/sg-context/SKILL.md`, `skills/sg-deps/SKILL.md`, `skills/sg-design-playground/SKILL.md`, `skills/sg-docs/SKILL.md`, `skills/sg-end/SKILL.md`, `skills/sg-enrich/SKILL.md`, `skills/sg-explore/SKILL.md`, `skills/sg-fix/SKILL.md`, `skills/sg-help/SKILL.md`, `skills/sg-init/SKILL.md`, `skills/sg-market-study/SKILL.md`, `skills/sg-migrate/SKILL.md`, `skills/sg-model/SKILL.md`, `skills/sg-perf/SKILL.md`, `skills/sg-priorities/SKILL.md`, `skills/sg-prod/SKILL.md`, `skills/sg-ready/SKILL.md`, `skills/sg-redact/SKILL.md`, `skills/sg-repurpose/SKILL.md`, `skills/sg-research/SKILL.md`, `skills/sg-resume/SKILL.md`, `skills/sg-review/SKILL.md`, `skills/sg-scaffold/SKILL.md`, `skills/sg-ship/SKILL.md`, `skills/sg-skills-refresh/SKILL.md`, `skills/sg-spec/SKILL.md`, `skills/sg-start/SKILL.md`, `skills/sg-status/SKILL.md`, `skills/sg-tasks/SKILL.md`, `skills/sg-test/SKILL.md`, `skills/sg-veille/SKILL.md`, `skills/sg-verify/SKILL.md`.",
        }
    ),
}

MIGRATED_ACTIVE_SPEC_PROOF = {
    "agent-clarity-hardening-phase-2.md": (
        "$010-sg-technical audit <target>",
        "$010-sg-technical performance <target>",
    ),
    "audit-skill-domain-mode-taxonomy-migration.md": (
        "$010-sg-technical audit <target>",
        "skills/010-sg-technical/references/technical-audit-playbook.md",
    ),
    "shipglows-gitignore-and-repo-hygiene-hard-gates-for-agents-and-audits.md": (
        "$010-sg-technical audit <target>",
        "skills/010-sg-technical/references/technical-audit-playbook.md",
    ),
    "openpostern-security-signal-routing-for-shipglows-skills.md": (
        "$010-sg-technical deps <project>",
        "$010-sg-technical audit <target>",
        "skills/010-sg-technical/references/dependency-audit-playbook.md",
        "skills/010-sg-technical/references/technical-audit-playbook.md",
    ),
    "retire-central-shipglows-data-repository.md": (
        "skills/010-sg-technical/references/dependency-audit-playbook.md",
        "skills/010-sg-technical/references/performance-audit-playbook.md",
        "skills/010-sg-technical/references/technical-audit-playbook.md",
    ),
}


class TechnicalContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.router = ROUTER.read_text(encoding="utf-8")
        cls.transfer = TRANSFER.read_text(encoding="utf-8")
        cls.playbooks = {mode: path.read_text(encoding="utf-8") for mode, path in PLAYBOOKS.items()}
        cls.code_index = CODE_INDEX.read_text(encoding="utf-8")
        cls.pack_doc = PACK_DOC.read_text(encoding="utf-8")
        cls.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    def test_tech_dispatch_01_exact_compact_grammar(self) -> None:
        self.assertLessEqual(len(self.skill.splitlines()), MAX_ACTIVATION_LINES)
        self.assertIn(
            'argument-hint: "<audit|architecture|deps|performance|migrate|github|sync|access|parity|help> [target]"',
            self.skill,
        )
        for grammar in (
            "`audit [<file|directory|diff|PR|project|global>]`",
            "`architecture [<project|surface|component>]`",
            "`deps [global]`",
            "`performance [<file|project|global>]`",
            "`migrate [package@version]`",
            "`github [audit|reconcile|clean|branches|dependabot|fix] [current repo|workspace]`",
            "`sync [target]`",
            "`access [target]`",
            "`parity [target]`",
            "`help`",
        ):
            self.assertIn(grammar, self.skill)
        for safe_input in ("Bare input", "unknown modes", "materially ambiguous intent", "Never infer from a previous task"):
            self.assertIn(safe_input, self.skill)

    def test_github_hygiene_unifies_pr_branch_and_worktree_lifecycle(self) -> None:
        github = self.playbooks["github"]
        for phrase in (
            "`git` alias",
            "`git worktree list --porcelain`",
            "worktree -> branch -> pull request",
            "`merge-ready`",
            "`reconcile`",
            "`clean`",
            "terminal cleanup disposition",
            "canonical integration branch",
            "standing Git/GitHub stewardship authority",
            "Never request Git validation",
        ):
            self.assertIn(phrase, github)

    def test_github_cleanup_is_always_classified_and_proportional(self) -> None:
        github = " ".join(self.playbooks["github"].split())
        for phrase in (
            "automatically remove",
            "one small, exact, clean, proven-integrated task-owned set",
            "present one exact evidence-backed proposal",
            "A proposed cleanup may be refused",
            "`retained-explicit` with a reason and review date",
            "nothing remains silently pending",
            "GIT-CLEAN-SIMPLE-AUTOMATIC",
            "GIT-CLEAN-COMPLEX-PROPOSED",
        ):
            self.assertIn(phrase, github)

    def test_tech_lazy_02_one_playbook_per_mode(self) -> None:
        expected = {
            "audit": "technical-audit-playbook.md",
            "deps": "dependency-audit-playbook.md",
            "performance": "performance-audit-playbook.md",
            "migrate": "migration-playbook.md",
            "github": "github-hygiene-playbook.md",
        }
        for mode, name in expected.items():
            if mode == "audit":
                continue
            line = next(line for line in self.skill.splitlines() if line.startswith(f"- `{mode} "))
            selected = set(re.findall(r"[a-z-]+-playbook\.md", line))
            self.assertEqual(selected, {name}, mode)
            self.assertTrue(PLAYBOOKS[mode].is_file())
        self.assertIn("technical-audit-protocol.md", self.skill)
        for branch in AUDIT_BRANCHES.values():
            self.assertTrue(branch.is_file(), branch)
        self.assertIn("load no substantive playbook", self.skill)
        self.assertIn("exactly one playbook", self.router)
        self.assertIn("missing selected playbook is a visible blocked result", self.skill)

    def test_dead_code_audit_uses_context_and_separate_application_graph(self) -> None:
        contract = DEAD_CODE_CONTRACT.read_text(encoding="utf-8")
        project = AUDIT_BRANCHES["project"].read_text(encoding="utf-8")
        protocol = AUDIT_BRANCHES["protocol"].read_text(encoding="utf-8")
        registry = json.loads(
            (ROOT / "skills" / "references" / "skill-invocation-registry.json").read_text(encoding="utf-8")
        )

        self.assertIn("dead-code-obsolescence-audit.md", self.skill)
        self.assertIn("every declared source root and supported entrypoint class", project)
        self.assertIn("separately derived application reachability graph", protocol)
        for phrase in (
            "shipglows_data/technical/context.md",
            "shipglows_data/technical/context-function-tree.md",
            "shipglows_data/technical/code-docs-map.md",
            "application reachability graph",
            "independent from ShipGlows' `skill-invocation-registry.json`",
            "confirmed unused",
            "confirmed obsolete",
            "retained intentionally",
            "complete for declared scope",
            "partial",
            "not proven",
            "A clean lint, successful build, passing tests, graph generation, sampled review",
        ):
            self.assertIn(phrase, contract)

        gate = registry["activation_profiles"]["skills"]["010-sg-technical"]["gates"]
        self.assertEqual(
            gate["dead-code-obsolescence"],
            ["skills/references/dead-code-obsolescence-audit.md"],
        )

    def test_code_antipattern_audit_playbook_contract(self) -> None:
        self.assertTrue(ANTIPATTERN_PLAYBOOK.is_file())
        playbook = ANTIPATTERN_PLAYBOOK.read_text(encoding="utf-8")
        protocol = AUDIT_BRANCHES["protocol"].read_text(encoding="utf-8")
        project = AUDIT_BRANCHES["project"].read_text(encoding="utf-8")
        file_audit = AUDIT_BRANCHES["file"].read_text(encoding="utf-8")
        audit_routing = (
            ROOT / "skills" / "400-sg-audit" / "references" / "audit-scope-and-routing.md"
        ).read_text(encoding="utf-8")
        registry = json.loads(
            (ROOT / "skills" / "references" / "skill-invocation-registry.json").read_text(encoding="utf-8")
        )

        for phrase in (
            "CRAP(m) = comp(m)² × (1 − cov(m)/100)³ + comp(m)",
            "untested-complexity proxy",
            "not measured",
            "`nesting`",
            "`lines`",
            "`bumps`",
            "`bool_ops`",
            "`stubs`",
            "`panics`",
            "Never collapse heterogeneous signals into a single composite health score",
            "baseline/delta regression gating",
            "same-logic",
            "parameterisable",
            "shared-shape-only",
            "structural-obligation",
            "Divergence risk",
            "`flatten-nesting`",
            "`split-function`",
            "`extract-condition`",
            "`remove-stub`",
            "`handle-error`",
            "`add-tests`",
            "`merge-duplicate`",
            "`parameterize-duplicate`",
            "Hotspots",
            "churn",
            "`cosmetic_tests`",
            "`silent_fallbacks`",
            "`premature_abstractions`",
            "`unsafe_type_bypasses`",
            "`module_mocking`",
            "`quadratic_accumulators`",
            "tools/code_antipattern_probe.py",
            "`strengthen-test`",
            "`surface-failure`",
            "`inline-abstraction`",
            "`justify-or-parse`",
            "`use-dependency-seam`",
            "`mutate-local-accumulator`",
            "never install missing scanners",
            "Anti-Pattern & Risk Gate",
        ):
            self.assertIn(phrase, playbook, phrase)

        self.assertIn("code-antipattern-audit-playbook.md", self.skill)
        for branch_text in (protocol, project, file_audit):
            self.assertIn("skills/references/code-antipattern-audit-playbook.md", branch_text)
            self.assertIn("tools/code_antipattern_probe.py", branch_text)
            self.assertIn("Anti-Pattern & Risk Gate", branch_text)
            for sig in ("unsafe_type_bypasses", "module_mocking", "quadratic_accumulators"):
                self.assertIn(sig, branch_text)
        self.assertIn("anti-patterns/change-risk/duplication", audit_routing)

        wired_surfaces = {
            "skills/references/clean-code-quality-contract.md": ("tools/code_antipattern_probe.py", "quadratic accumulator", "type-safety bypasses", "whole-module mocking"),
            "skills/references/implementation-excellence-preflight.md": ("tools/code_antipattern_probe.py diff", "unjustified type bypasses", "quadratic accumulator"),
            "skills/002-sg-maintain/references/maintenance-playbooks.md": ("tools/code_antipattern_probe.py scan", "skills/references/code-antipattern-audit-playbook.md", "Anti-Pattern & Risk Gate"),
            "skills/102-sg-start/references/implementation-and-proof.md": ("tools/code_antipattern_probe.py diff", "unjustified type bypasses", "quadratic accumulators"),
            "skills/103-sg-verify/references/verification-excellence.md": ("code-antipattern-audit", "tools/code_antipattern_probe.py", "unsafe_type_bypasses", "module_mocking", "quadratic_accumulators"),
            "skills/105-sg-check/references/check-execution-playbook.md": ("tools/code_antipattern_probe.py diff", "skills/references/code-antipattern-audit-playbook.md"),
            "skills/106-sg-fix/references/bug-fix-workflow.md": ("tools/code_antipattern_probe.py diff", "unjustified type bypasses", "quadratic accumulators"),
            "skills/400-sg-audit/references/audit-consolidation-and-proof.md": ("Anti-Pattern & Risk Gate", "unsafe_type_bypasses", "module_mocking", "quadratic_accumulators"),
            "skills/010-sg-technical/references/technical-global-audit.md": ("Anti-Pattern & Risk Gate", "churn × complexity hotspots"),
            "skills/010-sg-technical/references/performance-audit-playbook.md": ("quadratic_accumulators", "tools/code_antipattern_probe.py"),
        }
        for rel_path, markers in wired_surfaces.items():
            surface_text = (ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, surface_text, f"{rel_path}: missing {marker}")

        gates = registry["activation_profiles"]["skills"]["010-sg-technical"]["gates"]
        self.assertEqual(
            gates["code-antipattern-audit"],
            ["skills/references/code-antipattern-audit-playbook.md"],
        )
        verify_gates = registry["activation_profiles"]["skills"]["103-sg-verify"]["gates"]
        self.assertEqual(
            verify_gates["code-antipattern-audit"],
            ["skills/references/code-antipattern-audit-playbook.md"],
        )

    def test_adversarial_code_review_playbook_and_end_of_batch_wiring(self) -> None:
        playbook_path = ROOT / "skills" / "references" / "adversarial-code-review-playbook.md"
        self.assertTrue(playbook_path.is_file())
        playbook = playbook_path.read_text(encoding="utf-8")
        for marker in (
            "Adversarial Review Gate",
            "tools/code_antipattern_probe.py diff",
            "--head",
            "P0 Blocker",
            "pass_with_risks",
            "changes_requested",
            "read-only by default",
            "Logic, state & edge cases (ZOMBIES)",
            "Security, trust & data boundaries",
            "Silent failures & type/contract lies",
            "False-confidence tests",
            "Performance & scaling traps",
            "Scope, cohesion & docs/governance drift",
            "Dismissed / Considered & Rejected",
            "Dismissed: none",
            "Alertes examinées et écartées",
            "dismissed=",
            "impact=",
            "skills/references/zone-memory-and-impact-gate.md",
            "tools/zone_memory.py",
            "liveness",
            "deadlock freedom",
            "linearizability",
            "vacuously true",
            "user-journey sabotage attack",
            "visibly broken or self-sabotaging user journey",
            "unexercised real user gesture",
            "User-mode output",
            "5–10 lines max",
            "non-developer founder",
            "no code blocks",
            "machine gate strings",
        ):
            self.assertIn(marker, playbook, marker)

        registry = json.loads(
            (ROOT / "skills" / "references" / "skill-invocation-registry.json").read_text(encoding="utf-8")
        )
        for skill_id in ("010-sg-technical", "103-sg-verify"):
            self.assertEqual(
                registry["activation_profiles"]["skills"][skill_id]["gates"]["adversarial-code-review"],
                ["skills/references/adversarial-code-review-playbook.md"],
                skill_id,
            )

        wiring_markers = {
            "skills/sg-engineering/SKILL.md": ("`review`", "shipglows review", "adversarial-code-review-playbook.md"),
            "skills/references/expert-mode-aliases.md": ("| `review`, `revue` | `sg-engineering` | `review` | `010-sg-technical` |", "adversarial-code-review-playbook.md"),
            "skills/references/entrypoint-routing.md": ("sg-engineering review", "adversarial-code-review-playbook.md", "tools/code_antipattern_probe.py diff"),
            "skills/references/implementation-excellence-preflight.md": ("adversarial-code-review-playbook.md", "--head <ref>", "P0 Blocker"),
            "skills/001-sg-build/references/build-delivery-route.md": ("adversarial-code-review-playbook.md", "--head <ref>", "P0 Blocker"),
            "skills/102-sg-start/references/implementation-and-proof.md": ("adversarial-code-review-playbook.md", "--head <ref>"),
            "skills/103-sg-verify/references/verification-excellence.md": ("adversarial-code-review", "adversarial-code-review-playbook.md", "--head <ref>"),
            "skills/106-sg-fix/references/bug-fix-workflow.md": ("adversarial-code-review-playbook.md", "--head <ref>"),
            "skills/010-sg-technical/references/technical-file-audit.md": ("adversarial-code-review-playbook.md", "Adversarial Review Gate", "--head <ref>", "zone-memory-and-impact-gate.md", "tools/zone_memory.py", "Dismissed / Écarté"),
            "skills/010-sg-technical/references/technical-audit-protocol.md": ("adversarial-code-review-playbook.md", "Adversarial Review Gate", "zone-memory-and-impact-gate.md", "tools/zone_memory.py", "Dismissed / Écarté"),
        }
        for rel_path, markers in wiring_markers.items():
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, text, f"{rel_path}: missing {marker}")

    def test_precommit_adversarial_review_default_wiring(self) -> None:
        precommit_markers = {
            "skills/references/adversarial-code-review-playbook.md": (
                "by default before commit",
                "--base HEAD",
                "IEP-MICRO-EDIT",
                "explicit operator bypass",
                "005-sg-ship",
                "709-sg-auto",
                "git-milestone-delivery-contract.md",
            ),
            "skills/references/git-milestone-delivery-contract.md": (
                "adversarial-code-review-playbook.md",
                "--base HEAD",
                "IEP-MICRO-EDIT",
                "P0 Blocker",
                "GMD-PRECOMMIT-ADVERSARIAL",
                "explicitly bypassed",
            ),
            "skills/005-sg-ship/references/ship-execution-playbook.md": (
                "adversarial-code-review-playbook.md",
                "--base HEAD",
                "IEP-MICRO-EDIT",
                "skip-check",
                "P0 Blocker",
                "operator bypass",
            ),
            "skills/709-sg-auto/references/auto-improvement-loop.md": (
                "adversarial-code-review-playbook.md",
                "--base HEAD",
                "IEP-MICRO-EDIT",
                "P0 Blocker",
                "AUTO-PRECOMMIT-ADVERSARIAL",
            ),
            "skills/references/implementation-excellence-preflight.md": (
                "before committing or claiming completion",
                "--base HEAD",
                "explicitly bypassed",
            ),
            "skills/001-sg-build/references/build-delivery-route.md": (
                "before committing substantive code changes",
                "--base HEAD",
                "explicitly bypassed",
            ),
            "skills/102-sg-start/references/implementation-and-proof.md": (
                "before committing the milestone or marking the slice ready for verification",
                "--base HEAD",
                "explicitly bypassed",
            ),
            "skills/106-sg-fix/references/bug-fix-workflow.md": (
                "before committing",
                "--base HEAD",
                "explicitly bypassed",
                "P0 Blocker",
                "IEP-MICRO-EDIT",
            ),
        }
        for rel_path, markers in precommit_markers.items():
            text = (ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, text, f"{rel_path}: missing {marker}")

        registry = json.loads(
            (ROOT / "skills" / "references" / "skill-invocation-registry.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            registry["activation_profiles"]["skills"]["709-sg-auto"]["gates"]["adversarial-code-review"],
            ["skills/references/adversarial-code-review-playbook.md"],
        )

    def test_tech_transfer_05_source_markers_and_depth(self) -> None:
        rows = {
            "401-sg-audit-code": ("audit", "technical-audit-playbook.md"),
            "402-sg-deps": ("deps", "dependency-audit-playbook.md"),
            "403-sg-perf": ("performance", "performance-audit-playbook.md"),
            "404-sg-migrate": ("migrate", "migration-playbook.md"),
        }
        for source, (mode, playbook) in rows.items():
            self.assertRegex(
                self.transfer,
                rf"\| `{source}` \| `{mode}` \| `references/{re.escape(playbook)}` \|",
            )
        markers = {
            "audit": ("workflow integrity", "trust boundaries", "Business metadata", "traffic-first"),
            "deps": ("VULNERABILITY SCAN", "Supply chain checks", "LICENSE COMPLIANCE", "partial proof"),
            "performance": ("PHASE 1: FLUTTER APPLICATION", "Core Web Vitals readiness", "PHASE 4: DATA AND CONVEX BACKEND", "unmeasured optimization guess"),
            "migrate": ("Migration Matrix", "distinct apply approval", "Never auto-stash", "incompatible peer/dependent package"),
        }
        audit_text = "\n".join(path.read_text(encoding="utf-8") for path in AUDIT_BRANCHES.values())
        for mode, phrases in markers.items():
            for phrase in phrases:
                self.assertIn(phrase, audit_text if mode == "audit" else self.playbooks[mode], f"{mode}: {phrase}")

    def test_tech_performance_06_perceived_latency_requires_atomic_transition_proof(self) -> None:
        performance = " ".join(self.playbooks["performance"].split())
        for phrase in (
            "PERCEIVED LATENCY AND ATOMIC TRANSITIONS",
            "first stable paint",
            "transition never substitutes for atomic visual commit.",
            "mount it behind the stable state",
            "continuous output cannot hide the live state indefinitely",
            "never trade isolation for perceived speed",
            "never allocate a second privileged session",
            "PERF-PERCEIVED-ATOMIC-TRANSITION",
            "green unit tests alone cannot prove the absence of flashes or partial frames",
        ):
            self.assertIn(phrase, performance)

    def test_tech_github_09_queue_safety_transfers_from_310(self) -> None:
        github = self.playbooks["github"]
        for phrase in (
            "exactly one final disposition",
            "terminal disposition ledger",
            "item-scoped blocker",
            "continue independent eligible pull requests",
            "Only queue-wide blockers stop the full queue:",
            "until no actionable pull request remains",
            "DEPENDABOT-MIXED-QUEUE-CONTINUES",
            "Never auto-merge major dependency bumps.",
            "Never resolve merge conflicts silently.",
        ):
            self.assertIn(phrase, github)
        for owner in ("010-sg-technical deps", "010-sg-technical migrate", "github:gh-fix-ci"):
            self.assertIn(owner, github)
        for blocker in (
            "GitHub authentication",
            "repository access",
            "authority for a non-Git external mutation",
            "reliable refreshed queue truth",
        ):
            self.assertIn(blocker, github)
        for refreshed_state in ("open PR", "check", "base state"):
            self.assertIn(refreshed_state, github)
        self.assertIn("before selecting the next action", github)

    def test_tech_boundary_03_adjacent_owners_stay_independent(self) -> None:
        boundaries = {
            "400-sg-audit": "broad cross-domain audit",
            "105-sg-check": "proportional typecheck",
            "405-sg-prod": "hosted/live deployment",
            "406-sg-seo": "SEO ranking",
            "407-sg-translate": "i18n keys, locale files, fallbacks, and missing strings",
        }
        for owner, purpose in boundaries.items():
            self.assertIn(owner, self.skill)
            self.assertIn(purpose, self.skill)
            self.assertTrue((ROOT / "skills" / owner / "SKILL.md").is_file())
        self.assertIn("translation quality to `sg-content`", self.skill)
        self.assertIn("single public owner", self.skill)
        self.assertIn("sequence the required internal engines", self.skill)
        for engine in ("600-sg-local-cloud-sync", "601-sg-product-entitlements", "602-sg-platform-parity"):
            self.assertIn(engine, self.skill)

    def test_tech_safety_04_security_and_mutation_stops(self) -> None:
        for phrase in (
            "read-only by default",
            "Findings never grant fix authority",
            "category-level approval",
            "never installs audit tooling",
            "distinct apply approval",
            "Never auto-stash",
            "recoverable rollback path",
            "untrusted evidence",
            "Static or partial evidence never proves code safe",
            "registry credentials",
            "raw private logs",
        ):
            self.assertIn(phrase, self.skill)
        for phrase in ("no audit-tool install without authority", "partial scans never become security sign-off"):
            self.assertIn(phrase, self.transfer)

    def test_tech_safety_04_playbooks_follow_dispatcher_authority(self) -> None:
        audit = "\n".join(path.read_text(encoding="utf-8") for path in AUDIT_BRANCHES.values())
        migration = self.playbooks["migrate"]
        for unsafe_instruction in ("Fix it directly in the code", "Fix all issues in code"):
            self.assertNotIn(unsafe_instruction, audit)
        self.assertIn("exact fix scope is authorized", audit)
        self.assertIn("findings and the proposed remediation only", audit)
        self.assertNotIn("pip install pip-audit", self.playbooks["deps"])
        self.assertIn("report partial proof", self.playbooks["deps"])
        self.assertIn("For authorized fixes, use this priority", self.playbooks["performance"])
        self.assertNotIn("Use Context7 as primary source", migration)
        self.assertIn("discovery and corroboration only", migration)
        self.assertIn("explicitly approved apply phase", migration)

    def test_tech_public_08_single_public_page_and_related_routes(self) -> None:
        if PUBLIC_DIR is None:
            self.skipTest("optional shipglows-site checkout is not available")
        self.assertTrue((PUBLIC_DIR / "sg-technical.md").is_file())
        public = (PUBLIC_DIR / "sg-technical.md").read_text(encoding="utf-8")
        for mode in ("audit", "deps", "performance", "migrate", "github"):
            self.assertIn(f"/010-sg-technical {mode}", public)
        for retired in ("sg-audit-code.md", "sg-deps.md", "sg-perf.md", "sg-migrate.md"):
            self.assertFalse((PUBLIC_DIR / retired).exists(), retired)
        for related in ("sg-audit.md", "sg-check.md", "sg-maintain.md", "sg-github-hygiene.md", "sg-prod.md", "sg-seo.md"):
            self.assertIn("sg-technical", (PUBLIC_DIR / related).read_text(encoding="utf-8"), related)

    def test_tech_mechanical_07_code_index_and_catalog(self) -> None:
        self.assertIn("| `010` | `sg-technical` | `010-sg-technical` | Audit/technical/source |", self.code_index)
        for predecessor in PREDECESSORS:
            self.assertNotIn(f"| `{predecessor.split('-', 1)[0]}` |", self.code_index)
        quality = next(pack for pack in self.catalog["packs"] if pack["id"] == "shipglows-quality")
        self.assertEqual(quality["skills"], ["400-sg-audit", "010-sg-technical", "407-sg-translate"])
        self.assertIn("010-sg-technical", self.pack_doc)
        for predecessor in PREDECESSORS:
            self.assertNotIn(predecessor, self.pack_doc)

    def test_tech_active_06_no_predecessor_identity_on_active_surfaces(self) -> None:
        files = [
            ROOT / "cli" / "lib.sh",
            *sorted((ROOT / "cli" / "lib").glob("*.sh")),
            ROOT / "skills" / "002-sg-maintain" / "SKILL.md",
            ROOT / "skills" / "103-sg-verify" / "references" / "verification-gates.md",
            ROOT / "skills" / "105-sg-check" / "SKILL.md",
            ROOT / "skills" / "302-sg-help" / "references" / "help-catalog.md",
            ROOT / "skills" / "010-sg-technical" / "references" / "github-hygiene-playbook.md",
            ROOT / "skills" / "400-sg-audit" / "SKILL.md",
            ROOT / "skills" / "400-sg-audit" / "references" / "audit-master-workflow.md",
            ROOT / "shipglows_data" / "technical" / "operator-guides" / "skill-launch-cheatsheet.md",
            ROOT / "shipglows_data" / "technical" / "skill-runtime-and-lifecycle.md",
        ]
        if PUBLIC_DIR is not None:
            files.extend(path for path in PUBLIC_DIR.glob("*.md"))
        for path in files:
            text = path.read_text(encoding="utf-8")
            for predecessor in PREDECESSORS:
                self.assertNotIn(predecessor, text, f"{path}: {predecessor}")
            for public_name in ("sg-audit-code", "sg-deps", "sg-perf", "sg-migrate"):
                self.assertNotIn(public_name, text, f"{path}: {public_name}")

    def test_tech_active_06_specs_reject_unallowlisted_predecessor_instructions(self) -> None:
        spec_paths = tuple(sorted(SPECS_DIR.glob("*.md"), key=lambda path: path.name))
        self.assertTrue(spec_paths, SPECS_DIR)

        allowed_lines_seen = set()
        violations = []
        for path in spec_paths:
            allowed = SPEC_PREDECESSOR_LINE_ALLOWLIST.get(path.name, frozenset())
            for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if not PREDECESSOR_PATTERN.search(line):
                    continue
                normalized = line.strip()
                if normalized in allowed:
                    allowed_lines_seen.add((path.name, normalized))
                else:
                    violations.append(f"{path.relative_to(ROOT)}:{line_number}: {normalized}")

        # Delivered specs may be tidied away: only allowlisted specs still present must match.
        expected_allowlist = {
            (filename, line)
            for filename, lines in SPEC_PREDECESSOR_LINE_ALLOWLIST.items()
            if (SPECS_DIR / filename).is_file()
            for line in lines
        }
        self.assertEqual(allowed_lines_seen, expected_allowlist, "stale or unreviewed spec predecessor allowlist")
        self.assertEqual(violations, [], "active predecessor instruction(s) found:\n" + "\n".join(violations))

    def test_tech_active_06_pattern_covers_numbered_and_unprefixed_variants(self) -> None:
        for predecessor in PREDECESSORS:
            public_name = predecessor.split("-", 1)[1]
            for variant in (
                predecessor,
                f"/{predecessor}",
                f"skills/{predecessor}/SKILL.md",
                f"${predecessor} global",
                public_name,
                f"/{public_name}",
                f"skills/{public_name}/SKILL.md",
                f"${public_name} global",
            ):
                with self.subTest(variant=variant):
                    self.assertIsNotNone(PREDECESSOR_PATTERN.search(variant))
        for current_name in ("010-sg-technical", "/010-sg-technical deps", "skills/010-sg-technical/SKILL.md"):
            with self.subTest(current_name=current_name):
                self.assertIsNone(PREDECESSOR_PATTERN.search(current_name))

    def test_tech_active_06_corrected_specs_use_exact_010_routes(self) -> None:
        for filename, expected_routes in MIGRATED_ACTIVE_SPEC_PROOF.items():
            if not (SPECS_DIR / filename).is_file():
                continue  # delivered spec tidied away; git history keeps it
            text = (SPECS_DIR / filename).read_text(encoding="utf-8")
            with self.subTest(spec=filename):
                for route in expected_routes:
                    self.assertIn(route, text)
                unexpected = [
                    f"{line_number}: {line.strip()}"
                    for line_number, line in enumerate(text.splitlines(), start=1)
                    if PREDECESSOR_PATTERN.search(line)
                    and line.strip() not in SPEC_PREDECESSOR_LINE_ALLOWLIST.get(filename, frozenset())
                ]
                self.assertEqual(unexpected, [])

    def test_tech_runtime_09_sources_and_runtime_aliases_absent(self) -> None:
        self.assertTrue((ROOT / "skills" / "010-sg-technical" / "SKILL.md").is_file())
        for predecessor in PREDECESSORS:
            source = ROOT / "skills" / predecessor
            self.assertFalse(source.exists() or source.is_symlink(), predecessor)
        # Runtime installation is optional and user-local. Sync-helper tests
        # cover it with isolated target homes; this source contract must not
        # depend on the invoking user's home state.

    def test_no_extra_substantive_playbooks(self) -> None:
        actual = {path.name for path in (SKILL.parent / "references").glob("*-playbook.md")}
        self.assertEqual(actual, PLAYBOOK_NAMES)


if __name__ == "__main__":
    unittest.main()
