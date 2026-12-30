---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "2.22.0"
project: ShipGlows
created: "2026-05-03"
updated: "2026-12-30"
status: active
source_skill: 001-sg-build
scope: skill-reporting-contract
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems: []
depends_on:
  - artifact: "skills/references/final-report-timestamp.md"
    artifact_version: "1.0.0"
    required_status: active
  - artifact: "skills/references/reporting-agent-handoff.md"
    artifact_version: "1.2.0"
    required_status: active
  - artifact: "skills/references/reporting-blocked-and-audit.md"
    artifact_version: "1.2.0"
    required_status: active
  - artifact: "skills/references/reporting-pressure-scenarios.md"
    artifact_version: "2.3.0"
    required_status: active
  - artifact: "skills/references/documentation-reflection-gate.md"
    artifact_version: "1.4.0"
    required_status: active
  - artifact: "skills/references/editorial-reflection-gate.md"
    artifact_version: "1.0.0"
    required_status: active
  - artifact: "skills/references/reporting-start.md"
    artifact_version: "1.0.0"
    required_status: active
  - artifact: "skills/references/reporting-closure.md"
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "Operator correction 2026-09-03: a green merge-ready owned PR remains active delivery; reconciliation and proven cleanup precede returning control."
  - "shipglows_data/technical/progressive-loading-pilot-baseline.md"
next_review: "2026-11-12"
next_step: none
---

# Reporting Contract

## Select The Response

Work reports first:

- **Simple question:** one missing factual input; no approval.
- **Record confirmation:** save/dedup supplied internal record; reread, confirm saved/present; never imply future work ran.
- **Work report:** code/closure work, evidence-based status, failed/uncertain writes, mixed execution, material/security/permission decisions, audits or requested detailed reports/handoffs.

Simple replies skip leaves/cards/clock; authorization, format, dedup, fresh-read, privacy and attached-spec tracing still apply. Recording completion is not chantier closure.

## Purpose And Direct Branches

Apply matching rows. No reporting leaf chaining. Missing references block reports. Metadata checks existence/version/status only.

| Decision now | Required direct reference under `$SHIPGLOWS_ROOT/skills/references/` |
| --- | --- |
| Presenting a substantive plan for approval | `reporting-start.md` |
| Approved substantive chantier is actually starting | `reporting-start.md` |
| Explicit `report=agent`, `handoff`, `verbose`, or `full-report` | `reporting-agent-handoff.md` |
| Project audit (all modes) | `audit-pass.md` |
| Blocked, partial, risky, security-sensitive, audit, or unfinished result | `reporting-blocked-and-audit.md` |
| Unfinished user result needs operator choices: decision, authority or steering | `strategic-choice-contract.md` |
| Claim underlying work or a chantier closed, complete, done, resolved, or shipped | `reporting-closure.md`, `documentation-reflection-gate.md`, `editorial-reflection-gate.md` |
| Agent handoff lacks a qualified Context Capsule | `context-quality-contract.md` |
| No concrete continuation in the conversation or pending proof/delivery | `next-outcome-selection.md` |
| Context degradation may justify restart, or handoff starts a new conversation | `conversation-continuity-contract.md` |
| Maintenance/testing of reporting behavior | `reporting-pressure-scenarios.md` and only the exercised branches |
| Maintenance/testing of timestamp behavior | `final-report-timestamp.md` |

In `report=agent`, load only agent-handoff for audit/risk detail. Start, recording, closure reflections and continuity remain mandatory when triggered.

## Work Report Modes

Default `report=user`: outcome, current proof, material limits, next action; active language, precise machine labels, no tool or lifecycle narration. Agent detail requires explicit request, not caller identity or blockers.

## User Mode

Default to short plain language at every stage for a non-developer product founder (**5–10 lines max**, no walls or exhaustive dumps). Lead with impact, proof and limits; keep code snippets, symbols, commands, `file://` links and backtick-badge clutter internal unless requested or essential. On audits/open questions, give the 3–5 main stakes first, then one choice. Confirm priorities in one line. During work, proactively surface unresolved choices affecting the agreed result. After completion, route a genuine follow-up silently to the available opportunity inbox instead of prompting for the next project. Never claim an unconfirmed save. Use `question-contract.md` when a real decision is available, even in short mode. Never invent a next step. Use one integrated T3 Code prompt per decision, without repeating options in chat.

Short replies never suppress these automatic user summaries:
- Before substantive work, give the compact start summary once, as part of the approval plan when required. Never repeat it after approval.
- At chantier end, give the compact closure summary. For partial or blocked work show what changed, outstanding items, actual proof, documentation and delivery status without claiming success.
- Even for a small edit, end with documentation impact and actual delivery (verified short commit SHA per repository or explicit reason no commit exists, plus push status). No such footer for simple questions.
Only expanded templates require an explicit request. Preserve checks and approvals.

### Structured reports only

Every explicitly requested structured work report, starts with this header and current Europe/Paris verdict:

```text
🧱 CHANTIER (<local|spec>) : <name>
🎯 VERDICT (HH:mm) : <verdict or status>
```

`🚧 CHANTIER` only when blocked; `(spec)` for one owning spec, else `(local)`. Resolve Europe/Paris HH:mm just before reporting, never reused or UTC; no repeated header.

In `report=user`, omit modified-file lists, paths, counts and technical links unless needed for operator action or explicitly requested. Never dump matrices, phase ledgers, bulk logs or internal commands.

### Structured layout

All work-report states use labelled rows after adjacent headers and one blank line. Keep icon, translated label, optional status and content on one line; one blank line between rows. Prose labels take a colon; status labels (`🧪 PREUVES ✅`) do not. Separate compact items with ` · `; omit inapplicable rows unless mandated. Explicit `report=agent`, handoff, verbose and full-report follow `reporting-agent-handoff.md` instead of this visual layout.

## Reporting Effort Ceiling

A report formats existing required evidence; never create checks, research, docs or content solely for reporting. One meaningful proof suffices; examples are not quotas. Mention progress only when useful.

## Objective Continuity

Only an explicitly requested structured report with a real follow-up contains a `🧭 SUITE` block naming a missing action or proof, never `none`. Use existing evidence. Use next-outcome selection when the next outcome is unclear. A real decision prompt is independent of the structured report format.

An owned merge-ready PR stays active delivery: under Git/GitHub authority, reconcile into the integration branch and clean proven-integrated temp artifacts; report exact blockers.

Continue authorized agent-runnable work until proven, changed, paused or blocked; never expand authority. Stabilize and deliver before suggesting a restart (only the operator starts it; length, compaction or a separate outcome alone is insufficient).

## Persistence And Claim Safety

Commit, push and deploy need separate proof; state actual delivery plainly. Structured reports show `📦 PERSISTANCE ✅ Local · ✅ Git distant · ➖ Déployé` unless `📦 LIVRAISON` covers it; never call edited files “tâche sans mutation”. Include only checks actually run (note failed/skipped/partial). Never expose secrets, tokens, cookies, private logs or personal data.

Local fixes are not universal guarantees without an invariant, matching scope and focused mechanical proof. Show `Agents: <count> · <mode>` only when topology affects trust (directly dispatched agents); one icon per label except compact proof/delivery.

Structured reports only: describe the next outcome and reason without internal routing details.
