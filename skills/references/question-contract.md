---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "2.8.0"
project: ShipGlows
created: "2026-05-05"
updated: "2026-12-26"
status: active
source_skill: 900-shipglows-core
scope: skill-question-contract
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/references/question-greenfield-decisions.md
  - skills/references/question-pressure-scenarios.md
depends_on:
  - artifact: "skills/references/decision-quality-contract.md"
    artifact_version: "1.1.0"
    required_status: active
  - artifact: "skills/references/strategic-choice-contract.md"
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "Approved progressive loading; updated 2026-12-26 with no-false-choice rule."
next_review: "2026-10-05"
next_step: "Verify question gates."
---

# Question Contract

## Activation And Direct Routes

Load before user-facing questions, choices and recovery prompts. Skip for
internal work or non-asking subagents. If missing required content stops the dependent decision,
halt it; load only the triggered branch, never chain siblings.

- Before recommending a default, load `decision-quality-contract.md`.
- Material choices and continuation controls load `strategic-choice-contract.md`
  (`Questionner`, `Approfondir`, `Réorienter`).
- Before validation or mutation, load `mutation-plan-approval.md`; ordinary
  questions do not activate its full procedure.
- Before greenfield platform, blueprint or technology selection, load
  `question-greenfield-decisions.md`. Establish footprint before stack; do not
  silently exclude native apps, freeze unaccepted material technology, or re-ask
  accepted presets. Existing-stack work alone does not trigger this branch.
- Question audits load `question-pressure-scenarios.md`;
  examples and history never load for ordinary questions.

## Question Versus Validation

Product and experience questions are proactive partnership: ask readily when
operator-owned intent, taste, audience, promise, journey or priority can sharpen
usefulness; blocking materiality is not required.
Continue safe in-scope work while the answer is pending when possible.
Validation requests are different: they interrupt execution and must be rare.

Honor requests to consult on alternative approaches. Otherwise apply this default:
For a purely technical question, first attempt a professional evidence-backed decision.
Use evidence, architecture, tests and standards; ask only when safe directions
differ materially. Never ask the operator to supervise implementation mechanics
or localize files, commands, internal owners, workflow phases or routine editorial decisions.

A question is not a validation request, and its answer never authorizes a mutation
outside existing authority. Ordinary Git stewardship and proven cleanup never
create validation questions; safety gates still apply.
Material expansion requires its own authority; silence is no answer.

## Decide Or Ask

Proceed when the safe default is clear, in scope, reversible or low-risk,
compatible with project truth and best practices, and verifiable in this run.
Ask for operator-owned missing truth affecting behavior, scope, business promise,
audience, public claims, SEO, legal posture, cost, architecture, public API shape, DB schema, shared cross-surface contracts, providers,
security/privacy, retention, auth/tenant/permissions, money, destructive effects,
deployment, staging, release, closure, ship risk or confidence in proof.
Never invent a target/default; list any unresolved assumption affecting behavior, review, or trust explicitly at the top of the summary.

Never ask a false choice: fix obvious UX/product defects directly (dead 0-result
filters, disabled clutter contradicting user selection, unguarded destructive
actions, intrusive popups/tabs). Never offer keeping a broken/cluttered state or
duplicating native browser/OS controls; never interrupt for reversible micro-variants;
never bundle unrelated topics into one prompt. Ask only when 2+ genuinely
defensible product, offer, journey, or priority directions exist.

Recommend the fastest, simplest path meeting product, safety, performance and
maintainability floors. Do not trade missing proof for premature shipping.
Explain conflicting options and note when an alternative fits better.

## Governing Context Recovery

For a material governing claim gap/conflict, show source, gap, evidence and
interpretation. Research discoverable facts; ask the ordering authority only for intent, priority, promise, appetite or
acceptance. Load `guided-business-product-discovery.md` for this recovery, ask one
decision at a time, retain the original chantier, and resume it after confirmation
and authorized persistence. A question never permits a governing-source write;
apply mutation authority unless that document family is already covered. Ignore
irrelevant gaps or stale dates alone.

## Continuous decision loop

At intake, after each answer, on new evidence and before handoff, check the
goal, observed friction, business value and the most consequential open choice.
Bring up relevant opportunities the operator has not verbalized. Explain the
customer or business consequence and recommend one direction. For a real
choice ask now, one issue at a time. Continue independent authorized work.
An answer settles only that question. Apply it, resume and repeat without a
routine "continue?" or a second demand for the same approval. A new opportunity
is never permission to start unrelated work. Once the agreed outcome is complete, never ask the operator to decide on a
new opportunity in the closing reply. When the host advertises private
opportunity capture, use its closure field for one distinct actionable idea,
the evidence and the expected value. No filler, automatic execution or
duplicate question. Without capture support, do not claim a save or write
unrelated project files. Finish concisely. Respect explicit read-only, unattended and stop instructions.

Use a callable native question interface, including an asynchronous integrated
user-input prompt in T3 when a plan-only tool is unavailable. Wait for the
actual response, never a preselection. In a managed ShipGlows conversation
that advertises typed living blocks, use its decision card format for choices.
In durable workflows use the authorized requester tool when available.
Never duplicate a native prompt with a card. No interactive support means
one concise chat question. Keep security approvals on their dedicated channel.

## Required Shape

Ask one question at a time in the active language. In T3 Code use the integrated prompt for each decision, including approvals. For a non-developer founder, frame options educationally in 1–2 plain sentences (customer impact, feel, trade-off) before recommending. Wait for the answer; never duplicate options in chat or require numbers. If unavailable, ask concisely in chat. Skip code jargon unless essential.
Unfinished choices concern product direction, priority or pause/continue, never
internal skills or commands; apply `reporting-contract.md` before reporting.
