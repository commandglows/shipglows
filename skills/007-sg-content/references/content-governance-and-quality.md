---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.11.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-27"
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
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/lifecycle-and-conversion-email-sequences-doctrine.md
  - skills/references/controversial-and-underground-topics-doctrine.md
  - skills/references/video-youtube-shortform-playbook.md
  - skills/references/editorial-pillar-cluster-anti-slop-playbook.md
  - skills/references/repurposing-1-to-n-and-organic-social-playbook.md
  - skills/references/transparent-affiliate-monetization-playbook.md
  - tools/editorial_slop_probe.py
depends_on: []
supersedes: []
evidence:
  - "2026-12-25: optional article quizzes use the shared Astro article model."
  - "Wave 8 extracted post-route governance and editorial quality."
  - "Operator correction 2026-08-21: agents must not omit translation when an article surface declares multiple locales."
next_step: none
---

# Content Governance and Quality

For public content, inspect the project content map and declared surface, page intent, claim register, blog/article policy, and runtime schema. Produce Editorial Update Plan and Claim Impact Plan when relevant. A missing required surface blocks creation pending a spec or explicit surface decision.

Align title, slug, H1, intro, H2/H3, CTA, and internal links around one honest promise. Improve the real reader job, funnel role, adjacency, and discoverability without outgrowing product truth. Strong unused title variants may become truthful subheads. ShipGlows-led workflows should not be reframed as operator homework; distinguish what the requester supplied from what the skills transform.

Resolve routine structure, cross-links, wording, and promise mismatch autonomously, applying `skills/references/editorial-anti-slop-contract.md` (`tools/editorial_slop_probe.py`) to eliminate generic AI hype across FR/EN public prose. Load only the matching shared leaf under `$SHIPGLOWS_ROOT/skills/references/` when needed: `editorial-pillar-cluster-anti-slop-playbook.md` (pillar/cluster editorial planning & anti-slop craft), `video-youtube-shortform-playbook.md` (YouTube & short-form scripting/hooks), `repurposing-1-to-n-and-organic-social-playbook.md` (1-to-N repurposing & organic social), or `transparent-affiliate-monetization-playbook.md` (disclosed affiliate/monetized content). Ask only for business truth, audience nuance, positioning, product emphasis, or competing surface/funnel choices that materially change the result.

## Controversial, Popular, And Underground Coverage

In scoping, drafting, enrichment, and audits across all brands (including sensitive health, violence, and addiction brands), apply `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`: keep a strict split between what we refuse to *practice* and what we freely *cover*, allow sharp viral-capable headlines that honestly deliver, and never censor controversies, active public affairs, manipulative methods, or discontinued tools. Gate only on reader value, factual legal safety (dated public facts + explicit presumption of innocence for non-final cases + zero gratuitous defamation), and physical safety.

## Optional article quizzes

When drafting or revising an Astro article, consider a short quiz if readers can apply a lesson or check a common misunderstanding. Skip it when it adds little. For a new or existing quiz, use the Article quiz section of `skills/references/content-tree-model.md`. Base every question and correction on the article alone. Give one unambiguous answer, plausible alternatives of similar length and a reason in the site's voice. Vary the correct position. Never ask for personal disclosures, screen for symptoms or turn a score into a health assessment.

## YouTube Opportunities During Editorial Audits

For each audited public article, run this pass alongside the editorial review.
Group translations by article and choose the audience's language. Keep the
article and the ordinary audit findings intact. A missing signal only limits
the video recommendation.

1. Identify a visible task, before/after or comparison the viewer can reproduce.
   Name the shot that proves the result. Skip talking-head summaries without a demo.
2. Resolve the active brand via ContentGlows MCP as in step 4. Inspect
   `search_actions(name="get_search_console_impact")` and use `run_action`
   with `arguments={"request":{"projectId":id}}`. Verify siteUrl and projectId.
   Use ready videoCandidates as leads (up to 30 page/query pairs with at
   least 100 impressions), never as the full sample for a quartile.
   Use the verified property's read-only GSC performance data for the latest
   28 complete days. Compare page impressions within the same brand, country
   and language. Use the project's high-demand threshold or, by default,
   positive impressions in the upper quartile of at least four comparable
   articles. Record the cutoff and period. Never rank a partial sample or
   infer demand from a CTR decline alone.
3. For each qualifying page, inspect actual Google results for its leading
   relevant query in the target market. Record date, query, device, country
   and a visible video result URL. A YouTube search alone cannot confirm
   Google placement. Check the brand's channel, embeds and content inventory
   for an equivalent demonstration. Treat inaccessible results as unknown.
4. Via ContentGlows MCP, resolve one active project with `list_projects`.
   Inspect `list_ideas(project_id, limit=200)` and
   `list_contents(project_id, limit=200)` across statuses. Read `items`,
   inspect close matches via `get_idea` or `get_content`. Match canonical URLs
   without tracking parameters, locale peers, and the same task and outcome
   even under different titles. Skip existing videos, drafts, proposed or
   dismissed equivalents. If ideas exceed returned rows or contents fill
   the limit (their total may count only returned rows), narrow by status
   covering all states or flag incomplete coverage. Never assume an empty
   inventory on error.
5. For each proven, unique opportunity, automatically save one unpublished
   idea via MCP during the editorial audit. Explicit read-only or preview
   requests, uncertain matches, missing evidence, unavailable MCP or an
   unauthorized destination yield a recommendation only. Serialize writes,
   recheck duplicates immediately before each and include this run's matches.
   For an exact current candidate, prefer the dedicated ContentGlows action
   `create_search_console_video_idea` via search_actions then run_action with
   `arguments={"request":{"body":{"projectId":id,"page":url,"query":query,"videoUrl":youtube_url,"demonstration":notes,"noEquivalent":true}}}`.
   Include SERP date, country, device, the proof and three shots in notes.
   Verify via list_ideas and get_idea by page and query. A skip, rejection,
   timeout or uncertain response never authorizes a second creation path.
   For independent qualifying evidence outside the candidate list or legacy
   servers without the action, use the existing generic path below.
   Use `create_idea(project_id, title, notes, tags=["youtube", "editorial-audit"],
   sources=[{"kind":"link","url":canonical_url,"title":article_title}])`.
   Write in the target language. Give a specific video title, angle, three
   shots (problem, action, visible proof), article URL and dated evidence
   in notes. Never publish or start production.
6. For the generic path verify the returned ID, project, `raw_data.notes` and linked source
   (`raw_data.attachments`, `raw_data.url`) via `get_idea`. On an
   ambiguous response, reconcile by ID or fresh inventory before any retry.
   If only the source failed, use `attach_source_to_idea` on the existing ID
   after confirming the link is missing. Report verified ideas, skipped
   duplicates and unresolved gaps separately. Never recreate a partial save.

## Pre-Publication Search And Proof Hygiene

Before marking an article or practical guide ready for publication:

- **Snippet budgets:** Keep article `title` ≤ 60 characters (to avoid Google truncation when site templates append a brand suffix) and ensure `description` is present and ≤ 158 characters in every locale, unless the project explicitly declares different limits.
- **Answer-first structure on practical guides:** On how-to and customer-question articles, place a short direct answer (clear rule or concrete steps) near the top using the reader's everyday vocabulary (e.g., "PC" when relevant, not only generic wording) before long background explanations.
- **Original visual proof:** On product and workflow guides, verify whether real first-party visual proof (screenshot, GIF, diagram, or concrete demonstration) is included. When missing, surface the gap explicitly to the operator rather than treating a text-only guide as visually complete.

## Mandatory Article Locale Parity

Before creating or materially updating an article, resolve all declared public article locales from project governance and the runtime schema. Treat every mapped locale peer as one atomic deliverable: draft or update the source-faithful body, locale-native title, description, summary, slug, CTA, internal links, publication state, article identity, and alternate-locale mapping in the same workstream. Routine translation is agent-owned; never leave it as operator homework or an untracked follow-up.

Block readiness, closure, and delivery for `ARTICLE-LOCALE-MISSING` when a declared peer does not exist, `ARTICLE-LOCALE-STALE` when a material source change does not update every peer, or `ARTICLE-LOCALE-METADATA` when identity, publication state, or locale mapping diverges. Adapt idiom rather than translating literally, but preserve claim strength, caveats, and meaning. A single-locale article is valid only when the article surface is explicitly monolingual by project or operator decision; never infer that exception from a missing translation.

## Offer Gate And ContentGlows Boundary

Before drafting or enriching conversion, BOFU, or acquisition-campaign content, verify the **Offer-Before-Growth Gate** (`$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`): report `offer-gate: incomplete (soft-blocked)` if core offer/ICP/proof pillars are unresolved unless exploratory or explicitly operator-overridden. For BOFU and conversion content, apply `$SHIPGLOWS_ROOT/skills/references/authentic-urgency-doctrine.md` (verifiable cost of inaction, buyer trigger, or governed kept offer window; zero promotional urgency on sensitive health/addiction domains). When structuring proof, testimonial consent, launch-stage replacement proofs, or VoC reinjection, apply `$SHIPGLOWS_ROOT/skills/references/proof-testimonials-and-voc-doctrine.md`. For conversion pages (hero, objection FAQs, pricing) and Diane's commercial copy lock, apply `$SHIPGLOWS_ROOT/skills/references/conversion-pages-and-copy-approval-doctrine.md`: any edit (even 1 word) to user-visible commercial copy, CTAs, or offer inserts requires an explicit validation prompt showing an exact Before/After comparison table first (zero silent rewrites; purely informational prose stays flexible). Align opt-in conversion and lifecycle email sequences with `$SHIPGLOWS_ROOT/skills/references/lifecycle-and-conversion-email-sequences-doctrine.md` under `202-sg-emailing`. Keep repo-governed docs, articles, schemas, and claims in ShipGlows; delegate operational editorial/social multi-format production, Audience Watch, **WIP-3** content experiments, and proven-format lessons to **ContentGlows** (`contentglows` MCP for reads/drafts; human-only activation, verdicts, and publishing in app) without duplicating its tracker in Markdown.
