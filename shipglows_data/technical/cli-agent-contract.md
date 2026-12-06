---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-06"
updated: "2026-12-06"
status: reviewed
source_skill: 102-sg-start
scope: cli-agent-contract
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - cli/contract/__init__.py
  - cli/contract/redaction.py
  - cli/contract/error_codes.py
  - cli/contract/envelope.py
  - cli/contract/cli_bridge.py
  - cli/contract/workflow_catalog.py
  - cli/contract/schema_catalog.py
  - cli/contract/shipglows_schema.py
  - cli/contract/runner.py
  - cli/contract/shipglows_run.py
  - cli/contract/mcp_server.py
  - cli/contract/workflow.py
  - cli/contract/shipglows_workflow.py
  - cli/shipglows.sh
  - cli/windows/shipglows-devserver.ps1
  - cli/windows/ShipGlows.DevServer.psm1
  - cli/windows/shipglows.ps1
  - cli/windows/ShipGlows.RuntimeFiles.json
  - tools/cli_agent_evals.py
  - tools/test_cli_contract.py
  - tools/test_cli_agent_evals.py
  - tests/windows/cli-contract-parity.ps1
depends_on:
  - artifact: "shipglows_data/technical/architecture.md"
    artifact_version: "1.0.0"
    required_status: reviewed
  - artifact: "shipglows_data/technical/runtime-cli.md"
    artifact_version: "1.0.0"
    required_status: reviewed
supersedes: []
evidence:
  - "2026-12-06: Added stdlib-only unified CLI contract layer (cli/contract/), opt-in --envelope / -Envelope across Python and Windows CLIs, centralized redaction & ACL hygiene, self-describing schema catalog & thin MCP stdio bridge, SQLite WAL resumable workflow engine with OS locks and operator stop-latch, cross-CLI contract tests, Windows/Unix parity tests, and fixture-first agent evals."
next_review: "2027-06-06"
next_step: "/sg-docs technical audit cli-agent-contract"
---

# Unified Agent CLI Contract

## Purpose

`cli/contract/` provides one dependency-free Python standard-library contract layer across ShipGlows core CLIs (`s` / `shipglows` on Windows, `shipglows` on Unix, and `tools/shipglows_*.py`) without altering default human output or breaking the closed `shipglows.cli-capabilities.v1` snapshot.

## Four Pillars

### 1. Seven-Key JSON Envelope, Error Registry & Centralized Redaction

Every `--envelope` (or PowerShell `-Envelope`) call emits a single JSON object on `stdout` with seven keys:

```json
{
  "ok": true,
  "schema_version": "1.0",
  "command": "env.inspect",
  "data": {},
  "pagination": null,
  "error": null,
  "hints": {
    "next_actions": [],
    "operator_actions": []
  }
}
```

- `cli/contract/error_codes.py` is the authoritative registry of error codes (`INVALID_PARAM`, `UNSUPPORTED_COMMAND`, `CONTRACT_ERROR`, `CONFIG_INVALID`, `AUTH_REQUIRED`, `PERMISSION_DENIED`, `APPROVAL_REQUIRED`, `STALE_PLAN`, `STALE_BASE`, `IDEMPOTENCY_CONFLICT`, `NOT_FOUND`, `NOT_SUPPORTED`, `UNAVAILABLE`, `DEPENDENCY_MISSING`, `ALL_PROVIDERS_FAILED`, `RATE_LIMITED`, `NETWORK_ERROR`, `WORKFLOW_BUSY`, `RESOURCE_BUSY`, `OPERATION_TIMEOUT`, `OPERATION_CANCELLED`, `STOPPED_BY_OPERATOR`, `BUDGET_EXCEEDED`, `REFUSED`, `LOCAL_IO_ERROR`, `INTERNAL_ERROR`) with `recoverable`, `replay_safe`, `sysexit`, and default recovery text.
- `exit 0` iff `ok=true`. `--exit-codes sysexits` (or `-ExitCodes sysexits`) maps error classes to semantic sysexits (`64` usage, `65` data/refusal, `69` unavailable, `70` internal, `74` IO, `75` tempfail/busy/budget/stop, `77` auth/permission/approval, `78` config).
- Deterministic validation/usage errors (`INVALID_PARAM`, `CONTRACT_ERROR`, etc.) never set `error.details.outcome_unknown=true`. Mutating operation timeouts set `outcome_unknown=true` and `replay_safe=false` while read-only timeouts remain `replay_safe=true, outcome_unknown=false`.
- `cli/contract/redaction.py` enforces depth-bounded (`64`) recursive secret masking (preserving non-credential numeric/metadata fields such as `max_tokens` and `token_expires_in`), strict finite JSON input checks, and cross-platform private-path ACL enforcement (`chmod 0700/0600` on POSIX, current-SID `icacls` on Windows).
- When `-Json` or `-Envelope` is active on Windows DevServer, `Write-SgInfo`, `Write-SgWarn`, and `Write-SgError` route redacted diagnostics strictly to `stderr` so `stdout` remains pure JSON.

### 2. Dual-Audience Hints (`next_actions` vs `operator_actions`)

- `hints.next_actions` carries machine-executable follow-up commands.
- `hints.operator_actions` carries plain-language instructions reserved for the human operator (OAuth sign-in, plan-digest approval, verifying an unknown-outcome write timeout, or confirming a workflow resume).
- Under interactive TTY `stderr`, `emit_envelope` renders only `hints.operator_actions`.
- `sanitize_hints(..., forbidden_next_fragments=...)` strips disallowed follow-up commands so an operator-stopped workflow never exposes `workflow resume` in `next_actions`.

### 3. Self-Describing Schema Catalog, Runner & Thin MCP Stdio Adapter

- `cli/contract/schema_catalog.py` (`shipglows schema`) is the single source of truth for ShipGlows core operations, JSON Schemas (`additionalProperties: false`), `static_read_only` (`readOnlyHint`), error mappings, and workflow goals.
- Formats: `native`, `openai-tools`, `anthropic-tools` (flattening top-level combinators like `anyOf` into `description` for strict provider compatibility), and `mcp-tools`.
- `cli/contract/runner.py` (`shipglows run`) validates inputs strictly before spawning isolated subprocesses (`shell=False`) and enforces timeout/redaction/envelope invariants.
- `cli/contract/mcp_server.py` (`shipglows mcp`) is a thin stdlib JSON-RPC 2.0 stdio adapter delegating every `tools/call` to subprocesses via `runner.invoke_operation` and deriving `tools/list` directly from `format_schema("mcp-tools")`.
- `shipglows.cli-capabilities.v1` (`s capabilities`) stays closed and unchanged (31 availability records); `s capabilities -Envelope` wraps that exact snapshot in the 7-key envelope.

### 4. Persisted Resumable Workflow Engine & Offline Agent Evals

- `cli/contract/workflow.py` (`shipglows workflow catalog|start|status|resume|stop|list`) persists checkpoints in a user-private SQLite WAL database (`~/.shipglows/state/workflows.db`, overridable via `SHIPGLOWS_WORKFLOW_STATE_DIR`).
- Execution acquires an OS-level non-blocking advisory lock per `run_id` (`msvcrt.locking` on Windows, `fcntl.flock` on POSIX), auto-released on process crash; concurrent `start`/`resume` fails fast with `WORKFLOW_BUSY` while `status`, `list`, and `stop` remain lock-free.
- Operator stop-latch (`workflow stop`) persists `stopped_by="operator"`; `workflow status` omits `workflow resume` from `next_actions` and `workflow resume` refuses with `STOPPED_BY_OPERATOR` until explicit `--confirm-resume`.
- `tools/cli_agent_evals.py` provides deterministic `--mode fixture` (6 scenarios synced against `ERROR_CODES` and `SPECS_BY_TOOL_NAME`) and `--mode external --runner-cmd` contract evaluation.

## Validation

```bash
python -m unittest tools.test_cli_contract tools.test_cli_agent_evals
python tools/cli_agent_evals.py --mode fixture
```

And on Windows:

```powershell
pwsh -NoLogo -NoProfile -File tests\windows\cli-contract-parity.ps1
```
