---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-22"
status: active
source_skill: 103-sg-verify
scope: executable-invariants-and-property-testing
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/010-sg-technical/references/technical-audit-protocol.md
  - skills/100-sg-spec/SKILL.md
  - skills/100-sg-spec/references/spec-contract-authoring.md
  - skills/101-sg-ready/references/readiness-risk-review.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/103-sg-verify/references/verification-baseline.md
  - skills/103-sg-verify/references/verification-excellence.md
  - skills/106-sg-fix/references/bug-fix-workflow.md
  - skills/400-sg-audit/references/audit-consolidation-and-proof.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/implementation-excellence-preflight.md
  - skills/references/spec-driven-development-discipline.md
  - skills/references/zombies-edge-case-heuristic.md
  - shipglows_data/workflow/playbooks/technical-project-readiness-and-operations-playbook.md
  - templates/bug_record.md
  - templates/spec.md
  - templates/verification_report.md
  - tools/test_invariants_pbt_and_sla_contract.py
depends_on: []
supersedes: []
evidence:
  - "Operator request 2026-12-05: adapt Bend 2 executable laws/proof-boundary discipline and fast-check generative property-based testing into ShipGlows Core skills and playbooks."
  - "Inspired by Bend 2 (https://github.com/bendlang/bend) for mechanically enforced invariants separated from implementation and explicit soundness boundaries, and fast-check (https://fast-check.dev/) for property-based shrinking, deterministic seed replay, stateful model testing, and async/race fuzzing."
  - "Operator approval 2026-12-22: add explicit safety-vs-liveness, deadlock-freedom, linearizability/consistency-model, and non-vacuity (vacuously true) guards to on-demand invariants doctrine."
next_review: "2027-06-05"
next_step: none
---

# Executable Invariants And Property Testing

Credit and inspiration boundary: adapted from **Bend 2** (<https://github.com/bendlang/bend>, mechanically enforced `LAWS` separated from implementation and explicit soundness boundaries) and **fast-check** (<https://fast-check.dev/>, generative property testing, shrinking, deterministic seed replay, stateful commands, and async/race fuzzing). Neither source is a ShipGlows runtime dependency, language mandate, or authorization to install third-party packages; portfolio stacks remain Flutter/Dart, Astro/TS/JS, Tauri/Rust, Python, and Convex.

Direct leaf reference; it loads nothing else.

## Protected Executable Invariants ("Laws")

Prose invariants in specs or agent notes explain intent, whereas **executable laws** mechanically block regressions whenever code changes:

- **Law-vs-implementation separation:** place critical invariants in dedicated, reviewable artifacts (`*.laws.*`, `*.invariants.*`, `*.properties.*`, or clearly delimited law test blocks) isolated from the implementation under test so an implementer or verification agent cannot quietly reshape expectations around a bug.
- **Immutability guard:** weakening, skipping, or deleting an executable law or property assertion to obtain a green run is a material requirement change and requires explicit operator arbitration before merging or claiming completion.
- **Type-level enforcement before runtime checks:** encode illegal states as unrepresentable first (`sealed class` / exhaustive `switch` in Dart, discriminated unions with `never` exhaustiveness in TypeScript, typed enums/newtypes in Rust, strict schema validators at Convex/API boundaries), then lock behavioral relations with executable laws.

## Property-Based, Oracle & Stateful Testing

Manual examples validate expected paths; generative properties challenge wide input spaces, ordering, and state combinations. Escalate beyond example-based ZOMBIES coverage whenever behavior touches:

- parsers, serializers, formatters, normalizers, or URL/path/slug transformers;
- ledger, balance, pricing, quota, tax, or entitlement arithmetic;
- state machines, undo/redo, offline/local-cloud sync, queues, or retry/idempotence workflows;
- sorting, filtering, deduplication, pagination, or search ranking;
- untrusted input boundaries (API payloads, webhooks, uploads, Markdown/frontmatter, query parameters);
- async concurrency, event ordering, race conditions, or timer/cancellation interleavings.

Select the smallest covering subset from six canonical property archetypes:

1. **Round-trip / Invertibility:** `decode(encode(x)) == x` (or canonical normalized equivalence) across arbitrary valid inputs.
2. **Conservation / Invariant:** totals balance, tenant/ownership bounds hold, permissions never widen, output ordering/uniqueness holds for every input.
3. **Idempotence:** `f(f(x)) == f(x)` or duplicate delivery / retry leaves durable state and external effects identical.
4. **Differential Oracle / Reference Model:** compare an optimized, parallel, cached, or refactored implementation against a simple trusted specification model across identical generated inputs.
5. **Stateful / Model-Based Commands:** drive sequences of valid and invalid commands against both the system under test and an explicit state-machine model, verifying preconditions, transitions, and post-command invariants at every step.
6. **No-Crash / Adversarial Fuzz Boundary:** feed malformed, extreme, Unicode, empty, nested, or concurrently interleaved inputs to confirm typed rejection, bounded resource use, and zero unhandled panics or silent corruption.

### Concurrency, Progress & Non-Vacuity Guards

- **Safety vs Liveness & Deadlock Freedom:** separate *safety* ("nothing invalid happens") from *liveness* ("valid pending work—sync queues, retries, auth refresh, agent runs, busy indicators—eventually reaches a terminal outcome without starvation"). For locks, queues, multi-step state machines, and async workflows, assert **deadlock freedom** (no circular wait across locks, modals, auth refresh, or dependent queues).
- **Linearizability (or declared weaker model):** for concurrent mutations, optimistic updates, retries, and multi-surface reads/writes, either assert **linearizability** (operations take effect atomically in one consistent global order, preserving read-your-own-writes and blocking stale out-of-order overwrites) or declare the exact weaker consistency model (e.g., eventual/reconciled with explicit conflict rules) and test its boundaries.
- **Non-Vacuity Guard (reject vacuously true checks):** an invariant, loop assertion, or property test is **vacuously true**—and invalid as proof—when it passes only because the tested set is empty, a guard short-circuits, or generative preconditions filter out all cases. Require non-empty witness or executed-case count evidence (`tested_cases > 0` or explicit precondition-satisfaction check) whenever asserting "for all items, states, or transitions".

## Shrinking, Deterministic Seed Replay & Regression Locking

- **Shrink to minimal counterexample:** when a generative run fails, shrink the failing input or command sequence to the smallest reproducing case before diagnosing or patching.
- **Pin seed and replay path:** record the exact PRNG `seed` and replay `path` in diagnosis notes, bug records, or verification evidence so failures are 100% deterministic rather than dismissed as "flaky".
- **Lock permanent regression case:** convert every discovered shrunk counterexample into an explicit deterministic regression test kept alongside the property suite so future runs fail fast even if random sampling shifts.

## Soundness & Proof-Boundary Honesty

Pure-domain laws and mocked suites prove only what executes inside their checked boundary. Every verification or spec note citing executable laws or property tests must declare both halves honestly:

- **Checked boundary:** exact pure functions, state models, parsers, type invariants, or bounded harnesses mechanically exercised by the law/property suite.
- **Unchecked boundary:** real network/TLS, database/Convex transaction timing, floating-point or platform quirks, DOM/Canvas/Flutter frame rendering, auth/session cookies, third-party webhooks, or unverified glue layers outside the harness.

Never present a pure-domain law or passing generative unit suite as end-to-end hosted, visual, auth, or production proof.

## Portfolio Stack Mapping & Hard Guards

Use existing project tooling first without adding unapproved dependencies:

- **TypeScript / JavaScript (Astro, Vite/Vue, Node, Convex):** use `fast-check` when already declared in the project lockfile/manifest (or explicitly approved); otherwise write a zero-dependency deterministic seeded generator loop in the project's existing test runner.
- **Python (tooling, backend, scripts):** use `hypothesis` when already installed/approved; otherwise use `unittest` with a `random.Random(seed)` property loop and deterministic counterexample pinning.
- **Rust (Tauri host / CLI):** use `proptest` or `quickcheck` when already declared/approved; otherwise write deterministic seeded fuzz/property unit tests inside `cargo test`.
- **Dart / Flutter:** use `glados` when already declared/approved in `pubspec.yaml`; otherwise write deterministic seeded `dart test` / `flutter_test` property loops plus exhaustive Dart sealed-type invariants.

Hard guards:

- Never install `fast-check`, `hypothesis`, `proptest`, `quickcheck`, or `glados` without operator/dependency authorization.
- Never weaken or comment out an invariant law to pass a check.
- Never treat pure-domain property proofs as a substitute for rendered visual inspection, auth proof, or live environment verification.
- Apply proportionally: for branch-free copy, style, or static metadata edits, record `Invariant & Property Gate: ... verdict=not applicable` with a concrete reason instead of inventing ceremony.

## Gate Format, Reporting & Pressure Scenarios

Emit one compact gate line in verification, spec-readiness, or review summaries when applicable:

```text
Invariant & Property Gate: <scope> · laws=<pinned|na> · pbt=<archetypes+seed|na> · oracle=<model|na> · proof_boundary=<checked vs unchecked> · verdict=<pass|partial|fail|not applicable>
```

Reporting mapping:

- `report=agent`: include the full `Invariant & Property Gate` line, pinned `seed`/`path`, shrunk counterexample status, and explicit checked vs unchecked boundaries.
- `report=user`: summarize plainly what critical rules are mechanically locked, whether broad/randomized edge cases passed or exposed a bug, and what real-world boundary remains unproven — without internal gate jargon.

Pressure scenarios:

- `LAW-WEAKENED-TO-PASS`: an agent edits a law or property assertion so broken implementation code passes; block and flag as an unauthorized requirement change.
- `PBT-EXAMPLE-ONLY-BLINDNESS`: a critical parser, pricing ledger, or sync state machine only tests 2 happy-path examples; require applicable property/oracle/stateful invariants or record `partial`.
- `PBT-FLAKY-UNPINNED-SEED`: a randomized test fails once and passes on rerun without recording `seed`/shrunk input; reject rerun-until-green and require deterministic replay pinning.
- `PROOF-BOUNDARY-OVERCLAIM`: a domain law passes in memory and the report claims full end-to-end production safety; downgrade claim and name the unchecked runtime/auth/UI boundary.
- `PBT-UNAPPROVED-INSTALL`: an agent runs `npm install fast-check` or `pip install hypothesis` unasked in a repo that lacks it; block unapproved package install and use a deterministic seeded stdlib/native loop or request approval.
- `PBT-PROPORTIONAL-SKIP`: a copy-only typo fix is forced through generative fuzzing ceremony; allow justified `not applicable` without friction.
- `PBT-VACUOUSLY-TRUE`: a `for item in results: assert valid(item)` loop or over-filtered property test passes green because `results` is empty or preconditions discard every generated input; reject vacuous passes and require non-empty witness/case-count evidence.
- `CONCURRENCY-LIVENESS-AND-LINEARIZABILITY`: an async queue, auth refresh, or optimistic mutation passes single-threaded safety tests while deadlocking under circular wait, starving in an indefinite pending state, or letting a delayed response overwrite a newer write; require explicit liveness, deadlock-freedom, and linearizability (or declared consistency-model) proof.
