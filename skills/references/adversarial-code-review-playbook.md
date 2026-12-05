---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-02"
updated: "2026-12-05"
status: active
source_skill: 010-sg-technical
scope: adversarial-code-review-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/010-sg-technical/SKILL.md
  - skills/103-sg-verify/SKILL.md
  - skills/001-sg-build/SKILL.md
  - skills/102-sg-start/SKILL.md
  - skills/106-sg-fix/SKILL.md
  - skills/000-shipglows/SKILL.md
  - skills/sg-engineering/SKILL.md
  - skills/references/expert-mode-aliases.md
  - skills/references/entrypoint-routing.md
  - skills/references/implementation-excellence-preflight.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/sla-slo-sli-quality-gates.md
  - skills/references/skill-invocation-registry.json
  - tools/code_antipattern_probe.py
  - tools/test_010_sg_technical_contract.py
depends_on:
  - artifact: skills/references/code-antipattern-audit-playbook.md
    artifact_version: "1.2.0"
    required_status: active
  - artifact: skills/references/clean-code-quality-contract.md
    artifact_version: "1.3.0"
    required_status: active
supersedes: []
evidence:
  - "Operator selection 2026-12-02 (Option 1): add a dedicated read-only adversarial commit/batch review entrypoint (shipglows review / revue and sg-engineering review), natural-language routing, and end-of-batch dev gate integrating tools/code_antipattern_probe.py and low-evidence anti-pattern checks without creating a redundant top-level skill or adding baseline token cost."
next_review: "2027-06-02"
next_step: none
---

# Adversarial Code Review Playbook

## Purpose, Entrypoints And Read-Only Boundary

Run a skeptical, attacker-and-maintainer **adversarial review** against one commit, a commit batch, a PR/branch range, or uncommitted task changes—actively trying to break the diff before closure, merge, or shipping.

- **Public entrypoints:** `shipglows review [target]`, `shipglows revue [target]`, `sg-engineering review [target]`, natural-language adversarial review requests (*« revue adversariale »*, *« challenge ces commits »*, *« adversarial review »*), and the end-of-batch dev gate in `001-sg-build`, `102-sg-start`, `106-sg-fix`, and `103-sg-verify`.
- **Boundary with planning:** `sg-planning review` (`011-sg-pilotage`) owns task/backlog reviews; this playbook owns **code, commit, and diff** adversarial reviews via `010-sg-technical audit`.
- **Execution posture:** read-only by default; this review never edits files, stages, commits, pushes, or installs external tools. Findings never grant fix authority; repairs require an active lifecycle contract or explicit fix authorization.

## Commit And Batch Scope Resolution

Resolve exact Git boundaries first and state the resolved commits/refs and file count upfront:

1. **Explicit commit range** (`A..B`, `HEAD~N..HEAD`, `since <ref>`, `last N commits`): review committed range with `--base <A> --head <B>`. Never mix unrelated dirty working-tree files into an explicit committed range review.
2. **Explicit single commit** (`<sha>`, `HEAD`): set `--base <sha>~1 --head <sha>` (use the root diff if `<sha>` has no parent).
3. **No explicit range**:
   - If the working tree holds task-owned uncommitted edits: review `--base HEAD` against those working-tree paths while preserving unrelated dirty files out of scope.
   - If the working tree has no task-owned edits: review the latest commit (`--base HEAD~1 --head HEAD`), or the current unpushed/branch commit batch against its integration base when multiple task commits exist.
4. **Stop condition:** if no readable diff exists or Git references fail verification, report `blocked` with the exact missing ref instead of reviewing from memory.

## Phase 1 — Deterministic Probe Baseline

Run the stdlib probe in diff mode via `tools/code_antipattern_probe.py diff` (plus scoped `scan` when surrounding churn-hotspot or duplication context clarifies blast radius):

```text
python tools/code_antipattern_probe.py --project-root <dir> diff --base <base> [--head <head>] [--paths ...] --format markdown
```

Apply zero-tolerance scrutiny to newly introduced items surfaced on production or test paths:
- Structural regressions (`nesting`, `bumps`, `bool_ops`, `lines`, `cc`) without simplification payoff
- Leftover `stubs`, unguarded `panics`/escape hatches, and `silent_fallbacks`
- Low-evidence signals (`unsafe_type_bypasses`, `quadratic_accumulators`, `cosmetic_tests`, `module_mocking`)

## Phase 2 — Six-Surface Adversarial Attack Matrix

Actively try to break the diff across six concrete surfaces on the touched change and its direct callers/consumers:

1. **Logic, state & edge cases (ZOMBIES):** try empty/null/zero/extreme values, off-by-one bounds, partial failure midway through multi-step mutations, stale state, ordering/race conditions, duplicate delivery, retry/idempotence, and rollback safety; verify critical parsers, ledgers, state machines, and concurrency retain unweakened protected executable laws (`skills/references/executable-invariants-and-property-testing.md`).
2. **Security, trust & data boundaries:** try bypassing UI-only checks, unauthenticated/wrong-tenant/cross-role callers, path traversal/injection, secret or PII leaks in errors/logs, and malformed webhook/upload/API inputs.
3. **Silent failures & type/contract lies:** try triggering swallowed exceptions, empty/default returns masking errors, chained or unparsed type casts hiding runtime shape mismatches, and broken schemas, APIs, or immutable domain codes across linked consumers.
4. **False-confidence tests:** verify tests fail when behavior breaks—reject assertionless/tautological checks, mock-only assertions, whole-module mocking where a dependency seam works, and fixes lacking regression proof. Also reject example-only coverage hiding edge cases on critical logic, unpinned/unshrunk property-test seeds, and proof-boundary overclaims.
5. **Performance & scaling traps:** try large N inputs against loops/reducers (`quadratic_accumulators`), N+1 data fetches, unbounded queries/lists, main/UI-thread blocking, and repeated allocations on hot paths. Flag unverified tail-latency (`p95`/`p99`), error-rate, or saturation regressions lacking pinned multi-run median evidence (`skills/references/sla-slo-sli-quality-gates.md`).
6. **Scope, cohesion & docs/governance drift:** check for absorbed unrelated dirty files, leftover debug/placeholder code, premature single-use abstractions, stale mapped docs (`code-docs-map.md`), or completion claims exceeding actual proof.

## Phase 3 — Findings Contract & `Adversarial Review Gate`

Exclude pure style or subjective nitpicks. Every finding requires concrete break evidence:

- **Severity:** `P0 Blocker` (crash, security/tenant breach, data loss, silent corruption, broken invariant) | `P1 High` (likely edge-case bug, silent fallback, unjustified type bypass, O(n²) hotspot, cosmetic/unproven test, scope/doc lie) | `P2 Medium` (bounded maintainability or structural regression worth addressing).
- **Target & exact span:** `symbol` and `file:line-line`.
- **Failure mechanism:** exact input, state, or execution sequence that breaks the code.
- **One deterministic action:** e.g., `flatten-nesting`, `split-function`, `extract-condition`, `remove-stub`, `handle-error`, `add-tests`, `merge-duplicate`, `parameterize-duplicate`, `strengthen-test`, `surface-failure`, `inline-abstraction`, `justify-or-parse`, `use-dependency-seam`, `mutate-local-accumulator`, or exact owner route.

Emit one compact gate line at the end:

```text
Adversarial Review Gate: <scope (commits/base)> · <probe diff summary> · <attack surfaces checked> · blockers=<P0/P1 counts> · <proof limits> · verdict=<pass|pass_with_risks|changes_requested|blocked>
```

Never report `pass` when the diff is unreadable, probe execution failed, or proof boundaries (auth, hosted, browser, device, production) remain untested; a clean review of a diff still never substitutes for live runtime proof.

## End-Of-Batch Dev Gate Rules

- Runs automatically in `001-sg-build`, `102-sg-start`, `106-sg-fix`, and `103-sg-verify` on substantive commits or commit batches before closure or shipping; skipped for branch-free copy/doc `IEP-MICRO-EDIT` changes.
- Any unresolved `P0 Blocker` or `P1 High` finding yields `changes_requested` and blocks clean closure/ship until fixed and re-probed (or explicitly risk-accepted by the operator).
