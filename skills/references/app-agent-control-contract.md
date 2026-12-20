---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-20"
updated: "2026-12-20"
status: active
source_skill: 900-shipglows-core
scope: app-agent-control-contract
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - cli/contract/mcp_gateway.py
  - cli/contract/mcp_server.py
  - cli/contract/path_confinement.py
  - cli/contract/redaction.py
  - skills/602-sg-platform-parity/references/platform-parity-matrix.md
  - shipglows_data/technical/cli-agent-contract.md
depends_on: []
supersedes: []
evidence:
  - "Axis 1 (2026-12-20): canonical local agent-control standard aligned with CommunityGlows desktop/src-tauri/src/agent_mcp.rs and ShipGlows cli/contract/."
  - "Pilot alignment (2026-12-20): multi-candidate dev/prod connection_files, Windows owner-only icacls + atomic write, symlink refusal, and GET /tools + POST /call with POST /v1/request fallback."
next_review: "2027-06-20"
next_step: none
---

# App Agent Control Contract

Canonical contract for local agent control of ShipGlows desktop apps (CommunityGlows, BeatGlows, ContentGlows, etc.) and federation behind the compact 4-meta-tool MCP gateway (`glows-mcp`).

## Local Authenticated Transport

An agent-enabled desktop app MUST keep remote control **off by default** and accept connections strictly from the local OS user:

- **Preferred IPC**: Windows Named Pipe protected with owner-only SDDL (`D:P(A;;GA;;;OW)`) or Unix domain socket with mode `0600` inside a `0700` directory.
- **Loopback HTTP fallback** (compatible with CommunityGlows `agent_mcp.rs`):
  - Bind strictly to `127.0.0.1:0` (ephemeral port, never `0.0.0.0` or `::`).
  - Authenticate every request with `Authorization: Bearer <token>` where `<token>` is at least 32 bytes from a CSPRNG (hex/base64url).
  - Validate the `Host` header equals `127.0.0.1:<port>` and **reject any request carrying an `Origin` header** so websites cannot reach the bridge.
  - Bound header and body sizes and apply short read timeouts.

## Connection File And Zero-Secret Client Config

Running apps publish connection metadata to an app-local data file (`agent-connection.json` or `connection.json`), never inside MCP client configs (`.mcp.json`, `config.toml`):

```json
{
  "version": 1,
  "transport": "loopback-http",
  "port": 54321,
  "token": "<ephemeral-csprng-token>",
  "pid": 12345,
  "identifier": "com.shipglows.app",
  "debug": false
}
```

- Enforce user-only ACLs (`0700`/`0600` on POSIX, current-SID `icacls` on Windows via `cli/contract/redaction.py` and in desktop bridges such as `communityglows/desktop/src-tauri/src/agent_mcp.rs` using atomic temp-file writes) and refuse symlinks on both writer and reader sides.
- Delete stale connection files on startup and clean shutdown; never log tokens or request payloads.
- Clients MUST pass any bearer token read from `connection.json` into `extra_secrets=(token,)` before emitting envelopes or diagnostics.
- Loopback HTTP desktop bridges SHOULD expose `GET /tools` and `POST /call` (returning `{"ok": true, "data": ...}` or `result`); `glows-mcp` also falls back to `POST /v1/request` (`{"action": "list_tools"}` / `{"action": tool, "params": arguments}`) for compatibility with existing bridges such as CommunityGlows.

## Local Master Switch Registry

The gateway reads registered apps from:

- Windows: `%LOCALAPPDATA%\ShipGlows\mcp\apps.json`
- POSIX: `${XDG_CONFIG_HOME:-~/.config}/shipglows/mcp/apps.json`
- Override (tests/CI): `SHIPGLOWS_MCP_REGISTRY_FILE`

Rules:

- External apps default to `"enabled": false` until explicitly enabled by the operator (`glows-mcp apps enable <app_id>`).
- **Zero-secret invariant**: `apps.json` MUST NEVER contain `token` or `secret` keys; the loader rejects them fail-closed.
- Apps with separate `dev` and `prod` builds declare `"connection_files": [...]` (repeatable `--connection-file` on `apps register`). The gateway expands `%VAR%` environment placeholders, refuses symlinks, skips dead ports, and picks the most recently modified live candidate.
- Optional `launch_command` MUST be a non-empty argv array executed with `shell=False` only when lazy-start is allowed.
- The built-in `shipglows` control plane is always present and routes directly through `cli/contract/runner.py`.

## Path Confinement

Any file path crossing an MCP or app-control boundary MUST pass `cli/contract/path_confinement.py` (`resolve_confined_path` / `Roots`):

- Reject absolute, drive-qualified, or UNC paths outside configured roots.
- Reject NUL bytes and ASCII control characters.
- Reject Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, including with extensions such as `COM1.txt`).
- Reject NTFS Alternate Data Streams (`:` in any relative segment, e.g. `file.md:ads`, `::$DATA`).
- Reject trailing dots or spaces on relative segments (`.env.`, `app.py `) because Windows strips them silently.
- Refuse symlinks escaping configured roots or targeting sensitive secret files.

## Four-Meta-Tool Gateway

`shipglows mcp --gateway` (`glows-mcp`) exposes exactly four meta-tools regardless of how many apps or operations are registered:

1. `list_apps` — list registered apps, enabled state, online/offline status, tool count, and lazy-start availability.
2. `find_tools` — search compact summaries (`app`, `tool`, `description`, `readOnly`, `destructive`, `approvalRequired`) across enabled apps.
3. `describe_tool` — fetch the full `inputSchema`, annotations, and error codes for one `(app, tool)`.
4. `call_tool` — invoke one `(app, tool, arguments)` returning a redacted 7-key ShipGlows envelope.

Safety gates:

- Disabled apps fail closed with `PERMISSION_DENIED` and operator guidance.
- Tools marked `destructive` or `approval_required` fail closed with `APPROVAL_REQUIRED` unless `confirm_destructive: true` is explicitly supplied.
- Offline apps never auto-launch unless `allow_launch: true` and a valid `launch_command` argv array are declared.
- Full schema exposure remains available for backwards compatibility via `shipglows mcp` (without `--gateway`).
