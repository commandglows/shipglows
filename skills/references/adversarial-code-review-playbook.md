---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.11.0"
project: ShipGlows
created: "2026-12-02"
updated: "2026-12-28"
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
  - skills/005-sg-ship/references/ship-execution-playbook.md
  - skills/102-sg-start/SKILL.md
  - skills/106-sg-fix/SKILL.md
  - skills/709-sg-auto/references/auto-improvement-loop.md
  - skills/000-shipglows/SKILL.md
  - skills/sg-engineering/SKILL.md
  - skills/references/expert-mode-aliases.md
  - skills/references/entrypoint-routing.md
  - skills/references/git-milestone-delivery-contract.md
  - skills/references/implementation-excellence-preflight.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/sla-slo-sli-quality-gates.md
  - skills/references/zone-memory-and-impact-gate.md
  - skills/references/bug-validation-gate.md
  - skills/references/owasp-application-security-awareness.md
  - skills/references/threat-modeling-and-resilience-playbook.md
  - skills/references/auth-rls-sessions-isolation-playbook.md
  - skills/references/web-defense-and-extensions-playbook.md
  - skills/references/secrets-crypto-windows-audit-playbook.md
  - skills/references/clean-architecture-refactoring-git-playbook.md
  - skills/references/multi-model-council-and-arena.md
  - tools/council_synthesis.py
  - skills/references/skill-invocation-registry.json
  - tools/code_antipattern_probe.py
  - tools/security_pattern_probe.py
  - tools/zone_memory.py
  - tools/test_010_sg_technical_contract.py
depends_on:
  - artifact: skills/references/code-antipattern-audit-playbook.md
    artifact_version: "1.3.0"
    required_status: active
  - artifact: skills/references/clean-code-quality-contract.md
    artifact_version: "1.4.0"
    required_status: active
supersedes: []
evidence:
  - "Operator selection 2026-12-02 (Option 1): add a dedicated read-only adversarial commit/batch review entrypoint (shipglows review / revue and sg-engineering review), natural-language routing, and end-of-batch dev gate integrating tools/code_antipattern_probe.py and low-evidence anti-pattern checks without creating a redundant top-level skill or adding baseline token cost."
  - "Operator request 2026-12-06: flag newly introduced flaky_timer_tests and type_redundant_tests in Phase 1-3 adversarial reviews (skills/references/code-and-test-tidy-playbook.md)."
  - "Hardening 2026-12-06: require fail-closed security probe completeness (--fail-on-incomplete), stale-fingerprint re-triage, and fingerprint-bound [fp:<hash>] / --baseline suppressions."
  - "Operator approval 2026-12-22: add liveness, deadlock-freedom, linearizability, and vacuously-true false-confidence checks to Phase 2 surfaces 1 and 4."
  - "Operator directive 2026-12-24: actively attack UI diffs for visibly broken or self-sabotaging user journeys in Phase 2 and treat them as blocking P1 High / P0 Blocker findings."
  - "Operator decision 2026-12-26: make bounded read-only adversarial review on uncommitted changes (--base HEAD) the default pre-commit gate on substantive authored-code changes across dev, milestone commits, ship, and auto modes (skipping IEP-MICRO-EDIT and honoring explicit operator bypass)."
next_review: "2027-06-02"
next_step: none
---

# Adversarial Code Review Playbook

## Purpose, Entrypoints And Read-Only Boundary

Run a skeptical, attacker-and-maintainer **adversarial review** against one commit, a commit batch, a PR/branch range, or uncommitted task changes—actively trying to break the diff before commit, closure, merge, or shipping.

- **Public entrypoints:** `shipglows review [target]`, `shipglows revue [target]`, `sg-engineering review [target]`, natural-language adversarial review requests (*« revue adversariale »*, *« challenge ces commits »*, *« adversarial review »*), and the default pre-commit / end-of-batch dev gate in `001-sg-build`, `102-sg-start`, `106-sg-fix`, `103-sg-verify`, `005-sg-ship` (`ship-execution-playbook.md`), `709-sg-auto` (`auto-improvement-loop.md`), and `git-milestone-delivery-contract.md`.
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

## Phase 1 — Deterministic Probe & Impact Baseline

Run the stdlib probe in diff mode via `tools/code_antipattern_probe.py diff` (plus scoped `scan` when surrounding churn-hotspot or duplication context clarifies blast radius), run read-only `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (or `precommit_impact_check` MCP per `skills/references/zone-memory-and-impact-gate.md`) to capture reverse blast radius, active zone invariants, and `docs_to_align`, and conditionally run read-only `python tools/security_pattern_probe.py --project-root <dir> diff --base <base> [--head <head>] [--paths ...] --fail-on-incomplete --format markdown` whenever the diff touches security-relevant surfaces (auth/tokens/entitlements/quotas/payments/webhooks/APIs/subprocess/git/CLI/paths/HTML-Markdown/Flutter secure storage/diagnostics redaction/sensitive routes/MCP configs/package registries/deserialization/CI workflows/shared packages):

```text
python tools/code_antipattern_probe.py --project-root <dir> diff --base <base> [--head <head>] [--paths ...] --format markdown
python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json
python tools/security_pattern_probe.py --project-root <dir> diff --base <base> [--head <head>] [--paths ...] --fail-on-incomplete --format markdown
```

Apply zero-tolerance scrutiny to newly introduced items surfaced on production or test paths:
- Unacknowledged `blocking` zone invariants or mutated blocking memory files (`P0 Blocker` unless explicitly human-overridden via `--override id=reason`)
- Structural regressions (`nesting`, `bumps`, `bool_ops`, `lines`, `cc`) without simplification payoff
- Leftover `stubs`, unguarded `panics`/escape hatches, `silent_fallbacks`, and `log_and_swallow`
- Low-evidence signals (`unsafe_type_bypasses` including `unjustified_ts_expect_error`/`explicit_any_annotation`, `quadratic_accumulators`, `cosmetic_tests`, `module_mocking`, `flaky_timer_tests`, `type_redundant_tests`, `disabled_or_focused_tests`, `ai_code_slop`)

## Phase 2 — Six-Surface Adversarial Attack Matrix

Actively try to break the diff across six concrete surfaces on the touched change and its direct or transitive dependents, affected routes, and affected tables surfaced by `zone_memory check`:

1. **Logic, state & edge cases (ZOMBIES):** try empty/null/zero/extreme values, off-by-one bounds, partial failure midway through multi-step mutations, stale state, ordering/race conditions, duplicate delivery, retry/idempotence, and rollback safety; verify critical parsers, ledgers, state machines, and concurrency retain unweakened protected executable laws (`skills/references/executable-invariants-and-property-testing.md`). Check concurrency and progress invariants explicitly: **liveness** (pending queues, retries, sessions, and busy states must eventually terminate rather than starve), **deadlock freedom** (no circular waits across locks, auth refreshes, queues, or modals), and **linearizability** (or the declared weaker sync model—no stale out-of-order response overwriting a newer confirmed write or breaking read-your-own-writes). On UI and interactive diffs, also run a **user-journey sabotage attack**: walk the real user flow end to end (trigger, immediate readiness, primary completion, cancel/back, and recovery) and flag visibly broken or self-sabotaging interactions—such as container defaults fighting the task (unfocused prompted inputs/modals/overlays), missing Enter/Escape exit or lost focus/context on close, timers discarding active user input, dead-end handoffs, stuck overlays/spinners, or avoidable extra clicks imposed by wrapper inertia.
2. **Security, trust & data boundaries:** load `skills/references/owasp-application-security-awareness.md` (which conditionally loads the stack vulnerability-class checklist, or targeted depth leaves: `threat-modeling-and-resilience-playbook.md`, `auth-rls-sessions-isolation-playbook.md`, `web-defense-and-extensions-playbook.md`, `secrets-crypto-windows-audit-playbook.md`) on security-relevant diffs; try bypassing UI-only checks, unauthenticated/wrong-tenant/cross-role callers, email-keyed entitlement claims, missing server-side AI/API quotas or paywalls, unrevoked long-lived API/agent tokens after cancellation or account deletion, Git/CLI/OAuth option (`--`) and path-traversal/symlink injection, SSRF & server-token confused deputy, stored XSS in admin/CMS fields and auto-loaded remote images, unsigned webhooks or unverified Mollie payment callbacks, fail-open Android Keystore/secure-storage catches or blanket `deleteAll()`/`resetOnError`, incomplete JSON diagnostic redaction, third-party trackers or missing `Referrer-Policy: no-referrer` on sensitive routes, workflow-global CI secrets/SSH keys, unpinned MCP runners, and **slopsquatting** (newly added hallucinated or typosquatted package names).
3. **Silent failures & type/contract lies:** try triggering swallowed exceptions, `catch { console.log }` `log_and_swallow`, `useless_catch_rethrow`, empty/default returns masking errors, `5xx` server errors masked as friendly `200`, elision placeholders (`// ... rest of code unchanged`), defensive overkill masking schema drift, missing correlation context (`requestId`, `userId`, `entityId`), chained or unparsed type casts, hand-duplicated types drifting from schemas, edited already-applied DB migrations, and broken schemas, APIs, or immutable domain codes across linked consumers.
4. **False-confidence tests:** verify tests fail when behavior breaks—reject assertionless/tautological checks, mock-only assertions, whole-module mocking where a dependency seam works, wall-clock sleep/timer flakiness (`flaky_timer_tests`), framework/runtime trivia, `type_redundant_tests` on statically typed internals (`skills/references/code-and-test-tidy-playbook.md`), committed `.only`/unjustified `.skip` unit tests (`disabled_or_focused_tests`), **weakened test assertions** (`toEqual` relaxed to `toBeDefined`/`toBeTruthy`), unexplained assertion rewrites, and fixes lacking regression proof. Also reject example-only coverage hiding edge cases on critical logic, unpinned/unshrunk property-test seeds, and proof-boundary overclaims. Flag **vacuously true** assertions, gates, or loops that pass green only because the input collection is empty, a filter matched 0 tests/files, or property preconditions discarded all cases. On interactive UI changes, flag helper-only unit tests or static checks presented as proof of an unexercised real user gesture or native window/WebView/mobile flow.
5. **Performance & scaling traps:** try large N inputs against loops/reducers (`quadratic_accumulators`), in-memory filtering/sorting of DB rows, `SELECT *`, missing pagination defaults/hard caps, missing same-migration indexes or `EXPLAIN ANALYZE` on >10k-row data reads, N+1 data fetches, unbounded queries/lists, main/UI-thread blocking, and repeated allocations on hot paths. Flag unverified tail-latency (`p95`/`p99`), error-rate, or saturation regressions lacking pinned multi-run median evidence (`skills/references/sla-slo-sli-quality-gates.md`).
6. **Scope, cohesion & docs/governance drift:** check for absorbed unrelated dirty files, leftover debug/placeholder code, premature single-use abstractions, speculative backward-compatibility shims or dead config flags, internal wildcard barrel files (`export * from './...'`), echo comments, decorative ASCII section walls, surgical-drift renovations in untouched code, stale mapped docs (`code-docs-map.md`), or completion claims exceeding actual proof.

## Phase 3 — Findings Contract & `Adversarial Review Gate`

Exclude pure style or subjective nitpicks. Every finding requires concrete break evidence:

- **Severity:** `P0 Blocker` (crash, security/tenant breach, data loss, silent corruption, broken invariant) | `P1 High` (likely edge-case bug, silent fallback, unjustified type bypass, O(n²) hotspot, cosmetic/unproven test, scope/doc lie) | `P2 Medium` (bounded maintainability or structural regression worth addressing). Treat a trapped user or lost active input as `P0 Blocker`, and any visibly broken or self-sabotaging user journey as `P1 High`.
- **Target & exact span:** `symbol` and `file:line-line`.
- **Failure mechanism:** exact input, state, or execution sequence that breaks the code.
- **One deterministic action:** e.g., `flatten-nesting`, `split-function`, `extract-condition`, `remove-stub`, `handle-error`, `add-tests`, `merge-duplicate`, `parameterize-duplicate`, `strengthen-test`, `stabilize-or-prune-test`, `prune-or-strengthen-test`, `remove-test-filter-or-justify`, `strip-ai-slop`, `remove-wildcard-barrel`, `dispose-controller`, `surface-failure`, `inline-abstraction`, `justify-or-parse`, `use-dependency-seam`, `mutate-local-accumulator`, or exact owner route.

### Transparent `Dismissed / Considered & Rejected` (`Écarté (et pourquoi)`) Ledger

Every candidate alert from `tools/code_antipattern_probe.py`, `tools/security_pattern_probe.py` (including `# sg-security-ok: [fp:<hash>] <reason>` or `--baseline` suppressions), `tools/zone_memory.py check`, `skills/references/bug-validation-gate.md` (`KILL`), or the six-surface matrix that was investigated and dismissed (not promoted to `P0`/`P1`/`P2`) MUST remain visible in a compact ledger rather than silently dropped:

- Format each dismissed item with: target/signal (`symbol` or `file:line`), why it was flagged/investigated, and the concrete verified dismissal reason.
- If no candidate was investigated and dismissed, emit `Dismissed: none` explicitly.
- **Hard guard:** never dismiss a verified security, auth/authz, tenant-isolation, billing, data-loss, secret-exposure, or `blocking` zone-invariant defect (`skills/references/bug-validation-gate.md`). Prefer fingerprint-bound `# sg-security-ok: [fp:<hash>] <reason>` or `--baseline` entries over unbounded inline suppressions; any `stale_suppression` or `completeness=partial` event requires re-triage and blocks a clean `pass` verdict.
- **`report=user` mapping:** summarize dismissed items briefly in plain language under **« Alertes examinées et écartées »** (one-line reason per item) so the operator can overrule any filter without reading code.

Record the structured findings (`symbol`, `file:line-line`), the `Dismissed / Considered & Rejected` ledger, and the compact gate line internally (emit them in full only in explicit `report=agent`, `handoff`, `verbose`, or `full-report` mode, or inside an internal subagent return):

```text
Adversarial Review Gate: <scope (commits/base)> · <probe diff summary> · impact=<clear|attention|blocked> · <attack surfaces checked> · blockers=<P0/P1 counts> · dismissed=<N> · <proof limits> · verdict=<pass|pass_with_risks|changes_requested|blocked>
```

**User-mode output (`report=user`, default for Diane):** keep the chat reply to **5–10 lines max** in plain product language for a non-developer founder — lead with the verdict, the 1–3 real user, security, or reliability risks (no code blocks, symbol dumps, `file://` links, or machine gate strings), a brief plain-language **« Alertes examinées et écartées »** line when non-empty, and one integrated T3 Code prompt if a decision is needed.

Never report `pass` when the diff is unreadable, probe or impact execution failed, security probe `completeness=partial` or `stale_suppression` remains unresolved, or proof boundaries (auth, hosted, browser, device, production) remain untested; a clean review of a diff still never substitutes for live runtime proof.

## Optional Cross-Model Escalation

When invoked with `shipglows review --cross-model` (*« revue croisée »*) or when escalating high-risk diffs (auth/sessions, billing, migrations, secrets, critical architecture), consult `skills/references/multi-model-council-and-arena.md` and `tools/council_synthesis.py`:

- Inspect the runtime capability catalog first and select a challenger from a **distinct provider family** when exposed; otherwise report `same_provider_distinct_tier` or `single_provider_fallback` honestly.
- Keep cross-model review strictly read-only over the exact resolved diff, probe output, and zone-memory check; allow at most **one** targeted factual rebuttal on disputed `P0`/`P1` findings (`--max-rounds 1`).
- Merge findings with `tools/council_synthesis.py synthesize`, keeping all investigated non-promoted leads in `Dismissed / Écarté` and preserving unresolved `Dissenting Views` visibly.

## End-Of-Batch Dev Gate Rules

- Runs **by default before commit** against uncommitted task changes (`--base HEAD`) — and on commit batches before closure or shipping when reviewing already-committed work — in `001-sg-build`, `102-sg-start`, `106-sg-fix`, `103-sg-verify`, `005-sg-ship` (`ship-execution-playbook.md`), `709-sg-auto` (`auto-improvement-loop.md`), and `git-milestone-delivery-contract.md`; skipped for branch-free copy/doc `IEP-MICRO-EDIT` changes, explicit operator bypass, or when already passed on the exact unchanged diff.
- Any unresolved `P0 Blocker`/`P1 High` finding or `verdict=blocked` zone invariant yields `changes_requested` and blocks commit, clean closure, or shipping until fixed and re-probed (or explicitly bypassed, risk-accepted, or overridden by the operator).
