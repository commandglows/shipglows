---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-21"
updated: "2026-12-22"
status: active
source_skill: 010-sg-technical
scope: shared-architecture-radar
owner: ShipGlows Core
user_story: "As a maintainer, I want evidence of shared component usage and version drift so I can safely choose what to reuse or update."
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shared_capabilities.py
  - tools/test_shared_capabilities.py
  - tools/architecture_pilot.py
  - tools/architecture_decisions.json
  - tools/check_pins.py
  - skills/references/shared-capabilities-reuse-gate.md
depends_on: []
supersedes: []
evidence:
  - "Pilot review and portfolio results below."
next_step: "Review changed evidence and remaining candidates before additional extraction."
---

# Shared architecture radar

Status: local portfolio rollout approved after pilot review
Owner: ShipGlows Core, registry generation and CLI. Product integration consumes optional fields separately.
Scope: local application repositories and framework sources. No automatic extraction, pin changes or publication.

## Acceptance
- Count local analyzer plugins as development usage and distinguish standalone Flutter apps from unused packages.
- Report pins at the tracked remote tip separately within local HEAD drift. Preserve pre-push checks for unpublished changes.
- Track Dart development consumers, keep archived engines out of recommendations and prefer direct functional matches in both languages.
- Compose package cards from manifest facts, references to decisions, usage examples and project links. Never copy conversation text.
- Surface local reuse candidates with evidence and project coverage. Treat them as review suggestions only.
- Exercise discovery, impact, audit and drift on local snapshots. Verify old reader compatibility and report pilot results before expansion.
- Distribution stays unchanged. Existing CLI and agent bindings share the same generator, with no new install step.

## Pilot review · 2026-12-21

Registry check passed for 133 entries across five current engines. The archived window engine stays out of recommendations. There are 314 source references across 73 capabilities. References sample tracked files in the three pilot projects and engine documentation. The registry does not ingest conversations. Owner documents remain authoritative. No lifecycle declarations were found in the sampled package headings. An unknown status requires inspection.

The audio bridge ranks first for “lecture audio” and “audio playback”. The test kit has three direct development consumers. Eight packages use it for development only. Their clients must not inherit that dependency. The 37 engine pin alerts concern versions and do not establish functional failures.

### Decision review · 2026-12-21

The three pilot choices, rationale, rejected coupling, reopening conditions and source fingerprints live in tools/architecture_decisions.json. The index, package search, impact and product UI consume generated views. Change an evidence fingerprint only after re-reading both sources. A changed source, missing file or ambiguous dependency reopens review at sync. Treat the records as pilot recommendations.

The radar now compares sequences of call names and shared public class names with common imports. It no longer predicts effort or risk from vocabulary. The settings pair and theme pair matched before applying the recorded decisions. The audio adapters were assessed manually. Generic Flutter painting operations previously paired a board with a chart and now have a regression test. The pilot has no remaining new leads. This is static matching, not proof of functional equivalence. Generated files, untracked sources, ambiguous home paths and files over 512000 bytes are excluded. The initial hold ended after operator approval.

### Verification

Core registry, contract and pilot tests, real CLI search and impact, local sync check, runner search, routing, access checks and Flutter widget tests at 390 and 1440 pixels. No remote publication or live authenticated UI verification.

## Portfolio rollout · 2026-12-21

All eligible local Git projects enter discovery at sync, including projects without shared dependencies. The private data store and personal dotfiles stay outside source analysis. Engines retain their dedicated package inventory. Tracked application, site, extension, package, runner, backend and framework source paths feed comparisons. Tests and owner docs provide reference examples separately. Coverage counts reflect supported tracked files only.

The registry links eight architectural recommendations across all twelve direct consumers. It lists reviewed choices with sources and review conditions. Within candidate pairs the radar prioritizes identical text after newline normalization. Other matches are structural leads, including framework boilerplate. The app filters by project and shows five matches per page.

Temuglowz was compared separately at 712c557714a246e8a482022ec1424276fefc4093 (129 source files in the one-time comparison). Similar Convex schema calls require manual review. Its checkout is absent locally, so future local syncs exclude it until a checkout is available. The remote scan does not persist source content.

## Portfolio decisions · 2026-12-22

| Shared implementation | Product responsibility |
| --- | --- |
| App engine — language resolution and diagnostic recording for ContentGlows and ShipGlows App | Keep startup, masking, report metadata and console policy local. Repeated diagnostic events remain separate. |
| Astro UI — ESLint class discovery, Studio DOM lifecycle, active navigation and checklist progress | Keep brand styling, Studio origins and profiles, route priority, storage keys and animations local. |
| Astro member access — Clerk records, Polar notifications and entitlement synchronization for Claiire and NoCocaïne | Preserve product namespaces, founder rules, suite access and RevenueCat authorization. Signed malformed Polar JSON returns 400 before any write. |
| Astro roadmap — Clerk loading and voting across five sites | Preserve anonymous reads, GoCharbon deferred authentication and the CommandGlows Astro adapter. Reuse the client and request a fresh token when needed. |
| Astro Content — taxonomy validation on four additional sites | Preserve all 119 local entries and required languages. NoCocaïne requires French only. CommandGlows, CommunityGlows and GoCharbon require English and French. Empty labels fail validation. |
| Astro UI — CommunityGlows purchase status on two sites | Keep routes, offer selection, copy and app links local. Only the server determines status. Stop after four attempts. |
| Astro Updates and Roadmap — eight sites pass published entries directly | Preserve translation keys across distinct slugs. Keep page layout and indexing rules local. |
| Core offline ranker — canonical source in `tools/semantic_rank.py` | ContentGlows keeps a standalone generated copy. Check it with `python -B tools/sync_semantic_rank.py ../contentglows` before regenerating. |

The initial 180 comparisons included 14 priority pairs and 50 requiring review. Of those 50, 16 supported the last three web changes, eight supplied migration examples, five were deferred and 21 required no further sharing. Revisit the Node servers, badge calculations, Studio protocol and sign-in redirects when their contracts change. Pair numbers are snapshot-specific. Match by both paths on later scans.

## Publication and verification · 2026-12-22

Fourteen commits reached the four engine main branches. The verified tips were app `9141e48`, Astro `000cc57`, audio `18f9799` and email `a9e4672`. Email required a separate correction to three internal app references before publication. The 39 consumer references include the DreamGlows calendar package discovered after the original count of 38. The three internal email references are outside that count.

At private registry commit `54cf290`, all 39 references across 34 files in 12 projects matched the published tips. The scan covered 19 projects and 134 capabilities across five engines, with zero pin or contract mirror drift. Consumer and registry commits remained local. This operation did not deploy products.

Verification included 3,840 access comparisons, 20 Flutter tests, 379 Astro engine tests and 15 targeted site tests. All 55 public roadmap items preserved their destinations. The 29 published updates and a separate translated-slug fixture covered current and differing slugs. The Claiire and NoCocaïne full TypeScript checks retained pre-existing errors. No live purchase was made.

## Capability Delta

- Capability: `shared-capabilities-registry`

## ADDED Requirements

### Requirement: Reviewable reuse evidence and pin diagnostics

The registry SHALL distinguish structural reuse suggestions from reviewed decisions and report local engine drift separately from tracked remote alignment.

#### Scenario: An engine has unpublished changes

- **WHEN** a consumer pin matches the tracked remote tip but differs from the engine checkout HEAD
- **THEN** the audit counts it as local drift and identifies the tracked remote match
- **AND** registry generation leaves consumer references and publication checks unchanged

#### Scenario: Decision evidence changes

- **WHEN** a reviewed source changes or disappears
- **THEN** the radar reopens the decision for review without automatically merging code

## MODIFIED Requirements

None

## REMOVED Requirements

None

## Skill Run History

| Date UTC | Skill | Model | Action | Result | Next step |
|----------|-------|-------|--------|--------|-----------|
| 2026-12-22 | sg-docs | gpt-6.3-astra | Reconcile portfolio decisions, publication order and CLI guidance | Recorded verified engine tips and consumer scope | Recheck changed evidence before further extraction |
