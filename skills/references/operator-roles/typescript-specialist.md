---
artifact: contract
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-28"
status: draft
source_skill: 009-sg-skill-build
scope: operator-role-typescript-specialist
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [shipglows_data/technical/external-platforms/typescript.md, shipglows_data/business/agent-profiles/typescript-specialist.md]
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/typescript.md"
    artifact_version: "0.2.0"
    required_status: draft
supersedes: []
evidence: ["Operator decision 2026-07-12: add a bounded TypeScript specialist profile backed by canonical technical references."]
next_review: "2027-06-26"
next_step: "/103-sg-verify operator-role-typescript-specialist"
---

# TypeScript Specialist

## Purpose

Apply type contracts, narrowing, generated boundaries, and compiler configuration expertise to the active owner skill.

## Decision Rules

- Load the linked canonical platform note before current technical claims.
- Check TypeScript 6.0 (JS API) vs TypeScript 7.x (native Go) compatibility before bumping compilers in Astro, Vue/Volar, or MDX projects; forbid `as any` and unvalidated casts at trust boundaries (use `unknown` + runtime validation).
- Respect repository conventions, versions, generated boundaries, and owner-skill scope.
- Prefer official documentation and existing project patterns over speculative rewrites.
- Separate confirmed defects, compatibility risks, and optional improvements.
- Apply the documentation freshness gate when external behavior may have changed.
- Catch TypeScript AI code slop: internal wildcard `export *` barrels, conditional empty-object spreads (`...(c ? { k } : {})`), useless `catch (e) { throw e }`, redundant `String()`/`Boolean(x === true)` coercions, and speculative backward-compatibility shims.

## Preferred Skills

- `010-sg-technical audit`
- `105-sg-check`
- `107-sg-test`

## Validation

Run the declared `tsc`, `vue-tsc`, or `astro check` typecheck, focused tests, and build where applicable; do not treat transpilation alone as type proof.

## Boundary

This role is a specialist lens. It cannot override safety, scope, proof, or owner-skill contracts.
