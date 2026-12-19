---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.5.0"
project: ShipGlows
created: "2026-07-15"
updated: "2026-10-20"
status: active
source_skill: 900-shipglows-core
scope: skill-maintenance-lifecycle
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/900-shipglows-core/SKILL.md
  - skills/references/master-workflow-lifecycle.md
  - skills/references/skill-instruction-layering.md
  - skills/references/skill-code-index.md
depends_on: []
supersedes:
  - skills/009-sg-skill-build/SKILL.md
evidence:
  - "2026-07-15 operator decision: consolidate internal skill maintenance under 900-shipglows-core."
  - "2026-08-17 operator correction: bounded daily skill repairs prioritize construction, focused proof and prompt push; global audits and full suites belong to explicit high-assurance work."
  - "2026-08-27 DX ownership split keeps this playbook skill/doctrine-specific while Core routes runtime and multi-plane targets to direct sibling packs."
next_step: "/103-sg-verify consolidate skill maintenance under shipglows core"
---

# Skill Maintenance Playbook

Use for `900-shipglows-core build <skill, skill path, doctrine, activation, or skill-maintenance goal>`. Runtime targets under `cli/`, `local/`, `tui/`, or the installers belong to `dx-runtime-maintenance.md`; cross-surface targets belong to `system-coherence.md`. `900` is internal-only, but this mode may maintain a public skill; public-surface checks then apply to that target, never to `900` itself.

## Resolve, Place, And Gate

1. Resolve one explicit ShipGlows skill or app-blueprint target under `$SHIPGLOWS_ROOT`; reject generic third-party generation, unscoped repository refactors, a missing target, invalid invocation name (lowercase letters, numbers, hyphens; no edge/double hyphen; max 64), ambiguous spec, or unapproved invocation rename.
2. Search adjacent skills and shared references for overlap. Prefer an existing mode, reference, or shared doctrine; create a domain skill only for a distinct trigger/outcome and a master only for a distinct multi-owner lifecycle. Record the placement decision.
3. For an exact, low-risk correction with resolved authority, owner and proof, use a mini-contract and execute directly. Non-trivial work follows `100-sg-spec -> 101-sg-ready -> 102-sg-start -> 103-sg-verify -> 104-sg-end -> 005-sg-ship`; its spec must be `ready` before editing. Material semantic, routing, security or authority changes never qualify merely because the diff is short. Route unresolved scope to `700-sg-explore`.
4. Blueprint extraction from a source app is the explicit exception: load `skills/references/app-blueprints.md`; it produces a blueprint, not a product spec, and does not invent a readiness gate.

## Build The Contract

1. Before a contract edit, load `decision-quality-contract`, `skill-instruction-layering` and `spec-driven-development-discipline`; before mutation, apply `mutation-plan-approval`. Reuse current loaded text. Load `question-contract` before an actual operator question, `operator-partnership-contract` for unresolved sparse intent or partnership decisions, `master-workflow-lifecycle` for non-trivial lifecycle work, and `task-application-loop` when applying a task list. Use main-only for one cohesive bounded stream; load `master-delegation-semantics` before dispatch when isolation or independent review helps. Parallel writes still require ready, non-overlapping batches.
2. Define a pressure scenario and proof path before editing; change one bounded task slice at a time. Prefer a shared-reference repair unless the behavior is activation-critical and owner-specific.
3. Keep `SKILL.md` an English activation contract: concise mission, scope, modes/references, stops, validation, report/lifecycle trace. Move procedures, matrices, and examples to bounded references. User-facing prompts/reports use the active language.
4. Preserve security and ship scope: never expose secrets, strengthen unproven claims, rename an invocation without approval, or include unrelated dirty files. Record `fresh-docs not needed`, `checked`, `gap`, or `conflict`; a behavior/safety gap blocks progress.

## Runtime, Surfaces, And Proof

1. On a new/renamed invocation directory, require `agents/openai.yaml` display name to equal the exact invocation key when that file exists. Check current-user links with the native command for the host. On Windows, run `shipglows skills status` in PowerShell; it reads the linked developer channel and invokes the PowerShell checker. On Unix, use `tools/shipglows_sync_skills.sh --check --all` with the active ShipGlows root. If links need repair and repairs are authorized, use the matching native repair path, then check again. Non-link collisions block. Install-wide distribution and runtime reload are separate, explicit follow-ups.
2. Use `900-shipglows-core refresh <target>` for broad semantic rewrites, public routing/packaging changes, security-sensitive contracts, explicit audits, and release preparation. A bounded daily contract repair may record `refresh deferred` or `refresh not needed` when one focused pressure-scenario proof covers the observed failure. For target `900-shipglows-core`, ordinary self-refresh stays prohibited; high-assurance work uses the spec-backed independent manual review from `skill-refresh-playbook.md`.
3. Daily validation starts with zero or one focused scenario/contract check. Run metadata lint, `audit_shipglows_skills.py`, budget audit, full suites, or all-skill runtime sync only when the changed surface or an explicit release/health/security/audit goal makes that evidence material. Affected-skill runtime sync remains appropriate when runtime discoverability changed.
4. Load `skill-context-budget` before changing references, loading triggers, shared normative text, protections, activation bodies or discovery/public metadata; apply its Loading Change Gate even when files shrink. Do not spend daily implementation time on unrelated global health evidence.
5. Align help, routing, README/workflow/lifecycle docs, and public skill pages (write or reshape a skill `README.md` from `skills/README_TEMPLATE.md`) when the target's discoverability, promise, or invocation changes. Preserve the target's approved visibility; a brand-new material skill workflow is public by default unless its ready spec explicitly approves an internal-only exception. This policy never publishes internal-only `900`. Report both `Documentation Update Plan` and `Editorial Update Plan` as complete, no impact, or blocked.
6. For a bounded correction, Core completes focused proof and the applicable reporting/reflection gates directly; no nested lifecycle activation is required solely to mark it done. Non-trivial work routes verification to `103-sg-verify` and retains the lifecycle's closure/ship gates; this playbook does not waive them. Keep source, runtime/reload, docs/editorial and delivery claims evidence-backed; never infer deployment authority from completion.
