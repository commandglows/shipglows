#!/bin/bash
# Hermetic tests for local/tunnel-lib.sh (shared by dev-tunnel.sh and local.sh).
# No network: ssh/autossh/nc/curl/lsof/ps/pgrep are stubs in a private PATH dir.

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
TEST_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/shipglows-tunnel-lib-test.XXXXXX")"
ORIGINAL_HOME="$HOME"
ORIGINAL_PATH="$PATH"
trap 'HOME="$ORIGINAL_HOME"; PATH="$ORIGINAL_PATH"; rm -rf "$TEST_ROOT"' EXIT

HOME="$TEST_ROOT/home"
mkdir -p "$HOME/.ssh" "$TEST_ROOT/bin"
STUB_LOG="$TEST_ROOT/calls.log"
PS_FILE="$TEST_ROOT/ps.txt"
: > "$STUB_LOG"
export STUB_LOG PS_FILE

# Private PATH: real tools needed by the library are exposed by absolute path only.
for tool in awk sed head grep cat tr cut mv cp mkdir bash dirname readlink; do
    real="$(command -v "$tool")"
    printf '#!/bin/sh\nexec "%s" "$@"\n' "$real" > "$TEST_ROOT/bin/$tool"
    chmod +x "$TEST_ROOT/bin/$tool"
done
make_stub() { # name exit_code_env_var
    printf '#!/bin/sh\necho "%s $*" >> "$STUB_LOG"\nexit "${%s:-0}"\n' "$1" "$2" > "$TEST_ROOT/bin/$1"
    chmod +x "$TEST_ROOT/bin/$1"
}
printf '#!/bin/sh\ncat "$PS_FILE"\n' > "$TEST_ROOT/bin/ps"
chmod +x "$TEST_ROOT/bin/ps"
for t in ssh autossh pgrep; do make_stub "$t" STUB_RC_UNUSED; done
make_stub nc STUB_RC_NC
make_stub lsof STUB_RC_LSOF
make_stub curl STUB_RC_CURL
make_stub ss STUB_RC_SS
PATH="$TEST_ROOT/bin"
export PATH

RED='' GREEN='' YELLOW='' CYAN='' BLUE='' MAGENTA='' NC=''
# shellcheck source=../../local/remote-helpers.sh
source "$REPO_ROOT/local/remote-helpers.sh"
# shellcheck source=../../local/tunnel-lib.sh
source "$REPO_ROOT/local/tunnel-lib.sh"

# Never signal real processes: record the targets instead.
KILLED=""
kill() { KILLED="${KILLED}$1 "; return 0; }

test_count=0
pass_count=0
check() {
    local name="$1"
    shift
    test_count=$((test_count + 1))
    printf 'Test %d: %s ... ' "$test_count" "$name"
    if ( "$@" ) >/dev/null 2>&1; then
        pass_count=$((pass_count + 1)); echo PASS
    else
        echo FAIL
    fi
}

HOST="user@example.test"

write_ps() {
    cat > "$PS_FILE" <<EOF
  101 autossh -M 0 -f -N -o ServerAliveInterval=30 -L 3000:127.0.0.1:3000 $HOST
  102 /usr/bin/autossh -M 0 -N $HOST -L 3001:127.0.0.1:3001
  103 ssh -N -o ExitOnForwardFailure=yes -L 3002:127.0.0.1:3002 $HOST
  104 /usr/bin/ssh -L 3003:127.0.0.1:3003 $HOST -N
  105 ssh -N -L 3004:127.0.0.1:3004 other@elsewhere.test
  106 autossh -M 0 -N -L 3005:127.0.0.1:3005 ${HOST}x
  107 ssh $HOST uptime
  108 ssh-agent -s
  109 vim notes-$HOST.txt
EOF
}

t_pids_all()      { write_ps; [ "$(tunnel_pids "$HOST" all | tr '\n' ' ')" = "101 102 103 104 " ]; }
t_pids_autossh()  { write_ps; [ "$(tunnel_pids "$HOST" autossh | tr '\n' ' ')" = "101 102 " ]; }
t_target_after_L(){ write_ps; tunnel_process_lines "$HOST" all | grep -q '^102 '; }
t_ssh_N_after_L() { write_ps; tunnel_process_lines "$HOST" all | grep -q '^104 '; }
t_other_host()    { write_ps; [ -z "$(tunnel_pids "nobody@nowhere" all)" ]; }
t_empty_host()    { write_ps; [ -z "$(tunnel_pids "" all)" ]; }
t_stop_only_matched() {
    write_ps; KILLED=""
    stop_existing_tunnels "$HOST" all
    [ "$KILLED" = "101 102 103 104 " ]
}
t_stop_autossh_only() {
    write_ps; KILLED=""
    stop_existing_tunnels "$HOST" autossh
    [ "$KILLED" = "101 102 " ]
}
t_stop_nothing() { : > "$PS_FILE"; KILLED=""; stop_existing_tunnels "$HOST" all; [ -z "$KILLED" ]; }

t_port_free_lsof_busy() { STUB_RC_LSOF=0; export STUB_RC_LSOF; ! is_local_port_free 3000; }
t_port_free_lsof_free() { STUB_RC_LSOF=1; export STUB_RC_LSOF; is_local_port_free 3000; }
t_port_free_no_tools() {
    mv "$TEST_ROOT/bin/lsof" "$TEST_ROOT/bin/lsof.off"; mv "$TEST_ROOT/bin/ss" "$TEST_ROOT/bin/ss.off"
    local rc=0; is_local_port_free 3000 || rc=1
    mv "$TEST_ROOT/bin/lsof.off" "$TEST_ROOT/bin/lsof"; mv "$TEST_ROOT/bin/ss.off" "$TEST_ROOT/bin/ss"
    [ "$rc" -eq 0 ]
}
t_port_free_uses_ss_without_lsof() {
    mv "$TEST_ROOT/bin/lsof" "$TEST_ROOT/bin/lsof.off"
    # ss stub prints nothing, so grep finds no listener and the port is free.
    local rc=0; is_local_port_free 3000 || rc=1
    mv "$TEST_ROOT/bin/lsof.off" "$TEST_ROOT/bin/lsof"
    grep -q '^ss ' "$STUB_LOG" && [ "$rc" -eq 0 ]
}

t_ready_strict_nc_only() {
    : > "$STUB_LOG"; STUB_RC_NC=1 STUB_RC_LSOF=0 STUB_RC_CURL=0
    export STUB_RC_NC STUB_RC_LSOF STUB_RC_CURL
    ! is_local_tunnel_ready 3000 strict && [ "$(grep -c . "$STUB_LOG")" = "1" ] && grep -q '^nc -z 127.0.0.1 3000' "$STUB_LOG"
}
t_ready_strict_curl_without_nc() {
    : > "$STUB_LOG"; STUB_RC_CURL=0; export STUB_RC_CURL
    mv "$TEST_ROOT/bin/nc" "$TEST_ROOT/bin/nc.off"
    local rc=0; is_local_tunnel_ready 3000 strict || rc=1
    mv "$TEST_ROOT/bin/nc.off" "$TEST_ROOT/bin/nc"
    [ "$rc" -eq 0 ] && ! grep -q '^lsof' "$STUB_LOG" && grep -q '^curl ' "$STUB_LOG"
}
t_ready_lenient_order() {
    : > "$STUB_LOG"; STUB_RC_NC=1 STUB_RC_LSOF=1 STUB_RC_CURL=0
    export STUB_RC_NC STUB_RC_LSOF STUB_RC_CURL
    is_local_tunnel_ready 3000 lenient || return 1
    [ "$(cut -d' ' -f1 "$STUB_LOG" | tr '\n' ' ')" = "nc lsof curl " ]
}
t_ready_lenient_short_circuit() {
    : > "$STUB_LOG"; STUB_RC_NC=0 STUB_RC_LSOF=1 STUB_RC_CURL=1
    export STUB_RC_NC STUB_RC_LSOF STUB_RC_CURL
    is_local_tunnel_ready 3000 lenient && [ "$(grep -c . "$STUB_LOG")" = "1" ]
}
t_ready_lenient_lsof_wins() {
    : > "$STUB_LOG"; STUB_RC_NC=1 STUB_RC_LSOF=0 STUB_RC_CURL=1
    export STUB_RC_NC STUB_RC_LSOF STUB_RC_CURL
    is_local_tunnel_ready 3000 lenient && ! grep -q '^curl' "$STUB_LOG"
}
t_ready_default_is_strict() {
    : > "$STUB_LOG"; STUB_RC_NC=1 STUB_RC_LSOF=0 STUB_RC_CURL=0
    export STUB_RC_NC STUB_RC_LSOF STUB_RC_CURL
    ! is_local_tunnel_ready 3000
}

t_collision_dup() { ! check_tunnel_port_collisions $'3000:a\n3001:b\n3000:c'; }
t_collision_msg() { check_tunnel_port_collisions $'3000:a\n3000:c' 2>&1 | grep -q 'COLLISION: port 3000 utilisé par a ET c'; }
t_collision_invalid() { ! check_tunnel_port_collisions $'abc:a\n99999:b'; }
t_collision_ok() { check_tunnel_port_collisions $'3000:a\n3001:b\n'; }

t_session_unconfigured() { REMOTE_HOST=""; [ "$(shipglows_fetch_server_session_info merge)" = "SESSION_NOT_CONFIGURED" ]; }
t_session_stderr_modes() {
    REMOTE_HOST="$HOST"
    run_remote_ssh() { echo OUT; echo ERR >&2; }
    [ "$(shipglows_fetch_server_session_info discard 2>/dev/null)" = "OUT" ] || return 1
    [ "$(shipglows_fetch_server_session_info merge 2>/dev/null | tr '\n' ' ')" = "OUT ERR " ]
}
t_banner() { [ "$(center_session_banner_text "ab" 6)" = "  ab" ] && [ "$(center_session_banner_text "abcdef" 4)" = "abcdef" ]; }
t_source_no_side_effects() {
    : > "$STUB_LOG"; unset SHIPGLOWS_TUNNEL_LIB_LOADED
    source "$REPO_ROOT/local/tunnel-lib.sh"
    [ ! -s "$STUB_LOG" ]
}
t_missing_lib_clear_error() {
    local d="$TEST_ROOT/nolib"
    mkdir -p "$d"
    cp "$REPO_ROOT/local/dev-tunnel.sh" "$REPO_ROOT/local/remote-helpers.sh" "$d/"
    local out rc=0
    out="$(bash "$d/dev-tunnel.sh" --stop 2>&1)" || rc=$?
    [ "$rc" -eq 1 ] && printf '%s' "$out" | grep -q 'tunnel-lib.sh introuvable'
}

check "tunnel_pids all matches autossh and ssh -N (target before/after -L)" t_pids_all
check "tunnel_pids autossh ignores ssh -N" t_pids_autossh
check "BUG-2026-05-05-002: SSH target after -L is matched" t_target_after_L
check "ssh -N with -N after -L is matched" t_ssh_N_after_L
check "other host never matched" t_other_host
check "empty host matches nothing" t_empty_host
check "managed stop kills only matched pids (all)" t_stop_only_matched
check "managed stop kills only matched pids (autossh)" t_stop_autossh_only
check "managed stop with no tunnel kills nothing" t_stop_nothing
check "port busy when lsof sees a listener" t_port_free_lsof_busy
check "port free when lsof sees none" t_port_free_lsof_free
check "port assumed free without lsof/ss" t_port_free_no_tools
check "port check falls back to ss without lsof" t_port_free_uses_ss_without_lsof
check "strict readiness: nc answer is final" t_ready_strict_nc_only
check "strict readiness: curl only when nc absent" t_ready_strict_curl_without_nc
check "lenient readiness probes nc, lsof, curl in order" t_ready_lenient_order
check "lenient readiness stops at first success" t_ready_lenient_short_circuit
check "lenient readiness: lsof success skips curl" t_ready_lenient_lsof_wins
check "readiness defaults to strict" t_ready_default_is_strict
check "duplicate port is a collision" t_collision_dup
check "collision message names both apps" t_collision_msg
check "invalid ports are rejected" t_collision_invalid
check "distinct ports pass" t_collision_ok
check "session info without host is SESSION_NOT_CONFIGURED" t_session_unconfigured
check "session info stderr discard vs merge" t_session_stderr_modes
check "banner centering" t_banner
check "sourcing the library has no side effects" t_source_no_side_effects
check "missing library gives a clear error" t_missing_lib_clear_error

echo ""
echo "$pass_count/$test_count tests passed"
[ "$pass_count" -eq "$test_count" ]
