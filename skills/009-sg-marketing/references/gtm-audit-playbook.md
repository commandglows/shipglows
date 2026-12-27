---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.11.0"
project: ShipGlows
created: "2026-07-16"
updated: "2026-12-27"
status: active
source_skill: 009-sg-marketing
scope: gtm-audit
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/references/source-intake-classification.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/lifecycle-and-conversion-email-sequences-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/editorial-pr-and-authority-outreach-playbook.md
  - skills/references/direct-acquisition-communities-and-paid-playbook.md
  - skills/references/user-profiling-and-intake-contract.md
  - skills/references/controversial-and-underground-topics-doctrine.md
  - skills/references/offer-pricing-unit-economics-and-validation-playbook.md
  - skills/references/clean-funnels-and-ethical-cro-playbook.md
  - skills/references/paid-acquisition-google-meta-retargeting-playbook.md
  - skills/references/launches-organic-and-partnerships-playbook.md
  - skills/references/complex-objections-and-b2b-positioning.md
  - shipglows_data/technical/product-behavior-intelligence.md
depends_on:
  - artifact: skills/references/decision-quality-contract.md
    artifact_version: "1.2.0"
    required_status: active
supersedes:
  - skills/408-sg-audit-gtm/SKILL.md
  - skills/408-sg-audit-gtm/references/gtm-audit-workflow.md
evidence:
  - "Migrated from 408-sg-audit-gtm during marketing-surface consolidation."
next_step: "/103-sg-verify consolidate marketing skills under sg-marketing"
---

# GTM Audit Playbook

Use only for `009-sg-marketing gtm <page|funnel|project|global>` or `009-sg-marketing audit gtm <page|funnel|project|global>`.

## Context, Proof, And Confidence

Read business, branding, technical-guidelines, and optional competitors/affiliate contracts when present. Report each contract's version, status, updated date, confidence, and next-review value. Missing, stale, low-confidence, or unversioned context is a proof gap and caps the affected grade; absence alone does not prohibit a bounded audit.

Load `source-intake-classification.md` for material competitor, marketplace, or review evidence and cross-check at least one customer-feedback surface when available. Load the draft product-behavior reference when positioning depends on activation, retention, or feature-value proof; do not convert visits, signups, or clicks into behavioral proof.

Treat public promises as product contracts. Security, compliance, AI, payment, pricing, availability, automation, savings, and results claims need visible product/documentation evidence. Flag a mismatch rather than giving an unqualified high grade.

Apply `$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md` as the **Offer-Before-Growth Gate**: verify all 7 Offer components (solvent targetable ICP, financial pain, measurable outcome != features, end-to-end mechanism, legitimate risk-reversal guarantee, ICP-matched proof or bounded pilot strategy, ROI-anchored pricing) and the **AI-compounding** filter before recommending acquisition channels, campaigns, or spend. If critical pillars are missing/`undecided`, report `offer-gate: incomplete (soft-blocked)` with exact remediation steps unless the run is exploratory or explicitly operator-overridden.

## Audit Flow

- For a page, read the target, navigation, homepage, pricing where relevant, and the page's funnel role. Grade positioning/differentiation, conversion architecture, trust/proof, objections, funnel alignment, analytics, market readiness, and documentation coherence. When launch windows, bounded pilot capacity, or conversion urgency are in scope, apply `$SHIPGLOWS_ROOT/skills/references/authentic-urgency-doctrine.md` (real kept offer windows or intrinsic cost-of-inaction/buyer-trigger framing; zero promotional urgency on sensitive health/addiction audiences). When evaluating proof hierarchy, launch-stage pilots/substitutes, testimonial collection moments, or anonymized VoC phrasing, apply `$SHIPGLOWS_ROOT/skills/references/proof-testimonials-and-voc-doctrine.md`. When auditing hero clarity, objection FAQs, or pricing-page structure (TTC clarity, honest status-quo anchor, 1–3 tiers max, under-price friction relief), apply `$SHIPGLOWS_ROOT/skills/references/conversion-pages-and-copy-approval-doctrine.md`. When evaluating opt-in email conversion and retention arcs (welcome, trial, 3–4 angle follow-up/reactivation with clean sunset outside sensitive domains; zero sales pressure on health/addiction), apply `$SHIPGLOWS_ROOT/skills/references/lifecycle-and-conversion-email-sequences-doctrine.md`.
- For a project, map the positioning statement and every conversion path from traffic source through post-conversion. Audit awareness, consideration, conversion, and retention surfaces; evaluate user-profiling intake and anonymous profile breakdown (`profileIntakes`, never free text or PII) per `$SHIPGLOWS_ROOT/skills/references/user-profiling-and-intake-contract.md`; evaluate **Product-Channel + Founder-Channel Fit** across the full channel spectrum (including micro-creators warm-up -> personalized DM -> dedicated tracked link and SEO/AEO free tools) to lock **1 primary channel** (+ 0–2 secondary) and a **30-day action plan**. Enforce **WIP-3** rapid experimentation with **Kill / Improve / Keep** reviews and **automate proven winners ONLY**: when ContentGlows manages the project and `contentglows` MCP is callable, inspect `get_channel_strategy`, `list_growth_experiments`, and `list_project_lessons` first and propose drafts via `propose_growth_experiment` (never duplicating a tracker in Markdown or bypassing human-only activation/verdicts); use `shipglows_data/business/gtm.md` only outside ContentGlows or for non-editorial tests. For first launch, pricing/payment changes, or before opening traffic, require `$SHIPGLOWS_ROOT/skills/references/pre-gtm-launch-readiness-gate.md` (`pre-gtm: ready` vs `pre-gtm: incomplete (soft-blocked)`); then test trust architecture, analytics/events/UTMs (on Astro sites, run read-only `shipglows-analytics-audit site <repo>` to verify `@shipglows/astro-analytics` CNIL compliance, absence of non-exempt trackers, and `data-sg-checkout` attribution with UTMs strictly gated by consent), and when newsletter lead capture or public archives exist on Astro sites, run read-only `shipglows-email-audit site <repo> --live` to verify `@shipglows/astro-email`, fail-closed Turnstile gating, CSP3/CORS reachability, and working archive subscribe links, mobile/forms/payment where applicable, legal/support readiness, and launch-critical documentation coherence.
- When operational acquisition or outreach is in scope for a project or campaign, load only the matching conditional playbook: `$SHIPGLOWS_ROOT/skills/references/editorial-pr-and-authority-outreach-playbook.md` (manual listicle/comparison outreach, reactive PR including Press Ranger Pro MCP, podcast guesting, curated directories/comparators, on-site alternative pages, niche newsletters, and EN/FR newswire guardrails) or `$SHIPGLOWS_ROOT/skills/references/direct-acquisition-communities-and-paid-playbook.md` (ethical 1-to-1 DM/email prospecting, value-first community seeding, post-activation referral/affiliate loops, and paid test cards with spend caps); keep all external outreach, community posts, and media spend draft-only and human-executed.
- For deep offer/pricing/funnel/paid/launch audits, load only the matching leaf under `$SHIPGLOWS_ROOT/skills/references/`: `offer-pricing-unit-economics-and-validation-playbook.md` (unit economics, pricing tiers, validation), `clean-funnels-and-ethical-cro-playbook.md` (funnels, checkout/CRO), `paid-acquisition-google-meta-retargeting-playbook.md` (Google/Meta/retargeting), `launches-organic-and-partnerships-playbook.md` (organic launches, co-marketing, partnerships), or `complex-objections-and-b2b-positioning.md` (B2B positioning, high-stakes objections).
- For `global`, select applicable commercial projects explicitly, run bounded project audits, then synthesize cross-project patterns. Do not infer every repository is in scope.

Return A/B/C/D grades with exact evidence, affected surface, business consequence, proof gaps, and bounded owner route. The overall assessment must not average away a launch-critical claim or trust failure.

## Remediation, Tracking, And Reporting

Fix only when explicitly requested or owned by the active chantier; for any user-visible commercial or selling copy edit — even a single word — present an explicit validation prompt to Diane with an exact Before/After comparison table first per `$SHIPGLOWS_ROOT/skills/references/conversion-pages-and-copy-approval-doctrine.md` (zero silent rewrites). Prioritize broken conversion paths, missing trust signals, missing measurement, legal/compliance gaps, then funnel leaks. Do not recommend building unshipped features as if they existed; separate product decisions from optimization.

Before an audit/task write, load `operational-record-format.md`, re-read the target immediately before editing, and update only the intended traffic-first record. Record audit findings in applicable project-local audit logs and follow-ups in the correct tracker; stop if the anchor remains ambiguous after one re-read.

Report scope, a `Business metadata versions` section, positioning, funnel, page/funnel grades, trust, analytics, launch readiness, documentation coherence, proof gaps, confidence, findings, and the next real action. Evaluate `Chantier potentiel` for non-trivial product, pricing, funnel, analytics, or trust decisions. When invoked with a health-dimension scope (`gtm: ...`) or asked for a `shipglows-verdict`, end with one `shipglows-verdict` block (`"dimension":"gtm"`) per `$SHIPGLOWS_ROOT/skills/references/audit-verdict-contract.md`.

## Stops And Quality Bar

- Do not invent market evidence, conversion data, revenue, testimonials, or customer proof.
- For France/EU contexts, assess RGPD, legal notices, CGV, and consent where applicable without giving legal advice.
- Public recommendation strength must match evidence; missing material context is named, not hidden.
- **Practice vs. Coverage:** refusing to *use* dark patterns, hype, or deceptive funnels in our GTM never blocks using controversies, underground tactics, or obsolete tools as editorial decoding/debunking angles per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`.
- Preserve focused contract, metadata, and budget checks after playbook changes.
