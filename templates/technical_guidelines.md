---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: "[project name]"
created: "YYYY-MM-DD"
updated: "2026-12-06"
status: draft
source_skill: sg-docs
scope: guidelines
owner: "[owner]"
confidence: medium
risk_level: medium
task_branch_policy: forbidden
worktree_policy: forbidden
linked_systems: []
security_impact: yes
docs_impact: yes
evidence: []
depends_on: []
supersedes: []
next_review: "YYYY-MM-DD"
next_step: "/sg-docs audit"
---

# Technical Guidelines

## Stack

## Domain Vocabulary

Use one word per concept consistently across code, API routes, DB columns, and UI copy:

| Concept | Use | Never |
| --- | --- | --- |
| `[Domain concept]` | `[canonical term]` | `[synonym 1, synonym 2]` |

- Verbs & booleans: standardize CRUD verbs (`create`, `get`, `list`, `update`, `delete` over mixed `fetch`/`remove`/`save`/`handle`) and assertion booleans (`is*`, `has*`, `can*`).

## Backend, Data & Error Contracts

- **Contract-first & strict typing:** update `packages/contracts/` (or shared schemas) first, infer API/client types from schemas (no hand-written duplicate types), then update server and client; write strict types from the start (no bare `: any`, unjustified `as`/`!`, or `@ts-expect-error` without an upstream issue reference; enable `strict`, `noImplicitAny`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `verbatimModuleSyntax` in TS).
- **Migrations & SQL hygiene:** keep DB migrations append-only with new indexes in the same migration; filter/sort/aggregate/paginate in SQL (default limit + hard max cap, no `SELECT *`, no N+1); verify `EXPLAIN ANALYZE` above ~10k rows and run an explicit data-read performance pass (`p95 <= 200 ms` internal target unless declared otherwise).
- **Errors & structured logging:** zero empty `catch` or `catch { console.log }` log-and-swallow; return `{ error: { code, message, details? } }` (`422` validation issues, true `5xx` for unexpected errors, actionable client copy mapped per code); log structured events with correlation IDs (`requestId`, `userId`, `entityId`), never bare strings.

## Critical Rules

`task_branch_policy` and `worktree_policy` independently govern silent creation
of temporary branches and worktrees. Missing or invalid values default to
`forbidden`. `allowed` is durable permission, never a requirement or
preference. This setting does not authorize unrelated Git writes or override
applicable `AGENTS.md` and execution-posture rules.

## Preferred Patterns

## Anti-Patterns

## Validation Expectations

## Documentation Expectations
