---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.13.0"
project: ShipGlows
created: "2026-08-21"
updated: "2026-12-28"
status: active
source_skill: 900-shipglows-core
scope: implementation-excellence-preflight
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/102-sg-start/SKILL.md
  - skills/103-sg-verify/SKILL.md
  - skills/106-sg-fix/SKILL.md
  - skills/references/reporting-contract.md
  - skills/references/design-system-token-contract.md
  - skills/references/responsive-layout-composition-playbook.md
  - skills/references/clean-code-quality-contract.md
  - skills/references/code-antipattern-audit-playbook.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/owasp-application-security-awareness.md
  - skills/references/interactive-state-transition-contract.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/zone-memory-and-impact-gate.md
  - skills/references/shared-capabilities-reuse-gate.md
  - tools/code_antipattern_probe.py
  - tools/security_pattern_probe.py
  - tools/zone_memory.py
  - tools/shared_capabilities.py
depends_on:
  - artifact: skills/references/design-system-token-contract.md
    artifact_version: "1.4.0"
    required_status: active
  - artifact: skills/references/clean-code-quality-contract.md
    artifact_version: "1.2.0"
    required_status: active
  - artifact: skills/references/owasp-application-security-awareness.md
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "Operator decision 2026-08-21: mandatory implementation rules must be explicit before code starts and mechanically enforced again at the end."
  - "Bento review demonstrated that conditional design-token guidance can be skipped when scope recognition remains implicit."
  - "Operator directive 2026-08-21: the frontend preflight must guarantee that essential homepage content remains visible if JavaScript or animation fails."
  - "Operator directive 2026-08-21: the frontend preflight must prefer semantic HTML and native CSS and require a functional justification for JavaScript."
  - "Recovery verification 2026-08-23: focused frontend-gate tests and repository-governance checks passed on the current main baseline."
  - "Operator decision 2026-09-03: stateful and temporal UI requires semantic state separation plus transition-based proof."
  - "Operator selection 2026-12-02: enforce read-only diff regression, AI false-guardrail, and low-evidence anti-pattern checks via tools/code_antipattern_probe.py on substantive authored-code diffs."
  - "Operator request 2026-12-06: enforce preventive test hygiene against wall-clock flaky_timer_tests, framework trivia, and type_redundant_tests on statically typed internals."
  - "Operator directive 2026-12-24: block visibly broken or self-sabotaging user journeys in the Frontend Gate (end-to-end journey coherence, immediate readiness on prompted controls, clean exit/focus/context restoration, and real-gesture proof instead of helper-only tests)."
next_review: "2026-11-21"
next_step: "Apply the preflight before the next substantive authored-code chantier."
---

# Implementation Excellence Preflight

## Purpose And Trigger

Apply this contract to every authored or materially modified code surface, including features, refactors, repairs, migrations, scripts, tests, and infrastructure code. It is a mandatory phase gate, not an optional quality reminder.

Branch-free copy, comment, formatting, metadata, or documentation-only micro-edits use `IEP-MICRO-EDIT`: record that no executable surface changes and do not add ceremony. Generated or vendored code is classified but may use its established generator or upstream authority instead of product-code conventions.

## Phase 1 — Classify Before The First Write

Inspect the repository's architecture, conventions, design authority, shared components, data boundaries, matching zone memory (`python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" list --path "<target>" --json` or `zone_memory_lookup` MCP per `skills/references/zone-memory-and-impact-gate.md`), and relevant tests so `blocking` invariants and `Ruled Out` decisions apply before the first write. Before adding any reusable UI component, service, domain core, Astro module, or contract—or modifying a shared engine package—check the shared capabilities registry (`shipglows capabilities search|impact` or `shared_capabilities_search|impact` MCP per `skills/references/shared-capabilities-reuse-gate.md`). Classify the intended write set as one or more of:

`frontend · backend · shared/domain · infrastructure · documentation-only`

Retain the classification and applicable gates in the execution record. For a substantive code chantier, emit the compact start receipt defined by the reporting contract:

```text
🛡️ GARDE-FOUS ✅ <applicable mandatory rules> · ➖ <non-applicable class and concrete reason, only when useful>
```

Do not write code while a mandatory applicable authority is unknown or contradictory. Resolve it from the repository and canonical ShipGlows references; ask the operator only when the unresolved choice would materially change product behavior, risk, cost, or authority.

## Frontend Gate

For any UI, layout, component, theme, motion, interaction, responsive, or visual surface:

- identify and use the project's canonical design-system authority before choosing visual values
- consume semantic tokens for color, type, spacing, sizing, radius, elevation, motion, breakpoints, and related visual decisions; raw one-off values require the existing literal-exception proof
- inspect and reuse maintained shared components, variants, utilities, and native/headless primitives before creating a new control
- keep behavior and semantics in maintained primitives while project wrappers own composition and tokenized visuals
- prove keyboard/focus behavior, accessible names/states, contrast, target sizes, reduced motion, responsive/adaptive behavior, text scaling, and supported themes when applicable
- load `$SHIPGLOWS_ROOT/skills/references/responsive-layout-composition-playbook.md` for every UI, layout, component, or responsive change: default to intrinsic-first composition (`flex-wrap: wrap` / `minmax(min(100%, X), 1fr)` / `@container` / Flutter `Wrap` + `LayoutBuilder`), protect `min-width: 0` / `minmax(0, 1fr)`, align sibling cards without orphan columns, handle French/long-copy wrapping, ban `overflow-x: hidden` page-wrapper masking and `100vw`/`100vh` traps, and verify across `320/390/768/1024/1366px` (web) or compact/medium/expanded resize (Flutter)
- walk through and preserve the complete end-to-end user journey (`trigger -> immediate readiness -> primary action -> observable feedback/recovery -> clean exit`) before inheriting any container, component, or platform default; block any visibly broken or self-sabotaging flow—including prompted inputs/modals/overlays that fail to focus their primary control on open, broken `Enter` completion or `Escape`/back exit without restoring focus and context, timers or transitions that discard or auto-dismiss active user input, dead-end handoffs, trapped focus/scroll, or avoidable extra steps forced solely by an existing technical wrapper
- keep essential content and primary actions present in the initial semantic document; JavaScript, observers, hydration, transitions, and animation may enhance presentation but must not be required to reveal or unlock them
- use semantic HTML and native CSS by default for structure, layout, responsive behavior, visual states, themes, transitions, and decorative motion; add JavaScript only for a concrete need involving state, data, complex interaction, coordination, or runtime measurement that HTML/CSS cannot express robustly
- record the functional justification for presentation-layer JavaScript and keep its client-owned behavior as small as practical; framework convenience, visual novelty, or library availability alone does not pass the gate
- prove content visibility with failed or disabled JavaScript/animation initialization on public and product-critical pages when applicable; build success or source inspection alone does not prove this fallback
- keep reusable state and domain decisions outside screen-specific presentation code when that improves reuse and proof
- keep presentation views free of direct networking or business logic, and keep heavy work off the main/UI thread (lazy/virtualized lists for growing collections, downsampled/appropriately sized images)
- map every backend/domain error code exhaustively to specific, actionable copy (cause + concrete next step; never generic `"Something went wrong"` catch-all alerts) and a real recovery action; keep UI strings in localization files using consistent sentence case for buttons and labels
- for stateful, temporal, session-based, continuously interactive, Rive-driven, or 3D-driven UI, load `interactive-state-transition-contract.md`; implement product-semantic state separately from renderer/provider flags and prove material transitions and temporal invariants rather than only static states

Load the design-system token contract directly from the activating skill and apply its drift scan to changed UI files. A local component or raw literal is not justified merely because it is faster.

## Backend Gate

For any API, persistence, synchronization, authentication, authorization, job, webhook, migration, or privileged surface:

- validate untrusted input at the authoritative boundary and keep errors actionable without leaking sensitive data
- follow contract-first order (`packages/contracts/` or shared schemas -> server -> client) with runtime/API types inferred directly from schemas (never hand-written duplicate types alongside schemas), and keep route/transport handlers free of direct DB queries (`route -> service -> repo` where backend layering applies)
- enforce authentication, authorization, tenant/resource ownership, and data isolation server-side; client checks are UX only
- reason explicitly about stale writes, duplicate delivery, replay, races, ordering, transactions, idempotence, retries, and partial failure where applicable
- preserve deterministic error behavior, recovery/rollback, observability, auditability, and safe defaults
- fail loudly with zero empty `catch` or `catch { console.log }` / `print` `log_and_swallow`; throw typed domain/app errors with stable machine-readable codes and a consistent error envelope (`{ error: { code, message, details? } }`), return HTTP `422` with structured schema issue details on validation failures, keep unexpected server failures as `5xx` (never mask as friendly `200`), and emit structured redacted logs with correlation context (`requestId`, `userId`, `entityId`, never bare strings)
- make schema and data migrations additive, strictly append-only (never edit an already-applied migration), bounded, recoverable, backward-compatible for the declared window, and proven before destructive retirement, shipping indexes supporting new query patterns in the same migration
- filter, sort, aggregate, and paginate in the database (never pull rows into app memory to filter/sort), enforce default pagination limits plus hard max caps on every list endpoint (no unbounded `SELECT`), select only needed columns (no `SELECT *` in repo queries), prevent N+1, and run an explicit end-of-feature **data-read performance pass** (query shape, indexes, `EXPLAIN ANALYZE` / query plan when tables can exceed ~10k rows, latency vs declared or proposed internal `p95 <= 200ms` hypothesis) reporting what was checked
- keep secrets and privileged operations out of clients, logs, generated artifacts, and user-facing diagnostics
- encrypt BYOK / user-supplied API keys strictly server-side with key versioning (never ship encryption keys or client-side decryption to browsers/mobile apps) and pair every private resource-by-id endpoint or Convex function with a two-account isolation test (`templates/two_account_isolation_test_playbook.md`)
- fail closed on auth, app-lock, Keystore, and secure-storage verification errors (never unlock on catch or call blanket `deleteAll()`/`resetOnError: true` in shared packages)
- verify live account existence and active entitlements on long-lived API/agent tokens, and enforce atomic server-side quotas and paywalls before calling paid APIs
- harden CLI, Git (`--` plus ref/scheme allowlist), server path (`is_relative_to` resolved base dir), and OAuth URL launchers (strict scheme, zero shell/cmd interpolation)

Load the OWASP contract directly for internet-facing or privileged work. No passing client test can substitute for authoritative server-boundary proof.

## Shared/Domain And Infrastructure Gate

- Separate domain rules and pure decisions from framework, UI, storage, transport, and provider adapters when the rule has multiple consumers or independent test value.
- Keep adapters stack-native; stack-agnostic means portable domain meaning, not a custom lowest-common-denominator framework.
- Inspect existing abstractions and the shared capabilities registry (`skills/references/shared-capabilities-reuse-gate.md`) before adding one. Reuse canonical knowledge, follow DRY/AHA and the Rule of Three, and avoid both copy-paste drift and speculative generalization.
- Keep configuration validated, least-privileged, reproducible, observable, and free of embedded secrets. Infrastructure changes retain rollback and environment-boundary proof.
- Apply the clean-code contract to all authored code: intent, cohesion, controlled complexity, explicit side effects, behavior-focused tests, no dead/debug residue, and production-ready finish.
- Write strict from the start (never author loose/untyped code to patch later): keep strict TypeScript compiler flags active (`strict`, `noImplicitAny`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `verbatimModuleSyntax` where supported), reject direct `: any`, unjustified `as`/`!` casts, and `@ts-expect-error` without an upstream issue reference; apply ubiquitous project domain vocabulary (`Concept | Use | Never`), standardized CRUD verbs (`create`/`get`/`list`/`update`/`delete`), and assertion booleans (`is`/`has`/`can`); avoid unprompted new files/folders at repository root.
- Keep changed code free of newly introduced stubs, silent fallbacks, `log_and_swallow`, unjustified type bypasses (`unjustified_ts_expect_error`, `explicit_any_annotation`), quadratic accumulator copies, cosmetic or whole-module-mocked tests, wall-clock `flaky_timer_tests`, framework trivia, `type_redundant_tests` on statically typed internals, `disabled_or_focused_tests` (`.only` / unjustified `.skip`), and `ai_code_slop` (elision/chat-residue comments, `useless_catch_rethrow`, conditional empty-object spreads, redundant boolean expressions, Python mutable defaults/unguarded inline imports, internal wildcard barrels, undisposed Flutter controllers) (`skills/references/code-and-test-tidy-playbook.md`). Keep diffs surgical (no unsolicited adjacent renovation, speculative backward-compatibility shims, or dead config flags), and verify every newly introduced dependency name exists verbatim on its official registry (anti-slopsquatting).
- Lock high-risk domain, state, ledger, or boundary invariants as protected executable laws (with property/oracle checks and an explicit checked-vs-unchecked proof boundary per `skills/references/executable-invariants-and-property-testing.md`); never weaken a law assertion to make implementation pass.

## Phase 2 — Reclassify During Implementation

If the write set or behavior crosses a new class or trust boundary, stop before the new write, update the classification, load the newly applicable direct contracts, and extend the proof path. `IEP-SCOPE-GROWTH` forbids carrying a frontend-only receipt into backend mutation or a local-only receipt into hosted/external effects.

Prefer existing shared authority over a local workaround. When an exception is genuinely required, record the constraint, why the canonical path cannot apply, the narrowest safe alternative, and the proof that prevents drift.

## Phase 3 — Enforce Before Completion

Re-run every applicable gate against the actual diff, not the initial intention. Retain an `Implementation Excellence Gate` verdict covering:

`classification · existing-authority reuse · frontend tokens/primitives/a11y/responsive/themes · backend validation/authz/isolation/concurrency/recovery/migrations/data-read perf pass · shared boundaries/DRY · focused proof`

Also verify end-to-end user-journey coherence on every interactive frontend change (`IEP-FRONTEND-USER-JOURNEY`).

Use `pass`, `partial`, `fail`, or `not applicable`, with evidence for exceptions and every non-pass. A declaration, green lint, or passing build is supporting evidence only. `IEP-FINAL-ENFORCEMENT` forbids a clean verification or completion claim while a material applicable obligation remains unresolved. On substantive authored-code diffs, commits, or commit batches (never `IEP-MICRO-EDIT`), run read-only `tools/code_antipattern_probe.py diff --base <ref> [--head <ref>]`, `tools/security_pattern_probe.py diff --base <ref> [--head <ref>]` when security-relevant surfaces change, and `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (or `precommit_impact_check` MCP per `skills/references/zone-memory-and-impact-gate.md`) alongside focused checks, and complete a bounded adversarial review pass (`skills/references/adversarial-code-review-playbook.md`), resolving any `P0 Blocker` / `P1 High` finding or `verdict=blocked` zone invariant (unless explicitly human-overridden via `--override id=reason`) before committing or claiming completion (defaulting to `--base HEAD` on uncommitted task changes before commit, skipping already-reviewed unchanged diffs, unless explicitly bypassed/risk-accepted by the operator).

## Pressure Scenarios

- `IEP-FRONTEND-TOKENS`: raw visual values outside the canonical design authority fail or require the existing narrow exception proof.
- `IEP-FRONTEND-RESPONSIVE-COMPOSITION`: a responsive UI change fails the frontend gate when dynamic horizontal groups lack wrapping, flex/grid items lack `min-width: 0`/`minmax(0, 1fr)` or `minmax(min(100%, X), 1fr)`, `overflow-x: hidden` on page wrappers masks clipping or breaks sticky, `100vw`/`100vh` traps remain, sibling cards misalign or leave orphans, French labels clip or wrap desktop headers at `1024px+`, or intermediate widths (`320/768/1024px`) are unverified.
- `IEP-FRONTEND-PRIMITIVE`: a bespoke control that duplicates a maintained shared or accessible primitive fails until reused or explicitly justified and proven.
- `IEP-FRONTEND-CONTENT-AVAILABILITY`: essential content or primary actions hidden until JavaScript, observers, hydration, or animation initializes fail the frontend gate until the initial semantic document and failure-path proof preserve access.
- `IEP-FRONTEND-CSS-FIRST`: presentation-layer JavaScript without a recorded functional need that HTML/CSS cannot robustly meet fails the frontend gate; retain the smallest justified behavior over a JavaScript-free dogma when state, data, complex interaction, coordination, or runtime measurement is genuinely required.
- `IEP-FRONTEND-STATE-TRANSITIONS`: a stateful interaction fails when reachable states or transitions are undefined, one engine/rendering flag stands for independently varying product concepts, paused values advance, resumed values remain frozen, terminal/restart behavior is ambiguous, or proof covers only static renders.
- `IEP-FRONTEND-USER-JOURNEY`: an interactive UI change fails the frontend gate when the end-to-end user journey is visibly broken or self-sabotaging (inheriting a container default that fights the user task, missing immediate primary-control readiness or `Enter`/`Escape` exit with focus and context restored, auto-dismissing or losing in-progress input, dead-end handoffs, or relying solely on helper unit tests without real-journey proof or an explicit `partial` gap).
- `IEP-BACKEND-AUTHZ`: client-only permission checks fail the backend gate.
- `IEP-BACKEND-CONCURRENCY`: mutation or autosave code must address applicable stale-write, replay, idempotence, partial-failure, and recovery behavior.
- `IEP-SHARED-BOUNDARY`: reusable domain decisions stay independent of presentation or provider adapters when that boundary has concrete value.
- `IEP-SCOPE-GROWTH`: newly crossed surfaces trigger classification and proof updates before writing.
- `IEP-FINAL-ENFORCEMENT`: unresolved applicable obligations prevent a clean verdict even when technical checks pass.
- `IEP-MICRO-EDIT`: non-executable branch-free edits remain proportional and skip the start receipt.
