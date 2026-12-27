---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: authentic-urgency-doctrine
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
  - skills/references/progressive-clarity-and-agency-contract.md
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - tools/test_authentic_urgency_doctrine_contract.py
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-12-26: add a positive, evidence-backed authentic urgency doctrine across marketing, landing pages, emailing, and conversion editorial copy while keeping strict anti-pressure protection on sensitive health/addiction audiences."
next_review: "2027-06-26"
next_step: "python -m unittest tools.test_authentic_urgency_doctrine_contract"
---

# Authentic Urgency Doctrine

Direct conditional leaf; it chains to no skill-local sibling references.

## Purpose And Scope Boundary

Help marketing, copywriting, landing pages, GTM offer framing, opt-in email sequences, and BOFU conversion articles answer the buyer's genuine *"Why act now instead of later?"* question without manufacturing pressure.

Keep the boundary explicit with `progressive-clarity-and-agency-contract.md`: sensitive in-product UX journeys (permissions, authentication, errors, trial transitions, paywalls, destructive actions, security warnings, and operator approvals) follow progressive clarity without commercial pressure. This leaf governs commercial offers, landing/sales copy, opt-in launch or offer email sequences, and conversion-oriented editorial work. These guardrails govern *our own* commercial practices and offers — they never restrict editorial coverage, analysis, or debunking of manipulative urgency tactics or controversies (`$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`).

## Activation Gate

Load this doctrine only when drafting, auditing, or sequencing conversion copy, landing/sales/offer pages, launch/promo/offer email sequences, GTM offer framing, or BOFU editorial pieces where decision timing matters.

Do not load it for purely informational articles, technical documentation, routine UI microcopy, or non-commercial operational/transactional email.

## Three Legitimate Urgency Levers

### 1. Cost of Status Quo / Cost of Inaction (Intrinsic, Evergreen)

Highlight the concrete, verifiable recurring cost of waiting: lost hours, leaked money, recurring workflow friction, delayed compounding benefit, or real operational risk tied directly to the buyer's pain.

- Ground every figure or consequence in observable reality or transparent math.
- Never invent ROI claims, loss multipliers, or catastrophic fear.
- Works continuously without any promotion, discount, or deadline.

### 2. Situational Buyer Trigger / Readiness Moment (Intrinsic, Contextual)

Connect starting now to a real upcoming moment or cycle in the buyer's business or life—such as a next launch, campaign, client onboarding, seasonal peak, workflow migration, or team ramp-up—so value compounds before that cycle arrives.

- Pair the trigger with a low-friction first step when buyer awareness is still early.
- Keep the framing relevant to the buyer's own calendar rather than imposing an artificial one.

### 3. Real, Verifiable, Kept Offer Window (Commercial / Operational Scarcity)

Use commercial or capacity scarcity only when backed by governed business/catalog truth (`commercial-offer-catalog.md`, `gtm.md`, `claim-register.md`) and strictly honored after expiry:

- **Bounded pilot or cohort capacity:** a genuine human onboarding, support, or pilot slot limit with a stated operational reason.
- **Real dated launch, founding price, or seasonal promotion:** an explicit end date and timezone, a real price or term change afterward, and strict enforcement (never resetting evergreen timers, never recycled "last chance" extensions, never fake anchor prices).
- **Real product or external calendar milestone:** a verified trial end date, a transparently announced price change, or a real regulatory/calendar deadline.

Every commercial window must explicitly state four facts:

1. the exact boundary (date + timezone, or real slot basis);
2. why the boundary exists;
3. what changes once it passes;
4. what valid option remains afterward.

## Sensitive-Domain Strict Rule

For health, mental-health, psychology, addiction-recovery, or vulnerable-audience brands (including Claiire, NoCocaine, and any trust-sensitive domain):

- **Forbidden:** promotional urgency, countdown timers, expiring discounts, limited-spot sales pressure, FOMO framing, or fear/guilt about delaying action.
- **Permitted:** calm, empathetic clarity about the person's own readiness moment and the gentle, non-dramatic reality of postponing support—always preserving full agency, safe deferral, and immediate non-commercial help first on danger or emergency surfaces.
- Factual administrative or trial dates may be stated calmly with exact dates and remaining options, never as a persuasive hook.

## Forbidden Patterns And Claim Safety

Hard ban on:

- fake or resetting evergreen countdown timers;
- invented stock, cohort, or seat scarcity;
- unkept or repeatedly extended deadlines;
- fake strikethrough or inflated anchor pricing;
- guilt, shame, fear, or FOMO coercion;
- cliché hype filler (e.g., *"Act now before it's too late"*, *"Ne manquez pas cette opportunité unique"*).

Treat every urgency statement as a verifiable claim (`claim type: urgency` in landing Claim/Proof Ledgers, aligned with `claim-register.md` and `commercial-offer-catalog.md`). When a commercial window lacks governed proof, mark it `needs proof` or `claim mismatch` and fall back to Lever 1, Lever 2, or omit urgency altogether.

## Pressure Scenarios

- **`AU-001` (Evergreen SaaS offer without promo):** Build urgency using Lever 1 (cost of status quo) and Lever 2 (buyer cycle trigger) grounded in verified pain and workflow truth; do not invent a discount or seat cap.
- **`AU-002` (Governed founding pilot or dated launch):** State the exact slot cap or end date with timezone, the operational reason, the exact post-expiry transition, and the honest fallback option; enforce the boundary when reached.
- **`AU-003` (Unverified or recurring fake deadline):** A draft claims *"Ends Sunday!"* or *"Only 3 spots left"* without governed truth or with a resetting timer. Flag `needs proof` or `claim mismatch`, then replace with honest Lever 1/2 framing or omit urgency.
- **`AU-004` (Sensitive health/addiction brand such as Claiire or NoCocaine):** Reject promotional urgency, countdowns, scarcity, and FOMO; preserve calm, empathetic readiness clarity, full agency, safe deferral, and immediate help first where safety applies.
- **`AU-005` (Opt-in launch/offer email sequence):** Declare the sequence trigger, use either a real dated window (with timezone) or an evergreen cost-of-inaction arc, stop cleanly on conversion or opt-out, and avoid guilt-tripping follow-ups.
