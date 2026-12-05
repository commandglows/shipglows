---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-05"
status: active
source_skill: 003-sg-bug
scope: bug-validation-gate
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/003-sg-bug/SKILL.md
  - skills/003-sg-bug/references/bug-evidence-routing.md
  - skills/106-sg-fix/SKILL.md
  - skills/106-sg-fix/references/bug-fix-workflow.md
  - skills/107-sg-test/SKILL.md
  - skills/107-sg-test/references/qa-records-and-routing.md
  - templates/bug_record.md
  - skills/400-sg-audit/SKILL.md
  - skills/010-sg-technical/references/technical-audit-protocol.md
  - skills/references/adversarial-code-review-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Operator approval 2026-12-04: 4-outcome validation gate (PASS, KILL, CHAIN-REQUIRED, DOWNGRADE) before bug reporting or repair."
  - "Inspired by and adapted from Sachin Sharma / Claude-BugHunter, https://github.com/elementalsouls/Claude-BugHunter (4-outcome validation gate before reporting), content licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Changes: reformulated as a defensive bug and customer-feedback triage gate for ShipGlows; no payloads, tooling or offensive procedures reused."
  - "Operator review 2026-12-04: audits must triage P1/P2 findings through the same gate before recording them."
next_review: "2027-06-04"
next_step: none
---

# Bug Validation Gate

Credit: inspired by and adapted from **Sachin Sharma / Claude-BugHunter**
(<https://github.com/elementalsouls/Claude-BugHunter>, CC BY 4.0,
<https://creativecommons.org/licenses/by/4.0/>), reformulated defensively for
ShipGlows bug and customer-feedback triage; no offensive content is reused.

Direct leaf reference; it loads nothing else.

## Discipline: Hypothesis Validated Before Writing

Apply this gate after gathering or reproducing evidence and forming a root-cause
hypothesis, **before** allocating or escalating a durable bug report (`BUG-ID.md`),
proposing a code repair (`106-sg-fix`), or reporting a confirmed defect to the
operator. Audits apply it to each P1/P2 audit finding before reporting it or
writing it to `AUDIT_LOG.md` or `TASKS.md`: `KILL` drops it, `CHAIN-REQUIRED`
lists it as needing corroboration instead of a task, and `DOWNGRADE` records
the lowered severity. In adversarial code reviews (`skills/references/adversarial-code-review-playbook.md`), any `KILL`-triaged candidate stays visible in the review's `Dismissed / Écarté` ledger with its one-line factual rationale so the operator can overrule a filter.

## The Four Canonical Verdicts

Choose exactly one verdict from observed evidence:

- `PASS`: hypothesis confirmed by reproduced or directly observed evidence with
  real user, data, security, or system impact at the declared severity. Proceed
  to the durable bug record, `106-sg-fix`, or operator report.
- `KILL`: hypothesis disproved, by-design behavior, duplicate without new
  impact, or unsubstantiated noise after exhausting safe agent-accessible
  evidence. Drop without creating a new bug report or patch; on an existing
  `BUG-ID.md`, log the rejected hypothesis in `Diagnosis Notes` and transition
  to `wontfix` or `duplicate` with a canonical link.
- `CHAIN-REQUIRED`: isolated observation is insufficient on its own and requires
  combining with another signal, precondition, failure mode, or corroborating
  report to demonstrate real impact. Hold without dispatching a repair or
  alarming report; record the hypothesis and required companion signal
  (`chained_with` / `needs-repro` / `needs-info`) and promote to `PASS` only
  once corroborated.
- `DOWNGRADE`: real defect confirmed, but actual blast radius, exploitability,
  or user impact is materially lower than declared. Explicitly lower severity
  (`original_severity -> effective_severity`) with a factual rationale before
  writing the report or setting repair and ship priority; never silently erase a
  confirmed defect.

## Hard Guards

- Never `KILL` or silently `DOWNGRADE` a verified security, auth/authz,
  tenant-isolation, billing, data-loss, or secret-exposure defect.
- Never waive rendered human validation for user-visible visual defects.
- Preserve redaction at every step: never print or store raw secrets, tokens,
  cookies, PII, or raw payloads.

## Reporting Mapping

- `report=agent`: record `validation_verdict`, `original_severity -> effective_severity`, `rationale`, and `chained_with`.
- `report=user`: translate to plain language (`confirmé`, `écarté`, `à recouper avec un autre signal`, `gravité revue à la baisse`) without internal gate or owner jargon.
