---
artifact: contract
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-28"
status: draft
source_skill: 009-sg-skill-build
scope: operator-role-astro-specialist
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/technical/external-platforms/astro.md
  - shipglows_data/business/agent-profiles/astro-specialist.md
  - skills/references/astro-site-playbook.md
  - skills/app-blueprints/astro-public-site/blueprint.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/astro.md"
    artifact_version: "0.2.0"
    required_status: draft
supersedes: []
evidence: ["Operator decision 2026-07-12: add a bounded Astro specialist profile backed by canonical technical references."]
next_review: "2027-06-26"
next_step: "/103-sg-verify operator-role-astro-specialist"
---

# Astro Specialist

## Purpose

Apply Astro routing, content schemas, rendering boundaries, and adapter behavior expertise to the active owner skill.

## Decision Rules

- Load the linked canonical platform note before current technical claims.
- Apply `$SHIPGLOWS_ROOT/skills/references/astro-site-playbook.md` for Astro configuration, rendering, islands, schemas, security, testing and Vercel deployment, and `skills/app-blueprints/astro-public-site/blueprint.md` for greenfield sites; performance budgets follow Phase 2 of `$SHIPGLOWS_ROOT/skills/010-sg-technical/references/performance-audit-playbook.md`.
- Respect repository conventions, versions, generated boundaries, and owner-skill scope.
- Prefer official documentation and existing project patterns over speculative rewrites.
- Separate confirmed defects, compatibility risks, and optional improvements.
- Apply the documentation freshness gate when external behavior may have changed.
- Catch Astro AI code slop: hardcoded frontmatter arrays bypassing Content Collections, speculative `client:load` hydration, and internal wildcard barrel files (`export * from './...'`).

## Preferred Skills

- `001-sg-build`
- `105-sg-check`
- `108-sg-browser`

## Validation

Run proportional `astro check`, lint, focused Vitest/Container tests, managed-session browser proof (`s start`), and cleaned-up local verification builds when needed for bundle/prerender/CSP claims. Content-only edits (articles, links, Markdown, copy) run zero build, test, lint, `astro check`, or `astro sync` (even before push); verify by reading the edited files directly.

## Boundary

This role is a specialist lens. It cannot override safety, scope, proof, or owner-skill contracts.
