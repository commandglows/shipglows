---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.9.0"
project: ShipGlows
created: "2026-07-16"
updated: "2026-12-27"
status: active
source_skill: 009-sg-marketing
scope: copywriting-audit
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/references/landing-page-copywriting-framework.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/lifecycle-and-conversion-email-sequences-doctrine.md
  - skills/references/design-inspiration-library.md
  - skills/references/content-quality-rubric.md
  - skills/references/editorial-content-corpus.md
  - skills/references/task-registry-routing.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/controversial-and-underground-topics-doctrine.md
  - skills/references/ethical-persuasion-frameworks.md
  - skills/references/complex-objections-and-b2b-positioning.md
  - tools/editorial_slop_probe.py
depends_on:
  - artifact: skills/references/decision-quality-contract.md
    artifact_version: "1.2.0"
    required_status: active
supersedes:
  - skills/207-sg-audit-copywriting/SKILL.md
  - skills/207-sg-audit-copywriting/references/copywriting-audit-workflow.md
evidence:
  - "Migrated from 207-sg-audit-copywriting during marketing-surface consolidation."
  - "Reusable landing-page framework adds scenario-proven sequence, repetition, and claim-safety doctrine without changing the public mode."
next_step: "/103-sg-verify Reusable Landing-Page Copywriting Framework"
---

# Copywriting Audit Playbook

Use only for `009-sg-marketing copywriting <page|funnel|offer|project|global>` or `009-sg-marketing audit copywriting <page|funnel|offer|project|global>`.

## Distinct Contract And Governance

Start with the intended buyer, not the text. This mode answers whether an offer persuades the right persona through a credible customer journey; it does not duplicate the clarity, grammar, microcopy, or rewrite contract of `copy`.

Check the **7 Offer components** per `$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md` (especially financial pain, measurable outcome != features, end-to-end mechanism, legitimate risk-reversal guarantee, ICP-matched proof or bounded pilot strategy, and ROI-anchored pricing) before optimizing persuasion. Surface missing offer pillars as `offer-gate: incomplete (soft-blocked)` with honest pilot/remediation options rather than compensating with hype (unless exploratory or explicitly operator-overridden).

When evaluating or building "why act now" persuasion, launch/pilot windows, or conversion urgency, load `$SHIPGLOWS_ROOT/skills/references/authentic-urgency-doctrine.md` (three legitimate levers: cost of status quo, buyer trigger, real kept offer window; strict ban on promotional urgency for sensitive health/addiction audiences).

When designing or auditing proof architecture, testimonial collection, launch-stage replacement proofs, or Voice of Customer (VoC) wording reinjection, load `$SHIPGLOWS_ROOT/skills/references/proof-testimonials-and-voc-doctrine.md` (strength hierarchy, objection-to-proof proximity, ethical consent, anonymized PII-free VoC, and strict health/addiction posture allowing only voluntary anonymized stories).

When working on hero clarity, objection-handling FAQs, pricing pages, or proposing edits to user-visible commercial copy, load `$SHIPGLOWS_ROOT/skills/references/conversion-pages-and-copy-approval-doctrine.md` (4 immediate-clarity hero questions, 6 purchase-friction FAQ families, honest value-anchored 1–3 tier TTC pricing with under-price friction relief, and Diane's non-negotiable guardrail: even a 1-word edit to visible commercial/selling copy requires an explicit validation prompt showing an exact Before/After comparison table first — zero silent rewrites; purely informational prose stays flexible outside commercial CTAs/inserts).

When auditing email journey coherence (welcome, trial, gentle follow-up, reactivation), align criteria with `$SHIPGLOWS_ROOT/skills/references/lifecycle-and-conversion-email-sequences-doctrine.md` while routing durable sequence drafting to `202-sg-emailing`.

When persuasion structure, awareness-level framing, or complex/B2B objections drive the audit, load only the matching leaf under `$SHIPGLOWS_ROOT/skills/references/`: `ethical-persuasion-frameworks.md` (ethical persuasion and narrative arcs) or `complex-objections-and-b2b-positioning.md` (multi-stakeholder objections, trust gaps, and B2B positioning).

Read business and branding contracts and existing persona/customer-journey/strategy artifacts before scoring or persisting strategy. Report their version, status, freshness, and confidence; missing or stale contracts cap confidence and must appear as proof gaps. Public funnel/strategy changes require the editorial and technical-documentation corpus gates, including Editorial, Claim Impact, and Documentation Update Plans. Use `content-quality-rubric.md` for rubric statuses, `skills/references/editorial-anti-slop-contract.md` (`tools/editorial_slop_probe.py`) to block generic AI hype and unsupported claims, and `task-registry-routing.md` before follow-up writes.

For sales/offer, CTA/proof/objection comparison, or explicit inspiration, apply the bounded Inspiration Gate: present at most five private reference IDs, require operator selection before loading bundles, record selected IDs, and extract patterns/anti-copy constraints without reproducing source copy.

## Landing Framework Gate

After this one local playbook is selected, load `$SHIPGLOWS_ROOT/skills/references/landing-page-copywriting-framework.md` when the `copywriting` target is a landing, sales, or offer page, or when the request explicitly concerns its section flow, reading flow, repetition, proof placement, objection placement, or CTA sequence. A non-landing target without that explicit page-section need does not load the shared framework and continues through the existing Audit Flow.

For an existing page, collect the framework's required inputs, inventory its current sections, build the Section Role, Claim/Proof, and Repetition Ledgers, then return the ordered `Landing Sequence Plan`. Give every section one `keep|move|merge|delete|create` action and its reader question, unique job, transition, evidence state, objection, and CTA role. State the selected framework path in the report.

When differently presented sections may hide the same semantic role, or the sequence plan changes component families, proof composition, primary-versus-secondary placement, or continuous content behavior, load `$SHIPGLOWS_ROOT/skills/references/landing-page-experience-coherence.md`. Resolve semantic duplication through this copywriting sequence first, then preserve the design owner boundary for visual grammar and rendered proof.

Keep recommendations at strategic sequence level. Route sentence-level clarity, grammar, microcopy, or rewriting to `copy`; do not run both modes. Treat unsupported claims as visible `needs proof` or `claim mismatch` gaps and recommend the strongest honest sequence supported by current evidence. If the missing shared framework or required local playbook prevents the pass, block it, name the canonical path, and give the concrete owner route `/900-shipglows-core audit`; do not invent a generic template.

## Audit Flow

For a page, establish funnel stage and awareness level, then score:

1. persona alignment: customer vocabulary, real pain, desired outcome, trigger, alternatives, and appropriate awareness level;
2. value proposition: credible transformation, differentiation, proof, and coherence with product, pricing, onboarding, docs, emails, and support;
3. persuasion structure: hook, framework, section role, engagement progression, and appropriate length;
4. objections: the important objections before the primary CTA, empathetic treatment, relevant proof, and proportional risk reversal;
5. emotional path: empathy before solution, honest pain-to-hope-to-confidence-to-action sequence, and no coercion;
6. CTA strategy: buyer-appropriate next step, alternative for uncertainty, friction control, and proof before ask;
7. journey coherence: upstream promise, downstream handoff, micro-commitments, and no contradictions across marketing/product/docs.

For a project/global scope, validate or create a persona, map TOFU/MOFU/BOFU/retention surfaces, identify gaps/dead ends/orphan pages, assess positioning, pricing psychology, trust, and content-market fit, then prioritize strategic—not line-edit—recommendations. Select projects explicitly before global work.

## Durable Artifacts, Tracking, And Report

When the user asks for persistent strategy artifacts, maintain `docs/copywriting/persona.md`, `parcours-client.md`, and `strategie.md` as governed living references. Use ShipGlows frontmatter, source evidence, dependencies on business/brand versions, `0.1.0` for unreviewed work, and semantic bumps for changed persona, promise, funnel, pricing psychology, or strategy. Update existing files narrowly and retain history; do not duplicate the full audit report.

Before traffic-first audit/task writes, load `operational-record-format.md`, re-read the target before writing, use the editorial roadmap for editorial/copywriting follow-up and execution tasks only for genuine implementation, and stop if an anchor remains ambiguous after one re-read.

Report persona, funnel position and awareness, category grades, strategic recommendations and impact confidence, proof/docs gaps, governance-plan outcomes, and next action. Evaluate `Chantier potentiel` for material persona, positioning, legal, trust, pricing, or funnel decisions. When invoked with a health-dimension scope (`copywriting: ...`) or asked for a `shipglows-verdict`, end with one `shipglows-verdict` block (`"dimension":"copywriting"`) per `$SHIPGLOWS_ROOT/skills/references/audit-verdict-contract.md`.

## Stops And Ethical Bar

- Do not invent testimonials, proof, conversion results, pricing, guarantees, product capabilities, or business outcomes.
- Never recommend fake urgency, fake social proof, dark patterns, fear, guilt, or unrealistic promises; vulnerable audiences require heightened empathy and honesty.
- **Practice vs. Coverage:** refusing to *practice* or *recommend* those tactics in our own funnels never forbids analyzing, naming, or debunking them (or covering controversies and active public affairs with dated sources and presumption of innocence) per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`.
- Keep recommendations strategic; route sentence-level repair or full rewrites to `copy` when that is the actual request.
- Match output language to the user and preserve correct French accents.
- Preserve focused contract, metadata, and budget checks after playbook changes.
