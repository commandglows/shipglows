---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-09"
updated: "2026-12-27"
status: active
source_skill: 008-sg-customer
scope: ux-critique-playbook
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems:
  - skills/008-sg-customer/SKILL.md
  - skills/006-sg-design/references/design-audit-playbook.md
  - skills/references/controversial-and-underground-topics-doctrine.md
depends_on: []
supersedes: []
evidence:
  - "Operator choice O1 2026-12-09: separate stable practicality/friction experience audits from on-demand UX/composition critique comparing 2-3 concrete layout or flow alternatives."
  - "Operator approval 2026-12-22: add information scent to Practicality And Composition Lenses."
next_step: "/103-sg-verify 008-sg-customer"
---

# UX And Composition Critique Playbook

## Activation And Posture

Use only for `008-sg-customer critique [scope]` (`sg-experience critique <scope>`). This mode is strictly read-only and on-demand: it answers *"what is the best way to display this information, compose this page, or structure this flow?"*

- Never emit a periodic Cockpit `shipglows-verdict` block in critique mode; periodic health scoring belongs exclusively to `008-sg-customer audit`.
- Inspect product context and observed screens or routes first; invent no user research, analytics, or conversion proof.

## Task-First Baseline

Before proposing alternatives, establish from observed evidence:

1. **Target user & context:** who uses this surface, how often, and with what expertise or device constraints.
2. **Primary & secondary jobs-to-be-done:** the main decision or action the user came to complete versus supporting tasks.
3. **Current screen or flow reality:** existing layout regions, information grouping, copy, step count, and visible states.
4. **Hard constraints:** platform conventions, narrow/mobile width, accessibility, privacy/permissions, and existing brand or design-system authority.

## Practicality And Composition Lenses

Apply only the lenses relevant to the target task. Pair cognitive/heuristic framing with `$SHIPGLOWS_ROOT/skills/references/human-centered-interaction-heuristics.md` and compare familiar cross-source conventions through `$SHIPGLOWS_ROOT/skills/references/ux-reference-intelligence.md` (user evidence, accessibility, and product authority always outrank reference prevalence):

- **Immediate comprehension & information architecture:** 5-second clarity ("what is this, what can I do first, what happens next?"), grouping by user decision rather than internal schema, signal-to-noise ratio, and **information scent** (labels, icons, counts, and previews let users accurately predict what lies behind a tab, button, or card before clicking instead of guessing or pogo-sticking).
- **Cognitive load & progressive disclosure:** what belongs upfront versus safely deferred, separating the primary CTA from secondary or expert controls, avoiding flat walls of choices.
- **Display & composition fit:** whether the chosen layout grammar (table, cards, list, master-detail, split view, stepper, timeline, inline edit, drawer/modal) matches how the user scans, compares, decides, or acts.
- **Flow & sequencing efficiency:** removable steps, unnecessary context switches, recall burden across screens, premature setup before first value, and dead ends.
- **Edge states, reversibility & trust:** how empty, loading, partial, error, permission, and destructive states behave inside the proposed composition rather than only on the happy path.

## Structured Comparison Output

Compare **Current** against **2–3 concrete composition or flow alternatives** (`Option 1`, `Option 2`, optional `Option 3`). For each option, specify:

- **Structure or sequence:** layout/display pattern or step order (a compact text layout or flow sketch when helpful; never raw code).
- **Task upside:** what becomes faster, clearer, or easier to decide for the target user.
- **Trade-offs & risks:** mobile reflow, information density, discoverability, accessibility, trust, or implementation scope.
- **Evidence level:** `observed`, `heuristic-hypothesis`, or `cross-source-convention` (with source attribution when used).

Close with **one recommended direction**, why it wins for this user and task under the product's constraints, and the smallest next validation (such as a lightweight clickable prototype or walkthrough with real copy per `$SHIPGLOWS_ROOT/skills/references/pre-build-prototype-and-dogfooding-gate.md` before full engineering).

## Claims, Stops, And Owner Handoffs

- Never label heuristic or reference-derived alternatives as `user-tested`, `validated`, `proven`, `accessible`, or `best practice`.
- Preserve `008-sg-customer` consent, permission, optionality, and accessibility boundaries; reject dark patterns in *our own* product/UX flows and direct layout/brand copying (`must_not_copy`), without restricting editorial content that exposes, analyzes, or debunks dark patterns (`$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`).
- Stop and narrow claims when the target user, primary task, or current state is unknown.
- Route approved follow-up by owner mode: visual-system/layout implementation -> `006-sg-design interface` or `006-sg-design redesign`; durable journey contract -> `008-sg-customer flow`; periodic practicality scoring -> `008-sg-customer audit`; public wording -> `007-sg-content`; non-trivial implementation -> `100-sg-spec -> 001-sg-build`.
