---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-06"
updated: "2026-12-28"
status: active
source_skill: 002-sg-maintain
scope: code-and-test-tidy-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/002-sg-maintain/SKILL.md
  - skills/002-sg-maintain/references/maintenance-playbooks.md
  - skills/sg-maintenance/SKILL.md
  - skills/010-sg-technical/references/technical-audit-protocol.md
  - skills/010-sg-technical/references/technical-project-audit.md
  - skills/010-sg-technical/references/technical-file-audit.md
  - skills/references/code-antipattern-audit-playbook.md
  - skills/references/dead-code-obsolescence-audit.md
  - skills/references/clean-code-quality-contract.md
  - skills/references/implementation-excellence-preflight.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/expert-mode-aliases.md
  - skills/references/entrypoint-routing.md
  - skills/references/skill-invocation-registry.json
  - tools/code_antipattern_probe.py
  - tools/test_code_and_test_tidy_contract.py
depends_on:
  - artifact: skills/references/dead-code-obsolescence-audit.md
    artifact_version: "1.2.0"
    required_status: active
  - artifact: skills/references/code-antipattern-audit-playbook.md
    artifact_version: "1.3.0"
    required_status: active
  - artifact: skills/references/executable-invariants-and-property-testing.md
    artifact_version: "1.1.0"
    required_status: active
  - artifact: skills/references/clean-code-quality-contract.md
    artifact_version: "1.4.0"
    required_status: active
supersedes: []
evidence:
  - "Operator request 2026-12-06: add Code & Test Suite Tidy (dead/obsolete code cleanup and low-signal/slow/flaky/type-redundant test-suite pruning) to shipglows tidy (002-sg-maintain tidy), backed by deterministic probe signals and preventive development/review guardrails."
  - "Operator approval 2026-12-22: classify vacuously true checks under cosmetic_tests in Track B test taxonomy."
next_review: "2027-06-06"
next_step: none
---

# Code And Test Suite Tidy Playbook

Direct leaf reference; it loads no sibling leaves.

## Purpose, Entrypoints & Read-Only-First Boundary

Use this playbook to clean confirmed dead or obsolete code and prune low-signal, slow, flaky, or redundant tests from an existing codebase without losing real behavioral safety.

- **Entrypoints:**
  - `shipglows tidy` / `shipglows ménage` / `sg-maintenance tidy` (`002-sg-maintain tidy`) runs this lane as **Lane 5** alongside workflow docs, Git resting state, Git storage / machine disk, and (ShipGlows core only) orphan skill docs.
  - Focused scopes run only the selected slice: `shipglows tidy code` / `shipglows ménage code` (Tracks A + B) and `shipglows tidy tests` / `shipglows ménage tests` (Track B only).
  - `010-sg-technical audit` loads this playbook conditionally when a project or diff audit specifically asks for code cleanup or test-suite pruning.
- **Read-only until explicit approval:** discovery, probe scans, reachability checks, and scout triage produce **one consolidated approval packet**. Never delete or edit source or test files before explicit operator approval of that packet.
- **No arbitrary deletion quota:** never target a fixed percentage (such as "delete 50% of tests"). Keep every test that protects meaningful product behavior, security, data integrity, or regression boundaries; prune or stabilize only evidenced low-signal or dead weight.

## Track A — Dead, Obsolete & Scaffolding Code Cleanup

Apply `skills/references/dead-code-obsolescence-audit.md` together with `tools/code_antipattern_probe.py scan`:

- **Eligible candidates only:** `confirmed unused` and `confirmed obsolete` production code after dynamic/reflection/framework/external-consumer challenge, leftover `stubs` (`todo!`, `unimplemented!`, `NotImplementedError`, `debugger`), `ai_code_slop` residue (elision/chat-residue comments, `useless_catch_rethrow`, speculative backward-compatibility shims/dead flags, internal wildcard barrels, unguarded inline imports, decorative ASCII section walls), `premature_abstractions` (`advisory` single-implementation abstractions or pass-through wrappers checked against Rule of Three / AHA), and 3-question triaged duplicate clusters (`same-logic` or `parameterisable` only—never `shared-shape-only` or `structural-obligation`).
- **Mandatory value triage:** evaluate every code candidate in strict order `reconnect -> merge -> retain -> delete`.
- **Hard exclusions:** never delete `likely unused`, `retained intentionally`, or `unknown` items, and never delete untracked files.

## Track B — Test Suite Signal-to-Noise Audit & Pruning

### Seven Low-Signal Test Categories (Taxonomy First)

Classify test files and cases against seven concrete anti-signal categories before proposing changes:

1. `cosmetic_tests`: assertionless tests, tautological assertions (`assert True`, `expect(true).toBe(true)`), or over-mocked tests checking only mock invocations with zero observable behavior or state assertions, or **vacuously true** checks (loops, filters, or guarded assertions that pass over zero items or unreachable branches).
2. `type_redundant_tests`: runtime `typeof`, `toBeTypeOf`, `toBeDefined`, `isinstance`, `assertIsInstance`, or `isA<T>` checks on values already enforced by the static type checker with no behavioral or value assertion—explicitly excluding untrusted input boundary parsers and validators.
3. `framework_or_runtime_trivia`: tests exercising language/runtime primitives, standard-library built-ins, or default CSS/DOM rendering behavior rather than authored product logic.
4. `timer_sleep_flaky_tests`: tests relying on real wall-clock waits, sleeps, or unmocked timers (`time.sleep`, `asyncio.sleep(>0)`, `setTimeout(>0)`, `Future.delayed`, `std::thread::sleep`, `Start-Sleep`) that bloat runtime and fail intermittently instead of using fake clocks or injected time/scheduler seams.
5. `over_mocked_and_module_mocked`: whole-module mocking (`vi.mock`, `jest.mock`, `sys.modules` patching, stacked `@patch` decorators) or private implementation coupling where a real dependency seam or integration boundary should hold.
6. `duplicate_or_overlapping_cases`: multiple slow test cases exercising identical code paths and assertions that belong in a single parameterized table or generative property check.
7. `retired_behavior_tests`: tests, fixtures, or snapshots whose only purpose is exercising `confirmed unused` or `confirmed obsolete` code, retired atomically alongside their dead target.

### Hard Protection List (Never Auto-Deleted Or Weakened)

Verify every pruning candidate against five protected classes before proposing deletion:

- **Protected executable invariants / laws:** `*.laws.*`, `*.invariants.*`, `*.properties.*`, and dedicated law blocks governed by `skills/references/executable-invariants-and-property-testing.md`.
- **Security, trust & money guards:** authentication, authorization, tenant isolation, payment/billing/quota arithmetic, webhook signature verification, and secret-redaction tests.
- **Bug-regression tests:** tests linked to a `BUG-ID`, a pinned shrunk counterexample + PRNG `seed`, or a documented production incident.
- **Untrusted-boundary contracts:** schema, payload, webhook, CLI argument, upload, or external JSON/API parser validation tests where runtime types are not statically guaranteed.
- **Atlas verification harnesses:** per-surface suites registered under `shipglows_data/workflow/verification/*.md` (`skills/references/app-verification-harness.md`).

### 4-Outcome Value Triage

Assign exactly one triage verdict to every inspected test or test group:

- `keep`: high-signal test protecting real behavior, edge cases, boundaries, or protected invariants.
- `merge`: overlapping or repetitive cases collapsed into one cleaner parameterized or property-based test.
- `stabilize`: test guarding a real timing, retry, debounce, or concurrency invariant whose wall-clock timer/sleep should be replaced with fake timers (`useFakeTimers`, `fakeAsync`, `start_paused = true`) or an injected seam rather than deleted.
- `delete`: confirmed zero-signal, type-redundant internal check, framework trivia, or retired-behavior test with a one-line rationale.

## 4-Phase Safe Execution Workflow

Follow **Taxonomy -> Parallel Read-Only Scouts -> Approval -> Reversible Apply**:

1. **Phase 1 — Baseline & Deterministic Probe:**
   - Capture the baseline before-state: test file count, test case count, and measured suite duration (or explicitly record `not_measured` when running under `#nolocal`).
   - Run `python tools/code_antipattern_probe.py --project-root <dir> scan` plus declared project reachability/coverage analyzers (never install missing tools without authority).
2. **Phase 2 — Taxonomy-First Parallel Fast Read-Only Scouts:**
   - When the codebase spans multiple independent test modules or source directories where fan-out repays coordination cost (`skills/references/master-delegation-semantics.md`), partition into non-overlapping read-only slices and dispatch fast/low-cost read-only scouts (e.g., Haiku/Flash-tier when exposed in the runtime catalog) solely to classify targets against the 7 categories, Hard Protection List, and 4-outcome triage.
   - Scouts stay strictly read-only, never edit or delete files, and never enforce a deletion quota. For small suites, run `main-only`.
3. **Phase 3 — Single Consolidated Approval Packet:**
   - Consolidate Track A + Track B (plus docs/Git/storage lanes in full `shipglows tidy`) into **one operator approval packet** listing per candidate: target (`file:line` or symbol), category, triage (`merge` / `stabilize` / `delete` or Track A `reconnect` / `merge` / `delete`), one-line rationale, and protection status.
   - Include a compact `Dismissed / Retained` ledger summarizing protected or high-signal items inspected and kept so nothing valuable is obscured. Stop and wait for explicit approval of the listed set.
4. **Phase 4 — Reversible Apply & Before/After Proof:**
   - Apply approved `reconnect`/`merge`/`stabilize` edits before deletions. Remove approved targets via `git rm` (or focused edits) on the current branch in **one dedicated commit per lane** (Track A code cleanup commit separate from Track B test-suite pruning commit), listing removed paths/symbols in the commit message for clean unit revertability.
   - Re-run the project's test suite, applicable typecheck/lint/static analyzers, and `python tools/code_antipattern_probe.py --project-root <dir> scan`.
   - Report measured before vs after file/test counts, runtime delta (or `not_measured`), probe signal deltas, verification result, and recovery commit hash(es).

## Preventive Development & Review Discipline

Prevent test bloat while building or fixing code (`clean-code-quality-contract.md`, `implementation-excellence-preflight.md`, `adversarial-code-review-playbook.md`):

- Never add `type_redundant_tests` on already statically typed internal values; test behavior, state transitions, and untrusted boundaries instead.
- Never add `framework_or_runtime_trivia` tests proving language syntax, stdlib helpers, or default DOM behavior.
- Never add real wall-clock `timer_sleep_flaky_tests` (`sleep`, real `setTimeout`, `Future.delayed`) in automated unit/component tests; use fake timers or deterministic dependency seams.
- Never weaken strict test assertions (`toEqual` relaxed to `toBeDefined`/`toBeTruthy`) solely to make a failing test pass.
- Treat new `flaky_timer_tests` (`-> stabilize-or-prune-test`) and `type_redundant_tests` (`advisory`, `-> prune-or-strengthen-test`) flagged by `tools/code_antipattern_probe.py diff` as review defects before closure.

## Gate Format & Reporting

Emit one compact gate line in `report=agent` or technical audit summaries:

```text
Code & Test Tidy Gate: <scope> · mode=<audit|apply> · baseline=<files/tests/duration> · after=<files/tests/duration|na> · code_triage=<reconnect/merge/retain/delete> · test_triage=<keep/merge/stabilize/delete> · protected_guards=<intact|blocked> · proof_limits=<...> · verdict=<pass|partial|proposed|blocked>
```

- `report=user`: summarize in plain language the measured runtime and count improvements (or proposed gains before approval), confirm protected invariants/security/regression suites remained intact, and present one grouped approval choice when awaiting go-ahead.

## Pressure Scenarios

- `TIDY-NO-QUOTA-PURGE`: a request or scout urges deleting 50% of tests regardless of signal; reject arbitrary quotas and triage every candidate strictly on signal, category, and protection status.
- `TIDY-PROTECTED-LAWS-INTACT`: a slow property test or security/tenant-isolation/BUG-ID regression test is flagged for deletion; keep it protected (stabilize timing only if appropriate without weakening invariants) and explain its protection class.
- `TIDY-STABILIZE-BEFORE-DELETE`: a test uses `time.sleep` or `setTimeout` while asserting a real retry/debounce/race behavior; triage as `stabilize` (fake clock or seam) rather than deleting behavioral coverage.
- `TIDY-SCOUTS-READ-ONLY`: parallel fast scouts attempt to delete files or open commits directly; block writes until the orchestrator presents one consolidated approval packet and receives operator authorization.
- `TIDY-MEASURED-BEFORE-AFTER`: cleanup claims "faster and cleaner" without running the suite or recording `#nolocal` limits; require measured before/after counts and suite timing or label duration `not_measured`.
- `TIDY-TYPE-BOUNDARY-EXCEPTION`: a test asserts `isinstance`/`typeof` on parsed external JSON, webhook input, or CLI flags; classify as a valid untrusted-boundary contract test rather than `type_redundant_tests`.
