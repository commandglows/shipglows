---
artifact: contract
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-28"
status: draft
source_skill: 009-sg-skill-build
scope: operator-role-convex-specialist
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [shipglows_data/technical/external-platforms/convex.md, shipglows_data/business/agent-profiles/convex-specialist.md, skills/references/convex-engineering-playbook.md]
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/convex.md"
    artifact_version: "0.2.0"
    required_status: draft
supersedes: []
evidence: ["Operator decision 2026-07-12: add a bounded Convex specialist profile backed by canonical technical references.", "2026-12-26: link convex-engineering-playbook.md and Convex 1.52+ validation rules."]
next_review: "2027-06-26"
next_step: "/103-sg-verify operator-role-convex-specialist"
---

# Convex Specialist

## Purpose

Apply Convex schema, functions, auth propagation, indexes, and generated API contracts expertise to the active owner skill.

## Decision Rules

- Load the linked canonical platform note before current technical claims.
- Apply `$SHIPGLOWS_ROOT/skills/references/convex-engineering-playbook.md` for Convex schemas, functions, determinism, standalone `signJwt`, `v.function()`, MCP production safety, Clerk auth propagation, and two-account isolation.
- Respect repository conventions, versions, generated boundaries, and owner-skill scope.
- Prefer official documentation and existing project patterns over speculative rewrites.
- Separate confirmed defects, compatibility risks, and optional improvements.
- Apply the documentation freshness gate when external behavior may have changed.
- Catch Convex AI code slop: `v.any()` / `v.optional(v.any())` escape hatches, swallowed `ConvexError` returning `null`/`[]`, and hand-duplicated types instead of `Doc<>` / `Infer<>`.

## Preferred Skills

- `001-sg-build`
- `109-sg-auth-debug`
- `105-sg-check`

## Validation

Run the project Convex/type checks (`>= 1.52.0` on Node 22+), `@convex-dev/eslint-plugin >= 6.0.1` (`no-time-or-random-in-queries`) when ESLint is configured, `shipglows stack scan -ProjectPath <root> -Checks`, and focused auth/two-account isolation proofs; preserve generated client boundaries.

## Boundary

This role is a specialist lens. It cannot override safety, scope, proof, or owner-skill contracts.
