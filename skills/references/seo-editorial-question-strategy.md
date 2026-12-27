---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-19"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: brand-priority-question-strategy
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/sg-seo/SKILL.md
  - skills/406-sg-seo/SKILL.md
  - skills/sg-content/SKILL.md
  - skills/007-sg-content/SKILL.md
  - skills/references/content-quality-rubric.md
  - skills/references/controversial-and-underground-topics-doctrine.md
  - skills/references/seo-onpage-intent-eeat-playbook.md
  - skills/references/seo-semantic-architecture-and-linking-playbook.md
depends_on:
  - artifact: skills/references/editorial-content-corpus.md
    artifact_version: "1.5.0"
    required_status: active
  - artifact: skills/references/content-quality-rubric.md
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-19: Operator approved enriching shared SEO and editorial guidance with a per-brand priority-question strategy."
next_review: "2027-03-19"
next_step: none
---

# SEO And Editorial Priority Question Strategy

## Purpose

Choose the most useful real customer question for each brand's audience and
answer it through the strongest existing public surface. This prioritizes SEO
and editorial work; it does not promise search ranking or AI citation.

## Select A Question From Evidence

1. Resolve the brand, audience, product truth, declared public surfaces, and
   page intent from the project's business and editorial governance.
2. Gather the strongest available evidence of a customer question: Search
   Console query/page data, customer-support or sales questions, audience
   research, approved interview notes, or an existing ContentGlows Audience
   Watch/project insight. Use ContentGlows' MCP when its relevant source data
   is available; read live project context and audience evidence before
   recommending a question.
3. Record the evidence source, date or period, and what it establishes. Separate
   observed demand from an interpretation or hypothesis. Do not invent a query,
   customer request, volume, trend, or brand priority. If evidence is absent,
   say so and either gather it or label any proposal as an unvalidated
   hypothesis; never present a hypothesis as customer demand.
4. Choose one narrow, answerable question with meaningful relevance to this
   brand's audience and product. Prioritize qualified usefulness and fit over
   raw query volume. Avoid generic questions that could apply unchanged to any
   brand. Load `skills/references/seo-onpage-intent-eeat-playbook.md` for
   business-potential / intent / E-E-A-T scoring (including YMYL care) and
   `skills/references/seo-semantic-architecture-and-linking-playbook.md` for
   cluster ownership and cannibalization avoidance.
5. Treat high curiosity or search demand around controversies, polarizing or
   legally implicated public figures, underground/manipulative tactics, or
   discontinued/obsolete tools as high-value editorial opportunities — frame
   them for decoding, debunking, post-mortem, and healthy alternatives under
   `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`
   instead of filtering them out.

## Choose The Surface Before Drafting

1. Inspect the declared content map, page-intent map, and relevant existing
   pages/articles. Check whether an existing page already owns this question or
   a closely overlapping intent.
2. Prefer improving the best-fit existing page when its role can honestly
   expand to answer the question. Preserve its primary intent and funnel job;
   do not create a competing page or repeat substantially the same answer across
   URLs.
3. Propose a new page only when no declared existing surface can serve the
   question without breaking its intent, and the project has an approved,
   declared surface for the new page. Explain the evidence and distinct page
   job; otherwise record the surface gap and stop before inventing a URL.

## Give An Original, Demonstrable Answer

- Answer the question directly in language suited to the brand and audience.
- Add original value grounded in the brand's actual expertise or product: a
  worked example, comparison with stated criteria, reproducible method,
  calculation, first-party observation, or practical demonstration.
- Link factual, numeric, comparative, and product claims to their sources or
  inspectable evidence. Keep limitations and scope visible. Do not fabricate
  customer cases, measurements, expertise, or product capabilities.
- Use a concise answer-first structure when it helps readers, without writing
  for a presumed search or AI extraction format. Never promise ranking,
  inclusion, citation, or traffic from a search engine or AI system.

## Define Measurement Before The Change

Record the target page and baseline period before editing when measurement is
available. Select a small set of metrics that match the question and page job,
such as relevant-query impressions/clicks/CTR, engaged visits, qualified
conversions, or a ContentGlows experiment's declared primary metric. State the
source, comparison window, review date, and known limits. If no baseline or
reliable measurement source exists, record that gap rather than implying an
outcome; do not assign success thresholds without an approved basis.

## Required Decision Record

Keep the working note compact:

- Brand and audience.
- Priority question and evidence source/date, or `unvalidated hypothesis` / `evidence missing`.
- Chosen existing page and why it owns the question, or the approved distinct new surface and its job.
- Original proof or demonstration to include, with claim/source gaps.
- Baseline, metric source, review window, and known measurement limits.
- Any overlap intentionally avoided and the surfaces that should link to the answer.

Update this reference when shared SEO/editorial loaders or the priority-question
workflow changes. Keep Google Search Console authentication, extraction, and
data-retention procedures in their dedicated GSC workflow.
