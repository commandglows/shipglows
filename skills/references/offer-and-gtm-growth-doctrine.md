---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.5.0"
project: ShipGlows
created: "2026-12-06"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: offer-and-gtm-growth-doctrine
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/market-study-playbook.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/009-sg-marketing/references/copywriting-audit-playbook.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/406-sg-seo/references/seo-ai-visibility-review.md
  - skills/references/operator-roles/traffic-manager.md
  - skills/references/content-owner-handoffs.md
  - skills/references/portfolio-commercial-catalog-contract.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/offer-pricing-unit-economics-and-validation-playbook.md
  - skills/references/clean-funnels-and-ethical-cro-playbook.md
  - skills/references/launches-organic-and-partnerships-playbook.md
  - templates/gtm_context.md
depends_on: []
supersedes: []
evidence:
  - "2026-12-06 operator choices 1A, 2A, 3A. 2026-12-19 living-brand-platform question loop."
next_review: "2027-06-06"
next_step: "python -m unittest tools.test_marketing_gtm_playbook_integration_contract"
---

# Offer And GTM Growth Doctrine

Direct conditional leaf for demand, offers, GTM, acquisition, conversion copy, BOFU, SEO/AEO assets and experiments. No sibling loads.

## 1. Offer-Before-Growth Gate (Soft Explicit Lock)

Never recommend acquisition channels, ad spend, outbound campaigns, or conversion copy before verifying the **7 Offer Components** and the **Mission & AI-Compounding Filter** against governed project truth (`shipglows_data/business/business.md`, `shipglows_data/business/gtm.md`, `shipglows_data/business/commercial-offer-catalog.md`, `shipglows_data/editorial/claim-register.md`, respecting `portfolio-commercial-catalog-contract.md` authority states and `editorial-anti-slop-contract.md`):

1. **Customer (ICP)**: specific, solvent, reachable buyer, situation and disqualifiers.
2. **Pain**: felt or financial cost in revenue, hours or risk.
3. **Outcome (`Outcomes > Features`)**: measurable buyer result.
4. **Mechanism**: discovery → checkout → first success → delivery → support/recovery.
5. **Guarantee (Legitimate Risk Reversal)**: address the top objection only with verified policy and operator-approved terms. Never invent guarantees.
6. **Proof & Pilot Strategy**: ICP-specific case or retention evidence. If absent at launch, propose honest launch-stage replacement proofs or a bounded free or steeply discounted **pilot** for verifiable proof, collect testimonials ethically post-first-success, and reuse anonymized VoC phrasing per `proof-testimonials-and-voc-doctrine.md` (strictly voluntary anonymized stories only on sensitive health or addiction audiences). Never invent social proof.
7. **ROI-Anchored Pricing**: ground pricing in measurable buyer ROI and honest status-quo anchoring (no fake strikethroughs, 1–3 tiers max, under-price friction relief, calm tone on sensitive health/addiction audiences) per `conversion-pages-and-copy-approval-doctrine.md`, which also requires Diane's explicit validation prompt with a Before/After table before even a 1-word edit to visible commercial copy. Preserve `decided`, `implemented`, and `undecided` states. Never invent prices. For deep unit-economics modeling, pricing experiments, or demand validation gates, load `offer-pricing-unit-economics-and-validation-playbook.md`.

Genuine offer timing (verifiable cost of inaction, buyer readiness trigger, or a real bounded pilot/dated launch window honored strictly) must live in governed offer truth—never fabricated scarcity, and never promotional urgency on sensitive health or addiction audiences.

### Mission & AI-Compounding Filter

Verify the product/offer umbrella passes three criteria:

- anchored in real domain expertise and workflow truth;
- **AI-compounding** (becomes stronger and more defensible as foundation models advance, rather than being trivially replaced by a prompt);
- backed by evidenced willingness to pay.

### Soft Explicit Lock Rule

If critical Offer pillars or the AI-compounding thesis are missing, `unknown`, or `undecided`, return `offer-gate: incomplete (soft-blocked)` with the exact missing pillars and remediation/pilot steps. Refuse to present a channel or launch plan as launch-ready unless the operator explicitly overrides the gate for exploration, research, or a bounded pilot.

## 2. Product-Channel + Founder-Channel Fit & 1-Primary-Channel Focus

Evaluate the full distribution spectrum instead of defaulting to generic social posting: short-form video, long-form video, written/editorial, SEO/AEO via free tools, referrals, paid ads, communities, affiliates, partnerships, newsletter, email/DM outreach, and micro-creators.

- Rank the **top 3 channels** on two axes: **(a) Product-Channel Fit** (where the solvent ICP actively searches, learns, or buys) and **(b) Founder-Channel Fit** (formats the operator genuinely enjoys and can sustain consistently).
- Commit to **1 primary channel** (plus 0–2 secondary channels) backed by a concrete **30-day action plan** (weekly cadence, target volume, message angle, conversion bridge, and measurement signal). For funnel architecture/ethical CRO or organic launches/partnerships depth, load `clean-funnels-and-ethical-cro-playbook.md` or `launches-organic-and-partnerships-playbook.md` directly.

### Micro-Creators Acquisition Protocol

When micro-creators fit the ICP and founder cadence, execute an ethical, relationship-first sequence:

1. Shortlist **5–15 ICP-aligned micro-creators** whose audience matches the exact buyer problem.
2. Run authentic organic **warm-up** (thoughtful engagement on recent content before pitching).
3. Send a **personalized DM/outreach** anchored in their specific work and clear audience value — zero mass copy-paste spam.
4. Issue a **dedicated tracked signup/affiliate link** (UTM/short link + commercial disclosure aligned with `shipglows_data/business/affiliate-programs.md`) so real conversions are attributed.

### SEO / AEO Free-Tool Acquisition Assets

Pair informational SEO/AEO with genuine **utility-first free tools** (calculators, diagnostics, checkers, interactive templates) targeting high-intent ICP queries to earn natural links, AI citations, and qualified entry into the core offer (never thin or doorway spam).

## 3. Rapid Experimentation (WIP-3), Kill / Improve / Keep & Proven-Winner Automation

For each priority objection, link a sourced customer question or labeled hypothesis to its journey step and Product proof. Use GTM `brand_claims` when present. Suggest one action (page, demo, support reply or product change) and a behavioral metric. Resolve unsupported promises first. Feed observed results back into the relevant source with approval. A proposed test grants no activation rights.

### ContentGlows Operational Cockpit (Default)

For projects managed in ContentGlows, channel strategy (`1` primary + up to `2` secondary + 30-day plan), Audience Watch, **WIP-3** growth experiments (max 3 `active` per project, 1 `changed_variable`, proven-format inspiration, tracked links, auto + manual social metrics), weekly check-ins, and human-only winner promotion live in ContentGlows:

- When the `contentglows` MCP server is callable, read live state first (`get_channel_strategy`, `list_growth_experiments`, `list_project_lessons`, `get_project_context`, `list_audience_watches`).
- Submit new ideas, drafts, or experiment proposals strictly as drafts (`propose_growth_experiment`, `attach_item_to_growth_experiment`, `create_idea`, `create_content_draft`).
- Never duplicate ContentGlows experiment tracking in Markdown for ContentGlows-managed projects, and never bypass human-only activation, verdict conclusion, winner promotion, or publishing in the app.

### Lightweight Repository Fallback

Only for projects NOT managed in ContentGlows, or for non-editorial tests (pricing, landing sequence, outbound/micro-creator outreach, free-tool conversion), track at most **3 active parallel experiments** in `shipglows_data/business/gtm.md` (`## Experiments`), each inspired by proven formats and naming: hypothesis, 1 `changed_variable`, preserved constants, time/sample window, primary metric, and review cadence.

### Kill / Improve / Keep Cadence & Winner Automation

Avoid aimless "build in public" posting without conversion signal. Review active experiments on cadence (default 7 days or target sample) using honest observed metrics (missing data != `0`; impressions/views != conversion) and record an explicit verdict:

- **Kill**: stop the test, free the WIP slot immediately, and log what failed.
- **Improve**: close the parent test and launch one bounded iteration changing **1 variable**.
- **Keep / Winner**: sustain and scale. **Automate proven winners ONLY** — never automate unproven channels, outbound scripts, or formats; convert only validated converting winners into repeatable routines or scheduled workflows.
