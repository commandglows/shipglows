---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: paid-acquisition-google-meta-retargeting-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/references/direct-acquisition-communities-and-paid-playbook.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/operator-roles/traffic-manager.md
  - shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Blitz acquisition-ads-funnels 2026-12-27 : extractions google-ads-formation-drive + drive-ads-social-email-lot-01..05, lecture directe Foundr FB Ads (21 docs), Facebook Ads (Depesh, Dennis Yu, Cat Howell, Kevin David, Anik Singal, Maxwell Finn, Caleb O'Dowd, FB Growthing), Sam Ovens FB Ads Unleashed (15 fichiers), vérifications officielles Google Ads/AI Overviews FR juil. 2026, Meta Andromeda/Health & Wellness Core Setup, CNIL Consent Mode v2/CAPI/3,5 M€, LegitScript et EU DSA 2026."
next_review: "2027-06-27"
next_step: "Ajouter un test de contrat couvrant PA-001 à PA-006 lors de l'intégration sur main."
---

# Paid Acquisition Playbook — Google Ads, Meta Ads, Retargeting & CNIL (2026)

Direct conditional leaf; it chains to no skill-local sibling references.

## Activation Gate, Human-Spend Boundary & Commercial Copy Lock

Load **only** when paid media (Google Ads, Shopping, YouTube/Demand Gen, Meta Ads, retargeting, paid tracking/CMP) is actively in scope — extending section 4 of `direct-acquisition-communities-and-paid-playbook.md`.

- **Hard prerequisites before €1:** `offer-gate` pass + `pre-gtm: ready` (or bounded pilot override) + **Net HT viability** (no cold paid if Day-1 margin `< €40` and proven LTV `< €120`).
- **Human-only spend:** agents audit, compute caps, and draft briefs/Test Cards; humans authorize all budgets and activations.
- **Commercial copy lock:** ANY edit to visible commercial copy on landings, offers, pricing, or CTAs (incl. *Message Match*) — **even a single word** — requires an **explicit validation prompt with Diane** showing exact `Before`/`After` wording first (`conversion-pages-and-copy-approval-doctrine.md`).

## 1. Google Ads 2026 (Search, Shopping, PMax & Demand Gen)

### 1.1 Architecture: STAG (Default) → Hagakure (Scale) — Never SKAG
- **SKAG (dead):** close variants break 1:1 isolation and starve Smart Bidding.
- **STAG (default `< €3k/mo` or `< 50 conv./mo`):** **5–15 keywords** sharing one exact intent → 1–2 RSA → 1 dedicated landing.
- **Hagakure (scale only):** grouped by landing URL + Broad Match + Smart Bidding at **≥ 30–50 verified conv./mo** with mature negatives.
- **Types:** **Search** (starter BOFU demand) · **Standard Shopping** (e-com starter; free listings first in Merchant Center Next; EU: use a **3rd-party CSS** to reclaim Google's ~20 % internal margin) · **PMax** (blocked at launch; enable at ≥ 15–30 conv./30d with **Brand Exclusions** + campaign negatives up to 10k) · **Demand Gen** (replaces Discovery & Video Action; MOFU only; no native frequency cap!) · **Native (Taboola/Outbrain)** (out of scope for bootstrap).

### 1.2 Seven Silent Setup Traps (Block Day 1)
1. **Expert Mode → Create account without campaign** (never Smart Express).
2. Triple-check **Country, Timezone, Currency (`EUR €`)** (irreversible).
3. **Uncheck Display Network AND Search Partners** inside Search.
4. Geo-targeting = **"Presence" only** (never *"Presence or interest"*).
5. **Auto-Apply Recommendations OFF**; ignore "100 % Optimization Score".
6. Objective = **Sales / Leads** (or *No guidance*) — **never "Website traffic"**.
7. **DDA attribution** + auto-tagging **`gclid`**; **AI Max for Search OFF** first 30–60d.

### 1.3 Intent Temperature (Post-AI Overviews FR, 22 Jul 2026), Match Types & Negatives
- **BOFU (#1):** transactional, pricing, comparison, `"alternative to X"` → dedicated offer/comparison landing.
- **MOFU (#2):** calculator/diagnostic intent → free tool/opt-in (never cold checkout).
- **TOFU (EXCLUDE):** definitional queries (`"c'est quoi"`, `"définition"`) are absorbed by **AI Overviews / AI Mode (FR, 22 Jul 2026)** → SEO/AEO only.
- **Match Types:** **BMM (`+word`) is dead** (Jul 2021). Launch **`[Exact]` + `"Phrase"`** only; Broad allowed at ≥ 30 conv./30d w/ Smart Bidding. Audit **Iceberg Effect** weekly.
- **Negatives (3 rules):** (1) broad negatives require *all* words; (2) **ZERO automatic close variants** (add singular/plural/feminine/typos explicitly); (3) **never copy US lists blindly** (blocking `price`/`quote` kills buyers). Modular blocks: *Jobs/Career*, *Free/Pirate* (if no free tier), *DIY/Academic/PDF*, *Support (`login`, `mon compte`, `résilier`)*, *Competitors*.
- **Brand:** isolate `[brand]` in a tiny capped campaign and exclude from Non-Brand + PMax; skip heavy spend if #1 organic unchallenged.

### 1.4 RSA, Assets, Quality Score & *Message Match*
- **ETAs dead** (Jun 2022). Use **1–2 RSA/STAG**: 10–15 headlines (H1–4 intent mirror, H5–8 verified outcome, H9–11 proof / ICP TTC price filter per *Sacrificing Micro Metrics*, H12–15 CTA) + 4 descriptions (≤ 90 chars). Pin 2–3 variants in **Pos 1**. *Ad Strength* ≠ *Quality Score* — never hype to hit "Excellent".
- **Assets:** ≥ 4 Sitelinks (2 desc lines), 4–6 Callouts, Structured Snippets, Images (`1:1`/`1.91:1`), TTC Price asset, Business Name/Logo.
- ***Message Match*:** `Query → RSA H1 → Landing H1 → Offer → TTC Checkout` (1:1 attention; never homepage). Promos obey **Omnibus `L.112-1-1` (30d min price)** & `authentic-urgency-doctrine.md`.

### 1.5 Bidding Maturity, `2× / 30.4×` Cap & Kill / Improve / Keep

| Verified conv./30d | Strategy (2026) | Forbidden |
| --- | --- | --- |
| **0–14** | Manual CPC or **Max Clicks w/ Max CPC cap** (`≤ viable CPC`) | **eCPC** (dead Mar 2025), Broad, PMax, AI Max, uncapped Traffic |
| **15–29** | **Max Conversions** (no tight tCPA); tROAS unstable | Editing bids every 2d; killing pre-lag |
| **≥ 30** (50+ tROAS) | **tCPA** (real 30d CPA, step −10–15 %) or **tROAS** | Jumps `> +20 %` |

- **Billing trap:** daily budget `B` spends up to **`2 × B`/day**, capped **`30.4 × B`/month**. State Test Card caps as **hard total € + end date**.
- **Test floor:** **≥ 100–200 qualified clicks / 21–30d** (never 5d). Below 100 clicks/30d → **NO-GO Paid Search**.
- **Cadence:** **J+24h** (policy, Display/geo leak, tag live, `2×`) → **Weekly** (search terms + negatives w/ variants, Auto-Apply OFF) → **D30 + 7d lag** (reconcile Stripe/CRM): **Kill** (live tracking bug `< 1h` · `1.5–2× target CPA` or 150–200 clicks w/ 0 conv./`first_success` · D30+lag `CPA > 1.5× BE` post-*Improve*) · **Improve (1 var)** (CTR ok, CVR `< 50 %` → fix landing w/ Diane approval; CPA `1.0–1.5×` → prune losers) · **Keep/Scale** (`CPA ≤ ceiling` → `+15–20 % / 7–14d`; feed winners to `406-sg-seo`).

## 2. Meta Ads & Social Paid 2026 (Andromeda, Creative Testing & Scaling)

### 2.1 Consolidation & Learning Phase
- Target **~50 optimization events/week/ad set**. Consolidate into **≤ 2–3 campaigns**: (1) **Sandbox ABO** (equal test spend); (2) **Production CBO / *Advantage+ Sales/Leads*** (validated winners); (3) **Retargeting CBO** (only if pool `≥ 500–1,000`).
- **Andromeda (2025–2026):** **creative does targeting**. Use **Broad** or **Advantage+ Audience** (suggestions) + **Advantage+ Placements** with native **`4:5` + `9:16`**. **Anti-*Entity ID* trap:** 10 minor edits collapse into one ID — test **genuinely distinct concepts, angles & formats**.
- Exclude active buyers at **Ad Set level**; naming: `[PRODUCT]_[STAGE]_[OBJ]_[CBO/ABO]_[ANGLE]_[DATE]`.

### 2.2 Creative Testing (WIP-3 Compatible)
1. **VoC-first:** mine pains/objections (`DNA Patterns` + 1–2★ competitor reviews); write copy **before** designing.
2. **3N + Content Bricks:** `N1 Stop Scroll` (0–3s) → `N2 Engage` (friction + proof) → `N3 Convert` (clear step + objection relief). Film **1 body** (4–30s) + **3–5 distinct hooks**. Mix **Static**, **UGC/face-cam**, **Product Demo/Screencast**, **Carousel**.
3. **1 `changed_variable` order:** `1. Concept/Angle` → `2. Hook/Format` → `3. Landing/Offer (ABO split)` → `4. Cost Cap vs Lowest Cost`.
4. **Incubation:** **≥ 4–7 full days** & **`1–2× target CPA`/test** (prod: `2–7× CPA/day`); respect **Delayed Attribution** (3–14d). **Pause losers — never delete.**

### 2.3 Creative Diagnostic Matrix & Scaling

| Symptom (≥ 4–7d) | Diagnosis | Single-variable action |
| --- | --- | --- |
| **Hook `< 20 %`** (`3s/imp`) | Weak 0–3s (strong `30–45 %+`) | Keep body; test 3 new hooks |
| **Hook `≥ 25 %` + Hold `< 30 %`** | Clickbait/slow pace (good `40–60 %+`) | Show value by sec 4; cut every 2–3s |
| **Outbound CTR `< 0.8–1 %`** | Unclear angle/CTA (ignore *CTR All*) | Sharper angle + explicit next-step CTA |
| **CTR `≥ 1.5 %` + `LPV/Clicks < 70 %`** | Slow mobile/redirect/CMP | Audit LCP, HTTPS, CMP UX |
| **Good LPV + Low CVR (`< MGD`)** | Broken *Message Match*/offer | Align H1 / test ABO landing |
| **Freq 7–14d `> 3.5` + CTR `-30 %`** | Fatigue (*First-Time Imp.* drop) | Inject 2–3 new concepts in Sandbox |
| **ROAS drops, MER steady** | Signal loss (CMP/ITP/Health) | Check CAPI/`event_id`/EMQ; steer by **MER** |

- **MGD Reverse-Math:** derive max trial/lead cost & CPC from catalog `target CPA` pre-spend. **V-Scale** `+15–20 % / 2–4d`; **H-Scale** duplicate winner (Cost Cap `CPA / +10 % / +20 %`). **BM hygiene:** verified SIRET/VAT, 2FA, Feedback Score `≥ 2/5`, *Strong* profanity filter, EU **DSA Beneficiary/Payer**.

## 3. Clean Retargeting 2026 (Google & Meta)

- **Min pool:** Google `≥ 100` (`≥ 1,000` Demand Gen LAL); Meta `≥ 500–1,000`. Disable below threshold.
- **2 segments:** **Hot (7–14d)** pricing/checkout/trial · **Warm (14–30d)** key pages / ≥ 50 % video (drop 180–365d). Zero extra interest layers.
- **Exclusions:** active buyers via **consented CAPI `Purchase` + lawful CRM suppression** (never URL pixel alone).
- **Frequency Caps:** Display **2–3/day** (exclude apps/games) · YouTube **2–3/week** · Demand Gen has **no native cap** (short 14–30d window, exclude junk channels, 3–5 creatives) · Meta **≤ 1/day** (or `10–20 %` budget; refresh if 7d freq `> 4` warm / `> 6` hot).
- **Copy:** 45–60s demo, top-3 objections, proof, FAQ. **ZERO** *"We saw you!"* or fake urgency.

## 4. Tracking, Consent Mode v2 (CNIL), CAPI & MER

- **Dual-Layer Astro (resolves `shipglows-analytics-audit` conflict):** Layer 1 exempt first-party (`@shipglows/astro-analytics`, `<AnalyticsOptOut />`, `data-sg-checkout` w/ `sg_site/sg_page/sg_src` only; **UTMs locked until `setAnalyticsConsent(true)`**). Layer 2 paid tags (NON-exempt CNIL Art. 82 LIL): requires **symmetric CNIL CMP** (*"Tout refuser"* = *"Tout accepter"*), Privacy Policy + CSP `vercel.json` updates, and **strictly excludes `PrivateLayout.astro`**. **Bridge:** accept → platform `granted` + `setAnalyticsConsent(true)`; refuse → `false` + **0 ad tags / 0 CAPI**.
- **Google Consent Mode v2 — *Basic Mode* default FR/UE:** 4 signals `'denied'` (`ad_storage`, `analytics_storage`, `ad_user_data`, `ad_personalization`); **zero scripts/pings pre-consent or on refusal.** *Advanced Mode* blocked unless legal/DPO + EU sGTM stripping IP. **Enhanced Conversions (SHA-256)** = pseudonymization (requires `ad_user_data: 'granted'`; **banned on health/addiction**).
- **Meta Pixel + CAPI:** CAPI does **NOT** bypass CNIL consent (**0 Pixel & 0 CAPI pre-consent/refusal**). 100 % dedup via shared **`event_id`**, **EMQ `≥ 6–7/10`** (minimized SHA-256). **CRM Custom Audience uploads require explicit opt-in** (CNIL **€3.5M** fine, Dec 2025/Jan 2026).
- **Dual Reporting:** **MER** (`Total Rev / Total Spend`) + **Blended CAC** (Stripe + post-buy survey) drive budget; micro KPIs guide creative.

## 5. Health, Mental Health & Addiction Shield (Claiire, NoCocaine)

- **Google Ads:** (1) *Health in Personalized Advertising*: **NO** remarketing, RLSA, Customer Match, Lookalikes, Audience Expansion, Enhanced Conversions, Display/Demand Gen. Pure keyword Search (`Eligible (limited)`) only (*B2B exception:* healthcare pros on isolated domain/account). (2) *Addiction Services* (NoCocaine): restricted to **6 countries incl. FR**, requiring **Google Healthcare + LegitScript** certification (mutual-help triggers it). **Default NoCocaine = NO-GO Paid Search** (isolated account mandatory if ever tested). Claiire B2C: isolated account, Search only, zero medical claims, calm copy, crisis lines first (3114 / Drogues Info Service).
- **Meta Ads + EU DSA:** ban *Personal Attributes* (`"Are you addicted/depressed?"`), *Negative Self-Perception*, substance visuals, Before/Afters; **18+** on substance offers; 3rd-person tool copy. **Health & Wellness Restrictions / Core Setup (2025–2026) + RGPD Art. 9:** Meta strips/blocks bottom-funnel events; health URLs sent to Meta risk Art. 9 breach + BM ban. **Send ZERO health/addiction URLs, events, or CRM lists to Meta; NEVER cloak.** Prefer SEO, communities, partners, ASO/ASA. **DSA Art. 28(2):** zero minor targeting.

## 6. Test Card v2, Pre-Flight, Rejected Patterns & Scenarios

- **Paid Test Card v2:** `ID/WIP-3` · `offer-gate/pre-gtm/sensitive (y/n)` · `Platform & Campaign` · `Audience/Geo/Exclusions` · `Hypothesis & 1 changed_variable` · `URL+UTM+CMP/CAPI/CMv2` · `Net HT BE CPA, MGD, 2×/30.4× hard cap € + window, Diane OK` · `KPI (Purchase/first_success)` · `KILL/IMPROVE/KEEP + MER`.
- **Google Pre-Flight (12 pts):** gates · Net HT · `≥ 100–200 clicks/21–30d` (`2×/30.4×`) · sensitive check · CMP+CMv2 Basic+`setAnalyticsConsent`+CSP/privacy · 1 primary conv+`gclid`+DDA · Expert+EUR · Display/Partners/Auto-Apply/AI Max OFF · Geo Presence · STAG+brand isolated+negatives w/ variants · RSA+assets+*Message Match* (Omnibus+Diane OK) · signed Card.
- **Meta Pre-Flight (15 pts):** gates · MGD · BM/2FA/Feedback `≥ 2` · CMP fail-closed · CAPI `event_id`/EMQ `≥ 6` · UTMs+MER · Health/Art.9+18+ · DSA Beneficiary/Payeur+zero Personal Attributes/Omnibus · mobile `< 3s` · `≤ 3` campaigns+Advantage+ Placements · `≥ 3` distinct concepts (`4:5`+`9:16`) · buyer exclusions · retargeting `≥ 1k` capped · Test Card `≥ 4–7d` · Diane OK.
- **Rejected 2026 Patterns:** SKAG · BMM · Broad d1 · Display/Partners in Search · PMax/AI Max d1 or w/o Brand Excl. · TOFU Search · `eCPC` · Traffic obj. · blind US negatives · ETA/Similar/GA3/unconsented CallRail · ROI≠ROAS · Meta Interest Layering / €5 ad sets / 1 % LAL split / split placements / Tier-3 Likes / PPE fishing / `Link Clicks` / `snip.ly` / deleting losers · unconsented CAPI or CRM upload · cloaking · Personal Attributes / Before-Afters / creepy retargeting / Omnibus fake promos.
- **Before / After:** *Google (€600/m):* 18 SKAGs + Traffic + Display+Partners → 1 BOFU Search (`€20/d`, `€600` cap, Display/Partners/AI Max OFF, Presence FR, Max Clicks `€2`), 2 STAGs, negatives w/ variants, TTC RSA, DDA + CMv2 Basic. · *Meta (€60/d):* 12×€5 interest/LAL ad sets → Sandbox ABO (`2×€30` Broad, `4:5`+`9:16`, 2 distinct VoC concepts), J+7 MGD/MER. · *Sensitive:* PMax + retargeting + `"Quit cocaine −30 %"` → NoCocaine NO-GO Paid; Claiire B2C Search only, isolated, calm, crisis help first.
- **Pressure Scenarios (`PA-*`):** **`PA-001`** (Ads w/o CMP on Astro → block, enforce Paid-Traffic Consent Extension). **`PA-002`** (`< 100 clicks/30d` or PMax d1 → NO-GO or STAG BOFU). **`PA-003`** (CAPI/CRM "legitimate interest" → block, CNIL €3.5M). **`PA-004`** (NoCocaine/Claiire retargeting/Personal Attributes → block §5). **`PA-005`** (Low ROAS/steady MER J+2 → keep `≥ 4–7d`, steer MER). **`PA-006`** (1-word landing *Message Match* edit → explicit Diane `Before`/`After` prompt).
