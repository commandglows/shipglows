---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-05-01"
updated: "2026-12-21"
status: reviewed
source_skill: sg-start
scope: codebase-mcp
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/codebase-mcp/
  - tools/zone_memory.py
  - tools/memory_search.py
  - tools/semantic_rank.py
  - tools/code_context_graph.py
  - tools/shared_capabilities.py
  - shipglows_data/memory/
depends_on: []
supersedes: []
evidence:
  - "tools/codebase-mcp/README.md, TIPS.md, and server.py inventory."
  - "24 MCP tools including memory_search, zone_memory_lookup, precommit_impact_check, shared_capabilities_search and shared_capabilities_impact backed by tools/zone_memory.py, tools/shared_capabilities.py and tools/code_context_graph.py schema 2.2."
  - "Path containment helper (_resolve_contained_path), sensitive-file deny list, normalized cache keys, and tools/test_codebase_mcp_security.py regression suite."
next_review: "2027-06-05"
next_step: "/sg-docs technical audit codebase-mcp"
---

# Codebase MCP

## Purpose

This doc covers the local Codebase MCP server under `tools/codebase-mcp/`. The server exposes 24 local tools (including `memory_search`, `zone_memory_lookup`, `precommit_impact_check`, `shared_capabilities_search`, and `shared_capabilities_impact` backed by `tools/zone_memory.py`, `tools/shared_capabilities.py`, `tools/code_context_graph.py` schema `2.2`, and `shipglows_data/memory/*.md`) to help agents retrieve project context, reuse shared ecosystem capabilities, read excerpts, track decisions, check pre-commit and cross-repo impact, and reduce repeated file reads.

## Owned Files

| Path | Role | Edit notes |
| --- | --- | --- |
| `tools/codebase-mcp/server.py` | MCP server implementation (24 tools) | Preserve repo-local file boundaries and read budgets |
| `tools/codebase-mcp/README.md` | Install and tool reference | Update when tools or setup change |
| `tools/codebase-mcp/TIPS.md` | Usage guidance | Update when workflow guidance changes |

## Entrypoints

- MCP config command: `python3 tools/codebase-mcp/server.py /absolute/path/to/project`.
- Core loop: `context_continue`, `context_retrieve`, `context_read`, edit registration, session wrap.
- Retrieval & structure helpers: symbol listing, token counting, usage logging, decision storage, page/component/content lookup.
- Topic search: `memory_search` uses the configured repository root. See [local project memory search](native-code-context-graph.md#local-project-memory-search) for model installation, offline fallback and evaluation. Restart an existing MCP server and refresh the client's tool list after updating. A working CLI alone does not confirm MCP availability.
- Zone memory & impact gate: `zone_memory_lookup` (`shipglows_data/memory/*.md` recall) and `precommit_impact_check` (read-only AST/graph schema `2.2` impact check).
- Shared capabilities reuse gate: `shared_capabilities_search` (FR/EN reuse lookup over generated `capabilities/registry.json` or sibling workspace fallback) and `shared_capabilities_impact` (read-only cross-repo blast radius and pin drift).

## Invariants

- The server is local, not cloud-hosted.
- Project paths should stay scoped to the configured project root; `_resolve_contained_path` rejects empty/NUL, absolute, drive-qualified, UNC, traversal, and symlink-escaping paths, and denies sensitive files/directories (`.env*`, `*.pem`/`*.key`/`*.p12`/`*.jks`, `*credentials*`, `.git/config`, `secrets/*`, and SOPS/age plaintext/keys).
- `context_read`, `SymbolIndex`, `context_register_edit`, and `context_invalidate` normalize project-relative POSIX cache keys so alternate path spellings share invalidation and cannot bypass containment through cached entries.
- File reads are excerpted and budgeted.
- Cache invalidation follows edits through `context_register_edit`.
- Generated memory should avoid secrets and private logs.

## Failure Modes

- Reading too broadly can defeat token-saving goals.
- Stale cache after edits can make future context wrong.
- Tool names or contracts drifting from README/TIPS makes agent usage unreliable.
- Ignoring large/generated directories can accidentally index build output or dependencies.

## Security Notes

- Do not send file contents to a network service from this server.
- Do not persist secrets, cookies, tokens, or credentials as decisions or session summaries.
- Keep ignore lists current for generated and dependency directories.

## Validation

```bash
python3 -m py_compile tools/codebase-mcp/server.py
python3 -m unittest tools.test_codebase_mcp_security
rg -n "context_continue|context_retrieve|context_read|context_register_edit|session_wrap" tools/codebase-mcp
```

## Reader Checklist

- `server.py` tool behavior changed -> update README and TIPS.
- Budget, cache, or ignore behavior changed -> update this doc.
- MCP install command changed -> update README and any installer references.

## Maintenance Rule

Update this doc when MCP tool names, setup, budgets, indexing, cache invalidation, storage behavior, or security boundaries change.
