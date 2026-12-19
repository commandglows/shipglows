---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-09-05"
updated: "2026-12-19"
status: active
source_skill: 202-sg-emailing
scope: newsletter-components
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: ["Newsletter","Convex","Postmark"]
depends_on: []
supersedes: []
evidence:
  - "Approved Core plan: central identity, consent, access and email agent training, September 5, 2026."
next_review: "2026-10-05"
next_step: Revalidate project configuration and current official provider behavior before integration.
---

# Reusable Newsletter Components and Journeys

Use for a newsletter signup, public archive, confirmation, preferences or operator preview/send surface. Reuse this framework-agnostic behavior contract across stacks (implemented on Astro by `@shipglows/astro-email`). Adapt markup to the existing design system and runtime, not a copied project domain, API key or hardcoded business identity.

## Component responsibilities

| Component | Required inputs | Observable behavior |
| --- | --- | --- |
| Signup form | Locale, controller, notice URL/version, enabled state | Labelled email, unchecked explicit consent, pending/success/error states |
| Server proxy | Business/audience/purpose/source, scoped credential | Validate, enforce scope, call API; hide provider tokens |
| Confirmation | Signed expiring token, action generation | GET displays; POST confirms once; expired/withdrawn never re-opt-in |
| Preferences | Verified token/session, scopes | Per-purpose choices, withdrawal receipt, accessible recovery |
| Email template | Locale, brand tokens, approved content/footer | Escaped semantic HTML + equivalent plain text; usable unsubscribe |
| Operator preview | Purpose, snapshot, immutable content version | Preview without send; approval binds content and recipients |

Identity, consent and entitlements stay separate: anonymous signup allowed, no purchase required or access granted, unsubscribe preserves account and license.

## Signup and errors

Show purpose, controller and versioned notice next to consent. No prechecking, bundling, invented proof or hidden terms; keep disabled forms honestly explained without fake success.

Use semantic labels, `autocomplete=email`, keyboard/focus visibility and a status region (no focus trap). Keep email on recoverable errors without unnecessary persistence. Support native POST fallback; JS must not be required to see failures. Never say subscribed while confirmation is pending.

Server validates notice version, affirmative consent and allowlisted business/purpose/source; hidden browser fields are untrusted. Bound payload size and rate, keep honeypot supplementary, distrust spoofed forwarded IPs, check Origin/CSRF for browsers, and still authenticate/rate-limit non-browser callers.

Use stable idempotency per logical submission (new key for new intent), bounded timeouts, structured status checks (HTTP 200 alone is insufficient), and privacy-preserving errors that do not reveal account existence. Missing/stale notice or malformed upstream success yields a recoverable error.

## Confirmation and withdrawal

Separate requested, confirmation sent, confirmed, expired and withdrawn states. Ignore mutations on scanner GET. Consume tokens once; withdrawal supersedes pending confirmations. Expired links offer a fresh request, never auto-renewal. Use provider-managed unsubscribe with canonical reconciliation; keep scope, locale, no-referrer/no-cache. Repeated withdrawal is idempotent; late events never restore consent; cross-brand changes need explicit auth scope.

## Preview, approval and transport

Preview HTML and text without sending. Approval binds immutable content, purpose and recipients; edits invalidate it. Recheck eligibility just before send; keep suppressed/withdrawn recipients excluded. A one-recipient pilot is not a campaign engine; scheduling, pagination, cancellation, retries, snapshots and aggregate reporting need their own contract.

## Adoption and proof

A static Astro build needs an actual server/serverless endpoint for POST; source routes or builds never prove deployment. Keep provider code behind the central service; project records hold brand, legal footer, domains, IDs, notices, retention and flags (no personal data or secrets in examples).

Prove keyboard/narrow flows, pending confirmation, unchecked consent, stale notice, duplicate click/retry, timeout/malformed upstream, scanner GET, expired token, withdrawal before send, cross-business isolation, HTML/text and authorized receipt. Use selected accessibility playbooks' manual/client proof before claiming accessibility.

On Astro sites, reuse `@shipglows/astro-email` (`resolveNewsletterConfig()`, `<NewsletterSection />`, `<NewsletterSignup />`, `<NewsletterArchive />` forwarding `Origin` at SSR/build, `cspAllowsNewsletter()`, `shipglowsEmailGate()`), fail closed when `turnstile: true` lacks `PUBLIC_TURNSTILE_SITE_KEY`, allow `https://www.commandglows.com` (`connect-src`/`form-action`, or `'self'` on the central host) and `https://challenges.cloudflare.com` (`script-src`/`frame-src`) in CSP3, and run `shipglows-email-audit site <repo> --live` plus `shipglows stack scan -ProjectPath <repo> -Checks`.

The owner loads writing, technical accessibility, central boundary and selected
provider references directly as needed. This leaf does not load other leaves.
