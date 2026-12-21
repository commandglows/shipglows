---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "ShipGlows"
created: "2026-12-21"
created_at: "2026-12-21 14:30:00 UTC"
updated: "2026-12-21"
updated_at: "2026-12-21 21:05:25 UTC"
status: active
source_skill: 100-sg-spec
source_model: "unknown"
scope: feature
owner: "Diane"
user_story: "En tant qu'opératrice et agent IA travaillant sur l'écosystème ShipGlows, je veux un référentiel unique généré automatiquement de toutes les briques partagées, contrats et consommateurs inter-dépôts, afin d'éviter toute duplication et de mesurer l'impact avant toute modification."
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - "tools/shared_capabilities.py"
  - "tools/check_pins.py"
  - "tools/codebase-mcp/server.py"
  - "cli/shipglows.sh"
  - "cli/windows/shipglows.ps1"
  - "cli/windows/shipglows-devserver.ps1"
  - "cli/windows/ShipGlows.RuntimeFiles.json"
  - "cli/contract/schema_catalog.py"
  - "cli/contract/runner.py"
  - "skills/references/shared-capabilities-reuse-gate.md"
  - "skills/references/private-data-repo-contract.md"
  - "skills/references/implementation-excellence-preflight.md"
depends_on:
  - artifact: "skills/references/private-data-repo-contract.md"
    artifact_version: "2.2.0"
    required_status: active
  - artifact: "skills/references/zone-memory-and-impact-gate.md"
    artifact_version: "1.3.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-21 ecosystem audit across 6 shared engines (115+ Dart/TS/contract capabilities) and consumer repos: no unified cross-ecosystem catalog, no Build-vs-Reuse Gate, no cross-repo impact analysis, duplicate shipglows_window across app-engine and window-engine."
  - "Operator approval 2026-12-21 (Temps 1): build auto-generated registry and agent reuse gate in shipglows Core + first generation in shipglows-private, reusing existing CLI/infra bricks, leaving shipglows_app untouched for Temps 2."
next_step: "Local closure only"
---

# Spec: Shared Capabilities Registry & Build-vs-Reuse Gate

## Title

Shared Capabilities Registry & Build-vs-Reuse Gate (Temps 1 — `shipglows` Core + `shipglows-private`)

## Status

implemented

## User Story

En tant qu'opératrice et agent IA travaillant sur l'écosystème ShipGlows, je veux un référentiel unique généré automatiquement de toutes les briques partagées, contrats et consommateurs inter-dépôts, afin d'éviter toute duplication et de mesurer l'impact avant toute modification.

## Minimal Behavior Contract

`tools/shared_capabilities.py` scans sibling shared-engine and consumer Git repositories from real manifests (`pubspec.yaml`, `package.json`, `pyproject.toml`, `shared/`, `contracts/`, and optional `shipglows.capabilities.json` sidecar) and writes a portable, secret-free `registry.json` (`schema_version: 1`) plus a human-readable `index.md` into `$SHIPGLOWS_PRIVATE_DATA_DIR/capabilities/`. It reuses `cli/private_data.py`, `tools/check_pins.py`, `tools/semantic_rank.py`, and `cli/contract/` redaction/envelope infrastructure. Read-only commands (`search`, `impact`, `show`, `audit`) answer capability lookup, cross-repo blast radius, and DRY drift questions across CLI (Windows/Unix), contract catalog (`schema`/`run`/`mcp`), and Codebase MCP. Invalid manifests, escaping symlinks, missing private-data write permissions, or secrets fail loudly without partial writes.

## Success Behavior

- Preconditions: A workspace containing sibling engine/consumer Git repositories (for `sync`), or an existing generated `registry.json` (for read-only commands).
- Trigger: `shipglows capabilities sync|search|impact|show|audit` or MCP `shared_capabilities_search` / `shared_capabilities_impact`.
- User/operator result: Accurate, ranked bilingual FR/EN capability matches, cross-repo impact trees with pin drift states, and DRY drift findings (duplicates, orphan engines, unused capabilities, contract mirror drift, missing `stack.json`).
- System effect: `sync` atomically updates `capabilities/registry.json` and `capabilities/index.md` inside the configured private data directory after validating the `capabilities` manifest namespace allows `write`. Read-only subcommands write nothing.
- Success proof: Unit/contract tests pass on synthetic fixtures, live `sync --check` exits `0`, `private_data.py doctor` passes, and live smoke queries match real engines/consumers.
- Silent success: not allowed; `sync` reports counts and status, `--check` exits `1` on drift, and lookup misses return structured empty matches or nonzero on unknown capability IDs.

## Error Behavior

- Expected failures: missing workspace/registry, unconfigured or read-only `capabilities` private-data namespace, invalid YAML/JSON manifests or sidecar, escaping symlinks, path traversal, Windows-incompatible output paths, detected secret values, duplicate capability ambiguity in `impact`/`show` (reported with all matches + warning rather than guessing).
- User/operator response: clear redacted message and nonzero exit code (wrapped into the unified CLI envelope when `--envelope` is passed).
- System effect: atomic temp-file replacement ensures no partial `registry.json`/`index.md` on failure; read-only commands never mutate disk.
- Must never happen: absolute host paths (`C:\...`, `/home/...`) or credentials persisted in `registry.json`/`index.md`; writes to `shipglows_app` or any engine/product repo; hand-editing required to stay accurate; modifying the closed 31-record DevServer `cli-capabilities.v1` snapshot.
- Silent failure: not allowed; errors surface explicitly and fail closed where safety/manifest invariants apply.

## Problem

ShipGlows already maintains 6 shared engines and 115+ reusable Dart, TypeScript/Astro, analyzer plugin, and cross-language contract packages, yet neither agents nor `shipglows_app` have a unified machine-readable view of them. Existing docs (`CATALOG.md`) cover only Flutter packages inside one engine and are not queried before coding, cross-repo blast radius is invisible, and duplicate packages/engines go unnoticed until manual audits.

## Solution

Add a single zero-dependency stdlib generator and query CLI (`tools/shared_capabilities.py`) reusing `cli/private_data.py`, `tools/check_pins.py`, `tools/semantic_rank.py`, and `cli/contract/`, store the generated output in the private data repo (`capabilities/registry.json` + `index.md`) with standing read-only access, expose read-only MCP/CLI-contract entrypoints, and wire a budget-safe Build-vs-Reuse Gate reference into spec, scaffold, preflight, context, and start skills.

## Scope In

- `shipglows` repo: spec, living capability spec, `skills/references/shared-capabilities-reuse-gate.md`, `private-data-repo-contract.md` standing read-only exception, `tools/shared_capabilities.py`, dynamic engine merge helper in `tools/check_pins.py`, CLI dispatch (`shipglows.sh`, `shipglows.ps1`, `shipglows-devserver.ps1`, `ShipGlows.RuntimeFiles.json`), `cli/contract/` (`schema_catalog.py`, `runner.py`), `tools/codebase-mcp/server.py` (2 read-only tools), budget-safe skill wiring, synthetic tests, and technical docs alignment.
- `shipglows-private` repo: add `capabilities` namespace (`read`/`write`, `durable`) in `.shipglows-private-data.json` and run first live `sync`.

## Scope Out

- Any edit inside `shipglows_app` (deferred to Temps 2).
- Any edit, cleanup, or deduplication inside shared engine or product repos (e.g., removing `shipglows-window-engine` remains a separate operator decision).
- Git push, CI triggers, deployments, or changing the 31-record `shipglows.cli-capabilities.v1` DevServer snapshot.

## Constraints

- 100% Python stdlib; zero new dependencies.
- Preserve existing skill character caps and frozen `skill_activation_budget.py --scenarios` ceilings.
- Reuse existing ShipGlows CLI/infra modules directly (no duplicate ranker, pin parser, or private-data config loader).
- Portable repo-relative POSIX paths only in generated artifacts; zero absolute host paths, zero credentials, strict containment.
- Windows PowerShell 5.1 / Unix parity for CLI dispatch.
- SLI / SLO / SLA: None, because local offline developer CLI/MCP tool with no external SLA; deterministic `sync --check` and fast offline read-only queries (`verify_remote=False`).

## Dependencies

- Runtime: Python 3 stdlib, `cli/private_data.py`, `tools/check_pins.py`, `tools/semantic_rank.py`, `cli/contract/redaction.py`, `cli/contract/path_confinement.py`, `cli/contract/cli_bridge.py`.
- Document contracts: `skills/references/private-data-repo-contract.md` (2.2.0), `skills/references/zone-memory-and-impact-gate.md` (1.3.0).
- Metadata gaps: None.

## Invariants

- Manifests are the sole source of truth; generated `registry.json` and `index.md` are never hand-edited.
- Zero absolute host paths or secret values appear in `registry.json` or `index.md`.
- Symlinks escaping the workspace/output root and traversal paths (`..`, absolute, ADS, Windows reserved names) are rejected.
- `capabilities/` shares `projects/` standing read-only exception; writes still require explicit manifest `write` permission and approval.
- `s capabilities` (closed 31-record DevServer snapshot) remains untouched; `shipglows capabilities` owns the shared capabilities registry CLI.
- Protected executable law & proof boundary: `tools/test_shared_capabilities.py` verifies portability (no absolute paths), secret rejection, symlink/traversal rejection, atomic `--dry-run`/`--check`, duplicate/orphan/mirror-drift detection, and `check_pins.py` dynamic fallback; live GitHub remote sync (`ls-remote`) and Temps 2 `shipglows_app` UI/runner integration remain outside this proof boundary.

## Links & Consequences

- Upstream systems: engine manifests (`pubspec.yaml`, `package.json`, `pyproject.toml`, `shared/`, `contracts/`, optional `shipglows.capabilities.json`), consumer manifests and `engine-refs`, `shipglows-private/.shipglows-private-data.json`.
- Downstream systems: `tools/check_pins.py`, `cli/contract/` (`schema`, `run`, `mcp`), `tools/codebase-mcp/server.py`, skills (`implementation-excellence-preflight`, `100-sg-spec`, `306-sg-scaffold`, `102-sg-start`, `301-sg-context`), the Temps 2 `shipglows_app` consumer and the 14 additional skill engines covered by `tools/test_shared_capabilities_contract.py`.
- Cross-cutting checks: security (redaction, symlink/traversal confinement, credential-stripped Git remotes), Windows/Unix parity, skill context budgets, metadata lint, activation graph.

## Documentation Coherence

- Align `skills/references/private-data-repo-contract.md`, `shipglows_data/technical/code-docs-map.md`, `shipglows_data/technical/runtime-cli.md`, `shipglows_data/technical/codebase-mcp.md`, `tools/codebase-mcp/README.md`, `tools/codebase-mcp/TIPS.md`, `shipglows_data/technical/architecture.md`, and `CHANGELOG.md`.

## Edge Cases

- Multiline YAML folded/literal descriptions (`>`, `>-`, `|`) in `pubspec.yaml`.
- Root workspace umbrellas (`_app_engine_flutter`, monorepo root with `workspaces`) must be skipped; demos/examples/galleries/fixtures tagged `is_demo: true` and excluded from default `search`.
- Same package name exported by multiple engines (e.g. duplicate window package): flagged in `audit`, all matches surfaced in `impact` with warning.
- Credential-bearing Git remote URLs: stripped to `owner/repo` only (never raw URL).
- Absent private registry: `check_pins.py` falls back silently to `ENGINE_DIR_TO_REPO`; `search`/`impact` with `--workspace` scan read-only on the fly; without either, fail with a clear recovery message.
- Contract mirror files (`contract/*.json` vs `app-engine/shared/<name>/*.json`): SHA-256 comparison reports `in_sync` vs `drifted`.

## Implementation Tasks

- [x] Task 1: Create spec, living capability spec, reuse-gate doctrine reference, and update `private-data-repo-contract.md`.
- [x] Task 2: Implement `tools/shared_capabilities.py` and integrate dynamic registry discovery in `tools/check_pins.py`.
- [x] Task 3: Wire `shipglows capabilities` CLI (`shipglows.sh`, `shipglows.ps1`, `shipglows-devserver.ps1`, `ShipGlows.RuntimeFiles.json`), `cli/contract/` (`schema_catalog.py`, `runner.py`), and 2 read-only tools in `tools/codebase-mcp/server.py`.
- [x] Task 4: Wire budget-safe pointers to `shared-capabilities-reuse-gate.md` into `implementation-excellence-preflight.md`, `spec-intake-and-investigation.md`, `scaffold-discovery-playbook.md`, `implementation-and-proof.md`, `301-sg-context/SKILL.md`, and `skill-invocation-registry.json`.
- [x] Task 5: Write synthetic test suites (`test_shared_capabilities.py`, `test_shared_capabilities_contract.py`) and extend `test_codebase_mcp_security.py`.
- [x] Task 6: Align technical docs and `CHANGELOG.md`.
- [x] Task 7: Add `capabilities` namespace to `shipglows-private/.shipglows-private-data.json`, generate first live `registry.json` + `index.md`, verify `doctor`, `sync --check`, and read-only queries.
- [x] Task 8: Run full verification suite and commit locally on `main` in both repos (no push).

## Acceptance Criteria

- [x] AC 1: `sync` generates schema v1 `registry.json` and `index.md` covering Dart/Flutter, TS/Astro, Python, analyzer plugins, contracts, optional declarative sidecars, cross-repo consumers, pin drift states, and DRY audit metrics, with zero absolute host paths or secrets.
- [x] AC 2: `search`, `impact`, `show`, and `audit` work offline and read-only, supporting FR/EN queries and reporting transitive intra-engine + cross-repo impact and duplicate warnings.
- [x] AC 3: `shipglows capabilities` works across Unix/Windows dispatch, exposes 3 read-only operations in `cli/contract/`, and exposes 2 read-only tools in `tools/codebase-mcp/server.py` (24 total).
- [x] AC 4: `check_pins.py` dynamically merges valid engines from the registry while keeping `ENGINE_DIR_TO_REPO` as safe fallback.
- [x] AC 5: All targeted unit/contract/security tests, metadata lint, activation graph audit, budget audits, reference anchor lint, antipattern/security probes, and zone-memory check pass.
- [x] AC 6: Live `shipglows-private/capabilities/` registry is generated, idempotent (`sync --check` exits 0), passes `private_data.py doctor`, surfaces real capabilities (`>= 110` across 6 engines) and known duplicate/orphan findings.

## Capability Delta

- Capability: `shared-capabilities-registry` (`shipglows_data/workflow/specs/capabilities/shared-capabilities-registry.md`)

## ADDED Requirements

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

## MODIFIED Requirements

None

## REMOVED Requirements

None

## Test Strategy

- Unit: `tools/test_shared_capabilities.py` (synthetic fixtures for parsing, graph, search, impact, audit, safety, dynamic `check_pins` merge).
- Integration: `tools/test_shared_capabilities_contract.py` (CLI/contract/MCP/doctrine parity) and `tools/test_codebase_mcp_security.py`.
- Property / Invariant: absolute-path prohibition, symlink escape rejection, traversal rejection, secret redaction, idempotent `sync --check`.
- Manual: live read-only smoke queries on generated `shipglows-private/capabilities/registry.json`.

## Test Contract

### Surface

- Stack/surface: Python CLI, MCP stdio server, skill doctrine/references
- Primary proof mode: automated_tests
- Proof order (if applicable): unit/contract -> metadata/budget/graph lint -> live sync + read-only smoke queries

### Manual checklist

- Needed: no

### Required evidence stack

- Automated / unit / integration checks: `python3 -m unittest tools.test_shared_capabilities tools.test_shared_capabilities_contract tools.test_check_pins tools.test_cli_contract tools.test_codebase_mcp_security tools.test_private_data_capability tools.test_zone_memory`
- Agent-run browser proof: None, because CLI/MCP/doctrine scope.
- Auth/session proof (`sg-auth-debug`): None, because offline local tooling.
- Contract/integration proof: `shipglows_metadata_lint.py`, `skill_invocation_check.py --audit-graph`, `skill_budget_audit.py`, `skill_activation_budget.py --scenarios`, `reference_anchor_lint.py`, `code_antipattern_probe.py diff`, `security_pattern_probe.py diff`, `zone_memory check`.
- Provider evidence: None, because no external provider calls.
- Device-native proof: None, because no mobile/desktop UI surface.

## Risks

- Security impact: yes, mitigated by strict symlink/traversal confinement, credential-stripped Git remotes, `cli.contract.redaction` checks, zero absolute paths in persisted registry, and private-data namespace write gating.
- Product/data/performance risk: offline local scans skip `SKIP_DIRS` and remote Git calls; `shipglows_app` and engine repos stay strictly read-only.

## Execution Notes

- Read first: `cli/private_data.py`, `tools/check_pins.py`, `tools/semantic_rank.py`, `cli/contract/schema_catalog.py`, `tools/codebase-mcp/server.py`.
- Validate with: commands listed under Test Contract.
- Stop conditions: budget regression on frozen scenarios, broken `cli-capabilities.v1` closed snapshot, or unexpected pre-existing private-data doctor failure.

## Open Questions

None

## Skill Run History

| Date UTC | Skill | Model | Action | Result | Next step |
|----------|-------|-------|--------|--------|-----------|
| 2026-12-21 14:30:00 UTC | 100-sg-spec | unknown | Created spec for shared-capabilities-registry-and-reuse-gate | ready | /102-sg-start |
| 2026-12-21 14:36:00 UTC | 102-sg-start | unknown | Implemented CLI/contract/MCP/skill reuse gate + first live sync (6 engines, 134 capabilities) | 72/72 tests OK; lint/graph/budget/security green | Temps 2 (`shipglows_app`) on demand |
| 2026-12-21 21:05:25 UTC | 900-shipglows-core | gpt-6.3-astra | Temps 3 conditional reuse and impact gates | 14 engines wired, public wrappers unchanged | Local closure |

## Current Chantier Flow

- `sg-spec`: done, implemented spec recorded.
- `sg-ready`: bypassed under operator-approved plan.
- `sg-start`: done, Temps 1 implemented locally on `main`.
- `sg-verify`: done locally (72/72 tests, metadata lint, graph, budgets, anchor lint, security probe 0 findings, zone memory attention/0 blocking, live sync/check/queries).
- `sg-end`: ready for local closure (no push requested).
- `sg-ship`: not requested (local commits only).

Temps 2 (`shipglows_app` integration) and Temps 3 (skill routing) implemented locally. No publication requested.
