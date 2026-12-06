---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.1.0"
project: "[project name]"
created: "2026-12-06"
updated: "2026-12-06"
status: draft
source_skill: "sg-init"
scope: "agent-entrypoint-template"
owner: "[user or team]"
confidence: "high"
risk_level: "medium"
security_impact: "none"
docs_impact: "yes"
linked_systems: ["CLAUDE.md", "shipglows_data/technical/context.md", "shipglows_data/technical/code-docs-map.md"]
depends_on: []
supersedes: []
evidence:
  - "Added starter AGENT.md entrypoint template with <=500-line / <=12,000-char root context budget and self-maintaining lookup map."
next_step: "/sg-docs update AGENT.md"
---

<!-- Strip this frontmatter block when materializing root AGENT.md in a minimal repo if not tracked as a governance artifact, or populate the fields accurately. Keep root AGENT.md compact (<= 500 lines, <= 6,000–12,000 chars). -->

# AGENT

## Role

Canonical quick-entry router for `[project name]`. Do not duplicate docs here; point agents to the narrowest canonical source under `shipglows_data/`. Keep `AGENTS.md` as a symlink to `AGENT.md`.

## Read Order

1. Read `CLAUDE.md` for execution constraints, verification commands, critical rules, and repo `## Failure Log`.
2. Read `shipglows_data/technical/context.md` for product scope, invariants, and core flows.
3. Before touching code, read `shipglows_data/technical/code-docs-map.md` and check matching `shipglows_data/memory/*.md` invariants.
4. For public pages or claims, read `shipglows_data/editorial/content-map.md`.

## Where Things Live

| You need | Look in |
| --- | --- |
| Code-to-docs map and checks | `shipglows_data/technical/code-docs-map.md` |
| System flows and invariants | `shipglows_data/technical/context.md` |
| Scoped module warnings | `shipglows_data/memory/` |
| Specs, bugs, and tasks | `shipglows_data/workflow/` |

Self-maintaining rule: if locating a recurring file, schema, or invariant required searching across multiple files, add one lookup row here (or in `CLAUDE.md`) in the same commit.

## Route By Task

- Code change or fix: read `shipglows_data/technical/code-docs-map.md` for the subsystem doc and required checks.
- Governance or doc update: keep canonical records inside `shipglows_data/` (never create ad hoc governance files at repo root).
- New failure/correction trap discovered: record one imperative line in `CLAUDE.md` `## Failure Log` (or a scoped `shipglows_data/memory/` entry) in the same commit and mention it in the summary.

## Rules

- Preserve `shipglows_data/` as the single canonical governance corpus.
- Do not add unprompted files or folders at the repository root.
- Run managed servers through `shipglows-dev` / `s` and respect declared runtime/Doppler policies.
