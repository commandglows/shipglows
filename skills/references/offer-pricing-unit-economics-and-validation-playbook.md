---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: offer-pricing-unit-economics-and-validation-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/market-study-playbook.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/portfolio-commercial-catalog-contract.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/direct-acquisition-communities-and-paid-playbook.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - shipglows_data/workflow/playbooks/stripe-payments-commerce-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Blitz acquisition-ads-funnels 2026-12-27 : synthèse des formations Pricing Expert (32 techniques), Blue Ocean Strategy, $100 Startup, The Lean Startup, Thinking in Systems, E-Myth, Unscripted (DeMarco), Sam Ovens UPlevel/Consulting Accelerator, Marketing Mania, Sabri Suby, Taki Moore (Unpack IP / SAGE), vérifications Stripe Managed Payments FR 2026, ICONIQ/Bessemer/Paddle/ChartMogul et Code de la consommation FR/UE."
next_review: "2027-06-27"
next_step: "Ajouter un test de contrat couvrant OPU-001 à OPU-006 lors de l'intégration sur main."
---

# Offer, Pricing, Unit Economics And Pre-Build Validation Playbook

Direct conditional leaf; it chains to no skill-local sibling references.

## Activation Gate, Scope Boundary & Mandatory Approval Lock

Load when designing, structuring, stress-testing, or auditing: offer engineering, pre-build validation (*Sell Before Build* / MVC / founding pilot), market sophistication, HVCO/SAGE magnets, pricing architecture (SaaS, digital, AI hybrid, bundles), WTP testing, FR/UE pricing compliance, or acquisition unit economics (margins, LTV:CAC, Payback, Paid viability).

Preserve clean ownership boundaries:
- `portfolio-commercial-catalog-contract.md` owns authoritative commercial states (`decided`, `implemented`, `undecided`). Never invent a price or turn `undecided` into free/unlimited.
- `conversion-pages-and-copy-approval-doctrine.md` owns pricing-page copy/layout (1–3 cards, hero, FAQ). **Non-negotiable reminder:** ANY edit to user-visible commercial or selling copy — **even a single word** — requires an **explicit validation prompt with Diane** showing exact `Before` / `After` wording first (zero silent rewrites).
- `authentic-urgency-doctrine.md` owns timing/scarcity levers; `proof-testimonials-and-voc-doctrine.md` owns proof hierarchy, consent, and VoC phrasing.

## 1. Offer Engineering & Economic Divergence

Go beyond the 7 baseline Offer components in `offer-and-gtm-growth-doctrine.md` before pricing or building:

### 1.1 ERAC Grid (Blue Ocean) × Value Skew & CENTS Filter

Avoid pure price wars: isolating price turns the product into a commodity. Map the offer against status quo and 2–4 alternatives:
- **Eliminate** costly industry norms buyers do not value (long demos, opaque contracts, bloat).
- **Reduce** friction and over-engineered features (*Removement*: addition by subtraction — e.g. zero intrusive tracking, no card upfront).
- **Raise** 2–3 attributes above market norms (TTV speed, TTC transparency, privacy, workflow clarity).
- **Create** 1–2 missing attributes unlocking non-customers (people disgusted by complex or manipulative competitors).

Run the **sequencing rule**: `1. Verified exceptional utility` → `2. Accessible strategic price` → `3. Target cost (incl. AI + Stripe MoR + VAT) yielding healthy margin` → `4. Adoption hurdles removed`. Stress-test with **CENTS** (*Unscripted*): **C**ontrol (no single-platform/mono-API dependency), **E**ntry (defensible workflow, not a trivial prompt wrapper — *AI-compounding*), **N**eed (observed friction, not assumptions), **T**ime & **S**cale (margin does not collapse as volume rises).

### 1.2 Honest Value Equation (Crush the Denominator)

`Perceived Value = (Concrete Outcome × Perceived Likelihood) / (Time-to-First-Value × Effort & Friction)`

Manipulative marketers inflate the numerator (fake ROI guarantees, illegal under `L.121-2`). ShipGlows engineers value by lifting **verified likelihood** (direct product proof, clear mechanism, ICP cases) and **crushing the denominator** (TTV under 5–15 min via templates/guided setup; reduced choice fatigue — 1 clear offer outperforms 9 confusing variants).

### 1.3 Verifiable Mechanism (*Unpack IP*), Problem-Solving Bonuses & Risk Reversal

- **Verifiable Mechanism (3–5 milestones, max 7):** map the real repeatable workflow into plain-language steps → observable outcome → concrete deliverable per step (never invent pseudo-scientific labels).
- **Problem-Solving Bonuses:** each bonus must remove **one real obstacle** blocking customer success (starter kit, migration guide, calculator). Removal test: if dropping it does not raise failure risk or TTV, cut it. **Never attach fake standalone euro prices** (`"Worth €497"`) to unpriced bonuses or public-domain PDFs.
- **Graduated Risk Reversal** (requires explicit operator approval & catalog entry): (1) transparent free trial without card / Reverse Trial → (2) legal 14-day or approved 30-day unconditional refund → (3) conditional usage guarantee tied to objective steps (B2B/coaching) → (4) bounded founding pilot (3–5 ICP).
- **Sensitive-domain rule (Claiire, NoCocaine):** **ZERO** clinical, therapeutic, or sobriety guarantees and **ZERO** guilt-based conditional guarantees. Only calm transparent free access/trial, straightforward cancellation, and statutory withdrawal rights.

## 2. Pre-Build Validation (*Sell Before Build* / MVC) & Market Sophistication

Never invest months of build before real buyers commit. Execute in strict order:

1. **Problem Discovery (10–20 past-fact interviews):** ask about *recent actual events* (*"What happened last time? How many hours/euros did it cost? What did you already pay to fix it?"*) — never hypothetical intent (*"Would you buy if...?"*).
2. **Message Hypothesis & Niche Specialization:** test 20–30 concise offer pitches with real ICPs, logging exact reactions and VoC. Favor **craft × industry specialization** and clarify the model: **standardized productized offer** vs **custom high-ticket** (never mix discount and premium inside one confusing grid).
3. **MVO / Niche Scoring Gate (`/50`, evidence-based, 1–10 per axis):** (1) ICP specificity & reachability, (2) urgency & budgeted pain, (3) solvency & Day-1 cash viability, (4) verifiable mechanism & AI-compounding, (5) V1 delivery speed (≤ 2–4 weeks). `< 30`: pivot/NO-GO · `30–39`: conditional (more discovery) · `≥ 40`: proceed to pre-sale/pilot.
4. **Founding Pilot / Pre-Sale (3–5 ICPs — *Hard Proof*):** separate **Soft Proof** (waitlists, polls — ~2/3 drop-off vs paid) from **Hard Proof** (actual payment, deposit, written B2B LOI, or tightly contracted feedback pilot). Disclose beta/founding status, real delivery date, CGV, and **14-day withdrawal right** (B2C + B2B off-premises ≤ 5 employees outside core business, `art. L.221-3`). Deliver incrementally (*flex scope, never time*); confirm **3 gravitons** (cohort retention/repurchase, spontaneous praise, organic referral) before scaling paid ads.

### Market Sophistication (Schwartz 1–5) × Offer Temperature

| Level | Market reality (2026) | Messaging lever required |
| --- | --- | --- |
| **1–2** | New category / early competition | Direct clear promise, or verified quantified improvement |
| **3** | Skeptical buyers burned by promises | **Lead with verifiable unique mechanism** (*how* it works differently) |
| **4** | Mechanisms saturated (most AI/SaaS 2026) | Proven mechanism + vertical fit + friction/compliance/data moat |
| **5** | Hyper-mature commodity | Identity, editorial trust, calm experience & community |

Match offer temperature: **Cold** → **Green Offer** (SAGE HVCO / free tool) · **Warm** → **Yellow Offer** (diagnostic, transparent demo, mechanical case study) · **Hot** → **Red Offer** (core offer, trial, pilot, qualification).

### Filtering HVCO / SAGE Magnet Brief (2026)

Every lead-gen free tool or asset must pass **SAGE**: **S**hort (5–15 min), **A**ctionable (immediate tangible output), **G**oal-oriented (solves the step *before* the paid offer), **E**asy (low cognitive friction). For B2B/productized services, prefer **high-signal conversion assets** (~50 % ICP problems / 20 % mechanism / 20 % concrete cases / 10 % posture) over daily generic volume.

## 3. Pricing Architecture (SaaS, Digital, AI & Bundles)

### 3.1 Value Metric & AI Variable-Cost Guardrail

| Value Metric | Best fit | 2026 Risk | ShipGlows Posture |
| --- | --- | --- | --- |
| **Hybrid (Base + AI Credits)** | SaaS + AI / agents | Obscure raw token units | **Default for AI products** (translate credits into readable actions) |
| **Per project / site / workspace** | SEO, editorial, multi-brand tools | Unbounded heavy jobs | Strong fit for creators/agencies |
| **Flat-rate** | Simple B2C / habit apps (low var. cost) | Caps expansion; fatal if heavy AI | Good for calm apps with ~0 AI inference cost |
| **Per-seat** | Human collaboration teams | *"Seat Apocalypse"* when AI cuts headcount | Avoid as sole metric on agentic tools |
| **One-time / LTD (+ Installment)** | Local-first/BYOK/digital kits | **Economic suicide** on unbounded AI APIs | Allowed ONLY when monthly marginal cost ≈ €0 (or AI sold separately) |

**AI Gross Margin Rule (ICONIQ / Bessemer 2025–2026):** target **78–85 %** classic SaaS/digital, **55–70 %** AI SaaS (**50 % floor**). Model inference + infra at **P50, P90, and P99** usage; enforce model routing, caching, and explicit fair-use/credit caps so P90 stays `≥ 50 % GM` and P99 never turns negative.

### 3.2 French VAT & Stripe Managed Payments Wedge

For B2C France (`tax_behavior: inclusive`, mandatory):
- `Price HT = Price TTC / 1.20` (**−16.67 %** remitted as 20 % VAT by Stripe MoR).
- **Stripe Managed Payments FR (2026):** +3.5 % MoR fee atop processing → **5.0 % + €0.25** (EEA std card), **6.3 % + €0.25** (EEA premium), **6.65 % + €0.25** (non-EEA), plus ~0.7 % Billing if recurring.
- **Quick rule:** Net proceeds after VAT + MoR fees = **`~77–78 %` of displayed TTC** (always model margins on Net HT, never on TTC).

### 3.3 Tiers, Entry Models, Bundles & Price Changes

- **Tiers:** 1 plan (mono-product) or **2–3 tiers max** (Good–Better–Best). Honest anchoring via a genuinely deliverable top tier (never manipulative decoys). **Annual billing:** **−16 % to −20 %** (~2 months free; cuts payback & churn; avoid > 25–30 % discounts).
- **Entry model selection:** **Reverse Trial 14d (no card)** recommended for PLG SaaS (full access → gentle drop to limited free tier, preserving data) · **Opt-in Trial 14d no card** (4–8 % typical CR, low friction) · **Freemium** (1–5 % CR, viable only if marginal cost ≈ 0 + organic loop) · **One-time + transparent Installment** (e.g. `€149` or `12 × €12.50 → lifetime_deal`) to ease cash barrier without discounting.
- **Display hygiene:** keep `€` and `TTC` visible; round prices fit premium/B2B/sensitive brands; Rule of 100 (`%` savings under €100, `€` savings above €100 — *real verified savings only*).
- **Testing & raising prices:** run 10–20 budget interviews + **Van Westendorp PSM + Newton-Miller-Smith (NMS)** (when sample permits) + real Hard Proof test. Review every 6 months on 5 signals (time, shipped value, zero price objection, high proven ROI, cost shifts). **Default = Grandfathering** (new price for new customers only). If raising an open-ended rolling subscription: contractual clause + **≥ 1-month written notice** + rationale + reminder of 3-click cancellation (`R.212-1 3°`, `R.212-4`). Never alter a locked prepaid term mid-cycle.

## 4. Unit Economics & Paid Ads Viability Matrix

Exact formulas (all margins computed on **Net HT**, never TTC or markup):
- `Gross Margin % = (HT − [MoR fees + AI COGS P50/P90 + var. infra + var. support]) / HT`
- `Annualized Churn = 1 − (1 − Monthly Churn)^12` *(5 %/mo = 46 %/yr; 10 %/mo = 72 %/yr)*
- `Conservative LTV (sub) = ARPA_HT × GM% × min(1 / Monthly Churn, 24–36 months)` *(without 18m+ cohort proof, cap to 3-month collected cash or first payment)*
- `CAC_Paid = (Media + dedicated creative/mgmt) / Paid new customers` · `CAC_Blended = All acquisition costs / All new customers`
- `LTV:CAC` targets: `< 2:1` red (stop) · **`≥ 3:1` healthy** · **`≥ 4–5:1` strong bootstrap**
- `CAC Payback (months) = CAC / (ARPA_HT × GM%)` — **Bootstrap target: `≤ 3–6 months`** (established SaaS `≤ 12m`; annual billing often pulls payback to `< 1m`)
- `Break-even CPA (1st order) = Unit Contribution Margin (HT − MoR − var. COGS)` · `Break-even ROAS (TTC) = Price TTC / Break-even CPA` *(require cold-traffic target `1.5–2×` break-even)*
- **Day-1 Cash Rule:** never confuse signed ARR with **Day-1 cash collected**; never fund paid ads from unproved future LTV.

### Cold Paid Ads Viability Trap (`< €30–40` Contribution Margin)

| Scenario (FR B2C, 20 % VAT, Stripe MoR) | TTC | Net HT | MoR + Var. COGS | Break-even CPA | Cold CPA ref.* | Paid Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Digital one-time €19 | €19 | €15.83 | €1.70 | **€14.13** | €40–53 | **NO-GO** (loss €26–39/sale) |
| Digital one-time €29 | €29 | €24.17 | €2.20 | **€21.97** | €40–53 | **NO-GO** without proven upsell |
| One-time €149 (low AI cost) | €149 | €124.17 | €9.20 | **€114.97** | €50–80 | **VIABLE** if CR ≥ 1.2 % |
| AI SaaS €29/mo (P90 AI €3.2) | €29/m | €24.17 | €5.90 | **€18.27/m** (3m=€55) | €50–90 | **TIGHT** (push annual) |
| AI SaaS €290/yr (−16.7 %) | €290/yr | €241.67 | €64.78 | **€176.89 J0** | €60–100 | **STRONG GO** (Payback < 1m) |

*\*Illustrative ref: CPC €0.80, CR 1.5–2.0 %; always recompute with observed project data.*

**Decision rule:** Day-1 margin `< €40` AND proven LTV `< €120` → **NO-GO cold paid ads** (use SEO/AEO free tools, organic, affiliate/creator revshare). Margin `€40–100` → conditional capped test pushing annual/bundle. Margin `> €100` (or LTV `> €300`, payback `≤ 3–6m`, 3 gravitons confirmed) → progressive Paid Test Card. Always deduct VAT, MoR, taxes, founder pay, and ≥ 10 % net margin cushion before reinvesting.

## 5. FR / EU Pricing Compliance (2026) & Sensitive-Domain Guardrail

| Obligation | Legal ref. | Operational requirement | Penalty ref. |
| --- | --- | --- | --- |
| Reference / strikethrough price | **Omnibus `L.112-1-1`** | Lowest price actually charged in prior **30 days** (no fake stacks/promos) | 2 yr / €300k PP (€1.5M PM / 4 % EU rev.) |
| B2C TTC display | **`L.112-1`** + Arrêté 1987 | Total TTC in €; Stripe `tax_behavior: inclusive` + terms pre-checkout | €3k PP / €15k PM |
| Fake urgency/scarcity | **`L.121-4, 7°`** | Blacklist: resetting timers, fake OTOs, invented seats | Up to €300k PP / €1.5M PM |
| 14-day withdrawal | **`L.221-18`, `L.221-28 13°`, `L.221-3`** | Immediate digital access exception requires **unchecked** express waiver + durable confirmation; covers small B2B ≤ 5 staff off-premises | Extends to 12 months + full refund |
| 3-click cancellation | **`L.215-1-1`** / Dec. `2023-417` | Direct, free, permanent online cancellation + durable receipt | €15k PP / €75k PM |
| Auto-renewal notice | **Chatel `L.215-1`** | Written notice 3 to 1 month before fixed-term renewal | Free cancellation anytime post-renewal |
| Mid-contract hike | **`R.212-1 3°`, `R.212-4`** | Forbidden in fixed term; rolling requires clause + ≥ 1m notice + free exit | Clause void |
| New physical books | **Lang + Darcos** (CE May 2026) | **No "free + shipping"** on new ISBN books (€3.00 min shipping < €35) | Civil/mediator sanctions |
| Artisanal B2C BNPL | **CCD2** (20 Nov 2026) | No informal 3×/4× consumer credit without compliant framework | Regulatory sanctions |

**Claiire / NoCocaine strict rule:** calm round pricing, zero promo/countdown/FOMO/"most popular" badge, zero clinical or cure guarantee, non-commercial help resources first, effortless cancellation, zero aggressive paid push.

## 6. Audit Grid, Checklist, Before/After & Forbidden Patterns

### Audit Grid (`GO / FIX / BLOCK`)
- **Offer Engineering:** ERAC differentiation + denominator-focused value equation + problem-solving bonuses + approved risk reversal (`BLOCK` if price-only commodity, fake value stack, or health guarantee).
- **Pre-Build & Niche:** MVO ≥ 40/50 + Hard Proof pilot + Schwartz level matched (`FIX` if desk-only without interviews; `BLOCK` if launching 6-month build unvalidated).
- **Pricing & AI Margin:** Value metric aligned + P50/P90/P99 modeled + 1–3 tiers + `decided`/`implemented` states (`BLOCK` if unbounded AI LTD, HT in B2C, or invented price).
- **Compliance & Economics:** Omnibus/TTC/L.221-28/3-click/Chatel verified + GM ≥ 60 % AI (≥ 80 % classic) + Payback ≤ 3–6m bootstrap (`BLOCK` if recommending cold paid on `< €40` J0 margin without LTV).

### 12-Point Pre-Publish Offer/Pricing Checklist
1. States `decided`/`implemented` verified in `commercial-offer-catalog.md`. 2. ERAC + verifiable 3–5 step mechanism + claims in `claim-register.md`. 3. Value metric + P50/P90/P99 AI COGS + Stripe MoR (~5–6.65 % + €0.25) + VAT 20 % modeled. 4. No unbounded paid API on flat/LTD plan. 5. 1–3 tiers max; annual −16–20 %. 6. B2C TTC in €, Stripe `tax_behavior: inclusive` + `managed_payments: { enabled: true }`. 7. Zero fake strikethrough (`L.112-1-1`), fake timer (`L.121-4`), or invented bonus value. 8. Pre-checkout terms shown on-page (no `custom_text`) + unchecked `L.221-28 13°` waiver. 9. 3-click cancellation (`L.215-1-1`) + Chatel notice + grandfathering policy. 10. Health/addiction calm posture checked (Claiire/NoCocaine). 11. Break-even CPA/ROAS & Payback computed on Net HT. 12. **Explicit Diane before/after approval** obtained for even 1 word of visible commercial copy.

### Concise Before / After Examples
- **AI SaaS pricing:** *Before:* 4 per-seat tiers HT + "Unlimited AI" + "€99 Lifetime vs €990 (24h timer)". → *After:* 3 hybrid project + readable AI-credit tiers **TTC**, annual −17 %, Reverse Trial 14d no card, P90 GM ≥ 65 %, zero LTD on AI API.
- **Low-AI one-time product (€149):** *Before:* single €149 + "€1,247 bonus PDF stack". → *After:* €149 TTC **or** 12 × €12.50 TTC → lifetime, + 1 real quick-start kit (no fake price tag).
- **Sensitive app (NoCocaine/Claiire):** *Before:* "−50 % ends in 01:42 — 100 % sober in 30 days or refunded — €9.90/mo". → *After:* calm free essentials + 1 transparent round-price Plus tier TTC, no FOMO badge/guarantee, 3-click exit, organic-first.
- **Paid viability (€24 digital):** *Before:* "Spend €1,000 Meta Ads cold". (BE CPA = €18 vs cold CPA ~€50 = −€640 loss.) → *After:* **NO-GO cold paid**; use organic/SEO/affiliate OR bundle to €89–129 TTC first.

### Pressure Scenarios (for Future Contract Tests)
- **`OPU-001` (Unbounded AI Lifetime Deal):** Block as margin suicide (`P90/P99`); propose hybrid base + readable credit cap or BYOK.
- **`OPU-002` (Fake €4,997 Value Stack / HT B2C):** Flag `Omnibus L.112-1-1` + `L.112-1` violation; replace with status-quo anchor, unpriced problem-solving bonuses, and TTC Stripe `inclusive`.
- **`OPU-003` (Cold Paid Ads on €19–29 One-Time):** Return `NO-GO cold paid` showing Net HT / MoR break-even CPA math; route to organic/free-tool/affiliate or bundle/annual.
- **`OPU-004` (6-Month Build With Zero Validation):** Return `offer-gate: incomplete (soft-blocked)` and trigger 10–20 past-fact interviews + MVO `/50` + 3–5 ICP founding pilot.
- **`OPU-005` (Sensitive Brand Guarantee / Promo Pressure):** Reject sobriety/clinical guarantee, FOMO badge, and countdown; preserve calm round pricing and non-commercial help first.
- **`OPU-006` (1-Word Price/Offer Copy Edit):** Never modify visible commercial copy silently; present exact `Before` / `After` prompt to Diane first.
