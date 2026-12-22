---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.6.1"
project: ShipGlows
created: "2026-08-13"
updated: "2026-12-22"
status: active
source_skill: 900-shipglows-core
scope: context-quality-contract
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/000-shipglows/SKILL.md
  - skills/301-sg-context/SKILL.md
  - skills/101-sg-ready/SKILL.md
  - skills/102-sg-start/references/execution-contract.md
  - skills/103-sg-verify/references/verification-baseline.md
  - skills/references/reporting-agent-handoff.md
  - skills/references/conversation-continuity-contract.md
  - tools/test_context_quality_contract.py
  - tools/context_history.py
  - skills/references/context-history-and-head.md
  - skills/references/documentation-reflection-gate.md
  - skills/104-sg-end/SKILL.md
  - skills/005-sg-ship/SKILL.md
depends_on:
  - artifact: skills/references/intent-to-outcome-autonomy.md
    artifact_version: "1.2.0"
    required_status: active
supersedes: []
evidence:
  - "Operator decision 2026-08-22: context capsules resolve business, brand, product, outcome, surface, and work item, not a software-only chain."
  - "Operator approval 2026-08-13: context quality is shared lifecycle work; contextual MCP capabilities need a portable native fallback."
  - "Operator approval 2026-08-21: material context drift routes through the conversation-continuity and restart-handoff contract."
  - "Operator approval 2026-08-25: a bounded worktree-local Context Head may accelerate resume when derived from immutable events and revalidated against canonical truth."
  - "Operator correction 2026-09-01: closure refreshes invalidated context and maps task-owned code changes before documentation impact."
next_review: "2027-01-22"
next_step: "/103-sg-verify context quality contract"
---

# Context Quality Contract

## Purpose

Use the minimum sufficient context for a correct decision, scaled by consequence. This contract qualifies working context without creating a truth registry, requiring exhaustive reading, or making a cache authoritative.

## Context Capsule

Carry one compact `Context Capsule` across routing, readiness, execution, verification, compaction, and explicit agent handoff:

- `target`: `project -> business/brand/product -> outcome -> surface -> work item`;
- `accepted_outcome` (accepted outcome): observable result, stage, scope, invariants, and forbidden outcomes;
- `qualified_truth`: material claims with state, canonical source pointer, relevant version/date, and applicability boundary;
- `constraints`: product, security/data, architecture, design, runtime, external behavior, and proof surfaces that apply;
- `evidence`: inspected files/state, decisions, current official sources, and proof already obtained;
- `gaps`: material unknowns, stale claims, conflicts, proof limits, and their owner/action;
- `next_action`: the next safe decision or execution step.

The capsule is working state; do not persist it separately when governed artifacts already hold the truth.

Every capsule carries one `read receipt`: not a source of truth, not a second registry.

- `served`: each source actually used, with a pointer, its evidence state, and a short reason code. No source body.
- `withheld`: each considered source that was not served, with a pointer and a reason code (`not_needed`, `absent`, `unreadable`, `stale`, `private`, or `no_permission`). No withheld body, excerpt, or value.
- `verdict`: exactly one of `context_ready`, `context_partial`, `context_conflict`, or `context_stale`.

`context_ready` is forbidden while any material claim is `unknown`, `hypothesis`, `conflict`, or `stale`. A derived discovery capsule stays `context_partial` until those claims are revalidated against canonical sources. A receipt that copies served or withheld text is invalid. Public skills build it from project files and observed git or runtime state, never from a private application.

For material work in an adopted repository, lifecycle owners obtain or refresh one bounded capsule automatically through `301-sg-context`; each selected item keeps reason codes, authority, certainty and freshness, and missing seeds, unsupported relationships and truncation stay explicit gaps. Small exact tasks keep a cheaper targeted retrieval path. Task text is never persisted in graph caches or evaluation telemetry.

## Evidence States

Qualify every material statement as exactly one of:

- `confirmed`: explicitly accepted operator decision within its authority;
- `evidence_backed`: supported by an inspected canonical source or observed state;
- `hypothesis`: useful inference awaiting proof or confirmation;
- `unknown`: materially unresolved;
- `stale`: once supported, now invalidated or outside its freshness boundary;
- `conflict`: applicable authoritative sources disagree.

Preserve states through summaries and handoffs. Never upgrade a hypothesis, unknown, stale claim, or cache preview by repetition; a downstream owner upgrades only with new evidence and keeps its source.

## Authority And Sufficiency

Resolve claims through the applicable owners, normally: canonical project truth; observed repository and runtime state; explicit operator decisions; current official documentation for external behavior; then memory and cache for discovery. Claim type matters: observed code cannot prove product intent, and a stale document cannot override current runtime behavior. A new operator decision that changes canonical truth triggers its owned update, never a second truth.

Memory and cache never becomes a source of truth. When it contradicts an applicable owner, keep `conflict` visible until reconciled. Private context stays redacted and follows its storage/retention authority.

Select sources by decision impact, authority, freshness, and risk. File count and token count are ceilings, not evidence of sufficiency. An explicit prototype uses stage-appropriate context; production-only ceremony is not added unless its risk or promised outcome requires it.

## Verdicts

- `context_ready`: target and outcome resolved; every material claim authoritative and fresh enough for the next action.
- `context_partial`: bounded exploration or reversible diagnosis may continue, but a named gap blocks dependent claims or mutation.
- `context_conflict`: applicable authoritative sources disagree; dependent decisions and mutation stop until reconciled.
- `context_stale`: an invalidation signal affects a material claim; revalidate it before dependent work.

An unresolved target blocks dependent mutation. Do not call context ready merely because a retrieval tool returned files.

## Targeted memory retrieval

Apply current operator preferences and active project constraints first. When a prior decision matters and its wording or file is uncertain, use the codebase MCP `memory_search` or `s recall --query "<short topic>"` in the selected project root. Supply known relative paths with `--path`. Use a minimal non-sensitive topic. Follow the returned source pointer and confirm current applicability. An empty result, a partial list or an unavailable model is not evidence that no rule exists. Never copy private operator notes, credentials or conversations to another project or to a search service. The authorized original application alone resolves historical messages.

## Invalidation And Refresh

Re-evaluate the capsule when Git `HEAD`/branch or dirty state, spec/version/status, dependency/lockfile, environment/runtime, confirmed product decision, external source/version, or validation target changes. Revalidate only dependent claims and consumers; do not reload the whole repository. Preserve unaffected claims.

When the selected project adopts `skills/references/context-history-and-head.md`, check its worktree-local `CONTEXT_HEAD` before broader reconstruction. A fresh head is a bounded discovery projection, never canonical truth. A stale or missing head is regenerated only with mutation authority, otherwise rendered without persistence or replaced by the native targeted fallback. Branch, `HEAD`, worktree, and fingerprint changes invalidate it mechanically.

## Lifecycle Application

- At every milestone apply the project memory check in [the milestone contract](git-milestone-delivery-contract.md#project-memory-at-each-milestone), including local-only work. The project corpus must support resumption without the chat.

- Routing resolves target and outcome, loading this contract only when sufficiency, authority, freshness, or conflict can change the route.
- Readiness blocks material `unknown`, `stale`, or `conflict` states and requires a capsule sufficient for a fresh agent.
- Execution revalidates invalidated claims before writes and preserves stage, invariants, authority, and proof boundaries.
- Verification compares the accepted capsule with the implementation and evidence; valid work serving the wrong outcome is not verified.
- Documentation reflection, closure and full-close shipping resolve task-owned changed paths, refresh only invalidated capsule claims, and use `code-docs-map.md` before documentation classification. A stale/absent derived view uses the targeted canonical fallback; it never permits an optimistic verdict.
- Explicit agent handoff carries the capsule or an exact pointer plus deltas; compaction preserves evidence states and source pointers.
- Load `conversation-continuity-contract.md` when context quality may justify ending the active conversation; length or compaction alone is never sufficient.

## Stop Conditions

Stop or downgrade when the target is unreliable; a material source is inaccessible, stale, or contradictory; private context would be exposed; tools cannot establish equivalent evidence; or further reading no longer changes a decision. Ask only for operator-owned truth that safe inspection cannot establish.
