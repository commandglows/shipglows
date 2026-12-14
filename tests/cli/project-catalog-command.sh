#!/bin/bash
set -euo pipefail

# `shipglows project-catalog` is the same official command as `s project-catalog`
# on Windows: it publishes shipglows.cli-project-catalog.v1 and prints its path.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
TEST_ROOT="$(mktemp -d)"
trap 'rm -rf "$TEST_ROOT"' EXIT

export HOME="$TEST_ROOT/home"
export SHIPGLOWS_STATE_DIR="$HOME/.shipglows"
export SHIPGLOWS_PROJECTS_DIR="$HOME/projects"
export SHIPGLOWS_ERROR_TRAPS=false
export SHIPGLOWS_STRICT_MODE=false
export SHIPGLOWS_LOGGING_ENABLED=false
mkdir -p "$SHIPGLOWS_PROJECTS_DIR"

fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }

output="$(bash "$REPO_ROOT/cli/shipglows.sh" project-catalog </dev/null)" || fail "project-catalog exited with an error"
[ "$output" = "$SHIPGLOWS_STATE_DIR/cli-project-catalog.v1.json" ] || fail "stdout is not exactly the catalogue path: $output"
[ -f "$output" ] || fail "the catalogue file was not published"

node - "$output" <<'NODE' || fail "published catalogue is not a valid v1 document"
const data = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
if (data.schemaVersion !== 'shipglows.cli-project-catalog.v1' || !Array.isArray(data.projects)) process.exit(1);
if (Math.abs(Date.now() - Date.parse(data.generatedAt)) > 60000) process.exit(1);
NODE

json="$(bash "$REPO_ROOT/cli/shipglows.sh" project-catalog --json </dev/null)" || fail "project-catalog --json exited with an error"
printf '%s' "$json" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const d=JSON.parse(s);process.exit(d.schemaVersion==="shipglows.cli-project-catalog.v1"?0:1)})' \
    || fail "--json did not print the catalogue"

if bash "$REPO_ROOT/cli/shipglows.sh" project-catalog --unknown </dev/null >/dev/null 2>&1; then
    fail "an unknown option was accepted"
fi

printf 'project-catalog command tests: ok\n'
