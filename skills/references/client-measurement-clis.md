---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-11-15"
updated: "2026-12-16"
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
- `shipglows-serp`: one-shot localized Google SERP snapshot (SerpApi), not GSC.
- `shipglows-search` / `shipglows-fetch`: web discovery and page reading with provider fallback, not GSC performance.
- Third-party SaaS connectors (e.g., SEOcrawl MCP): strictly optional when already connected by the operator; never required for audits and never substituted for verified GSC data.