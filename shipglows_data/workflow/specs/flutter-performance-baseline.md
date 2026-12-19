---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-19"
updated: "2026-12-19"
status: reviewed
source_skill: 100-sg-spec
scope: flutter-performance-baseline
user_story: "ShipGlows helps teams prevent, measure, and compare Flutter performance across real apps."
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems:
  - skills/**
  - tools/**
depends_on: []
supersedes: []
evidence:
  - "Operator-approved Core foundation: establish shared practices and validate on two local apps before broader implementation."
  - "Diane separately approved integrating and testing the local Flutter radar in shipglows_app."
  - "shipglows_data/workflow/evidence/flutter-performance/2026-12-19/"
next_step: "Profile useful content and a representative product interaction before choosing app-specific optimizations."
---

# Flutter Performance Baseline

## Outcome

Establish a repeatable, comparable Flutter performance baseline that prevents avoidable regressions from app creation through development and audit. Validate the method on two existing local Flutter apps. This spec changes shared Core guidance and tooling only; it does not authorize edits to app projects.

## Requirements

- Embed actionable prevention guidance in the appropriate shared skills for creation, development, and audit. Cover startup and first useful content, list construction and scrolling, image loading/decoding, and choosing native versus Web targets when comparing performance.
- Provide a reusable measurement tool for a managed Flutter profile session. It must record enough provenance to reproduce a run and distinguish startup/first useful content from business-interaction responsiveness; do not imply that one metric represents the other.
- Define a stable, machine-readable per-app result that can be collected repeatedly and consumed by the cockpit later. Include app/commit and environment/target identity, run conditions, measured values and units, sample counts, and limitations. Missing or incomparable data must remain explicit rather than becoming a pass.
- Use identical documented scenarios and measurement rules on two real local Flutter apps. Save reproducible evidence and report gaps; do not modify either app in this phase.
- Keep collection/aggregation data and cockpit presentation separate. Cockpit UI integration is a later decision and requires Diane's explicit approval.

## Execution Batches

After this spec is reviewed ready, execute independent lots with non-overlapping ownership:

1. **A — Skills and contract test:** update `skills/**` with prevention guidance and add a focused contract test for the requirements.
2. **B — Measurement tool:** implement the managed-profile measurement tool and dedicated tests under `tools/**`.
3. **C — Results and aggregation:** define/validate per-app result records and aggregate comparable measurements for cockpit consumption, with dedicated tests under `tools/**`.
4. **Integration and evidence:** reconcile the lots, run the focused checks, measure two local apps, record evidence, and review against acceptance. Keep UI integration out until separately approved.

Each lot must preserve these boundaries and may proceed independently after the spec is ready. If repository ownership or an existing contract prevents clean separation, stop for Core-owner arbitration rather than expanding scope.

## Acceptance

- Shared skills give consistent, concrete guidance at creation, development, and audit touchpoints, covering all required performance surfaces.
- The measurement tool works through a managed profile session and produces reproducible, provenance-bearing records; startup/first useful content and business-interaction responsiveness are separately represented.
- Contract and tool tests reject malformed, missing, or incomparable measurements without silently treating them as successful.
- Two local apps have comparable documented runs, with evidence and limitations recorded; no app source or configuration is changed.
- Aggregated data is reusable by a future cockpit UI, while no cockpit UI is integrated without Diane's explicit approval.
- Focused tests pass, changes are reviewed across the independent lots, and the final handoff identifies any unmeasured targets or remaining limitations.

## Out of scope

App-specific fixes, changing app targets/configuration, production or release measurements, universal performance guarantees, and cockpit UI integration without separate approval.

## Capability Delta

- Capability: none, because this spec adds Flutter performance guidance and measurement tooling without changing a requirement in a living capability spec.

## Integration contract

The native probe reads only a running, managed development profile. It consumes VM events locally, emits a single sanitized sample and never persists endpoint addresses or raw traces. A Flutter rasterized frame and a product-ready marker are separate. A repeatable Windows resize exercises layout only. Record the scenario actually exercised. Missing product markers stay unknown. Compare repeated interactions on the same host, target, frequency and workload. Use separate launch identities to count distinct starts. Web needs a browser trace. Validation includes rejecting debug traces and mixed conditions and preserving evidence for unrelated apps.

Core owns the probe, local snapshot, skill routes and usage docs. The distribution uses the linked runtime. No installation or release is required. Each lot has a dedicated test file. Integration owns the docs map, final protocol and two pilot reports.

## Pilot results on 2026-12-19

Diane separately approved the local radar in shipglows_app. The approved follow-up adds opt-in Windows Profile capture, recurring inventory scans, local history and comparable regression alerts to the Flutter tab. The two pilots are DreamGlows and GoCharbon. New timings require a fresh managed launch. No production service or remote endpoint is involved. The [capture procedure](../../technical/flutter-performance.md) describes the shared protocol.

The [interaction samples](../evidence/flutter-performance/2026-12-19/resize/) cover three five-second window resizes per app on the same Windows desktop in profile mode at 100 Hz. The median share of frames with build or raster above 10 ms was 80% for DreamGlows (25 observed frames) and 100% for GoCharbon (34 observed frames). These small samples describe layout stress. They cannot establish display frame loss, business interaction latency, or a general speed ranking.

The [startup samples](../evidence/flutter-performance/2026-12-19/startup/) supply one first-frame observation per app under different host loads. Neither app reported useful content. Both remain partial in the 12-app portfolio, with ten other apps unmeasured. No pilot source edits, mobile or Web results, or performance gains are claimed. Verify representative gestures with fixed data and three independent launches per app before interpreting startup or product readiness.
