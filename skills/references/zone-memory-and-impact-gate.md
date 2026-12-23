---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-23"
status: active
source_skill: 301-sg-context
scope: zone-memory-and-impact-gate
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/301-sg-context/SKILL.md
  - skills/references/context-quality-contract.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/implementation-excellence-preflight.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/git-milestone-delivery-contract.md
  - skills/001-sg-build/references/build-delivery-route.md
  - skills/005-sg-ship/references/ship-execution-playbook.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/103-sg-verify/references/verification-baseline.md
  - skills/103-sg-verify/references/verification-excellence.md
  - skills/104-sg-end/references/closure-bookkeeping-playbook.md
  - skills/106-sg-fix/references/bug-fix-workflow.md
  - skills/references/skill-invocation-registry.json
  - tools/code_context_graph.py
  - tools/context_capsule.py
  - tools/zone_memory.py
  - tools/codebase-mcp/server.py
  - tools/test_zone_memory.py
depends_on:
  - artifact: skills/references/context-quality-contract.md
    artifact_version: "1.6.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-05 implementation of canonical `<project-root>/shipglows_data/memory/*.md` format, `tools/zone_memory.py`, deterministic TypeScript/Astro/Dart dependency graph in `tools/code_context_graph.py`, and capsule/MCP wiring."
  - "2026-12-05: extended reverse blast-radius graph to Rust (.rs, Tauri commands) and Vue (.vue, @/ aliases), and wired pre-write, checkpoint, review, verify, closure, and pre-commit enforcement across lifecycle playbooks."
next_review: "2027-06-05"
next_step: none
---

# Zone Memory And Impact Gate

Direct leaf reference; it loads nothing else.

## Canonical Scoped Zone Memory

Store durable module decisions and non-negotiable guardrails in `<project-root>/shipglows_data/memory/<slug>.md` using YAML frontmatter (`id`, `title`, `severity`, `status`, `touches`, `author`, `created`, `updated`, optional `source_conversation` and `source_message`) and three sections (`## Decided`, `## Ruled Out`, `## Watch Out`).

- Preserve both source identifiers on edits. A source is historical evidence only. Resolve it only on a targeted request for a missing detail, within the originating project and user permissions. Never copy a transcript into a rule or infer a missing message ID from a conversation.
- **Before paths are known:** use `memory_search` on the selected codebase MCP or `s recall --query "<topic>"` from its root. Treat similarity as a discovery hint only. Check the indicated file and use the exact path lookup before editing. Always retain mandatory invariants even if their vocabulary differs.
- **Targeted injection:** load only `active` entries whose `touches` globs match the active task paths (`*` applies project-wide). Never dump unrelated zone files into agent prompts or context capsules.
- **Canonical truth precedence:** zone memory guides discovery and preserves rationale (`Decided`, `Ruled Out`, `Watch Out`); it never overrides verified code, canonical specs, or runtime state. When memory and code conflict, keep `context_conflict` visible until reconciled.
- **Containment and safety:** reject symlinks escaping the repository root, reject `..` or absolute paths in `touches`, enforce bounded file counts/sizes, and reject secrets or credentials on read and write.

## Blocking Invariants vs Guidance

- **`guidance`:** default team convention or architectural preference. Agents follow it unless the task justifies a different path, explaining why.
- **`blocking`:** non-negotiable invariant (security boundary, single entrypoint, human-only mutation guard, data-integrity law).
  - Surfaces as `blocking_invariant:<id>` inside context capsule `constraints` and injects prominently into agent turn context.
  - Modifying or weakening an existing `blocking` memory file is flagged on pre-commit checks (`mutated_blocking_files`) and requires an explicit human override reason (`id=reason`).

## Deterministic Blast Radius & Pre-Commit Gate

In lifecycle commands, substitute the absolute ShipGlows checkout (`SHIPGLOWS_ROOT`) for `<shipglows-root>` and the selected repository for `<project-root>`. Use one `--path "<target>"` per task-owned relative path (all staged paths at delivery). For a whole-worktree check only, omit `--path`. Keep `--project-root` before the subcommand.

Run `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (or the `precommit_impact_check` MCP tool) before committing or opening reviews on code changes:

1. **Blast radius (`tools/code_context_graph.py`):** computes reverse-dependency files (`direct_dependents`, `transitive_dependents`), `affected_routes` (including HTTP routes and `#[tauri::command]` IPC handlers), and `affected_tables` deterministically across Python, Dart (`relative` + `package:<name>/...`), TypeScript/JavaScript (`relative` + `@/` aliases), Astro, Vue (`.vue`), and Rust (`.rs`) without LLM calls.
2. **Zone invariant check:** matches changed paths against active `shipglows_data/memory/*.md` entries and reports unacknowledged `blocking` invariants or mutated blocking files (`verdict=blocked`, exit code `2`).
3. **Documentation alignment (`code-docs-map.md`):** cross-references changed paths against `shipglows_data/technical/code-docs-map.md` to surface `docs_to_align` (`already_touched` vs unaligned) and `recommended_validations` (`verdict=attention` when unaligned docs or dependents remain).

### Lifecycle Checkpoints

- **Planning and resume:** `100-sg-spec` discovers relevant decisions by topic. `101-sg-ready` and `706-continue` recheck active rules against the intended paths, even when a cached projection is fresh.
- **Context & pre-write:** `301-sg-context`, `implementation-excellence-preflight.md` (Phase 1), and `102-sg-start` query matching zone memories before mutating code so `blocking` invariants and `Ruled Out` lessons shape the slice upfront.
- **Checkpoints, fixes & review:** `implementation-excellence-preflight.md` (Phase 3), `102-sg-start`, `106-sg-fix`, and `adversarial-code-review-playbook.md` run `tools/zone_memory.py check` to catch unacknowledged blocking invariants and verify surfaced dependents/routes.
- **Verification, closure & shipping:** `103-sg-verify`, `001-sg-build`, `104-sg-end` (`docs_to_align`), `005-sg-ship`, and `git-milestone-delivery-contract.md` enforce `verdict!=blocked` (unless explicitly human-overridden via `--override id=reason`) before verified closure, milestone commits, or pushes.
- **Post-chantier reflection:** `104-sg-end` (outside `summary-only`) and `011-sg-pilotage review` run read-only `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" reflect-candidates --path "<target>" --json` to surface non-overlapping `guidance` candidates (keeping `blocking` creation operator-confirmed).

### Same-Commit Failure Capture (Continuous Lightweight Loop)

- Whenever an ordinary edit, fix, or slice hits a real mistake, operator correction, or undocumented repo trap (not only at formal `104-sg-end` closure), append **one imperative repo-specific line in the same commit**:
  - repo-wide operational/command traps go in `CLAUDE.md` `## Failure Log` (staying within the `<= 500` lines / `<= 12,000` chars cap);
  - module-scoped constraints or ruled-out paths go into `<project-root>/shipglows_data/memory/<slug>.md` as a `guidance` entry (`python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" add --severity guidance ...` after checking overlaps; `blocking` invariants still require explicit operator confirmation).
- Mention any newly captured rule or invariant explicitly in the work/milestone summary.
- When locating a recurring entrypoint, contract, or schema required searching across multiple files, add one lookup row to `Where Things Live` / `context.md` / `code-docs-map.md` in the same commit.

## Reporting

- `report=agent`: expose `verdict`, `unacknowledged_blocking`, dependent counts, and `docs_to_align` pointers without copying file bodies into receipts.
- `report=user`: summarize in plain language whether blocking invariants are respected, what dependent surfaces are affected, and which docs or checks need alignment.
