---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: lifecycle-and-conversion-email-sequences-doctrine
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/202-sg-emailing/references/accessible-email-writing-playbook.md
  - skills/references/email-sequence-storage.md
  - skills/references/email-work-routing.md
  - skills/009-sg-marketing/references/copywriting-audit-playbook.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/008-sg-customer/references/onboarding-playbook.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/references/identity-consent-access-contract.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - tools/test_lifecycle_and_conversion_email_sequences_doctrine_contract.py
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-12-27 (Lot 3): adopt editorial doctrine for opt-in lifecycle and conversion email sequences (welcome, trial/onboarding, rich 3–4 email gentle follow-up and reactivation with clean Automatic Sunset outside sensitive domains, and strict zero-pressure protection with lock-screen discretion on health/mental-health/addiction brands)."
next_review: "2027-06-27"
next_step: "python -m unittest tools.test_lifecycle_and_conversion_email_sequences_doctrine_contract"
---

# Lifecycle And Conversion Email Sequences Doctrine

Direct conditional leaf; it chains to no skill-local sibling references.

## Purpose And Scope Boundary

Provide a positive, trust-preserving editorial doctrine for opt-in email sequences that guide readers toward meaningful action through clarity, usefulness, and verified proof—never guilt, tricks, or spam pressure.

Preserve clear ownership with neighboring shared contracts:

- `identity-consent-access-contract.md` owns consent state, double opt-in, purpose separation, suppression, and delivery boundaries.
- `accessible-email-writing-playbook.md` owns message-level accessibility (subjects, headings, descriptive links, alt text, non-visual reading order).
- `email-sequence-storage.md` owns repository persistence, naming, and frontmatter for durable sequences.
- `email-work-routing.md` owns cross-layer routing across writing, templates, deliverability, and provider operations.
- `authentic-urgency-doctrine.md` owns the three legitimate urgency levers and real offer-window verification.
- `proof-testimonials-and-voc-doctrine.md` owns proof strength hierarchy, launch-stage substitutes, testimonial consent, and anonymized VoC phrasing.
- `conversion-pages-and-copy-approval-doctrine.md` owns pricing-page alignment and Diane's non-negotiable commercial copy approval guardrail.
- `controversial-and-underground-topics-doctrine.md` confirms these guardrails govern *our own* email practices and offers, never restricting editorial coverage, analysis, or debunking of manipulative email or funnel tactics.

## Activation Gate

Load this doctrine when designing, drafting, sequencing, or auditing opt-in email flows:

- welcome sequences after confirmed signup;
- trial or onboarding activation sequences;
- gentle follow-up sequences for unconverted interest, offers, or trials;
- reactivation and sunset sequences for inactive opt-in subscribers.

Do not load it for pure transactional/security notifications, DNS/DMARC audits, or manual 1-to-1 founder/PR outreach owned by `009-sg-marketing gtm`.

## 1. Sequence Architecture & Non-Negotiable Foundations

- Declare all six explicit sequence fields aligned with `email-sequence-storage.md`: `trigger`, `audience`, `objective`, `cadence`, `CTA`, and `stop rule`.
- **One goal, one primary CTA per email:** keep every email readable in source order with images disabled and use descriptive links (`accessible-email-writing-playbook.md`).
- **Honest subjects & preview text:** state the specific value clearly with complementary preview text; zero fake `Re:`/`Fwd:`, zero clickbait, and zero decorative emoji spam that disrupts screen readers.
- **Strict consent & transactional separation:** send lifecycle/conversion marketing sequences only with verified explicit opt-in consent (`identity-consent-access-contract.md`). Never disguise promotional content as transactional email. Keep a clear one-click unsubscribe and preference link visible.
- **Clean stop & suppression rules:** stop immediately on conversion, unsubscribe, reply requesting opt-out, complaint, hard bounce, or sequence completion.
- **Mandatory Commercial Copy Approval Lock:** per `conversion-pages-and-copy-approval-doctrine.md`, ANY edit — even changing a `single word` — to user-visible commercial/conversion email copy (subjects, preview text, body, CTAs, pricing mentions) requires an explicit validation prompt to Diane showing a Before/After comparison table first (never raw diffs) (**Zero silent rewrites**).

## 2. Four Core Lifecycle & Conversion Sequence Blueprints

### Welcome Sequence (Opt-In — 3–4 Emails)

1. **Immediate delivery & clear frame:** deliver exactly what was promised immediately, set honest cadence expectations, and avoid hard selling on email 1.
2. **Problem mirror & actionable quick win:** reflect the buyer's real situation using anonymized VoC vocabulary and share one immediately usable insight or step.
3. **Mechanism & proof:** explain plainly how the product works with direct product proof or honest launch-stage replacement proof (`proof-testimonials-and-voc-doctrine.md`).
4. **Low-friction next step:** offer one clear, proportional action aligned with reader readiness (try, preview, explore, or reply with a question).

### Trial / Onboarding Activation Sequence (4–5 Usage-Oriented Emails)

1. **First win (`first success`):** guide the user to one concrete, fast outcome rather than a feature dump.
2. **Primary friction removal:** address the most common initial setup blocker with a direct remedy and safe recovery path.
3. **Contextual proof:** share a verified example or workflow outcome relevant to the user's declared profile when available (no PII or fabricated claims).
4. **Decision clarity & objection handling:** answer key purchase friction (value vs status quo, migration/effort, cancellation, privacy) with transparent TTC pricing faithful to `portfolio-commercial-catalog-contract.md`.
5. **Honest trial-end transition:** state exact end date and timezone, what changes afterward, and what valid option remains—using only verified urgency (`authentic-urgency-doctrine.md`).

### Rich Gentle Follow-Up Sequence (Unconverted Interest, Offer, or Trial — 3–4 emails outside sensitive domains)

For **non-sensitive brands**, use a spaced **3–4 emails** arc where every message brings a **distinct angle** with zero repetition and zero guilt:

1. **Practical check-in & blocker question:** help the reader spot what prevented moving forward without pressure.
2. **Concrete proof / lived outcome:** show direct product proof, an honest launch-stage pilot/demo, or a consented peer story (`proof-testimonials-and-voc-doctrine.md`).
3. **Core objection & honest reassurance:** resolve the top friction directly (cost of status quo, effort, data control, cancellation, or fit/non-fit boundaries).
4. **Honest open door & clean stop:** recap the verified offer or real kept window (exact date/timezone if one exists) or offer a calmer alternative, then exit cleanly.

### Rich Reactivation & Sunset Sequence (Inactive Opt-In Subscribers — 3–4 emails outside sensitive domains before Automatic Sunset)

For **non-sensitive brands**, run a spaced **3–4 emails** re-engagement arc with genuine value before retiring inactive opt-in addresses to protect deliverability and trust:

1. **Standalone fresh value:** deliver a genuinely useful update, resource, or insight (never empty *"We miss you!"* filler).
2. **Updated proof or product improvement:** share a concrete shipped improvement or verified proof addressing a known friction.
3. **Interest & cadence check:** invite the reader to confirm what they want to receive or adjust frequency.
4. **Clear stay-or-leave choice + Automatic Sunset:** present a plain *"Stay subscribed"* link alongside one-click unsubscribe; if no engagement occurs after the grace window, trigger **Automatic Sunset** (pause/remove from marketing sends automatically).

## 3. Authentic Urgency, Proof & VoC Inside Sequences

- Apply `authentic-urgency-doctrine.md`: use only intrinsic cost of status quo, situational buyer triggers, or verified, kept offer windows (exact boundary + timezone, reason, post-expiry change, remaining option).
- Apply `proof-testimonials-and-voc-doctrine.md`: use verified proof proximity, launch-stage substitutes when reviews are absent, explicit testimonial consent, and PII-free VoC wording separated from factual product claims.
- Mark any unverified claim, price, deadline, or proof `needs proof` or `claim mismatch`; never strengthen a promise for open or click rates.

## 4. Sensitive-Domain Strict Rule (Health, Mental Health, Addiction, Vulnerable Audiences)

For health, mental-health, psychology, addiction-recovery, or vulnerable-audience brands (including Claiire, NoCocaine, and any trust-sensitive domain):

- **Forbidden:** multi-step commercial follow-up or reactivation arcs (never use the 3–4 email promotional arcs above), promotional urgency, countdowns, expiring discounts, guilt, shame, FOMO, or anxiety-inducing hooks.
- **Lock-screen discretion:** keep sender phrasing, subjects, and preview text discreet on a device `lock screen` so they never expose a sensitive medical, mental-health, or addiction topic to onlookers.
- **Permitted:** calm, supportive opt-in welcome and trial guidance centered on user agency, factual administrative/trial end dates with remaining safe options (never framed as sales hooks), and for inactive opt-in subscribers **at most one** sober preference/unsubscribe check before stopping cleanly.

## 5. Forbidden Patterns And Claim Safety

Hard ban on:

- sending lifecycle or promotional sequences without explicit opt-in consent;
- disguising marketing messages as transactional/service email;
- fake `Re:`/`Fwd:` prefixes or misleading subjects;
- resetting countdowns or repeated *"last chance"* extensions;
- guilt-tripping breakup lines (*"Should I close your file?"*, *"On dirait que vous abandonnez..."*);
- endless re-engagement blasts without an Automatic Sunset;
- silent edits (even one word) to commercial email copy without Diane's explicit validation prompt with a Before/After table;
- promotional pressure or indiscreet lock-screen phrasing on sensitive health or addiction brands.

## Pressure Scenarios

- **`LCE-001` (Consent vs transactional boundary on trial):** Separate strictly operational account/receipt mail from opt-in onboarding/conversion sequences; require verified explicit consent for marketing sequences and preserve one-click opt-out (`identity-consent-access-contract.md`).
- **`LCE-002` (Rich gentle follow-up — non-sensitive brand):** Design 3–4 emails with distinct angles (blocker check, proof/demo, main objection, honest open door + clean stop), zero guilt, zero fake urgency, and immediate stop on conversion or unsubscribe.
- **`LCE-003` (Rich reactivation + Automatic Sunset — non-sensitive brand):** Deliver 3–4 emails combining fresh standalone value, shipped improvements/proof, preference check, and a clear stay-or-leave choice followed by Automatic Sunset if no engagement occurs.
- **`LCE-004` (Sensitive health/addiction brand such as Claiire or NoCocaine):** Block the 3–4 email commercial arcs, promotional urgency, and guilt; enforce discreet `lock screen` subjects, calm supportive agency, factual trial dates only, and at most one sober preference/unsubscribe check before clean stop.
- **`LCE-005` (1-word commercial email tweak blocked):** Changing even a `single word` in a commercial email subject, preview, body, or CTA halts for Diane's explicit validation prompt with a Before/After comparison table first (**Zero silent rewrites**).
