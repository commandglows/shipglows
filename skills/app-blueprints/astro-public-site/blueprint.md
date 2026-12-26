---
id: astro-public-site
name: Astro Public & SEO Site
version: 1.1.0
app_type: astro-public-site

match_keywords:
  - astro
  - site
  - landing
  - blog
  - seo
  - marketing
  - docs
  - editorial
  - contenu
  - vitrine

stack:
  framework: astro
  version: ">=7.5.3"
  node: "24.x (min 22.22.0; pin explicit major for @astrojs/vercel 12+)"
  hosting: vercel
  package_manager: pnpm
  engine: shipglows-astro-engine
  output: static
  trailing_slash: never
  markdown: satteri
  fonts: astro-7-native-local
  images: astro-assets-constrained
  analytics: astro-analytics-cnil-exempt
  auth: clerk-deferred-optional
  monitoring: sentry-deferred-optional

sources:
  - shipglows-astro-engine
  - skills/references/astro-site-playbook.md
---

# Astro Public & SEO Site

## App Anatomy

Site public, éditorial, marketing ou documentaire rapide par défaut (0 Ko de JS client sur les pages de contenu), hébergé sur Vercel et assemblé sur le moteur partagé `shipglows-astro-engine`.

Surfaces typiques :
- Accueil et pages de conversion (`src/pages/index.astro`, offres, FAQ)
- Articles, guides et hubs thématiques (`src/content/articles/<locale>/<slug>.md`)
- Pages légales (`LegalNotice.astro`), bio (`BioPage.astro`), flux RSS, `/robots.txt`, `/llms.txt`, `/content-graph.json`
- Zones dynamiques isolées (`export const prerender = false` ou `server:defer`) uniquement lorsqu'un besoin requête le justifie

## Stack

| Couche | Choix |
|---|---|
| Framework | Astro 7.5+ (compilateur Rust, Vite 8 / Rolldown, Lightning CSS, Sätteri Markdown) |
| Hébergement | Vercel (site statique sans adaptateur ; `@astrojs/vercel >= 12.0.3` uniquement si rendu à la demande requis, avec `engines.node: "24.x"` explicite pour éviter la dérive `nodejs26.x`, correctif cache `edgeMiddleware` + `cacheVercel()`, et `session: false` si `Astro.session` est inutilisé) |
| Socle perf & sécurité | `@shipglows/astro-perf` (`defineShipGlowsSite`, `deferSentryClient`, `deferredClerk`, `client:interact`, `vercel/sync`, façade YouTube) |
| SEO & garde-fous | `@shipglows/astro-seo` (`<SeoHead />`, `schema`, `site-files`, `breadcrumbs`, `legal`, `bio`, `sitemap`, `verify`) |
| Polices & UI partagée | `@shipglows/astro-ui` (`shipglowsFonts`, `<ShipGlowsFonts />`, `tokens.css`, `a11y.css`, `theme`, `icons`, `components/{SkipLink,Callout,AnnouncementBanner,CtaSection,FaqAccordion}.astro`, `brand`, `base.css`) |
| Contenu & i18n | `@shipglows/astro-content` (`shipglowsContent`, `./collection` : `defineArticlesCollection`, `defineTaxonomyCollection`, `getRelatedArticles`, `getTopicHubData`, `<TableOfContents />`, `buildArticlesFeed`, `createContentGraphEndpoint`, wikilinks, graphe), `@shipglows/astro-i18n` |
| Mesure d’audience | `@shipglows/astro-analytics` (`<Analytics />`, `<AnalyticsPrivacyNotice />`, `<AnalyticsOptOut />`, `data-sg-checkout`, `shipglowsAnalyticsGate`) — exemptée CNIL, sans cookie |
| Newsletter & email (optionnel) | `@shipglows/astro-email` (`resolveNewsletterConfig`, `<NewsletterSection />`, `<NewsletterSignup />`, `<NewsletterArchive />`, `cspAllowsNewsletter`, `shipglowsEmailGate`) — centralisé via CommandGlows + Turnstile |
| Vie produit (optionnel) | `@shipglows/astro-updates` + `@shipglows/astro-roadmap` (`createUpdatesJsonEndpoint`, `createUpdatesFeedEndpoint`, `createRoadmapJsonEndpoint`, `<RoadmapRequestDialog />`, `<RoadmapNotify />` / `<RoadmapComments />` opt-in, `shipglowsProductLifecycleGate`) + `includeUpdatesCors` / `includeRoadmapCors` (`@shipglows/astro-perf/vercel`) |
| Interactivité | HTML/CSS natif (transitions natives inter-documents préférées à `<ClientRouter />` : 0 Ko JS et compatible CSP) -> `<script>` inline -> Web Component -> Vue 3 (`client:interact` / `client:visible`). **Jamais React.** |
| Monitoring (optionnel) | `@sentry/astro` via `leanSentryOptions()` + `deferSentryClient()` (erreurs uniquement, hors chemin critique) |
| Auth (optionnelle) | `@clerk/astro` via `deferredClerk()` + `createSelectiveClerkMiddleware()` |

## Models

Arborescence éditoriale canonique (sans duplication ni champ dérivé dans le frontmatter) :

- `.shipglows.content.json` à la racine du site (`schema: "shipglows-content/v1"`, `locales`, `defaultLocale`, `prefixDefaultLocale: false`, `sourceLocale`, `trailingSlash: "never"`).
- `src/content.config.ts` : unique registre de collections via `defineArticlesCollection` et `defineTaxonomyCollection` (`@shipglows/astro-content/collection`), `glob()` + Zod importé de `astro/zod`, `rejectForbiddenFields` (aucun `slug`, `locale`, `category`, `section`, `permalink`, `url`, `parent`, `date`, `pubDate`).
- `src/content/taxonomy.yaml` : arbre de sujets `{ id, parent?, labels: { <locale>: { slug, title, description } } }` (4 niveaux max, aucun nœud fourre-tout).
- `src/content/articles/<locale>/<slug>.md` : champs requis `title`, `description`, `topic`, `translationKey`, `publishDate` ; optionnels `updatedDate`, `tags`, `draft`, `hubFor`, `image`, `imageAlt`.
- `src/content/redirects.json` : redirections 301 permanentes `{ from, to, date }`, jamais effacées.

## Routes

- Locale par défaut sans préfixe ; locales secondaires sous `/<code>/...` (`src/pages/fr/...` ou `src/pages/en/...` selon `defaultLocale`).
- Barre finale explicite et uniforme : `trailingSlash: "never"` par défaut (jamais `"ignore"`).
- `output: "static"` par défaut ; exception ponctuelle via `export const prerender = false` sur une route ou un endpoint authentifié/transactionnel uniquement.
- Fichiers techniques générés depuis les helpers partagés : `/sitemap-index.xml` (`shipglowsSitemapFinalize`), `/robots.txt` (`buildRobotsTxt`), `/llms.txt` (`buildLlmsTxt`), `/rss.xml` (`buildArticlesFeed`), `/content-graph.json` (`createContentGraphEndpoint` / `buildContentGraph`).
- Helpers éditoriaux partagés sur pages articles et hubs : `getRelatedArticles`, `getTopicHubData`, `<TableOfContents />`.
- Prévisualisations Vercel non indexables (`noindex`).

## Conventions

Fichiers de démarrage jour 1 (aucun copier-coller de logique perf/SEO d'un autre site) :

### `site/astro.config.mjs`

```js
import { fileURLToPath } from "node:url";
import { defineConfig, fontProviders } from "astro/config";
import sitemap from "@astrojs/sitemap";
import sentry from "@sentry/astro";
import { satteri } from "@astrojs/markdown-satteri";
import { defineShipGlowsSite, createYoutubeFacadePlugin } from "@shipglows/astro-perf";
import { shipglowsFonts } from "@shipglows/astro-ui/fonts";
import { shipglowsSitemapFinalize } from "@shipglows/astro-seo/sitemap";
import { shipglowsBuildGate } from "@shipglows/astro-seo/verify";
import { shipglowsAnalyticsGate } from "@shipglows/astro-analytics/verify";
import { createContentModel, createWikilinkPlugin, loadRedirects } from "@shipglows/astro-content/model";
import { shipglowsContent } from "@shipglows/astro-content/integration";

const site = process.env.SITE_URL?.trim() || "https://example.com";
const siteRoot = fileURLToPath(new URL(".", import.meta.url));
const loadModel = createContentModel(siteRoot);

export default defineConfig(
  defineShipGlowsSite({
    site,
    output: "static",
    trailingSlash: "never",
    fonts: shipglowsFonts({ provider: fontProviders.local() }),
    redirects: loadRedirects(siteRoot),
    sentry: { integration: sentry },
    sitemap: { integration: sitemap, finalize: shipglowsSitemapFinalize() },
    vercelHeaders: { mode: "error" },
    markdown: {
      processor: satteri({
        features: { wikilinks: true },
        mdastPlugins: [createWikilinkPlugin(loadModel), createYoutubeFacadePlugin()],
      }),
    },
    integrations: [
      shipglowsContent({ loadModel }),
      shipglowsBuildGate({ site, requireRobotsTxt: true, requireLlmsTxt: true }),
      shipglowsAnalyticsGate(),
    ],
  }),
);
```

### `site/src/layouts/BaseLayout.astro`

```astro
---
import SeoHead from "@shipglows/astro-seo/head/SeoHead.astro";
import ShipGlowsFonts from "@shipglows/astro-ui/fonts/ShipGlowsFonts.astro";
import SkipLink from "@shipglows/astro-ui/components/SkipLink.astro";
import "@shipglows/astro-ui/a11y.css";
import Analytics from "@shipglows/astro-analytics/Analytics.astro";

interface Props {
  title: string;
  description: string;
  lcpProfile?: "hero-image" | "text";
  noindex?: boolean;
}

const { title, description, lcpProfile = "hero-image", noindex = false } = Astro.props;
---
<!doctype html>
<html lang="fr">
  <head>
    <SeoHead
      title={title}
      description={description}
      lcpProfile={lcpProfile}
      noindex={noindex}
      trailingSlash="never"
    />
    <ShipGlowsFonts lcpProfile={lcpProfile} />
    <slot name="head" />
  </head>
  <body>
    <SkipLink />
    <main id="main-content"><slot /></main>
    <Analytics pageType="page" />
  </body>
</html>
```

### `site/sentry.client.config.ts`

```ts
import {
  deferSentryClient,
  leanSentryClientConfig,
  withClerkErrorGrouping,
} from "@shipglows/astro-perf/sentry";

deferSentryClient({
  load: () => import("@sentry/astro"),
  config: leanSentryClientConfig({
    dsn: import.meta.env.PUBLIC_SENTRY_DSN,
    isProd: import.meta.env.PROD,
    beforeSend: withClerkErrorGrouping(),
  }),
});
```

### `site/vercel.json` et `site/engine-refs`

- `vercel.json` : `installCommand` exécutant `bash tool/run-provide-engines.sh astro-engine . && pnpm install`, puis synchronisation des en-têtes cache/sécurité via `@shipglows/astro-perf/vercel/sync --write` (préserve les règles CSP propres au site ; `--referrer-policy no-referrer` sur sites sensibles).
- `site/package.json` : épingler explicitement `"engines": { "node": "24.x" }` (aucune plage ouverte `>=24.0.0` sous `@astrojs/vercel` 12+, qui bascule sinon vers `nodejs26.x`).
- `engine-refs` : épingle le commit exact `astro-engine <sha>` aligné avant tout push via `pre_push_gate.py engine-refs update`.
- Serveur local uniquement via `s start -ProjectPath <repo>` (jamais `pnpm dev` ni `astro dev` à la main).

## Theme

- Tokens CSS comme source unique de vérité ; styles de composants scopés dans `<style>` `.astro`.
- Favicon canonique : dériver `site/public/{favicon.svg,apple-touch-icon.png,favicon.ico}` depuis `shipglows_data/branding/assets/logo/favicon.svg` (ou `app-icon.png` `512x512`) selon `skills/references/project-favicon-contract.md` (zéro icône par défaut Flutter/Vite).
- Polices auto-hébergées via l'API native Astro 7 (`shipglowsFonts` + `<ShipGlowsFonts />`) avec `optimizedFallbacks: true` et zéro requête `fonts.googleapis.com`.
- Images raster de contenu stockées dans `src/` (jamais `public/`) et rendues via `<Image>`/`<Picture>` (`image.layout: "constrained"`, `responsiveStyles: false` avec Tailwind v4) ; l'image LCP en `loading="eager"` + `fetchpriority="high"`, toutes les autres en `lazy`.
- **Aucune animation d'apparition `opacity: 0`** (`animate-fade-up`, `animate-text-reveal`, `animate-slide-down`, `data-reveal`) sur le titre `<h1>` ou le héros au-dessus de la ligne de flottaison.
- **Aucun calque SVG de bruit plein écran** (`feTurbulence`) ni d'iframe YouTube brute (utiliser `@shipglows/astro-perf/youtube`).

## States

- **404** : page `src/pages/404.astro` marquée `noindex`, sans fuite de pile d'erreur ni d'URL interne.
- **Brouillons (`draft: true`)** : filtrés explicitement dans listings, sitemap, flux RSS, related et `/content-graph.json`.
- **Sans JS (`<noscript>`)** : contenu lisible sans blocage d'opacité ; formulaires avec amélioration progressive (Turnstile affiche un avis `<noscript>` clair).
- **Routes sensibles / authentifiées** : zéro tracker/analytics tiers et `Referrer-Policy: no-referrer`.
- **Porte de vérification avant mise en ligne** :
  1. `shipglows stack scan -ProjectPath <repo> -Checks` -> `0` erreur, `0` alerte non justifiée.
  2. `astro check` + build local vérifié par `shipglowsBuildGate` (puis suppression immédiate de `dist/` / `.vercel/output/`).
  3. `shipglows-content-audit site <repo>` (audit local déterministe du graphe de wikilinks, orphelins, impasses, hubs, traductions, fraîcheur et longueur ; `portfolio` pour comparer tout le parc).
  4. `shipglows-analytics-audit site <repo>` (conformité CNIL, absence de `onthe.io` / `/a/s.js`, bouton d’opposition, compatibilité CSP `https://api.contentglows.com` ; `portfolio` pour comparer tout le parc).
  5. `shipglows-ui-audit site <repo> --live` (audit palettes clair/sombre, contrastes WCAG 2.2 AA, cibles tactiles mobiles, dérive hors tokens et adoption `@shipglows/astro-ui` ; `portfolio --live` pour tout le parc).
  6. `shipglows-email-audit site <repo> --live` (santé newsletter, CSP3 Turnstile/CommandGlows, garde-fou fail-closed, ancres d’archive et pré-contrôle CORS central ; `portfolio --live` pour tout le parc).
  7. `shipglows-product-audit site <repo> --live` (vie produit : nouveautés, roadmap, CORS `/updates.json` + `/roadmap.json` via `includeUpdatesCors` / `includeRoadmapCors`, liens croisés `shippedIn`/`relatedRoadmap` via `shipglowsProductLifecycleGate`, parité version/packages Flutter ; `portfolio --live` pour tout le parc).
  8. `shipglows-seo-audit perf <url-preview-ou-prod> --runs 3` (médiane mobile 390×844 bridée 4× CPU / Fast 4G) visant LCP ≤ 2,5 s, TBT < 200 ms, CLS ≤ 0,1.
  9. Pour diagnostiquer un build lent sur Astro 7.4+/7.5+ : `astro build --timings` (et `experimental.collectionStorageDrivers` si très grande collection de plusieurs milliers de fichiers).
  10. `python $SHIPGLOWS_ROOT/tools/project_favicon_audit.py project <repo>` -> aucune erreur (source maîtresse sous `shipglows_data/branding/assets/logo/`, copies `site/public/` présentes, zéro icône par défaut Flutter/Vite).
