---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.6.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-project-audit
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/editorial-pr-and-authority-outreach-playbook.md
  - skills/references/seo-semantic-architecture-and-linking-playbook.md
  - skills/references/seo-local-programmatic-and-compliance-playbook.md
  - skills/references/seo-content-refresh-and-decay-playbook.md
depends_on: []
supersedes: []
evidence: ["Project audit extraction."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# SEO Project Audit

Audit one web project end-to-end: run `shipglows-seo-audit site <url>` in read-only mode (bounded sitemap validation and up to 100 URLs for HTTP status, redirects, canonicals, noindex, duplicate meta, and JSON-LD) plus `shipglows-seo-audit perf <url>` (or `portfolio` across sites) for throttled mobile CWV and wire weights alongside codebase/template inspection; for Astro sites, also run `shipglows stack scan -ProjectPath <p> -Checks` plus read-only `shipglows-analytics-audit site <p>` (recommending `@shipglows/astro-analytics` with `<Analytics />`, `<AnalyticsPrivacyNotice />` / `<AnalyticsOptOut />`, `data-sg-checkout`, and `shipglowsAnalyticsGate()` instead of `onthe.io`, `/a/s.js`, or duplicate `@vercel/analytics`) and recommend reusing `@shipglows/astro-seo` (`head`, `schema`, `site-files`, `breadcrumbs`, `sitemap`, `verify` with broken-link, payload budget, and `auditContentGraph` orphan/dead-end checks) and `@shipglows/astro-perf` (`defineShipGlowsSite`, `vercel/sync`) instead of per-site boilerplate; treat `shipglows-gsc` as the default free Search Console source and any connected SEOcrawl MCP as strictly optional. On confirmed GSC properties, verify Search Console sitemap registration (`sitemaps`), inspect a bounded set of core and priority URLs (`inspect`) instead of assuming a live HTTP `200` implies Google indexation, and flag the *Indexing > Pages* `5xx` blind spot per `gsc-evidence-workflow.md`. For large sites, inspect shared templates/layouts and representative page types rather than pretending every page was read. When aligned with the project's offer and ICP, also note high-intent **free-tool** / interactive utility-asset opportunities for SEO/AEO discovery (`$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`), and route off-site listicle inclusion, reactive PR, curated directories, comparison/alternative pages, and EN/FR newswire guardrails to `$SHIPGLOWS_ROOT/skills/references/editorial-pr-and-authority-outreach-playbook.md` (draft-only, human-sent). Include page counts, orphan/under-linked pages, schema coverage, score, proof gaps and governance plans. For architecture/internal-linking depth, local/programmatic/YMYL compliance, or decay triage, load `seo-semantic-architecture-and-linking-playbook.md`, `seo-local-programmatic-and-compliance-playbook.md`, or `seo-content-refresh-and-decay-playbook.md` directly. Audit remains read-only.
