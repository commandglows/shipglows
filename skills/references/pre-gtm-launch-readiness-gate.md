---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-06"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: pre-gtm-launch-readiness-gate
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/004-sg-deploy/references/release-confidence-workflow.md
  - skills/004-sg-deploy/references/release-proof-routing.md
  - skills/009-sg-marketing/SKILL.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/008-sg-customer/references/onboarding-playbook.md
  - skills/001-sg-build/references/build-delivery-route.md
  - skills/references/operator-roles/traffic-manager.md
  - skills/references/sentry-observability.md
  - skills/references/clean-funnels-and-ethical-cro-playbook.md
  - skills/references/launches-organic-and-partnerships-playbook.md
  - shipglows_data/workflow/playbooks/digital-product-commerce-launch-playbook.md
  - shipglows_data/workflow/playbooks/stripe-payments-commerce-playbook.md
  - shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md
  - shipglows_data/workflow/playbooks/site-launch-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Operator choices 2026-12-06 (1A + 2A + 3A): unify pre-GTM payment, clean-slate customer smoke test, funnel analytics, and Sentry readiness before sending acquisition traffic."
next_review: "2027-06-06"
next_step: "python -m unittest tools.test_marketing_gtm_playbook_integration_contract"
---

# Pre-GTM Launch Readiness Gate

Direct conditional leaf; it chains to no skill-local sibling references.

## Conditional Activation

Load **ONLY** when a release or GTM audit involves:

- a **first public launch**;
- a **pricing, checkout, payment, webhook, or entitlement change**;
- **before opening acquisition traffic** (ads, outreach, micro-creator links, launch campaigns).

Do not load this gate for routine internal deploys, non-commercial bugfixes, or maintenance releases.

## Five Pre-GTM Readiness Pillars

Coordinate existing canonical playbooks without duplicating their procedures:

1. **Offer, Claims & Legal Coherence**: verify live landing, pricing, and checkout copy match the 7 Offer components, `shipglows_data/business/commercial-offer-catalog.md` (`portfolio-commercial-catalog-contract.md`), `shipglows_data/editorial/claim-register.md`, and applicable legal/RGPD/CGV/consent disclosures (load `clean-funnels-and-ethical-cro-playbook.md` for funnel/checkout CRO checks and `launches-organic-and-partnerships-playbook.md` for coordinated launch readiness).
2. **Real Payment & Fulfillment Proof**: follow `shipglows_data/workflow/playbooks/digital-product-commerce-launch-playbook.md` and `shipglows_data/workflow/playbooks/stripe-payments-commerce-playbook.md`. Verify hosted checkout (Stripe Managed Payments where applicable), live webhooks, server-authoritative entitlement grant/deny, refund/cancellation recovery, and transactional email delivery. Mocked tests or a checkout redirect page alone never prove payment readiness.
3. **Clean-Slate Real Customer Smoke Test**: walk the full journey as a brand-new customer: landing -> fresh signup/auth -> **first success / core value** (`008-sg-customer` onboarding truth) -> real or controlled payment -> delivered access/fulfillment -> support/recovery path. Obtain explicit operator approval before executing any live production charge, email send, or production data mutation.
4. **Live Analytics & Funnel Verification**: follow `shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md`. Verify consent gating, UTM/referral attribution, and live event firing across the funnel (`acquisition -> activation/first_success -> conversion/purchase`) without PII leaks or duplicate events. On Astro sites, run `shipglows-analytics-audit site <repo>` to verify `@shipglows/astro-analytics`, `<AnalyticsOptOut />`, CSP `connect-src` allowing `https://api.contentglows.com`, zero `onthe.io` / `/a/s.js` / duplicate `@vercel/analytics`, and `data-sg-checkout` attribution (UTMs reserved for consent mode). When newsletter signup or archive capture is active on an Astro site, also run `shipglows-email-audit site <repo> --live` to confirm `@shipglows/astro-email`, fail-closed Turnstile gating, CSP3 compatibility (`https://www.commandglows.com` and `https://challenges.cloudflare.com`), and central CORS readiness.
5. **Observability, Runtime & Indexation Readiness**: follow `skills/references/sentry-observability.md` and `shipglows_data/workflow/playbooks/production-health-and-operations-playbook.md` to confirm live Sentry event capture, commit/release SHA correlation, critical monitors/alerts, production secret hygiene, and multi-tenant isolation. For indexable web surfaces, also verify canonical/sitemap/robots readiness via `shipglows_data/workflow/playbooks/site-launch-playbook.md` (`406-sg-seo launch`).

## Verdict Semantics (Soft Explicit Lock)

Report one explicit status:

- `pre-gtm: ready` — all applicable pillars are verified with observed production/hosted evidence.
- `pre-gtm: incomplete (soft-blocked)` — one or more pillars remain unverified; list exact missing proofs and concrete owner routes (`004-sg-deploy`, `009-sg-marketing gtm`, `406-sg-seo launch`, `008-sg-customer onboarding`, `107-sg-test`).

Do not declare a product ready for public launch or acquisition traffic while `pre-gtm: incomplete (soft-blocked)`, unless the operator explicitly overrides the lock for a bounded pilot, private beta, or soft launch.
