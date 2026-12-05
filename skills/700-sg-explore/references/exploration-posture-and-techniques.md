---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-05"
status: active
source_skill: 700-sg-explore
scope: exploration-posture-and-techniques
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/700-sg-explore/SKILL.md
  - skills/references/multi-model-council-and-arena.md
  - tools/council_synthesis.py
depends_on: []
supersedes: []
evidence:
  - "Wave-5 independent audit restored deterministic persistence semantics."
next_step: none
---

# Exploration Posture and Techniques

Use this playbook for bounded non-implementation exploration.

## Exploration posture

- Explore to reduce uncertainty, not to validate final product truth.
- Ask only necessary questions.
- Stop once execution-ready understanding is reached.
- Keep the operator out of unnecessary loops unless the answer changes behavior, safety, cost, or scope.

## Techniques

- Build a 2 to 4 option set.
- For each option, list:
  - why it fits,
  - what it changes,
  - hidden risk,
  - evidence gap.
- Separate speculative ideas from constraints backed by evidence.
- Keep visual models optional; use only when they improve decision clarity.

## Optional Read-Only Arena (Council-Lite)

For high-stakes architectural, product, UX, or positioning forks requested as an arena (*« arène »*, *« council »*, *« comparer avec plusieurs modèles »*), consult `skills/references/multi-model-council-and-arena.md` and `tools/council_synthesis.py`:

- Generate 2–3 independent read-only role proposals (`architect`, `critic`, optional `appsec`/UX) without cross-anchoring, then allow at most **one** targeted cross-critique round if options materially diverge.
- Preserve every unresolved disagreement in `Dissenting Views` and keep files untouched until the operator chooses a direction.

## Non-negotiables

- No implementation, mutation, or deployment steps.
- No acceptance claims (ready/verified/done/shipped) from this phase.
- Keep `TASKS.md`, `AUDIT_LOG.md`, and changelog untouched.

## Transition to next owner

- If direction becomes clear: handoff `/100-sg-spec`.
- If priority ordering is required: handoff `/011-sg-pilotage priorities`.
- If explicit execution is requested: handoff `/102-sg-start`.

## Persistent report trigger

Write an `exploration_report` when the operator explicitly requests durable output or when at least 2 of the following are true:

- at least 3 relevant project artifacts are reviewed,
- at least 2 real options were compared,
- internet or external source context was required,
- a blocking risk was identified that changes execution,
- `/100-sg-spec` is directly recommended.
