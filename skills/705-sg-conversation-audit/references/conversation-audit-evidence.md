---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 705-sg-conversation-audit
scope: conversation-audit-evidence
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/705-sg-conversation-audit/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "B4 compaction 2026-12-04: detailed procedure moved verbatim from SKILL.md; SKILL.md keeps the guardrails and pointers."
next_step: "/103-sg-verify skill body compaction"
---

# Conversation Audit Evidence

## Stable Finding Categories

- `missed_action`
- `over_reporting`
- `wrong_owner_route`
- `literalism_over_intent`
- `proof_gap`
- `stale_skill_contract`
- `bad_question`
- `user_friction`
- `unsafe_ship_or_dirty_scope`
- `weak_follow_through`
- `requirement_rationalized`: the agent understood a requirement, then dropped, weakened or reverted it, typically after reasoning about graders, tests or likelihood instead of the request.

## Requirement Rationalization Signals

Also flag an edited assertion that pinned a requirement and a metric the program printed about itself used as proof.

## Evidence Heuristics

- Findings are evidence-first and deterministic.
- Frictions are valid only when mapped to text evidence, scope impact, and confidence.
- One line of evidence per finding in the report.
- Terminal/diff/search-command matches are classifier noise unless a human review ties them to an actual user or agent turn.
- Reports should mention `cleaned_input_used` or equivalent when the helper script provides it.
