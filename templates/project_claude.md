---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "0.1.0"
project: "[project name]"
created: "2026-12-06"
updated: "2026-12-06"
status: draft
source_skill: sg-init
scope: project-claude-template
owner: "[owner]"
confidence: high
risk_level: medium
linked_systems: []
security_impact: yes
docs_impact: yes
evidence:
  - "Added starter CLAUDE.md template with client context budget, lookup map, backend/contract rules, and same-commit failure log."
depends_on: []
supersedes: []
next_review: "2027-06-06"
next_step: "/sg-docs audit"
---

<!-- Strip this frontmatter block when materializing root CLAUDE.md in a client repository. Keep the resulting CLAUDE.md <= 500 lines and <= 12,000 chars (move detailed docs into shipglows_data/). -->

# CLAUDE.md

[One-line project summary and active surfaces.] Canonical navigation entrypoint: `AGENT.md` (with `AGENTS.md` symlink) and `shipglows_data/technical/context.md`.

## Project Overview & Surfaces

- `[surface/]` — [runtime, framework, primary boundary]
- `packages/contracts/` — [shared schemas/types when multi-surface; contract-first single source of truth]
- `shipglows_data/` — canonical project governance, technical map (`shipglows_data/technical/code-docs-map.md`), and scoped zone memory (`shipglows_data/memory/`).

## Where Things Live

| You need | Look in |
| --- | --- |
| Technical map and validation rules | `shipglows_data/technical/code-docs-map.md` |
| Domain context and invariants | `shipglows_data/technical/context.md` |
| Shared schemas and API contracts | `[packages/contracts/]` |
| Auth, permissions, and boundaries | `[src/auth/]` |
| Database client and migrations | `[db/migrations/]` |
| Design tokens and UI primitives | `[src/design/]` |
| Active tasks and specs | `shipglows_data/workflow/TASKS.md` |

Self-maintaining rule: if you had to search across multiple files for a recurring entrypoint, contract, or boundary that belongs here, add one row in the same commit.

## Verification Commands

- Managed dev server: `shipglows-dev` / `s` only (never run `npm run dev`, `pnpm dev`, or `flutter run` manually to verify).
- Typecheck & lint: `[project typecheck + lint command]`
- Unit & integration tests: `[project test command]`

## Critical Coding & Contract Rules

- **Contract-first & strict typing:** edit shared schemas (`packages/contracts/`) first, infer runtime types directly from schemas (no duplicate hand-written interfaces), then update server and client; write strict TypeScript/typed code from the start (`noImplicitAny`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `verbatimModuleSyntax`; zero bare `: any`, unjustified `as`/`!`, or `@ts-expect-error` without an upstream issue reference).
- **Ask before breaking changes:** confirm with the operator before altering a public API shape, DB schema, or shared cross-surface contract; note adjacent out-of-scope defects in the summary rather than fixing them unprompted.
- **Database & API query hygiene:** keep migrations append-only (never edit an applied migration) with new query indexes in the same migration; filter, sort, aggregate, and paginate in SQL (default limit + hard max cap, no `SELECT *`, no N+1); verify `EXPLAIN ANALYZE` above ~10k rows and run a data-read performance pass (`p95 <= 200 ms` target unless declared otherwise).
- **Errors & logging:** zero empty `catch` or `catch { console.log }` log-and-swallow; throw typed domain errors with `{ error: { code, message, details? } }`, HTTP `422` for schema validation issues, true `5xx` for unexpected failures, and structured redacted logs (`requestId`, `userId`, `entityId`).
- **Root cleanliness:** do not add unprompted files or folders at the repository root.

## Failure Log

<!-- This section is a repo-specific failure log, not a wishlist. Every line below exists because something went wrong at least once. On an error, operator correction, or undocumented repo trap, append one imperative repo-specific line in the same commit and mention it in the summary. Move multi-step workflows to shipglows_data/. -->

- [Example — replace with real repo traps] Never bypass `s start` with a manual dev server; background watchers do not satisfy managed verification.

## ShipGlows Development Mode

- `development_mode`: `[local | vercel-preview-push | hybrid]`
- `last_reviewed`: `YYYY-MM-DD`
