---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.1.0"
project: ShipGlows
created: "2026-08-01"
updated: "2026-12-27"
status: draft
source_skill: 300-sg-docs
scope: async-feedback-visibility-adoption-checklist
owner: Diane
confidence: high
risk_level: low
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/technical/README.md
depends_on: []
supersedes: []
evidence:
  - "Additive frontmatter added 2026-12-27 without modifying the checklist body."
next_review: "2027-06-27"
next_step: "/sg-docs technical audit"
---

# Async Feedback Visibility Adoption Checklist

Use for one bounded flow at a time. This checklist does not imply a retrofit of every project or screen.

- [ ] Trigger and operation owner are named.
- [ ] Busy animation or measurable progress appears immediately.
- [ ] Current stage is understandable without technical jargon.
- [ ] Duplicate taps/actions are prevented or coalesced.
- [ ] Success, error, timeout, retry, and cancellation states are defined.
- [ ] A long wait has a bounded recovery path.
- [ ] Reduced-motion and screen-reader status semantics are covered.
- [ ] Status copy and logs contain no secrets, auth artifacts, or private payloads.
- [ ] Cheapest applicable proof ran first (widget/contract/browser), with native/provider/manual proof only where required.
- [ ] Remaining proof gap has an owner skill, scenario, and target/environment.
