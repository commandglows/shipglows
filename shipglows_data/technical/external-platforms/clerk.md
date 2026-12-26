---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: ShipGlows
created: "2026-05-24"
updated: "2026-12-26"
status: draft
source_skill: sg-docs
scope: external-platform-clerk
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/documentation-freshness-gate.md
  - skills/109-sg-auth-debug/SKILL.md
  - skills/109-sg-auth-debug/references/clerk.md
  - skills/109-sg-auth-debug/references/astro-clerk.md
  - skills/109-sg-auth-debug/references/convex-clerk.md
  - templates/project_platform_usage.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "Fresh external docs checked on 2026-05-24 against Clerk webhooks, JWT templates, and Convex integration docs."
  - "Operator decision 2026-10-26: Clerk is the single identity provider for every Diane-operated product (one Clerk app per product); Flutter uses hosted OIDC Authorization Code + PKCE via shipglows_clerk_auth (beta clerk_flutter SDK is banned); React/Next.js are not used in ShipGlows."
  - "2026-12-26 primary-source review: clerk.com/changelog (Dec 4/15 RSA-2048 -> RSA-3072 signing keys, Dec 18 Personal Agent Protocol /.well-known/poppy.json, @clerk/astro 4.2.1, @clerk/backend 3.41.0)."
next_review: "2027-06-26"
next_step: "/sg-docs technical audit"
---

# Clerk Platform Note

## Purpose

Global ShipGlows cheat sheet for Clerk freshness checks across `@clerk/astro`, Flutter hosted OIDC + PKCE (`shipglows_clerk_auth`), Convex JWT templates and `auth.config.ts`, Svix webhooks, signing-key rotation, organizations, reverification, and Clerk CLI workflows. React and Next.js are not used in ShipGlows, and the beta Clerk Flutter SDK (`clerk_flutter`) is banned.

## Source Map

Primary sources for Freshness Gate:

| Need | Source |
| --- | --- |
| Astro quickstart & integration (`@clerk/astro`) | https://clerk.com/docs/astro/getting-started/quickstart , https://clerk.com/docs/reference/astro/integration |
| Signing keys & RSA-3072 key rotation | https://clerk.com/docs/guides/sessions/signing-keys |
| Session token size limits (4 KB cookie) | https://clerk.com/docs/guides/sessions/session-tokens#size-limitations |
| Personal Agent Protocol (`poppy.json`) | https://clerk.com/docs/guides/ai/personal-agent-protocol |
| Webhooks overview (Svix) | https://clerk.com/docs/guides/development/webhooks/overview |
| Sync Clerk data with backend | https://clerk.com/docs/users/sync-data-to-your-backend |
| JWT templates | https://clerk.com/docs/backend-requests/making/jwt-templates |
| Convex integration | https://clerk.com/docs/integrations/databases/convex |
| Clerk changelog | https://clerk.com/changelog |

Freshness evidence on 2026-12-26 (`@clerk/astro` `4.2.1`, `@clerk/backend` `3.41.0`):

- **RSA-2048 -> RSA-3072 signing key transition (Dec 4 / Dec 15, 2026):** new Clerk apps use RSA-3072 since Dec 4; existing apps can switch per instance (development first, then production). Tokens remain RS256 and grow by ~170 characters — verify custom session claims stay within the **4 KB cookie size limit**. JWKS-based verifiers transition automatically; apps using pinned public keys (`jwtKey`, `CLERK_JWT_KEY`, custom gateways) MUST add the new key and redeploy (`@clerk/backend >= 3.38.0` on Core 3, or `>= 2.36.0` on Core 2) BEFORE switching. Retired keys keep verifying for 30 days, then auto-revoke (rotate long-lived M2M/template JWTs beforehand).
- **`@clerk/astro` 4.2+ & Personal Agent Protocol (`/.well-known/poppy.json`, Dec 18, 2026):** `clerkMiddleware({ poppy: { apis: [...] } })` enables opt-in human-in-the-loop agent discovery and MCP server listing (paired with `@clerk/mcp-tools`) on on-demand routes.
- **ShipGlows architecture:** one Clerk application per Diane-operated product. Astro keeps `output: 'static'` with per-route `export const prerender = false`, an SSR adapter, and `@shipglows/astro-perf/clerk` (`deferredClerk` + `createSelectiveClerkMiddleware`) so public pages skip ~140 KB client JS and anonymous requests avoid unnecessary JWT verification. Flutter signs in through Clerk hosted pages with OIDC Authorization Code + PKCE (`shipglows_clerk_auth`), never the beta `clerk_flutter` SDK. Prefer Clerk CLI for config/diagnostics.
- Clerk webhooks use Svix and require a webhook signing secret from the Clerk Dashboard. Convex integration requires a `convex` JWT template and synchronized `convex/auth.config.*`.

## Freshness Gate Use

Use `fresh-docs checked` for Clerk decisions only after checking the relevant Clerk SDK/framework docs and local project auth configuration.

Use `fresh-docs gap` when:

- Auth behavior affects protected routes, callbacks, cookies, sessions, signing-key rotation, organizations, webhooks, or Convex auth without checking current Clerk docs and local env/config.
- Code depends on `@clerk/astro` or `@clerk/backend` without identifying the pinned package version and matching docs.
- Webhook handlers are changed without verifying Svix signature validation and event coverage.
- A project uses Clerk but lacks `shipglows_data/technical/platforms/clerk.md`.

Use `fresh-docs conflict` when current Clerk docs contradict local docs, route assumptions, or a planned implementation (for example proposing `clerk_flutter` beta or React/Next.js SDKs).

## ShipGlows Decision Rules

- Auth is a security boundary, not UI state. Protected data and privileged actions require server/backend authorization, never only signed-in UI components.
- For Astro, keep `output: 'static'` by default with per-route `export const prerender = false`, verify `clerkMiddleware()` / `createSelectiveClerkMiddleware()` protects intended routes explicitly (not public/callback/sign-in routes), and use `deferredClerk` so public pages avoid ~140 KB client JS.
- For Flutter, use `shipglows_clerk_auth` (hosted OIDC Authorization Code + PKCE, app-scheme redirect on mobile, loopback on desktop). Never install or extend the beta `clerk_flutter` SDK.
- Before switching an instance to RSA-3072, check custom claim size against the 4 KB cookie limit and pre-deploy dual pinned keys (`@clerk/backend >= 3.38.0` on Core 3) if `jwtKey`/`CLERK_JWT_KEY` is used.
- For hosted auth, OAuth, cookies, callbacks, or deployed env behavior, local proof is not enough when the project's validation surface is preview/prod.
- Webhooks must verify Clerk/Svix signatures before mutating local data; do not treat Clerk profile data as application authorization without explicit role/entitlement mapping.
- For Convex integration, check both Clerk JWT template/issuer configuration and Convex `auth.config.*` sync.
- Prefer Clerk CLI for config and diagnostics; use reverification or equivalent confirmation for sensitive actions (billing, account deletion, credentials, admin).

## Common Project-Local Fields

A project using Clerk should maintain `<governance-root>/shipglows_data/technical/platforms/clerk.md` with:

- `@clerk/astro` / `@clerk/backend` / `shipglows_clerk_auth` versions
- publishable-key env var names and secret-key env var names, never values
- sign-in, sign-up, callback, OAuth, and allowed redirect/domain policy
- signing-key algorithm state (RSA-2048 vs RSA-3072) and pinned-key usage (if any)
- protected route/middleware strategy and `poppy.json` opt-in state
- webhook endpoint list and event types
- JWT templates and downstream Convex/backend consumers
- validation surface and browser/auth proof route

Use `templates/project_platform_usage.md` as the starter structure.

## Security Notes

- Never store Clerk secret keys, webhook signing secrets, session tokens, JWTs, cookies, auth codes, raw webhook bodies with PII, or dashboard tokens in ShipGlows docs.
- Treat publishable keys as non-secret but project-identifying; never mix `pk_test_` with `sk_live_` or `pk_live_` with `sk_test_`.
- Redact user IDs and emails unless exact values are necessary and safe.
- Do not enable middleware debug logs in production without a narrow reason.

## Validation

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/clerk.md
rg -n "Freshness Gate|Source Map|ShipGlows Decision Rules|Maintenance Rule" shipglows_data/technical/external-platforms/clerk.md
```

## Reader Checklist

- `@clerk/astro`, `shipglows_clerk_auth`, `clerkMiddleware`, Clerk env vars, or Clerk webhook code found -> check for project-local Clerk usage note.
- Clerk + Convex found -> read both provider notes and project usage notes.
- Signing-key rotation to RSA-3072 -> verify 4 KB cookie budget, dual pinned keys (`@clerk/backend >= 3.38.0`), and long-lived JWT rotation before the 30-day revocation window.
- Protected route or webhook changed -> verify server-side protection/signature validation.
- OAuth/callback failure -> require hosted proof when the project depends on deployed domains or provider dashboard settings.

## Maintenance Rule

Update this note when Clerk SDK, Astro middleware, `shipglows_clerk_auth` OIDC flow, signing-key rotation, webhook, JWT template, Personal Agent Protocol, or Convex integration behavior changes.
