# Shared architecture pilot

Status: pilot implemented locally, rollout on hold
Owner: ShipGlows Core, registry generation and CLI. Product integration consumes optional fields separately.
Scope: BeatGlows, ContentGlows, CommandGlows. No migration of client code, automatic extraction, pin changes, remote writes or rollout.

## Acceptance
- Track Dart development consumers, keep archived engines out of recommendations and prefer direct functional matches in both languages.
- Compose package cards from manifest facts, references to decisions, usage examples and project links. Never copy conversation text.
- Surface local reuse candidates with evidence, estimated effort and risk. Treat them as review suggestions only.
- Exercise discovery, impact, audit and drift on local snapshots. Verify old reader compatibility and report pilot results before expansion.
- Distribution stays unchanged. Existing CLI and agent bindings share the same generator, with no new install step.

## Pilot review · 2026-12-21

Registry check passed for 133 entries across five current engines. The archived window engine stays out of recommendations. There are 314 source references across 73 capabilities. References sample tracked files in the three pilot projects and engine documentation. The registry does not ingest conversations. Owner documents remain authoritative. No lifecycle declarations were found in the sampled package headings. An unknown status requires inspection.

The audio bridge ranks first for “lecture audio” and “audio playback”. The test kit has three direct development consumers. Eight packages use it for development only. Their clients must not inherit that dependency. The 37 engine pin alerts concern versions and do not establish functional failures.

### Decision on proposed extractions

- Keep the settings panels local for now. Both use shipglows_sync. ContentGlows resolves project names for conflict review. CommandGlows handles service downtime. Reconsider a shared panel only after validating those two behaviors independently.
- Keep the product theme adapters separate. Both import shipglows_motion. A common filename and 16 percent token overlap do not establish equivalent behavior.
- Do not expand yet. Pilot suggestions estimate review effort from vocabulary size and risk from overlap. Evaluate on known positive examples before relying on ranking. Paths containing ambiguous home segments, generated Dart files, untracked sources and files over 512000 bytes are excluded. Explicit decisions are linked only when a source mentions the package.

### Verification

Core registry, contract and pilot tests, real CLI search and impact, local sync check, runner search, routing, access checks and Flutter widget tests at 390 and 1440 pixels. No remote publication or live authenticated UI verification.
