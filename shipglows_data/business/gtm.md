---
artifact: gtm_context
metadata_schema_version: "1.0"
artifact_version: "1.6.2"
project: "ShipGlows"
created: "2026-04-26"
updated: "2026-12-19"
status: reviewed
source_skill: manual
scope: gtm
owner: "unknown"
confidence: low
risk_level: medium
target_segment: "solo founders first, with adjacent fit for small teams that want humans and AI agents to work from the same business truth across identity, content, product, technology, growth, and delivery"
offer: "a shared business framework for humans and AI agents that helps create distinctive identities and businesses that make an impact through governed truth, métier ownership, bounded chantiers, and visible proof"
channels: "documentation-first discovery, technical content, demos, founder education, and clarity-oriented positioning"
proof_points: "business-context mesh, fourteen public métier owners plus the ShipGlows router, strategic choices, guided governance refresh, outcome-owned workflows, verification and audits, plus concrete environment and delivery tooling"
brand_claims:
  cockpit:
    stage: development
    question: "Hypothèse à vérifier — Comment savoir quel projet réclame mon attention en premier ?"
    action: "Tester une démo du Cockpit en développement avec deux projets fictifs et une alerte à repérer."
    metric: "Part des participants qui identifient le projet à traiter en premier sans aide."
security_impact: unknown
docs_impact: yes
evidence:
  - "Current repo demonstrates the mechanics of the framework but not yet validated acquisition or conversion data"
  - "Operator confirmed decision SG-BIZ-2026-08-13-01: partnership and verified outcomes lead the offer; server delivery is supporting proof"
  - "SG-BIZ-2026-08-14-01 excluded human services and deferred the Cockpit in August. The commercial restriction still applies."
  - "ShipGlows App product context v3.3.0, 2026-12-15, Current Product. The demonstration idea is a hypothesis, with no observed result."
  - "Operator decision 2026-08-21: Git/GitHub persistence and recovery should be presented as a major trust proof for solo founders, subordinate to the business-aware delivery promise."
  - "Operator decision 2026-08-22: lead with a business framework shared by humans and agents; identity and impact define the ambition, partnership the behavior, and technical execution a core strength"
linked_artifacts:
  - "shipglows_data/business/business.md"
  - "shipglows_data/branding/branding.md"
  - "shipglows_data/business/product.md"
depends_on:
  - artifact: "shipglows_data/business/business.md"
    artifact_version: "1.5.0"
    required_status: "reviewed"
  - artifact: "shipglows_data/branding/branding.md"
    artifact_version: "1.3.0"
    required_status: "reviewed"
supersedes: []
next_review: "2026-09-13"
next_step: "Measure product-led discovery and adoption without service CTAs or premature Cockpit conversion promises"
---

# GTM Context

## Target Segment

- Solo founders who already feel the pain of weak AI execution loops.
- Small technical teams that want stronger delivery discipline without turning the workflow into a heavy process stack.
- Autonomous technical users who want stronger delivery discipline rather than generic AI enthusiasm.

## Offer

- ShipGlows should be presented first as a business framework shared by humans and agents: it organizes vision, identity, brand, content, product, technology, growth, delivery, and proof around one governed truth.
- Public métier agents make that partnership concrete by owning outcomes instead of returning isolated technical output.
- The offer is strongest when framed around better judgment, reduced ambiguity, continuity, and verified outcomes, not raw coding speed.
- The first public story should stay simple: ShipGlows helps solo founders turn their business intent into shipped, verified product outcomes with agents.
- Environment and server operations demonstrate that the partnership reaches delivery; they should not lead the category story.
- Git-backed milestone persistence, interruption recovery, and explicit local/backed-up/deployed states are high-impact trust proof that the partnership protects real work beyond file generation.
- Small teams should still be able to recognize themselves in the product, but as a secondary audience rather than the lead headline.
- The partnership is delivered by ShipGlows itself. There is no consulting, diagnostic, implementation-mission, or human-accompaniment offer behind the message.
- The managed Cockpit is in development. Label any demonstration accordingly. Do not promise public access, pricing, a waitlist or signup.

## Positioning

- Category: a business framework for humans and AI agents.
- Ambition: create distinctive identities, build businesses that make an impact, and give every ambition solid technical execution.
- Behavior: a business-aware delivery partner that challenges, recommends, owns, and proves.
- Mechanism: shared governed context, public métiers, explicit contracts, bounded chantiers, execution capabilities, and verification.
- Not “another coding assistant”.
- Not “just a server CLI with PM2 helpers”.
- Not “just a methodology or a bundle of prompts for agents”.
- Not a general-purpose PaaS or platform manager.
- Not an agency, consultancy, fractional team, diagnostic service, or implementation service.
- Best current positioning: a business framework that lets founders, teams, and agents work from the same truth to shape a distinctive identity and carry business ambitions into verifiable outcomes.

## Channels

- Technical documentation and examples.
- Content explaining spec-first execution, observability of success/failure, and artifact-based workflow design.
- Demonstrations of fresh-thread onboarding and reduced context rebuild cost.
- Founder-facing content around clarity and shipping without fragile agent loops.

## Conversion Path

- First contact through docs, examples, or technical content.
- Interest through the concrete mechanics: `AGENT.md`, `shipglows_data/technical/context.md`, `shipglows_data/workflow/specs/`, verification, lintable metadata.
- Adoption through confidence that the product improves the reliability of real work, not toy demos.
- The current motion should stay product-led and compatible with a solo-founder audience; it must not route users toward a service consultation or delivery mission.
- The public story should make clear that declared products, sales surfaces, and public claims are governed with explicit proof rather than improvised copy.
- A conversion path for the managed Cockpit requires a separate product decision establishing its audience, offer, proof and availability.

## Proof Points

- Dedicated context layer for fresh agents.
- Clear routing toward business, product, GTM, architecture, and guidelines.
- Spec, readiness, start, verify workflow.
- Observable success/error behavior discipline.
- Metadata-linted documentation contracts.
- Audit and verification skills built into the same framework.
- Real server operations tooling in the same operating model.
- Exact-scope milestone commits and remote pushes, lightweight recovery preflight, and explicit separation between backup and deployment.
- Product governance for declared products: inventory, sales surfaces, delivery paths, and claim coherence.
- A shared business-context mesh and guided refresh loop that can improve governing truth before dependent work continues.

## Objections

- “This looks heavier than just prompting harder.”
- “Is this a methodology or an actual product?”
- “Is this just a server script plus a few helpers?”
- “Do I need all the docs before I get value?”
- “Is this only for Bash/server-heavy repos?”

- "Is this genuinely business-aware, or only a technical workflow described in business language?"

## KPIs

- To be defined once there is an explicit site and funnel.
- Early candidate signals: activated repos, repeated use of spec/verify loop, reduction in context-restatement, docs adoption across projects.
- Business model is not defined yet; pricing and revenue KPIs remain open hypotheses.
- Service leads and consulting revenue are not target signals. Any future Cockpit SaaS metrics require a real product and a separately confirmed GTM contract.

## Evidence Limits

- The current GTM contract is reviewed enough to guide wording and funnel experiments.
- It is not reviewed enough to justify aggressive commercial claims or mature revenue assumptions.
- It provides no evidence for selling Cockpit or implying a human service layer.
