---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-07-17"
updated: "2026-12-27"
status: active
source_skill: 008-sg-customer
scope: customer-audit-playbook
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: ["skills/008-sg-customer/SKILL.md", "skills/references/controversial-and-underground-topics-doctrine.md"]
depends_on: []
supersedes: []
evidence:
  - "Formalize sg-customer modes and playbooks spec"
  - "Operator choice O1 2026-12-09: focus periodic audit on UX practicality, comprehension, friction, trust, and recovery with an experience verdict; route composition alternatives to critique."
next_step: "/103-sg-verify 008-sg-customer"
---

# Customer Audit Playbook

Use only for `008-sg-customer audit [scope]`: an existing customer journey, screen, setup path, or shipped change. Inspect product context and observed evidence before finding faults; invent no user research, metrics, or external feedback.

## Audit Contract

Report target user, primary task, immediate comprehension & mental model, cognitive load & choice clarity, first meaningful success, usefulness, friction, trust, visible states, recovery, accessibility/device-fit, doc/editorial status, and smallest owner/proof route. If customer feedback or competitor claims are material, load source-intake classification and separate customer voice from verified fact. When auditing a ShipGlows product with `.shipglows.product-updates.json` (What's New, roadmap, feedback, or release communication), run read-only `shipglows-product-audit site <repo>` (and `tools/feedback_triage.py inbox` per `product-feedback-triage.md` when stored feedback, requests, or pending roadmap comments are in scope) as baseline evidence alongside journey review.

## Verdict And Scope Boundary

When invoked with a health-dimension scope (`experience: ...`) or asked for a `shipglows-verdict`, end with one `shipglows-verdict` block (`"dimension":"experience"`) per `$SHIPGLOWS_ROOT/skills/references/audit-verdict-contract.md`. Score only observed practicality, comprehension, friction, trust, or recovery barriers so periodic health stays stable; never downgrade a healthy screen for subjective layout taste. Route "is there a better way to display or compose this page/flow?" to `008-sg-customer critique`.

## Findings

For each finding, name evidence, customer consequence, severity/confidence, recommended outcome, and owner. A design observation may say a state is unclear but routes visual craft to `006`; public wording to `007`, documentation ownership to `300`, manual proof to `107`, non-auth browser evidence to `108`, auth diagnosis to `109`.

## Stops

Do not call a route trustworthy without an observable first success and recovery path. Permissions, billing, privacy, data, integrations, settings, and external accounts must state value, optionality, consequences, safe deferral, and recheck/recovery; reject dark patterns in *our own* product/UX flows and unsupported claims (without ever restricting editorial coverage that exposes, analyzes, or debunks dark patterns per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`).
