---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-07"
updated: "2026-12-27"
status: active
source_skill: 202-sg-emailing
scope: cross-skill-email-routing
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/001-sg-build/SKILL.md
  - skills/006-sg-design/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/004-sg-deploy/SKILL.md
  - skills/103-sg-verify/SKILL.md
  - skills/107-sg-test/SKILL.md
  - skills/305-sg-init/SKILL.md
  - skills/109-sg-auth-debug/SKILL.md
  - skills/references/lifecycle-and-conversion-email-sequences-doctrine.md
  - skills/202-sg-emailing/references/editorial-newsletters-and-cadences-playbook.md
  - skills/202-sg-emailing/references/segmentation-lead-magnets-and-rgpd-optin-playbook.md
  - skills/202-sg-emailing/references/subjects-preheaders-and-ethical-copy-playbook.md
  - skills/202-sg-emailing/references/deliverability-operations-and-hygiene-2026-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-08-07: connect email playbooks conditionally across ShipGlows skills without loading the full corpus for every email-adjacent task."
next_review: "2027-02-07"
next_step: "/103-sg-verify cross-skill email routing"
---

# Email Work Routing

## Purpose

Select the minimal email references across métiers; load only when work creates, changes, audits, tests, deploys, or operates an email surface (an email address alone does not trigger it). `202-sg-emailing` owns the contract; active métiers keep ownership of their outcome.

## Selection Matrix

All paths resolve from `$SHIPGLOWS_ROOT/skills/202-sg-emailing/references/`.

| Work detected | Required reference |
| --- | --- |
| Draft, sequence, campaign, transactional copy, subject, preview, CTA, localization, content audit | `accessible-email-writing-playbook.md` |
| HTML/template/component, responsive rendering, client compatibility, plain text, technical accessibility | `accessible-email-technical-playbook.md` |
| Sending domain, SPF, DKIM, DMARC, reputation, consent, unsubscribe, suppressions, bounces, complaints, delivery webhooks | `email-deliverability-and-authentication-playbook.md` |
| Postmark setup, API adapter, streams, webhooks, sandbox, migration or sends | `postmark-agent-integration-playbook.md` plus the task-specific reference above |
| Legacy Resend plugin, MCP, CLI, API, contacts, broadcasts or templates, inventory or migration only | `resend-agent-integration-playbook.md` plus the task-specific reference above |
| Newsletter signup, public archive, confirmation, preferences, CSP3/Turnstile gating, server proxy or operator preview/approval | `newsletter-components-playbook.md` |
| Editorial newsletters, recurring formats, publishing cadences, reader retention | `editorial-newsletters-and-cadences-playbook.md` |
| Audience segmentation, lead magnets, double opt-in, RGPD consent proof, sunset rules | `segmentation-lead-magnets-and-rgpd-optin-playbook.md` |
| Subject lines, preheaders, ethical open/click copy, A/B testing without dark patterns | `subjects-preheaders-and-ethical-copy-playbook.md` |
| 2026 deliverability operations, list hygiene, warm-up, bounce/complaint thresholds, monitoring | `deliverability-operations-and-hygiene-2026-playbook.md` |

For central email integration or a task connecting consent, identity and product
access, also load `$SHIPGLOWS_ROOT/skills/references/identity-consent-access-contract.md`.
For editorial design or audit of opt-in lifecycle/conversion sequences (welcome, trial, gentle follow-up, reactivation), also load `$SHIPGLOWS_ROOT/skills/references/lifecycle-and-conversion-email-sequences-doctrine.md`.
The active owner selects these direct leaves independently; none loads a sibling.
An email address alone or plain copywriting does not activate integration guidance.

Load more than one only when the task crosses layers:

- password reset implementation: writing + technical; add deliverability only
  when provider/domain or real delivery is in scope
- newsletter campaign: writing + deliverability; add technical for an HTML
  template only; the central service renders the HTML.
- DMARC audit: deliverability only
- Legacy Resend inventory: integration only until a migration action
  activates another layer
- Postmark newsletter implementation: central boundary + newsletter + technical +
  deliverability + Postmark; add writing when authoring copy. Auth0 loads only if
  that identity integration is actually in scope, not for anonymous signup.

## Owner Routing

- Content/marketing: source, positioning, copy -> hand lifecycle work to `202-sg-emailing`.
- Development: product implementation. Design: templates and accessibility.
- Engineering: provider, DNS, webhook, reputation, ops. Verification/test: transformed and received proof.
- Release: authorization/prod gates. Init: optional setup on request.
- Auth debug: only when delivery, content, link, OTP, sender, or provider affects the bug (local Mailpit alone does not prove external deliverability).

## External-Action Gate

Reads/drafts never authorize mutations. Before sending/scheduling mail or changing recipients, contacts, segments, suppressions, domains, DNS, webhooks, or credentials, load `postmark-first-platform-standard.md` + `postmark-agent-integration-playbook.md` (`resend-agent-integration-playbook.md` only for legacy migration) and get bounded authorization.

## Completion Gate

Do not report email work complete until the selected playbook's release or
review gate is satisfied. A component test does not prove received rendering;
a dashboard does not prove authentication alignment; a test send does not
authorize a campaign; and automated accessibility checks do not replace manual
contextual review. On Astro newsletter surfaces, also confirm `@shipglows/astro-email` (`shipglowsEmailGate()`), read-only `shipglows-email-audit site <repo> [--live]`, and `shipglows stack scan -Checks`—which prove capture, CSP3, and archive readiness without replacing received-email rendering proof.

## Validation

```bash
python3 tools/shipglows_metadata_lint.py skills/references/email-work-routing.md
rg -n "accessible-email-writing|accessible-email-technical|email-deliverability|resend-agent-integration|External-Action Gate|Completion Gate" skills/references/email-work-routing.md
```
