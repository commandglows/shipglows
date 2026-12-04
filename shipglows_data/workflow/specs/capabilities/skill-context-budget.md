---
artifact: capability_spec
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-11-22"
updated: "2026-12-04"
status: active
source_skill: 100-sg-spec
scope: capability-skill-context-budget
owner: Diane
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/references/skill-context-budget.md
  - tools/skill_budget_audit.py
  - tools/skill_activation_budget.py
  - skills/references/skill-invocation-registry.json
depends_on: []
supersedes: []
evidence:
  - "Seeded 2026-11-22 from skill-description-budget-compliance.md, progressive-skill-discovery-and-activation-budgets.md and progressive-loading-core-pilot.md, checked against tools/skill_budget_audit.py, tools/skill_activation_budget.py and skills/references/skill-context-budget.md 1.16.0."
  - "The discovery ceiling in force is 8500 characters; skill-description-budget-compliance.md still states the earlier 8000."
next_step: none
---

# Capability: skill-context-budget

## Purpose

The limits that keep ShipGlows skills cheap to discover and to activate, and the audits that enforce them. Authorities in force: `skills/references/skill-context-budget.md`, `tools/skill_budget_audit.py`, and `tools/skill_activation_budget.py`.

## Requirements

### Requirement: One-sentence description within the hard limit

Every `SKILL.md` description SHALL be at most one sentence and at most 200 characters, and MUST NOT contain `Args:`; argument syntax belongs in `argument-hint`.

#### Scenario: Description exceeds the hard maximum

- **WHEN** `tools/skill_budget_audit.py` audits a skill whose description is longer than 200 characters
- **THEN** it reports a hard violation and exits non-zero

#### Scenario: Description is long but under the hard maximum

- **WHEN** a description is longer than 140 and at most 200 characters
- **THEN** the audit reports a warning
- **AND** it fails only when run with `--strict`

### Requirement: Skill name matches its directory

A skill `name` SHALL equal its directory name under `skills/<name>/SKILL.md`, use only lowercase letters, digits, and single hyphens, and be at most 64 characters.

#### Scenario: Name and directory differ

- **WHEN** the audit reads a `SKILL.md` whose `name` differs from its parent directory
- **THEN** it reports a hard violation and exits non-zero

### Requirement: Portable discovery index stays within its ceiling

The portable discovery index (repository-relative path, name, and description of the selected catalogue) SHALL stay within 8500 characters; the ceiling MUST NOT be raised without a distinct approved migration.

#### Scenario: Discovery index exceeds the ceiling

- **WHEN** the audited catalogue's repository-relative estimate exceeds 8500 characters
- **THEN** `tools/skill_budget_audit.py` exits non-zero

### Requirement: Long skill bodies are reported as separate risks

The audit SHALL report a `SKILL.md` longer than 500 lines or above about 5000 estimated body tokens as a separate risk that does not by itself fail discovery compliance.

#### Scenario: Body exceeds 500 lines

- **WHEN** the audit reads a `SKILL.md` with more than 500 lines
- **THEN** it lists the skill under separate risks
- **AND** the exit code is unchanged by that risk alone

### Requirement: Always-loaded root context is measured

`tools/skill_budget_audit.py` SHALL measure the always-loaded instruction files (user-global `CLAUDE.md`, repo `CLAUDE.md`, repo `AGENT.md`) and warn above 12000 characters per file or 30000 characters in aggregate.

#### Scenario: One root file is too large

- **WHEN** a root context file exceeds 12000 characters
- **THEN** the audit prints a warning naming that file
- **AND** the run fails only with `--strict`

#### Scenario: A root file is absent

- **WHEN** one of the root context files does not exist
- **THEN** it is skipped without error

### Requirement: Declared activation scenarios enforce their budget

Each scenario declared under `activation_profiles.scenarios` SHALL declare `max_tokens` and `max_depth_after_selection`, and `tools/skill_activation_budget.py` SHALL exit non-zero for an invalid declaration or an over-budget scenario.

#### Scenario: A scenario exceeds its token ceiling

- **WHEN** the unique declared reads of a scenario total more tokens than its `max_tokens`
- **THEN** the scenario is reported `over_budget`
- **AND** the command exits non-zero

### Requirement: Budget never removes a protection

A budget failure MUST be resolved by a smaller sufficient load or an explicit reviewed exception; size MUST NOT justify removing a stop condition, security gate, proof requirement, trace role, or reporting contract.

#### Scenario: A skill body is over its ceiling

- **WHEN** a skill must shrink to meet a budget
- **THEN** detail moves behind an on-demand reference with an imperative pointer
- **AND** every stop condition, security gate, and proof requirement of the skill remains reachable

### Requirement: Always-loaded and router entry files stay under hard caps

The audit SHALL treat each always-loaded or router entry file as a hard limit: `AGENT.md` at 6000 characters, repo `CLAUDE.md` at 2000 characters, the injected ShipGlows block at 2500 characters, `skills/000-shipglows/SKILL.md` at 8500 characters, and `plugins/shipglows/skills/shipglows/SKILL.md` at 9500 characters, counted LF-normalized with frontmatter included. A cap MUST NOT be raised except by a reviewed change to this capability.

#### Scenario: File over cap is a hard violation

- **WHEN** `tools/skill_budget_audit.py` reads an entry file longer than its cap
- **THEN** it reports a hard violation naming that file
- **AND** it exits non-zero, including when run with `--no-root-context`

#### Scenario: Cap raise requires a spec change

- **WHEN** a change raises one of the entry caps
- **THEN** the change must also modify this capability spec, or the change is refused in review

### Requirement: Activation bodies stay under a hard cap

Every `skills/*/SKILL.md` other than the two router files SHALL stay at or below 9000 characters, counted LF-normalized with frontmatter included; exceeding the cap is a hard violation.

#### Scenario: Activation body over 9000 characters

- **WHEN** `tools/skill_budget_audit.py` reads a `SKILL.md` longer than 9000 characters
- **THEN** it reports a hard violation and exits non-zero

#### Scenario: Activation body at the cap

- **WHEN** a `SKILL.md` is exactly 9000 characters
- **THEN** the audit reports no violation for its size

### Requirement: Section-anchored references resolve

Every `path.md#anchor` reference in `AGENT.md`, `CLAUDE.md`, `skills/`, `plugins/shipglows/`, `shipglows_data/technical/` and `templates/` SHALL resolve to an existing section slug or slug path in the named file, and `tools/reference_anchor_lint.py` SHALL exit 1 when one does not.

#### Scenario: Anchor does not resolve

- **WHEN** a reference names an anchor that no section of the target file produces
- **THEN** `tools/reference_anchor_lint.py` reports it and exits 1

#### Scenario: Anchor resolves

- **WHEN** every reference names an existing section
- **THEN** `tools/reference_anchor_lint.py` exits 0

### Requirement: Compaction moves text instead of dropping it

A compaction SHALL move each sentence of the pre-compaction file verbatim into the compacted file or into a document it points to at depth 2; `tools/normative_preservation_check.py --base <pre-compaction ref> --all-sentences` MUST report zero missing sentences before the compaction lands.

#### Scenario: A sentence is dropped

- **WHEN** a compacted file no longer contains a sentence of the base version and no referenced document holds it
- **THEN** `tools/normative_preservation_check.py` reports it as missing and exits non-zero

#### Scenario: A sentence moves to a referenced section

- **WHEN** a sentence of the base version appears verbatim in a section that a pointer reaches at depth 2
- **THEN** the check reports it as preserved

## Change History

| Date | Change spec | Operation | Requirement | Reason |
|------|-------------|-----------|-------------|--------|
| 2026-11-22 | skill-description-budget-compliance | SEEDED | One-sentence description within the hard limit; Skill name matches its directory; Long skill bodies are reported as separate risks | Seed from the spec, checked against skill_budget_audit.py. |
| 2026-11-22 | progressive-skill-discovery-and-activation-budgets | SEEDED | Portable discovery index stays within its ceiling; Budget never removes a protection | Seed; ceiling in force is 8500, superseding the earlier 8000. |
| 2026-11-22 | progressive-loading-core-pilot | SEEDED | Declared activation scenarios enforce their budget | Seed from the spec, checked against skill_activation_budget.py. |
| 2026-11-22 | (none: skill-context-budget.md 1.16.0) | SEEDED | Always-loaded root context is measured | Seed from the reference in force; no change spec found. |
| 2026-12-04 | context-compaction-and-entry-budgets | ADDED | Always-loaded and router entry files stay under hard caps |  |
| 2026-12-04 | context-compaction-and-entry-budgets | ADDED | Activation bodies stay under a hard cap |  |
| 2026-12-04 | context-compaction-and-entry-budgets | ADDED | Section-anchored references resolve |  |
| 2026-12-04 | context-compaction-and-entry-budgets | ADDED | Compaction moves text instead of dropping it |  |
