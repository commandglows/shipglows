# Astro + Clerk Auth Debug Reference

Use this reference when a ShipGlows site is built with Astro and Clerk.

Sources checked:
- https://clerk.com/docs/astro/getting-started/quickstart
- https://clerk.com/docs/reference/astro/integration

- https://clerk.com/changelog
- https://clerk.com/docs/guides/sessions/signing-keys
- https://clerk.com/docs/guides/ai/personal-agent-protocol

Last reviewed: 2026-12-26 (`@clerk/astro` 4.2.1, `@astrojs/vercel` 12.0.3, RSA-3072 transition)

## Ideal Flow

1. `@clerk/astro` is installed.
2. `.env` / Doppler contains `PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY`.
3. `astro.config.mjs` registers the `clerk()` integration (prefer `deferredClerk()` from `@shipglows/astro-perf/clerk` on sites mixing public marketing pages and auth so public pages skip ~140 KB client JS).
4. Astro keeps `output: "static"` by default with an SSR adapter (`@astrojs/vercel >= 12.0.3`) and per-route `export const prerender = false` on auth-dependent pages/endpoints (`output: "server"` only when most routes require SSR).
5. `src/middleware.ts` or root `middleware.ts` exports `onRequest = clerkMiddleware()` (prefer `createSelectiveClerkMiddleware()` so anonymous requests to public pages skip unnecessary JWT checks).
6. Routes are public by default, and protected routes explicitly opt in to protection.
7. UI uses `@clerk/astro/components` such as `Show`, `SignInButton`, `SignUpButton`, and `UserButton`, or Account Portal links.

## Files And Config To Inspect

- `astro.config.mjs`
- `src/middleware.ts` or root `middleware.ts`
- `.env`, hosting env, and build/deploy env
- layouts importing `@clerk/astro/components`
- pages that expect signed-in/signed-out rendering
- integration options passed to `clerk()`

## Astro-Specific Checks

- `PUBLIC_CLERK_PUBLISHABLE_KEY` is public by design; `CLERK_SECRET_KEY` must stay server-only.
- `output: "static"` + SSR adapter + per-route `export const prerender = false` is the ShipGlows default for auth-dependent routes (`output: "server"` only when most routes require server-side auth).
- `@clerk/astro >= 4.2.0` supports `clerkMiddleware({ poppy: ... })` to serve `/.well-known/poppy.json` for opt-in Personal Agent Protocol discovery on on-demand routes.
- RSA-3072 signing keys add ~170 characters per token — check custom session claims against the 4 KB cookie limit and pre-deploy dual pinned keys (`@clerk/backend >= 3.38.0` on Core 3) if `jwtKey`/`CLERK_JWT_KEY` is used.
- `clerkMiddleware()` does not protect routes by default. Protection must be explicit.
- If using `/src`, middleware belongs in `/src/middleware.ts`.
- If not using `/src`, middleware belongs at project root next to `.env`.
- Account Portal is used by default when no custom sign-in/sign-up URLs are configured.
- Integration options such as `proxyUrl`, `isSatellite`, `signInFallbackRedirectUrl`, and `prefetchUI` can affect auth behavior.

## Browser Evidence To Capture

- Whether the Astro page renders signed-in or signed-out content correctly.
- Whether sign-in opens modal mode or navigates to Account Portal as expected.
- Redirect URL before and after Account Portal.
- Network failures for `@clerk/ui`, Clerk Frontend API, or middleware-protected routes.
- Whether SSR output and client hydration disagree about auth state.

## Common Failure Modes

- Missing SSR adapter or missing `export const prerender = false` (or `output: "server"`) when server auth is expected.
- Middleware file placed in the wrong directory for the Astro project layout.
- Assuming `clerkMiddleware()` protects all routes automatically.
- `CLERK_SECRET_KEY` absent in the deploy environment.
- Using Next.js env names like `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` in an Astro site instead of `PUBLIC_CLERK_PUBLISHABLE_KEY`.
- Account Portal redirect works but returns to a missing or protected route.
- CSP or script loading blocks Clerk UI, especially with Astro's built-in `security.csp` (external Clerk scripts need explicit allowlisting/hash handling; verify on a cleaned-up local build).
- Reverse proxy setup needs `proxyUrl` but the integration config does not provide it.

## Debug Checklist

- Confirm this is an Astro site, not Next.js.
- Verify `@clerk/astro` and the `clerk()` integration are present.
- Verify env names match Astro conventions.
- Verify SSR adapter and per-route `prerender = false` (or `output: "server"` when most routes are authenticated).
- Verify middleware location and exported `onRequest`.
- Reproduce with Playwright and capture Account Portal or modal behavior.
- If route protection is wrong, inspect explicit route matcher/protection code rather than assuming global protection.
