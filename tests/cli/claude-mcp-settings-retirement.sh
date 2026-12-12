#!/bin/bash

# Regression test: Claude Code does not read an `mcpServers` key from
# settings.json (https://code.claude.com/docs/en/debug-your-config), so the Unix
# installer must not write MCP servers there, and must retire the inert entries
# earlier installs left behind without touching anything else in the file.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALLER="$SCRIPT_DIR/../../cli/install.sh"

fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }

# 1. No installer code assigns an MCP server into a Claude settings document.
if grep -Eq '\.mcpServers\.[a-z0-9_]+ *=' "$INSTALLER"; then
    fail "install.sh still writes mcpServers entries into Claude settings.json"
fi
for retired in configure_context7_mcp configure_vercel_mcp configure_convex_mcp \
    configure_clerk_mcp configure_supabase_mcp configure_dataforseo_mcp configure_playwright_mcp; do
    if grep -Eq "^[[:space:]]*${retired}( |\(\))" "$INSTALLER"; then
        fail "install.sh still defines or calls $retired"
    fi
done
grep -Eq '^[[:space:]]+retire_claude_settings_mcp_servers "\$user_home"' "$INSTALLER" \
    || fail "setup_user must retire inert Claude settings MCP entries"

# 2. The retirement removes only ShipGlows-owned names and drops empty containers.
command -v jq >/dev/null 2>&1 || fail "jq is required for the behavioral check"
TEST_ROOT="$(mktemp -d)"
trap 'rm -rf "$TEST_ROOT"' EXIT
eval "$(sed -n '/^retire_claude_settings_mcp_servers() {$/,/^}$/p' "$INSTALLER")"
declare -F retire_claude_settings_mcp_servers >/dev/null || fail "retire function not found"

mkdir -p "$TEST_ROOT/owned/.claude" "$TEST_ROOT/mixed/.claude" "$TEST_ROOT/absent"
cat > "$TEST_ROOT/owned/.claude/settings.json" <<'JSON'
{"statusLine":{"type":"command","command":"x"},"mcpServers":{"context7":{},"vercel":{},"convex":{},"clerk":{},"supabase":{},"dataforseo":{},"playwright":{}},"disabledMcpServers":["dataforseo"]}
JSON
cat > "$TEST_ROOT/mixed/.claude/settings.json" <<'JSON'
{"mcpServers":{"vercel":{},"mine":{"url":"https://example.test"}},"disabledMcpServers":["dataforseo","mine"],"permissions":{"allow":["Bash(ls)"]}}
JSON

retire_claude_settings_mcp_servers "$TEST_ROOT/owned"
retire_claude_settings_mcp_servers "$TEST_ROOT/mixed"
retire_claude_settings_mcp_servers "$TEST_ROOT/absent"

jq -e '(has("mcpServers") | not) and (has("disabledMcpServers") | not) and .statusLine.command == "x"' \
    "$TEST_ROOT/owned/.claude/settings.json" >/dev/null || fail "owned entries were not fully retired"
jq -e '.mcpServers == {"mine":{"url":"https://example.test"}} and .disabledMcpServers == ["mine"] and .permissions.allow == ["Bash(ls)"]' \
    "$TEST_ROOT/mixed/.claude/settings.json" >/dev/null || fail "foreign entries or settings were not preserved"
[ ! -e "$TEST_ROOT/absent/.claude/settings.json" ] || fail "retirement must not create a settings file"

echo "Claude settings MCP retirement regression passed"
