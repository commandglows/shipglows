---
artifact: competitive_intelligence
metadata_schema_version: "1.0"
artifact_version: "1.0.6"
project: "ShipGlows"
created: "2026-05-11"
updated: "2026-12-09"
status: reviewed
source_skill: 205-sg-veille
scope: "project-competitors-and-inspirations"
owner: "unknown"
confidence: high
risk_level: medium
target_projects: "ShipGlows and project-local ShipGlows governance corpora"
reference_categories: "direct competitor, indirect competitor, alternative, inspiration, anti-pattern"
source_policy: "Record public URLs, capture dates, and explicit use; do not copy proprietary material or treat inspiration as permission to clone."
security_impact: none
docs_impact: yes
evidence:
  - "User requested a formal file for competitors and inspirations by project."
  - "Web triage on 2026-07-26 identified prior art for approved visual baselines, agent-readable visual history, visual regression, and product roadmaps."
  - "Operator supplied Warp agent notifications as a ShipGlows inspiration on 2026-08-07."
  - "Operator flagged https://grabltd.com/products/agentica as a probable competitor and requested tracking on 2026-08-09."
  - "Checked Agentica official landing site https://astarlabshub.com/ and verified core product claims on 2026-08-09."
  - "ShipGlows positioning decision SG-BIZ-2026-08-13-01 changes the comparison axis from infrastructure lifecycle control to business-aware outcome ownership."
  - "Operator listed https://sourcegraph.com/ as a raw TODO URL; homepage checked on 2026-10-10 and the entry added to the registry."
  - "Operator flagged https://mailnaptic.com/ as a competitor on 2026-10-28 for its audience-reaction rehearsal idea; homepage read the same day, claims are the page's own."
  - "2026-10-30: FlutterFlow added as a direct competitor for the FR/EN comparison article drafts; its claims come from the draft and still need verification before publication."
  - "2026-11-30: Canvid (canvid.com) added as a direct competitor for ContentGlows after operator request; homepage and pricing read that day."
  - "2026-12-03: Upvoty (upvoty.com) added as a direct competitor of the shared roadmap/feedback engine after operator request; homepage, /features, /features/integrations, /features/user-sso, /features/roadmap and /pricing read that day; gap analysis and tracked gaps live in shipglows-app-engine/shipglows_data (business/, workflow/TASKS.md, workflow/BACKLOG.md)."
  - "2026-12-08: Serverpod 4.2 (serverpod.dev/blog/serverpod-4-2) added as an alternative/watch reference for the shared offline-first sync engine after operator request; blog, cloud pricing, client-side database, offline-sync, schema-changes, start and mcp-server docs read that day; gap analysis, tracked gaps and O1 spec live in shipglows-app-engine/shipglows_data (business/, workflow/TASKS.md, workflow/BACKLOG.md, workflow/specs/field-level-three-way-merge.md)."
  - "2026-12-09: Veille GrabLTD (10 e-mails Maria@grabltd.com) — Headroom (extraheadroom.com), Documentation.AI (documentation.ai), GitDoc (gitdoc.ai) et GetMCP (getmcp.com) ajoutés après consultation des sites officiels et fiches GrabLTD le 2026-12-09 ; déclarations éditeur uniquement, aucun outil installé ni testé."
depends_on:
  - artifact: "shipglows_data/business/business.md"
    artifact_version: "1.3.0"
    required_status: reviewed
  - artifact: "shipglows_data/business/product.md"
    artifact_version: "1.3.0"
    required_status: reviewed
  - artifact: "shipglows_data/business/gtm.md"
    artifact_version: "1.3.0"
    required_status: reviewed
supersedes: []
next_review: "2026-09-13"
next_step: "/009-sg-marketing market update project competitors"
---
TODO  
https://github.com/EfficientStreet/hindsight
https://github.com/Artistsyn/cortex_suite
https://github.com/rodaddy/ai-marketing-panel
https://github.com/openai/plugins/tree/main/plugins
https://github.com/humanlayer/skills/tree/main/plugins
https://github.com/blader/humanizer
https://github.com/sulabhdubey/rta-smriti-brain
https://github.com/affaan-m/ECC
https://github.com/DietrichGebert/ponytail
https://github.com/tt-a1i/archify
https://github.com/img2threejs/img2threejs
https://github.com/reticlehq/reticle
https://github.com/JayPokale/Chisle

# Project Competitors And Inspirations

## Purpose

Ce registre conserve, par projet, les concurrents, alternatives et inspirations qui influencent le positionnement, le produit, le design, le contenu ou la distribution.

Il sert a eviter que ces references restent seulement dans une conversation. Une entree doit expliquer pourquoi la reference compte et comment elle peut etre utilisee sans creer de confusion, de copie non maitrisee ou de claim non prouve.

## When To Use

- Etude de marche, positionnement, pricing, landing page, FAQ ou copywriting.
- Inspiration produit, UX, design system, onboarding, documentation ou workflow.
- Analyse de differenciation avant une nouvelle feature ou un pivot de promesse.
- Verification qu'une idee vient d'une reference publique, d'une hypothese ou d'une decision interne.

## Source Rules

- Garder une URL publique et une date de consultation quand c'est possible.
- Classer la reference explicitement : `direct competitor`, `indirect competitor`, `alternative`, `inspiration`, `anti-pattern`.
- Distinguer ce qui est observe de ce qui est infere.
- Ne pas recopier de contenu proprietaire. Resumer l'insight utile et pointer vers la source.
- Ne pas transformer une inspiration en promesse publique sans preuve produit ou GTM.
- Archiver les references obsoletes au lieu de les supprimer si elles expliquent une ancienne decision.

## Status Values

- `candidate`: reference reperee mais non analysee.
- `watch`: reference a surveiller pour marche, pricing, messaging ou produit.
- `reference`: reference validee comme utile pour decisions ou audits.
- `rejected`: reference jugee hors-scope ou trompeuse.
- `archived`: reference conservee pour historique, mais non active.

## Project Registry

| Project | Category | Name | URL | Why it matters | Used for | Differentiation note | Evidence date | Owner | Status | Next action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ShipGlows | inspiration | Vizzly | https://vizzly.dev/ | Approved visual baselines, review decisions, and agent context around UI changes. | Design protection, visual history, agent workflow | Keep our own multidimensional approval model; do not outsource product truth to a visual-testing vendor. | 2026-07-26 | Diane | reference | Formalize protected-surface contract |
| ShipGlows | indirect competitor | Chromatic | https://www.chromatic.com/ | Story-level visual baselines with accept/deny review and branch/commit lineage. | Visual QA and baseline review | Their unit is the Storybook story; ours must be a product section with copy/design/structure/behavior permissions. | 2026-07-26 | Diane | reference | Compare baseline evidence formats |
| ShipGlows | alternative | Playwright visual comparisons | https://playwright.dev/docs/test-snapshots | Git-versioned screenshots and snapshot updates for deterministic visual regression tests. | Technical regression safety net | Screenshots alone cannot express “this copy may change but this layout may not.” | 2026-07-26 | Diane | reference | Use as optional proof layer |
| ShipGlows | indirect competitor | Applitools Eyes | https://applitools.com/platform/eyes/ | Visual AI comparison, baseline acceptance/rejection, and dynamic-region handling. | Tolerant visual comparison | Avoid opaque visual scoring; keep human approval and explicit protected dimensions. | 2026-07-26 | Diane | watch | Revisit if screenshot noise becomes costly |
| ShipGlows | alternative | vregt | https://docs.vregt.com/getting-started/overview/ | Framework-agnostic screenshot baselines with dashboard/API approval. | Cross-framework visual evidence | Do not let a dashboard become a second source of truth beside our cartography. | 2026-07-26 | Diane | watch | Monitor workflow ergonomics |
| ShipGlows | alternative | Lost Pixel | https://github.com/lost-pixel/lost-pixel | Open-source visual regression for Storybook, pages, and custom screenshots with approvals. | Self-hosted visual regression inspiration | Reuse the idea of approvals, not their scope or naming model. | 2026-07-26 | Diane | watch | Assess reusable open-source patterns |
| ShipGlows | inspiration | Atlassian User Story Maps / Roadmaps | https://www.atlassian.com/blog/2016/05/guide-to-agile-user-story-maps | A map organizes user activities, capabilities, and roadmap slices. | Product cartography and roadmap | Our map must link each surface to approval dimensions and a known-good commit. | 2026-07-26 | Diane | reference | Model the two-view cartography |
| ShipGlows | inspiration | Productboard hierarchy | https://support.productboard.com/hc/en-us/articles/360058212253-Build-your-product-hierarchy | Hierarchical product structure linking products, features, and roadmap context. | Capability inventory and roadmap | Keep the map repository-local and agent-readable instead of adopting a SaaS hierarchy as authority. | 2026-07-26 | Diane | reference | Define stable section IDs |
| ShipGlows | inspiration | Warp agent notifications | https://docs.warp.dev/agents/capabilities/agent-notifications/ | Alerts when an agent completes work or needs operator attention, so long-running work can stay in the background. | Operator attention and asynchronous agent supervision | Candidate pattern only: preserve ShipGlows' explicit outcome, urgency, and actionable-next-step semantics instead of copying notification behavior. | 2026-08-07 | Diane | candidate | Verify current notification states and assess fit with ShipGlows' existing attention model |
| ShipGlows | direct competitor | Agentica | https://astarlabshub.com/ | Official landing: AI platform for founder workflows (6 specialized AI agents, startup operating system, full-stack app + landing-page generation, React/FastAPI output, live terminal-style logs, GitHub deploy, Railway/Vercel) with free-to-try onboarding. Listed as a lifetime deal on https://grabltd.com/products/agentica. | Positioning, product workflow scope, onboarding, pricing model validation | Differentiate through governed business truth, useful operator choices, public métier ownership, canonical context refresh, and verified outcomes rather than autonomous startup orchestration alone. | 2026-08-09 | Operator | candidate | Compare business-aware outcome ownership against autonomous startup orchestration; validate pricing tiers after plan-page details update. |
| ShipGlows | direct competitor | FlutterFlow | https://www.flutterflow.io/ | Builder visuel mature qui produit du code Flutter (web, mobile), avec intégrations Firebase et Supabase, paiements, et export du code selon le plan. Claims repris du brouillon d'article, non revérifiés à cette date. | Positionnement, article comparatif FR/EN (`shipglows-et-flutterflow-deux-facons-de-construire`) | Ils construisent l'interface visuellement ; ShipGlows vise une intention gouvernée entre humains et agents. Son builder visuel est commencé et prévu, non livré : ne pas revendiquer de parité. | 2026-10-30 | Diane | candidate | Vérifier tarifs (https://www.flutterflow.io/pricing) et claims d'export avant publication de l'article. |

| ShipGlows | inspiration | Replit | https://replit.com/ | Operator-supplied inspiration; not analysed in this register entry. | Later product and workflow review | No positioning conclusion recorded. | 2026-08-17 | Operator | candidate | Review only when it informs a concrete decision. |
| ShipGlows | inspiration | Codefile | https://codefile.io/ | Operator-supplied inspiration; not analysed in this register entry. | Later product and workflow review | No positioning conclusion recorded. | 2026-08-17 | Operator | candidate | Review only when it informs a concrete decision. |
| ShipGlows | inspiration | Coder repositories | https://github.com/orgs/coder/repositories?q=sort%3Astars | Operator-supplied inspiration; not analysed in this register entry. | Later product and workflow review | No positioning conclusion recorded. | 2026-08-17 | Operator | candidate | Review only when it informs a concrete decision. |
| ShipGlows | inspiration | Divhunt | https://divhunt.com/ | Operator-supplied inspiration; not analysed in this register entry. | Later product and workflow review | No positioning conclusion recorded. | 2026-08-17 | Operator | candidate | Review only when it informs a concrete decision. |
| ShipGlows | inspiration | DevHunt | https://devhunt.org/ | Operator-supplied inspiration; not analysed in this register entry. | Later product and workflow review | No positioning conclusion recorded. | 2026-08-17 | Operator | candidate | Review only when it informs a concrete decision. |
| ShipGlows | inspiration | Vexp | https://vexp.dev/docs | Local-first context engine combining a live code dependency graph, task-scoped context capsules, cross-session observations, and symbol-linked staleness warnings. The 2026-08-25 review already inspired ShipGlows Context Head, Git-state invalidation, significant-event history, and changelog continuity. | Agent context selection, code-impact discovery, cross-repository context, and continuity | Keep ShipGlows governance artifacts and canonical truth as the authority. Build the remaining dependency-aware retrieval and symbol-level staleness capabilities as an evolutionary, proprietary ShipGlows layer; Vexp remains inspiration only and is not an integration or purchase candidate. | 2026-08-30 | Operator | reference | Use the native ShipGlows context-graph backlog item when a representative monorepo or multi-repo case justifies implementation. |
| ShipGlows | indirect competitor | Sourcegraph | https://sourcegraph.com/ | Sells an agent context layer over indexed multi-repo codebases (Deep Search, MCP server with SCIP context, Code Search, Code Insights, Agentic Batch Changes), with enterprise security claims (SOC2 Type II, ISO27001, zero data retention). | Agent context across repositories, multi-repo change orchestration, code-intelligence benchmark | Their unit is an enterprise index over very large monorepos and multi-repo estates, sold to 200+ engineering teams; ours is the operator's local, governed environment where artifacts and canonical truth stay the authority. Do not claim parity on scale or code search. | 2026-10-10 | Operator | candidate | Compare their MCP context retrieval and batch-change model against codebase-mcp and the cross-repo context backlog item; classification inferred from the homepage, to confirm. |
| ShipGlows | indirect competitor | Mailnaptic | https://mailnaptic.com/ | Email platform (campaigns, automations, segmentation, deliverability, WooCommerce/Shopify sync, from $14/mo with a free plan) whose "rehearsal" mode shows predicted opens, clicks, unsubscribes and per-segment reactions from 10 sample subscribers before a send. | Newsletter distribution, pre-publication audience-reaction preview, subject-line scoring | Their reactions are predicted from a small simulated sample for email sends; ours must not present predicted reactions as measured audience data. The rehearsal idea is inspiration for newsletter and content previews, not a claim. | 2026-10-28 | Operator | candidate | Specify a per-segment reaction preview for newsletter and content drafts; verify their rehearsal method before any public claim. |
| ShipGlows (roadmap & feedback partagés) | direct competitor | Upvoty | https://upvoty.com/ | SaaS de feedback produit (« 2 000+ équipes » selon le site) : boards de vote publics/privés, roadmap publique, changelog avec notification automatique des votants, widget in-app, Merge AI anti-doublons, segments par revenu/tier, SSO JWT/SAML/OIDC, domaine personnalisé, 20+ langues, intégrations Slack/Teams/Jira/Linear/Intercom/HubSpot/Discord/Zapier, API + webhooks, serveur MCP. Prix : Power 15 $, Super 25 $ (changelog, intégrations), Hyper 49 $ (multi-projets, SSO, API, MCP) par mois et par projet ; essai 14 jours. | Gap analysis du contrat `shipglows-app-engine/shared/roadmap` et de ses implémentations (`@shipglows/astro-roadmap`, `@shipglows/feedback-convex`, feature Flutter `shipglows_user_feedback`). | Upvoty vend un portail hébergé multi-tenant ; notre brique est intégrée à chaque produit (pages Astro SSR indexables, votes Convex, feedback vocal et hors ligne dans les apps Flutter, contenu Markdown versionné et producteurs agents), sans abonnement par projet. Pas de parité sur commentaires, notifications, intégrations, widget web ni segments. | 2026-12-03 | Diane | reference | Détail et suivi dans `shipglows-app-engine/shipglows_data/business/` (registre moteur, `upvoty-roadmap-feedback-gap-analysis.md`) ; P1 dans son `workflow/TASKS.md`, P2/P3 dans `workflow/BACKLOG.md`. |
| ShipGlows (sync hors ligne partagée) | alternative | Serverpod 4.2 | https://serverpod.dev/blog/serverpod-4-2 | Framework backend Dart/PostgreSQL avec sync offline-first CRDT colonne par colonne (SQLite client ↔ PostgreSQL, espaces partagés), cœur HTTP Relic 2 en Zig, `serverpod start` + `serverpod mcp-server` multi-worktrees, et Serverpod Cloud (5 $/mois Starter, 20 $/mois + usage Growth, 799 $/mois + usage Enterprise). | Gap analysis de `shipglows-app-engine` (`shipglows_sync_core`, `shipglows_local_cloud_sync`, `shipglows_offline`, `shipglows_convex`, `shipglows_sync`, `@shipglows/sync`). | Pile tout-Dart/PostgreSQL avec blocage strict sur changement de schéma, LWW par horloge appareil et écritures directes sans validation endpoint, face à notre architecture multi-surfaces (Flutter, web, extensions, Convex, Clerk) et résiliente aux pannes. Réévaluer seulement pour une future app 100 % Flutter temps réel. | 2026-12-08 | Diane | watch | Détail et suivi dans `shipglows-app-engine/shipglows_data/` (`business/serverpod-sync-gap-analysis.md`, P1 dans `workflow/TASKS.md`, spec O1 dans `workflow/specs/field-level-three-way-merge.md`, P2/P3 dans `workflow/BACKLOG.md`). |

| ContentGlows | direct competitor | CANVID | https://www.canvid.com/ | Logiciel de screen recording Windows & Mac avec IA embarquée (auto-zooms sur chaque clic, suppression de bruit, flou/remplacement de fond webcam, captions automatiques, AI Speech Edit, webcam synthétique lip-synced post-enregistrement). Modèle : Desktop lifetime $45, Pro $7/mois (cloud illimité), Teams en cours. Claims vérifiés sur homepage et pricing page le 2026-11-30. | Positionnement ContentGlows sur la capture vidéo et le workflow créateur. Référence pour les gaps feature : screen recorder natif, AI voice cleanup, captions, webcam synthétique. | Leur périmètre est entièrement video-capture/post-prod ; ContentGlows inclut le brief, l'idéation, la stratégie éditoriale, la publication multi-plateforme, le scoring de performance et le suivi de persona — aucune parité sur les plans non livrés. | 2026-11-30 | Diane | candidate | Prioriser les gaps identifiés (screen recording natif, captions, AI voice) dans la roadmap ContentGlows. |
| ShipGlows | inspiration | Headroom | https://extraheadroom.com/ | Local proxy desktop app (Mac/Windows/Linux, MIT shell + paid service, AppSumo/GrabLTD LTD $29–$199) chaining open-source headroom (reversible tool-output/JSON/log compression with on-demand retrieval, recent code untouched), rtk (CLI output compression) and ponytail (already in TODO) for Claude Code, Codex, OpenCode and Grok Build, while writing project learnings to CLAUDE.local.md and AGENTS.md (25–50% token savings claimed). | Agent context efficiency, reversible tool-output compression, CLI output filtering, automated project-learnings capture (paired with shipglows_app). | Keep ShipGlows canonical governance artifacts as source of truth and evaluate the underlying open-source building blocks (headroom, rtk, ponytail) locally before considering any third-party proxy. | 2026-12-09 | Diane | watch | Evaluate reversible tool-output compression and rtk/ponytail patterns against ShipGlows context contracts and shipglows_app runner. |
| ShipGlows | inspiration | Documentation.AI | https://documentation.ai/ | AI-native docs platform (AppSumo/GrabLTD LTD $69) combining an Agent Readiness Score (documentation.ai/agent-score), self-updating docs drafted from codebase/support tickets/feedback for human approval, auto-generated llms.txt + MCP server, assistant analytics revealing unanswered reader questions, and 1-click agent onboarding deep links (claude://, codex://, cursor:// pointing to setup.md). | Benchmarking shipglows-project-ai-readiness-score, 1-click agent setup ergonomics, sg-docs self-update loop and unanswered-question analytics. | Documentation.AI sells hosted SaaS docs; ShipGlows keeps versioned repository-local shipglows_data governance and explicit human approval gates. | 2026-12-09 | Diane | watch | Inspect documentation.ai/agent-score criteria and 1-click setup.md deep-link pattern during the next AI-readiness / onboarding pass. |
| ShipGlows | indirect competitor | GitDoc | https://gitdoc.ai/ | Repo- and OpenAPI-synced documentation platform (founded July 2025; AppSumo/GrabLTD LTD $69–$399, entry tier capped at 1 doc / 10 AI generations/mo) that drafts docs on every GitHub commit, hosts on custom domain and exposes an MCP server for Claude, Cursor and ChatGPT. | Benchmarking repo-to-docs auto-sync and MCP doc serving for sg-docs. | Narrow SaaS docs generator synced from commits, without ShipGlows multi-métier governance, business truth or verification contracts. | 2026-12-09 | Diane | candidate | Revisit only if ShipGlows builds a hosted public-docs publisher from shipglows_data. |
| ShipGlows | alternative | GetMCP | https://getmcp.com/ | Self-hosted MCP server builder (standalone PHP 8.3+/Docker app or WordPress plugin; RocketHub/GrabLTD LTD $49, annual outside deal) converting OpenAPI 3.x, Swagger 2.0, Postman or cURL specs into MCP tools with split inbound/outbound auth (user keys never exposed to backend or vice-versa), per-tool scopes, call logs and test playground. | Benchmarking dual-auth credential isolation and low-friction API-to-MCP wrapping patterns. | PHP/WordPress self-hosted wrapper for REST APIs; ShipGlows builds native domain-governed MCP servers and capability brokers rather than generic REST proxies. | 2026-12-09 | Diane | candidate | Keep as credential-isolation reference alongside Executor in shipglows_app. |
## Entry Template

### [Project] - [Reference Name]

- Category: `direct competitor | indirect competitor | alternative | inspiration | anti-pattern`
- URL:
- Evidence date:
- Owner:
- Status: `candidate | watch | reference | rejected | archived`
- Summary:
- What to learn:
- What not to copy:
- Differentiation note:
- Related artifacts:
- Next action:

## Maintenance Rule

Update this file when a competitor, alternative, inspiration source, or anti-pattern materially influences product scope, positioning, copy, pricing, onboarding, documentation, or visual direction.

## Prior-Art Synthesis: Approved Surfaces

La veille du 2026-07-26 conclut qu’aucune des références consultées ne réunit dans un même contrat : cartographie produit, roadmap, validation humaine, ancrage sur commit et permissions indépendantes pour copywriting, design, structure et fonctionnalité.

### Ce que ShipGlows peut reprendre

- Une baseline visuelle approuvée par surface, avec diff lisible et historique par commit.
- Une décision humaine explicite (`approved`, `rejected`, commentaire) avant de considérer une évolution comme acceptable.
- Un contexte consultable par l’agent avant modification, afin qu’il découvre les surfaces protégées et leurs limites.
- Une cartographie hiérarchique des sections et capacités qui sert aussi de roadmap.

### Ce que ShipGlows doit faire différemment

- La vérité produit reste notre cartographie versionnée, pas un outil de tests ou une plateforme SaaS.
- Chaque section possède des dimensions indépendantes : `copywriting`, `design`, `structure`, `fonctionnalité`.
- Chaque dimension peut être `fluide`, `stable` ou `protégée`, avec un commit de référence quand elle est protégée.
- Une modification autorisée sur une dimension ne vaut pas permission de toucher aux autres.
- Le retour à un commit de référence est un mécanisme de récupération ; la prévention principale reste le contrôle de portée avant édition.

### Sources de veille détaillées

Voir le rapport cité et vérifié : [`approved-surface-protection-prior-art-2026-07-26.md`](../workflow/research/approved-surface-protection-prior-art-2026-07-26.md).


Synexis Core is an AI business health platform that helps companies monitor website performance, SEO, security, accessibility, revenue signals, inventory, leads, ads, and operational risks in one dashboard. It runs continuous scans, detects issues and anomalies, scores business impact, and helps teams prioritize fixes. Synexis Core also includes AI modules for financial intelligence, fraud monitoring, workforce insights, compliance readiness, vendor intelligence, opportunity detection, reputation tracking, sales forecasting, and more.
https://synexiscore.com/?ref=betalist
