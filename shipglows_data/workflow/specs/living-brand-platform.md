---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-19"
updated: "2026-12-19"
created_at: "2026-12-19T22:13:00Z"
updated_at: "2026-12-19T23:04:00Z"
source_model: gpt-6.3-astra
status: reviewed
user_story: "As a founder I want the Cockpit and agents to share a brief with proof, questions and visible uncertainties."
source_skill: sg-development
scope: living-brand-platform
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [skills/references/business-context-mesh.md, shipglows_app/app]
depends_on: []
supersedes: []
evidence: ["Diane approved both main checkouts, local work only, 2026-12-19."]
next_step: Confirm the authenticated file-reader integration when a managed session is available.
---

# Living brand platform

## Status
Implemented and verified locally on main. No publication or remote delivery requested.

## User Story
As a founder I want each agent and the Cockpit to use the same promise, evidence and customer questions so that I can spot gaps and decide what to demonstrate next.

## Problem
August framework wording says the Cockpit does not exist. December product evidence describes development. Neither authorizes public availability.

## Minimal Behavior Contract
On a brand-sensitive task or opening the brand view, derive a brief from current project sources. Mark missing proof, draft decisions and contradictory stages. An unreadable source never counts as a verified absence.

## Success Behavior
See audience, need, promise, voice, evidence, linked objections, actions and measures. Refresh after source changes. Keep small projects usable.

## Error Behavior
Show partial or unavailable data and a retry. Discard old project results on access loss or project switch.

## Solution
Reuse source metadata and sections. Optional YAML frontmatter brand_claims keyed by stable topic ID. Product owns stage (planned, development, available, retired) and evidence (short text). GTM owns stage (what the message implies), question, action and metric (short text). Join by ID, never infer availability from an implementation. Preserve source status.

## Scope In
Shared selection, guided discovery, marketing activation, example reconciliation and the existing Flutter Context panel.

## Scope Out
No new service, storage, permissions, generated strategy copy, automatic publishing or portfolio migration.

## Constraints
One local main checkout per repo, unrelated edits preserved. No push. Limit reads to approved project files and authorized clients.

## Dependencies
Existing project file API, Flutter theme, Riverpod, YAML. No runtime installer changes.

## Invariants
A draft, stale or conflicting statement never authorizes a claim. A customer hypothesis is never a measured outcome.

## Links & Consequences
Business, product, GTM and brand feed both skills and Cockpit. Changes trigger re-evaluation of dependent messages and touchpoints.

## Documentation Coherence
Shared selection and templates own the convention. Reconcile framework sources against the separate app product definition. No public release claim.

## Implementation Tasks

## Execution Batches
Portfolio extension approved 2026-12-19 on main. Keep unknowns open, no publishing, no rewrites of customer surfaces. Parent integrates only the selected scopes.
- D, creator sources. BeatGlows, CommunityGlows, ContentGlows and ReplayGlows only. Check status and source text against product and pitch, review deltas.
- E, personal projects. Claiire, DreamGlows, GoCharbon and NoCocaine only. Check approved audience, safety, and unproven outcomes, review deltas.
- F, offers. Best Fried Chicken, CommandGlows, Diane Defores and NoteFinderz only. Check conditional terms and avoid unsupported prices or availability, review deltas.
- G, parent. Core guidance and App reader, test project isolation, alternative paths and explicit per-surface scope. Then verify all twelve projections and reconcile only in-scope changes before committing.

Contract for D–G. In business/business.md optional brand_surfaces maps each selected surface slug to project (exact metadata identity), label and optional layout (split by default, business for co-located files). Only matching product and marketing documents may join, with topic IDs scoped to the surface. Existing business/product and business/gtm take priority over product/product and gtm/gtm, and a declared project-named product file is a final fallback. Use customer-facing value_proposition or brand_promise for the brief. Never infer it from internal commercial terms. Use dated evidence and hypotheses for unresolved questions. AC5 verifies this with twelve actual source sets, including multi-surface products, missing files and distinct project IDs.

After this contract, disjoint batches A and B run in parallel. Parent integrates C after both.
- A, Core contributor only in shipglows. Shared brand selection, discovery, marketing guidance, templates, framework business sources and focused Python tests. Scenario-first. Verify skill routing, budget and reconciled facts.
- B, parent only in shipglows_app. Test-first Flutter projection, project file reads, panel and tests. Verify narrow/wide layouts, light/dark and reload.
- C, parent. Cross-check both corpora and independent review, proof record and scoped commits.

## Test Contract
Local desktop Flutter widget rendering and authorized file-client fixtures, no provider mutation. Exercise the real document formats. Live authenticated verification depends on an available managed session.

## Acceptance Criteria
AC1. Existing project yields a useful brief without extra mandatory sections.
AC2. Missing proof, a draft, or mismatched stages require review. A changed source updates the derived view.
AC3. Bounded failure, retry and isolation are visible and testable. Theme and text scale preserve readability.
AC4. A question yields a suggested customer-facing action and a learning signal without activation.

AC5. Each of the twelve selected projects shows the right audience, promise, voice and claims. Separate offers keep their own evidence, status and experiment. A mismatched project, missing pair or denied read cannot supply a sibling's claim. Private offer terms cannot become the promise.

## Edge Cases
ZOMBIES coverage includes zero, one and several sources, unknown keys, invalid YAML, legacy brand location, access denial, long text and project changes.

## Capability Delta

- Capability: `living-brand-platform`

## ADDED Requirements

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

## MODIFIED Requirements
None

## REMOVED Requirements
None

## Test Strategy
Scenario contracts, parser tests, widget interaction and rendered review before integration.

## Risks
Never render raw source, paths or exceptions on failure. Use no new auth boundary. Retry is read-only. Revert owned changes to roll back.

## Execution Notes
Portfolio verification, 2026-12-19 UTC. BeatGlows prioritizes musicians practising their own pieces, with beatbox as one example at Diane's request. The twelve selected projects provide sixteen topics. CommandGlows, ContentGlows, GoCharbon and ReplayGlows separate their offers. Keep the Windows dictation discrepancy visible until access is verified. Dates, hypotheses and draft status remain visible. No public copy was changed.

The local Flutter harness opened all twelve briefs against their working documents, expanded every declared surface and found each topic's metric. The first run exposed a Material layout assertion on the four expandable briefs. A permanent interaction test covers the fix. Render review included BeatGlows at 660 px in light mode and CommandGlows at 370 px in dark mode. The scoped contract passed 19 Core tests and 16 skill activation scenarios.

Local evidence, 2026-12-19. Core contract suites and the 16 activation scenarios passed within budget. The existing conditional business selection owns this behavior. No additional reference is required at startup. Legacy brand lookup is conditional on confirmed absence only.

The Flutter suite covers seven projection cases, two interactive layout and access sequences, and three existing context cases. Two additional local Flutter renders read both repositories' working documents, with Material icons and Segoe UI. Reviewed 370 px dark and 640 px light. Increased promise contrast and grouped matching stages. Targeted Dart analysis was clean. The managed Windows session reported lost backend readiness, so no authenticated end-to-end assertion is made.

Independent review found a denial path retaining old data, cross-project name mixing, hidden warnings, a missing proof date and an invalid topic hiding later entries. Regression checks reproduced the critical cases before correction. Topic comparison is structural. Human or skill review still interprets prose, evidence quality and public availability. Existing document review deadlines are intentionally unchanged.

## Open Questions
None blocking.

## Skill Run History

| Date UTC | Skill | Model | Action | Result | Next step |
|----------|-------|-------|--------|--------|-----------|
| 2026-12-19 | sg-development | gpt-6.3-astra | Resolve sources and proof | Ready | Integrate |
| 2026-12-19 | shipglows | gpt-6.3-astra | Shared conventions and example | Local checks passed | Verify UI |
| 2026-12-19 | sg-development | gpt-6.3-astra | Review, regression tests and rendering | Local checks passed | Connected proof pending |
| 2026-12-19 | shipglows | gpt-6.3-astra | Apply the selected portfolio and verify scoped briefs | 12 projects, 16 topics locally verified | Recheck Windows dictation before promotion |

## Current Chantier Flow
Approved → implemented → portfolio locally verified. Connected runner proof remains open.
