---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-05"
status: active
source_skill: 900-shipglows-core
scope: long-chantier-execution-fidelity
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/chantier_decision_log.py
  - skills/references/skill-execution-fidelity.md
  - skills/references/task-application-loop.md
  - skills/102-sg-start/references/execution-contract.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/106-sg-fix/references/bug-fix-workflow.md
  - skills/003-sg-bug/references/bug-state-routing.md
  - skills/001-sg-build/references/build-delivery-route.md
  - skills/709-sg-auto/SKILL.md
  - skills/709-sg-auto/references/auto-improvement-loop.md
  - skills/708-sg-blitz/SKILL.md
  - skills/708-sg-blitz/references/blitz-credit-window-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Multi-step chantier and autonomous loop drift prevention: verbatim step tracking, attack-the-premise circuit breaker, and append-only TSV telemetry."
next_review: "2027-06-05"
next_step: "Validate active chantier decision logs with python tools/chantier_decision_log.py validate"
---

# Long-Chantier Execution Fidelity

Direct leaf reference; it loads nothing else.

## Purpose & Proportionality Boundary

Prevent silent step omissions, repetitive blind patching, and context-drift across multi-step chantiers (`001-sg-build`, `003-sg-bug`, `102-sg-start`, `106-sg-fix`, `708-sg-blitz`, `709-sg-auto`).

- **Skip for micro-edits:** clear bounded single-step changes (covered by the Skill Selection Proportionality Gate in `skill-execution-fidelity.md`) do not create decision logs.
- **Activate for long/iterative runs:** use this contract on multi-batch specs, defect loops with repeated failures, and autonomous `708-sg-blitz` or `709-sg-auto` windows.

## Three Fidelity Pillars

### 1. Verbatim Playbook Checklist + Explicit `skip: <reason>`

- Materialize active playbook steps as explicit `step_id` entries before execution.
- Never silently omit an uncomfortable step. Any omitted step must be logged with `status=skipped` and `decision_or_skip_reason` beginning with `skip: <reason>` explaining the exact scope or posture exclusion.

### 2. Attack-the-Premise Circuit Breaker (2-Failure Rule)

- Whenever two consecutive `failed` attempts share the same hypothesis/premise (or same failing step hypothesis) without resolving the defect, **STOP patching inside that same hypothesis**.
- Log `status=premise_challenged` naming the challenged assumption and explicitly test an alternative premise (wrong root cause, stale fixture, wrong environment/mode, wrong spec contract, or wrong component boundary) before attempt 3.

### 3. Compact 8-Column Append-Only TSV Decision Log

Use `tools/chantier_decision_log.py` (`init`, `append`, `validate`, `summary`) with exact columns:

- `ts_utc` (`YYYY-MM-DDTHH:MM:SSZ`)
- `phase`
- `step_id`
- `action`
- `status` (`planned | in_progress | done | failed | skipped | premise_challenged | blocked`)
- `hypothesis_or_premise`
- `decision_or_skip_reason`
- `evidence_ref`

Canonical storage paths:

- Autonomous `708-sg-blitz` / `709-sg-auto` runs: `<frozen-root>/.shipglows-blitz/decisions/<run-id>.tsv` (gitignored root-local coordination state; valid alongside `.shipglows-blitz/claims/` and safe under `#nolocal`).
- Spec or bug chantiers: `<project-root>/shipglows_data/workflow/history/<chantier-slug>.decisions.tsv`.

## Guardrails & `#nolocal` Preservation

- Reject secrets/tokens, raw tabs/newlines/control chars, path traversal, and symlinks leaving the frozen project root.
- Under `708-sg-blitz` (`#nolocal`), recording decisions in `.shipglows-blitz/decisions/<run-id>.tsv` stays static local bookkeeping only: never invoke builds, tests, lint, servers, or Git commits.
- Check `python tools/chantier_decision_log.py validate --strict-loops --log <path>` before claiming completion on long chantiers to ensure zero unchallenged 2-failure premise loops remain.
