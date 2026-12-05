---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-05"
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
next_review: "2027-06-05"
next_step: none
---

# Zone Memory And Impact Gate

Direct leaf reference; it loads nothing else.

## Canonical Scoped Zone Memory

Store durable module decisions and non-negotiable guardrails in `<project-root>/shipglows_data/memory/<slug>.md` using YAML frontmatter (`id`, `title`, `severity`, `status`, `touches`, `author`, `created`, `updated`, optional `source_conversation`) and three sections (`## Decided`, `## Ruled Out`, `## Watch Out`).

- **Targeted injection:** load only `active` entries whose `touches` globs match the active task paths (`*` applies project-wide). Never dump unrelated zone files into agent prompts or context capsules.
- **Canonical truth precedence:** zone memory guides discovery and preserves rationale (`Decided`, `Ruled Out`, `Watch Out`); it never overrides verified code, canonical specs, or runtime state. When memory and code conflict, keep `context_conflict` visible until reconciled.
- **Containment and safety:** reject symlinks escaping the repository root, reject `..` or absolute paths in `touches`, enforce bounded file counts/sizes, and reject secrets or credentials on read and write.

## Blocking Invariants vs Guidance

- **`guidance`:** default team convention or architectural preference. Agents follow it unless the task justifies a different path, explaining why.
- **`blocking`:** non-negotiable invariant (security boundary, single entrypoint, human-only mutation guard, data-integrity law).
  - Surfaces as `blocking_invariant:<id>` inside context capsule `constraints` and injects prominently into agent turn context.
  - Modifying or weakening an existing `blocking` memory file is flagged on pre-commit checks (`mutated_blocking_files`) and requires an explicit human override reason (`id=reason`).

## Deterministic Blast Radius & Pre-Commit Gate

Run `python -m tools.zone_memory check --project-root <root>` (or the `precommit_impact_check` MCP tool) before committing or opening reviews on code changes:

1. **Blast radius (`tools/code_context_graph.py`):** computes reverse-dependency files (`direct_dependents`, `transitive_dependents`), `affected_routes`, and `affected_tables` deterministically across Python, Dart (`relative` + `package:<name>/...`), TypeScript/JavaScript, and Astro without LLM calls.
2. **Zone invariant check:** matches changed paths against active `shipglows_data/memory/*.md` entries and reports unacknowledged `blocking` invariants or mutated blocking files (`verdict=blocked`, exit code `2`).
3. **Documentation alignment (`code-docs-map.md`):** cross-references changed paths against `shipglows_data/technical/code-docs-map.md` to surface `docs_to_align` (`already_touched` vs unaligned) and `recommended_validations` (`verdict=attention` when unaligned docs or dependents remain).

## Reporting

- `report=agent`: expose `verdict`, `unacknowledged_blocking`, dependent counts, and `docs_to_align` pointers without copying file bodies into receipts.
- `report=user`: summarize in plain language whether blocking invariants are respected, what dependent surfaces are affected, and which docs or checks need alignment.
