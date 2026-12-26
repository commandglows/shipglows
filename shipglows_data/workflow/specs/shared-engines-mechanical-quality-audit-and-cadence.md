---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "ShipGlows"
created: "2026-12-26"
updated: "2026-12-26"
status: active
source_skill: 900-shipglows-core
scope: coherence
owner: "Diane"
user_story: "En tant qu'opératrice et agent IA travaillant sur l'écosystème ShipGlows, je veux une détection mécanique des dérives qualité sur les moteurs partagés et une cadence de revue dédiée séparée des scores individuels du Cockpit, afin de prévenir les régressions inter-produits sans casser la compatibilité ni alourdir l'activation de base des skills."
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - "tools/shared_capabilities.py"
  - "cli/contract/schema_catalog.py"
  - "cli/contract/runner.py"
  - "cli/windows/shipglows.ps1"
  - "skills/references/audit-cadence-matrix.json"
  - "skills/references/health-dimensions.json"
  - "skills/references/shared-capabilities-reuse-gate.md"
  - "skills/400-sg-audit/references/audit-scope-and-routing.md"
  - "tools/test_shared_capabilities.py"
  - "tools/test_shared_capabilities_contract.py"
  - "tools/test_audit_cadence_status.py"
  - "tools/test_health_dimensions_contract.py"
  - "tests/windows/stack-scan-2026-guardrails.ps1"
depends_on:
  - artifact: "skills/references/shared-capabilities-reuse-gate.md"
    artifact_version: "1.0.0"
    required_status: active
  - artifact: "shipglows_data/workflow/specs/capabilities/shared-capabilities-registry.md"
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-26: Diane approved the two-stage coherence plan keeping shared-engines in cadence_domains_without_dimension so per-product Cockpit scores stay accurate and shipglows_app remains unchanged."
  - "2026-12-26: Twin read-only consolidation thread (14 parallel Flutter adversarial reviews across 103 bricks) was still running at build start; rule table in tools/shared_capabilities.py is structured declaratively so recurring findings can be added cleanly later without schema churn."
next_step: "Local closure only"
---

# Spec: Shared-Engines Mechanical Quality Audit & Cadence

## Title

Shared-Engines Mechanical Quality Audit & Cadence (`900-shipglows-core`, cross-plane `coherence`)

## Status

implemented

## Coherence Impact Map (`system-coherence.md`)

1. **Operator trigger & observable DX outcome**: Cross-plane `/shipglows core build` request approved by Diane on 2026-12-26. `shipglows capabilities audit` detects Flutter 3.47–3.50 deprecations/blockers, reliability/security pitfalls, design/hygiene gaps, Dart SDK drift, and archived engines on disk, publishing additive `quality_alerts`, `package_health`, and `engine_health` JSON summaries (plus optional `--engine` / `--severity` / `--category` filters) while keeping strict `schema_version: 1` compatibility. `skills/references/audit-cadence-matrix.json` adds a dedicated `shared-engines` cadence domain (`max_age_days: 90` + event triggers) kept outside per-product Cockpit dimensions, and `shared-capabilities-reuse-gate.md` documents the lightweight read-only domain-batch adversarial review procedure.
2. **Canonical owner planes & integration owner**: Integration owner `900-shipglows-core`.
   - **Runtime plane**: `tools/shared_capabilities.py`, `cli/contract/schema_catalog.py`, `cli/contract/runner.py`, `cli/windows/shipglows.ps1`.
   - **Agent behavior plane**: `skills/references/shared-capabilities-reuse-gate.md` (already on-demand leaf, zero new skill, zero `SKILL.md` edit, zero base activation cost).
   - **Governance plane**: `skills/references/audit-cadence-matrix.json`, `skills/references/health-dimensions.json`, `skills/400-sg-audit/references/audit-scope-and-routing.md`, `shipglows_data/technical/runtime-cli.md`, `shipglows_data/technical/code-docs-map.md`, this spec, and the living capability spec.
3. **Secondary consumers**:
   - `shipglows_app` (outside Core edit scope): reads `registry.json` (`schema_version: 1`, `< 5 MB`, nesting depth `<= 8`, zero host paths/secrets) and `health-dimensions.json` (exact 14 `dimensions` tuples preserved).
   - `400-sg-audit`, `010-sg-technical`, `002-sg-maintain`, `900-shipglows-core` (load `shared-capabilities-reuse-gate.md` on demand only).
   - `cli/contract/` (`schema`, `run`, thin MCP server) exposing read-only `capabilities.audit` with optional `engine`, `severity`, `category` filters.
4. **Exact proof per affected plane**:
   - **Runtime**: `python -m unittest tools.test_shared_capabilities tools.test_shared_capabilities_contract tools.test_cli_contract`, managed `pwsh` `tests/windows/stack-scan-2026-guardrails.ps1`, and read-only live smoke scan of sibling workspace (`--workspace C:\Users\Diane\ShipGlows --format json`, verifying size, depth `<= 6`, portability, and zero secrets).
   - **Agent behavior**: `python tools/skill_budget_audit.py --skills-root skills --catalog all --discovery-mode implicit --format markdown`, `python tools/skill_activation_budget.py --scenarios`, `python tools/reference_anchor_lint.py`, and `python tools/skill_invocation_check.py --audit-graph`.
   - **Governance**: `python -m unittest tools.test_audit_cadence_status tools.test_health_dimensions_contract` and `python tools/shipglows_metadata_lint.py` on created/updated Markdown files.
   - **Cross-cutting**: `code_antipattern_probe.py diff`, `security_pattern_probe.py diff`, and pre-commit read-only adversarial review.
5. **Docs, help, packaging, install/reload & active-runtime consequences**:
   - Zero new skill, zero edits to `SKILL.md` / `AGENT.md` / `CLAUDE.md`, zero change to `ShipGlows.RuntimeFiles.json` (`shared_capabilities.py` and `shipglows.ps1` are already declared).
   - `runtime-cli.md` and `code-docs-map.md` updated to describe the additive quality audit fields and optional filters.
   - Existing active sessions read the updated reference on next on-demand load.
6. **Explicit non-impacted planes**:
   - **Distribution**: `plugins/shipglows/`, installers, and skill-sync scripts are unchanged because no skill, runtime file list, or plugin bundle changed.
   - **`shipglows_app` & shared engine repositories**: strictly outside Core mutation boundary (read-only verification only).

## Scope In

- Additive mechanical quality rules & summaries in `tools/shared_capabilities.py` (`schema_version: 1`, `quality_alerts`, `package_health`, `engine_health`, `stats` counters, optional `--engine` / `--severity` / `--category` audit filters).
- Matching Flutter 3.47–3.50 deprecation rules in `cli/windows/shipglows.ps1` (`Get-SgStackFlutterChecks`) and `tests/windows/stack-scan-2026-guardrails.ps1`.
- Optional `engine`, `severity`, `category` filter schema in `cli/contract/schema_catalog.py` and forwarding in `cli/contract/runner.py`.
- `shared-engines` cadence domain (`max_age_days: 90` + event triggers) in `skills/references/audit-cadence-matrix.json`, declared in `cadence_domains_without_dimension` of `skills/references/health-dimensions.json`, aligned in `tools/test_health_dimensions_contract.py` and `skills/400-sg-audit/references/audit-scope-and-routing.md`.
- Lightweight read-only domain-batch adversarial review procedure in `skills/references/shared-capabilities-reuse-gate.md`.
- Comprehensive synthetic tests and technical docs alignment (`runtime-cli.md`, `code-docs-map.md`).

## Scope Out

- Any edit inside `shipglows_app`, `shipglows-private`, or any shared engine repository.
- Any new skill or edit to `SKILL.md`, `AGENT.md`, or `CLAUDE.md`.
- Branches, worktrees, PRs, CI triggers, or `git push`.

## Decision Record

- **Where `shared-engines` lives**: Placed in `cadence_domains_without_dimension` in `skills/references/health-dimensions.json` (alongside `workflow-tidy`). Rationale: shared engines govern the cross-repo portfolio rather than an individual product Cockpit card, and keeping the 14 `dimensions` tuples identical preserves immediate compatibility with `shipglows_app/runner/test/health/dimensionCatalog.test.ts`.
- **Extensibility for twin consolidation thread**: The rule table (`QUALITY_RULES`) and category/severity enums are declarative and cleanly extensible once the 14 parallel Flutter adversarial reviews complete.
- **Pre-commit adversarial review resolution (2026-12-26)**: Read-only review caught a key-name mismatch against `shipglows_app`'s live `sharedCapabilitiesReader.ts`. Added backward-compatible alias keys (`rule` on alerts; `critical_count`, `warning_count`, `alert_count`, `packages_without_tests_count`, `packages_without_readme_count` on `engine_health`; `critical_quality_alert_count`, `warning_quality_alert_count` on `stats`) keeping `schema_version: 1` and max depth `5`. Also gated `.valueOrNull` on Riverpod context, tightened `.deleteAll(` to same-file secure-storage context, replaced chained regex comment stripping with a single-pass comment/string lexer in both Python and PowerShell (`-cmatch` + aligned `flutter-legacy-js-interop` `error` severity), handled unreadable READMEs as `None`, validated dict keys and Windows NTFS junctions, and fixed range SDK parsing (`>=3.10.0 <4.0.0`) caught on the live scan.

## Capability Delta

- Capability: `shared-capabilities-registry` (`shipglows_data/workflow/specs/capabilities/shared-capabilities-registry.md`)

## ADDED Requirements

### Requirement: Mechanical shared-engine quality audit

`shipglows capabilities audit` SHALL run deterministic, read-only, comment-stripped quality checks across non-demo shared-engine packages (Flutter 3.47–3.50 deprecations/blockers, reliability/security pitfalls, raw colors outside `shipglows_theme`, missing tests/README, malformed summaries, Dart SDK constraint missing/drift, and archived engines on disk) and expose additive `quality_alerts`, `package_health`, and `engine_health` structures under `schema_version: 1` with zero absolute host paths, zero secrets, max JSON nesting depth `<= 6`, and optional `--engine`, `--severity`, and `--category` filters.

#### Scenario: Running audit with additive health summaries and filters

- **WHEN** `shipglows capabilities audit --format json` runs with or without `--engine`, `--severity`, or `--category`
- **THEN** all existing `stats` and `audit` keys remain intact with `schema_version: 1`
- **AND** `quality_alerts`, `package_health`, and `engine_health` contain only repo-relative POSIX paths, capped file samples (`<= 10`), and filtered counters matching the requested filters

### Requirement: Dedicated shared-engines audit cadence outside Cockpit dimensions

`skills/references/audit-cadence-matrix.json` SHALL declare the `shared-engines` domain (`max_age_days: 90` plus stack-playbook, major SDK, package add/remove, and critical mechanical alert triggers), and `skills/references/health-dimensions.json` SHALL list `shared-engines` in `cadence_domains_without_dimension` while preserving the 14 per-product Cockpit dimensions unchanged.

#### Scenario: Checking cadence alignment and health dimensions contract

- **WHEN** `tools/test_health_dimensions_contract.py` and `tools/test_audit_cadence_status.py` run
- **THEN** `shared-engines` resolves as a valid cadence domain (current/overdue/event-triggered)
- **AND** `health-dimensions.json` maps every cadence domain exactly once without altering the 14 published Cockpit dimensions

## MODIFIED Requirements

None

## REMOVED Requirements

None
