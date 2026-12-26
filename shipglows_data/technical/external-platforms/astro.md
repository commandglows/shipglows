---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.4.0"
project: ShipGlows
created: "2026-05-24"
updated: "2026-12-26"
status: draft
source_skill: sg-docs
scope: external-platform-astro
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/documentation-freshness-gate.md
  - skills/references/astro-site-playbook.md
  - skills/references/operator-roles/astro-specialist.md
  - shipglows_data/technical/public-site-and-content-runtime.md
  - shipglows_data/editorial/content-map.md
  - templates/project_platform_usage.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "Fresh external docs checked on 2026-05-24 against Astro deploy, content collections, environment variables, Firebase deploy, and v6 upgrade docs."
  - "2026-08-02 recovery-flow incident: an Astro script using define:vars emitted a classic browser script while retaining an ES-module import; a browser console smoke check caught the failure after static checks passed."
  - "Official Astro 7 docs checked on 2026-12-17: upgrade-to/v7, fonts, images, prefetch, caching, server-islands, and integrations-guide/vercel alongside ShipGlows astro-engine harmonization."
  - "Official Astro 7.5.2 docs checked on 2026-12-18: astro.build/blog/astro-750/ (portable build output, @astrojs/image-napi, astro build --timings from 7.4+, experimental.collectionStorageDrivers, experimental.svgOptimizer) alongside deferSentryClient, client:interact, <ShipGlowsFonts />, and astro-public-site blueprint."
  - "Official docs checked on 2026-12-26: astro.build/blog/astro-710/, astro-720/, astro-740/, astro-750/, docs.astro.build configuration-reference, api-reference, view-transitions, testing, markdown-content, @astrojs/vercel 12.0.3 changelog, and npm registry check (astro@7.5.3, @astrojs/vercel@12.0.3, @astrojs/markdown-satteri@0.5.1, @astrojs/sitemap@3.7.8, @astrojs/vue@7.1.7, tailwindcss@4.3.5; local Node 24.22.3)."
next_review: "2027-06-26"
next_step: "/sg-docs technical audit"
---

# Astro Platform Note

## Purpose

This note is the global ShipGlows/Chiclou cheat sheet for Astro-related freshness checks. Use it before relying on assumptions about Astro content collections, content schemas, `src/content.config.*`, environment variables, static vs on-demand rendering, deploy adapters, build output, major upgrades, or public-site runtime content.

It does not replace Astro documentation. It records the source map and ShipGlows rules agents should use before changing Astro code, content schemas, public site docs, deployments, or project-local Astro usage docs.

## Source Map

Primary sources for Freshness Gate:

| Need | Source |
| --- | --- |
| Astro deploy overview | https://docs.astro.build/en/guides/deploy/ |
| Content collections | https://docs.astro.build/en/guides/content-collections/ |
| Environment variables | https://docs.astro.build/en/guides/environment-variables/ |
| Deploy to Firebase Hosting | https://docs.astro.build/en/guides/deploy/firebase/ |
| Upgrade to Astro v6 | https://docs.astro.build/en/guides/upgrade-to/v6/ |
| Upgrade to Astro v7 | https://docs.astro.build/en/guides/upgrade-to/v7/ |
| Astro 7.5 release & new primitives | https://astro.build/blog/astro-750/ |
| Astro 7.1 / 7.2 / 7.4 release notes | https://astro.build/blog/astro-710/ , https://astro.build/blog/astro-720/ , https://astro.build/blog/astro-740/ |
| Configuration reference (`security.csp`, `allowedDomains`, `session`) | https://docs.astro.build/en/reference/configuration-reference/ |
| View transitions (`ClientRouter` vs native) | https://docs.astro.build/en/guides/view-transitions/ |
| Testing (`getViteConfig` / Container API) | https://docs.astro.build/en/guides/testing/ |
| Custom fonts API | https://docs.astro.build/en/guides/fonts/ |
| Images & responsive assets | https://docs.astro.build/en/guides/images/ |
| Built-in prefetch | https://docs.astro.build/en/guides/prefetch/ |
| Route caching (`cache` / `routeRules`) | https://docs.astro.build/en/guides/caching/ |
| Server islands (`server:defer`) | https://docs.astro.build/en/guides/server-islands/ |
| Vercel adapter (`@astrojs/vercel`) | https://docs.astro.build/en/guides/integrations-guide/vercel/ |
| `@astrojs/vercel` v12 changelog | https://github.com/withastro/astro/blob/main/packages/integrations/vercel/CHANGELOG.md |
| Current docs entrypoint | https://docs.astro.build/ |

Freshness evidence on 2026-12-17 (Astro 7):

- Astro v7 upgrades to Vite 8 (Lightning CSS minifier requires explicit `vite.build.cssTarget` if preserving older vendor prefixes), enables the Rust compiler, queued rendering, and `compressHTML: 'jsx'` by default, and reserves `src/fetch.ts` for advanced routing.
- Astro 7 `fonts` API (`fontProviders.local()`, `fontProviders.fontsource()`, `<Font />`) downloads/caches fonts into `_astro/fonts` with 1-year caching, `optimizedFallbacks: true` anti-CLS metrics, and zero external requests.
- `astro:assets` processes local images stored under `src/` (never `public/`), supports global `image.layout: 'constrained'` responsive `srcset`/`sizes`, and defaults `image.responsiveStyles: false` so Tailwind v4 `@layer` rules are not overridden.
- Built-in `prefetch` respects data-saver / slow-connection modes (`hover` default opt-in via `data-astro-prefetch`); Firefox and Safari rely on HTTP `Cache-Control` / `ETag` headers for effective prefetching.
- Route Caching (`cache` provider + `@astrojs/vercel/cache` `cacheVercel()` + `routeRules`, with `Astro.cache.set(false)` for personalized requests) and Server Islands (`server:defer` + `ASTRO_KEY`) isolate dynamic regions from static/cached HTML.
- ShipGlows harmonizes Astro 7 perf/SEO primitives in `shipglows-astro-engine` (`@shipglows/astro-perf` incl. `defineShipGlowsSite`, `deferSentryClient`, `client:interact`, `@shipglows/astro-ui/fonts` incl. `<ShipGlowsFonts />`, `@shipglows/astro-seo/sitemap`, `@shipglows/astro-seo/verify`), scaffolds new sites from `skills/app-blueprints/astro-public-site/blueprint.md`, and enforces baseline checks via `shipglows stack scan -ProjectPath <p> -Checks`.
- Freshness evidence on 2026-12-18 (Astro 7.4–7.5.2): `astro build --timings` profiles plugin/Markdown/image bottlenecks; Astro 7.5 adds portable `dist/` paths, `@astrojs/image-napi` (Rust image service), custom `serverIslands.routePrefix`, `experimental.collectionStorageDrivers` (to avoid loading multi-thousand-entry collections into RAM), and `experimental.svgOptimizer`.
- Freshness evidence on 2026-12-26 (Astro 7.1–7.5.3 & `@astrojs/vercel` 12.0.3):
  - Minimum Node.js raised to `22.22.0` (Astro 7.4+); `@astrojs/vercel` 12.0+ deprecates Node 20 and defaults omitted or open-ended `engines.node` ranges to `nodejs26.x` (pin `"engines": { "node": "24.x" }` on Node 24 hosts).
  - `@astrojs/vercel` 12.0.2 fixes `edgeMiddleware` + `cacheVercel()` single-cache-entry sharing (#18867); 12.0.3 fixes dynamic imports in edge middleware; 12.0.1 supports `serverIslands.routePrefix`; `VERCEL_SKEW_PROTECTION_ENABLED=1` prevents deploy skew.
  - `security.csp` (7.1+) supports `script-src-elem`/`script-src-attr`/`style-src-elem`/`style-src-attr` (`kind`), `'strict-dynamic'` via importmap integrity, and `Astro.csp?.insert*`; incompatible with `<ClientRouter />` (prefer browser-native cross-document View Transitions) and Shiki inline styles.
  - `session: false` (7.2+) tree-shakes session runtime on stateless SSR apps; `security.allowedDomains` gates `X-Forwarded-Host`; `security.actionBodySizeLimit` and `serverIslandBodySizeLimit` default to 1 MB.
  - Build/scale & runtime: `astro build --timings`, separate `image.service: { build, runtime }`, `notFound()` in `astro/fetch`/`astro/hono`, `getFontProperties()` warnings, `paginate({ format })`, and opt-in experimental flags (`incrementalBuild` + `cacheKey`, `parallelPrerender`, `redirectPage`, `collectionStorageDrivers`, `svgOptimizer`).
  - Testing: Vitest + `getViteConfig()` + `experimental_AstroContainer` (`astro/container`) for headless `.astro` unit tests.

## Freshness Gate Use

Use `fresh-docs checked` for Astro decisions only after checking relevant Astro docs and local `package.json`, lockfile, `astro.config.*`, content config, and deploy provider evidence.

Use `fresh-docs gap` when:

- Astro version, adapter, content collection schema, or deploy mode affects the task but current docs/local versions were not checked.
- Runtime content is edited without checking `src/content.config.*` and the editorial content schema policy.
- Environment variables are changed without verifying server/client exposure and `PUBLIC_` naming.
- A project uses Astro but lacks `shipglows_data/technical/platforms/astro.md`.

Use `fresh-docs conflict` when current Astro docs contradict local docs, deploy assumptions, content schema assumptions, or a planned implementation.

## ShipGlows Decision Rules

- Runtime content must preserve the app's schema. Do not add ShipGlows governance frontmatter to app-rendered content collections unless the app schema accepts it.
- Public content changes must use editorial governance and Astro schema constraints together.
- `PUBLIC_` env vars are client-exposed. Treat secret env vars as server-only and never reference them in browser-executed code.
- Static builds, on-demand rendering, and adapter behavior are different proof surfaces. Know which one the project uses before validating.
- Major Astro upgrades require migration review, Node compatibility review, Zod/schema review, and full site build proof.
- Deployment provider docs may be needed in addition to Astro docs, especially for Vercel, Firebase, Netlify, Cloudflare, or Render.

## Client Script Rule

Astro `<script>` attributes can change whether a script is bundled or emitted
inline. Do not combine `define:vars` with top-level ES-module imports unless the
generated output has been verified as a module. The safe default is to pass
public runtime values through data attributes or a serialized config element,
then keep the client script as a normal Astro-bundled module.

After changing a client-side Astro script, verify both layers:

1. run the project typecheck and build;
2. open the affected route in a real browser;
3. confirm there are no parse, module-loading, hydration, or uncaught runtime
   errors in the console;
4. only then diagnose provider, session, network, or backend behavior.

Static validation can accept valid module syntax even when Astro emits that
syntax into a classic script. Browser console proof is therefore required for
client-runtime claims.

## Common Project-Local Fields

A project using Astro should maintain `<governance-root>/shipglows_data/technical/platforms/astro.md` with:

- Astro version and package manager
- rendering mode: static, server, hybrid, or adapter-specific
- deploy provider and build output
- content collection files and schema constraints
- public/runtime content boundaries
- environment variable exposure policy
- image/content/integration notes
- validation commands and preview/prod proof route

Use `templates/project_platform_usage.md` as the starter structure.

## Security Notes

- Never expose secret env vars through `PUBLIC_` or client-rendered content.
- Treat content schemas as security and build-stability boundaries when content comes from external sources or agents.
- Avoid publishing internal ShipGlows docs through Astro routes unless explicitly intended.
- Check generated output for accidental private docs, tokens, or internal-only content when public site routes change.
- Gate `X-Forwarded-Host` with explicit `security.allowedDomains` patterns (never an unreviewed `[{}]` wildcard).
- Treat `security.csp` as inactive in dev (verify on a cleaned-up local build), avoid `'unsafe-inline'` (suppresses generated hashes), and do not combine `security.csp` with `<ClientRouter />` or Shiki inline styles.
- Require `@astrojs/vercel >= 12.0.2` whenever `edgeMiddleware` and `cacheVercel()` are combined so CDN cache entries stay isolated per path.

## Validation

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/astro.md
rg -n "Freshness Gate|Source Map|ShipGlows Decision Rules|Client Script Rule|Maintenance Rule" shipglows_data/technical/external-platforms/astro.md
```

## Reader Checklist

- `astro`, `astro.config`, `src/content.config`, `.astro`, `getCollection`, adapter config, or Astro deploy docs found -> check for project-local Astro usage note.
- Public content changed -> check editorial corpus plus Astro content schema.
- Dependency upgrade touches Astro/Vite/Zod -> route to `010-sg-technical migrate` and require build proof.
- Env var change -> verify server/client exposure and deploy provider configuration.
- `@astrojs/vercel` or `package.json` update -> verify `engines.node` pins an explicit major (`"24.x"` or `"26.x"`) and `@astrojs/vercel >= 12.0.3` for cache-isolation and edge dynamic-import fixes.
- CSP or navigation change -> verify `security.csp` compatibility against `<ClientRouter />` and Shiki inline styles.

## Maintenance Rule

Update this note when Astro content collections, env behavior, adapters, deploy guidance, major upgrades, Node support, Zod/schema behavior, or ShipGlows public-site proof rules change.
