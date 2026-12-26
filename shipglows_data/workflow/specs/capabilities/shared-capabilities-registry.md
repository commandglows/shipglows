---
artifact: capability_spec
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-21"
updated: "2026-12-26"
status: active
source_skill: 100-sg-spec
scope: capability-shared-capabilities-registry
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shared_capabilities.py
  - tools/check_pins.py
  - tools/codebase-mcp/server.py
  - skills/references/shared-capabilities-reuse-gate.md
  - skills/references/private-data-repo-contract.md
  - skills/references/audit-cadence-matrix.json
  - skills/references/health-dimensions.json
  - cli/contract/schema_catalog.py
  - cli/contract/runner.py
  - cli/windows/shipglows.ps1
depends_on: []
supersedes: []
evidence:
  - "Created alongside shared-capabilities-registry-and-reuse-gate.md (2026-12-21)."
next_step: none
---

# Capability: shared-capabilities-registry

## Purpose

Provide one auto-generated, portable, secret-free registry of ShipGlows shared engines, packages, analyzer plugins, cross-language contracts, declarative central services, and cross-repo consumers so agents and downstream tools reuse existing capabilities and assess cross-repo impact before changing shared code. Authority in force: `skills/references/shared-capabilities-reuse-gate.md`.

## Requirements

### Requirement: Auto-generated manifest-backed registry

The system SHALL generate `capabilities/registry.json` (`schema_version: 1`) and `capabilities/index.md` solely from repository manifests and optional validated `shipglows.capabilities.json` sidecars, storing only repo slugs and repo-relative POSIX paths with zero secrets or absolute host paths.

#### Scenario: Running sync on a workspace

- **WHEN** `shipglows capabilities sync` runs against a valid workspace and authorized output directory
- **THEN** it atomically writes `registry.json` and `index.md` without modifying any engine or consumer repository
- **AND** re-running `sync --check` immediately afterwards exits `0`

### Requirement: Build-vs-Reuse and cross-repo impact gates

Agents SHALL query `shared_capabilities_search` (or `shipglows capabilities search`) before designing or scaffolding reusable UI, services, domain cores, Astro modules, or contracts, and `shared_capabilities_impact` (or `shipglows capabilities impact`) before editing shared engine packages.

#### Scenario: Editing a shared package consumed by multiple repos

- **WHEN** an operator or agent queries impact for a shared capability
- **THEN** direct and transitive intra-engine dependents, cross-repo consumers, pin drift states, and duplicate-engine warnings are returned read-only

### Requirement: Standing read-only access with gated writes

The `capabilities/` namespace (`registry.json`, `index.md`) SHALL share the standing read-only ambient context exception of `projects/` inside the private data repo, while writes remain gated on manifest `write` permission and explicit approval.

#### Scenario: Writing into a private data repo lacking write permission

- **WHEN** `sync` targets a private data directory whose `.shipglows-private-data.json` omits `capabilities` or removes `write`
- **THEN** `sync` refuses with a nonzero exit code and leaves the directory untouched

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

## Change History

| Date | Change spec | Operation | Requirement | Reason |
|------|-------------|-----------|-------------|--------|
| 2026-12-21 | shared-capabilities-registry-and-reuse-gate | ADDED | Auto-generated manifest-backed registry; Build-vs-Reuse and cross-repo impact gates; Standing read-only access with gated writes | Initial Temps 1 delivery. |
| 2026-12-26 | shared-engines-mechanical-quality-audit-and-cadence | ADDED | Mechanical shared-engine quality audit; Dedicated shared-engines audit cadence outside Cockpit dimensions | Cross-plane quality guardrails, additive health schema, and 90-day cadence. |
