---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: ShipGlows
created: "2026-05-24"
updated: "2026-12-26"
status: draft
source_skill: sg-docs
scope: external-platform-convex
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/documentation-freshness-gate.md
  - skills/109-sg-auth-debug/references/convex-clerk.md
  - skills/109-sg-auth-debug/references/convex-tooling.md
  - templates/project_platform_usage.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "Fresh external docs checked on 2026-05-24 against Convex production, project configuration, deployment, auth, Clerk, indexes, scheduled functions, and local deployment docs."
  - "2026-12-26 primary-source review: ship.convex.dev/changelog (convex 1.50-1.52.0, @convex-dev/eslint-plugin 6.0.1), standalone signJwt from convex/server, v.function() env vars, non-zero CLI exit code on push failure, MCP production safety flags & allowedTools, local workspace:/link:/portal: bundling fix, 2 GiB Node actions, ai-files disable, and no-time-or-random-in-queries lint rule."
next_review: "2027-06-26"
next_step: "/sg-docs technical audit"
---

# Convex Platform Note

## Purpose

This note is the global ShipGlows/Chiclou cheat sheet for Convex-related freshness checks. Use it before relying on assumptions about Convex deployments, generated APIs, auth propagation, Clerk integration, schema/index changes, scheduled functions, preview/staging environments, local deployments, or production deploy keys.

It does not replace Convex documentation. It records the source map and ShipGlows rules agents should use before changing Convex code, deployment configuration, auth logic, or project-local Convex usage docs.

## Source Map

Primary sources for Freshness Gate:

| Need | Source |
| --- | --- |
| Production deployment model | https://docs.convex.dev/production |
| Project configuration and CI deploy keys | https://docs.convex.dev/production/project-configuration |
| Multiple and preview deployments | https://docs.convex.dev/production/multiple-deployments |
| Deployment dashboard model | https://docs.convex.dev/dashboard/deployments/ |
| HTTP API (Flutter client) | https://docs.convex.dev/http-api/ |
| Functions & TypeScript clients (`ConvexHttpClient` / `ConvexClient`) | https://docs.convex.dev/functions/ |
| `convex.json` configuration | https://docs.convex.dev/config/convex.json |
| Product changelog | https://ship.convex.dev/changelog |
| Authentication overview | https://docs.convex.dev/auth |
| Convex with Clerk | https://docs.convex.dev/auth/clerk |
| Database model | https://docs.convex.dev/database |
| Indexes | https://docs.convex.dev/database/reading-data/indexes/ |
| Scheduled functions | https://docs.convex.dev/scheduling/scheduled-functions |
| Local deployments | https://docs.convex.dev/cli/local-deployments |

Freshness evidence on 2026-05-24:

- Convex production docs describe one shared production deployment, personal development deployments, and preview deployments for testing before production.
- Project configuration docs describe `CONVEX_DEPLOYMENT`, client deployment URL variables, `npx convex deploy`, and `CONVEX_DEPLOY_KEY` for CI.
- Convex Clerk docs require backend auth configuration via `auth.config.ts`/`auth.config.js`, syncing with `npx convex dev` or `npx convex deploy`, and passing verified Clerk JWTs on client requests (no React hooks in ShipGlows; Flutter uses HTTP bearer tokens and Astro uses TypeScript clients).
- Convex scheduled functions docs state that auth is not propagated to scheduled functions; required user information must be passed explicitly.
- Local deployments are development-only unless explicitly self-hosting production via the open source backend; local deployment responses/logs can expose development detail.

Freshness evidence on 2026-12-26 (Convex 1.49 -> 1.52.0 & `@convex-dev/eslint-plugin` 6.0.1):

- **Convex 1.52.0 (Dec 17, 2026):** `signJwt` is a standalone export from `convex/server` (works in default-runtime actions, HTTP actions, and mutations; `ctx.auth.signJwt` deprecated); components support `v.function()` in env vars; `npx convex dev` exits non-zero on non-retryable push failures (previously exited 0); version-matched docs ship in `node_modules/convex/docs/`.
- **Convex 1.51.2 (Dec 9, 2026):** MCP production safety hardened (production `data`, `logs`, and `runOneoffQuery` require `--cautiously-allow-production-pii` or `--dangerously-enable-production-deployments`; `run` and env-var tools require `--dangerously-enable-production-deployments`; `status` reports `allowedTools: "all" | "readOnly" | "metadataOnly"`); `workspace:`, `link:`, and `portal:` dependencies are always bundled locally even when `externalPackages` includes `"*"` (prevents unintended npm substitution); CLI auto-injects an `AGENTS.md`/`CLAUDE.md` snippet unless disabled with `npx convex ai-files disable`.
- **Convex 1.50–1.51 (Dec 2026):** tightened local CLI credential file permissions; Node.js actions support up to **2 GiB RAM** (`>= 1.51.0`); per-deployment resource limits and schema annotations (Dec 14); Project Recovery (Dec 4); S3 Export (beta, Pro/Business); Node `22+` required since `1.49`.
- **`@convex-dev/eslint-plugin` 6.0.1:** adds `@convex-dev/no-time-or-random-in-queries` to catch non-deterministic queries (supports ESLint, Oxlint, and Bun).

## Freshness Gate Use

Use `fresh-docs checked` for Convex decisions only after checking the relevant Convex docs and local project deployment/config evidence.

Use `fresh-docs gap` when:

- Convex code or generated API is changed but local `convex/_generated/*`, schema, or deployment target was not inspected.
- Auth behavior depends on Clerk or another provider but `auth.config.*`, provider issuer, and deployment sync were not checked.
- Scheduled functions or actions have side effects but retry/idempotency behavior was not reviewed.
- A project uses Convex but lacks `shipglows_data/technical/platforms/convex.md`.

Use `fresh-docs conflict` when current Convex docs contradict local docs, deployment assumptions, or a planned implementation.

## ShipGlows Decision Rules

- Treat Convex deployment identity as part of product truth. Know whether the code targets local, personal dev, preview, staging, or production before debugging or verifying.
- Do not treat frontend auth state alone as proof of Convex backend auth. Use Convex-specific auth state and verify backend provider configuration.
- After changing `convex/auth.config.*`, require `npx convex dev` or `npx convex deploy` before trusting auth retests.
- Mutations that affect money, credits, destructive actions, quotas, or external side effects must be idempotent or explicitly protected against duplicate submission.
- Actions may perform external side effects and are not automatically retried like internal Convex retries. Use explicit retry/state patterns when reliability matters.
- Scheduled function auth is not implicitly inherited. Pass durable user/account identifiers and re-check authorization where relevant.
- Schema and index changes must consider existing production data. Do not force schema changes without migration/backfill strategy.
- Prefer indexed queries for growing tables; avoid broad scans hidden behind reactive queries.
- Convex >= 1.49 needs Node 22+; upgrade surfaces below `1.51.2` to `>= 1.52.0` to gain the MCP production guard, local `workspace:`/`link:` bundling fix, and non-zero CLI exit on push failure. Check local, CI, Docker and Vercel Node versions before upgrading.
- Run `npx convex ai-files disable` when Convex's auto-injected `AGENTS.md`/`CLAUDE.md` snippet conflicts with ShipGlows governance docs.
- Use standalone `signJwt` from `convex/server` (not deprecated `ctx.auth.signJwt`), use `v.function()` for component callback args and env vars, and enable `@convex-dev/no-time-or-random-in-queries` (`@convex-dev/eslint-plugin >= 6.0.1`).
- Never adopt Convex Auth 2.0 on suite products — Clerk remains the sole identity provider. `npx convex plugins install` installs or upgrades the Convex agent plugin for Claude Code and Codex. Details: `skills/109-sg-auth-debug/references/convex-tooling.md`.

## Common Project-Local Fields

A project using Convex should maintain `<governance-root>/shipglows_data/technical/platforms/convex.md` with:

- project and deployment names, excluding secrets
- local/dev/preview/prod deployment strategy
- client deployment URL env var names
- deploy key secret name only, never value
- auth provider and issuer-domain strategy
- schema/index invariants and migration notes
- scheduled function, cron, action, and webhook side effects
- validation commands and dashboard/MCP/CLI evidence route

Use `templates/project_platform_usage.md` as the starter structure.

## Security Notes

- Never store `CONVEX_DEPLOY_KEY`, dashboard tokens, auth issuer secrets, webhook secrets, or raw production documents in ShipGlows docs.
- Treat Convex actions and HTTP endpoints as trust-boundary code.
- Treat generated API files as build artifacts derived from Convex functions; do not hand-edit them.
- For auth failures, avoid logging JWTs or full identity payloads. Record redacted issuer, subject category, and deployment target only.
- Enforce two-account isolation (`templates/two_account_isolation_test_playbook.md`) and explicit `ctx.auth.getUserIdentity()` authorization checks in every protected query, mutation, action, and HTTP route.
- Respect MCP production gates (`--cautiously-allow-production-pii` / `--dangerously-enable-production-deployments`) and operator read-only vs write authority; check `allowedTools` in MCP `status`.

## Validation

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/convex.md
rg -n "Freshness Gate|Source Map|ShipGlows Decision Rules|Maintenance Rule" shipglows_data/technical/external-platforms/convex.md
```

## Reader Checklist

- `convex/`, `CONVEX_DEPLOYMENT`, `ConvexHttpClient`, `ConvexClient`, Flutter Convex HTTP calls, or generated API usage found -> check for project-local Convex usage note.
- Clerk + Convex auth issue -> check both Convex and Clerk global notes, then project-local usage notes.
- Scheduled functions/actions changed -> verify auth, retries, idempotency, and side effects.
- Schema/index changed -> verify migration/backfill and query performance implications.

## Maintenance Rule

Update this note when Convex deployment, auth, generated API, schema/index, scheduled function, action, preview deployment, local deployment, or CI deploy-key behavior changes.
