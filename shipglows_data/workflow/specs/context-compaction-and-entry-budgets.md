---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 900-shipglows-core
scope: "context-compaction-and-entry-budgets"
owner: "Diane"
user_story: "En tant qu'opérateur ShipGlows, je veux que les fichiers d'entrée toujours chargés et les corps d'activation restent sous des plafonds stricts, et que chaque compaction prouve qu'elle déplace le texte sans le perdre, afin que les agents démarrent avec moins de contexte sans perdre une règle."
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - "AGENT.md"
  - "CLAUDE.md"
  - "cli/windows/ShipGlows.AgentInstructions.psm1"
  - "skills/000-shipglows/SKILL.md"
  - "plugins/shipglows/skills/shipglows/SKILL.md"
  - "skills/*/SKILL.md"
  - "tools/context_load_report.py"
  - "tools/reference_anchor_lint.py"
  - "tools/normative_preservation_check.py"
  - "tools/skill_budget_audit.py"
  - "tools/spec_delta_merge.py"
  - "skills/references/skill-context-budget.md"
  - "skills/references/skill-instruction-layering.md"
  - "skills/references/resource-discovery.md"
depends_on:
  - artifact: "skills/references/skill-context-budget.md"
    artifact_version: "1.18.0"
    required_status: "active"
  - artifact: "skills/references/capability-spec-delta.md"
    artifact_version: "1.0.0"
    required_status: "active"
supersedes: []
evidence:
  - "Commits fc9436e6, b25583d5 and dd208a83: context load report, section-anchored reference lint, normative preservation check, and the compaction of the always-loaded and router entry files."
  - "Compaction measurements (characters before -> after): AGENT.md 11698 -> 5110; 000-shipglows router 8952 -> 7840; plugin router 17895 -> 8927; sg-design 13992 -> 7877; sg-help 11677 -> 6104; tmux-capture-conversation 10738 -> 5772; sg-conversation-audit 10199 -> 8267; sg-marketing 8984 -> 8444."
  - "Blocking caps are a ratchet set in this spec; the hard errors are added to tools/skill_budget_audit.py by a parallel change."
next_step: "none"
---

# Spec: Context Compaction And Entry Budgets

## Title

Context compaction and hard entry budgets for ShipGlows agent instructions.

## Status

active

## User Story

En tant qu'opérateur ShipGlows, je veux que les fichiers d'entrée toujours chargés et les corps d'activation restent sous des plafonds stricts, et que chaque compaction prouve qu'elle déplace le texte sans le perdre, afin que les agents démarrent avec moins de contexte sans perdre une règle.

## Minimal Behavior Contract

Entry files (`AGENT.md`, repo `CLAUDE.md`, the injected ShipGlows block, and the two router `SKILL.md` files) and every other activation body now have hard character caps enforced by the budget audit. A compaction moves each normative sentence verbatim into a referenced section, and a pointer names its section with `path.md#anchor`. Before a compaction lands, a sentence-level proof must show zero missing sentences; after it, the anchor lint must resolve every pointer.

## Success Behavior

- Preconditions: the changed files are present and the compared git ref holds the pre-compaction text.
- Trigger: an operator runs the audit, the anchor lint, or the preservation check.
- User/operator result: every file is within its cap, every anchored pointer resolves, and every sentence of the old version is still present.
- System effect: none; the tools only read files.
- Success proof: `tools/skill_budget_audit.py`, `tools/reference_anchor_lint.py` and `tools/normative_preservation_check.py --all-sentences` report no hard violation and no missing sentence.
- Silent success: not allowed; each tool prints its findings and sets the exit code.

## Error Behavior

- Expected failures: a file above its cap, an unresolved `path.md#anchor`, or a compacted sentence absent from the new text and every referenced document.
- User/operator response: the tool names the file or the sentence and exits non-zero.
- System effect: none; a failed check writes nothing.
- Must never happen: a cap raised silently, a normative sentence dropped to meet a cap, or a pointer left dangling.
- Silent failure: not allowed.

## Problem

Always-loaded files and router entry files were large enough to dilute the first decision of every session, and several skill bodies exceeded the activation budget. Earlier budgets were warnings, so nothing stopped growth.

## Solution

Move detail to section-anchored references, prove each move with a sentence-level check, and make the entry and activation caps hard errors ratcheted by a reviewed spec change.

## What Shipped

- `tools/context_load_report.py` reports the load per tier: always (`AGENT.md`, `CLAUDE.md`, the injected block), router (`skills/000-shipglows/SKILL.md` and `plugins/shipglows/skills/shipglows/SKILL.md`), activation (other `SKILL.md`), and on-demand (other `skills/*.md`), with duplicate units. `--ref` compares against a git baseline; output is `json` or `markdown`.
- `tools/reference_anchor_lint.py` checks that every `path.md#anchor` in `AGENT.md`, `CLAUDE.md`, `skills/`, `plugins/shipglows/`, `shipglows_data/technical/` and `templates/` resolves to an existing section slug or slug path, and exits 1 on findings.
- `tools/normative_preservation_check.py --base REF [--all-sentences] FILE...` checks that each normative sentence (or, with `--all-sentences`, every sentence) of the base version is kept in the file or moved verbatim into a document it points to at depth 2. `elsewhere` is a warning; `missing` is a failure.
- Pointer convention: a pointer to one section is a path with `#anchor`, for example `$SHIPGLOWS_ROOT/skills/000-shipglows/references/router-routing.md#portfolio-index`; agents read only that section with `shipglows doc inspect <path> --section <anchor>`.
- Compaction, with character counts before -> after: AGENT.md 11698 -> 5110 (detail in `shipglows_data/technical/agent-entry-reference.md`); 000-shipglows router 8952 -> 7840; plugin router 17895 -> 8927; sg-design 13992 -> 7877; sg-help 11677 -> 6104; tmux-capture-conversation 10738 -> 5772; sg-conversation-audit 10199 -> 8267; sg-marketing 8984 -> 8444.
- The injected block (2118 characters, `cli/windows/ShipGlows.AgentInstructions.psm1`) is unchanged: already minimal, no duplicates.
- Blocking caps, enforced as hard errors in `tools/skill_budget_audit.py` (characters, LF-normalized, frontmatter included, enforced even with `--no-root-context`): `AGENT.md` 6000; repo `CLAUDE.md` 2000; injected block 2500; `000-shipglows` router 8500; plugin router 9500; any other `skills/*/SKILL.md` 9000. Raising a cap requires a reviewed spec change to this capability.
- CI: the manual `workflow_dispatch` workflow `dev-runtime-adaptation.yml` runs the audit with `--no-root-context`, `reference_anchor_lint.py`, and the unit tests of the new tools.

## Proofs

- `tools/normative_preservation_check.py --all-sentences`: 736 sentences checked, 0 missing.
- Cross-skill duplicates (about 6000 tokens over 68 skills) are mostly one-line pointers to shared references; they are kept by design.

- Full Python contract suite (194 modules, 1996 tests): three `006-sg-design` loaders moved verbatim into the index (`ux-reference-intelligence.md`, `web-image-performance-contract.md`, `web-typography-contract.md`) failed owner-loader contracts and were restored in the activation body; the only remaining error is `test_capture_design_inspiration` (PyYAML absent locally, unrelated). The compaction proof procedure now requires the whole suite.

## Limits

- The caps are ratchets, not targets: passing them proves size only. Behavioral quality of a compacted skill still needs replay evidence (`skills/references/skill-context-budget.md`).
- The preservation check proves sentences survive; it does not prove that a reader follows the pointer at the right moment.
- The estimator counts characters, not model tokens.
- The cap errors are delivered in `tools/skill_budget_audit.py` by a parallel change; this spec states the contract they enforce.

## Scope In

- Entry files, router files, activation bodies, and the tools and references that measure and prove them.

## Scope Out

- Renaming skills or changing their invocation keys.
- Raising any cap without a reviewed spec change.
- Compacting the remaining reference files that are under their caps.

## Constraints

- Compaction never removes a stop condition, security gate, proof requirement, or reporting contract.
- Pointers use stable section anchors; physical paths alone are not enough for a pointer to a section.

## Dependencies

- Runtime: Python standard library for the tools; git for `--base` baselines.
- Document contracts: `skills/references/skill-context-budget.md` (1.18.0, active) and `skills/references/capability-spec-delta.md` (1.0.0, active).
- Metadata gaps: none.

## Invariants

- A cap is never raised silently; the ratchet lives in this capability spec.
- Every normative sentence of a compacted file remains available in the instruction corpus.

## Links & Consequences

- Upstream systems: `AGENT.md`, `CLAUDE.md`, the injected block, the router and activation skills.
- Downstream systems: agents at session start, the manual CI workflow, and the skill-authoring references.
- Cross-cutting checks: metadata lint on every changed document, anchor lint, preservation check, and the audit.

## Documentation Coherence

- `skills/references/skill-context-budget.md` (caps, ratchet, tools), `skills/references/skill-instruction-layering.md` (anchored pointers, compaction proof), `skills/references/resource-discovery.md` (following `path.md#anchor`), and `CHANGELOG.md` are aligned with this spec.

## Edge Cases

- A pointer whose target section is renamed: the anchor lint fails until the pointer is updated.
- A compaction that moves a sentence into a document that itself is not referenced at depth 2: the preservation check reports it missing.
- A cap raised in a branch without a capability change: the ratchet rule makes it a review finding, not a silent change.

## Acceptance Criteria

- [ ] AC 1: Given a root or router entry file longer than its cap, when `tools/skill_budget_audit.py` runs with and without `--no-root-context`, then it reports a hard violation and exits non-zero.
- [ ] AC 2: Given an activation body longer than 9000 characters, when the audit runs, then it reports a hard violation and exits non-zero.
- [ ] AC 3: Given a `path.md#anchor` pointer whose anchor does not resolve, when `tools/reference_anchor_lint.py` runs, then it exits 1 and names the pointer.
- [ ] AC 4: Given a compaction, when `tools/normative_preservation_check.py --base <pre-compaction ref> --all-sentences` runs before the compaction lands, then it reports 0 missing sentences.

## Capability Delta

- Capability: `skill-context-budget`

## ADDED Requirements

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

## MODIFIED Requirements

None

## REMOVED Requirements

None

## Test Strategy

- Unit: `tools/test_context_load_report.py`, `tools/test_reference_anchor_lint.py`, `tools/test_normative_preservation_check.py`, `tools/test_skill_budget_audit.py`.
- Integration: `tools/skill_budget_audit.py --skills-root skills --catalog all --discovery-mode implicit --format markdown`, `tools/reference_anchor_lint.py`.
- Manual: None, because every check is automated and the CI workflow is manual dispatch only.

## Open Questions

None

## Current Chantier Flow

- `sg-spec`: not launched; this change spec is written directly.
- `sg-ready`: not launched.
- `sg-start`: not launched.
- `sg-verify`: not launched.
- `sg-end`: merge of the capability delta, see Change History of `skill-context-budget`.
- `sg-ship`: not launched.

Next step: none
