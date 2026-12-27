---
artifact: editorial_content_context
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-05-01"
updated: "2026-12-27"
status: reviewed
source_skill: sg-start
scope: astro-content-schema-policy
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
content_surfaces:
  - public_skill_pages
  - public_site
  - runtime_content
claim_register: shipglows_data/editorial/claim-register.md
page_intent: shipglows_data/editorial/page-intent-map.md
linked_systems:
  - shipglows_app/site/package.json
  - shipglows_app/site/pnpm-lock.yaml
  - shipglows_app/site/src/content.config.ts
  - shipglows_app/site/src/content/skills/
  - shipglows_app/site/src/pages/skills/[slug].astro
depends_on:
  - artifact: "shipglows_data/workflow/specs/shipglows-editorial-content-governance-layer-for-ai-agents.md"
    artifact_version: "1.0.0"
    required_status: ready
supersedes: []
evidence:
  - "Wave 19 canonicalized exact dependency paths against the current repository resource graph."
  - "Local Astro version is 6.4.8 from shipglows-site/pnpm-lock.yaml."
  - "Context7 /withastro/docs confirms src/pages file-based routing, content collections with defineCollection and Zod schema, and getCollection/getStaticPaths routing."
  - "2026-12-27 Updated site path references to the separate shipglows_app/site/ repo, replaced pinned Astro 6.4.8 with a live pointer to shipglows_app/site/package.json (astro ^7.x), and canonicalized docs/editorial/ to shipglows_data/editorial/."
next_review: "2027-06-27"
next_step: "/sg-verify ShipGlows Editorial Content Governance Layer for AI Agents"
---

# Astro Content Schema Policy

## Purpose

This policy keeps ShipGlows editorial work from breaking the public Astro site. Runtime content is not a ShipGlows governance artifact unless its collection schema explicitly allows ShipGlows metadata fields.

## Local Astro Setup

- Astro site location: separate repository `shipglows_app/site/` (formerly `shipglows-site/` in this repo).
- Current Astro version: see `shipglows_app/site/package.json` (`astro ^7.x`, tracked in `shipglows_data/workflow/TASKS.md` and `shipglows_data/technical/external-platforms/astro.md`).
- Runtime package files: `shipglows_app/site/package.json` and `shipglows_app/site/pnpm-lock.yaml`.
- Content schema file: `shipglows_app/site/src/content.config.ts`.
- Current content collection: `skills`, loaded explicitly from `shipglows_app/site/src/content/skills/**/*.md` through `glob()` in `shipglows_app/site/src/content.config.ts`.
- Public skill entries: `shipglows_app/site/src/content/skills/*.md`.
- Dynamic route: `shipglows_app/site/src/pages/skills/[slug].astro`.

## Current Skills Collection Schema

`site/src/content.config.ts` defines the `skills` collection with `defineCollection` and a strict `z.object` schema. Current required fields include:

- `title`
- `tagline`
- `summary`
- `category`
- `audience`
- `problem`
- `outcome`
- `founder_angle`
- `when_to_use`
- `what_you_give`
- `what_you_get`
- `example_prompts`
- `limits`
- `related_skills`
- `order`

Current optional/defaulted fields include:

- `argument_modes`
- `featured`

Do not add `metadata_schema_version`, `artifact_version`, `depends_on`, or other ShipGlows governance metadata to `site/src/content/skills/*.md` unless `site/src/content.config.ts` is explicitly changed to accept those fields.

## Current Astro Docs Evidence

Context7 `/withastro/docs` confirms the rules this repo depends on:

- Files in `src/pages/` become routes through file-based routing.
- Content collections are registered from `src/content.config.ts` with `defineCollection` and Zod schema validation.
- Collection entries are queried with `getCollection()`.
- Dynamic pages use `getStaticPaths()` to generate static routes.

This matches the current implementation: `site/src/pages/skills/[slug].astro` calls `getCollection("skills")` and returns `params` plus `props` in `getStaticPaths()`.

## Runtime Content Rules

- Preserve frontmatter fields exactly inside the active schema.
- Add public-copy fields only after checking `site/src/content.config.ts`.
- Record ShipGlows context versions in the work report, Editorial Update Plan, or governance doc when the runtime schema does not accept them.
- Validate with `pnpm --dir site build` inside the `shipglows_app` repository after content collection edits (zero builds/tests/checks for content-only Markdown/copy changes per operator rule).
- If schema validation fails, fix the runtime content or route the schema change through a separate explicit contract.

## Governance Content Rules

- `shipglows_data/editorial/**` uses ShipGlows metadata and is linted as `editorial_content_context`.
- `templates/editorial_content_context.md` is the template for future editorial governance artifacts.
- Runtime content and governance content are separate. Do not solve governance traceability by polluting Astro content frontmatter.

## Failure Behavior

- If an agent needs to add a field to `site/src/content/skills/*.md`, it must first confirm the field is accepted by `site/src/content.config.ts`.
- If a content collection schema rejects additional fields, preserve the schema and report the context in the plan/report.
- If a task needs a new collection or route, route to a separate spec unless the ready contract already includes that schema change.

## Maintenance Rule

Update this file when `shipglows_app/site/src/content.config.ts`, Astro major version, collection names, required skill fields, dynamic routes, or runtime content policy changes.
