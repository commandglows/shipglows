---
artifact: capability_spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-21"
updated: "2026-12-21"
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

## Change History

| Date | Change spec | Operation | Requirement | Reason |
|------|-------------|-----------|-------------|--------|
| 2026-12-21 | shared-capabilities-registry-and-reuse-gate | ADDED | Auto-generated manifest-backed registry; Build-vs-Reuse and cross-repo impact gates; Standing read-only access with gated writes | Initial Temps 1 delivery. |
