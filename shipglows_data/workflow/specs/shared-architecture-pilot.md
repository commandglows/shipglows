---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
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
  - skills/references/shared-capabilities-reuse-gate.md
depends_on: []
supersedes: []
evidence:
  - "Pilot review and portfolio results below."
next_step: "Review remaining reuse candidates against consumer source."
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
