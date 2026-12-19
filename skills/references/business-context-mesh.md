---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.3.1"
project: ShipGlows
created: "2026-08-13"
updated: "2026-12-19"
status: active
source_skill: 900-shipglows-core
scope: business-context-mesh
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/references/intent-to-outcome-autonomy.md
  - skills/references/operator-partnership-contract.md
  - skills/references/profile-project-context.md
  - skills/references/context-quality-contract.md
  - skills/references/guided-business-product-discovery.md
  - skills/references/product-decision-chain.md
  - skills/references/question-contract.md
  - skills/references/mutation-plan-approval.md
  - shipglows_data/business/
  - shipglows_data/branding/
depends_on:
  - artifact: skills/references/canonical-paths.md
    artifact_version: "2.2.0"
    required_status: active
  - artifact: skills/references/guided-business-product-discovery.md
    artifact_version: "1.2.0"
    required_status: active
  - artifact: skills/references/question-contract.md
    artifact_version: "2.1.0"
    required_status: active
  - artifact: skills/references/mutation-plan-approval.md
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "2026-08-13/22: shared business selection and guided refresh across métiers, including non-software work."
  - "2026-12-19: living-brand-platform spec and tools/test_living_brand_platform.py"
next_review: "2027-03-19"
next_step: "/103-sg-verify business context mesh"
---

# Business Context Mesh

## Purpose

Select project truth once. Métier and profile contracts specialize this selector.

## Activation Rule

After resolving `project -> business/brand/product -> outcome -> surface -> work item`, load the smallest coherent source bundle if value, promise, identity, positioning, monetization, trust, portfolio priority or organizational leverage matters. Use the active project's governance root (monorepo root where applicable). Use ShipGlows truth only for ShipGlows.

Skip routine reversible mechanics unaffected by business context. Keyword misses never prove absence.

## Canonical Source Map

| Source family | Canonical project source | Decision authority | Load when |
| --- | --- | --- | --- |
| Business | `shipglows_data/business/business.md` | priority customer, problem, value, model, constraints | beneficiary, value, viability, risk, or leverage matters |
| Product | `shipglows_data/business/product.md` | promise, outcomes, capabilities, scope, non-goals | behavior, journey, experience, scope, or acceptance changes |
| Go-to-market | `shipglows_data/business/gtm.md` | positioning, offer, objections, channels, conversion, claim limits | acquisition, conversion, pricing, launch, or public promise matters |
| Brand | `shipglows_data/branding/branding.md` | voice, vocabulary, feeling, trust posture, forbidden claims | a user-facing experience, message, identity, or recovery moment changes |
| Portfolio | `$SHIPGLOWS_PRIVATE_DATA_DIR/projects/index.md` (human view) and `projects/registry.json` (slugs, repos, IDs) | cross-project identity, project resolution and current pitch locations | any cross-project context is needed, including which project is meant |
| Alternatives | `shipglows_data/business/project-competitors-and-inspirations.md` | known competitors, alternatives, inspirations, anti-patterns | differentiation, build-versus-adopt, market contrast, or prior-art risk matters |
| Partnerships | `shipglows_data/business/affiliate-programs.md` | affiliate, referral, sponsorship, partner, and disclosure truth | recommendations, monetized links, partnerships, or disclosure obligations matter |

Surface-scoped files in the matching family are more specific candidates when their metadata says they apply; root legacy files are migration evidence, not competing authority. `shipglows_data/business/agent-profiles/` governs delegation posture and is never product, customer, market, or commercial truth.

## Selection Rules

Start with the decision owner:

- product or experience work starts with Product; add Business for customer value, and Brand or GTM only when trust or public promise changes;
- content, marketing, SEO, or public documentation combines Business, Product, GTM, and Brand, then loads `editorial-content-corpus.md` for surface and claim rules;
- planning and portfolio work starts with Business and Product; add Portfolio and Alternatives only for cross-project or differentiation decisions;
- release, reliability, and internal engineering load business context only when availability, trust, cost, user behavior, or a public promise can change;
- Partnerships load only when commercial relationships or disclosures are actually relevant, never from a generic recommendation.

Do not read every family by default. Add only decision, conflict or proof evidence.

## Living Brand Platform

For brand-sensitive work derive audience, need, promise, proof and situational tone from applicable sources. Show gaps and next decisions in a requested brief. Never store another master copy. Only when Brand is confirmed absent, treat legacy `shipglows_data/business/branding.md` as evidence awaiting confirmation.

Prefer `brand_promise` over a general value proposition. Exclude internal offer terms. Follow guided discovery for alternate locations and declared `brand_surfaces`.

Join optional Product and GTM `brand_claims` by project, surface and topic. Compare actual and implied `stage` (planned, development, available, retired) against prose and dated proof. Flag mismatches, missing evidence and unreadable sources. Withhold affected claims until verified, even if stages match. A demo never establishes availability. Recheck affected touchpoints after changes.

## Truth Quality And Conflict

Inspect metadata, applicability, version/date, and evidence state before relying on a source. `draft`, `hypothesis`, `unknown`, overdue review, or mismatched scope cannot silently become confirmed truth. Apply `context-quality-contract.md` when sufficiency, freshness, or conflict affects action.

- Missing context is a visible evidence gap, not permission to invent strategy.
- Two applicable confirmed sources that disagree produce `context_conflict` and stop dependent mutation.
- Creating or substantially repairing business, product, GTM, or brand truth routes through `guided-business-product-discovery.md`.
- A material change to confirmed business or product meaning routes through `product-decision-chain.md` before dependent implementation.

Carry only material source pointers and evidence states in the Context Capsule.

## Governance Refresh Loop

When a material `unknown`, `stale`, `conflict`, or missing governing claim can change the outcome, start a bounded update pass instead of reporting the gap:

1. Preserve the original outcome; name the governing source and the exact claim needing recovery.
2. Inspect existing project evidence and research agent-discoverable facts first; never ask the ordering authority for research the agent can perform.
3. State what appears known, why the gap matters now, and the proposed interpretation with its evidence state.
4. Load `question-contract.md`; ask one high-leverage business question only when intent, priority, promise, appetite, or acceptance belongs to the ordering authority.
5. Draft the exact canonical change and list dependent sources needing reconciliation.
6. Before writing, apply `mutation-plan-approval.md`; an existing approval suffices only when it explicitly covers the governing-document update.
7. After confirmation, update the canonical source (keeping material superseded truth), refresh metadata and evidence pointers, then re-evaluate dependent claims.
8. Resume the original outcome automatically with the refreshed truth; do not make the operator restart or route the chantier.

Reuse `guided-business-product-discovery.md` for questioning and confirmation. For Portfolio, Alternatives, or Partnerships, research factual claims before asking for strategic interpretation. A stale review date alone does not justify interruption when current evidence still establishes the claim; refresh only claims that can change the decision.

## Pressure Scenarios

- `BUSINESS-MESH-01 TECHNICALLY-RIGHT-WRONG-OUTCOME`: green checks with a broken promise stay partial.
- `BUSINESS-MESH-02 SELECTIVE-CONTEXT`: internal refactor without business impact skips this corpus.
- `BUSINESS-MESH-03 CONDITIONAL-EDGE`: skip irrelevant competitors, portfolio and affiliates.
- `BUSINESS-MESH-04 PROJECT-FIRST`: never substitute ShipGlows truth for another project.
- `BUSINESS-MESH-05 ACTIVE-REFRESH`: resolve material gaps then resume.
- `BUSINESS-MESH-06 NO-QUESTION-OFFLOAD`: agents research discoverable facts.
- `BUSINESS-MESH-07 STAGE-DRIFT`: a development demo cannot support an available offer.
