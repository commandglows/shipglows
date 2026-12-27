---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-ai-visibility-review
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/editorial-pr-and-authority-outreach-playbook.md
  - skills/references/seo-geo-ai-citations-playbook.md
depends_on: []
supersedes: []
evidence: ["AI visibility review extracted from page and project audits."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# SEO AI Visibility Review

Run `shipglows-seo-audit page <url>` (or `site <url>`) in read-only mode to measure deterministic raw-HTML-vs-rendered-JS text visibility, server-vs-JS JSON-LD, three-tier AI crawler rules in `robots.txt` (`training`, `search_retrieval`, `on_demand_fetch`) plus AI-bot HTTP probe WAF/Cloudflare conflicts, and `/llms.txt` availability without paid tools. Review citation-ready structure, primary-source evidence, author/organization/schema truth (retired rich results: `HowTo` Sept 2023, `Sitelinks Searchbox` Nov 2024, `FAQPage` May 7, 2026 — never recommend them as rich-result levers), consistent brand naming, and corroborating public docs. Load `$SHIPGLOWS_ROOT/skills/references/seo-geo-ai-citations-playbook.md` for GEO/AI-citation strategy and evidence limits. Do not promise crawlers, rankings, citations, or schema effects. When `mcp__hoverify__*` is discoverable, `audit_geo` is optional complementary evidence per `$SHIPGLOWS_ROOT/skills/references/hoverify-mcp.md`. Fresh official sources govern OpenAI claims; current attributable sources govern market/AEO claims.

## Free-Tool Acquisition Assets (SEO & AEO)

When assessing organic acquisition leverage in read-only audits or launch reviews, evaluate utility-first **free-tool** opportunities (calculators, diagnostics, checkers, interactive templates) targeting high-intent ICP queries to attract natural backlinks and AI citations. Require genuine utility (never thin or doorway spam), server-rendered explanatory context, valid structured data, verifiable calculation/output honesty, and a clear, honest bridge to the core 7-component offer per `$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`. Keep audit outputs strictly read-only and route net-new tool builds through `100-sg-spec` / `sg-development`.

## Off-Site Authority, Listicle & PR Guardrails (Read-Only)

When SEO/AEO acquisition reviews cover ranking listicles, earned reactive PR (including Press Ranger Pro MCP triage when connected), curated directories, or on-site `Alternative to X` / comparison pages, load `$SHIPGLOWS_ROOT/skills/references/editorial-pr-and-authority-outreach-playbook.md` (draft-only / human-sent outreach, rejecting `nofollow` newswire syndication as an SEO pillar, and enforcing EN/US vs FR market fit). Keep all SEO audit outputs strictly read-only.
