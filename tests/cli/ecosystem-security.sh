#!/usr/bin/env bash
set -euo pipefail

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
mkdir -p "$HOME"

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

# Static safety checks on cli/lib.sh and its modules (cli/lib/*.sh)
LIB_SOURCES=("$REPO_ROOT/cli/lib.sh" "$REPO_ROOT"/cli/lib/*.sh)
if grep -Fq "require('\$pm2_config')" "${LIB_SOURCES[@]}"; then
    fail "cli/lib.sh (or a module) still uses unsafe require(\$pm2_config)"
fi
if grep -Fq "'\$old_name'" "${LIB_SOURCES[@]}" || grep -Fq "'\$env_name'" "${LIB_SOURCES[@]}"; then
    fail "cli/lib.sh (or a module) still interpolates PM2 app names into python3 -c"
fi
if grep -Fq "'\$settings_file'" "${LIB_SOURCES[@]}"; then
    fail "cli/lib.sh (or a module) still interpolates settings_file into python3 -c"
fi
if grep -Fq "cd '\$project_dir'" "${LIB_SOURCES[@]}"; then
    fail "cli/lib.sh (or a module) still interpolates project_dir into bash -lc"
fi

source "$REPO_ROOT/cli/lib.sh"
trap - ERR 2>/dev/null || true

# 1. Static parser: valid JSON-serialized CJS
cfg1="$TEST_ROOT/valid1.config.cjs"
cat > "$cfg1" <<'EOF'
module.exports = {
  "apps": [
    {
      "name": "test-app",
      "cwd": "/srv/app",
      "script": "bash",
      "args": ["-lc", "doppler run -- npm run dev"],
      "env": {
        "PORT": 4123,
        "ASTRO_DEV_BACKGROUND": "0"
      },
      "autorestart": true
    }
  ]
};
EOF
parsed1="$(parse_ecosystem_config_static "$cfg1")"
[ "$parsed1" = "4123|true" ] || fail "Expected 4123|true, got '$parsed1'"

# 2. Static parser: legacy unquoted keys + single quotes + comments + trailing commas
cfg2="$TEST_ROOT/legacy.config.cjs"
cat > "$cfg2" <<'EOF'
// Legacy PM2 config
module.exports = {
  apps: [{
    name: 'legacy-app',
    args: ['-lc', 'npm run dev',],
    /* block comment */
    env: {
      PORT: 3005,
    },
    watch: false,
  }],
};
EOF
parsed2="$(parse_ecosystem_config_static "$cfg2")"
[ "$parsed2" = "3005|false" ] || fail "Expected 3005|false, got '$parsed2'"

# 3. Static parser MUST NOT execute untrusted JS via require/IIFE/expressions
sentinel="$TEST_ROOT/pwned.txt"
cfg_evil1="$TEST_ROOT/evil1.config.cjs"
cat > "$cfg_evil1" <<EOF
const fs = require('fs');
fs.writeFileSync('$sentinel', 'pwned');
module.exports = { apps: [{ env: { PORT: 9999 } }] };
EOF
parsed_evil1="$(parse_ecosystem_config_static "$cfg_evil1")"
[ "$parsed_evil1" = "|false" ] || fail "Evil CJS top-level statements must return |false, got '$parsed_evil1'"
[ ! -e "$sentinel" ] || fail "Static parser executed top-level JS in ecosystem.config.cjs!"

cfg_evil2="$TEST_ROOT/evil2.config.cjs"
cat > "$cfg_evil2" <<EOF
module.exports = {
  apps: [{
    name: require('fs').writeFileSync('$sentinel', 'pwned'),
    env: { PORT: 9999 }
  }]
};
EOF
parsed_evil2="$(parse_ecosystem_config_static "$cfg_evil2")"
[ "$parsed_evil2" = "|false" ] || fail "Evil CJS property expression must return |false, got '$parsed_evil2'"
[ ! -e "$sentinel" ] || fail "Static parser executed property expression JS in ecosystem.config.cjs!"

# 4. write_ecosystem_config safely escapes special characters (quotes, backslash, $)
tricky_name='app-"test'\''$(id)'
tricky_dir="/tmp/proj \"with\" 'quotes' \\ and \$var"
tricky_cmd="doppler run -- bash -lc 'echo \"hi\" && echo \\\$PORT'"
out_non_expo="$TEST_ROOT/generated-astro.config.cjs"
write_ecosystem_config "$out_non_expo" "$tricky_name" "$tricky_dir" "$tricky_cmd" "false" "4321" "true"

node -e '
const assert = require("assert");
const cfg = require(process.argv[1]);
const app = cfg.apps[0];
assert.strictEqual(app.name, process.argv[2]);
assert.strictEqual(app.cwd, process.argv[3]);
assert.strictEqual(app.args[0], "-lc");
assert.strictEqual(app.args[1], process.argv[4]);
assert.strictEqual(app.env.PORT, 4321);
assert.strictEqual(app.env.ASTRO_DEV_BACKGROUND, "0");
assert.strictEqual(app.autorestart, true);
' -- "$out_non_expo" "$tricky_name" "$tricky_dir" "$tricky_cmd"

parsed_generated="$(parse_ecosystem_config_static "$out_non_expo")"
[ "$parsed_generated" = "4321|true" ] || fail "Generated config round-trip failed: '$parsed_generated'"

out_expo="$TEST_ROOT/generated-expo.config.cjs"
write_ecosystem_config "$out_expo" "expo-app" "$tricky_dir" "npx expo start" "true" "" "false"
node -e '
const assert = require("assert");
const cfg = require(process.argv[1]);
const app = cfg.apps[0];
assert.strictEqual(app.name, "expo-app");
assert.strictEqual(app.autorestart, false);
assert.strictEqual(app.env, undefined);
assert.strictEqual(app.args[1], "npx expo start");
' -- "$out_expo"

# 5. pm2_app_restart_count passes target name via sys.argv safely
pm2() {
    if [ "${1:-}" = "jlist" ]; then
        cat <<'EOF'
[{"name":"normal-app","pm2_env":{"restart_time":4}},{"name":"weird'\"$(id)","pm2_env":{"restart_time":12}}]
EOF
    fi
}
rc_normal="$(pm2_app_restart_count "normal-app")"
[ "$rc_normal" = "4" ] || fail "Expected restart count 4, got '$rc_normal'"
rc_weird="$(pm2_app_restart_count "weird'\"\$(id)")"
[ "$rc_weird" = "12" ] || fail "Expected restart count 12 for tricky app name, got '$rc_weird'"

# 6. _mcp_settings_merge_entry writes valid JSON even with tricky paths
settings_json="$TEST_ROOT/settings.json"
printf '{}\n' > "$settings_json"
_mcp_settings_merge_entry "$settings_json" "codebase" "1" "command" "python3" "$tricky_dir/server.py" "$tricky_dir"
python3 -c '
import json, sys
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
assert cfg["mcpServers"]["codebase"]["args"] == [sys.argv[2] + "/server.py", sys.argv[2]]
assert "codebase" in cfg["disabledMcpServers"]
' "$settings_json" "$tricky_dir"

printf 'Ecosystem and CLI helper security tests passed.\n'
