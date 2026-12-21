---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-06-28"
updated: "2026-12-21"
status: draft
source_skill: 300-sg-docs
scope: site-launch-checklist
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/checklists/README.md
  - shipglows_data/workflow/playbooks/site-launch-playbook.md
depends_on:
  - artifact: "shipglows_data/workflow/playbooks/site-launch-playbook.md"
    artifact_version: "1.0.0"
    required_status: draft
supersedes: []
evidence:
  - "Legacy source recovered from /home/claude/site-launch-agent-checklist.md on 2026-06-28."
  - "Checklist normalized into reusable transversal form and detached from project-specific notes."
next_review: "2026-07-05"
next_step: "/300-sg-docs migrate additional launch checklists into workflow/checklists"
---

# Site Launch Checklist

## Purpose

Reusable checklist for launching a public site into Google Search Console without canonical, sitemap, robots, or indexation mistakes.

## Applicability

Use for a first launch, relaunch, domain migration, SEO recovery launch, or any production cutover that changes the public canonical surface.

## Required Before Start

- [ ] Root domain identified as `<domain>`
- [ ] Final canonical origin chosen as `<canonical-origin>`
- [ ] Production site deployed on the intended public domain
- [ ] Search Console access available

## Checklist

### 1. Canonical Strategy

- [ ] Root domain identified without protocol or path
- [ ] One final canonical origin chosen
- [ ] Code/config inspected for declared origin
- [ ] Hosting behavior compared with declared origin
- [ ] All absolute public origins aligned: sitemap, robots, `llms.txt`, canonical tags, `hreflang`, `og:url`, JSON-LD

### 2. Live Redirects

- [ ] `https://<domain>/` tested
- [ ] `http://<domain>/` tested
- [ ] `https://www.<domain>/` tested
- [ ] `http://www.<domain>/` tested
- [ ] All variants converge to the same final canonical origin
- [ ] Final page returns `200`
- [ ] No redirect loop or conflicting origin behavior remains

### 3. Public SEO Files

- [ ] `robots.txt` returns `200`
- [ ] `sitemap-index.xml` (or `sitemap.xml` if single-file) returns `200` and parses as valid XML
- [ ] `llms.txt` returns `200` when part of the standard
- [ ] `robots.txt` does not accidentally block the whole site
- [ ] `robots.txt` excludes private surfaces where needed
- [ ] `sitemap-index.xml` (or `sitemap.xml`) contains only public production URLs
- [ ] `sitemap-index.xml` (or `sitemap.xml`) uses the canonical origin consistently
- [ ] `llms.txt` contains no private or non-production links

### 4. Canonical HTML Checks

- [ ] Home page canonical verified
- [ ] One localized page checked if multilingual
- [ ] One category or hub page checked
- [ ] One detail page checked
- [ ] One guide/article page checked
- [ ] One alternatives/comparison page checked if relevant
- [ ] One archived/discontinued page checked if relevant
- [ ] Every sampled page exposes a canonical tag
- [ ] Every canonical target returns `200`
- [ ] No canonical target still redirects to another origin
- [ ] Localized pages canonicalize to themselves

### 4b. Audience Measurement & CNIL Compliance (Astro)

- [ ] `shipglows-analytics-audit site <repo>` passes with zero blocking compliance errors
- [ ] `@shipglows/astro-analytics` (`<Analytics />`) is wired with automatic exclusion of dev, previews, and private/sensitive routes
- [ ] `<AnalyticsPrivacyNotice />` or `<AnalyticsOptOut />` is present in the privacy policy of every active locale
- [ ] Zero non-exempt third-party tracker (`onthe.io`, GA/Meta…), zero legacy `/a/s.js`, and zero duplicate `@vercel/analytics`
- [ ] CSP `connect-src` allows `https://api.contentglows.com` when a restrictive CSP is declared, and the production domain is verified in ContentGlows
- [ ] `data-sg-checkout` is set on purchase links/forms (UTMs strictly gated by consent)

### 4c. Product Lifecycle & App Parity (when `.shipglows.product-updates.json` is present)

- [ ] `shipglows-product-audit site <repo> --live` passes with zero broken `shippedIn`/`relatedRoadmap` links and zero expired `actionRequired.deadline`
- [ ] `/updates.json` and (when `@shipglows/astro-roadmap` is used) `/roadmap.json` return `200` with `Access-Control-Allow-Origin: *` (`includeUpdatesCors` / `includeRoadmapCors`)
- [ ] `shipglowsProductLifecycleGate()` is enabled in Astro config and shipped roadmap items reference their update in `shippedIn`
- [ ] Companion Flutter app (when `app/` exists) wires `shipglows_product_lifecycle` (or `shipglows_updates` + `shipglows_user_feedback`) and stays aligned on version

### 4d. Newsletter & Central Email Capture (Astro, if applicable)

- [ ] `shipglows-email-audit site <repo> --live` passes with zero blocking errors
- [ ] `@shipglows/astro-email` (`resolveNewsletterConfig()`, `<NewsletterSection />` / `<NewsletterSignup />`, `<NewsletterArchive />` with SSR `Origin` forwarding, and `shipglowsEmailGate()`) is used with zero custom or third-party newsletter forms
- [ ] Fail-closed Turnstile gating is enforced (when `turnstile: true` and `PUBLIC_TURNSTILE_SITE_KEY` is missing, the signup form is not rendered and the site domain is registered on the Cloudflare Turnstile widget)
- [ ] CSP3 allows `https://www.commandglows.com` (`connect-src`, `form-action` — or `'self'` on the central host) and `https://challenges.cloudflare.com` (`script-src`, `frame-src`) when a restrictive CSP is declared
- [ ] Public archive routes (`/newsletter`, `/fr/newsletter`, …) render real issues and every `#newsletter-signup` anchor resolves cleanly; central CORS (`OPTIONS`) responds cleanly for the production origin

### 4e. Brand Identity & Favicon

- [ ] `python tools/project_favicon_audit.py project <repo>` reports zero blocking errors (real brand master icon at `shipglows_data/branding/assets/logo/favicon.svg` or `app-icon.png` `512x512`, `site/public/favicon.svg`, `apple-touch-icon.png`, and `favicon.ico` present, and zero stock Flutter/Vite placeholder icons)

### 4f. Content Tree & Snippet Hygiene (when `.shipglows.content.json` is present)

- [ ] `shipglows-content-audit site <repo> --no-save --check` passes with zero broken wikilinks, zero missing translations, zero missing descriptions, and titles ≤ 60 / descriptions ≤ 158 characters
- [ ] Practical product/workflow guides flag any missing original visual proof (screenshot, GIF, or demo)

### 5. Search Console Property

- [ ] Search Console property created or confirmed
- [ ] URL-prefix property (`<canonical-origin>/`) used by default for single-host sites (avoids technical-subdomain noise such as `clerk.*`)
- [ ] `Domain` property used only when tracking multiple public subdomains together or as a DNS verification anchor
- [ ] Property verification completed

### 6. Sitemap Submission

- [ ] Sitemap preconditions validated
- [ ] Sitemap submitted in Search Console
- [ ] Submission status recorded
- [ ] Verified via `shipglows-gsc sitemaps` (note: right after submission, `isPending: true` with `errors: "0"` may still show as "Couldn't fetch" in the UI for 24–48h)
- [ ] No sitemap error reported by Search Console

### 7. Priority URL Inspection

- [ ] Home inspected in URL Inspection
- [ ] 3 to 5 priority URLs inspected
- [ ] Google can fetch the inspected URLs
- [ ] Inspected URLs are indexable
- [ ] Declared canonical is coherent
- [ ] Google-selected canonical is coherent when shown

### 8. Early Indexation Monitoring

- [ ] Coverage/indexation report reviewed
- [ ] Server errors reviewed
- [ ] Soft 404 reviewed
- [ ] Robots exclusions reviewed
- [ ] `noindex` exclusions reviewed
- [ ] Duplicate/canonical conflicts reviewed
- [ ] Important pages marked explored or crawled but not indexed are listed for follow-up
- [ ] Real failures (`5xx`, unintended `404`) separated from expected benign entries (intentional redirects, `www.` canonicals, RSS feeds, intentional `noindex`, technical subdomains) — never click "Validate fix" on benign entries

### 9. Post-Launch Follow-Up

- [ ] `J+1` key URL inspection scheduled or completed
- [ ] `J+3` error review scheduled or completed
- [ ] `J+7` coverage and impressions review scheduled or completed
- [ ] `J+14` canonical/sitemap/robots stabilization review scheduled or completed

## Completion Rule

This checklist is complete only when all blocking items are checked and no unresolved `500`, sitemap failure, or canonical-origin conflict remains.

## Linked Playbook

- [site-launch-playbook.md](../playbooks/site-launch-playbook.md)

## Exceptions

Record exceptions directly below the relevant item with:

- reason
- proof path
- owner
- next action

## Validation

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/workflow/checklists/site-launch-checklist.md
```
