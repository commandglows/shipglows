---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.1"
project: ShipGlows
created: "2026-08-10"
updated: "2026-09-30"
status: active
source_skill: 406-sg-seo
scope: seo-gsc-evidence-workflow
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - cli/shipglows-gsc.sh
  - tools/shipglows_gsc.py
  - shipglows_data/technical/google-search-console-cli.md
depends_on: []
supersedes: []
evidence:
  - "Official Google Search Console Search Analytics query and authorization documentation reviewed 2026-09-30."
  - "ShipGlows' read-only GSC CLI and SEO evidence path were verified on 2026-09-30."
  - "The ChatGPT plugin directory listed third-party GSC Wizard by 11 Internet on 2026-09-30; it is a separate integration and not part of this workflow."
next_review: "2026-11-10"
next_step: "/103-sg-verify google-search-console-api-cli"
---

# GSC Evidence Workflow

Use this workflow for SEO monitoring and for audits that need current Search Console evidence. It consumes the official Google Search Console API through ShipGlows' read-only local adapter; it never changes a property, sitemap, page, or Google setting.

Natural-language requests such as “clics IA”, “trafic des moteurs IA” or “rapport mensuel IA” select the existing `report-monthly` command under read-only monitoring; they do not create a separate skill or CLI. Robots and AI-crawler access are technical crawlability evidence handled by the SEO audit/monitoring path, not a GSC click metric. Editorial questions and page recommendations remain governed by `skills/references/seo-editorial-question-strategy.md` and require their own project evidence.

## Entry Gate

1. Resolve the executable as `$SHIPGLOWS_ROOT/cli/shipglows-gsc.sh`; do not require a global `gsc` or `shipglows-gsc` alias.
2. Run `auth status` for the requested profile, defaulting to `default` only when no profile was named.
3. If unauthorized, do not launch `auth login`. Report the OAuth prerequisite and use a supplied GSC export or clearly mark live GSC evidence unavailable.
4. If authorized, run `sites` and match the requested project to exactly one property. Accept an explicit `sc-domain:` or exact URL-prefix property first.
5. Stop for operator selection when zero or multiple properties plausibly match. Never infer ownership from a similar domain.

## Evidence Acquisition

Use only the smallest queries needed for the requested outcome:

- `performance`: compare clicks, impressions, CTR, average position, pages, and queries over explicit date ranges. Record the date range, search type, dimensions, and row limit with the interpretation.
- `report-monthly`: compare ordinary Google web clicks with generative AI clicks, list AI page impressions/clicks, and flag high-impression, low-CTR pages. Use a complete calendar month when possible; partial periods are labelled and should not be compared as full months.
- `sitemaps`: verify submitted sitemap status and API-reported errors or warnings.
- `inspect`: inspect only explicit fully qualified URLs attached to the selected property.
- `sites`: establish accessible properties and permission levels; do not expose unrelated property names in a user-facing report.

Recent GSC data can be incomplete and aggregated. A successful API response without rows is not an API failure and must not be reported as proven zero performance; check whether the property is new, the requested period is ready, and the exact property identifier is correct. Treat changes as signals, not proof of causality, and do not call average position a live rank.

Google's Search Analytics API supports optional `scope: generativeAi` for generative AI feature clicks, impressions, and CTR, with historical data from 2026-05-18. It supports Web text, Web multimodal, and Discover; AI scope does not include average position or query-level dimensions. For monthly comparisons use the two date-based property totals from `report-monthly`. The separate page list covers the whole requested period and may be truncated. Never sum top pages to estimate property totals. The report's share is AI clicks divided by ordinary Google web clicks (not AI clicks divided by total clicks across all channels). Empty AI rows mean no reportable AI impressions were returned, not verified zero overall performance. Source: https://developers.google.com/search/blog/2026/12/search-console-api-ai-platforms.

## Security And Failure Handling

- Preserve the `webmasters.readonly` scope. Never request broader scopes for monitoring.
- Never print, copy, summarize, or commit client secrets, refresh tokens, access tokens, token paths, or raw credential files.
- Treat authorization, network, API quota, invalid-property, and revoked-token failures as unavailable evidence, not as proof of an SEO defect.
- Do not silently substitute one property, profile, date range, search type, or dimension for another.
- Keep raw JSON local unless the operator explicitly requests an export; user reports should contain only the evidence needed for the SEO conclusion.

## Reporting Contract

State whether evidence is `live GSC`, `supplied export`, or `unavailable`. For live evidence, include the property, date range, comparison basis, and material API limitations. Separate observed metrics from recommended content or technical changes.
