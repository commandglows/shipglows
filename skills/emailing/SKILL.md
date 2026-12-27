---
name: emailing
description: "Write and audit email, templates, delivery, authentication, and agents."
argument-hint: [write | sequence | template | deliverability | provider | audit]
---

Compatibility alias. Canonical skill name: `202-sg-emailing`.

Primary artifact type: `master-workflow`.

## Canonical Paths

Before resolving any ShipGlows-owned file, load `$SHIPGLOWS_ROOT/skills/references/canonical-paths.md` (`$SHIPGLOWS_ROOT` defaults to `$HOME/.shipglows/runtime`). ShipGlows-owned tools, shared references, skill-local references, templates, workflow docs, and internal scripts must resolve from `$SHIPGLOWS_ROOT`.

## Report Modes

Before producing the final report, load `$SHIPGLOWS_ROOT/skills/references/reporting-contract.md`.

Default to `report=user`: concise, sequence-first, and in the user's active language. Use `report=agent` only when the user explicitly asks for a detailed handoff, routing evidence, or a fuller audit matrix.

## Mission

`emailing` owns the reusable email lifecycle contract: audience and transactional writing, sequences, accessible templates, deliverability/authentication guidance, and bounded agent operations. Product implementation, infrastructure mutation, verification, and release remain with their active métier owners.

## Contract References

- `shipglows_data/business/business.md`
- `shipglows_data/business/product.md`
- `shipglows_data/branding/branding.md`
- `shipglows_data/business/gtm.md`
- `shipglows_data/editorial/content-map.md`
- `skills/references/source-intake-classification.md`
- `skills/references/email-sequence-storage.md` when a sequence should be retained in a project repository
- `skills/references/email-work-routing.md` when the task crosses writing, template, delivery, provider, agent, test, or release layers (incl. newsletters, RGPD segmentation, subjects, 2026 hygiene)
- `skills/202-sg-emailing/references/postmark-first-platform-standard.md` when selecting or changing the email platform or routing product email; resolve current project/provider truth before assuming a migration.
- `skills/202-sg-emailing/references/accessible-email-writing-playbook.md` before drafting or auditing email content
- `skills/202-sg-emailing/references/accessible-email-technical-playbook.md` when work touches templates, markup, provider setup, rendering, or technical QA
- `skills/202-sg-emailing/references/email-deliverability-and-authentication-playbook.md` when work touches sending domains, SPF, DKIM, DMARC, reputation, compliance, suppression, or delivery operations
- `skills/202-sg-emailing/references/postmark-agent-integration-playbook.md` for Postmark setup, adapters, streams, callbacks, migration or sends
- `skills/202-sg-emailing/references/resend-agent-integration-playbook.md` only for legacy Resend inventory or migration work
- `skills/202-sg-emailing/references/newsletter-components-playbook.md` for signup, confirmation, preferences, server proxies or operator preview/approval
- `skills/references/identity-consent-access-contract.md` for central email integration or consent/identity/product-access boundaries; plain copywriting does not activate it
- `skills/references/authentic-urgency-doctrine.md` when drafting or auditing launch, offer, pilot, or conversion email sequences where "why act now" timing applies
- `skills/references/proof-testimonials-and-voc-doctrine.md` when collecting testimonials, weaving proof, or reusing customer VoC phrasing
- `skills/references/conversion-pages-and-copy-approval-doctrine.md` for commercial copy approval rules and offer/pricing/objection alignment
- `skills/references/lifecycle-and-conversion-email-sequences-doctrine.md` for welcome, trial, gentle follow-up, and reactivation opt-in sequences

## Scope

- In: sequences, transactional and lifecycle email guidance, nurture tracks, launches, follow-ups, subjects, preview text, CTA mapping, segment-aware messaging, accessible template requirements, deliverability/authentication guidance, provider-operation gates, and email audits.
- Out: one-to-one personal mail by default, inbox support replies, direct ownership of product implementation or infrastructure mutation, spam/evading tactics, and unsupported claims.

## Routing

- Use `700-sg-explore` when the audience, goal, or sequence angle is still fuzzy.
- Use `skills/references/source-intake-classification.md` when the user provides an email, URL, article, transcript, or example as inspiration before adapting it into a sequence.
- Use `100-sg-spec` when sequence work needs a durable contract before implementation.
- Route upstream content/source work to `007-sg-content repurpose <source>`, `200-sg-redact`, or `007-sg-content` when the brief is not yet sequence-ready.
- Route tone, clarity, conversion, and persuasion checks to `009-sg-marketing copy` or `009-sg-marketing copywriting` when review is the main ask.
- Route manual 1-to-1 listicle, reactive PR / journalist (including Press Ranger Pro MCP), podcast, and warm/cold founder outreach (draft-only, human-sent) to `009-sg-marketing gtm` with `$SHIPGLOWS_ROOT/skills/references/editorial-pr-and-authority-outreach-playbook.md` or `$SHIPGLOWS_ROOT/skills/references/direct-acquisition-communities-and-paid-playbook.md`, keeping `202-sg-emailing` focused on opt-in sequences and lifecycle/transactional mail.

## Core Rules

- Default to audience-sequence framing, not one-to-one correspondence.
- Ask for audience, goal, and desired action when they are missing.
- Keep the sequence structure visible: trigger, audience, objective, cadence, CTA, stop rule.
- Preserve governed business, product, brand, and GTM claims; do not invent proof, urgency, or conversion data.
- For launch, offer, or conversion sequences, use only verified urgency levers from `authentic-urgency-doctrine.md` and never use promotional urgency on sensitive health or addiction audiences.
- Apply `proof-testimonials-and-voc-doctrine.md` for proof, anonymized VoC phrasing, and post-first-success testimonial asks (explicit consent; no intrusive solicitation on sensitive health or addiction audiences).
- Commercial copy lock: any edit (even 1 word) to user-visible commercial/sales email copy requires Diane's explicit validation prompt showing an exact before/after table first (zero silent rewrites).
- Apply `lifecycle-and-conversion-email-sequences-doctrine.md` (3–4 angle follow-up/reactivation with clean sunset outside sensitive domains; zero sales pressure on health/addiction).
- Use the editorial content map when a sequence is actually a public content, landing-page, FAQ, or repurposing request.
- When using a source email as inspiration, extract structure, angle, proof pattern, CTA, and sequence role; do not copy distinctive phrasing or unsupported claims.
- When a send targets marketing recipients, a new list, or personal data, surface opt-out, consent, and compliance consequences.
- Route product email through the central CommandGlows service (Postmark transport); apps hold no provider token, and marketing needs explicit consent.
- On Astro sites, use `@shipglows/astro-email` (`resolveNewsletterConfig()`, `<NewsletterSection />`, `<NewsletterSignup />`, `<NewsletterArchive />`, `shipglowsEmailGate()`) and run read-only `shipglows-email-audit site <repo> [--live]` for signup, archive, Turnstile, and CSP checks.
- Treat accessibility as a drafting constraint: preserve language, direction, semantic structure, descriptive links, image alternatives, contrast, and a usable non-visual reading order through the writing playbook.
- Do not claim an email accessible from automated checks alone; technical email work must use the technical playbook's transformed-markup, manual, client-matrix, and fallback verification.
- Require explicit bounded authorization before an agent sends or schedules mail, mutates recipients or suppressions, changes domains/DNS/webhooks, or rotates credentials.
- When a sequence is durable, store it with the selected project's workflow artifacts; do not turn the private source cache into an email library.

## Stop Conditions

- The request is actually personal mail unless the user asks to adapt it into a sequence.
- The audience or objective is too vague to draft without guessing.
- The sequence would rely on unsupported product or performance claims.
- The request would change public positioning, brand voice, or content surface without first respecting the governed business, branding, GTM, and editorial contracts.

## Validation

Validate this skill after edits with:

```bash
rg -n "emailing|one-to-one|sequence|audience|cadence|CTA|opt-out|claim|accessible-email|email-sequence-storage" skills/emailing/SKILL.md
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/*.md
python3 tools/skill_budget_audit.py --skills-root skills --format markdown
tools/shipglows_sync_skills.sh --check --skill emailing
```
