---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-28"
status: active
source_skill: 900-shipglows-core
scope: convex-engineering-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/technical/external-platforms/convex.md
  - skills/references/operator-roles/convex-specialist.md
  - skills/109-sg-auth-debug/references/convex-clerk.md
  - skills/109-sg-auth-debug/references/convex-tooling.md
  - templates/two_account_isolation_test_playbook.md
depends_on:
  - artifact: skills/references/preferred-stacks.md
    artifact_version: "1.5.1"
    required_status: active
  - artifact: skills/references/owasp-stack-vulnerability-class-checklist.md
    artifact_version: "1.3.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-26: Distilled from shipglows_data/technical/external-platforms/convex.md (0.2.0, Convex 1.52.0 & @convex-dev/eslint-plugin 6.0.1), skills/109-sg-auth-debug/references/convex-tooling.md, convex-clerk.md, owasp-stack-vulnerability-class-checklist.md (1.3.0), and live ShipGlows backend conventions (Flutter HTTP bearer + Astro TypeScript clients, Clerk sole identity owner)."
next_review: "2027-06-26"
next_step: "/103-sg-verify convex engineering playbook"
---

# Convex Engineering Playbook

## 1. Purpose And When To Load

Load this playbook when creating, editing, reviewing, upgrading, or debugging Convex backend code in a ShipGlows project: `convex/schema.ts`, public or internal queries/mutations/actions, HTTP endpoints, crons, scheduled functions, components, `convex.json`, `auth.config.ts`, or backend package dependencies.

Do not load it for Flutter-only UI work (`flutter-engineering-playbook.md`) or Astro static pages (`astro-site-playbook.md`). ShipGlows clients talk to Convex through **Flutter HTTP bearer calls** or **Astro TypeScript clients** (`ConvexHttpClient` / `ConvexClient`); Clerk is the sole identity provider for Diane-operated suite products.

Linked canonical references:
- Platform note and freshness source map: `shipglows_data/technical/external-platforms/convex.md`
- Tooling, CLI, and MCP flags: `skills/109-sg-auth-debug/references/convex-tooling.md`
- Clerk + Convex identity debugging: `skills/109-sg-auth-debug/references/convex-clerk.md`
- Cross-account isolation proof: `templates/two_account_isolation_test_playbook.md`

## 2. Operator And Runtime Gates

- **CX-OPS-1 (Minimum version & runtime):** Target `convex >= 1.52.0` on **Node 22+** (Node 20 is EOL and rejected by the CLI). Check local, CI, Docker, and Vercel Node versions before upgrading. Version `>= 1.51.2` is mandatory for MCP production safety guards and local `workspace:`/`link:`/`portal:` bundling; `>= 1.52.0` adds standalone `signJwt`, `v.function()` env vars, and non-zero CLI exit codes on non-retryable push failures.
- **CX-OPS-2 (Auth config sync):** After any edit to `convex/auth.config.*`, run `npx convex dev` or `npx convex deploy` (when authorized) before trusting auth or API test results.
- **CX-OPS-3 (Governance hygiene):** Run `npx convex ai-files disable` when Convex's auto-injected `AGENTS.md`/`CLAUDE.md` snippet conflicts with ShipGlows governance files. After upgrading `convex`, rerun `npx convex plugins install` so agent tooling stays aligned.
- **CX-OPS-4 (MCP production safety):** Check `allowedTools` in MCP `status`. Production read-only `data`, `logs`, and `runOneoffQuery` require `--cautiously-allow-production-pii` (or `--dangerously-enable-production-deployments`); production `run` and env-var tools require `--dangerously-enable-production-deployments`. Strictly read-only production checks respect standing operator authorization; any production write, deploy, or env mutation requires explicit approval.
- **CX-OPS-5 (Deployment identity & secrets):** Know whether the active target is local, personal dev, preview, staging, or production before reading logs or debugging. Use Doppler via declared dev/staging scopes only; never store or print `CONVEX_DEPLOY_KEY`, JWTs, issuer secrets, or webhook signing secrets.
- **CX-OPS-6 (Docs match):** Prefer version-matched docs shipped in `node_modules/convex/docs/` alongside `https://ship.convex.dev/changelog` when verifying version-specific APIs.

## 3. Schema, Indexes And Bundling

- **CX-DATA-1 (Strict validators):** Declare explicit `v.*` argument (and return, where practical) validators on every public `query`, `mutation`, and `action`. Never spread untrusted client objects directly into `ctx.db.insert` or `ctx.db.patch`.
- **CX-DATA-2 (Component callbacks & env vars):** Use `v.function()` (Convex `>= 1.49`; env vars in `1.52.0+`) for function-typed component callbacks and env vars instead of `v.string()` stand-ins.
- **CX-DATA-3 (Indexed reads):** Query growing tables through explicit indexes defined in `convex/schema.ts`. Avoid unbounded `.collect()` scans behind reactive queries or user-triggered endpoints.
- **CX-DATA-4 (Safe migrations):** Treat schema and index changes against existing production data as expand-then-backfill-then-contract operations. Never force breaking schema edits without a backfill/rollback plan.
- **CX-DATA-5 (Generated files & local bundling):** Never hand-edit `convex/_generated/*`. On `convex >= 1.51.2`, `workspace:`, `link:`, and `portal:` dependencies bundle locally even when `externalPackages` includes `"*"`, preventing accidental npm registry substitution.

## 4. Functions, Atomicity And Determinism

- **CX-FN-1 (Public vs internal split):** Keep privileged helpers, cron targets, webhook follow-ups, and multi-step write primitives as `internalQuery`, `internalMutation`, or `internalAction`. Expose only caller-safe operations publicly.
- **CX-FN-2 (Single-mutation atomicity):** Perform check-then-act transitions affecting money, credits, quotas, entitlements, coupons, or state machines inside **one transactional mutation**. Never read in an action and commit via a separate unguarded mutation.
- **CX-FN-3 (Query determinism):** Enable `@convex-dev/eslint-plugin >= 6.0.1` with `@convex-dev/no-time-or-random-in-queries` so `Date.now()`, `new Date()`, and `Math.random()` never break query caching or reactivity.
- **CX-FN-4 (Node actions & side effects):** Node.js actions support up to **2 GiB RAM** (`>= 1.51.0`). External HTTP/API side effects are NOT automatically retried like internal Convex transactions — track durable status/idempotency keys and handle explicit retries.
- **CX-FN-5 (Standalone `signJwt`):** Import standalone `signJwt` from `convex/server` (default-runtime actions, HTTP actions, and mutations in `1.52.0+`). Do not use deprecated `ctx.auth.signJwt`.
- **CX-FN-6 (Push failure visibility):** Do not swallow non-zero exit codes from `npx convex dev` / `deploy` (`>= 1.52.0` fails loudly on non-retryable push failures).

## 5. Auth, Authorization And Trust Boundaries

- **CX-SEC-1 (Clerk sole identity owner):** Never adopt Convex Auth 2.0 on ShipGlows suite products. Verify Clerk issuer (`domain`) and audience (`applicationID`, typically `convex`) in `convex/auth.config.ts`.
- **CX-SEC-2 (Server-derived identity):** Every protected public function resolves identity via `ctx.auth.getUserIdentity()` and maps users by stable `identity.tokenIdentifier` (not mutable email or client-supplied `userId`, `clerkId`, `role`, or `plan` arguments). Never authorize on Clerk `unsafeMetadata`.
- **CX-SEC-3 (Document ownership):** Every function accepting `v.id(...)` or calling `ctx.db.get`/`patch`/`replace`/`delete` verifies caller auth AND document/tenant ownership before reading or mutating.
- **CX-SEC-4 (Scheduled functions & crons):** Auth is **not** propagated to scheduled functions or crons. Pass durable user/tenant identifiers explicitly and re-check authorization/invariants where required.
- **CX-SEC-5 (HTTP actions & webhooks):** Treat HTTP endpoints as untrusted boundaries. Verify Clerk (Svix) or Stripe webhook signatures over the **raw body** with timestamp tolerance before parsing side effects, and deduplicate by provider event ID. Enforce strict CORS (never `*` with credentials) and SSRF host/IP allowlists on outbound fetches.
- **CX-SEC-6 (Two-account isolation proof):** For protected resources, prove with automated tests following `templates/two_account_isolation_test_playbook.md` that anonymous callers and Account B cannot read, list, update, or delete Account A's records.

## 6. Banned Anti-Patterns

- Accepting `userId`, `ownerId`, `role`, `plan`, or prices from client args without server verification.
- Using `ctx.auth.signJwt` (deprecated in Convex 1.52.0) instead of standalone `signJwt` from `convex/server`.
- Adopting Convex Auth 2.0 on suite products instead of Clerk.
- Running on `convex < 1.51.2` (misses MCP production guard and local `workspace:`/`link:` bundling fix) or Node 20.
- Hand-editing `convex/_generated/*` or committing `CONVEX_DEPLOY_KEY` / raw JWT payloads in logs or docs.
- Spreading raw client objects into `ctx.db.insert`/`patch` or doing non-atomic read-in-action then write-in-mutation entitlement grants.
- Leaving `Date.now()` or `Math.random()` inside queries without `@convex-dev/no-time-or-random-in-queries`.
- Letting Convex auto-inject conflicting `AGENTS.md` / `CLAUDE.md` snippets instead of disabling with `npx convex ai-files disable`.
- **AI code slop:** lazy `v.any()` / `v.optional(v.any())` validator escape hatches; `try/catch` masking `ConvexError` as `null`/`[]` or uselessly rethrowing; hand-duplicated TypeScript interfaces instead of `Doc<"table">` / `Infer<typeof validator>`; speculative compatibility aliases or dead feature flags.

## 7. Definition Of Done

- `convex >= 1.52.0` declared (or pinned upgrade gap explicitly noted) on Node 22+.
- Proportional checks run and green: project Convex typecheck (`npx convex typecheck` / `tsc`), focused unit/integration tests, ESLint (`@convex-dev/eslint-plugin >= 6.0.1` when configured), `shipglows stack scan -ProjectPath <root> -Checks`, and `tools/security_pattern_probe.py` on security-relevant diffs.
- `convex/auth.config.*` synced after changes; no `convex/_generated/*` hand edits.
- Two-account isolation verified for any new or modified protected `v.id(...)` / multi-tenant function.
- Project-local `shipglows_data/technical/platforms/convex.md` reflects changed deployments, env var names (never values), indexes, or crons.

## 8. Pressure Scenarios

- **`CONVEX-ENG-001` IDOR on `v.id(...)` read:** A public `query` checks `ctx.auth.getUserIdentity() !== null` and returns `ctx.db.get(args.id)` without comparing `doc.ownerId` / `tokenIdentifier`. Fail review; require ownership enforcement and a two-account denial test.
- **`CONVEX-ENG-002` Legacy `1.50.x` with `workspace:` / `link:` package:** A backend depends on a local sibling engine via `link:` while staying on `convex 1.50.x`. Flag `convex-version-below-1-52` error; upgrade to `>= 1.52.0` so local bundling cannot substitute an npm package and MCP production gates are enforced.
- **`CONVEX-ENG-003` Action-split credit grant:** An action checks remaining credits with one query, calls a paid API, then invokes a mutation to deduct credits. Fail review; move the quota/credit reservation atomically into a single mutation before the paid call.
- **`CONVEX-ENG-004` Deprecated `ctx.auth.signJwt` & non-deterministic query:** New code calls `ctx.auth.signJwt(...)` and filters rows using `Date.now()` inside a `query`. Switch to standalone `signJwt` from `convex/server`, pass explicit time bounds as query args, and enable `@convex-dev/no-time-or-random-in-queries`.
- **`CONVEX-ENG-005` Unsynced auth config or scheduled auth assumption:** After updating `convex/auth.config.ts`, tests run without `npx convex dev` / deploy sync, or a scheduled mutation reads `ctx.auth.getUserIdentity()` assuming the caller's session persists. Stop; sync auth config first and pass durable account identifiers explicitly into scheduled internal functions.
