# ============================================================================
# HEALTH MONITORING FUNCTIONS
# ============================================================================

# -----------------------------------------------------------------------------
# get_pm2_health_data - Get restart count and uptime for all PM2 apps
#
# Description:
#   Fetches extended PM2 data including restart_time and pm_uptime fields
#   that are not included in the standard cached data. This is a separate
#   call from get_pm2_data_cached() because it needs additional fields.
#
# Returns:
#   0 - Success
#   1 - PM2 not available
#
# Outputs:
#   Lines of: name|status|restarts|uptime_ms|error_log_path
# -----------------------------------------------------------------------------
get_pm2_health_data() {
    if ! command -v pm2 >/dev/null 2>&1; then
        return 1
    fi

    # Fast path: read dump.pm2 (~1ms file read, no subprocess).
    # Falls back to pm2 jlist if dump is missing or corrupt.
    local pm2_home="${PM2_HOME:-$HOME/.pm2}"
    local dump_file="$pm2_home/dump.pm2"
    if [ -f "$dump_file" ] && command -v python3 >/dev/null 2>&1; then
        python3 -c "
import json, sys, os
pm2_home = os.environ.get('PM2_HOME', os.path.expanduser('~/.pm2'))
try:
    with open(os.path.join(pm2_home, 'dump.pm2')) as f:
        data = json.load(f)
    procs = data if isinstance(data, list) else data.get('processes', [])
    for p in procs:
        env = p.get('pm2_env', {})
        name = p.get('name', env.get('name', ''))
        status = env.get('status', 'unknown')
        restarts = env.get('restart_time', 0)
        uptime = env.get('pm_uptime', 0)
        err_log = env.get('pm_err_log_path', '')
        print(f'{name}|{status}|{restarts}|{uptime}|{err_log}')
except:
    pass
" 2>/dev/null && return 0
    fi

    # Fallback: pm2 jlist subprocess
    if [ "$SHIPGLOWS_PREFER_JQ" = "true" ] && command -v jq >/dev/null 2>&1; then
        pm2 jlist 2>/dev/null | jq -r '.[] | "\(.name)|\(.pm2_env.status // "unknown")|\(.pm2_env.restart_time // 0)|\(.pm2_env.pm_uptime // 0)|\(.pm2_env.pm_err_log_path // "")"' 2>/dev/null
    elif command -v python3 >/dev/null 2>&1; then
        pm2 jlist 2>/dev/null | python3 -c "
import sys, json
try:
    apps = json.load(sys.stdin)
    for app in apps:
        name = app.get('name', '')
        env = app.get('pm2_env', {})
        status = env.get('status', 'unknown')
        restarts = env.get('restart_time', 0)
        uptime = env.get('pm_uptime', 0)
        err_log = env.get('pm_err_log_path', '')
        print(f'{name}|{status}|{restarts}|{uptime}|{err_log}')
except Exception:
    pass
" 2>/dev/null
    else
        return 1
    fi
}

# -----------------------------------------------------------------------------
# detect_crash_loop - Check if a specific app is in a crash loop
#
# Arguments:
#   $1 - App name
#   $2 - Restart count
#   $3 - Uptime in milliseconds
#   $4 - Status
#
# Returns:
#   0 - App is in a crash loop
#   1 - App is healthy
#
# Outputs:
#   "crash_loop" | "unstable" | "healthy"
# -----------------------------------------------------------------------------
detect_crash_loop() {
    local name=$1
    local restarts=$2
    local uptime_ms=$3
    local status=$4

    local threshold=${SHIPGLOWS_CRASH_LOOP_THRESHOLD:-10}
    local unstable_secs=${SHIPGLOWS_UNSTABLE_UPTIME_SECS:-30}
    local unstable_ms=$((unstable_secs * 1000))

    # Errored with high restarts = crash loop
    if [ "$status" = "errored" ] && [ "$restarts" -gt "$threshold" ]; then
        echo "crash_loop"
        return 0
    fi

    # Online but high restarts + low uptime = crash loop (just restarted again)
    if [ "$restarts" -gt "$threshold" ] && [ "$uptime_ms" -lt "$unstable_ms" ]; then
        echo "crash_loop"
        return 0
    fi

    # Online but high restarts (recovered but was looping)
    if [ "$restarts" -gt "$threshold" ]; then
        echo "unstable"
        return 0
    fi

    echo "healthy"
    return 1
}

# -----------------------------------------------------------------------------
# diagnose_app_errors - Analyze error logs for known patterns
#
# Description:
#   Reads the last 50 lines of an app's PM2 error log and matches
#   against known error patterns from config.
#
# Arguments:
#   $1 - Path to PM2 error log
#
# Returns:
#   0 - Known error found
#   1 - No known error matched
#
# Outputs:
#   "label|hint" for the first matching pattern
# -----------------------------------------------------------------------------
diagnose_app_errors() {
    local err_log=$1

    if [ ! -f "$err_log" ] || [ ! -s "$err_log" ]; then
        return 1
    fi

    local recent_errors
    recent_errors=$(tail -50 "$err_log" 2>/dev/null)

    for pattern_entry in "${SHIPGLOWS_KNOWN_ERROR_PATTERNS[@]}"; do
        local pattern label hint
        pattern=$(echo "$pattern_entry" | cut -d'|' -f1)
        label=$(echo "$pattern_entry" | cut -d'|' -f2)
        hint=$(echo "$pattern_entry" | cut -d'|' -f3)

        if echo "$recent_errors" | grep -qiE "$pattern"; then
            echo "${label}|${hint}"
            return 0
        fi
    done

    return 1
}

# -----------------------------------------------------------------------------
# health_check_all - Run health checks on all PM2 apps
#
# Description:
#   Scans all PM2 apps for crash loops and known error patterns.
#   Outputs a formatted health report. Used by dashboard and
#   standalone health check command.
#
# Arguments:
#   $1 - "quiet" for machine-readable, "verbose" for full report (default)
#
# Returns:
#   0 - All apps healthy
#   1 - One or more apps unhealthy
#
# Outputs:
#   Formatted health report
# -----------------------------------------------------------------------------
health_check_all() {
    local mode=${1:-verbose}
    local health_data
    health_data=$(get_pm2_health_data)

    if [ -z "$health_data" ]; then
        if [ "$mode" = "verbose" ]; then
            echo -e "${YELLOW}⚠️  No PM2 apps found or PM2 unavailable${NC}"
        fi
        return 0
    fi

    local unhealthy_count=0
    local crash_loop_count=0
    local total_count=0
    local alerts=""

    while IFS='|' read -r name status restarts uptime_ms err_log; do
        [ -z "$name" ] && continue
        ((total_count++))

        # Skip stopped apps (they're intentionally stopped)
        { [ "$status" = "stopped" ] || [ "$status" = "uninitialized" ]; } && continue

        local health
        health=$(detect_crash_loop "$name" "$restarts" "$uptime_ms" "$status")

        if [ "$health" = "crash_loop" ]; then
            ((crash_loop_count++))
            ((unhealthy_count++))

            local diagnosis=""
            if [ -n "$err_log" ]; then
                diagnosis=$(diagnose_app_errors "$err_log")
            fi

            local diag_label diag_hint
            if [ -n "$diagnosis" ]; then
                diag_label=$(echo "$diagnosis" | cut -d'|' -f1)
                diag_hint=$(echo "$diagnosis" | cut -d'|' -f2)
            fi

            if [ "$mode" = "verbose" ]; then
                alerts+="  🔴 ${RED}${name}${NC} — crash loop (${restarts} restarts)\n"
                if [ -n "$diag_label" ]; then
                    alerts+="     ${YELLOW}Cause:${NC} ${diag_label}\n"
                    alerts+="     ${CYAN}Fix:${NC}   ${diag_hint}\n"
                else
                    alerts+="     ${YELLOW}Cause:${NC} Unknown — check: ${CYAN}pm2 logs ${name} --lines 30${NC}\n"
                fi
                alerts+="\n"
            else
                echo "CRASH_LOOP|${name}|${restarts}|${diag_label:-unknown}"
            fi

            log WARNING "Crash loop detected: $name ($restarts restarts) — ${diag_label:-unknown cause}"

        elif [ "$health" = "unstable" ]; then
            ((unhealthy_count++))

            if [ "$mode" = "verbose" ]; then
                alerts+="  🟠 ${YELLOW}${name}${NC} — unstable (${restarts} restarts, now running)\n"
            else
                echo "UNSTABLE|${name}|${restarts}"
            fi

            log WARNING "Unstable app: $name ($restarts restarts, currently online)"
        fi

    done <<< "$health_data"

    if [ "$mode" = "verbose" ]; then
        if [ "$unhealthy_count" -gt 0 ]; then
            echo -e "${RED}⚠️  Health Issues Detected ($unhealthy_count/$total_count apps):${NC}"
            echo ""
            echo -e "$alerts"
        else
            echo -e "${GREEN}✅ All $total_count app(s) healthy${NC}"
        fi
    fi

    [ "$unhealthy_count" -eq 0 ]
}

# -----------------------------------------------------------------------------
# auto_fix_known_issues - Attempt automatic fixes for common crash causes
#
# Description:
#   For each app in crash loop, checks for known fixable issues:
#   - Stale .next/dev/lock files (Next.js)
#   - Empty content files in Astro collections
#   Prompts before applying fixes.
#
# Arguments:
#   None (scans all PM2 apps)
#
# Returns:
#   0 - Fixes applied or nothing to fix
#   1 - Errors during fix
# -----------------------------------------------------------------------------
auto_fix_known_issues() {
    local health_data
    health_data=$(get_pm2_health_data)
    local fixed=0

    while IFS='|' read -r name status restarts uptime_ms err_log; do
        [ -z "$name" ] && continue

        local health
        health=$(detect_crash_loop "$name" "$restarts" "$uptime_ms" "$status")
        [ "$health" = "healthy" ] && continue

        local cwd=""
        pm2_app_data_load cwd "$name" "cwd" || cwd=""
        [ -z "$cwd" ] && continue

        # --- Fix 1: Stale Next.js lock file ---
        if [ -f "${cwd}/.next/dev/lock" ]; then
            echo -e "  ${YELLOW}🔧 ${name}:${NC} Stale .next/dev/lock found"
            echo -e "     Removing lock file and restarting..."
            pm2 stop "$name" 2>/dev/null || true
            rm -f "${cwd}/.next/dev/lock"
            pm2 start "$name" 2>/dev/null
            pm2 save 2>/dev/null
            invalidate_after_pm2_mutation
            ((fixed++))
            log INFO "Auto-fix: removed stale .next/dev/lock for $name"
            echo -e "     ${GREEN}✅ Fixed${NC}"
            echo ""
        fi

        # --- Fix 2: Check for empty .md files in Astro content dirs ---
        if [ -d "${cwd}/src/data" ] || [ -d "${cwd}/src/content" ]; then
            local content_dir
            for content_dir in "${cwd}/src/data" "${cwd}/src/content"; do
                [ ! -d "$content_dir" ] && continue
                local empty_files
                empty_files=$(find "$content_dir" -name "*.md" -empty ! -name "_*" 2>/dev/null)
                if [ -n "$empty_files" ]; then
                    echo -e "  ${YELLOW}🔧 ${name}:${NC} Empty .md file(s) in content collection"
                    while IFS= read -r empty_file; do
                        local dir_name base_name new_name
                        dir_name=$(dirname "$empty_file")
                        base_name=$(basename "$empty_file")
                        new_name="${dir_name}/_${base_name}"
                        mv "$empty_file" "$new_name"
                        echo -e "     Renamed: ${base_name} → _${base_name}"
                        log INFO "Auto-fix: renamed empty content file $empty_file → $new_name for $name"
                    done <<< "$empty_files"
                    pm2 restart "$name" 2>/dev/null
                    pm2 save 2>/dev/null
                    invalidate_after_pm2_mutation
                    ((fixed++))
                    echo -e "     ${GREEN}✅ Fixed — restarted $name${NC}"
                    echo ""
                fi
            done
        fi

    done <<< "$health_data"

    if [ "$fixed" -eq 0 ]; then
        echo -e "${YELLOW}No PM2 app auto-fixable issues found.${NC}"
        echo -e "Run ${CYAN}pm2 logs <app> --lines 30${NC} if you expected a PM2 app to be running."
    else
        echo -e "${GREEN}✅ Applied $fixed fix(es). Waiting for apps to stabilize...${NC}"
        sleep 3
        invalidate_pm2_cache
    fi
}

# ============================================================================
# BATCH OPERATIONS
# ============================================================================

# -----------------------------------------------------------------------------
# batch_stop_all - Stop all PM2-managed environments
#
# Description:
#   Iterates all environments and stops each using env_stop().
#
# Returns:
#   0 - Completed (even if some environments failed)
# -----------------------------------------------------------------------------
batch_stop_all() {
    local all_envs=""
    stop_targets_load all_envs || all_envs=""

    if [ -z "$all_envs" ]; then
        echo -e "${YELLOW}No environments or PM2 apps found${NC}"
        return 0
    fi

    local total=$(echo "$all_envs" | wc -l)
    log INFO "Batch stop initiated for $total environment(s)"
    echo -e "${BLUE}Stopping $total environment(s)...${NC}"
    echo ""

    local count=0
    local failed=0
    while IFS= read -r name; do
        ((count++))
        echo -e "${BLUE}[$count/$total] Stopping $name...${NC}"
        if pm2_stop_app_by_name "$name" >/dev/null 2>&1; then
            echo -e "  ${GREEN}✅ $name stopped${NC}"
        else
            echo -e "  ${RED}❌ $name failed to stop${NC}"
            log ERROR "Batch stop failed for $name"
            ((failed++))
        fi
    done <<< "$all_envs"

    pm2 save --force >/dev/null 2>&1
    invalidate_after_pm2_mutation
    sync_caddy_after_pm2_change
    echo ""
    echo -e "${GREEN}Summary: $((count - failed))/$total stopped successfully${NC}"
    log INFO "Batch stop complete: $((count - failed))/$total succeeded, $failed failed"
    if [ $failed -gt 0 ]; then
        echo -e "${RED}$failed environment(s) failed to stop${NC}"
    fi
    return 0
}

# -----------------------------------------------------------------------------
# batch_start_all - Start all PM2-managed environments
#
# Description:
#   Iterates all environments and starts each using env_start().
#   Continues on individual failures.
#
# Returns:
#   0 - Completed (even if some environments failed)
# -----------------------------------------------------------------------------
batch_start_all() {
    local all_envs=""
    environment_names_load all_envs || all_envs=""

    if [ -z "$all_envs" ]; then
        echo -e "${YELLOW}No environments found${NC}"
        return 0
    fi

    local total=$(echo "$all_envs" | wc -l)
    log INFO "Batch start initiated for $total environment(s)"
    echo -e "${BLUE}Starting $total environment(s)...${NC}"
    echo ""

    local count=0
    local failed=0
    while IFS= read -r name; do
        ((count++))
        echo -e "${BLUE}[$count/$total] Starting $name...${NC}"
        if env_start "$name" >/dev/null 2>&1; then
            local port=""
            pm2_app_data_load port "$name" "port" || port=""
            if [ -n "$port" ]; then
                echo -e "  ${GREEN}✅ $name${NC} ${CYAN}→ :$port${NC}"
            else
                echo -e "  ${GREEN}✅ $name${NC} ${CYAN}→ tunnel (expo logs)${NC}"
            fi
        else
            echo -e "  ${RED}❌ $name failed to start${NC}"
            log ERROR "Batch start failed for $name"
            ((failed++))
        fi
    done <<< "$all_envs"

    invalidate_pm2_cache
    echo ""
    echo -e "${GREEN}Summary: $((count - failed))/$total started successfully${NC}"
    log INFO "Batch start complete: $((count - failed))/$total succeeded, $failed failed"
    if [ $failed -gt 0 ]; then
        echo -e "${RED}$failed environment(s) failed to start${NC}"
    fi
    return 0
}

# -----------------------------------------------------------------------------
# batch_restart_all - Restart all PM2-managed environments
#
# Description:
#   Iterates all environments and restarts each using env_restart().
#
# Returns:
#   0 - Completed (even if some environments failed)
# -----------------------------------------------------------------------------
batch_restart_all() {
    local all_envs=""
    environment_names_load all_envs || all_envs=""

    if [ -z "$all_envs" ]; then
        echo -e "${YELLOW}No environments found${NC}"
        return 0
    fi

    local total=$(echo "$all_envs" | wc -l)
    log INFO "Batch restart initiated for $total environment(s)"
    echo -e "${BLUE}Restarting $total environment(s)...${NC}"
    echo ""

    local count=0
    local failed=0
    while IFS= read -r name; do
        ((count++))
        echo -e "${BLUE}[$count/$total] Restarting $name...${NC}"
        if env_restart "$name" >/dev/null 2>&1; then
            local port=""
            pm2_app_data_load port "$name" "port" || port=""
            if [ -n "$port" ]; then
                echo -e "  ${GREEN}✅ $name${NC} ${CYAN}→ :$port${NC}"
            else
                echo -e "  ${GREEN}✅ $name${NC} ${CYAN}→ tunnel (expo logs)${NC}"
            fi
        else
            echo -e "  ${RED}❌ $name failed to restart${NC}"
            log ERROR "Batch restart failed for $name"
            ((failed++))
        fi
    done <<< "$all_envs"

    invalidate_pm2_cache
    echo ""
    echo -e "${GREEN}Summary: $((count - failed))/$total restarted successfully${NC}"
    log INFO "Batch restart complete: $((count - failed))/$total succeeded, $failed failed"
    if [ $failed -gt 0 ]; then
        echo -e "${RED}$failed environment(s) failed to restart${NC}"
    fi
    return 0
}

# -----------------------------------------------------------------------------
# show_dashboard - Display comprehensive dashboard with all environments
#
# Description:
#   Shows a unified view combining environment list, ports, status, and URLs.
#   Replaces separate "List environments" and "Show URLs" commands for better UX.
#   Displays local URLs (localhost) and web URLs (DuckDNS) in one view.
#
# Arguments:
#   None
#
# Returns:
#   0 - Success
#   1 - No environments found
#
# Outputs:
#   Formatted dashboard to stdout with environment status, ports, and URLs
#
# Example:
#   show_dashboard
# -----------------------------------------------------------------------------
show_dashboard() {
    ui_screen_header "Environment Dashboard"

    # Read the lazy persistent snapshot. A valid empty registry is distinct
    # from a failed refresh and must not cause repeated discovery.
    local reg_data=""
    environment_index_load reg_data || reg_data=""

    if [ -z "$reg_data" ]; then
        echo -e "${YELLOW}⚠️  No environments found${NC}"
        echo ""
        echo -e "${BLUE}💡 Tip: Use 'Start/Deploy' to create a new environment${NC}"
        return 1
    fi

    # Pre-fetch health data from dump file (1ms file read)
    local health_data=""
    if [ "${SHIPGLOWS_HEALTH_CHECK_ENABLED:-true}" = "true" ]; then
        health_data=$(get_pm2_health_data 2>/dev/null)
    fi

    # Display environments with status
    echo -e "  🟢 online  🟡 stopped  🔴 error  ⚪ not initialized"
    echo ""

    local total_envs=$(echo "$reg_data" | grep -c .)
    echo -e "  ${GREEN}📊 $total_envs Environments :${NC}"
    echo ""

    local count=0
    local env_num=0
    local num_width=${#total_envs}
    local env_names=()
    local unhealthy_names=""
    local idle_names=""
    local online_names=()
    while IFS='|' read -r name status port path launch_path; do
        [ -z "$name" ] && continue
        ((count++))
        env_names+=("$name")
        if [ "$status" = "online" ] || [ "$status" = "waiting" ]; then
            online_names+=("$name")
        fi

        # Status indicator
        local status_icon=$(get_status_icon "$status")

        # Check for crash loop via pre-fetched health data
        local restart_tag=""
        if [ -n "$health_data" ]; then
            local app_health_line
            app_health_line=$(echo "$health_data" | grep "^${name}|")
            if [ -n "$app_health_line" ]; then
                local h_restarts h_uptime h_status
                h_restarts=$(echo "$app_health_line" | cut -d'|' -f3)
                h_uptime=$(echo "$app_health_line" | cut -d'|' -f4)
                h_status=$(echo "$app_health_line" | cut -d'|' -f2)
                local health_state
                health_state=$(detect_crash_loop "$name" "$h_restarts" "$h_uptime" "$h_status")
                if [ "$health_state" = "crash_loop" ]; then
                    restart_tag=" ${RED}⚠ CRASH LOOP (${h_restarts}x)${NC}"
                    unhealthy_names+="$name "
                elif [ "$health_state" = "unstable" ]; then
                    restart_tag=" ${YELLOW}⚠ ${h_restarts} restarts${NC}"
                    unhealthy_names+="$name "
                fi
            fi
        fi

        # Compute uptime from pm_uptime (epoch ms when app started)
        local uptime_tag=""
        local uptime_human=""
        local idle_flag=false
        if [ -n "$health_data" ] && [ -n "$app_health_line" ]; then
            local pm_uptime_ms
            pm_uptime_ms=$(echo "$app_health_line" | cut -d'|' -f4)
            if [ -n "$pm_uptime_ms" ] && [ "$pm_uptime_ms" != "0" ] && [ "$status" = "online" ]; then
                local now_ms=$(( $(date +%s) * 1000 ))
                local running_ms=$(( now_ms - pm_uptime_ms ))
                local running_secs=$(( running_ms / 1000 ))
                if [ "$running_secs" -ge 86400 ]; then
                    local days=$(( running_secs / 86400 ))
                    local hours=$(( (running_secs % 86400) / 3600 ))
                    uptime_human="${days}d${hours}h"
                elif [ "$running_secs" -ge 3600 ]; then
                    local hours=$(( running_secs / 3600 ))
                    local mins=$(( (running_secs % 3600) / 60 ))
                    uptime_human="${hours}h${mins}m"
                elif [ "$running_secs" -ge 60 ]; then
                    uptime_human="$(( running_secs / 60 ))m"
                else
                    uptime_human="${running_secs}s"
                fi
                # Flag as idle if running longer than threshold
                local idle_hours="${SHIPGLOWS_PROCESS_LONG_RUNNING_HOURS:-24}"
                local idle_secs=$(( idle_hours * 3600 ))
                if [ "$running_secs" -ge "$idle_secs" ]; then
                    idle_flag=true
                fi
            fi
        fi

        ((env_num++))
        # Display environment info
        local pad=$((num_width - ${#env_num}))
        local bracket="[${env_num}]$(printf "%${pad}s" "")"
        printf "  ${CYAN}${bracket}${NC} %s %-19s" "$status_icon" "$name"

        if [ -n "$port" ]; then
            printf " ${BLUE}Port: %-6s${NC}" "$port"
            printf " ${CYAN}localhost${NC}"
        else
            printf " ${YELLOW}No port${NC}"
        fi

        # Append uptime
        if [ -n "$uptime_human" ]; then
            if [ "$idle_flag" = true ]; then
                printf "  ${YELLOW}⏱ %s${NC}" "$uptime_human"
            else
                printf "  ${GREEN}⏱ %s${NC}" "$uptime_human"
            fi
        fi

        # Append crash loop tag
        if [ -n "$restart_tag" ]; then
            printf "%b" "$restart_tag"
        fi

        echo ""

        if [ "$idle_flag" = true ]; then
            idle_names+="$name "
        fi
    done <<< "$reg_data"


    # Action bar — single input parse
    echo ""
    echo -e "  ${GREEN}⚙️ Actions :${NC}"
    echo ""
    echo -e "  [${YELLOW}n${NC}] stop env ${YELLOW}#n${NC}  |  [${YELLOW}s${NC}]top all  |  stop all [${CYAN}e${NC}]xcept ${YELLOW}#n${NC}"
    echo -e "  stop [${CYAN}o${NC}]nly ${YELLOW}#n${NC}  |  s[${YELLOW}k${NC}]ip  |  [${YELLOW}x${NC}] back${NC}"

    local action
    read -n1 action
    echo ""

    case "$action" in
        [1-9])
            local idx=$((action - 1))
            if [ "$idx" -ge 0 ] && [ "$idx" -lt "${#env_names[@]}" ]; then
                local target="${env_names[$idx]}"
                if ui_confirm "Stop $target?"; then
                    echo -e "${YELLOW}🛑 Stopping $target...${NC}"
                    env_stop "$target"
                    echo -e "${GREEN}✅ $target stopped${NC}"
                    log INFO "Dashboard: stopped $target"
                fi
            else
                echo -e "${YELLOW}No env #$action${NC}"
            fi
            ;;
        s|S)
            if [ "${#online_names[@]}" -eq 0 ]; then
                echo -e "${YELLOW}Nothing running to stop${NC}"
            elif ui_confirm "Stop all running apps?"; then
                for n in "${online_names[@]}"; do
                    echo -ne "  ${YELLOW}🛑 Stopping $n...${NC}\r"
                    env_stop "$n" >/dev/null 2>&1
                done
                echo ""
                echo -e "${GREEN}✅ All running apps stopped${NC}"
                log INFO "Dashboard: stopped all running apps"
            fi
            ;;
        e|E|o|O)
            echo -n "  ${YELLOW}#? ${NC}"
            local num
            read num
            if [ -z "$num" ]; then
                echo -e "${YELLOW}Cancelled${NC}"
            else
                local idx=$((num - 1))
                if [ "$idx" -ge 0 ] && [ "$idx" -lt "${#env_names[@]}" ]; then
                    local target="${env_names[$idx]}"
                    if [ "$action" = "e" ] || [ "$action" = "E" ]; then
                        if ui_confirm "Stop all EXCEPT $target?"; then
                            for n in "${online_names[@]}"; do
                                if [ "$n" != "$target" ]; then
                                    echo -ne "  ${YELLOW}🛑 Stopping $n...${NC}\r"
                                    env_stop "$n" >/dev/null 2>&1
                                fi
                            done
                            echo ""
                            echo -e "${GREEN}✅ Stopped all except $target${NC}"
                            log INFO "Dashboard: stopped all except $target"
                        fi
                    else
                        if ui_confirm "Stop $target?"; then
                            echo -e "${YELLOW}🛑 Stopping $target...${NC}"
                            env_stop "$target"
                            echo -e "${GREEN}✅ $target stopped${NC}"
                            log INFO "Dashboard: stopped $target"
                        fi
                    fi
                else
                    echo -e "${YELLOW}No env #$num${NC}"
                fi
            fi
            ;;
        k|K)
            echo -e "${BLUE}Skipped${NC}"
            ;;
        x|X)
            echo -e "${BLUE}Back${NC}"
            ;;
        *)
            echo -e "${YELLOW}Invalid choice${NC}"
            ;;
    esac

    # Drain any leftover input to prevent main menu key conflicts
    read -t 0.01 -n 10000 2>/dev/null || true

    # Health alert banner
    if [ -n "$unhealthy_names" ]; then
        echo ""
        echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo -e "${RED}⚠️  Unhealthy apps detected!${NC} Run ${CYAN}health check${NC} (${CYAN}h${NC}) for diagnostics & auto-fix."
        echo -e "${RED}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    fi

    # Check for web URLs (Caddyfile)
    if [ -f "/etc/caddy/Caddyfile" ]; then
        echo ""
        echo -e "${GREEN}🌐 Web URLs (HTTPS):${NC}"
        echo ""

        # Parse Caddyfile for domains
        local domains=$(grep -E "^[a-zA-Z0-9\-]+\.duckdns\.org" /etc/caddy/Caddyfile 2>/dev/null | sort -u)

        if [ -n "$domains" ]; then
            while IFS= read -r domain; do
                echo -e "  ${CYAN}https://$domain${NC}"
            done <<< "$domains"
        else
            echo -e "  ${YELLOW}No web URLs configured${NC}"
        fi
    fi

    echo ""
    return 0
}

# -----------------------------------------------------------------------------
# env_restart - Restart an environment
#
# Description:
#   Restarts a PM2 environment in one step (stop + start).
#   Faster than manual stop → start workflow.
#   Invalidates PM2 cache to ensure fresh data.
#
# Arguments:
#   $1 - Environment identifier (name or path)
#
# Returns:
#   0 - Successfully restarted
#   1 - Error occurred
#
# Outputs:
#   Status messages to stdout
#
# Side Effects:
#   - Restarts PM2 process
#   - Invalidates PM2 cache
#   - Saves PM2 state
#
# Example:
#   env_restart "my-app"
#   env_restart "/root/my-app"
# -----------------------------------------------------------------------------
env_restart() {
    local identifier=$1

    if [ -z "$identifier" ]; then
        error "Usage: env_restart <environment-name-or-path>"
        return 1
    fi

    # Resolve project directory
    local environment_root="" project_dir=""
    resolve_project_paths_into environment_root project_dir "$identifier" || {
        environment_root=""
        project_dir=""
    }
    if [ -z "$environment_root" ] || [ -z "$project_dir" ]; then
        error "Environment not found: $identifier"
        return 1
    fi

    local project_port="" auto_repair="true" runtime_settings_root="$project_dir"
    if [ "$environment_root" != "$project_dir" ] && [ ! -f "$project_dir/.shipglows.env" ] && [ -f "$environment_root/.shipglows.env" ]; then
        runtime_settings_root="$environment_root"
    fi
    project_runtime_settings_load "$runtime_settings_root" project_port auto_repair || return 1

    local env_name
    env_name=$(derive_pm2_app_name "$project_dir")

    local existing_pm2_name=""
    resolve_environment_pm2_name_into existing_pm2_name "$environment_root" "$project_dir" || existing_pm2_name="$env_name"
    if [ "$existing_pm2_name" != "$env_name" ]; then
        warning "Migration PM2 requise avant redémarrage: $existing_pm2_name -> $env_name"
        env_start "$environment_root"
        return $?
    fi

    echo -e "${BLUE}🔄 Restarting environment: $env_name${NC}"
    log INFO "Restarting environment: $env_name"

    # Check if environment exists in PM2
    local status=""
    pm2_status_load status "$env_name" || true

    if [ "$status" = "not_found" ]; then
        warning "Environment $env_name not running in PM2"
        echo -e "${YELLOW}Starting instead...${NC}"
        if env_start "$environment_root"; then
            return 0
        fi
        offer_codex_environment_repair "$project_dir" "$env_name" "l'environnement n'est pas enregistré dans PM2 ou son démarrage a échoué" || true
        return 1
    fi

    # Restart PM2 process (atomic operation)
    if pm2 restart "$env_name" >/dev/null 2>&1; then
        pm2 save >/dev/null 2>&1
        invalidate_after_pm2_mutation

        # pm2 restart only confirms that the process was submitted. Wait long
        # enough to catch a crash loop before advertising a localhost URL.
        local verify_seconds="${SHIPGLOWS_RESTART_VERIFY_SECS:-12}"
        if ! [[ "$verify_seconds" =~ ^[0-9]+$ ]] || [ "$verify_seconds" -lt 1 ]; then
            verify_seconds=12
        fi
        echo -e "${BLUE}⏳ Vérification du démarrage PM2 (${verify_seconds}s)...${NC}"
        sleep "$verify_seconds"
        invalidate_pm2_cache

        local restarted_status=""
        pm2_status_load restarted_status "$env_name" || true
        if [ "$restarted_status" != "online" ]; then
            echo -e "${YELLOW}⚠️  L'environnement $env_name n'a pas pu redémarrer proprement (PM2: ${restarted_status:-unknown})${NC}"
            echo -e "${YELLOW}  Causes possibles: dépendances manquantes, config cassée, port occupé${NC}"
            echo -e "${BLUE}📋 Logs récents:${NC}"
            pm2 logs "$env_name" --lines 20 --nostream 2>&1 | grep -v "^$" || true
            echo ""
            if [ "$auto_repair" = "false" ]; then
                warning "Réparation automatique désactivée par $project_dir/.shipglows.env"
                offer_codex_environment_repair "$project_dir" "$env_name" "un échec de démarrage a été détecté ; la réparation automatique est désactivée pour ce projet" || true
                return 1
            fi
            echo -e "${BLUE}🔧 Tentative de réparation automatique via env_start...${NC}"
            if env_start "$project_dir" >/dev/null 2>&1; then
                success "Environment $env_name réparé et démarré via env_start"
                local port=""
                pm2_port_load port "$env_name" || port=""
                if [ -n "$port" ]; then
                    echo -e "${GREEN}✅ URL: ${CYAN}http://localhost:$port${NC}"
                fi
                log INFO "Recovery via env_start succeeded: $env_name"
                offer_codex_environment_repair "$project_dir" "$env_name" "un échec de démarrage a été détecté puis récupéré automatiquement" || true
                return 0
            else
                error "La réparation automatique a échoué pour $env_name"
                echo -e "${YELLOW}  Consultez les logs: pm2 logs $env_name --lines 50${NC}"
                log ERROR "Recovery via env_start failed: $env_name"
                offer_codex_environment_repair "$project_dir" "$env_name" "la récupération automatique après un échec de démarrage a échoué" || true
                return 1
            fi
        fi

        local restarted_restarts=""
        restarted_restarts=$(pm2_app_restart_count "$env_name")
        if [ -n "$restarted_restarts" ] && [ "$restarted_restarts" -gt 0 ]; then
            echo -e "${YELLOW}⚠️  $env_name a redémarré $restarted_restarts fois après le restart demandé — l'app est en crash loop${NC}"
            echo -e "${BLUE}📋 Logs récents:${NC}"
            pm2 logs "$env_name" --lines 20 --nostream 2>&1 | grep -v "^$" || true
            echo ""
            if [ "$auto_repair" = "false" ]; then
                warning "Réparation automatique désactivée par $project_dir/.shipglows.env"
                offer_codex_environment_repair "$project_dir" "$env_name" "une crash loop PM2 a été détectée ; la réparation automatique est désactivée pour ce projet" || true
                return 1
            fi
            echo -e "${BLUE}🔧 Tentative de réparation automatique via env_start...${NC}"
            if env_start "$project_dir" >/dev/null 2>&1; then
                success "Environment $env_name réparé et démarré via env_start"
                local port=""
                pm2_port_load port "$env_name" || port=""
                if [ -n "$port" ]; then
                    echo -e "${GREEN}✅ URL: ${CYAN}http://localhost:$port${NC}"
                fi
                log INFO "Crash-loop recovery via env_start succeeded: $env_name"
                offer_codex_environment_repair "$project_dir" "$env_name" "une crash loop PM2 a été détectée puis récupérée automatiquement" || true
                return 0
            else
                error "La réparation automatique a échoué pour $env_name"
                echo -e "${YELLOW}  Consultez les logs: pm2 logs $env_name --lines 50${NC}"
                log ERROR "Crash-loop recovery via env_start failed: $env_name"
                offer_codex_environment_repair "$project_dir" "$env_name" "une crash loop PM2 persiste après la récupération automatique" || true
                return 1
            fi
        fi

        local port=""
        pm2_port_load port "$env_name" || port=""
        success "Environment $env_name restarted successfully"

        if [ -n "$port" ]; then
            echo -e "${GREEN}✅ URL: ${CYAN}http://localhost:$port${NC}"
        fi

        log INFO "Successfully restarted: $env_name"
        return 0
    else
        error "Failed to restart $env_name"
        log ERROR "Failed to restart: $env_name"
        return 1
    fi
}

# -----------------------------------------------------------------------------
# view_environment_logs - Display PM2 logs for an environment
#
# Description:
#   Shows the last 50 lines of PM2 logs for debugging and monitoring.
#   Useful for troubleshooting errors and checking application output.
#
# Arguments:
#   $1 - Environment identifier (name or path)
#   $2 - Number of lines to show (optional, default: 50)
#
# Returns:
#   0 - Successfully displayed logs
#   1 - Error occurred
#
# Outputs:
#   PM2 logs to stdout
#
# Example:
#   view_environment_logs "my-app"
#   view_environment_logs "my-app" 100
# -----------------------------------------------------------------------------
view_environment_logs() {
    local identifier=$1
    local lines=${2:-50}

    if [ -z "$identifier" ]; then
        error "Usage: view_environment_logs <environment-name-or-path> [lines]"
        return 1
    fi

    # Resolve project directory
    local environment_root="" project_dir=""
    resolve_project_paths_into environment_root project_dir "$identifier" || {
        environment_root=""
        project_dir=""
    }
    if [ -z "$environment_root" ] || [ -z "$project_dir" ]; then
        error "Environment not found: $identifier"
        return 1
    fi

    local env_name
    resolve_environment_pm2_name_into env_name "$environment_root" "$project_dir" || env_name=$(derive_pm2_app_name "$project_dir")

    # Check if environment exists in PM2
    local status=""
    pm2_status_load status "$env_name" || true

    if [ "$status" = "not_found" ]; then
        error "Environment $env_name not found in PM2"
        return 1
    fi

    ui_screen_header "Logs: $env_name (last $lines lines)"

    # Display logs
    pm2 logs "$env_name" --lines "$lines" --nostream

    echo ""
    echo -e "${BLUE}💡 Tip: Use Ctrl+C to stop, or 'pm2 logs $env_name' for live tail${NC}"
    echo ""

    return 0
}

