---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-27"
status: active
source_skill: 201-sg-enrich
scope: enrichment-research
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems: [skills/201-sg-enrich/SKILL.md, skills/references/controversial-and-underground-topics-doctrine.md, skills/references/seo-content-refresh-and-decay-playbook.md, skills/references/seo-onpage-intent-eeat-playbook.md]
depends_on: []
supersedes: []
evidence: ["Extracted from the enrichment workflow during Wave 16."]
next_review: "2026-09-12"
next_step: "/103-sg-verify enrichment workflow compaction"
---

# Enrichment Research

Audit existing claims before adding material. Check statistics, dates, APIs, versions, tools, legal/market statements, comparisons, external recommendations, and words such as “currently” or “recently.” Flag stale numbers and deprecated behavior; preserve still-valid evidence. Never delete or discard a closed/discontinued tool, obsolete tactic, or convicted/implicated public figure during freshness checks: update its dated status (including exact procedural stage and explicit presumption of innocence when proceedings are ongoing) and reframe as post-mortem, debunking, or current alternatives per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`.

Research in the target language and English where technical depth helps. Prefer official documentation, primary studies, public datasets, original repositories, and named verifiable cases. Compare leading coverage to locate genuine omissions, not to copy its framing. Cite each material addition close to the supported claim.

For OpenAI, ChatGPT, Codex, models, APIs, pricing, prompt guidance, or tool behavior, use the installed `openai-docs` skill and official OpenAI sources before rewriting the claim. Broader adoption, citation, SEO, or third-party benchmark claims still require appropriate independent primary evidence. Report stale or unsupported OpenAI assertions as an `OpenAI freshness risk`.

Never manufacture a statistic, quote, result, expert view, or case study. If current evidence cannot be found, remove, qualify, or explicitly flag the claim. A numerical density target never overrides accuracy or relevance. For decay diagnostics or intent/E-E-A-T checks, load `$SHIPGLOWS_ROOT/skills/references/seo-content-refresh-and-decay-playbook.md` or `$SHIPGLOWS_ROOT/skills/references/seo-onpage-intent-eeat-playbook.md`.
