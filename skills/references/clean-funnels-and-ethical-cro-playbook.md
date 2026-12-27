---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: clean-funnels-and-ethical-cro-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/user-profiling-and-intake-contract.md
  - skills/references/landing-page-copywriting-framework.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/lifecycle-and-conversion-email-sequences-doctrine.md
  - skills/references/progressive-clarity-and-agency-contract.md
  - skills/202-sg-emailing/SKILL.md
  - shipglows_data/workflow/playbooks/stripe-payments-commerce-playbook.md
  - shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Blitz acquisition-ads-funnels 2026-12-27 : extractions drive-ecom-funnels-lot-01..08, Funnelytics (26 archives), Christian Martin, TraficMania, table des matières Jonathan Dane CRO Mastery + KlientBoost, Sam Ovens/Sabri Suby/Taki Moore/Marketing Mania (tunnel consultatif B2B), hors Copy Hackers - 10x Landing Pages (exclu), vérifications Stripe Managed Payments & droit FR/UE/CNIL 2026."
next_review: "2027-06-27"
next_step: "Ajouter un test de contrat couvrant EF-001 à EF-006 lors de l'intégration sur main."
---

# Clean Funnels, Consultative Qualification And Ethical CRO Playbook

Direct conditional leaf; it chains to no skill-local sibling references.

## Activation Gate, Scope Boundary & Mandatory Approval Lock

Load when designing, auditing, or diagnosing: funnel architecture, multi-step conversion flows, order bumps/upsells/downsells, Stripe Managed Payments checkout posture, consultative B2B/demo/webinar qualification, *Breadcrumb* forms, *Message Match*, leak diagnostics, A/B testing discipline, or anti-dark-pattern compliance.

Preserve clean boundaries:
- Hero clarity, objection FAQs, and pricing-card copy belong to `conversion-pages-and-copy-approval-doctrine.md`; section-role/repetition ledgers belong to `landing-page-copywriting-framework.md`; email sequences belong to `202-sg-emailing` / `lifecycle-and-conversion-email-sequences-doctrine.md`; anonymous intake widgets (`vf_*`) belong to `user-profiling-and-intake-contract.md`.
- **Non-negotiable reminder:** ANY edit to user-visible commercial or selling copy — **even a single word** — requires an **explicit validation prompt with Diane** showing exact `Before` / `After` wording first (`conversion-pages-and-copy-approval-doctrine.md`). Zero silent rewrites.

## 1. Traffic Temperature × 5 Clean Funnel Archetypes

Match the **first step height** to visitor temperature (*Ice Cubes → Lava*) × price/risk × complexity × sensitivity. Start with **1 simple funnel** aligned to the primary channel (`offer-and-gtm-growth-doctrine.md`) and validate live before adding branches.

- **Cold (*Ice Cube* — SEO info, social discovery, press, cold outreach):** low trust → zero card/call ask on click 1. Offer a free tool, diagnostic, useful asset, or opt-in newsletter.
- **Warm (*Water/Steam* — BOFU comparisons, subscribers, free-tool users, creator referrals):** free trial/freemium, interactive demo, real live webinar, or clear direct offer.
- **Hot (*Lava* — brand/high-intent search, activated users at `first_success`, existing customers, consented retargeting):** Direct-to-Offer → pricing → Stripe Managed Payments TTC.

| Archetype | When to use | Clean step sequence | Anti-pattern to block |
| --- | --- | --- | --- |
| **a) Tool / Diagnostic-Led PLG** | **ShipGlows default** for cold/warm SEO/AEO, SaaS, consumer apps, personalization | Acquisition → Free tool / 1–3q quiz with *Live Preview* (`@shipglows/quiz`, `ProfileIntakeCard`, skippable) → **immediate value without forced email wall** → anonymous `vf_*` handoff → account/trial → `first_success` → Stripe Managed Payments TTC | Locking a quiz result behind forced email after 10 questions; passing PII/free text in URLs |
| **b) Lead Magnet → Nurture → Offer** | Cold traffic, long reflection cycle (courses, media, B2B education, pre-launch) | Content/tool → minimalist opt-in (**unchecked** marketing box + versioned notice) → double opt-in (`@shipglows/astro-email`, Turnstile fail-closed) → ***Thank You Page Pivot*** (delivery + 1 soft next step) → 3–5 value emails (`202-sg-emailing`) with stop-on-buy → Core Offer | Pre-checked opt-in; emailing unconsented step-1 abandoners (`L.34-5 CPCE`); 20-email guilt drips |
| **c) Direct-to-Offer / Self-Serve SaaS** | Hot/BOFU traffic; self-serve price ≤ ~€150–250 one-time or ≤ ~€50–100/mo | High-intent source → dedicated offer/landing (*Message Match*) → free trial/freemium OR direct checkout → onboarding `A0→A5` (`008-sg-customer`) → Stripe Managed Payments TTC → server webhook → entitlement → welcome/support | Sending paid cold clicks to generic homepage; inserting artificial lead magnets before hot buyers |
| **d) Low-Ticket / Tripwire (selective)** | Autonomous €9–79 TTC kit/pack solving 1 concrete block in < 1 h & feeding Core Offer | Offer page → Stripe TTC (+ max 1 unchecked `optional_item`) → **immediate full delivery** → `first_success` → calm upgrade invitation (in-app / thank-you / analogous-customer email) | *Free+Shipping* hiding a subscription; *"dead zone"* €297–497; negative front-end relying on 4 OTOs |
| **e) Consultative / Demo / Live Webinar B2B** | B2B, services, team plans, high-ticket (≥ €500–1,500 TTC) needing diagnosis | **Webinar:** opt-in → 10–20 **real live** runs before automation → useful method + demo → clear offer → honest replay labeled *recorded*. **Consultative:** case/method page → *Breadcrumb* pre-filter (4–6 factual questions, 3–4d booking window) → **10–15 min Triage** (*Escape Hatch* + 6 diagnostic questions) → **30–45 min Discovery** (> 65 % prospect talk, doctor posture) → **ROI Proposal** (2–3 real options walked through live before PDF, normal reflection time) → Stripe Checkout / compliant invoice (`L.441-9/10`) → **J0–J2 anti-remorse onboarding** | Fake "live" JIT/2KA webinars with scripted chat; withholding price until call end; high-pressure silence / same-day discount; **card number over phone (PCI-DSS breach)**; unconsented call recording |

## 2. Ethical Order Bumps, Upsells & Downsells × Stripe Managed Payments

### 6 Non-Negotiable Rules
1. **Next-problem test:** an add-on must solve the *next* real problem after the core purchase — never strip core value to resell it.
2. **Zero pre-checked boxes (`art. L.121-17` C. conso):** unchecked by default, exact TTC price visible.
3. **Zero hidden recurring / subscription trap:** cadence, TTC amount, and 1-click cancellation shown *before* Checkout.
4. **Neutral decline (zero confirmshaming):** equal visual weight (*"No thanks, continue without this option"*). Never *"No thanks, I prefer staying stuck"*.
5. **Max-1 cap & zero hostage delivery:** at most **1** pre-checkout `optional_item` **OR** **1** calm non-blocking post-purchase offer (preferred: upgrade *after* `first_success`). Never chain 2–4 OTOs or downsells blocking access.
6. **Zero false exclusivity:** never claim *"one-time only, never available again"* if sold elsewhere (`L.121-4`).

### Stripe Managed Payments Invariants (Hard Architecture Rules)
- Enforce `managed_payments: { enabled: true }` and `tax_behavior: inclusive` (TTC) on every Checkout Session (one-time & recurring). **`custom_text` and `customer_update[address/name]` are disallowed.**
- **Pre-Checkout Disclosure Rule:** show 100 % of commercial terms *on the page before redirect* (exact TTC total, inclusions, delivery, 14-day withdrawal or unchecked digital waiver `L.221-28 13°`, legal warranty notice `décret 2022-946`, 1-click cancel path).
- **Clean bump & no DIY 1-click OTO:** use Stripe's native `optional_items` (unchecked, `inclusive`) or transparent monthly→annual switcher. Do **not** build ClickFunnels-style post-charge 1-click OTOs (incompatible with hosted Managed Payments & fragile under EU **DSP2 / SCA 3DS2**).
- **3-Click Cancellation Compliance (`art. L.215-1-1`):** direct, permanent button to **Stripe Customer Portal** inside account/billing settings (also required because Managed Payments prohibits updating `default_payment_method` server-side).
- **Server-truth rule:** `/success` is UX only — grant entitlements strictly from verified signed webhooks (Convex); revoke only the refunded/disputed purchase; treat partial refunds neutrally; session expiry (`31 min`) returns cleanly without false error alarms.

## 3. Analytical CRO, *Breadcrumb*, *Message Match* & Statistical Rigor

### 3.1 *Breadcrumb Technique* (Progressive Micro-Steps)
Split intimidating forms into **2–3 progressive steps**: **Step 1** (low-threat goal/context choices → *Live Preview* or orientation, anonymous `vf_*` IDs, skippable) → **Step 2** (optional qualifier only if it adapts output) → **Final Step** (email/contact/signup after value is visible, marketing opt-in separate & unchecked). **Do NOT use** on simple newsletter signups (1 email field + consent wins) or hot self-serve checkouts (≤ 7–8 fields + mobile wallets).

### 3.2 Four *Message Match / Scent* Seams
1. **Source → Landing:** identical problem, VoC phrasing, visual/offer, and **tone continuity** (calm blog → aggressive sales page destroys trust instantly).
2. **Landing → Checkout:** CTA verb matches next screen; TTC price and terms match Stripe Checkout to the cent.
3. **Checkout → Confirmation / Onboarding:** state real fulfillment status honestly; immediately guide to `first_success`.
4. **Clean Attribution:** `data-sg-checkout` (`sg_site`, `sg_page`, `sg_src` exempt CNIL; `sg_ref`/UTMs strictly gated behind consent `sg_c=1`), propagated server-side without visitor PII.

### 3.3 7-Step Funnel Leak Diagnostic

| Step | Signal | Primary failure causes | Owner route |
| --- | --- | --- | --- |
| 1. Acquisition → Click | Qualified CTR | Channel mismatch, vague hook | `009-sg-marketing gtm` / `406-sg-seo` |
| 2. Click → Engagement | Early bounce, scroll, CTA click | Broken *Message Match*, slow mobile LCP, unclear hero, intrusive pop-up | `009-sg-marketing copywriting` / `006-sg-design` |
| 3. Engagement → Opt-in/Signup | Opt-in rate, `intake:*` drop-off | Ask too hot for cold traffic, long form, broken Turnstile/CSP | `009-sg-marketing gtm` / `202-sg-emailing` |
| 4. Signup → `first_success` | `A0→A2→A4/A5` by `profileIntakes` | Onboarding disconnected from intake, setup friction, over-promise | `008-sg-customer` / `001-sg-build` |
| 5. Intent → Checkout Initiated | Pricing CTA → Stripe session | > 3 tiers, unclear TTC, unanswered risk/data/cancel objection | `009-sg-marketing copywriting` *(Diane approval)* |
| 6. Checkout → Paid (server) | Session → verified `paid` vs expired | Surprise fees/terms, forced account, missing wallets, webhook bug | `001-sg-build` / Stripe playbook |
| 7. Paid → Retention / Refund | Refunds, disputes, J30 churn | Over-promised outcome, dark pattern, poor post-buy onboarding | `008-sg-customer` (**STOP scaling traffic immediately**) |

### 3.4 Statistical A/B Testing Discipline (No Noise on Small Traffic)
- **Classic A/B split test floor:** require **≥ 300–500 conversions per variant** across **≥ 2 full weekly cycles** (80 % power, 95 % confidence, zero daily *peeking*).
- **Low/medium traffic protocol (ShipGlows default):** **forbid fake A/B tests**. Run **qualitative, high-leverage iterations** (5 VoC interviews, support/feedback triage, 5-second comprehension test, real mobile walkthrough, `profileIntakes`), prioritize big levers first (`Offer → Step Height → Hero/Proof → Form/Checkout Friction → Copy → Micro-UI`), enforce **WIP-3** with **1 `changed_variable`**, explicit KPI (`missing data ≠ 0`), and `Kill / Improve / Keep` reviews (ContentGlows MCP or `gtm.md` fallback).

## 4. Strict Sensitive-Domain Funnel Shield (Claiire, NoCocaine)

- **Hard ban on funnel mechanics:** ZERO emotional tripwires, ZERO order bumps/upsells/downsells, ZERO exit-intent pop-ups, ZERO spin-wheels, ZERO countdowns, ZERO *"X people viewing / most popular"* badges, ZERO guilt-driven cart/abandon emails, ZERO forced email/quiz gates before emergency help.
- **Mandatory positive architecture:** non-commercial emergency resources **always first** on crisis surfaces; permanent soft exit (*"Not now"*, *"Continue free"*, *"Skip"* at equal visual weight); calm **Tool/Diagnostic-Led (skippable)** or **Free access → voluntary upgrade** path; upfront TTC + privacy clarity + 1-click **Stripe Customer Portal** cancellation.

## 5. Anti-Dark-Pattern & FR / EU Legal Filter (2026)

| Forbidden pattern | Legal ref. FR / EU (2026) | Clean ShipGlows replacement |
| --- | --- | --- |
| Resetting evergreen timers, fake extensions, fake `FWD:`, fake stock | **`L.121-2` to `L.121-4`**, DGCCRF 6 Nov 2026, **DSA Art. 25**, *DFA prop. 11 Nov 2026* | Real kept window (4 facts) or evergreen status-quo value (`authentic-urgency-doctrine.md`) |
| Pre-checked add-ons / opt-ins | **`L.121-17`**, RGPD / CNIL | Unchecked by default, explicit active consent |
| Confirmshaming / asymmetric reject | **DSA Art. 25**, CNIL symmetry, *DFA prop.* | Neutral decline button of equal clarity |
| *Free+Shipping* / hidden recurring / *Roach Motel* cancel | **`L.121-2/4`**, **`L.221-5/18`**, **`L.215-1-1`** (3-click cancel) | All-in TTC upfront; direct **Stripe Customer Portal** 1-click exit |
| Looping exit-intent / intrusive mobile interstitials | Google mobile UX + **DSA Art. 25** | Contextual non-blocking CTA |
| Fake *sales pop*, copied reviews, *review gating* | **`L.111-7-2`**, **`D.111-16..18`**, **`L.121-4 27°–28°`** (DGCCRF *Polygraphe*) | Real consented proofs & launch substitutes (`proof-testimonials-and-voc-doctrine.md`) |
| Fake strikethrough / « Soldes privées » out-of-season | **Omnibus `L.112-1-1`** + CJUE 26 Sept 2024; **`L.310-3`** (€15k/75k) | Status-quo anchor; say *"ventes privées"* |
| Multi-OTO chains / rigged 100 % wheels / opaque virtual coins | **`L.121-20`**, CPC EU 21 Mar 2025 (prices in €) | Instant unblocked delivery; € TTC prices; honest odds if lawful promo game |
| Unconsented step-1 abandon emails / email open pixels | **`L.34-5 CPCE`** (CNIL 10 Jun 2026) & **CNIL delib. `2026-042`** (14 Jul 2026, B2C+B2B) | Separate opt-in + double opt-in; click/conversion measurement under consent |
| Premium-rate SAV, legal warranty sold as bonus, DIY eco-labels, minor ad targeting | **`L.121-16`**, **`L.121-4 10°` / Dec. `2022-946`**, **ECGT `2024/825`**, **DSA Art. 28(2)** | Standard SAV, `L.612-1` mediator (drop closed ODR link), 3rd-party labels |

*(Note: Digital Fairness Act `IP/26/2407` of 11 Nov 2026 is a legislative proposal, not yet in force — tracked proactively as ShipGlows baseline.)*

## 6. Audit Grid, 20-Point QA Checklist, Before/After & Pressure Scenarios

### 8-Axis Funnel Audit Grid (`A / B / C / D` for `009-sg-marketing gtm <funnel>`)
1. Offer × Archetype × Temperature fit · 2. *Message Match / Scent* & tone continuity · 3. Multi-step & mobile UX (76 % FR buyers mobile) · 4. Ethical add-ons & Stripe Managed Payments invariants · 5. Activation (`first_success`) bridge · 6. Measurement, attribution & statistical rigor · 7. FR/UE 2026 legal & zero dark patterns · 8. Sensitive-domain shield (if applicable). **Rule:** any critical legal breach, dark pattern, unproven checkout, or health-shield failure **caps the global grade** (never averaged away).

### 20-Point "Break Your Own Funnel" QA Checklist
**UX & Tech:** 1. Test `http/https`, `www`/root, `404`. 2. `noindex` on `/success` & `/merci`. 3. Zero dead buttons/loop redirects. 4. Mobile 360–390px: zero cloned forms/checkouts or overflow. 5. Invalid fields, declined card, session expiry (`31 min`), double-click idempotency.
**Stripe Managed Payments:** 6. `managed_payments: { enabled: true }`. 7. `tax_behavior: inclusive` (TTC identical before & in Checkout). 8. Zero `custom_text`. 9. Access granted strictly via signed webhook (never `/success`). 10. Full refund revokes target purchase only; partial keeps access; dispute holds; duplicate replay idempotent. 11. 1-click **Stripe Customer Portal** cancel works. 12. Zero pre-checked paid boxes.
**Email Handoff (`202-sg-emailing`):** 13. Unchecked marketing opt-in + double opt-in (`shipglows-email-audit --live`). 14. **Buyers added to customer flow AND immediately removed from prospect/non-buyer follow-ups.** 15. Zero unconsented step-1 abandon emails; zero non-consented open pixels (`2026-042`). 16. Purchase email matches product login identity.
**Analytics & Legal:** 17. `shipglows-analytics-audit` clean (`data-sg-checkout`, UTMs under `sg_c=1`). 18. Clean-slate journey verified to `first_success` + `commerceRevenueFacts` PII-free. 19. Pre-checkout page shows TTC, inclusions, `L.221-18`/waiver, `dec. 2022-946`, LCEN, `L.612-1` mediator (no ODR). 20. Dated real window auto-transitions at expiry time/timezone.

### 3 Compact Before / After Examples
- **PLG SaaS:** *Before:* rigged `-20 %` wheel → "€1 trial" silent jump to €49 HT → 3 OTOs (*"I prefer staying slow"*) → email-only cancel. → *After:* free micro-tool → skippable 2-choice `ProfileIntakeCard` → no-card trial → `first_success` < 5m → 2–3 TTC tiers + terms pre-Checkout → Stripe Managed Payments + 1-click Customer Portal.
- **Digital Kit / Course:** *Before:* *free+shipping* unconsented step-1 email → €2,997 fake stack → pre-checked bump → 3 OTOs + `FWD:` fakes. → *After:* free diagnostic → double opt-in + *Thank You Pivot* → 4 value emails (stop-on-buy) → tone-matched page → TTC + max 1 unchecked `optional_item` → instant unblocked delivery.
- **Health / Addiction (Claiire / NoCocaine):** *Before:* anxiety quiz behind email gate → −50 % 10m timer → pre-checked relapse bump → guilt emails. → *After:* emergency help first → calm method preview → skippable orientation → free entry → calm TTC offer, zero bumps/upsells/pop-ups, 1-click Customer Portal.

### Pressure Scenarios (`EF-*`)
- **`EF-001` (Pre-checked order bump + confirmshaming):** Block (`L.121-17` + DSA Art. 25); switch to unchecked `optional_item` (max 1) with neutral decline.
- **`EF-002` (DIY 1-click OTO + `custom_text` on Managed Payments):** Block; move terms pre-Checkout, remove `custom_text`, deliver core purchase first and offer optional upgrade post-`first_success` via new Checkout / Customer Portal.
- **`EF-003` (A/B test proposed on 40 monthly conversions):** Reject split-test noise; switch to qualitative CRO + WIP-3 single-variable sequence.
- **`EF-004` (Fake live JIT webinar + card over phone):** Block (`L.121-2/4` + PCI-DSS); require true live/labeled replay and Stripe Checkout link.
- **`EF-005` (Sensitive brand exit-intent + tripwire bump):** Block immediately; enforce full §4 Shield with emergency help first and soft exit.
- **`EF-006` (Unconsented step-1 abandon drip / missing buyer suppression):** Block (`L.34-5 CPCE` + CNIL `2026-042`); require separate opt-in and verify buyer suppression before opening traffic.
