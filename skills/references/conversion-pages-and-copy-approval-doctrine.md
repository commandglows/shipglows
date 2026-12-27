---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: conversion-pages-and-copy-approval-doctrine
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/references/copywriting-audit-playbook.md
  - skills/009-sg-marketing/references/copy-audit-playbook.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/references/landing-page-copywriting-framework.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/references/portfolio-commercial-catalog-contract.md
  - skills/references/landing-page-experience-coherence.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/authentic-urgency-doctrine.md
  - tools/test_conversion_pages_and_copy_approval_doctrine_contract.py
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-12-27 (Lot 2): adopt concrete conversion-page doctrine for hero clarity, objection-focused FAQs, and honest pricing pages, plus Diane's non-negotiable guardrail requiring explicit before/after validation for even a single word changed on user-visible commercial/selling copy (purely informational editorial prose stays flexible outside commercial CTAs/offer inserts)."
next_review: "2027-06-27"
next_step: "python -m unittest tools.test_conversion_pages_and_copy_approval_doctrine_contract"
---

# Conversion Pages And Commercial Copy Approval Doctrine

Direct conditional leaf; it chains to no skill-local sibling references.

## Purpose And Scope Boundary

Provide concrete guidance for high-clarity conversion pages—first screen (hero), objection-handling FAQs, and pricing pages—and enforce Diane's permanent guardrail prohibiting silent rewrites of user-visible commercial copy.

Keep boundaries clear with neighboring shared contracts:

- `landing-page-copywriting-framework.md` owns section order, Section Role/Claim/Proof/Repetition Ledgers, and the ordered Landing Sequence Plan.
- `proof-testimonials-and-voc-doctrine.md` owns proof strength hierarchy, launch-stage replacement proofs, testimonial consent, and anonymized VoC phrasing.
- `authentic-urgency-doctrine.md` owns the three legitimate urgency levers and the sensitive-domain ban on promotional urgency.
- `portfolio-commercial-catalog-contract.md` owns authoritative plan names, prices, quotas, entitlements, and commercial states (`decided`, `implemented`, `undecided`).
- `landing-page-experience-coherence.md` owns visual-system harmony and component-family grammar alongside `006-sg-design`.
- `controversial-and-underground-topics-doctrine.md` confirms these rules govern *our own* commercial pages and copy approvals, never restricting editorial coverage, analysis, or debunking of deceptive sales pages or controversial topics.

## Activation Gate

Load this doctrine whenever designing, drafting, auditing, enriching, or proposing any change to:

- landing pages, sales pages, offer pages, or pricing pages;
- heroes, commercial headlines/subheads, taglines, CTAs, objection blocks, decision FAQs, or guarantee/risk-reversal copy;
- commercial/conversion emails or offer inserts/CTAs embedded inside articles or guides.

Do not load it for internal technical documentation, pure backend code, or non-commercial operational notifications.

## 1. Non-Negotiable Commercial Copy Approval Guardrail (Zero Silent Rewrites)

- **Hard Rule:** ANY edit to user-visible commercial or selling copy — **even changing a single word** — requires an **explicit operator validation prompt with Diane** before any file is modified, displaying the **exact before/after wording** in a comparison table and target surface. **Zero silent rewrites**, even during audits, polish passes, layout refactors, enrichments, translations of commercial offers, or routine cleanups.
- **Covered Surfaces:** landing pages, sales/offer pages, pricing pages, heroes, commercial headlines and subheads, taglines, CTAs (including commercial CTAs and offer inserts embedded inside blog or guide articles), objection blocks, decision FAQs, guarantee/risk-reversal copy, and commercial/conversion emails.
- **Scope Boundary:** purely informational editorial prose (non-commercial body paragraphs, factual typos, internal docs) remains flexible under normal editorial governance — except commercial CTAs, offer headlines, or sales inserts inside those pages, which stay strictly locked.
- **Supersedes Micro-Fix Shortcuts:** on covered commercial surfaces, small-edit or micro-fix shortcuts never authorize silent edits without Diane's explicit validation of the exact before/after wording.
- **Required Approval Preview Format (Mandatory Before/After Table):** never ask Diane to hunt through raw git diffs, line numbers, or scattered code blocks to review proposed marketing copy. Before editing, present a clean Markdown **Before / After comparison table** (explicitly mandated by Diane, never suppressed by generic anti-table brevity rules) in the active language:
  - columns: `Section / Location | Before | After | Rationale` (in French: `Section / emplacement | Avant | Après | Pourquoi / impact`);
  - one row per changed headline, subhead, hero block, CTA, pricing line, objection/FAQ item, or email element (subject, preview text, body block, CTA);
  - even for a single-word edit, show the full surrounding sentence or label in `Before` and `After` (highlighting changed words in **bold** in `After` when helpful) so the change is readable at a glance;
  - immediately after the table, ask for explicit approval via one integrated T3 Code prompt (never recopying options in chat).

## 2. First Screen (Hero) — Immediate Clarity

Within seconds on both desktop and mobile, the first screen must answer **4 immediate-clarity questions** in plain, jargon-free buyer language:

1. **Who is this for & what concrete problem/outcome?** Lead with `Outcomes > Features` using anonymized VoC vocabulary (`proof-testimonials-and-voc-doctrine.md`) so the intended buyer immediately recognizes themselves.
2. **How does it work simply & why is it different?** One crisp mechanism sentence clarifying the real approach without internal jargon.
3. **Immediate verifiable proof:** an unretouched product visual/preview, compact verified proof rail, or honest launch-stage product proof placed close to the promise.
4. **One unambiguous primary CTA** paired with concise, verified friction-reducer microcopy (e.g., honest trial or TTC clarity), plus an optional distinct **soft secondary path** for hesitant visitors (e.g., see how it works, preview, or read details) that never competes visually with the primary action.

Reject hero anti-patterns: abstract riddle slogans, competing primary buttons, AI buzzword filler (`editorial-anti-slop-contract.md`), unverified superlatives, or hiding the product behind decorative fluff.

## 3. Transforming FAQs Into Real Objection Handling

Replace generic encyclopedia FAQs with direct answers to the **6 core purchase-friction families**:

1. **Fit / context:** *"Is this actually built for someone in my situation?"*
2. **Value / price vs status quo:** *"Is it worth paying compared to staying as I am or using alternatives?"*
3. **Time / effort / migration:** *"How long does setup take, and what do I have to change?"*
4. **Risk / cancellation / refund commitment:** *"What happens if I change my mind or stop?"*
5. **Trust / privacy / security / data ownership:** *"Where does my data go, and do I keep control?"*
6. **Honest scope boundaries & limits:** *"What does it NOT do, and who is it not for?"*

Placement and voice rules:

- Place high-impact objection answers directly beside the decision point they block (mechanism, offer, pricing, or checkout), not dumped solely inside a bottom accordion.
- Phrase questions in first-person buyer VoC wording.
- Answer direct-answer-first with verified product truth and honest limits; never dodge real boundaries or invent guarantees. Flag any unverified promise as `needs proof` or `claim mismatch`.

## 4. Pricing Page Copywriting (Value Anchoring, Simple Choice & Friction Relief)

### Catalog & Billing Truth Prerequisite

Every price, currency, billing cadence, TTC display, quota, entitlement, trial, and guarantee must match `portfolio-commercial-catalog-contract.md` (`decided` or `implemented` states only; never turn `undecided` into free, unlimited, or included) and transparent TTC checkout posture (Stripe Managed Payments where applicable).

### Honest Value Anchoring

Anchor pricing against the verifiable **cost of status quo** (recurring lost hours, operational friction, fragmented tools) or tangible buyer value — never fake strikethrough prices, phantom anchors, or invented ROI multipliers.

### Simple Differentiation Without Choice Paralysis

Offer 1 clear plan (mono-product) or **2 to 3 tiers max** with unmistakable *"Best for [buyer situation]"* labels:

- Highlight at most one genuinely recommended tier with a clear, honest reason.
- Show 3–6 decision-relevant differentiators per tier rather than bloated 40-row feature matrices.
- Keep monthly/annual billing toggles transparent and TTC-clear.

### Under-Price Friction Relief

Directly beneath the pricing cards and CTA, neutralize final checkout anxieties:

- TTC pricing, billing cadence, and invoice/VAT clarity;
- verified cancellation, refund, or trial terms;
- payment security and exact post-click next step;
- what happens to user data upon cancellation.

## 5. Sensitive-Domain Strict Rule (Health, Mental Health, Addiction, Vulnerable Audiences)

For health, mental-health, psychology, addiction-recovery, or vulnerable-audience brands (including Claiire, NoCocaine, and any trust-sensitive domain):

- Keep hero, objection, and pricing copy calm, empathetic, and completely pressure-free.
- **Forbidden:** promotional urgency, countdowns, guilt/fear framing, FOMO badges, *"most popular"* social-pressure nudges, or anxiety-inducing comparisons.
- Explain free support, cancellation, privacy, and data boundaries plainly and reassuringly; preserve full agency, safe deferral, and immediate non-commercial help first on danger or emergency surfaces.
- The strict **single-word before/after explicit approval guardrail** remains fully active.

## 6. Forbidden Patterns And Claim Safety

Hard ban on:

- silent commercial copy rewrites (even a single word);
- fake strikethrough or inflated anchor prices;
- hidden fees or ambiguous TTC/billing terms;
- 4+ tier choice-paralysis bloat or misleading comparisons;
- dark-pattern pre-checked add-ons or obscured cancellation paths;
- invented guarantees, unverified proof, or evasive FAQ answers;
- promotional pressure on sensitive health or addiction audiences.

Whenever pricing terms, guarantees, or claims lack governed authority, mark them `needs proof` or `claim mismatch` and present safe options without guessing or silently altering live copy.

## Pressure Scenarios

- **`CPC-001` (1-word commercial tweak blocked):** During an audit or cleanup, an agent spots a weaker word inside a landing CTA or commercial headline. Do not edit silently; present the exact target surface, `Before`, `After`, and rationale in a Markdown Before/After comparison table (never raw git diffs) inside an explicit validation prompt to Diane and wait for approval.
- **`CPC-002` (Vague hero reframed):** A slogan-only hero hides who the product serves and what it does. Propose (for explicit approval) a rewrite answering all 4 immediate-clarity questions with VoC language, plain mechanism, immediate proof, one primary CTA, and a soft secondary path.
- **`CPC-003` (Generic FAQ turned into objection handling):** Replace generic bottom-of-page FAQs with direct-answer-first responses to the 6 purchase-friction families, phrased in first-person buyer VoC wording and placed beside the decision points they unblock.
- **`CPC-004` (Bloated 4-tier pricing simplified):** A pricing page lists 4+ confusing tiers with a fake strikethrough anchor and no checkout reassurance. Realign to catalog truth (`portfolio-commercial-catalog-contract.md`), simplify to 1–3 tiers max with *"Best for..."* cues, anchor honestly on status-quo cost, show transparent TTC terms, and add under-price friction relief.
- **`CPC-005` (Sensitive health/addiction offer page):** On Claiire or NoCocaine, remove any FOMO/urgency/social-pressure badges, preserve calm reassuring clarity on free support, privacy, and cancellation, and still obtain Diane's explicit before/after validation before modifying even one word of commercial copy.
