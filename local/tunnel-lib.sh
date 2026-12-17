#!/bin/bash
# tunnel-lib.sh - Shared tunnel lifecycle helpers for local/dev-tunnel.sh and local/local.sh.
#
# Sourced only (never executed). Sourcing has no side effects: no process scan,
# no network access, no shell option changes. It must be sourced after
# remote-helpers.sh (run_remote_ssh and check helpers) and expects the caller to
# define the colour variables (RED, GREEN, YELLOW, CYAN, NC) before calling the
# functions that print.

[ -z "${SHIPGLOWS_TUNNEL_LIB_LOADED:-}" ] || return 0
SHIPGLOWS_TUNNEL_LIB_LOADED=1

# center_session_banner_text TEXT [WIDTH=50]
center_session_banner_text() {
    local text="$1"
    local width="${2:-50}"
    local text_len=${#text}

    if [ "$text_len" -ge "$width" ]; then
        printf "%s" "$text"
        return
    fi

    local pad=$(( (width - text_len) / 2 ))
    printf "%*s%s" "$pad" "" "$text"
}

print_remote_app_warmup_hint() {
    local port="$1"
    local name="$2"

    echo -e "    ${YELLOW}Le tunnel peut être créé avant que l'app distante écoute vraiment.${NC}"
    echo -e "    ${YELLOW}Si ${name} reconstruit Flutter Web, attendez dans les logs PM2 :${NC}"
    echo -e "      ${CYAN}pm2 logs ${name} --lines 50${NC}"
    echo -e "      ${GREEN}✓ Built build/web${NC}"
    echo -e "      ${GREEN}... serving on http://localhost:${port}${NC}"
    echo -e "    ${YELLOW}Puis relancez urls/tunnel.${NC}"
}

# is_local_port_free PORT - 0 when nothing listens on PORT (lsof, else ss, else assume free).
is_local_port_free() {
    local port="$1"
    if command -v lsof >/dev/null 2>&1; then
        ! lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1
        return
    fi
    if command -v ss >/dev/null 2>&1; then
        ! ss -ltn "( sport = :$port )" 2>/dev/null | grep -q ":$port"
        return
    fi
    return 0
}

# is_local_tunnel_ready PORT [strict|lenient]
#   strict  (dev-tunnel.sh): nc when installed (its answer is final), else curl.
#   lenient (local.sh menu): nc, then lsof, then curl; the first success wins.
is_local_tunnel_ready() {
    local port="$1"
    local mode="${2:-strict}"

    if [ "$mode" = "lenient" ]; then
        if command -v nc >/dev/null 2>&1 && nc -z 127.0.0.1 "$port" >/dev/null 2>&1; then
            return 0
        fi
        if command -v lsof >/dev/null 2>&1 && lsof -i :"$port" >/dev/null 2>&1; then
            return 0
        fi
        curl -s --connect-timeout 1 "http://127.0.0.1:${port}" >/dev/null 2>&1
        return
    fi

    if command -v nc >/dev/null 2>&1; then
        nc -z 127.0.0.1 "$port" >/dev/null 2>&1
        return
    fi

    curl -s --connect-timeout 1 "http://127.0.0.1:${port}" >/dev/null 2>&1
}

# tunnel_cmd_matches HOST KINDS CMD
# KINDS: "autossh" (autossh supervisors only) or "all" (autossh and `ssh -N`).
# HOST must be a whole argument; its position relative to -L does not matter
# (BUG-2026-05-05-002: the SSH target can follow -L).
tunnel_cmd_matches() {
    local host="$1"
    local kinds="${2:-all}"
    local cmd=" $3 "

    [ -n "$host" ] || return 1
    [[ "$cmd" == *" $host "* ]] || return 1

    case "$cmd" in
        *" autossh "*" -L "*":127.0.0.1:"*|*"/autossh "*" -L "*":127.0.0.1:"*)
            return 0
            ;;
    esac

    [ "$kinds" = "all" ] || return 1
    case "$cmd" in
        *" ssh "*|*"/ssh "*) ;;
        *) return 1 ;;
    esac
    [[ "$cmd" == *" -N "* ]] || return 1
    [[ "$cmd" == *" -L "*":127.0.0.1:"* ]] || return 1
    return 0
}

# tunnel_process_lines HOST [KINDS=all] - prints "PID ARGS" for each managed tunnel process.
tunnel_process_lines() {
    local host="$1"
    local kinds="${2:-all}"

    ps -eo pid=,args= | while read -r pid cmd; do
        [ -n "$pid" ] || continue
        if tunnel_cmd_matches "$host" "$kinds" "$cmd"; then
            printf "%s %s\n" "$pid" "$cmd"
        fi
    done
}

# tunnel_pids HOST [KINDS=all] - prints one managed tunnel PID per line.
tunnel_pids() {
    tunnel_process_lines "$1" "${2:-all}" | awk '{print $1}'
}

# kill_tunnel_pids PIDS - best-effort kill of a newline-separated PID list (only those PIDs).
kill_tunnel_pids() {
    local pids="$1"
    local pid

    [ -n "$pids" ] || return 0
    while IFS= read -r pid; do
        [ -n "$pid" ] || continue
        kill "$pid" 2>/dev/null || true
    done <<< "$pids"
}

# stop_existing_tunnels HOST [KINDS=all] - stop the managed tunnels of HOST, nothing else.
stop_existing_tunnels() {
    local pids
    pids="$(tunnel_pids "$1" "${2:-all}" || true)"
    kill_tunnel_pids "$pids"
}

# check_tunnel_port_collisions ENTRIES
# ENTRIES: newline-separated "port:name". Prints a message per invalid port or
# duplicated port; returns 1 when any was found, 0 otherwise. No bash-4 arrays.
check_tunnel_port_collisions() {
    local entries="$1"
    local seen=""
    local collision=0
    local entry port name previous

    while IFS= read -r entry; do
        [ -n "$entry" ] || continue
        IFS=':' read -r port name <<< "$entry"
        if ! validate_tcp_port "$port"; then
            echo -e "${RED}✗ Port PM2 invalide ignoré par sécurité: $port${NC}"
            collision=1
            continue
        fi
        previous="$(printf '%s\n' "$seen" | sed -n "s/^${port}=//p" | head -n 1)"
        if [ -n "$previous" ]; then
            echo -e "${RED}⚠ COLLISION: port $port utilisé par $previous ET $name${NC}"
            collision=1
        fi
        seen="${seen}${port}=${name}"$'\n'
    done <<< "$entries"

    [ "$collision" -eq 0 ]
}

# shipglows_fetch_server_session_info [discard|merge]
# Reads the server session identity over SSH. "discard" (default, dev-tunnel)
# drops SSH stderr; "merge" (menu) keeps it in the output.
shipglows_fetch_server_session_info() {
    local stderr_mode="${1:-discard}"
    local remote_cmd

    if [ -z "${REMOTE_HOST:-}" ]; then
        echo SESSION_NOT_CONFIGURED
        return 0
    fi

    remote_cmd="bash -lc '
        for lib_path in \
            \"\${SHIPGLOWS_ROOT:-\$HOME/.shipglows/runtime}/lib.sh\" \
            \"\${SHIPGLOWS_ROOT:-\$HOME/.shipglows/runtime}/cli/lib.sh\" \
            \"\$HOME/.shipglows/runtime/cli/lib.sh\"
        do
            if [ -f \"\$lib_path\" ]; then
                source \"\$lib_path\" 2>/dev/null
                get_session_info_for_ssh 2>/dev/null
                exit 0
            fi
        done

        echo SESSION_NOT_FOUND
    '"

    if [ "$stderr_mode" = "merge" ]; then
        run_remote_ssh "$remote_cmd" 2>&1
    else
        run_remote_ssh "$remote_cmd" 2>/dev/null
    fi
}
