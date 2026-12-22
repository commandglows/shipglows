#!/bin/bash

# Regression test: an action may explicitly leave a grouped submenu for root.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

export SHIPGLOWS_ERROR_TRAPS=false
export SHIPGLOWS_STRICT_MODE=false
source "$REPO_ROOT/cli/lib.sh"

# The frontend loops normally redraw headers; remove them from this focused
# control-flow test.
clear() { :; }
ui_screen_header() { :; }
print_header() { :; }

source "$REPO_ROOT/cli/shipglows_devserver_bash.sh"
_bash_run_menu() {
    ui_return_to_main_menu
    return 0
}
_bash_run_nested_menu "Test" "x|Back|__EXIT__"
ui_should_skip_next_pause
! ui_should_return_to_main_menu

(
    bash_root_calls=0
    _bash_run_menu() {
        bash_root_calls=$((bash_root_calls + 1))
        if [ "$bash_root_calls" -eq 1 ]; then
            ui_return_to_main_menu
            return 0
        fi
        exit 0
    }
    ui_pause() { exit 1; }
    run_menu
)

source "$REPO_ROOT/cli/shipglows_devserver_gum.sh"
_gum_run_menu() {
    ui_return_to_main_menu
    return 0
}
_gum_run_nested_menu "Test" "" "x|Back|__EXIT__"
ui_should_skip_next_pause
! ui_should_return_to_main_menu

(
    gum_root_calls=0
    _gum_run_menu() {
        gum_root_calls=$((gum_root_calls + 1))
        if [ "$gum_root_calls" -eq 1 ]; then
            ui_return_to_main_menu
            return 0
        fi
        exit 0
    }
    _gum_pause() { exit 1; }
    run_menu
)

echo "Grouped-menu return to root passed"

# BUG-2026-05-10-005. A pipe hides the one-key TTY behavior.
python3 - "$REPO_ROOT" <<'PY'
import os, pty, select, sys, time

for value, expected in [('beta-project', '/tmp/beta-project'), ('My Site', '/tmp/My Site'),
                        ('b', '/tmp/My Site'), ('x', ''), ('unknown', '')]:
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(sys.argv[1])
        os.execlp('bash', 'bash', '-c', """
            source cli/lib.sh
            selected=$(ui_choose --folders Navigate /tmp/alpha '/tmp/My Site' /tmp/beta-project) || selected=
            printf 'RESULT=<%s>\\n' "$selected"
        """)
    output = b''
    sent = False
    try:
        until = time.monotonic() + 8
        while time.monotonic() < until:
            if not select.select([fd], [], [], .1)[0]:
                continue
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            output += chunk
            if not sent and b'Choose:' in output:
                os.write(fd, (value + '\r').encode())
                sent = True
        if not sent or ('RESULT=<' + expected + '>').encode() not in output:
            raise SystemExit(f'Folder selection failed for {value!r}: {output[-180:]!r}')
    finally:
        os.close(fd)
        os.waitpid(pid, 0)
print('Folder selection through a TTY passed')
PY
