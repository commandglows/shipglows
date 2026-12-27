---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: ux-checkout-microcopy-and-line-audit
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/references/copy-audit-playbook.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/references/interface-voice-and-care.md
  - skills/references/progressive-clarity-and-agency-contract.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/content-quality-rubric.md
  - skills/references/audit-verdict-contract.md
depends_on: []
supersedes: []
evidence:
  - "Synthesized from Copy Hackers (10xLP M03–M04 lots 01/11/15/16/17/18, Beyond Bullets, Readable, Greek Sweep), Foundr Mod 5 micro-copy (lot-09), Oli Gardner Attention-Driven Design (ads-lot-11), Bonnefoix pro email clarity (ads-lot-12), Baymard/FEVAD 2026, EAA/WCAG 2.2 AA, and FR/UE 2026 consumer law. Breadcrumb/multistep CRO patterns flagged explicitly as canonical CRO doctrine (Jonathan Dane RAR hung on Drive at 1/83 files)."
next_review: "2027-06-27"
next_step: "Promote to skills/references/ux-checkout-microcopy-and-line-audit.md per 99-integration-manifest.md."
---

# UX / Checkout Microcopy & Line-by-Line Audit Playbook

Direct conditional leaf; it chains to no skill-local sibling references.

> **Non-Negotiable Commercial Copy Approval Guardrail:** Per `conversion-pages-and-copy-approval-doctrine.md`, **any edit — even changing a single word — to user-visible commercial or selling copy** (buttons/CTAs, click triggers, checkout reassurance, headlines, crossheads, bullet lists, form prompts, offer inserts) requires an **explicit validation prompt with Diane** showing the exact surface, `Before`, `After`, and rationale before any file is modified. Zero silent rewrites.

> **Scope Boundaries:** `interface-voice-and-care.md` owns warm in-app system states (onboarding, empty, loading, error, permissions). `progressive-clarity-and-agency-contract.md` owns sensitive UX journeys (`state → consequence → value → options → recovery`). `conversion-pages-and-copy-approval-doctrine.md` owns Hero clarity, 6-family FAQs, and 1–3 tier TTC pricing. `editorial-anti-slop-contract.md` owns automated FR/EN AI-slop probing. **This leaf** owns commercial conversion microcopy (CTA mirrors, forms, checkout, **Stripe Managed Payments** constraints, FR/UE 2026 legal UI gates), the **7-pass *Greek Sweep* line-by-line editing system**, the **10-criterion audit rubric**, and **CRO testing guardrails**.

## Activation Gate

Load this leaf when auditing or drafting (for approval):
- **CTA buttons, headline↔button alignment, click triggers, lead/onboarding forms, popups, or checkout/cancellation microcopy**;
- **line-by-line conversion editing** (*Greek Sweep*, crossheads, readability, WIIFM, specificity, fascinations, proof carriers);
- **A/B test hypotheses or CRO interpretations** on landing pages, forms, or pricing tables.

---

## 1. Conversion Microcopy — CTAs, Forms, Touchpoints & Checkout

### 1.1 Headline ↔ Button Mirror Rules (10-Point Check)
1. **Mirror rule:** Echo the headline's core **value or action** inside the button (never a lazy `"En savoir plus"` / `"Learn more"` after a concrete value headline).
2. **Kernel-sentence headline:** Clear `[X] is/gives [Y]` core thought (*Virginia Tufte*).
3. **Call to VALUE on non-checkout CTAs:** Frame buttons around what the reader *receives* (`"Voir mon diagnostic"` / `"Show me my audit"`) rather than chores (`"Envoyer"` / `"Submit"`).
4. **Channel-friction sanity check:** Never demand a cross-device leap from a cold desktop visitor (e.g., *"Textez-nous..."* on desktop).
5. **1st-person wording (A/B hypothesis):** Test `"Démarrer mon essai"` / `"Start my trial"` vs. 2nd-person `"Démarrer votre essai"`.
6. **`"Obtenir"` / `"Get"` opener:** Effective hypothesis for *free/lead-gen* CTAs — **never** to obscure a paid purchase!
7. **Verified Click Triggers (reassurance line directly beneath CTA):** State next step, time cost, no-card truth, instant access, or *verified* recent usage count (*active voice, recency first — only if provably true*).
8. **Zero confirmshaming & symmetric declines (`DSA art. 25`, `L.121-1/6`):** Hard ban on guilt/shame decline links (*"I like losing money"*, `"Non, je préfère rester bloqué"*) and visually hidden/pale refuse links. Use neutral, readable refusals (*"Non, continuer sans m'inscrire"*).
9. **Visual hierarchy & Accessibility (`EAA` eff. 28 June 2025 + `WCAG 2.2 AA`):** Text contrast **≥ 4.5:1** (`1.4.3`), large text & UI/button boundaries **≥ 3:1** (`1.4.11`), touch targets **≥ 24×24 px CSS** (`2.5.8`), no autoplay competing video (`2.2.2` Pause/Stop + `1.2.2` captions).
10. **HARD LEGAL CHECKOUT OVERRIDE (`L.221-14 Code conso.`):** On the final button that triggers a paid order, **NEVER** disguise payment behind soft value copy (*"Get started"*, *"Show me"*). Display unambiguously: **`« Commande avec obligation de paiement »`**, **`« Commander et payer »`**, or **`« Payer maintenant »`**. Penalty: contract nullity + up to **75 000 €** fine.

### 1.2 Progressive Forms & Touchpoint Microcopy
- **Canonical Progressive Qualification *(Breadcrumb / micro-engagement pattern — flagged as canonical CRO doctrine, NOT attributed to unread Dane RAR PDF)*:**
  - Open with 1–2 low-threat, zero-PII preference choices (e.g., team size, primary goal) before requesting name/email/card.
  - **Transparency rule:** Never hide mandatory steps or collect personal data inside a misleading *"quiz"* that silently bundles newsletter opt-in (**RGPD / CNIL: separate unticked opt-in box!**).
- **Attention Ratio `1:1` (`Oli Gardner`, `ads-lot-11`):** Remove global nav exits and distracting loud empty promo-code boxes on campaign landing pages & checkouts *(acceptable links: legal notices, in-page anchors, repeated CTAs to the same goal)*. Beware **"Hobson's +1"** (adding a second competing button beside a focused goal drops completion). *Note: Never reuse the raw 2017 `Clarity Equation` Excel sheet — it contains 4 verified formula bugs (see `00-audit-gap.md`).*
- **Post-Action Confirmation (`Foundr Mod 5`, `lot-09`):** Never leave a dead *"Merci"*. State clearly: (1) *what just happened*, (2) *what happens next & when*, (3) *whether the tab can safely be closed*, and (4) *where to get help*.
- **Non-Blaming Error, 404, 500 & Form Hints (`Foundr Mod 5` + `interface-voice-and-care.md`):** Own system outages calmly (*"Le souci vient de chez nous, pas de vous"*); link status/search/recovery; add plain validation hints (*"modifiable plus tard"*); never expose raw stack errors or blame the user.

### 1.3 Checkout Microcopy & FR/UE 2026 Compliance (**Stripe Managed Payments Rule**)
*(Context: Baymard 70.22% cart abandonment — 40% surprise extra costs, 20% slow delivery, 19% payment trust, 18% forced account, 17% complex flow; FEVAD Feb 2026: **76%** of French online shoppers buy on smartphone.)*

- **Stripe Managed Payments — MANDATORY PRODUCT RULE (`AGENTS.md`):**
  - Sell via **Stripe Managed Payments**, display **prices TTC** upfront (euros, clear tax/currency — `L.112-1`, `L.221-5`; zero *drip pricing*).
  - **DO NOT configure `custom_text` on Stripe Checkout when `managed_payments` is enabled** (tested incompatibility). Place all pre-purchase reassurance microcopy **on the offer/pricing page immediately BEFORE opening Stripe Checkout**: offer summary, TTC billing cadence, verified trial/guarantee terms, human support email, data export/portability note, and payment-security clarity.
- **Zero Pre-Checked Extras (`L.121-17`):** Every order bump, add-on, or paid option starts **unchecked**.
- **Right of Withdrawal & Digital Goods (`L.221-18`, `L.221-28`, `L.121-4 10°`):** Never advertise the mandatory 14-day statutory right as a special *"gift."* For immediate digital access waiving withdrawal, require explicit **unchecked** prior consent + express waiver (`L.221-28`).
- **Mandatory Online Withdrawal Button (`L.221-21`, eff. 19 June 2026 — ord. 2026-2 & décret 2026-3):** Clearly visible, free online button (*"Renoncer au contrat ici"*) throughout the withdrawal window with durable-medium confirmation receipt (fines up to 15 k€ / 75 k€).
- **3-Click Subscription Cancellation (`L.215-1-1` & `D.215-1`):** Clear, free, accessible online cancellation for auto-renewing plans; never bury it behind phone calls or guilt screens.
- **Honest Digital/Shipping Expectations:** If showing a 3D mockup for a downloadable product, print ***"format numérique PDF"*** clearly; explain real lead times honestly (e.g., craft turnaround).
- **Abandoned-Cart / Tracking Consent (`CNIL 2026`):** Abandoned-cart marketing follow-up requires valid opt-in or strict soft opt-in; session replay, heatmaps, and tracking exit polls require **layer-1 explicit CMP consent + sensitive-field masking** (`CNIL n° 2026-114`, eff. Nov 2026).

---

## 2. Line-by-Line Editing System — Two Layers / Seven Passes (*The Greek Sweep*)

*Run **one single lens per pass**. Never rewrite voice while checking clarity, and never invent proof while checking specificity.*

### Layer 1 — Macro Classical Rhetoric Pass (Whole Page)
1. **Ethos:** Is it unmistakably clear why our One Reader should trust *us* (fit, rigor, real identity, limits)?
2. **Pathos:** Does emotion build honestly and calmly (zero panic; **zero agitation** on health/addiction)?
3. **Logos:** Does every material assertion carry proximate, valid evidence?

### Layer 2 — The Seven Sequential Single-Lens Passes
1. **Pass 1 — Clarity & Readability ("Velcro", not butter):**
   - Start from **kernel sentences** (`[X] is [Y]`, Tufte) — *short ≠ clear*: keep every word needed to avoid ambiguity!
   - **Cut *warm-up copy* & polite fluff** (*"Bienvenue sur…"*, *"[Marque] peut vous aider"*, *"Merci d'avoir lu"*, intro paragraphs echoing the bullets right below). Start *in media res*.
   - **5 Mobile Readability Rules:** (1) 1 idea/sentence (~12–15 words avg, *Bonnefoix*), (2) max 3 short sentences/paragraph, (3) question every *"je / nous / marque"*, (4) put *"vous/tu"* on the page, (5) otherwise lead with an active verb.
   - **Line width:** 50–75 chars (Baymard) / ≤ 80 chars (WCAG 1.4.8 AAA); body **≥ 16 px** mobile.
2. **Pass 2 — Voice, Tone & Register Coherence:**
   - Single pronoun (`tu` OR `vous`), active voice, plain French (no opaque anglicisms/corporate fog), consistent brand tone, exact French accents/typography.
3. **Pass 3 — Crossheads (`WHY` vs. `WHAT`) + WIIFM + *"So What?"*:**
   - Replace dead section labels (`"Fonctionnalités"`, `"Témoignages"`, `"Avantages"`, `"FAQ"`) with **`WHY` crossheads** stating the desire, doubt, or payoff that earns the next scroll *(avoid quotation marks on house-written crossheads so they never mimic customer reviews!)*.
   - Run **Feature → Benefit → Measurable Outcome** (*WIIFM*) and ask ***"So what?"*** on every line.
   - Optional positioning anchor **`[X] pour votre [Y]`** — **once per page max**, no trademark metaphors.
4. **Pass 4 — *"Prove It!"* & Proof-Carrier Audit (*"Who Should Say It?"*):**
   - Match each promise to its most credible carrier: peer customer, demo GIF/screenshot, short video, cited primary source, or transparent craft proof *(refer to `proof-testimonials-and-voc-doctrine.md`)*.
   - Label illustrative/composite stories explicitly as scenarios — **never** as verified reviews (`L.111-7-2`, `L.121-4 27°/28°`).
   - Strip bottom-of-page ***mice type*** contradictions (`L.121-2/3`); surface real limits directly beside the claim.
5. **Pass 5 — Verified Specificity:**
   - Replace vague nouns (*"temps"*, *"beaucoup"*, *"rapide"*) with verified numerals/units (*"15 minutes"*, *"3 étapes"*). **Pull buried specifics upward** from tooltips/footers into H2s and click triggers (with sample/period/methodology documented!).
   - **Hard ban:** placeholder feature counts (`"330+"`) or invented decimals (`"33.64 h"`).
6. **Pass 6 — Calibrated Emotion, *Stickiness* & Ethical *Fascinations*:**
   - Sparse tactile (*net, concret*, Lacey 2012), sensory (*González 2006* — note: cinnamon/garlic/jasmine, not *"perfume & coffee"*), and action verbs (Hauk 2004). **No stretched words** (`"Zooooom"` breaks screen readers).
   - **Bullets & 3-column Mega-Lists:** Build from real VoC uses; **Boring Bullet Sandwich** (strongest first, weaker middle, strong anchor last); semantic `<ul><li>` HTML (never color/icon-only meaning).
   - **Ethical Fascinations (3-step):** Write `Fact IS Benefit` → delete feature name & `is` → add curious crosshead *(safe triggers: good news in bad news, often overlooked, seems right but wrong, when NOT to, verified `###`; **reject:** evil-world/conspiracy, miracle earnings, shame triggers, hiding essential B2C specs on product pages)*.
7. **Pass 7 — Zero Risk, Legal Check & Anti-Slop Scan:**
   - Verify plain terms, TTC clarity, `L.221-14` button, `L.221-21` withdrawal button, `L.215-1-1` 3-click cancel, no confirmshaming, no pre-checked boxes, and run `editorial-anti-slop-contract.md` (`editorial_slop_probe.py` **only outside `#nolocal` runs**!).

---

## 3. Ready-to-Use 10-Criterion Line-Audit Grid

*Maps directly to `content-quality-rubric.md` statuses (`ready` / `needs revision` / `blocked`) and `audit-verdict-contract.md`.*

| # | Criterion | Pass Condition | Blocker Severity | Rubric Status if Failed |
| --- | --- | --- | --- | --- |
| 1 | Commercial Approval Lock | Exact `Before`/`After` presented to Diane before any edit | **Critical** | `blocked` |
| 2 | Kernel Clarity & Zero Warm-Up | Core `[X] is [Y]` unmistakable in 5 s; zero filler intros/outros | High | `needs revision` |
| 3 | Mobile Readability & A11y | ≤ 3 short sentences/para, 50–75 ch/line, ≥ 16 px, 4.5:1/3:1, ≥ 24 px target | High | `needs revision` |
| 4 | Crossheads (`WHY` vs. `WHAT`) | H2s earn the scroll; no dead labels; no misleading fake quotes | Medium | `needs revision` |
| 5 | WIIFM & *So What?* | Benefits/outcomes replace raw feature lists | Medium | `needs revision` |
| 6 | Specificity & Proof Proximity | Every numeral/claim verified + methodology; zero *mice type*; carrier matched | **Critical** | `blocked` (`needs proof` / `claim mismatch`) |
| 7 | Headline ↔ Button & Click Trigger | Mirror intact; low-threat for cold; `L.221-14` payment wording at checkout | **Critical** | `blocked` (if paid button ambiguous) |
| 8 | Checkout / Stripe Managed Payments | TTC upfront; **no `custom_text` with `managed_payments`**; `L.221-17/18/21/28`, `L.215-1-1` | **Critical** | `blocked` |
| 9 | Anti-Dark-Pattern & Sensitive Domain | Zero confirmshaming, fake urgency, bundled consent; zero pressure on Claiire/NoCocaine | **Critical** | `blocked` |
| 10 | Voice, Pronoun & Anti-Slop | Single `tu`/`vous`, exact FR accents, zero AI filler / guru clichés | Medium | `needs revision` |

---

## 4. Empirical CRO & Experimentation Guardrails (2026)

Aligned with WIP-3 (`offer-and-gtm-growth-doctrine.md`) and Jonathan Dane (`ads-lot-07`/`lot-08`):
- **One `changed_variable` per test**; never declare *"100% confidence"* (state `>95%` / `>99%` on primary metric).
- **Separate micro-clicks from revenue:** category click lifts (e.g., *TG Store* `+96.6%`) ≠ final conversion or net margin.
- **No deceptive "fake smoke tests"** (e.g., broken-looking fake landing page without a real offer — illegal under `RGPD art. 5/13` & `L.121-2`); use a **transparent waitlist / honest early-access offer** instead.
- **Calibrate behavioral rules honestly (no pop-psych dogma):**
  - `"Parce que"` (*Langer 1978*): placebo works on *tiny* asks (93% vs 60%), **collapses on bigger asks** (24% vs **42% real reason**) → always give a **real** reason.
  - *Choice overload* (*Iyengar 2000* → *Scheibehenne 2010* `d ≈ 0.02` → *Chernev 2015*): limit/group choices specifically when **set complexity, comparison difficulty, preference uncertainty, or optimization effort** are high — never blindly delete valid options.
  - *Anchoring* (*Ariely 2003* → *Fudenberg 2012*, *Sugden 2013*): weak/null on many everyday goods and extreme anchors → never rely on fake inflated anchors.
  - *Bold/emphasis cap*: keep bold/highlight **≤ 10%** of prose (*Solso & Maguire 1982*).
  - *Reference benchmarks*: Unbounce 2024 median LP conversion = **6.6%** overall (SaaS & Tech **3.8%**, Email traffic **19.3%**) — context only, never a guaranteed project target.

---

## 5. Five Line-by-Line Before / After Examples (FR & EN)

### Example 1 — Landing Paragraph + Warm-Up Cut (FR)
- **Before:** *« Bienvenue sur notre page ! Nous sommes ravis de vous présenter notre solution innovante qui peut vous aider à mieux gérer vos tâches au quotidien grâce à un outil pensé pour vous. »* (35 words, pure fluff, zero fact)
- **After:** *« Regroupez vos tâches, échéances et retours clients dans une seule file quotidienne. Fini les exports CSV entre trois onglets chaque vendredi. »* (21 words, kernel sentence, concrete relief)

### Example 2 — SaaS Feature → Outcome Rewrite + `WHY` Crosshead (EN)
- **Before:** `## Features to explore` / *"Real-time webhook sync and customizable CSV exports."*
- **After:** `## Stop rebuilding weekly status reports by hand` / *"Sync changes once and export a clean client-ready summary in two clicks — without copying rows across spreadsheets."* *(Add verified timing metric only if measured.)*

### Example 3 — Form + Headline ↔ Button Mirror + Click Trigger (FR — non-paid lead CTA)
- **Before:** H1: *« Estimez votre temps gagné chaque semaine »* | Button: *`Envoyer`* | Subcopy: *(none)*
- **After:** H1: *« Estimez vos heures récupérées chaque semaine »* | Button: *`Voir mon estimation`* | Subcopy: *« Gratuit · Aucune carte bancaire · Résultat affiché immédiatement sur cette page. »* *(If email is optional/required, state exact purpose + separate unticked newsletter opt-in box.)*

### Example 4 — Pre-Checkout Reassurance (FR — **Stripe Managed Payments**)
- **Before (ILLEGAL + breaks Stripe Managed Payments):** Button: *`C'est parti !`* on final payment + hidden HT→TTC fees + `custom_text` added to Stripe Checkout with `managed_payments: true` + pre-ticked €19 add-on.
- **After (compliant pre-Checkout block + `L.221-14`):** *(On the offer page, **before** Stripe Checkout — ZERO `custom_text` on Managed Payments session:)* *"Total : 29 € TTC / mois · Renouvellement mensuel · Résiliation en 2 clics depuis votre espace · Paiement sécurisé via Stripe · Rétractation légale 14 j (bouton dédié disponible dès l'achat) · Support humain : [email]."* | Add-on unchecked by default | Final checkout button: **`Commander et payer — 29 € TTC`**.

### Example 5 — Sensitive Brand CTA & Neutral Refusal (FR — Claiire / NoCocaine)
- **Before (FORBIDDEN confirmshaming + pressure):** Primary: *`Je reprends le contrôle MAINTENANT`* | Decline: *`Non, je préfère continuer à souffrir`*
- **After (calm, dignified, symmetric contrast WCAG 2.2 AA):** Primary: *`Découvrir la méthode à mon rythme`* | Decline: *`Non merci, continuer sans m'inscrire`* *(Same readable size/contrast; no guilt, no urgency.)*

---

## Pressure Scenarios

- **`UML-001` (Soft CTA on final paid button):** A checkout page labels its final submit button `"Start my journey!"`. Flag **Critical / `blocked`** (`L.221-14`), propose exact `Before`/`After` (`"Commander et payer — XX € TTC"`) to Diane for approval.
- **`UML-002` (Dev asks to put guarantee copy in Stripe Checkout `custom_text`):** Block immediately per `AGENTS.md`: **no `custom_text` with `managed_payments` enabled**. Move TTC, guarantee, cancellation, and support microcopy onto the offer page immediately before Checkout.
- **`UML-003` (Popup uses *"No, I hate saving time"* decline link):** Flag **Critical / `blocked`** (confirmshaming, `DSA art. 25` / `L.121-1/6`); replace with neutral, symmetric-contrast decline wording pending Diane's approval.
- **`UML-004` (Page needs a line-by-line edit without ruining voice):** Execute the 2-layer / 7-pass *Greek Sweep* strictly one lens per pass, separate voice from clarity, label illustrative stories vs. verified reviews, cut *warm-up copy*, keep `tu`/`vous` locked, and stop for Diane's before/after validation on every commercial line.
- **`UML-005` (Team wants a "fake broken page" smoke test for a new feature):** Block (`RGPD art. 5/13` & `L.121-2`); replace with an honest waitlist/early-access preview stating clearly what is shipped vs. planned.
