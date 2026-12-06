---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-06"
status: active
source_skill: 007-sg-content
scope: content-governance-and-quality
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/007-sg-content/SKILL.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - tools/editorial_slop_probe.py
depends_on: []
supersedes: []
evidence:
  - "Wave 8 extracted post-route governance and editorial quality."
  - "Operator correction 2026-08-21: agents must not omit translation when an article surface declares multiple locales."
next_step: none
---

# Content Governance and Quality

For public content, inspect the project content map and declared surface, page intent, claim register, blog/article policy, and runtime schema. Produce Editorial Update Plan and Claim Impact Plan when relevant. A missing required surface blocks creation pending a spec or explicit surface decision.

Align title, slug, H1, intro, H2/H3, CTA, and internal links around one honest promise. Improve the real reader job, funnel role, adjacency, and discoverability without outgrowing product truth. Strong unused title variants may become truthful subheads. ShipGlows-led workflows should not be reframed as operator homework; distinguish what the requester supplied from what the skills transform.

Resolve routine structure, cross-links, wording, and promise mismatch autonomously, applying `skills/references/editorial-anti-slop-contract.md` (`tools/editorial_slop_probe.py`) to eliminate generic AI hype across FR/EN public prose. Ask only for business truth, audience nuance, positioning, product emphasis, or competing surface/funnel choices that materially change the result.

## Mandatory Article Locale Parity

Before creating or materially updating an article, resolve all declared public article locales from project governance and the runtime schema. Treat every mapped locale peer as one atomic deliverable: draft or update the source-faithful body, locale-native title, description, summary, slug, CTA, internal links, publication state, article identity, and alternate-locale mapping in the same workstream. Routine translation is agent-owned; never leave it as operator homework or an untracked follow-up.

Block readiness, closure, and delivery for `ARTICLE-LOCALE-MISSING` when a declared peer does not exist, `ARTICLE-LOCALE-STALE` when a material source change does not update every peer, or `ARTICLE-LOCALE-METADATA` when identity, publication state, or locale mapping diverges. Adapt idiom rather than translating literally, but preserve claim strength, caveats, and meaning. A single-locale article is valid only when the article surface is explicitly monolingual by project or operator decision; never infer that exception from a missing translation.

## Offer Gate And ContentGlows Boundary

Before drafting or enriching conversion, BOFU, or acquisition-campaign content, verify the **Offer-Before-Growth Gate** (`$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`): report `offer-gate: incomplete (soft-blocked)` if core offer/ICP/proof pillars are unresolved unless exploratory or explicitly operator-overridden. Keep repo-governed docs, articles, schemas, and claims in ShipGlows; delegate operational editorial/social multi-format production, Audience Watch, **WIP-3** content experiments, and proven-format lessons to **ContentGlows** (`contentglows` MCP for reads/drafts; human-only activation, verdicts, and publishing in app) without duplicating its tracker in Markdown.
