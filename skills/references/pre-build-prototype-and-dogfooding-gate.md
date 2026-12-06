---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-06"
updated: "2026-12-06"
status: active
source_skill: 900-shipglows-core
scope: pre-build-prototype-and-dogfooding-gate
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/references/build-greenfield-route.md
  - skills/001-sg-build/references/build-readiness-route.md
  - skills/001-sg-build/references/build-delivery-route.md
  - skills/006-sg-design/references/design-lifecycle-routing.md
  - skills/008-sg-customer/references/customer-flow-playbook.md
  - skills/references/entrypoint-routing.md
  - skills/references/interface-voice-and-care.md
  - skills/references/owasp-application-security-awareness.md
depends_on: []
supersedes: []
evidence:
  - "Operator choices 2026-12-06 (1A + 2A + 3A): enforce Real Copy before build, lightweight prototype validation, milestone dogfooding, and stage-aligned security checkpoints."
next_review: "2027-06-06"
next_step: "python -m unittest tools.test_marketing_gtm_playbook_integration_contract"
---

# Pre-Build Prototype And Dogfooding Gate

Direct conditional leaf; it chains to no skill-local sibling references.

## Conditional Activation

Load for **greenfield product builds**, **new core customer journeys or onboarding flows**, **commercial landing/conversion surfaces**, or **major user-facing product milestones**. Skip for pure backend/infra refactors or bounded bugfixes.

## 1. Real Copy Before Build (Anti-Lorem Gate)

Before freezing UI/UX design or an implementation spec (`100-sg-spec`), critical user-facing surfaces (headlines, value promise, CTAs, onboarding steps, primary states, empty states, and key error/recovery copy) must use **real product copy** grounded in `shipglows_data/business/business.md`, `gtm.md`, `branding/branding.md`, and `skills/references/interface-voice-and-care.md` — or explicitly tagged claim-safe placeholders when evidence is pending.

- Reject generic `Lorem ipsum`, vague AI buzzwords, or feature-dump labels as build inputs for conversion or activation flows.

## 2. Lightweight Prototype Validation (Soft Explicit Lock)

Before committing heavy engineering build effort to an unvalidated offer or core workflow:

- Pair a **mini visual identity** (name, voice, palette, typography) with **real copy** across the critical conversion and onboarding-to-first-value screens in a lightweight clickable/visual prototype.
- Validate comprehension, buyer appeal, and clarity before freezing `100-sg-spec`, and attach the validated prototype context so build agents preserve the exact intended product promise and UX hierarchy.
- **Soft explicit lock**: if real copy or prototype validation is missing for an unvalidated commercial flow, report `pre-build-prototype: incomplete (soft-blocked)` with the exact gap; proceed without a prototype only on explicit operator override (e.g., internal tool or already-validated pattern).

## 3. Milestone Dogfooding Gate

At the end of meaningful user-facing build milestones — and before opening a subsequent milestone or public GTM — run a real **dogfooding** pass:

- Exercise the actual value loop end-to-end as a real user (fresh account and realistic data where applicable), not just unit tests or isolated component renders.
- Capture real UX, onboarding, latency, or copy friction and route findings to `008-sg-customer`, `003-sg-bug`, or `100-sg-spec` before scaling scope or traffic.

## 4. Stage-Aligned Security Checkpoints

Complement diff-level security checks (`skills/references/owasp-application-security-awareness.md`, `tools/security_pattern_probe.py`) with product-stage security verification at each major milestone, never deferring security solely to launch day:

- **Alpha / Dogfood milestone**: authentication boundaries, tenant/ownership isolation, secret hygiene, and safe error redaction.
- **Payment / Commerce milestone**: server-authoritative pricing/entitlements, webhook signature verification, idempotency, and refund/revoke integrity.
- **Pre-GTM public milestone**: rate limiting / abuse controls, RGPD/consent enforcement, production environment/secret separation, and public claim/privacy boundaries.
