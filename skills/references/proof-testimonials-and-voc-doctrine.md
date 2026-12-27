---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: proof-testimonials-and-voc-doctrine
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/references/copywriting-audit-playbook.md
  - skills/009-sg-marketing/references/copy-audit-playbook.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/009-sg-marketing/references/market-study-playbook.md
  - skills/references/landing-page-copywriting-framework.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/008-sg-customer/references/onboarding-playbook.md
  - skills/references/source-intake-classification.md
  - skills/references/user-profiling-and-intake-contract.md
  - skills/references/product-feedback-triage.md
  - tools/test_proof_testimonials_and_voc_doctrine_contract.py
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-12-27 (Lot 1): adopt a positive, claim-safe doctrine for proof architecture, ethical testimonial collection, launch-stage replacement proofs, and anonymized Voice of Customer (VoC) capture/reinjection; on sensitive health/mental-health/addiction brands, forbid intrusive solicitation and allow only strictly voluntary, explicitly consented, anonymized/pseudonymized testimonials alongside method, product, and privacy-transparency proofs."
next_review: "2027-06-27"
next_step: "python -m unittest tools.test_proof_testimonials_and_voc_doctrine_contract"
---

# Proof, Testimonials, And Voice Of Customer (VoC) Doctrine

Direct conditional leaf; it chains to no skill-local sibling references.

## Purpose And Scope Boundary

Provide a positive, evidence-backed system for designing proof architecture, collecting ethical testimonials, substituting honest launch-stage proof before customer reviews exist, and capturing/reinjecting real Voice of Customer (VoC) language without exposing personal data or inventing claims.

Preserve clean boundaries with neighboring shared contracts:

- `landing-page-copywriting-framework.md` owns section order, repetition ledgers, Claim/Proof Ledgers, and CTA progression on landing, sales, or offer pages.
- `offer-and-gtm-growth-doctrine.md` owns the 7 Offer components, bounded pilot framing, and channel/experiment sequencing.
- `source-intake-classification.md` owns external marketplace, review-platform, and community source intake rules.
- `product-feedback-triage.md` owns per-product stored feedback moderation and roadmap triage without printing author identities.
- `user-profiling-and-intake-contract.md` owns anonymous structured profile distributions (`profileIntakes`).
- `authentic-urgency-doctrine.md` owns legitimate timing and scarcity levers.
- `controversial-and-underground-topics-doctrine.md` confirms these proof and testimonial rules govern *our own* offers and claims, never restricting editorial coverage, analysis, or debunking of fabricated proof, manipulative tactics, or controversies.

## Activation Gate

Load this doctrine when designing, drafting, enriching, or auditing:

- proof architecture, trust placement, or objection-to-proof mapping;
- testimonial collection triggers, interview questions, consent, or attribution;
- launch-stage proof strategy when customer testimonials do not yet exist;
- VoC capture, extraction, or wording reinjection across marketing, landing pages, editorial BOFU content, onboarding, or opt-in email sequences.

Do not load it for purely technical documentation, internal engineering tasks, or non-commercial operational/transactional email.

## 1. Positive Proof Architecture

### Proof Strength Hierarchy

Select the strongest verified proof available instead of padding pages with weak praise:

1. **Verified Before/After & Specific Lived Result:** concrete starting point, action taken, and observable outcome backed by verifiable context or provenance.
2. **Direct Product Proof (Show, Don't Tell):** unretouched screenshot, short real workflow demo, interactive preview, or reproducible output showing the mechanism working.
3. **Contextual Peer / ICP Testimonial:** authentic quote from a matching buyer segment explaining the specific friction solved, hesitation overcome, or practical value gained.
4. **Method, Craft & Transparency Proof:** clear explanation of how the product works, cited independent/domain sources, clear fit/non-fit boundaries, and visible maintenance or changelog rigor.
5. **Generic Praise (Weakest):** vague compliments (*"Great app!"*, *"Love it!"*) that do not answer a buyer doubt—avoid relying on these alone.

### Objection-to-Proof Mapping & Proximity

- Pair each material buyer objection or risky claim with the proof type that actually resolves that doubt (mechanism doubt -> live demo or walkthrough; trust/risk doubt -> verified guarantee, safe trial, or privacy transparency; fit doubt -> ICP peer example or explicit "who this is for / not for").
- Place proof directly beside the claim or decision point it supports so readers never have to hunt for evidence at the bottom of the page; do not hide proof solely inside an isolated testimonial wall.
- Qualify representativeness honestly: label single stories, pilot cohorts, and illustrative examples clearly, and never extrapolate one quote into an unverified performance promise.

## 2. Ethical Testimonial Collection (Triggers, Questions & Consent)

### High-Signal Trigger Moments

Ask at moments where genuine value was just experienced—never cold, and never during friction:

- immediately after an observable `first success` milestone;
- right after a positive support resolution or a spontaneous user compliment;
- upon reaching a meaningful repeat-usage milestone or completing a bounded pilot.

Never trigger testimonial asks on error screens, blocked permissions, billing disputes, failed flows, or vulnerable moments.

### High-Signal Question Set

Prefer 4–5 concrete, lived-experience prompts over generic *"Leave us a review"* asks:

1. **Before:** What situation, friction, or goal pushed you to look for a solution?
2. **Hesitation / alternative:** What almost held you back, or what were you using before?
3. **Turning-point result:** Which specific moment or concrete change showed you it worked?
4. **Peer recommendation:** Who would you recommend this to, and how would you describe it in one sentence?
5. **Honest improvement:** What is one thing we could still make clearer or better?

### Explicit Consent, Attribution & Privacy Rules

- Require explicit opt-in consent stating the **exact publication surfaces** (website, landing page, email, social) and the **exact attribution mode** (full name + role, first name + context, or anonymized/pseudonymized).
- Never republish support tickets, direct messages, emails, or stored feedback comments without explicit publication permission.
- Preserve meaning verbatim: minor spelling or clarity tightening may not exaggerate outcomes, remove caveats, or invent numbers.
- Provide an easy withdrawal/removal path and honor takedown requests promptly.
- Never condition access, support priority, refunds, or entitlements on leaving a positive testimonial (no review-gating).

## 3. Launch-Stage Replacement Proofs (Zero Testimonials Yet)

When a product launches without customer testimonials, build immediate credibility using five honest substitutes rather than waiting passively or fabricating reviews:

1. **Live / Interactive Product Proof:** contextual live preview, short unretouched walkthrough, sample artifact, or reproducible output demonstrating the core outcome.
2. **Bounded Pilot / Founding Case Study:** a tightly scoped pilot with 3–5 matching ICP users (free or discounted per `offer-and-gtm-growth-doctrine.md`) designed to produce documented, verifiable lived outcomes.
3. **Verifiable Mechanism & Transparency:** clear step-by-step explanation of how the product works, honest fit/non-fit boundaries, domain background, and a visible changelog or roadmap.
4. **Verified Risk Reversal & Safe Trial:** transparent free tier, honest trial, or operator-approved refund policy with no hidden traps (never invent unverified guarantees).
5. **Independent / Domain Evidence:** cited public studies, standards, or benchmarks—explicitly separated from claims about the product's own outcomes.

## 4. Voice Of Customer (VoC) Capture & Reinjection

### Approved Capture Sources

Capture authentic customer phrasing only from authorized, compliant sources:

- anonymized support threads and onboarding check-ins;
- anonymized summaries from `@shipglows/feedback-convex` triaged via `product-feedback-triage.md` (no author IDs or PII);
- anonymous structured choice distributions (`profileIntakes`) per `user-profiling-and-intake-contract.md` (choice IDs only, never free text);
- external and competitor feedback surfaces (AppSumo, Trustpilot, G2, Capterra, Play Store/App Store, public community threads) handled under `source-intake-classification.md`.

### Structured VoC Extraction Lens (4 Buckets)

Organize captured signals into four reusable buckets:

1. **Pain phrases:** exact words describing recurring friction, cost, or frustration.
2. **Desired outcomes:** how buyers describe the concrete relief or end state they want.
3. **Objections & anxieties:** hesitations, trust fears, switching friction, and perceived risks.
4. **Triggers & alternatives:** what prompted the search now, and what status-quo or competing tools they compare against.

### Safe Reinjection & Verification Rules

- Reinject authentic customer wording naturally into headlines, subheads, objection answers, comparisons, BOFU articles, onboarding guidance, and opt-in emails so copy matches how real buyers think.
- **Strict fact separation:** treat customer wording as qualitative signal and vocabulary—never as verified product truth, statistical prevalence, or performance proof. Cross-check every factual claim against governed contracts and `claim-register.md`.
- **Strict PII hygiene:** keep names, emails, account IDs, raw private threads, and identifying personal stories out of shared repos, public docs, analytics events, and templates. Store only anonymized phrasing patterns or explicitly consented, approved excerpts.

## 5. Sensitive-Domain Strict Rule (Health, Mental Health, Addiction, Vulnerable Audiences)

For health, mental-health, psychology, addiction-recovery, or vulnerable-audience brands (including Claiire, NoCocaine, and any trust-sensitive domain):

- **Forbidden:** proactive or intrusive testimonial asks during vulnerable moments, crises, or relapses; gamification, discounts, or financial incentives in exchange for personal stories; framing lived stories as medical proof, guaranteed outcomes, or cures.
- **Default proof posture:** lead with **method proof** (cited scientific/clinical/domain sources), **product proof** (calm, transparent preview of how the tool helps), and **privacy/ethics transparency** (clear data boundaries and user agency).
- **Permitted testimonials:** **strictly voluntary, explicitly consented, and anonymized/pseudonymized** stories only, with an effortless withdrawal path and calm framing that preserves dignity and avoids shame, fear, or pressure.

## 6. Forbidden Patterns And Claim Safety

Hard ban on:

- fabricated, synthetic, or AI-generated testimonials and reviews;
- stock-photo personas, invented names, fake user counts, or fabricated ratings;
- inflating or editing a customer quote beyond what the author meant;
- publishing support messages, DMs, or feedback entries without explicit consent;
- review-gating (filtering out unhappy users before asking for public reviews);
- copying competitor reviews, phrasing, or claims as if they belonged to our product.

Whenever a proof slot or claim lacks verified evidence or explicit consent, mark it `needs proof` or `claim mismatch`, leave it out or use a transparent placeholder, and fall back to honest launch-stage replacement proofs.

## Pressure Scenarios

- **`PTV-001` (Launch with zero testimonials):** Avoid invented reviews or empty *"Coming soon"* walls; assemble Live Product Proof, a bounded ICP pilot offer, transparent mechanism/non-fit framing, verified safe trial terms, and clearly separated domain evidence.
- **`PTV-002` (Cold generic ask & isolated testimonial wall):** Replace cold *"Leave a review"* popups and bottom-of-page walls of generic praise with a post-`first success` trigger using the 4–5 lived-experience questions, placing each approved proof directly beside the objection or claim it resolves.
- **`PTV-003` (VoC reinjection without PII or claim drift):** Extract Pain phrases, Desired outcomes, Objections & anxieties, and Triggers & alternatives from authorized anonymized sources; scrub all PII, keep phrasing distinct from verified product metrics, and cross-check factual promises against `claim-register.md`.
- **`PTV-004` (Sensitive health/addiction brand such as Claiire or NoCocaine):** Reject intrusive or incentivized asks and guaranteed-recovery framing; lead with method, product, and privacy-transparency proofs, permitting only strictly voluntary, explicitly consented, anonymized/pseudonymized stories with simple withdrawal.
- **`PTV-005` (Support praise quoted without consent or exaggerated):** Refuse to publish a private support ticket or inflate a modest quote into a headline metric; flag `needs proof` / consent missing until explicit surface-and-attribution opt-in is recorded, keeping meaning verbatim.
