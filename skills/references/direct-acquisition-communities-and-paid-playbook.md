---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-08"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: direct-acquisition-communities-and-paid-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/202-sg-emailing/SKILL.md
  - skills/references/operator-roles/traffic-manager.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/portfolio-commercial-catalog-contract.md
  - skills/references/paid-acquisition-google-meta-retargeting-playbook.md
  - skills/references/launches-organic-and-partnerships-playbook.md
  - shipglows_data/business/affiliate-programs.md
depends_on: []
supersedes: []
evidence:
  - "Operator choice O1 2026-12-08: separate conditional playbook covering ethical 1-to-1 prospecting, community launches/seeding, referral/affiliate loops, and paid acquisition test cards + landing readiness."
next_review: "2027-06-08"
next_step: "python -m unittest tools.test_acquisition_outreach_playbooks_contract"
---

# Direct Acquisition, Communities And Paid Playbook

Direct conditional leaf; it chains to no skill-local sibling references. Load only when GTM or traffic arbitration covers ethical 1-to-1 prospecting (DM/email), community launches/seeding, referral/affiliate loops, or paid acquisition test cards and landing readiness.

## Prerequisites & External-Action Boundary

- Enforce the Offer-Before-Growth (`$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`, `offer-gate: incomplete (soft-blocked)` if 7 Offer pillars or AI-compounding thesis are missing) and Pre-GTM (`$SHIPGLOWS_ROOT/skills/references/pre-gtm-launch-readiness-gate.md`, `pre-gtm: ready` or explicit operator override for a bounded pilot) gates before launching outbound batches, community pushes, referral incentives, or ad spend.
- **Human-only sends, posts, and spend**: agents qualify ICP lists, draft outreach or community copy, audit landing/tracking readiness, and build paid test cards; humans send every direct message/email, publish community threads, and authorize any ad spend or payout.

## 1. Ethical 1-to-1 Prospecting (Warm & Cold DM/Email)

Keep manual 1-to-1 prospecting strictly separate from automated or broadcast email sequences (which belong to `202-sg-emailing`):

- **Warm triggers before cold outreach**: prioritize waitlist users, content/tool engagers, explicit problem posters, active trial users, or warm introductions before initiating cold contacts.
- **Claim & anti-slop discipline**: every statement must conform to `shipglows_data/editorial/claim-register.md` and `$SHIPGLOWS_ROOT/skills/references/editorial-anti-slop-contract.md` (zero fabricated metrics, fake urgency, or unproven promises).
- **FR/EU RGPD & consent posture** (operational guardrail, not formal legal advice): unsolicited commercial B2C emailing without prior explicit opt-in is prohibited; B2B prospecting requires clear professional relevance to the recipient's role, truthful sender identity, and an immediate opt-out path.
- **Manual batch craft**: work in small hand-qualified ICP batches (10–25 contacts), anchor each message in one verifiable context cue, ask one low-friction question or CTA, cap at most 1 polite follow-up unless engaged, stop immediately on opt-out, and never deploy auto-DM or cold-blast bots.

## 2. Community Launches & Seeding

Surfaces: Reddit, Slack/Discord groups, Indie Hackers, Hacker News, and specialized FR/EN vertical forums.

- **Value-first seeding**: study community norms and moderation rules first; contribute helpful answers and domain feedback before ever sharing a product link. For structured organic launch calendars and co-marketing partnerships, load `$SHIPGLOWS_ROOT/skills/references/launches-organic-and-partnerships-playbook.md`.
- **Transparent founder identity**: disclose authorship plainly (`"I built..."`, real scope and limits); **zero astroturfing, disguised sockpuppet recommendations, or fake engagement**.
- **Sensitive-domain care**: in health, mental-health, or addiction communities (such as Claiire or NoCocaine), uphold heightened empathy, strict factual honesty, and non-predatory tone with zero aggressive conversion pressure.
- **Feedback loop**: extract recurring objections, exact user wording, and feature gaps from thread replies into `shipglows_data/business/gtm.md` and landing copy.

## 3. Referral & Affiliate Loops

- **Activation prerequisite**: require verified **activation / `first_success`** and retention signals before promoting referral loops (referrals amplify genuine value; they never fix weak onboarding).
- **Peak-value invitation**: trigger referral shares right after a verified user milestone with clean tracked URLs, honest pre-filled yet editable share copy, and reward economics aligned with `portfolio-commercial-catalog-contract.md`.
- **Partner & affiliate execution**: combine affiliate onboarding with the Micro-Creators Acquisition Protocol (`offer-and-gtm-growth-doctrine.md` warm-up -> personalized DM -> dedicated tracked link); log every program, commission model, and mandatory public disclosure in `shipglows_data/business/affiliate-programs.md` (never storing credentials, tokens, or tax details).
- **Attribution & abuse control**: enforce server-authoritative attribution and refund/cancellation clawbacks before crediting payouts or rewards.

## 4. Paid Acquisition Test Cards & Landing Readiness Guardrails

Apply a hard pre-flight check before authorizing €1 of media budget (load `$SHIPGLOWS_ROOT/skills/references/paid-acquisition-google-meta-retargeting-playbook.md` for Google Search, Meta, and retargeting structure, bidding, creative hygiene, and spend caps):

1. **Landing readiness**: `offer-gate` + `pre-gtm: ready`, exact ad-to-headline message match, fast mobile layout, visible trust/legal disclosures, and verified checkout/signup flow.
2. **Tracking & unit economics**: live consent-gated attribution (`UTM -> signup -> first_success -> purchase`) with zero PII leaks, plus an explicit target CPA ceiling anchored in real catalog pricing (never invented ROAS benchmarks).
3. **Mandatory Paid Test Card** (required for every paid bet):
   - **Channel & placement**: platform, format, bidding objective;
   - **Audience & locale**: exact ICP targeting + geo/language;
   - **Hypothesis & 1 `changed_variable`**: creative angle, hook, audience, or landing variant;
   - **Hard spend cap & window**: exact max budget and duration (**requires explicit operator spend approval**);
   - **Landing URL + UTM template**: exact destination and attribution parameters;
   - **Primary conversion KPI**: activation or purchase metric (never impressions/clicks alone);
   - **Stop-loss thresholds**: pre-committed **Kill / Improve / Keep** triggers.

## 5. WIP-3, Kill / Improve / Keep & Proven-Winner Automation

- Enforce the **WIP-3** ceiling (`max 3 active` parallel experiments): use the ContentGlows `contentglows` MCP cockpit by default when applicable, or `shipglows_data/business/gtm.md` (`## Experiments`) for non-editorial outbound, community, referral, and paid tests without duplicating trackers.
- Judge tests strictly on observed activation/conversion (`impressions/clicks != conversion`; `missing data != 0`), record explicit **Kill / Improve / Keep** decisions, and **automate proven winners ONLY** — never automate unproven prospecting scripts, community replies, or unvalidated ad spend.
