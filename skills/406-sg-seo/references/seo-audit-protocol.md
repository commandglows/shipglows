---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-audit-protocol
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems: [skills/406-sg-seo/SKILL.md, tools/shipglows_seo_audit.py, tools/shipglows_analytics_audit.py, tools/shipglows_openpagerank.py, skills/references/client-measurement-clis.md, skills/references/controversial-and-underground-topics-doctrine.md]
depends_on: []
supersedes: []
evidence: ["SEO common doctrine and tracking extraction."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# SEO Audit Protocol

SEO attracts the right user to a true promise. Start with business/brand/guideline metadata; stale, draft, missing or low-confidence contracts cap keyword/intent/claim confidence. Name missing business context as a proof gap, but continue bounded audit.

Before public content or mapped technical changes, load the editorial or technical corpus as applicable. Report Editorial, Claim and Documentation Update Plans when relevant. Claims about OpenAI/ChatGPT/current APIs/models/pricing require official current documentation; third-party AEO/GEO claims require current attributable sources. Never present fixed citation/adoption statistics as doctrine without fresh evidence.

Use traffic-first operational records and task-registry routing for follow-up: editorial work goes to editorial roadmap, technical work to tasks. Re-read a tracker before minimal write. Audit results are read-only and never authorize code/content changes. Never recommend deleting, deindexing, or censoring a page solely because it covers a controversy, a polarizing or legally implicated public figure, an underground/manipulative tactic, or a discontinued/obsolete tool — reframe with dated status, post-mortem, factual debunking, and healthy alternatives per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`.

Evidence hierarchy (free-plan compatible by default):
1. Run `$SHIPGLOWS_ROOT/cli/shipglows-seo-audit.sh` (`tools/shipglows_seo_audit.py`) first for deterministic, zero-cost technical SEO, structured-data, and AEO/AI-crawler checks (`--allow-local` for local dev servers; optional local Chromium degrades gracefully when unavailable). For Astro sites, also run read-only `$SHIPGLOWS_ROOT/cli/shipglows-analytics-audit.sh` (`site <repo>` or `portfolio`) to check CNIL consent-exempt audience measurement, absence of `onthe.io` / `/a/s.js` / duplicate `@vercel/analytics`, opt-out presence, and CSP compatibility with `https://api.contentglows.com`.
2. Run `$SHIPGLOWS_ROOT/cli/shipglows-gsc.sh` (free official Google Search Console API) by default for verified search performance, sitemaps, and URL inspection when an operator profile is authorized.
3. Optional domain-authority enrichment: run `shipglows-seo-audit authority <domains...>` (read-only Open Page Rank via `OPENPAGERANK_API_KEY`, monthly cache, single-IPv4 free tier) when qualifying competitor or PR/listicle domains; never required for technical audits and never a substitute for GSC.
4. Keep `mcp__hoverify__*` (`$SHIPGLOWS_ROOT/skills/references/hoverify-mcp.md`) and third-party platforms such as SEOcrawl MCP strictly optional when already connected or explicitly requested; never require paid SaaS tools or fail an audit on a free plan when they are absent.
