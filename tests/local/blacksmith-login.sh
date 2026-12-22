#!/usr/bin/env bash
# Exercise the real callback orchestration without contacting a provider.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
sandbox="$(mktemp -d)"
trap 'rm -rf -- "$sandbox"' EXIT
export HOME="$sandbox/home"
export SHIPGLOWS_LOCAL_CONFIG_DIR="$HOME/.shipglows"
export SHIPGLOWS_LEGACY_LOCAL_CONFIG_DIR="$HOME/.shipglows"
mkdir -p "$HOME" "$sandbox/local"
cp "$root/local/"{blacksmith-login,remote-helpers}.sh "$sandbox/local/"
source "$sandbox/local/blacksmith-login.sh"
trap 'cleanup; rm -rf -- "$sandbox"' EXIT
REMOTE_HOST=fixture.invalid
LOGIN_TIMEOUT_SECONDS=6
TMP_DIR="$sandbox/run"
mkdir "$TMP_DIR"
OAUTH_OUTPUT_FILE="$TMP_DIR/oauth"
TUNNEL_LOG_FILE="$TMP_DIR/tunnel"
url='https://app.blacksmith.sh/cli/auth?callback_port=45007'
run_remote_ssh() {
    case "$1" in
        *'echo CLI='*) printf 'CLI=ok\nCREDS=no\n' ;;
        *'blacksmith auth login'*)
            echo "$url"
            for ((i=0;i<100;i++)); do
                if [[ -f "$sandbox/opened" ]]; then return 0; fi
                sleep 0.1
            done
            return 1 ;;
        *'test -s '*) [[ -f "$sandbox/opened" ]] ;;
        *) return 1 ;;
    esac
}
check_local_port_free() { [[ "$1" == 45007 && ! -f "$sandbox/busy" ]]; }
ssh_tunnel_args() { :; }
ssh() {
    [[ "$*" == '-N -L 45007:127.0.0.1:45007 fixture.invalid' ]] || return 1
    touch "$sandbox/forward"
    exec sleep 15
}
open_browser_or_print() {
    [[ "$1" == "$url" && -f "$sandbox/forward" ]] || return 1
    touch "$sandbox/opened"
}
run_blacksmith_login >/dev/null
[[ -f "$sandbox/opened" ]]
cleanup
if kill -0 "$TUNNEL_PID" 2>/dev/null; then exit 1; fi
TUNNEL_PID=''
REMOTE_SSH_PID=''
mkdir "$TMP_DIR"
rm "$sandbox/opened" "$sandbox/forward"
touch "$sandbox/busy"
if run_blacksmith_login >/dev/null; then exit 1; fi
[[ ! -e "$sandbox/opened" && ! -e "$sandbox/forward" ]]
echo 'Blacksmith callback ordering, cleanup and busy-port refusal passed'
