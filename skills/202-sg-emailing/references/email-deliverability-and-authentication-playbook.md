---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.1"
project: ShipGlows
created: "2026-08-07"
updated: "2026-12-19"
status: active
source_skill: 202-sg-emailing
scope: email-deliverability-and-authentication
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/202-sg-emailing/references/accessible-email-technical-playbook.md
  - skills/202-sg-emailing/references/resend-agent-integration-playbook.md
  - skills/references/documentation-freshness-gate.md
depends_on: []
supersedes: []
evidence:
  - "RFC 9989, Domain-based Message Authentication, Reporting, and Conformance (DMARC): https://www.rfc-editor.org/rfc/rfc9989.html"
  - "RFC 9990, DMARC Aggregate Reporting: https://www.rfc-editor.org/rfc/rfc9990.html"
  - "RFC 9991, DMARC Failure Reporting: https://www.rfc-editor.org/rfc/rfc9991.html"
  - "Resend, The New DMARC is Here, 2026-07-17: https://resend.com/blog/the-new-dmarc-is-here"
next_review: "2027-02-07"
next_step: "/103-sg-verify email deliverability and authentication"
---

# Email Deliverability And Authentication Playbook

Provider-neutral contract for sending identity, authentication, reputation, compliance, and deliverability. Copy and markup live in the writing/technical playbooks. DNS, domain policy, suppressions, and production sends require explicit operator authorization.

## Freshness And Authority

Apply `skills/references/documentation-freshness-gate.md` before changing integrations, DNS, auth policy, webhooks, or sending config. Order: (1) IETF/RFC specs, (2) official provider docs, (3) local DNS/domain/app/provider config, (4) observed verification, headers, reports, and events.

2026 DMARC specs: [RFC 9989](https://www.rfc-editor.org/rfc/rfc9989.html), [RFC 9990](https://www.rfc-editor.org/rfc/rfc9990.html), [RFC 9991](https://www.rfc-editor.org/rfc/rfc9991.html). Secondary guide: [Resend explanation](https://resend.com/blog/the-new-dmarc-is-here).

## Sending Identity Inventory

Before DNS or send changes: map every `From`, envelope sender, DKIM domain, sending subdomain, provider, app, automation, and third-party sender; separate transactional, lifecycle, broadcast, support, and machine mail; record owner/purpose, consent basis, suppression/unsubscribe, retention, complaint handling, and emergency rollback/access owner. Never tighten policy with unexplained legitimate sources.

## Authentication Baseline

- Narrow SPF for real envelope-sending hosts; avoid duplicate records or bloated includes.
- Strong DKIM keys with documented selector ownership and planned rotation.
- Align visible `From` with SPF or DKIM for DMARC (prefer DKIM for multi-provider durability).
- Split product streams by subdomain only when ownership, reputation, risk, or rollback differ.
- Confirm authoritative DNS, provider checks, and authentication results on received mail (green dashboards alone are insufficient).

## DMARC 2026 Contract

RFC 9989 replaces the PSL with bounded DNS Tree Walk discovery:

- treat `pct` as historic, not a fractional rollout lever;
- use monitoring/policy semantics supported by actual receivers and providers;
- set `np=reject` only after confirming non-existent subdomains carry no legitimate sender;
- keep `psd` for public-suffix or org-boundary cases only;
- keep `rua` aggregate reports; treat `ruf` failure reports as sensitive (privacy/authorization);
- drop reliance on removed `rf`/`ri` controls.

Existing records are not automatically wrong; evaluate receiver adoption, provider docs, and reports before migrating.

## Safe Enforcement Rollout

1. Inventory legitimate sources and owners.
2. Enable SPF/DKIM; prove alignment on received messages.
3. Monitor and gather representative aggregate reports.
4. Fix unknown, misaligned, forwarded, and intermittent sources.
5. Move to quarantine, then reject, with operator-approved observation window, rollback trigger, and incident owner.
6. Continue report review after enforcement. Never promise fixed durations or rush to `reject` from dashboards alone.

## Deliverability Operations

- Require explicit consent and truthful sender identity; honor unsubscribe/preferences and suppress opt-outs, complaints, and hard bounces promptly.
- Ban purchased, scraped, or unverified lists and deceptive tactics.
- Monitor delivery, bounce, complaint, deferral, block, and unsubscribe events per stream/provider.
- Verify webhook signatures, retries, idempotency, ordering assumptions, redaction, and retention.
- Warm/migrate traffic gradually; diagnose content, auth, reputation, and receiver factors before blaming one cause.

## Release Evidence

Record without secrets or recipient data: domain/subdomain and mail class; redacted SPF, DKIM selector, DMARC summary; provider verification state/timestamp; sampled auth verdicts; aggregate-report window and unexplained sources; suppression/complaint/bounce/unsubscribe tests; rollout stage, limits, rollback trigger, and owner.

## Validation

```bash
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/email-deliverability-and-authentication-playbook.md
rg -n "RFC 9989|RFC 9990|RFC 9991|SPF|DKIM|DMARC|pct|np=reject|rua|authorization|Release Evidence" skills/202-sg-emailing/references/email-deliverability-and-authentication-playbook.md
```
