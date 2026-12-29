---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.11.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-26"
status: active
source_skill: 005-sg-ship
scope: ship-execution
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: no
linked_systems:
  - skills/005-sg-ship/SKILL.md
  - skills/references/git-temporary-artifact-lifecycle.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/zone-memory-and-impact-gate.md
  - tools/code_antipattern_probe.py
  - tools/zone_memory.py
depends_on:
  - artifact: "skills/references/git-temporary-artifact-lifecycle.md"
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "Operator correction 2026-09-03: every full closure classifies Git state; simple proven-safe cleanup is automatic, while complex or uncertain state receives an exact proposal or blocker."
  - "Operator decision 2026-09-01: proven-integrated task Git artifacts are cleaned automatically under standing stewardship authority without validation prompts."
  - "Wave-2 compaction extracted bounded Git execution from the ship activation contract."
  - "Operator critique 2026-08-16: completed temporary branches and worktrees should be surfaced for cleanup without requiring the operator to notice them."
  - "Operator decision 2026-08-16: task-scoped agent Git artifacts remain owned through a terminal cleanup disposition after integration."
  - "Operator correction 2026-08-17: quick daily shipping uses zero or one focused check when sufficient; broad suites are reserved for release, audit, migration, shared-runtime, or high-risk triggers."
  - "Operator decision 2026-08-21: checkpoint mode commits every coherent validated milestone, while final delivery pushes all owned commits before clean closure."
  - "Operator clarification 2026-08-21: checkpoint mode also pushes every validated milestone so no accepted slice remains only on the local machine."
  - "Operator correction 2026-08-27: temporary-artifact cleanup must reconcile every task-owned managed process through an exact, verified terminal disposition."
  - "Operator decision 2026-12-26: run bounded read-only adversarial review on uncommitted changes (--base HEAD) by default before committing substantive authored code, skipping IEP-MICRO-EDIT, already-reviewed unchanged diffs, and explicit skip-check or operator bypass."
next_step: "/103-sg-verify progressive-skill-activation-compaction-wave-2"
---

# Ship Execution Playbook

Load this playbook only after `005-sg-ship` has selected checkpoint, quick, or full mode and a candidate repository, but before its first Git mutation. The activation contract remains authoritative for every stop.

## Resolve The Repository

Inspect the current repository, branch, status, diff summary, relevant recent commit style, documented development mode, and available project tracker/changelog. If the current directory is not a repository but contains several dirty project repositories, ask one bounded single-select question. Keep every later command inside the selected repository.

If the branch is detached, the target remote is unclear, or several unrelated dirty scopes remain plausible, stop and resolve the target before staging.

## Confirm Intent And Scope

Use checkpoint only for a declared coherent validated milestone, quick for ordinary delivery, and full for explicit end-of-task intent. Ask only when the answer changes closure, staging, release, or safety posture.

For bounded staging, enumerate explicit task-owned paths. For `all-dirty`, inspect the complete tracked, deleted, modified, and untracked set. Do not silently exclude unrelated files from an explicitly requested all-dirty ship; stop if any file is unsafe.

When operator Git rules require per-change local commits, every completed task-owned change in a Git repository—including small isolated edits, fixes, docs, or content updates—gets an exact-scope local commit on the current branch before handoff (no AI credit, unrelated dirty files untouched, never commit broken or blocked work).

## Secret And Bug Gates

Inspect untracked and staged candidates for unignored environment files, credentials, private keys, tokens, or equivalent sensitive material. The Tier 1 `pre-commit` hook (`tools/pre_commit_security_gate.py` + `gitleaks`) blocks staged secrets, hardcoded encryption keys, client secret env vars, and unignored `.env`/`.pem`/`.key` files in sub-second time (bypass only via `# sg-security-ok: <reason>` or explicit `SHIPGLOWS_PRECOMMIT_BYPASS_REASON`). Stop rather than partially staging an unsafe all-dirty scope.

Read `shipglows_data/workflow/bugs/*.md` as the known-bug source of truth and `shipglows_data/workflow/BUGS.md` only as optional triage context. Open only linked high-impact bug files needed to confirm scope and status; do not turn quick ship into a broad audit.

Classify:

- `blocked`: a linked high/critical bug remains open, needs information/reproduction, is under diagnosis, or only has a fix attempt;
- `partial-risk`: a linked item is `fixed-pending-verify` or linkage is uncertain;
- `not assessed`: no usable registry exists or the ship scope cannot be linked safely.

Stop for `blocked` unless the user explicitly accepts risk. Retain `partial-risk` and `not assessed` in evidence.

## Checks

Unless `skip-check` was explicit, verify pre-push readiness before pushing:

- run `python $SHIPGLOWS_ROOT/tools/pre_push_gate.py engine-refs status --repo <repo>` whenever the repo depends on sibling `shipglows-*-engine` checkouts; if an engine changed locally, push the engine first (under approval) and update `engine-refs` before pushing the consumer;
- let `tools/pre_push_gate.py check` (via global `pre-push` hook or explicit run) verify touched Astro code/schema changes (skipping `astro sync`/`astro check` on content-only edits), Dart/Flutter analyze & format, TUI typecheck/tests, Python syntax, tracked sensitive files, and proportional `tools/security_pattern_probe.py` checks on pushed files; never bypass the hook silently (use `SHIPGLOWS_PREPUSH_BYPASS_REASON` only with explicit justification);
- use no extra automated check for a low-risk doc-only or content-only change (articles, internal links, Markdown, copy—including inside `site/`) when no code, template, schema, or config changed, and record that reason;
- otherwise run focused owner checks (or a cleaned-up local verification build when build/prerender risk justifies it) without turning quick daily shipping into a full-repo release rehearsal.

Stop on a required or attempted check failure. The user may then request a distinct risk-accepted ship, but the failed proof remains visible.

## Stage, Inspect, Commit

Stage explicit paths for bounded scope; use whole-repository staging only for explicit `all-dirty`, `ship-all`, or `tout-dirty`. Inspect the staged diff and staged file list after staging. If an Atlas registry applies, run its staged-path preflight now and stop on `block`. When `shipglows_data/memory/` exists or substantive code files are staged, run `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (`skills/references/zone-memory-and-impact-gate.md`): stop on `verdict=blocked` unless an explicit human `--override id=reason` is recorded, and review surfaced `attention` dependents or `docs_to_align` before committing. When substantive authored code is staged (excluding branch-free copy/doc `IEP-MICRO-EDIT` edits and explicit `skip-check` or operator bypass), run a bounded read-only pre-commit adversarial review (`skills/references/adversarial-code-review-playbook.md` against `--base HEAD`) by default before committing if not already passed on the exact unchanged diff; fix any `P0 Blocker`/`P1 High` finding before committing, or record explicit operator bypass / risk acceptance.

When changes create, rename, or materially update `skills/*/SKILL.md`, run the canonical `shipglows_sync_skills` check for the affected skill, or the all-skills check for broad visibility changes. Do not repair runtime links inside this skill.

If there is nothing to commit, do not manufacture a commit. Otherwise derive a concise message from explicit arguments or the bounded outcome, preserve repository commit conventions, and commit without interactive editors.

For checkpoint mode, commit locally on the current branch, then push to its configured unambiguous upstream without force only when push authority applies (keep push under explicit operator approval when operator rules require it); record the commit SHA and delivery status, then return to implementation. The chantier remains open; a push proves persistence, not deployment or product behavior.

## Push And Failure Handling

Checkpoint, quick, and full modes push the current branch to its configured upstream only when push authority applies (keep push under explicit operator approval when operator rules require it). If no upstream exists and the branch/remote are unambiguous, establish it without force. Full closure requires every chantier-owned commit reachable from the pushed branch. Never force-push `main` or `master`.

On rejection or other push failure, stop and report the actual local commit, branch, upstream, dirty state, checks, and error. Do not claim shipment.

After a successful push to a deployed or CI-monitored repository, close the loop before concluding: check Vercel (`vercel ls` / `vercel inspect <url> --logs` or Vercel MCP) and GitHub Actions (`gh run list`) for the pushed commit SHA until terminal green. If a post-push Vercel deployment or CI run turns red, immediately diagnose the logs and prepare/apply the local fix (requesting push approval if needed) instead of leaving `main` broken. Hosted-sensitive preview work also routes through `405-sg-prod` before downstream proof; a local-mode push with no CI/Vercel needs no invented deployment step.

## Post-Ship Temporary Artifact Review

After the push and every required hosted or production proof reaches a terminal result, apply `skills/references/git-temporary-artifact-lifecycle.md`. Task-scoped branches and worktrees created by the agent are temporary by default unless declared durable at creation; never infer that an ordinary operator, shared, release, or protected branch is disposable merely because its push or merge succeeded.

Always classify Git state at full closure, proportionately to the chantier and observed artifact set. With no task-owned temporary artifact, record `not-applicable` without manufacturing a branch, pull request, worktree, or cleanup task. A simple case may clean automatically only when all of these are proven with fresh read-only checks:

- the refreshed intended remote target contains the temporary branch tip, or authoritative hosted metadata proves a merged pull request with the exact source head and target;
- the temporary worktree has no tracked or untracked changes;
- the branch has no unique commits, unresolved review purpose, protection, release ownership, or concurrent operator ownership;
- the exact worktree path is resolved, task-owned, and not used by a running process;
- every task-owned managed process has a terminal disposition under the shared lifecycle; for `stopped`, its retained session or exact PID was signalled, awaited, and verified absent without broad process-name termination;
- every required deployment, hosted proof, and post-push verification is terminal.

When the gate passes for one small, exact, clean, task-owned artifact set with no shared, durable, review, process, or concurrency purpose, clean it automatically and follow the shared removal order from a surviving canonical worktree. Standing Git/GitHub stewardship authority covers that proven-integrated case without a validation prompt.

For a large chantier, multiple repositories or artifacts, dirty state, shared ownership, durable or review purpose, active process, unique commits, protection, or ambiguous evidence, do not collapse the situation into automatic cleanup. Preserve it and either present one exact evidence-backed reconciliation/cleanup proposal for an operator decision or record the concrete blocker when no safe proposal exists. A proposed cleanup may be refused; record that choice as `retained-explicit` with its reason and review date. `pending` never supports a fully clean completion. Multiple exact approved targets clean sequentially; never force branch deletion, discard unique commits, weaken protection, or touch a shared dependency store or unrelated canonical worktree. If Git removes worktree metadata but ignored residue remains, re-inspect the exact directory before any approved deletion and stop on unexpected content, shared-store boundaries, locks, or ownership ambiguity.
