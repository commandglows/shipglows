---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.6.0"
project: ShipGlows
created: "2026-11-15"
updated: "2026-12-19"
status: active
source_skill: 900-shipglows-core
scope: client-measurement-clis
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/references/gsc-evidence-workflow.md
  - skills/406-sg-seo/references/seo-audit-protocol.md
  - cli/shipglows-gsc.sh
  - cli/shipglows-seo-audit.sh
  - cli/shipglows-content-audit.sh
  - cli/shipglows-analytics-audit.sh
  - cli/shipglows-ui-audit.sh
  - cli/shipglows-email-audit.sh
  - cli/shipglows-product-audit.sh
  - tools/shipglows_openpagerank.py
  - shipglows_data/technical/google-search-console-cli.md
  - shipglows_data/technical/seo-aeo-audit-cli.md
depends_on:
  - artifact: skills/references/canonical-paths.md
    artifact_version: "2.2.0"
    required_status: active
supersedes: []
evidence:
  - "Operator decision 2026-11-15: client Search Console performance data is a framework-owned read path, not a third-party MCP or manual UI scrape."
  - "Operator decision 2026-12-09: deterministic SEO/AEO page and bounded site audits (shipglows-seo-audit) are framework-owned, read-only, and 100% free-plan compatible; external platforms such as SEOcrawl MCP remain strictly optional."
  - "Operator decision 2026-12-16: optional Open Page Rank domain-authority qualification lives inside shipglows-seo-audit (`authority` / `web.seo_audit_authority`), keeping `page` and `site` 100% zero-key."
next_review: "2026-12-15"
next_step: "/103-sg-verify client-measurement-clis"
---

# Client Measurement CLIs

ShipGlows-owned read-only CLIs supply live client measurement where OAuth or API keys already exist. They stay separate from the DevServer/PM2 tree.

## Activation Rule

When the operator asks for Google Search Console data, GSC metrics, Search Analytics, property performance, sitemaps status from GSC, or URL inspection via the API, route to public `sg-seo` (mode `monitoring` when the ask is read-only). Load `$SHIPGLOWS_ROOT/skills/406-sg-seo/references/gsc-evidence-workflow.md` before claiming data is unavailable or before proposing a browser UI, export scrape, or third-party GSC integration. For technical SEO and AEO checks across local, staging, or production URLs, default to the free native `shipglows-seo-audit` CLI (`skills/406-sg-seo/references/seo-audit-protocol.md`); never require paid SaaS tools or block free-plan operators.

## Deterministic SEO & AEO Audit

| Item | Value |
| --- | --- |
| Owner | `406-sg-seo` / public `sg-seo` |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-seo-audit.sh` (installed alias: `shipglows-seo-audit`) |
| Implementation | `tools/shipglows_seo_audit.py` |
| Operator guide | `shipglows_data/technical/seo-aeo-audit-cli.md` |
| Workflow | `skills/406-sg-seo/references/seo-audit-protocol.md` |

For the five Astro audits below, results are read-only by default. Use `--save` on the CLI to persist a local snapshot (portfolio mode only for the UI audit).

## Deterministic Content-Tree Audit

| Item | Value |
| --- | --- |
| Owner | `406-sg-seo` / public `sg-seo` |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-content-audit.sh` (installed alias: `shipglows-content-audit`) |
| Implementation | `tools/shipglows_content_audit.py` |
| Reference | `skills/references/content-tree-model.md` |

Local, zero-key, read-only, 100% Python stdlib CLI (`site <path>` and `portfolio [paths...] --workspace <dir>`) that audits editorial graph health (wikilinks, orphans, dead ends, isolated pages, broken/draft-waiting links), locale parity (`empty_locales`, `missing_translations`), hubs, freshness, and length directly from repository files.

## Deterministic Audience & CNIL Compliance Audit

| Item | Value |
| --- | --- |
| Owner | `406-sg-seo` / public `sg-seo` |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-analytics-audit.sh` (installed alias: `shipglows-analytics-audit`) |
| Implementation | `tools/shipglows_analytics_audit.py` |
| Package | `@shipglows/astro-analytics` (`shipglows-astro-engine`) |

Local, zero-key, read-only, 100% Python stdlib CLI (`site <path>` and `portfolio [paths...] --workspace <dir>`) that checks CNIL consent-exempt analytics adoption (`<Analytics />`, `<AnalyticsOptOut />`, `<AnalyticsPrivacyNotice />`, `data-sg-checkout`, `shipglowsAnalyticsGate`), detects non-exempt third-party trackers (`onthe.io`, GA, Meta…) and legacy `/a/s.js`, checks duplicate `@vercel/analytics`, verifies `vercel.json` CSP compatibility with `https://api.contentglows.com`, and flags privacy-policy contradictions.

## Deterministic Branding, Design-System & Accessibility Audit

| Item | Value |
| --- | --- |
| Owner | `006-sg-design` / public `sg-design` |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-ui-audit.sh` (installed alias: `shipglows-ui-audit`) |
| Implementation | `tools/shipglows_ui_audit.py` + `tools/shipglows_ui_audit_playwright.js` |
| References | `skills/references/design-system-token-contract.md`, `skills/006-sg-design/references/accessibility-audit-playbook.md` |

Local, zero-key, read-only CLI (`site <path>`, `portfolio [paths...] --workspace <dir>`, and `brand-sheet <path>`) that extracts brand palettes/fonts/logos, measures WCAG 2.2 AA contrast and mobile touch targets when `--live` is enabled via local Playwright Chromium, counts design-system drift defects, verifies canonical project favicons and stock Flutter/Vite placeholders (via `tools/project_favicon_audit.py`), and tracks `@shipglows/astro-ui` adoption.

## Deterministic Newsletter & Central Email Audit

| Item | Value |
| --- | --- |
| Owner | `202-sg-emailing` / public `sg-content` (`emailing` mode) |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-email-audit.sh` (installed alias: `shipglows-email-audit`) |
| Implementation | `tools/shipglows_email_audit.py` |
| Package | `@shipglows/astro-email` (`shipglows-astro-engine`) |

Local, zero-key, read-only, 100% Python stdlib CLI (`site <path>` and `portfolio [paths...] --workspace <dir>`) that checks `@shipglows/astro-email` adoption, fail-closed Turnstile gating, CSP3 compatibility (`https://www.commandglows.com` and `https://challenges.cloudflare.com`), custom/third-party forms, broken archive subscribe anchors, optional non-secret `EMAIL_CONTROL_CONFIG` cross-checks (`--use-env-config`), and optional read-only `--live` HTTP GET/OPTIONS probes without exposing secrets or sitekeys.

## Deterministic Product Lifecycle Audit

| Item | Value |
| --- | --- |
| Owner | `008-sg-customer` / `900-shipglows-core` |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-product-audit.sh` (installed alias: `shipglows-product-audit`) |
| Implementation | `tools/shipglows_product_audit.py` |
| Packages | `@shipglows/astro-updates`, `@shipglows/astro-roadmap`, `shipglows_product_lifecycle` |

Local, zero-key, read-only, 100% Python stdlib CLI (`site <path>` and `portfolio [paths...] --workspace <dir>`) that audits updates freshness/drafts/highlights/deadlines, roadmap registry/CORS/votes/cross-links, duplicated wiring LOC, and Flutter app version/package parity; optional `--live` probes deployed `/updates.json`, `/roadmap.json`, and GitHub releases read-only (8s timeout).

## Google Search Console

| Item | Value |
| --- | --- |
| Owner | `406-sg-seo` / public `sg-seo` |
| Launcher | `$SHIPGLOWS_ROOT/cli/shipglows-gsc.sh` (installed aliases: `shipglows-gsc`, `gsc`) |
| Implementation | `tools/shipglows_gsc.py` |
| Operator guide | `shipglows_data/technical/google-search-console-cli.md` |
| Workflow | `skills/406-sg-seo/references/gsc-evidence-workflow.md` |

Never substitute SerpApi (`shipglows-serp`) or Parallel search for verified-property GSC performance; those tools answer different questions.

## Related Read Tools

- `shipglows-seo-audit`: deterministic free technical SEO, AEO, and mobile perf audit (`page`, bounded `site` sitemap sweeps up to 100 URLs, `perf` mobile CWV + wire weights, and sequential `portfolio` radar up to 30 URLs, zero paid APIs). Optional `shipglows-seo-audit authority` (`OPENPAGERANK_API_KEY`, 30k domains/mo free tier with monthly cache and single-IPv4 lock) enriches competitor and outreach domain qualification without altering `page`/`site` zero-key defaults or replacing verified GSC data.
- `shipglows-content-audit`: local, zero-key, read-only, 100% Python stdlib content-tree audit (`site <path>` and `portfolio [paths...] --workspace <dir>` up to 30 repos ranked worst-first), zero network access.
- `shipglows-analytics-audit`: local, zero-key, read-only, 100% Python stdlib audience measurement & CNIL compliance audit (`site <path>` and `portfolio [paths...] --workspace <dir>` up to 30 repos ranked worst-first), zero network access.
- `shipglows-ui-audit`: local, zero-key, read-only branding, design-system drift, and WCAG 2.2 AA accessibility audit (`site <path>`, `portfolio [paths...] --workspace <dir>`, `brand-sheet <path>`); `--live` uses strictly local Playwright Chromium.
- `shipglows-email-audit`: local, zero-key, read-only, 100% Python stdlib newsletter & central email audit (`site <path>` and `portfolio [paths...] --workspace <dir>` up to 30 repos ranked worst-first; optional `--live` GET/OPTIONS and `--use-env-config` non-secret cross-check).
- `shipglows-product-audit`: local, zero-key, read-only, 100% Python stdlib product lifecycle audit (`site <path>` and `portfolio [paths...] --workspace <dir>` up to 30 repos ranked worst-first; updates, roadmap, CORS, cross-links, Flutter app parity, optional `--live`).
- `shipglows-serp`: one-shot localized Google SERP snapshot (SerpApi), not GSC.
- `shipglows-search` / `shipglows-fetch`: web discovery and page reading with provider fallback, not GSC performance.
- Third-party SaaS connectors (e.g., SEOcrawl MCP): strictly optional when already connected by the operator; never required for audits and never substituted for verified GSC data.