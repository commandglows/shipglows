---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 000-shipglows
scope: router-modes
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/000-shipglows/SKILL.md
  - skills/000-shipglows/references/router-routing.md
  - skills/references/workstation-initialization.md
  - skills/references/entrypoint-special-modes.md
  - skills/references/execution-posture-tags.md
depends_on:
  - artifact: "skills/000-shipglows/SKILL.md"
    artifact_version: "1.0.0"
    required_status: "active"
supersedes: []
evidence:
  - "Compaction task B2 (2026-12-04) moved the 000-shipglows Mode Detection detail verbatim into this reference so the router keeps its loader lines and stop-relevant guardrails on every activation."
next_review: "2026-12-18"
next_step: "/103-sg-verify 000-shipglows router compaction"
---

# Router Modes

## Purpose

Detail behind the `000-shipglows` Mode Detection section. The router (`skills/000-shipglows/SKILL.md`) keeps the loaders and guardrails; read only the section it points to, with `shipglows doc inspect <this path> --section <anchor>`.

## Posture And Special Modes

Keep focus tags and owner authority; `#ci` implies nolocal and deferred proof, never external-write authority.

Apply only the selected mode. Context is read-only; update resolves channel first. Blitz (`708-sg-blitz`) implies nolocal; Auto hands off to `709-sg-auto`.

## Init And Arrival

`init [context|agents|memory|resume] [role=<local|remote|consult|test>] [lifetime=<persistent|ephemeral>]`,
or a current first-person arrival/setup intent on a new host/device addressed to ShipGlows with no
more specific outcome (« je viens d'arriver sur un nouvel ordi »), loads only
`$SHIPGLOWS_ROOT/skills/references/workstation-initialization.md` and executes its workstation
workflow directly, not project scaffolding or a shell command. It owns the non-arrival exclusions;
preserve the original instruction/tags and never infer a role or installation consent.

## Report Mode Detail

For final reports load `reporting-contract.md`: concise active-language `report=user`, even if
blocked; agent detail needs explicit request; show routing only when the route changed or the
operator asked.
