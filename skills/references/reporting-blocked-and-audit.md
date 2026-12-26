---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.5.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-26"
status: active
source_skill: 900-shipglows-core
scope: reporting-blocked-and-audit
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/reporting-contract.md
  - skills/references/strategic-choice-contract.md
  - skills/references/audit-verdict-contract.md
depends_on:
  - artifact: "skills/references/strategic-choice-contract.md"
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "Extracted from reporting-contract.md in wave 13."
  - "Operator decision 2026-08-13: unfinished chantier choices must support strategic business steering and guided follow-up."
  - "2026-10-14: app-launched audits must end with a machine-readable verdict so the Cockpit can record their result."
next_review: "2026-11-12"
next_step: none
---

# Reporting Blocked And Audit

## Failure And Partial Rule

Concise is not vague: state the blocker in user terms, redacted proof, safest next step, and whether work can continue or ship. Never claim completion without required proof.

## Unfinished Chantier Choice

Continue safe authorized work unasked. When a decision, authority or steering is needed, ask one plain-language question in the integrated T3 Code prompt without repeating options in chat (else in chat). Apply the contract already selected by the reporting owner: offer 2–3 real options recommending the best business direction. Choices must never expose skill names, slash commands, lifecycle labels, internal owners or topology.

External waits or missing proof without a choice report evidence, limits and recovery—never invented options; continuation never expands authority.

Use `Questionner`/`Réorienter` only for steering with useful guided follow-up; omit on completed work.

## Audit Reports

User-mode audits address a non-developer product founder findings-first in **5–10 lines max** unless detail is requested: scope, status, the 3–5 highest-severity stakes, proof gaps, `Chantier potentiel` if relevant, and one T3 Code prompt for next steps. Never dump exhaustive inventories, code, symbols, `file://` links or backtick clutter; use matrices only if comparison changes the decision. Full inventories, scoring, commands and handoff notes belong to explicit `report=agent`/`full-report`.

When the invocation asks for a `shipglows-verdict` block or names a health dimension scope (`seo: 406-sg-seo audit`), load `$SHIPGLOWS_ROOT/skills/references/audit-verdict-contract.md` and end the final message with exactly one verdict block, after the report, in every report mode.

## Recurrence-Claim Boundary

Report a local repair only for the cause and context actually tested and name known conditions that could reintroduce it. Do not extend it to other
projects, configurations, or future changes.

Do not say or imply “pour toujours”, “garanti”, “ne se reproduira pas”, or a semantic equivalent unless all three conditions are present: an explicit preventive invariant,
an invariant scope that covers exactly the claimed scope, and focused
mechanical proof that was run for that invariant. A generic lint, build, or
audit never proves that operational invariant on its own.
