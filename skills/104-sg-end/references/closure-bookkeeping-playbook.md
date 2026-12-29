---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.13.1"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-23"
status: active
source_skill: 104-sg-end
scope: closure-bookkeeping-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/104-sg-end/SKILL.md
  - skills/references/zone-memory-and-impact-gate.md
  - tools/zone_memory.py
  - skills/references/post-chantier-zone-reflection.md
depends_on: []
supersedes: []
evidence:
  - "Wave-5 independent audit restored summary-only and ship-ownership boundaries."
  - "Operator clarification 2026-08-15: documentation reflection must be enforced and visible at closure."
  - "Operator decision 2026-08-16: editorial impact is classified independently and visibly at every closure."
  - "Operator correction 2026-08-17: clean completed daily work proceeds to bounded commit/push by default instead of accumulating locally."
  - "Operator approval 2026-08-30: changelog impact is classified visibly for every managed-repository closure and significant history capture is bounded to one event."
  - "Operator correction 2026-09-01: closure documentation status must come from changed-path mapping and refreshed context, not report prose."
  - "Operator correction 2026-09-01: closure must classify editorial alignment separately from editorial/product opportunity."
  - "Operator decision 2026-11-22: closure merges the capability delta into the living capability spec before `closed`."
  - "Operator correction 2026-11-28: a delivered feature updates CHANGELOG, declared public roadmap and TASKS.md together, per the gate's Delivery Records."
  - "Alignment 2026-12-04: preserve waiting state on open human approvals and emit passive rec: recurrences without copying order_id/run_id/signal_id."
next_step: none
---

# Closure Bookkeeping Playbook

Use this playbook for all closure bookkeeping decisions.

## Execution mode and closure result

Choose execution mode `full`, `partial`, or `summary-only`. Then record one result:

- `closed`: implementation, proof, closure tracking, and source-of-truth sync are complete.
- `partial`: work advanced but one or more critical proof or docs gates remain.
- `deferred`: unresolved owner exists and is explicit.
- `blocked`: missing context or safety gate prevents safe closure.
- `not applicable`: only closure narrative requested.

In `summary-only`, produce a read-only summary with no tracker, changelog, memory, spec, or archive mutation.

If proof or ship is not complete, never set `closed`.

## Pre-flight checks

- Load `shipglows-owned-preflight.md`.
- Load `closure-archive-guard.md`.
- Load `documentation-reflection-gate.md`.
- Load `context-quality-contract.md` when structured context is adopted.
- If a product decision is reused, route through `product-decision-chain.md`.

## Step 1: Track summary

- Distill what was done, what failed, and what is truly complete.
- Preserve a direct boundary with unresolved proof.

## Step 2: Closure status

- Set `closed` only if evidence, proof, and sync are complete.
- On `closed` with one owning spec, record `delivery: closed` and `closed_at: "<YYYY-MM-DD>"` in its frontmatter (outside `summary-only`) so later tidy runs recognize delivered work without inference.
- Before `closed`, when the owning spec has a `## Capability Delta` naming a capability, apply `Capability Delta Merge` from `closure-archive-guard.md`: run `spec_delta_merge.py <spec> --check`, then merge into `shipglows_data/workflow/specs/capabilities/<domain>.md`. A refused merge keeps the result `partial` with the tool's reason; `summary-only`, `partial`, `deferred`, and `blocked` merge nothing.
- Use `partial` when residual risk or stale docs remain.
- Use `blocked` on missing context, missing tests, or unresolved safety gates.

## Step 3: documentation reflection

- Resolve the exact task-owned changed paths, revalidate the bounded capsule after Git/spec/lockfile invalidation, and use a fresh Context Head or targeted canonical fallback.
- When `shipglows_data/memory/` or `shipglows_data/technical/code-docs-map.md` exists, run `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (`skills/references/zone-memory-and-impact-gate.md`) to cross-check `docs_to_align` and confirm no `verdict=blocked` zone invariant remains unresolved before `closed`.
- Compare every changed code path with `shipglows_data/technical/code-docs-map.md`; missing coverage is `needs review`.
- Classify documentation as `updated`, `not impacted — <concrete reason>`, or `needs review — <surface>`.
- Apply directly mapped impacted documentation updates before setting `closed`.
- A material `needs review` result forces `partial`; tests, builds, tracker state, or Git state cannot override it.
- Include the exact classification visibly in every closure report, including `not impacted`.

## Step 3b: editorial reflection

- Classify existing-surface alignment independently as `updated`, `not impacted — <concrete reason>`, or `needs review — <surface>`.
- Inspect declared public surfaces and user-visible promises; documentation status never substitutes for this classification.
- `No declared public surface` is a valid no-impact reason when project evidence proves it.
- Apply directly mapped public updates already inside approved scope before setting `closed`; otherwise a material `needs review` result forces `partial`.
- Include the exact editorial classification visibly in every closure report and never create filler content to satisfy the gate.
- Separately classify editorial/product opportunity as `candidate`, `no evidenced opportunity`, or `not assessed` from current evidence only.
- Alignment `not impacted` never means no opportunity; `not impacted` plus `candidate` is valid.
- A credible candidate is non-blocking and may be surfaced in `🧭 SUITE`, but never authorizes content, product work, publication, or a roadmap write.

## Step 3c: post-chantier zone-memory reflection

- Skip completely in `summary-only`.
- When closing a substantive chantier that surfaced a reusable lesson, `premise_challenged` break, or cross-file guardrail, run read-only `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" reflect-candidates --path "<target>" --json` (`skills/references/post-chantier-zone-reflection.md`). If no durable lesson emerged, report `Zone Memory Reflection: no new durable lesson` and create nothing; agents may add/update `guidance` entries after checking `existing_overlaps[]`, while `blocking` invariants always require explicit operator confirmation.

## Step 4: tracker/changelog updates

When authorized to update trackers after Blitz, review the matching audit IDs.
Update verified checks and outstanding scope in place, keeping the original
pass date. Do not mark the entire domain complete from passing patch tests.
Only a conclusive full re-audit adds a complete record with its own date and
resolves the covered partial IDs. Keep this read-only in summary-only mode.

- Skip this step entirely in `summary-only`.
- Apply one compact row for the current task entry.
- For a delivered feature or behavior change, update every applicable record of `Delivery Records` in `documentation-reflection-gate.md` (`CHANGELOG.md` `[Unreleased]`, declared public roadmap, `TASKS.md`; `updates` only after release publication).
- When updating a `TASKS.md` line tied to a server order or pending human approval, use `status: waiting` instead of `done` until that approval resolves, preserving hidden technical keys (`id`, `order_id`, `run_id`, `signal_id`, `dedup_key`).
- When marking a recurring (`rec:`) task `done`, append one passive next occurrence (`status: todo`, fresh `id`, computed `due`) without copying `order_id`, `run_id`, or `signal_id` and without launching an agent; never auto-move completed tasks to `TASKS_DONE.md` unless explicitly requested.
- Keep changelog scoped by intent (Added/Changed/Fixed/Security/Removed).
- Classify the closure as `public-ready`, `internal-only`, `not applicable`, or `needs review`; include the classification visibly beneath `📰 CHANGELOG`.
- `public-ready` confirms safe eligible copy for a declared delivery path, not publication. Published, deployed, or available claims require matching delivery evidence.
- When structured history is adopted, append at most one significant event per closure. Do not create filler events or expose raw internal history to public consumers.
- A material `needs review` result forces `partial`; `internal-only` and `not applicable` remain valid clean outcomes when their reasons are concrete.
- Never claim production readiness from closure text.

## Step 5: next action

- If proof is unresolved, route to `103-sg-verify`.
- If a clean completed daily chantier is not pushed, route directly to `005-sg-ship`; treat delivery as pending until push succeeds, the operator explicitly chooses local-only work, or a concrete blocker is recorded.
- When explicit operator Git rules require per-change local commits and keep push operator-gated, never leave completed changes uncommitted; ensure an exact-scope local commit exists on the current branch (no AI credit) and report push transparently as not performed until explicitly requested.
- If backlog/priority is needed, route to `011-sg-pilotage`.
- If no unique next owner, keep the result explicit and local.
- After ship, report the Resting State sweep of `git-temporary-artifact-lifecycle.md`: `Git: at rest on <branch>` or its one consolidated merge/delete/keep proposal.
- After a `closed` result in a project with `shipglows_data/workflow/`, run `python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/project_docs_tidy_audit.py" . --check`. When it reports `due`, name `300-sg-docs tidy` with its reasons in `🧭 SUITE` as the operational follow-up; closure itself never deletes workflow artifacts.

This playbook never commits or pushes.
