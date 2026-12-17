# ============================================================================
# MEMORY (RAM) MONITORING UTILITIES
# ============================================================================

# mem_available_kb - Available memory in KB (MemAvailable from /proc/meminfo)
mem_available_kb() {
    awk '/^MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null
}

# mem_total_kb - Total memory in KB
mem_total_kb() {
    awk '/^MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null
}

# mem_available_human - Human-readable available memory (e.g. "20G")
mem_available_human() {
    local kb
    kb=$(mem_available_kb)
    if [ -z "$kb" ]; then
        echo "?"
        return
    fi
    local bytes=$((kb * 1024))
    if command -v numfmt >/dev/null 2>&1; then
        numfmt --to=iec "$bytes" 2>/dev/null || echo "${kb}K"
    else
        # Fallback: convert to GB
        echo "$((kb / 1024 / 1024))G"
    fi
}

# mem_total_human - Human-readable total memory
mem_total_human() {
    local kb
    kb=$(mem_total_kb)
    if [ -z "$kb" ]; then
        echo "?"
        return
    fi
    local bytes=$((kb * 1024))
    if command -v numfmt >/dev/null 2>&1; then
        numfmt --to=iec "$bytes" 2>/dev/null || echo "${kb}K"
    else
        echo "$((kb / 1024 / 1024))G"
    fi
}

# mem_swap_total_kb - Configured swap in KB
mem_swap_total_kb() {
    awk '/^SwapTotal:/ {print $2}' /proc/meminfo 2>/dev/null
}

# mem_swap_free_kb - Currently unused swap in KB
mem_swap_free_kb() {
    awk '/^SwapFree:/ {print $2}' /proc/meminfo 2>/dev/null
}

# mem_swap_used_pct - Integer percentage of configured swap currently used
mem_swap_used_pct() {
    local total_kb free_kb
    total_kb=$(mem_swap_total_kb)
    free_kb=$(mem_swap_free_kb)
    if ! [[ "$total_kb" =~ ^[1-9][0-9]*$ ]] || ! [[ "$free_kb" =~ ^[0-9]+$ ]]; then
        echo "unknown"
        return
    fi
    [ "$free_kb" -le "$total_kb" ] || free_kb="$total_kb"
    echo $(( (total_kb - free_kb) * 100 / total_kb ))
}

# mem_psi_avg10 - Linux PSI avg10 value for `some` or `full` memory stalls
mem_psi_avg10() {
    local kind="$1"
    case "$kind" in
        some|full) ;;
        *) echo "unknown"; return ;;
    esac
    if [ ! -r /proc/pressure/memory ]; then
        echo "unknown"
        return
    fi
    local value
    value=$(awk -v kind="$kind" '
        $1 == kind {
            for (i = 2; i <= NF; i++) {
                if ($i ~ /^avg10=/) {
                    sub(/^avg10=/, "", $i)
                    print $i
                    exit
                }
            }
        }
    ' /proc/pressure/memory 2>/dev/null)
    if [[ "$value" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
        echo "$value"
    else
        echo "unknown"
    fi
}

mem_metric_integer() {
    local value="$1"
    if [[ "$value" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
        echo "${value%%.*}"
    else
        echo "unknown"
    fi
}

# mem_pressure_level - Print ok, warning, or critical from available RAM
mem_pressure_level() {
    local avail_kb total_kb
    avail_kb=$(mem_available_kb)
    total_kb=$(mem_total_kb)
    if ! [[ "$avail_kb" =~ ^[0-9]+$ ]] || ! [[ "$total_kb" =~ ^[1-9][0-9]*$ ]]; then
        echo "unknown"
        return
    fi

    local warn_pct="${SHIPGLOWS_MEM_WARN_PCT:-20}"
    local critical_pct="${SHIPGLOWS_MEM_CRITICAL_PCT:-10}"
    [[ "$warn_pct" =~ ^[1-9][0-9]*$ ]] && [ "$warn_pct" -le 100 ] || warn_pct=20
    [[ "$critical_pct" =~ ^[1-9][0-9]*$ ]] && [ "$critical_pct" -le 100 ] || critical_pct=10
    if [ "$critical_pct" -ge "$warn_pct" ]; then
        warn_pct=20
        critical_pct=10
    fi

    if [ $((avail_kb * 100)) -lt $((total_kb * critical_pct)) ]; then
        echo "critical"
        return
    fi

    if [ $((avail_kb * 100)) -lt $((total_kb * warn_pct)) ]; then
        echo "warning"
        return
    fi

    # Compatibility override for installations that intentionally set an
    # absolute threshold. It is no longer enabled by default on small VMs.
    local warn_gb="${SHIPGLOWS_MEM_WARN_GB:-}"
    if [[ "$warn_gb" =~ ^[1-9][0-9]*$ ]] && [ "$avail_kb" -lt $((warn_gb * 1024 * 1024)) ]; then
        echo "warning"
        return
    fi

    echo "ok"
}

# mem_system_pressure_level - Combine available RAM, swap use and Linux PSI
mem_system_pressure_level() {
    local ram_level swap_pct psi_some psi_full psi_some_int psi_full_int
    ram_level=$(mem_pressure_level)
    swap_pct=$(mem_swap_used_pct)
    psi_some=$(mem_psi_avg10 some)
    psi_full=$(mem_psi_avg10 full)
    psi_some_int=$(mem_metric_integer "$psi_some")
    psi_full_int=$(mem_metric_integer "$psi_full")

    local swap_warn="${SHIPGLOWS_SWAP_WARN_PCT:-80}"
    local swap_critical="${SHIPGLOWS_SWAP_CRITICAL_PCT:-90}"
    local psi_warn="${SHIPGLOWS_MEM_PSI_WARN_PCT:-25}"
    local psi_critical="${SHIPGLOWS_MEM_PSI_CRITICAL_PCT:-10}"
    [[ "$swap_warn" =~ ^[1-9][0-9]*$ ]] && [ "$swap_warn" -le 100 ] || swap_warn=80
    [[ "$swap_critical" =~ ^[1-9][0-9]*$ ]] && [ "$swap_critical" -le 100 ] || swap_critical=90
    [ "$swap_critical" -gt "$swap_warn" ] || { swap_warn=80; swap_critical=90; }
    [[ "$psi_warn" =~ ^[1-9][0-9]*$ ]] && [ "$psi_warn" -le 100 ] || psi_warn=25
    [[ "$psi_critical" =~ ^[1-9][0-9]*$ ]] && [ "$psi_critical" -le 100 ] || psi_critical=10

    if [ "$ram_level" = "critical" ]; then
        echo "critical"
        return
    fi
    if [[ "$psi_full_int" =~ ^[0-9]+$ ]] && [ "$psi_full_int" -ge "$psi_critical" ]; then
        echo "critical"
        return
    fi
    if [[ "$swap_pct" =~ ^[0-9]+$ ]] && [ "$swap_pct" -ge "$swap_critical" ] \
        && [ "$ram_level" = "warning" ]; then
        echo "critical"
        return
    fi
    if [ "$ram_level" = "warning" ]; then
        echo "warning"
        return
    fi
    if [[ "$psi_some_int" =~ ^[0-9]+$ ]] && [ "$psi_some_int" -ge "$psi_warn" ]; then
        echo "warning"
        return
    fi
    if [[ "$swap_pct" =~ ^[0-9]+$ ]] && [ "$swap_pct" -ge "$swap_warn" ]; then
        echo "warning"
        return
    fi
    if [ "$ram_level" = "unknown" ] && [ "$swap_pct" = "unknown" ] \
        && [ "$psi_some_int" = "unknown" ] && [ "$psi_full_int" = "unknown" ]; then
        echo "unknown"
        return
    fi
    echo "ok"
}

# mem_is_low - Returns 0 for warning or critical available-memory pressure
mem_is_low() {
    local level
    level=$(mem_pressure_level)
    [ "$level" = "warning" ] || [ "$level" = "critical" ]
}

# mem_top_processes - Top N processes sorted by RSS memory
# Output: USER PID %MEM RSS_HUMAN ELAPSED COMMAND
mem_top_processes() {
    local n="${1:-${SHIPGLOWS_MONITOR_TOP_N:-15}}"
    # ps with RSS in KB, elapsed time, and command
    ps axo user,pid,pmem,rss,etimes,comm --sort=-rss --no-headers 2>/dev/null | head -n "$n" | while read -r user pid pmem rss etimes comm; do
        local rss_human
        if [ "$rss" -ge 1048576 ]; then
            rss_human="$(( rss / 1048576 ))G"
        elif [ "$rss" -ge 1024 ]; then
            rss_human="$(( rss / 1024 ))M"
        else
            rss_human="${rss}K"
        fi
        # Convert elapsed seconds to human readable
        local elapsed_human
        if [ "$etimes" -ge 86400 ]; then
            elapsed_human="$(( etimes / 86400 ))d$(( (etimes % 86400) / 3600 ))h"
        elif [ "$etimes" -ge 3600 ]; then
            elapsed_human="$(( etimes / 3600 ))h$(( (etimes % 3600) / 60 ))m"
        elif [ "$etimes" -ge 60 ]; then
            elapsed_human="$(( etimes / 60 ))m$(( etimes % 60 ))s"
        else
            elapsed_human="${etimes}s"
        fi
        printf "%s|%s|%s|%s|%s|%s\n" "$user" "$pid" "$pmem" "$rss_human" "$elapsed_human" "$comm"
    done
}

# mem_long_running_processes - Processes running longer than threshold
# Returns processes with etimes > SHIPGLOWS_PROCESS_LONG_RUNNING_HOURS (in hours)
mem_long_running_processes() {
    local hours="${SHIPGLOWS_PROCESS_LONG_RUNNING_HOURS:-24}"
    local threshold_secs=$((hours * 3600))
    # Only show processes using > 100MB RSS to filter noise
    ps axo user,pid,pmem,rss,etimes,comm --sort=-rss --no-headers 2>/dev/null | while read -r user pid pmem rss etimes comm; do
        if [ "$etimes" -ge "$threshold_secs" ] && [ "$rss" -ge 102400 ]; then
            local rss_human
            if [ "$rss" -ge 1048576 ]; then
                rss_human="$(( rss / 1048576 ))G"
            elif [ "$rss" -ge 1024 ]; then
                rss_human="$(( rss / 1024 ))M"
            else
                rss_human="${rss}K"
            fi
            local days=$(( etimes / 86400 ))
            local hours_rem=$(( (etimes % 86400) / 3600 ))
            local elapsed_human="${days}d${hours_rem}h"
            printf "%s|%s|%s|%s|%s|%s\n" "$user" "$pid" "$pmem" "$rss_human" "$elapsed_human" "$comm"
        fi
    done
}

mcp_process_matches() {
    local args="$1"
    case "$args" in
        *"convex@latest mcp start"*|*"convex mcp start"*|*"@playwright/mcp"*|*"playwright-mcp"*|*"@upstash/context7-mcp"*|*"dataforseo-mcp-server"*)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

mcp_process_provider() {
    local args="$1"
    case "$args" in
        *"convex@latest mcp start"*|*"convex mcp start"*) printf 'convex' ;;
        *"@playwright/mcp"*|*"playwright-mcp"*) printf 'playwright' ;;
        *"@upstash/context7-mcp"*) printf 'context7' ;;
        *"dataforseo-mcp-server"*) printf 'dataforseo' ;;
        *) printf 'unknown' ;;
    esac
}

process_codex_ancestor() {
    local pid="$1"
    local depth=0
    local ppid comm args

    while [ -n "$pid" ] && [ "$pid" -gt 1 ] 2>/dev/null && [ "$depth" -lt 25 ]; do
        comm=$(ps -o comm= -p "$pid" 2>/dev/null | awk '{print $1}' || true)
        args=$(ps -o args= -p "$pid" 2>/dev/null || true)
        if [ "$comm" = "codex" ] || [[ "$args" == *"/codex"* ]] || [[ "$args" == *"/bin/codex"* ]]; then
            printf '%s' "$pid"
            return 0
        fi
        ppid=$(ps -o ppid= -p "$pid" 2>/dev/null | awk '{print $1}' || true)
        [ -n "$ppid" ] || break
        pid="$ppid"
        depth=$((depth + 1))
    done

    return 1
}

mcp_process_groups() {
    local raw=""
    local line pid ppid pgid tty etimes rss pcpu comm args provider ancestor

    while read -r pid ppid pgid tty etimes rss pcpu comm args; do
        [ -n "$pid" ] || continue
        if ! mcp_process_matches "$args"; then
            continue
        fi
        provider=$(mcp_process_provider "$args")
        ancestor=$(process_codex_ancestor "$pid" || true)
        raw+="${pgid}|${pid}|${ppid}|${tty}|${etimes}|${rss}|${pcpu}|${provider}|${ancestor:-none}|${comm}|${args}"$'\n'
    done < <(ps -eo pid=,ppid=,pgid=,tty=,etimes=,rss=,pcpu=,comm=,args= --no-headers 2>/dev/null)

    [ -n "$raw" ] || return 0

    printf '%s' "$raw" | awk -F'|' '
        NF >= 11 {
            pgid=$1
            count[pgid]++
            rss[pgid]+=$6
            if ($5 > etime[pgid]) etime[pgid]=$5
            if (providers[pgid] == "") providers[pgid]=$8
            else if (providers[pgid] !~ "(^|,)" $8 "(,|$)") providers[pgid]=providers[pgid] "," $8
            if (ancestors[pgid] == "") ancestors[pgid]=$9
            else if (ancestors[pgid] !~ "(^|,)" $9 "(,|$)") ancestors[pgid]=ancestors[pgid] "," $9
            if (pids[pgid] == "") pids[pgid]=$2
            else pids[pgid]=pids[pgid] "," $2
            tty[pgid]=$4
            if (cmd[pgid] == "") cmd[pgid]=$11
        }
        END {
            for (pgid in count) {
                print pgid "|" count[pgid] "|" rss[pgid] "|" etime[pgid] "|" providers[pgid] "|" ancestors[pgid] "|" pids[pgid] "|" tty[pgid] "|" cmd[pgid]
            }
        }
    ' | sort -t'|' -k4,4nr
}

mcp_format_elapsed() {
    local etimes="${1:-0}"
    if [ "$etimes" -ge 86400 ]; then
        printf '%sd%sh' "$((etimes / 86400))" "$(((etimes % 86400) / 3600))"
    elif [ "$etimes" -ge 3600 ]; then
        printf '%sh%sm' "$((etimes / 3600))" "$(((etimes % 3600) / 60))"
    elif [ "$etimes" -ge 60 ]; then
        printf '%sm%ss' "$((etimes / 60))" "$((etimes % 60))"
    else
        printf '%ss' "$etimes"
    fi
}

mcp_format_rss() {
    local rss="${1:-0}"
    if [ "$rss" -ge 1048576 ]; then
        printf '%sG' "$((rss / 1048576))"
    elif [ "$rss" -ge 1024 ]; then
        printf '%sM' "$((rss / 1024))"
    else
        printf '%sK' "$rss"
    fi
}

pgid_contains_codex() {
    local pgid="$1"
    ps -o comm=,args= -g "$pgid" 2>/dev/null | grep -Eq '(^|[[:space:]])codex([[:space:]]|$)|/codex'
}

orphaned_dev_tool_provider() {
    local args="$1"
    case "$args" in
        *"/vercel/dist/vc.js"*) printf 'vercel'; return 0 ;;
        *) return 1 ;;
    esac
}

# Return success when a group must be protected from emergency rescue.
orphaned_dev_tool_group_protected() {
    local pgid="$1"
    local current_uid row_pgid row_uid tty comm args provider found=0
    current_uid=$(id -u 2>/dev/null) || return 0

    while read -r row_pgid row_uid tty comm args; do
        [ "$row_pgid" = "$pgid" ] || continue
        [ -n "$row_uid" ] || continue
        found=1
        [ "$row_uid" = "$current_uid" ] || return 0
        [ "$tty" = "?" ] || return 0
        case "$comm" in
            ssh|sshd|tmux|tmux:*|codex|systemd|PM2|caddy|bash|sh|zsh|fish)
                return 0
                ;;
        esac
        provider=$(orphaned_dev_tool_provider "$args" || true)
        [ -n "$provider" ] || return 0
    done < <(ps -eo pgid=,uid=,tty=,comm=,args= --no-headers 2>/dev/null)

    [ "$found" -eq 0 ] && return 0
    return 1
}

# Output: PGID|COUNT|RSS_KB|ELAPSED_SECONDS|PROVIDERS|PIDS
orphaned_dev_tool_groups() {
    local current_uid min_rss_mb min_age min_rss_kb raw=""
    local pid ppid pgid uid tty etimes rss comm args provider
    current_uid=$(id -u 2>/dev/null) || return 0
    min_rss_mb="${SHIPGLOWS_ORPHAN_TOOL_MIN_RSS_MB:-100}"
    min_age="${SHIPGLOWS_ORPHAN_TOOL_MIN_AGE_SECONDS:-120}"
    [[ "$min_rss_mb" =~ ^[1-9][0-9]*$ ]] || min_rss_mb=100
    [[ "$min_age" =~ ^[1-9][0-9]*$ ]] || min_age=120
    min_rss_kb=$((min_rss_mb * 1024))

    while read -r pid ppid pgid uid tty etimes rss comm args; do
        [[ "$pid" =~ ^[0-9]+$ ]] || continue
        [[ "$ppid" =~ ^[0-9]+$ ]] || continue
        [[ "$pgid" =~ ^[0-9]+$ ]] || continue
        [[ "$etimes" =~ ^[0-9]+$ ]] || continue
        [[ "$rss" =~ ^[0-9]+$ ]] || continue
        [ "$uid" = "$current_uid" ] || continue
        [ "$ppid" -eq 1 ] || continue
        [ "$tty" = "?" ] || continue
        [ "$etimes" -ge "$min_age" ] || continue
        [ "$rss" -ge "$min_rss_kb" ] || continue
        provider=$(orphaned_dev_tool_provider "$args" || true)
        [ -n "$provider" ] || continue
        raw+="${pgid}|${pid}|${rss}|${etimes}|${provider}"$'\n'
    done < <(ps -eo pid=,ppid=,pgid=,uid=,tty=,etimes=,rss=,comm=,args= --no-headers 2>/dev/null)

    [ -n "$raw" ] || return 0

    local grouped row_pgid count total_rss max_age providers pids
    grouped=$(printf '%s' "$raw" | awk -F'|' '
        NF == 5 {
            pgid=$1
            count[pgid]++
            rss[pgid]+=$3
            if ($4 > age[pgid]) age[pgid]=$4
            if (providers[pgid] == "") providers[pgid]=$5
            else if (providers[pgid] !~ "(^|,)" $5 "(,|$)") providers[pgid]=providers[pgid] "," $5
            if (pids[pgid] == "") pids[pgid]=$2
            else pids[pgid]=pids[pgid] "," $2
        }
        END {
            for (pgid in count) {
                print pgid "|" count[pgid] "|" rss[pgid] "|" age[pgid] "|" providers[pgid] "|" pids[pgid]
            }
        }
    ' | sort -t'|' -k4,4nr)

    while IFS='|' read -r row_pgid count total_rss max_age providers pids; do
        [ -n "$row_pgid" ] || continue
        if ! orphaned_dev_tool_group_protected "$row_pgid"; then
            printf '%s|%s|%s|%s|%s|%s\n' \
                "$row_pgid" "$count" "$total_rss" "$max_age" "$providers" "$pids"
        fi
    done <<< "$grouped"
}

orphaned_dev_tool_group_is_candidate() {
    local expected_pgid="$1"
    local pgid count rss etime providers pids
    [[ "$expected_pgid" =~ ^[0-9]+$ ]] || return 1
    while IFS='|' read -r pgid count rss etime providers pids; do
        [ "$pgid" = "$expected_pgid" ] && return 0
    done <<< "$(orphaned_dev_tool_groups)"
    return 1
}

process_group_has_members() {
    local expected_pgid="$1"
    local pgid pid
    while read -r pgid pid; do
        [ "$pgid" = "$expected_pgid" ] && return 0
    done < <(ps -eo pgid=,pid= --no-headers 2>/dev/null)
    return 1
}

show_orphaned_dev_tool_groups() {
    local groups
    groups=$(orphaned_dev_tool_groups)
    if [ -z "$groups" ]; then
        echo -e "${GREEN}No verified orphaned developer tool groups detected.${NC}"
        return 0
    fi

    echo -e "${BLUE}â”â”â” Orphaned Developer Tool Groups â”â”â”${NC}"
    printf "  ${CYAN}%-8s %-5s %-8s %-8s %-14s %-s${NC}\n" "PGID" "PROCS" "RSS" "UPTIME" "PROVIDER" "PIDS"
    local pgid count rss etime providers pids
    while IFS='|' read -r pgid count rss etime providers pids; do
        printf "  ${YELLOW}%-8s %-5s %-8s %-8s %-14s${NC} %-s\n" \
            "$pgid" "$count" "$(mcp_format_rss "$rss")" "$(mcp_format_elapsed "$etime")" "$providers" "$pids"
    done <<< "$groups"
}

stop_orphaned_dev_tool_group() {
    local pgid="$1"
    local label="$2"
    if ! [[ "$pgid" =~ ^[0-9]+$ ]] || [ "$pgid" -le 1 ] \
        || ! orphaned_dev_tool_group_is_candidate "$pgid"; then
        echo -e "${RED}Refusing stale or unprotected process group: ${pgid}.${NC}" >&2
        return 1
    fi

    if [ "${SHIPGLOWS_EMERGENCY_RESCUE_DRY_RUN:-0}" = "1" ]; then
        echo "kill -TERM -$pgid"
        return 0
    fi

    echo -e "${YELLOW}Stopping orphaned developer tool group:${NC} $label"
    kill -TERM "-$pgid" 2>/dev/null || true
    sleep 1
    if process_group_has_members "$pgid"; then
        if ui_confirm "Process group $pgid is still running. Force kill it?"; then
            kill -KILL "-$pgid" 2>/dev/null || true
        fi
    fi
}

emergency_process_rescue_menu() {
    local groups
    groups=$(orphaned_dev_tool_groups)
    ui_screen_header "Emergency Process Rescue" danger
    if [ -z "$groups" ]; then
        echo -e "${GREEN}No verified orphaned developer tool groups detected.${NC}"
        echo -e "${BLUE}Codex, SSH, tmux, shells and application services remain protected.${NC}"
        return 0
    fi

    show_orphaned_dev_tool_groups
    echo ""
    echo -e "${YELLOW}Only detached, heavy, known developer CLI groups are eligible. Arguments are hidden.${NC}"
    echo -e "${BLUE}Codex, SSH, tmux, shells and application services are protected.${NC}"
    echo ""

    local options=() labels=()
    local pgid count rss etime providers pids label selected
    while IFS='|' read -r pgid count rss etime providers pids; do
        label="PGID $pgid Â· $providers Â· $(mcp_format_rss "$rss") Â· $(mcp_format_elapsed "$etime")"
        options+=("$label")
        labels+=("$pgid|$label")
    done <<< "$groups"
    options+=("Back")

    selected=$(printf '%s\n' "${options[@]}" | ui_choose "Stop which orphaned tool group?") || return 0
    ui_is_back_selection "$selected" && return 0
    local row
    for row in "${labels[@]}"; do
        pgid="${row%%|*}"
        label="${row#*|}"
        if [ "$selected" = "$label" ]; then
            if ui_confirm "Stop $label ?"; then
                stop_orphaned_dev_tool_group "$pgid" "$label"
            else
                echo -e "${BLUE}Cancelled - no process stopped.${NC}"
            fi
            return 0
        fi
    done
}

show_mcp_process_groups() {
    local groups
    groups=$(mcp_process_groups)
    if [ -z "$groups" ]; then
        echo -e "${GREEN}No local MCP server process groups detected.${NC}"
        return 0
    fi

    echo -e "${BLUE}━━━ Local MCP Process Groups ━━━${NC}"
    printf "  ${CYAN}%-8s %-5s %-8s %-8s %-18s %-14s %-s${NC}\n" "PGID" "PROCS" "RSS" "UPTIME" "PROVIDER" "CODEX_PARENT" "PIDS"
    while IFS='|' read -r pgid count rss etime providers ancestors pids tty cmd; do
        printf "  ${YELLOW}%-8s %-5s %-8s %-8s %-18s %-14s${NC} %-s\n" \
            "$pgid" "$count" "$(mcp_format_rss "$rss")" "$(mcp_format_elapsed "$etime")" "$providers" "$ancestors" "$pids"
    done <<< "$groups"
}

stop_mcp_process_group() {
    local pgid="$1"
    local label="$2"

    if ! [[ "$pgid" =~ ^[0-9]+$ ]]; then
        echo -e "${RED}❌ Invalid process group:${NC} $pgid"
        return 1
    fi

    if pgid_contains_codex "$pgid"; then
        echo -e "${RED}❌ Refusing to stop PGID $pgid because it contains a Codex process.${NC}"
        return 1
    fi

    echo -e "${YELLOW}Stopping MCP process group:${NC} $label"
    if [ "${SHIPGLOWS_MCP_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo "kill -TERM -$pgid"
        return 0
    fi

    kill -TERM "-$pgid" 2>/dev/null || true
    sleep 1
    if ps -o pid= -g "$pgid" 2>/dev/null | grep -q '[0-9]'; then
        if ui_confirm "Process group $pgid is still running. Force kill it?"; then
            kill -KILL "-$pgid" 2>/dev/null || true
        fi
    fi
}

mcp_cleanup_menu() {
    local groups
    groups=$(mcp_process_groups)
    if [ -z "$groups" ]; then
        ui_screen_header "MCP Process Cleanup"
        echo -e "${GREEN}✅ No local MCP server process groups detected.${NC}"
        return 0
    fi

    ui_screen_header "MCP Process Cleanup"
    show_mcp_process_groups
    echo ""
    echo -e "${YELLOW}This only targets local MCP server groups. It does not kill Codex conversations.${NC}"
    echo ""

    local options=()
    local labels=()
    local row pgid count rss etime providers ancestors pids tty cmd label
    while IFS='|' read -r pgid count rss etime providers ancestors pids tty cmd; do
        label="PGID $pgid · $providers · $(mcp_format_rss "$rss") · $(mcp_format_elapsed "$etime") · Codex parent: $ancestors"
        options+=("$label")
        labels+=("$pgid|$label")
    done <<< "$groups"
    options+=("Back")

    local selected
    selected=$(printf '%s\n' "${options[@]}" | ui_choose "Stop which MCP group?") || {
        ui_return_back
        return 0
    }
    if ui_is_back_selection "$selected"; then
        ui_return_back
        return 0
    fi

    for row in "${labels[@]}"; do
        pgid="${row%%|*}"
        label="${row#*|}"
        if [ "$selected" = "$label" ]; then
            if ui_confirm "Stop $label ?"; then
                stop_mcp_process_group "$pgid" "$label"
            else
                echo -e "${BLUE}Cancelled - no process stopped.${NC}"
            fi
            return 0
        fi
    done
}

clean_all_safe_targets() {
    local groups pm2_pid target_count=0
    groups=$(mcp_process_groups)
    pm2_pid=$(pm2_daemon_pid)

    ui_screen_header "Clean All Safe Targets"
    echo -e "${YELLOW}Scope:${NC} local MCP server groups, empty PM2 daemon, and Caddy when no PM2 app is online."
    echo -e "${YELLOW}Protected:${NC} Codex conversations, terminals, ssh, tmux, and root/system services other than Caddy."
    echo ""

    if [ -n "$groups" ]; then
        show_mcp_process_groups
        while IFS='|' read -r pgid count rss etime providers ancestors pids tty cmd; do
            [ -n "$pgid" ] || continue
            if pgid_contains_codex "$pgid"; then
                continue
            fi
            target_count=$((target_count + 1))
        done <<< "$groups"
    else
        echo -e "${GREEN}No local MCP server process groups detected.${NC}"
    fi

    if [ -n "$pm2_pid" ] && ! pm2_has_running_apps; then
        echo -e "${YELLOW}Empty PM2 daemon:${NC} PID $pm2_pid"
        target_count=$((target_count + 1))
    elif [ -n "$pm2_pid" ]; then
        echo -e "${YELLOW}PM2 daemon has registered apps; skipping PM2.${NC}"
    fi

    if user_caddy_is_running && ! pm2_has_running_apps; then
        echo -e "${YELLOW}User Caddy:${NC} PID $(user_caddy_pid)"
        target_count=$((target_count + 1))
    fi

    if caddy_service_active && ! pm2_has_running_apps; then
        echo -e "${YELLOW}Legacy system Caddy:${NC} active, no PM2 apps online"
        target_count=$((target_count + 1))
    fi

    if [ "$target_count" -eq 0 ]; then
        echo -e "${GREEN}No safe cleanup targets found.${NC}"
        return 0
    fi

    echo ""
    if ! ui_confirm "Clean all $target_count safe target(s) now?"; then
        echo -e "${BLUE}Cancelled - no process stopped.${NC}"
        return 0
    fi

    if [ -n "$groups" ]; then
        while IFS='|' read -r pgid count rss etime providers ancestors pids tty cmd; do
            [ -n "$pgid" ] || continue
            if pgid_contains_codex "$pgid"; then
                echo -e "${YELLOW}Skipping PGID $pgid because it contains a Codex process.${NC}"
                continue
            fi
            stop_mcp_process_group "$pgid" "PGID $pgid · $providers · $(mcp_format_rss "$rss") · $(mcp_format_elapsed "$etime")"
        done <<< "$groups"
    fi

    if [ -n "$pm2_pid" ] && ! pm2_has_running_apps; then
        if [ "${SHIPGLOWS_MCP_CLEANUP_DRY_RUN:-0}" = "1" ]; then
            echo "pm2 kill"
        else
            pm2 kill >/dev/null 2>&1 || true
            invalidate_after_pm2_mutation
            echo -e "${GREEN}Stopped empty PM2 daemon.${NC}"
        fi
    fi

    if ! pm2_has_running_apps; then
        stop_user_caddy || true
        stop_caddy_if_no_pm2_apps || true
    fi
}

