---
artifact: capability_spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-19"
updated: "2026-12-19"
status: active
source_skill: 104-sg-end
scope: capability-living-brand-platform
owner: Diane
confidence: medium
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [skills/references/business-context-mesh.md, shipglows_app/app]
depends_on: []
supersedes: []
evidence: ["2026-12-19 local contract tests, Flutter interaction checks and rendered review recorded in living-brand-platform.md"]
next_step: "none"
---

# Capability: living-brand-platform

## Purpose

Give agents and operators a project-specific view of audience, need, promise, voice and proof. Existing documents remain authoritative. Optional capability topics connect marketing questions to product evidence and proposed learning signals. Agreement on a declared stage does not authorize publication.

## Requirements

### Requirement: Evidence-aware brand brief
The project brief MUST derive from current governed sources and retain uncertainty.

#### Scenario: Contradictory claims
- **WHEN** messages and capability stages differ
- **THEN** flag the topic for review (AC2).

#### Scenario: Early project
- **WHEN** a project has only a business profile
- **THEN** show useful fields and gaps (AC1).

#### Scenario: Permissions
- **WHEN** access fails
- **THEN** do not expose prior data (AC3).

#### Scenario: Learning loop
- **WHEN** a question has an experiment
- **THEN** show its action and metric (AC4).

## Change History

| Date | Change spec | Operation | Requirement | Reason |
|------|-------------|-----------|-------------|--------|
| 2026-12-19 | living-brand-platform | ADDED | Evidence-aware brand brief |  |
