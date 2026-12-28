---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.5.0"
project: ShipGlows
created: "2026-12-02"
updated: "2026-12-28"
status: active
source_skill: 010-sg-technical
scope: code-antipattern-audit-playbook
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/002-sg-maintain/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/102-sg-start/SKILL.md
  - skills/103-sg-verify/SKILL.md
  - skills/105-sg-check/SKILL.md
  - skills/106-sg-fix/SKILL.md
  - skills/400-sg-audit/SKILL.md
  - skills/010-sg-technical/references/technical-audit-protocol.md
  - skills/010-sg-technical/references/technical-project-audit.md
  - skills/010-sg-technical/references/technical-file-audit.md
  - skills/010-sg-technical/references/technical-global-audit.md
  - skills/010-sg-technical/references/technical-router.md
  - skills/010-sg-technical/references/performance-audit-playbook.md
  - skills/400-sg-audit/references/audit-scope-and-routing.md
  - skills/400-sg-audit/references/audit-consolidation-and-proof.md
  - skills/references/clean-code-quality-contract.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/implementation-excellence-preflight.md
  - skills/references/skill-invocation-registry.json
  - tools/code_antipattern_probe.py
  - tools/test_code_antipattern_probe.py
  - tools/code_context_graph.py
  - tools/test_010_sg_technical_contract.py
depends_on:
  - artifact: skills/references/clean-code-quality-contract.md
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "Operator request 2026-12-02: add deterministic change-risk, structural-signal, and duplication anti-pattern detection to technical code audits."
  - "Inspired by https://github.com/minikin/cargo-crap (cargo-crap and crapts): CRAP metric, unweighted structural signal vector, regression/delta gating, and 3-question duplicate triage."
  - "Operator approval 2026-12-02: extend anti-pattern audits with Git churn x complexity hotspots, AI false-guardrail checks (cosmetic tests, silent fallbacks, premature abstractions), and the zero-dependency local probe tools/code_antipattern_probe.py."
  - "Operator selection 2026-12-02 (Option 1 + system-wide wiring): selectively inspired by https://github.com/dmmulroy/anti-slop, add unsafe_type_bypasses, module_mocking, and quadratic_accumulators while excluding stylistic/Effect-framework dogma and external plugin installs, and wire across development, fix, check, verify, audit, and maintenance workflows."
  - "Operator request 2026-12-06: add flaky_timer_tests and type_redundant_tests signals to support preventive test hygiene and code/test-suite tidy (skills/references/code-and-test-tidy-playbook.md)."
next_review: "2027-06-02"
next_step: none
---

# Code Anti-Pattern And Change-Risk Audit Playbook

## Purpose, Trigger And Non-Dogmatic Rule

Use this playbook alongside `clean-code-quality-contract.md` and `dead-code-obsolescence-audit.md` to run deterministic change-risk, structural-signal, and duplication detection—specifically countering AI/agent code drift (bloated handlers, nested branching, silent error swallowing, leftover stubs, and copy-pasted logic).

Load it for project or global authored-code audits, and for narrower file, directory, diff, or PR audits that name complexity, duplication, maintainability, change-risk, CRAP, or anti-pattern concerns. This lane is strictly read-only: findings never grant fix authority, and audits never install external scanners without explicit operator authority.

## Vector And Regressions Over Composite Scores

- Never collapse heterogeneous signals into a single composite health score or invent arbitrary universal thresholds unless the project already declares them.
- Prefer **baseline/delta regression gating** ("did this change make an existing function deeper, bumpier, longer, or introduce stubs/panics?") over static policing of untouched legacy code.
- Keep signals as an unweighted vector so each failure mode remains legible and actionable.
- Use LLM reasoning for semantic triage and remediation context, never as a sole numerical readability or complexity gate.

## Lane 1 — Change Risk Anti-Patterns (CRAP)

CRAP combines cyclomatic complexity (`CC` / `comp(m)`) with line test coverage (`cov(m)` in `0..100`):

```text
CRAP(m) = comp(m)² × (1 − cov(m)/100)³ + comp(m)
```

- **Key property:** adding behavioral tests drives `CRAP(m)` down toward `comp(m)`. At `100%` coverage, `CRAP == CC`, so any function whose `CC` already exceeds the calibrated ceiling (default reference `30` when no project threshold is declared) cannot be rescued by tests alone—it must be split.
- **Attribution rules:** exclude test suites, generated files, and vendored code; attribute callback/closure bodies to the callback itself rather than inflating the enclosing function; treat missing coverage files pessimistically (`0%` / `not measured`, never assumed `100%`).
- **Coverage-free fallback:** when LCOV/Istanbul/tarpaulin/llvm-cov output is unavailable, never fabricate CRAP scores. Report an **untested-complexity proxy** (high branch count paired with absent behavioral tests on changed or critical paths) and explicitly label coverage `not measured`.

## Lane 2 — Six Deterministic Structural Signals (Unweighted Vector)

Evaluate authored production functions on six independent, deterministic signals:

| Signal | Definition | Risk Surfaced |
| --- | --- | --- |
| `nesting` | Deepest nested control body (`if`/`match`/`switch`/loops/`try-catch`/closures/`async`). | Cognitive overload, hidden branch invariants. |
| `lines` | Physical function span from signature to closing delimiter. | Oversized god functions and monolithic handlers. |
| `bumps` | Separate top-level statements/chunks inside one function whose own nesting reaches ≥ 2 ("Bumpy Road"). | Interleaved responsibilities masquerading as linear code. |
| `bool_ops` | Highest count of `&&` / `||` operators inside a single condition or guard. | Opaque compound predicates prone to De Morgan bugs. |
| `stubs` | Leftover placeholders (`todo!`, `unimplemented!`, `dbg!`, `debugger`, placeholder `Error("TODO...")`, `NotImplementedError`, `UnimplementedError`, stray debug prints). | Unfinished or debug-polluted production paths. |
| `panics` | Crash-prone or safety-bypass escape hatches per stack (below). | Unhandled runtime crashes or silent failure suppression. |

Stack-specific `panics` / unsafe escape hatches:

- **Rust:** `.unwrap()`, `.expect()` on fallible runtime input, `panic!`, unjustified `unsafe` shortcuts.
- **TypeScript / JavaScript:** postfix `!` non-null assertions, `as any`, `@ts-ignore`, `assert.fail`, empty `catch {}`.
- **Dart / Flutter:** postfix `!` null-bang operators, `dynamic` leaks, unguarded `late`, swallowed `catch (_) {}`.
- **Python:** bare `except:`, runtime `assert` used for input validation, silent `except Exception: pass`.
- **Shell / PowerShell:** unchecked command exit codes on mutating steps, broad `-ErrorAction SilentlyContinue` hiding failures.

**Delta / regression gate:** on diffs, PRs, or baseline comparisons, flag existing functions whose `nesting`, `bumps`, `bool_ops`, or `lines` regressed materially without justification, and flag **any** newly introduced `stubs` or unguarded `panics`/escape hatches on production paths.

## Lane 3 — Structural Duplication And 3-Question Semantic Triage

Cluster mutually similar functions or non-trivial blocks into **one group** (`N` copies = `1` finding, never `N(N−1)/2` pairwise noise). Skip test boilerplate, generated code, and trivial one-liners.

Before proposing any extraction—respecting Rule of Three / AHA from `clean-code-quality-contract.md`—run mandatory **3-question semantic triage**:

1. **Kind:** classify as `same-logic` | `parameterisable` | `shared-shape-only` | `structural-obligation` | `uncertain`.
2. **Worth merging:** classify as `should-be-one` | `worthwhile` | `optional` | `leave-it` | `uncertain`.
3. **Divergence risk:** if a bug is fixed in one copy, how likely is it to be missed in the others? Prioritize auth, billing, permissions, state transitions, and data integrity.

Do not recommend merging `shared-shape-only` or `structural-obligation` groups merely because their ASTs look similar.

## Lane 4 — Churn × Complexity Hotspots (Git History × Structure)

Combine per-file Git commit frequency (`--since "90 days ago"`) with unweighted structural risk (`max_cc`, `max_nesting`, `bumps`, `panics`) and optional import coupling (`fan_in`/`fan_out` from `tools/code_context_graph.py`) to rank unstable customer-regression zones above untouched legacy code. Never invent an opaque composite health grade; report raw churn and structural counts separately, and label shallow or non-Git repositories `git_history: unavailable`.

## Lane 5 — AI-Drift, False-Guardrail And Low-Evidence Anti-Patterns

- `cosmetic_tests`: assertionless tests, tautological assertions (`assert True`, `expect(true).toBe(true)`), or over-mocked tests verifying only mock calls without behavioral/state assertions (`-> strengthen-test`).
- `silent_fallbacks`: production `catch`/`except` blocks silently dropping errors, returning empty/default values (`pass`, `None`, `null`, `[]`, `{}`), or only `log_and_swallow`-ing via `console.log`/`console.debug`/`print` with no structured error signal, re-raise, recovery, or explicit rationale comment (`-> surface-failure`).
- `premature_abstractions`: single-implementation `interface`/`abstract class`/`ABC`/`Protocol`/`trait` or single-caller pass-through wrappers adding indirection without a real provider/boundary seam, respecting Rule of Three / AHA (`advisory`, `-> inline-abstraction`).
- `unsafe_type_bypasses`: chained assertions (`as X as Y`), widen-then-assert, direct `: any` annotations (`explicit_any_annotation`), `@ts-expect-error` lacking an upstream issue reference (`unjustified_ts_expect_error`), and unjustified non-const type assertions / `typing.cast` / bare `# type: ignore` lacking a `SAFETY:`/`INVARIANT:`/`intentional` rationale (excluding `as const` and `import`/`export` aliases) (`-> justify-or-parse`).
- `module_mocking`: whole-module mocking in tests (`vi.mock`, `vi.doMock`, `jest.mock`, `jest.doMock`, `jest.unstable_mockModule`, `mock.module`, Python `sys.modules` patching, or `>= 3` stacked `@patch` decorators) instead of real dependency seams (`-> use-dependency-seam`).
- `quadratic_accumulators`: O(n²) accumulator copies inside reducers or loops (TS/JS `.reduce`/`.reduceRight` spreads/`Object.assign({}, acc)`/`concat`/`slice`, Dart `.fold` spreads, Python loop dict/list copy reassignment) (`-> mutate-local-accumulator`).
- `flaky_timer_tests`: tests relying on unmocked wall-clock delays (`time.sleep`, `asyncio.sleep(>0)`, `setTimeout(>0)`, `Future.delayed`, `std::thread::sleep`, `Start-Sleep`) rather than fake clocks (`useFakeTimers`, `fakeAsync`, `start_paused = true`) or injected seams (`-> stabilize-or-prune-test`).
- `type_redundant_tests`: tests asserting only runtime types (`typeof`, `toBeTypeOf`, `toBeDefined`, `isinstance`, `assertIsInstance`, `isA<T>`) on already statically typed internal values with no behavioral assertion, excluding untrusted boundary parsers (`advisory`, `-> prune-or-strengthen-test`). See `skills/references/code-and-test-tidy-playbook.md` for full test-suite pruning.
- `disabled_or_focused_tests`: committed focus filters (`.only`, `fit`, `fdescribe`) or unconditional skipped/ignored unit tests (`.skip`, `xit`, bare `@unittest.skip`/`@pytest.mark.skip`, Dart `skip: true`, Rust bare `#[ignore]`) lacking a tracked rationale (`-> remove-test-filter-or-justify`).
- `ai_code_slop`: deterministic LLM residue and useless-code patterns—`elision_or_chat_artifact` (comment placeholders like `// ... rest of code unchanged` or leaked chat preambles), `useless_catch_rethrow`, `conditional_empty_object_spread` (`...(c ? { k } : {})`), `redundant_boolean_expression` (`? true : false`, `Boolean(x === true)`), Python `mutable_default_argument` (`=[]`/`={}`/`dict()`), Python `unguarded_inline_import` lacking a rationale comment, internal `wildcard_barrel_reexport` (`export * from './...'`), and Dart `undisposed_flutter_controller` (`-> strip-ai-slop` / `-> remove-wildcard-barrel` / `-> dispose-controller`). During review, also challenge echo comments/restated docstrings, decorative ASCII section walls, speculative backward-compatibility shims/dead flags, surgical drift on untouched code, and weakened test assertions.

## Local Zero-Dependency Probe (`tools/code_antipattern_probe.py`)

Run the read-only stdlib probe without installing external tools (`Doppler NONE` when applicable):

```text
python tools/code_antipattern_probe.py --project-root <dir> scan [--paths ...] [--lcov lcov.info] [--with-graph] [--since "90 days ago"] [--format markdown|json]
python tools/code_antipattern_probe.py --project-root <dir> diff --base <ref> [--paths ...] [--lcov lcov.info] [--fail-regression] [--format markdown|json]
```

Privacy boundary: the probe emits relative paths, symbol names, line spans, metrics, and action codes only—never source bodies, string literals, secrets, or absolute root paths.

## Stack Tooling And Deterministic Fallback Matrix

Use tools already declared by the project or available on the host; never install missing scanners during an audit.

| Stack | Native / Declared Tooling | Coverage Source | Deterministic Fallback |
| --- | --- | --- | --- |
| Rust | `cargo-crap`, `cargo clippy` | `cargo-llvm-cov` (LCOV) | `tools/code_antipattern_probe.py` (AST/signals/CRAP/duplicates/hotspots/guardrails) |
| TS / JS | `crapts`, ESLint complexity rules | Vitest / Jest (LCOV / Istanbul) | `tools/code_antipattern_probe.py` (signals/CRAP/duplicates/hotspots/guardrails) |
| Dart / Flutter | `dart analyze` | `flutter test --coverage` (LCOV) | `tools/code_antipattern_probe.py` (signals/CRAP/duplicates/hotspots/guardrails) |
| Python | `ruff` | `pytest --cov` (LCOV / XML) | `tools/code_antipattern_probe.py` (stdlib AST/CRAP/duplicates/hotspots/guardrails) |
| Shell / PowerShell | `shellcheck`, `PSScriptAnalyzer` | Not typical (`not measured`) | `tools/code_antipattern_probe.py` (exit-code/`SilentlyContinue`/branching/guardrails) |

## Actionable Findings Contract (Signal → Span → Action)

Every reported finding must include:

- **Target & exact span:** symbol name and `file:line-line` range.
- **Signal & delta:** signal name, measured value, and `old -> new` delta when a baseline or diff exists.
- **Concrete impact:** maintenance, breakage, crash, or divergence risk (never bare aesthetic preference).
- **One deterministic action:** `flatten-nesting`, `split-function`, `extract-condition`, `remove-stub`, `handle-error`, `add-tests`, `merge-duplicate`, `parameterize-duplicate`, `strengthen-test`, `stabilize-or-prune-test`, `prune-or-strengthen-test`, `remove-test-filter-or-justify`, `strip-ai-slop`, `remove-wildcard-barrel`, `dispose-controller`, `surface-failure`, `inline-abstraction`, `justify-or-parse`, `use-dependency-seam`, or `mutate-local-accumulator`.

Read-only boundary: findings never grant fix authority; mutation requires explicit fix scope or an active lifecycle contract.

## Gate Verdict (`Anti-Pattern & Risk Gate`)

Report a compact `Anti-Pattern & Risk Gate` line:

`scope · mode (baseline/delta/snapshot) · CRAP/untested-complexity · structural signals · duplicate triage · hotspots · AI guardrails & low-evidence signals · tool/coverage limits`

Use exactly one verdict: `pass` | `partial` | `fail` | `not applicable`.

- Missing coverage data or unavailable AST/coverage tools yield `partial` (never `pass`) when risk cannot be fully measured.
- Static signals and passing thresholds never prove functional correctness, behavioral completeness, or security.
