#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
TEST_ROOT="$(mktemp -d)"
trap 'rm -rf "$TEST_ROOT"' EXIT

export HOME="$TEST_ROOT/home"
mkdir -p "$HOME/.shipglows"

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

test_count=0
pass_count=0

run_check() {
    local name="$1"
    local expected="$2"
    shift 2
    test_count=$((test_count + 1))
    local rc=0
    if "$@" >/dev/null 2>&1; then
        rc=0
    else
        rc=1
    fi
    if { [ "$expected" = "pass" ] && [ "$rc" -eq 0 ]; } || { [ "$expected" = "fail" ] && [ "$rc" -ne 0 ]; }; then
        pass_count=$((pass_count + 1))
    else
        fail "$name (expected $expected, got exit=$rc)"
    fi
}

# Static check: cmd.exe must be completely removed from OAuth browser helpers
if grep -Fq "cmd.exe" "$REPO_ROOT/local/remote-helpers.sh" || grep -Fq "cmd.exe" "$REPO_ROOT/local/turso-login.sh"; then
    fail "cmd.exe still referenced in local OAuth browser helpers"
fi

# Colors expected by remote-helpers/turso-login
BLUE='' GREEN='' YELLOW='' RED='' CYAN='' NC=''

source "$REPO_ROOT/local/remote-helpers.sh"

# Valid OAuth URLs
run_check "Valid Blacksmith OAuth URL" pass validate_oauth_url "https://app.blacksmith.sh/cli/auth?callback_port=45007"
run_check "Valid Clerk OAuth URL with encoded callback" pass validate_oauth_url "https://accounts.clerk.com/oauth?redirect_uri=http%3A%2F%2F127.0.0.1%3A48321%2Fcallback&state=abc_1-2"
run_check "Valid Turso OAuth URL with fragment" pass validate_oauth_url "https://auth.turso.tech/login?redirect_url=https%3A%2F%2Fturso.tech&mode=headless#done"
run_check "Valid URL with port and query" pass validate_oauth_url "https://mcp.vercel.com:8443/oauth/authorize?client_id=cl_123&scope=read+write"

# Malicious / invalid URLs
run_check "Reject empty URL" fail validate_oauth_url ""
run_check "Reject plain http URL" fail validate_oauth_url "http://app.blacksmith.sh/cli/auth"
run_check "Reject file URI" fail validate_oauth_url "file:///etc/passwd"
run_check "Reject javascript URI" fail validate_oauth_url "javascript:alert(1)"
run_check "Reject URL with space" fail validate_oauth_url "https://example.com/auth & calc.exe"
run_check "Reject URL with double quote" fail validate_oauth_url 'https://example.com/auth"&calc.exe'
run_check "Reject URL with single quote" fail validate_oauth_url "https://example.com/auth'&calc.exe"
run_check "Reject URL with backtick" fail validate_oauth_url 'https://example.com/auth`id`'
run_check "Reject URL with backslash" fail validate_oauth_url 'https://example.com/auth\bad'
run_check "Reject URL with angle brackets" fail validate_oauth_url "https://example.com/auth<script>"
run_check "Reject URL with newline" fail validate_oauth_url $'https://example.com/auth\necho'
run_check "Reject URL with carriage return" fail validate_oauth_url $'https://example.com/auth\rcalc'
run_check "Reject URL with tab" fail validate_oauth_url $'https://example.com/auth\tcalc'
run_check "Reject URL with ANSI escape" fail validate_oauth_url $'https://example.com/\x1b[31mred'
run_check "Reject URL with userinfo @" fail validate_oauth_url "https://trusted.com@evil.com/auth"
run_check "Reject single-label host" fail validate_oauth_url "https://localhost/callback"
run_check "Reject out-of-range port" fail validate_oauth_url "https://example.com:99999/auth"
run_check "Reject empty authority" fail validate_oauth_url "https:///path"

# Optional host allowlist
SHIPGLOWS_OAUTH_ALLOWED_HOSTS="app.blacksmith.sh,*.clerk.com"
run_check "Allowlist accepts exact host" pass validate_oauth_url "https://app.blacksmith.sh/cli/auth?callback_port=45007"
run_check "Allowlist accepts wildcard subdomain" pass validate_oauth_url "https://accounts.clerk.com/oauth"
run_check "Allowlist rejects bare domain for wildcard" fail validate_oauth_url "https://clerk.com/oauth"
run_check "Allowlist rejects unlisted host" fail validate_oauth_url "https://evil.example.com/oauth"
unset SHIPGLOWS_OAUTH_ALLOWED_HOSTS

# Mock environment where only powershell.exe and sentinel cmd.exe exist in a clean PATH
MOCK_BIN="$TEST_ROOT/mock-bin"
CAPTURE_DIR="$TEST_ROOT/capture"
mkdir -p "$MOCK_BIN" "$CAPTURE_DIR"

for tool in bash env sh tr sed grep awk cat rm mkdir mv chmod; do
    if command -v "$tool" >/dev/null 2>&1; then
        tool_path="$(command -v "$tool")"
        printf '#!/bin/sh\nexec %q "$@"\n' "$tool_path" > "$MOCK_BIN/$tool"
        chmod +x "$MOCK_BIN/$tool"
    fi
done

cat > "$MOCK_BIN/cmd.exe" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$CAPTURE_DIR/cmd_invoked"
exit 99
EOF
chmod +x "$MOCK_BIN/cmd.exe"

cat > "$MOCK_BIN/powershell.exe" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$CAPTURE_DIR/ps_args"
printf '%s' "\${SHIPGLOWS_OAUTH_URL:-}" > "$CAPTURE_DIR/ps_url"
printf '%s' "\${WSLENV:-}" > "$CAPTURE_DIR/ps_wslenv"
exit 0
EOF
chmod +x "$MOCK_BIN/powershell.exe"

VALID_URL='https://app.blacksmith.sh/cli/auth?callback_port=45007&state=a_1-2'
BAD_URL='https://evil.com/oauth"&calc.exe'

# Test open_browser_or_print from remote-helpers.sh
(
    export PATH="$MOCK_BIN"
    open_browser_or_print "$VALID_URL" "Blacksmith OAuth" >/dev/null
    [ ! -e "$CAPTURE_DIR/cmd_invoked" ] || fail "remote-helpers invoked cmd.exe"
    [ -f "$CAPTURE_DIR/ps_url" ] || fail "remote-helpers did not invoke powershell.exe"
    [ "$(cat "$CAPTURE_DIR/ps_url")" = "$VALID_URL" ] || fail "remote-helpers did not pass exact URL via SHIPGLOWS_OAUTH_URL"
    printf '%s' "$(cat "$CAPTURE_DIR/ps_wslenv")" | grep -Fq "SHIPGLOWS_OAUTH_URL" || fail "remote-helpers did not export SHIPGLOWS_OAUTH_URL in WSLENV"
    printf '%s' "$(cat "$CAPTURE_DIR/ps_args")" | grep -Fq 'Start-Process -- $env:SHIPGLOWS_OAUTH_URL' || fail "remote-helpers did not invoke Start-Process with env var"

    rm -f "$CAPTURE_DIR/ps_args" "$CAPTURE_DIR/ps_url" "$CAPTURE_DIR/ps_wslenv"
    if open_browser_or_print "$BAD_URL" "Blacksmith OAuth" >"$CAPTURE_DIR/bad_out" 2>"$CAPTURE_DIR/bad_err"; then
        fail "remote-helpers must fail closed on invalid OAuth URL"
    fi
    [ ! -e "$CAPTURE_DIR/ps_args" ] || fail "remote-helpers invoked powershell.exe on invalid URL"
    [ ! -e "$CAPTURE_DIR/cmd_invoked" ] || fail "remote-helpers invoked cmd.exe on invalid URL"
    if grep -Fq "calc.exe" "$CAPTURE_DIR/bad_out" || grep -Fq "calc.exe" "$CAPTURE_DIR/bad_err"; then
        fail "remote-helpers echoed untrusted rejected payload"
    fi
)
pass_count=$((pass_count + 2))
test_count=$((test_count + 2))

# Test turso-login.sh extract_auth_url & open_browser_or_print
rm -f "$CAPTURE_DIR/ps_args" "$CAPTURE_DIR/ps_url" "$CAPTURE_DIR/ps_wslenv" "$CAPTURE_DIR/cmd_invoked"
source "$REPO_ROOT/local/turso-login.sh"

LOGIN_OUTPUT_FILE="$TEST_ROOT/turso-login.log"
printf '\033[34mOpen:\033[0m https://auth.turso.tech/login?token=abc_123&mode=headless\r\n' > "$LOGIN_OUTPUT_FILE"
extracted="$(extract_auth_url)"
[ "$extracted" = "https://auth.turso.tech/login?token=abc_123&mode=headless" ] || fail "turso extract_auth_url failed: '$extracted'"

printf 'Bad: https://auth.turso.tech/login`id`\n' > "$LOGIN_OUTPUT_FILE"
if extract_auth_url >/dev/null 2>&1; then
    fail "turso extract_auth_url must reject backtick injection"
fi

(
    export PATH="$MOCK_BIN"
    open_browser_or_print "$VALID_URL" >/dev/null
    [ ! -e "$CAPTURE_DIR/cmd_invoked" ] || fail "turso-login invoked cmd.exe"
    [ -f "$CAPTURE_DIR/ps_url" ] || fail "turso-login did not invoke powershell.exe"
    [ "$(cat "$CAPTURE_DIR/ps_url")" = "$VALID_URL" ] || fail "turso-login did not pass exact URL via SHIPGLOWS_OAUTH_URL"
    printf '%s' "$(cat "$CAPTURE_DIR/ps_wslenv")" | grep -Fq "SHIPGLOWS_OAUTH_URL" || fail "turso-login did not export SHIPGLOWS_OAUTH_URL in WSLENV"

    rm -f "$CAPTURE_DIR/ps_args" "$CAPTURE_DIR/ps_url" "$CAPTURE_DIR/ps_wslenv"
    if open_browser_or_print "$BAD_URL" >"$CAPTURE_DIR/t_bad_out" 2>"$CAPTURE_DIR/t_bad_err"; then
        fail "turso-login must fail closed on invalid URL"
    fi
    [ ! -e "$CAPTURE_DIR/ps_args" ] || fail "turso-login invoked powershell.exe on invalid URL"
)
pass_count=$((pass_count + 3))
test_count=$((test_count + 3))

printf 'OAuth browser security tests passed (%d/%d).\n' "$pass_count" "$test_count"
