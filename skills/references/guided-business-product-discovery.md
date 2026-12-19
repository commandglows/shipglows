---
artifact: workflow_reference
metadata_schema_version: "1.0"
artifact_version: "1.3.1"
project: ShipGlows
created: "2026-08-02"
updated: "2026-12-19"
status: active
source_skill: 900-shipglows-core
scope: guided-business-product-discovery
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - templates/business_context.md
  - templates/product_context.md
  - templates/gtm_context.md
  - templates/brand_context.md
  - skills/300-sg-docs/SKILL.md
  - skills/305-sg-init/SKILL.md
  - skills/references/atlas-cartography-lifecycle.md
  - skills/references/product-decision-chain.md
  - skills/references/business-context-mesh.md
  - skills/references/question-contract.md
  - skills/references/mutation-plan-approval.md
depends_on:
  - artifact: skills/references/question-contract.md
    artifact_version: "2.1.0"
    required_status: active
  - artifact: skills/references/mutation-plan-approval.md
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "2026-08-02/13: guided discovery and refresh, one question and confirmed synthesis at a time."
  - "2026-12-19: living-brand-platform spec and optional Product/GTM topic links."
next_review: "2027-03-19"
next_step: "Use this contract when creating, refreshing, or substantially repairing business, product, GTM, brand or Atlas framing."
---

# Guided Business And Product Discovery

## Purpose

Turn incomplete, stale, or conflicting business context into durable business, product, GTM and brand decisions. The operator is never asked to fill a blank template alone, and the agent never presents guesses as confirmed facts.

## Evidence States

Every material statement is one of:

- `confirmed`: explicitly accepted by the operator;
- `evidence_backed`: supported by an existing product, customer signal, document or source;
- `hypothesis`: useful proposal awaiting confirmation;
- `unknown`: unresolved and important enough to keep visible.
- `stale`: previously supported but outside its applicable freshness boundary;
- `conflict`: applicable authoritative sources disagree.

Code and stack evidence can prove what exists. They cannot prove who the priority customer is, why they care, which outcome matters most, the intended promise or the desired brand feeling.

## Governance Refresh Entry

`business-context-mesh.md` may start this loop when a material governing claim is missing, unknown, stale, or conflicting. Preserve the original chantier outcome and narrow the pass to the claims that can change it.

Before questioning, inspect the repository, live product, current sources, customer evidence, and researchable market facts. Ask the ordering authority only for business intent, priority, promise, risk appetite, or acceptance that evidence cannot establish. Lead with a synthesis and a proposed interpretation so the question advances a decision rather than transferring research work.

Questioning may begin without mutation. Before persisting any change, satisfy `mutation-plan-approval.md`; reuse an existing approval only when its scope already includes the affected governing documents. After confirmation, update the canonical source and affected dependents, preserve evidence states and superseded decisions, then resume the original chantier automatically.

## Guided Loop

For one thematic step at a time:

1. Read only the relevant existing evidence: current business/product/GTM/brand docs, live product, specs, Atlas, customer signals and prior operator decisions.
2. State a short synthesis of what appears known and label any hypothesis.
3. Ask one plain-language, high-leverage question. Do not dump a questionnaire.
4. If the operator struggles, offer two or three tailored contrasts and a recommended interpretation. Do not replace their decision.
5. Draft the exact section that the answer would add or change.
6. Ask the operator to `Confirmer`, `Corriger` or `Approfondir`. Advance only after confirmation, while preserving explicit hypotheses and unknowns.
7. Persist the confirmed result and first unresolved decision, then resume the original outcome without making the operator re-route the work.

Do not ask again for facts already supported by reliable evidence. When documents are partial, stale, or conflicting, preserve confirmed content and question only the consequential gaps.

## Discovery Sequence

### 1. Business Identity

Establish who the business serves, the costly or meaningful situation it changes, the promised transformation, why this business should exist, its commercial model and its material constraints.

### 2. Customer Need

Describe the priority customer in context: trigger, current workaround, practical and emotional stakes, desired outcome, buying/user roles and evidence. Prefer a concrete situation over a demographic label.

### 3. Journeys

Write the priority value journey from trigger to first value, then long-term value. Include at least one failure or recovery journey when trust depends on it. Capture what the person does, expects, fears, learns and sees at each decisive moment. Apply `product-decision-chain.md` to the few critical moments whose failure changes adoption, trust, conversion or retention.

### 4. Capabilities And Scope

Derive capabilities from confirmed journeys as user-observable outcomes: `actor can capability`. State WHAT the product must enable, not HOW it will be coded. Separate existing, planned, deferred and explicitly out-of-scope capabilities, then link them to Atlas surface/function IDs when available and preserve their upstream/downstream trace through `product-decision-chain.md`.

### 5. Go-To-Market

Clarify the buying trigger, segment, offer, positioning against current alternatives, objections, proof, acquisition/conversion path, channels and learning signals. Claims must stay inside the evidence boundary.

### 6. Brand

Clarify the feeling and trust posture the experience should create, personality, voice, vocabulary, forbidden claims, visual direction and behavior at critical touchpoints. Brand choices must support the priority customer and promise.

## Focused Deepening

Use at most one of these lenses when an answer is vague or a decision is risky, then return to the guided loop:

- alternative customer perspective;
- failure, recovery and trust analysis;
- current alternative or competitor contrast;
- first-principles challenge;
- pre-mortem: what would make this promise fail?

## Living Brand Brief

Start with available audience, need and promise. Reuse existing sections and scalar metadata (`target_audience`, `user_problem`, `value_proposition`, `brand_voice`). Adapt tone to the moment. Deepen only when proof, differentiation or a decision warrants it.

Prefer Business `brand_promise` for customer wording when `value_proposition` also covers internal strategy. A surface can supply its own GTM `brand_promise`. Never use GTM `offer` as a promise. It can contain private commercial terms.

Within `shipglows_data`, try alternatives only after confirmed absence, never on a read or permission error. Follow `business/product.md` with `product/product.md`, then `business/<lowercase-project>-product.md` only without declared surfaces. Follow `business/gtm.md` with `gtm/gtm.md`. If `branding/branding.md` is absent, mark legacy `business/branding.md` for confirmation.

For distinct offers, declare up to six entries in `business/business.md` under `brand_surfaces`. Each lowercase slug maps to the exact document `project`, a distinct `label` and optional `layout`. Use existing paths only. Default `split` reads `product/<slug>/product.md` and `gtm/<slug>/gtm.md`. Layout `business` reads both files under `business/<slug>`. Match both project names case-insensitively. Keep each topic local to that surface. Flag missing or inconsistent pairs and never borrow a sibling's proof. An optional GTM topic `label` names the claim in the brief.

For public capabilities link optional YAML `brand_claims` by stable topic ID in existing frontmatter. Product owns actual `stage` and dated `evidence`. GTM owns implied `stage`, `question`, proposed `action` and `metric`. Use short plain text and stages `planned`, `development`, `available` or `retired`. Label inferred questions as hypotheses. Resolve conflicting sources before aligning messages.

## Pressure Scenarios

- `ATLAS-015 GUIDED-VAGUE-FOUNDER`: summarize facts, label hypotheses, ask one question. Never fabricate docs.
- `ATLAS-016 GUIDED-PARTIAL-CORPUS`: preserve confirmed content. Ask only about the first material gap.
- `ATLAS-017 JOURNEY-TO-CAPABILITY`: map confirmed journeys to observable capabilities and candidate Atlas surfaces/functions without prescribing implementation.
- `ATLAS-018 NO-QUESTIONNAIRE-DUMP`: one question, synthesis and confirmation choices.
- `GOV-REFRESH-01 RESUME-AFTER-UPDATE`: propose an interpretation, resolve one owner question, update with approval and resume automatically.
- `GOV-REFRESH-02 RESEARCH-BEFORE-ASKING`: research competitors, market, repository and technical facts. Ask only for strategic interpretation.

## Completion Contract

A discovery pass is complete only when the durable docs distinguish confirmed decisions, evidence, hypotheses and unknowns; the priority customer journey is coherent; product capabilities and scope trace back to it; GTM and brand do not contradict the business promise; and the next unresolved decision is explicit.
