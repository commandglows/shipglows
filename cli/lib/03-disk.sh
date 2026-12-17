# DISK — DF CACHE
# ============================================================================
# Single df call cached 2s to eliminate redundant subprocesses (3-4 per menu render).

__DF_CACHE_TS=0
__DF_CACHE_TTL=2
__DF_SOURCE=
__DF_AVAIL_BYTES=
__DF_TOTAL_BYTES=
__DF_USED_BYTES=
__DF_USED_PCT=

_df_refresh_cache() {
    local now
    now=$(date +%s)
    if [ $((now - __DF_CACHE_TS)) -lt "$__DF_CACHE_TTL" ] && [ -n "$__DF_AVAIL_BYTES" ]; then
        return 0
    fi
    local line
    line=$(df -B1 --output=source,avail,size,used,pcent / 2>/dev/null | tail -n 1)
    read -r __DF_SOURCE __DF_AVAIL_BYTES __DF_TOTAL_BYTES __DF_USED_BYTES __DF_USED_PCT <<< "$line"
    __DF_USED_PCT=${__DF_USED_PCT%\%}
    __DF_CACHE_TS=$now
}

_bytes_to_human() {
    local bytes="$1"
    if [ "$bytes" -ge 1073741824 ]; then
        echo "$((bytes / 1073741824))G"
    elif [ "$bytes" -ge 1048576 ]; then
        echo "$((bytes / 1048576))M"
    elif [ "$bytes" -ge 1024 ]; then
        echo "$((bytes / 1024))K"
    else
        echo "${bytes}B"
    fi
}

# DISK CLEANUP UTILITIES
# ============================================================================

disk_free_bytes() {
    _df_refresh_cache
    echo "$__DF_AVAIL_BYTES"
}

disk_free_human() {
    _df_refresh_cache
    _bytes_to_human "$__DF_AVAIL_BYTES"
}

disk_total_human() {
    _df_refresh_cache
    _bytes_to_human "$__DF_TOTAL_BYTES"
}

disk_used_human() {
    _df_refresh_cache
    _bytes_to_human "$__DF_USED_BYTES"
}

disk_used_pct() {
    _df_refresh_cache
    echo "$__DF_USED_PCT"
}

disk_filesystem() {
    _df_refresh_cache
    echo "$__DF_SOURCE"
}

header_storage_human() {
    local value="$1"
    case "$value" in
        *[0-9]K) printf '%sKB' "${value%K}" ;;
        *[0-9]M) printf '%sMB' "${value%M}" ;;
        *[0-9]G) printf '%sGB' "${value%G}" ;;
        *[0-9]T) printf '%sTB' "${value%T}" ;;
        *) printf '%s' "$value" ;;
    esac
}

disk_warn_threshold_bytes() {
    local gb="${SHIPGLOWS_DISK_WARN_GB:-5}"
    if ! [[ "$gb" =~ ^[0-9]+$ ]]; then
        gb=5
    fi
    echo $((gb * 1024 * 1024 * 1024))
}

disk_gb_to_bytes() {
    local gb="$1"
    if ! [[ "$gb" =~ ^[0-9]+$ ]]; then
        gb=0
    fi
    echo $((gb * 1024 * 1024 * 1024))
}

disk_pressure_level() {
    local free_bytes="${1:-}"
    local used_pct="${2:-}"

    if [ -z "$free_bytes" ]; then
        free_bytes=$(disk_free_bytes)
    fi
    if [ -z "$used_pct" ]; then
        used_pct=$(disk_used_pct)
    fi

    local critical_free
    critical_free=$(disk_gb_to_bytes "${SHIPGLOWS_DISK_CRITICAL_GB:-3}")
    local high_free
    high_free=$(disk_gb_to_bytes "${SHIPGLOWS_DISK_HIGH_GB:-5}")
    local warn_free
    warn_free=$(disk_gb_to_bytes "${SHIPGLOWS_DISK_WARN_GB:-8}")
    local critical_pct="${SHIPGLOWS_DISK_CRITICAL_PCT:-95}"
    local high_pct="${SHIPGLOWS_DISK_HIGH_PCT:-90}"
    local warn_pct="${SHIPGLOWS_DISK_WARN_PCT:-85}"

    if { [ -n "$used_pct" ] && [ "$used_pct" -ge "$critical_pct" ]; } || \
        { [ -n "$free_bytes" ] && [ "$free_bytes" -lt "$critical_free" ]; }; then
        echo "critical"
    elif { [ -n "$used_pct" ] && [ "$used_pct" -ge "$high_pct" ]; } || \
        { [ -n "$free_bytes" ] && [ "$free_bytes" -lt "$high_free" ]; }; then
        echo "high"
    elif { [ -n "$used_pct" ] && [ "$used_pct" -ge "$warn_pct" ]; } || \
        { [ -n "$free_bytes" ] && [ "$free_bytes" -lt "$warn_free" ]; }; then
        echo "warning"
    else
        echo "ok"
    fi
}

disk_is_low_space() {
    local free_bytes
    free_bytes=$(disk_free_bytes)
    local used_pct
    used_pct=$(disk_used_pct)
    local level
    level=$(disk_pressure_level "$free_bytes" "$used_pct")
    [ "$level" != "ok" ]
}

print_disk_pressure_warning() {
    local level="${1:-}"
    local free_human="${2:-}"
    local used_pct="${3:-}"

    if [ -z "$level" ]; then
        level=$(disk_pressure_level)
    fi
    if [ -z "$free_human" ]; then
        free_human=$(disk_free_human)
    fi
    if [ -z "$used_pct" ]; then
        used_pct=$(disk_used_pct)
    fi

    case "$level" in
        critical)
            echo -e "${RED}🚨 CRITICAL DISK SPACE: / is ${used_pct}% used (${free_human} free). VM freeze risk is high.${NC}"
            echo -e "${RED}   Stop heavy builds. Run aggressive cleanup now or expand the disk before continuing.${NC}"
            ;;
        high)
            echo -e "${RED}⚠️  HIGH DISK PRESSURE: / is ${used_pct}% used (${free_human} free). Builds can fail or stall.${NC}"
            echo -e "${RED}   Run cleanup before Gradle, Flutter, npm, Nix, or Docker-heavy work.${NC}"
            ;;
        warning)
            echo -e "${YELLOW}⚠️  Disk pressure: / is ${used_pct}% used (${free_human} free). Plan cleanup soon.${NC}"
            ;;
    esac
}

format_bytes() {
    local bytes="$1"
    if command -v numfmt >/dev/null 2>&1; then
        numfmt --to=iec --suffix=B "$bytes"
    else
        echo "${bytes}B"
    fi
}

print_usage_bar() {
    local used_pct="${1:-}"
    local bar_width="${2:-30}"
    local red_at="${3:-80}"
    local yellow_at="${4:-60}"

    if ! [[ "$used_pct" =~ ^[0-9]+$ ]]; then
        return 0
    fi
    if ! [[ "$bar_width" =~ ^[0-9]+$ ]] || [ "$bar_width" -le 0 ]; then
        bar_width=30
    fi
    if ! [[ "$red_at" =~ ^[0-9]+$ ]]; then
        red_at=80
    fi
    if ! [[ "$yellow_at" =~ ^[0-9]+$ ]]; then
        yellow_at=60
    fi
    if [ "$used_pct" -gt 100 ]; then
        used_pct=100
    fi

    local filled=$(( used_pct * bar_width / 100 ))
    local empty=$(( bar_width - filled ))
    local bar_color="${GREEN}"
    if [ "$used_pct" -ge "$red_at" ]; then
        bar_color="${RED}"
    elif [ "$used_pct" -ge "$yellow_at" ]; then
        bar_color="${YELLOW}"
    fi

    printf "  ["
    printf "%b" "$bar_color"
    local i
    for ((i = 0; i < filled; i++)); do
        printf '█'
    done
    printf "%b" "$NC"
    for ((i = 0; i < empty; i++)); do
        printf '░'
    done
    printf "] %s%%\n" "$used_pct"
}

cleanup_disk_light() {
    local path
    while IFS= read -r path; do
        [ -n "$path" ] || continue
        rm -rf -- "$path" 2>/dev/null || true
    done < <(disk_cleanup_light_paths)
}

cleanup_disk_aggressive() {
    cleanup_disk_light
    init_pnpm_protected_paths
    local path
    while IFS= read -r path; do
        [ -n "$path" ] || continue
        cleanup_path_preserving_pnpm_data "$path"
    done < <(disk_cleanup_aggressive_paths)

    cleanup_workspace_build_artifacts
}

pnpm_protected_paths() {
    printf '%s\n' \
        "$HOME/.local/share/pnpm" \
        "$HOME/.pnpm-store" \
        "$HOME/.cache/pnpm"

    [ -n "${PNPM_HOME:-}" ] && printf '%s\n' "$PNPM_HOME"

    if command -v pnpm >/dev/null 2>&1; then
        pnpm store path 2>/dev/null || true
    fi
}

init_pnpm_protected_paths() {
    PNPM_PROTECTED_PATHS=()

    local path
    while IFS= read -r path; do
        case "$path" in
            /*) PNPM_PROTECTED_PATHS+=("${path%/}") ;;
        esac
    done < <(pnpm_protected_paths)
}

cleanup_path_preserving_pnpm_data() {
    local path="$1"
    local protected_path child
    local contains_pnpm_data=false

    [ -e "$path" ] || return 0

    for protected_path in "${PNPM_PROTECTED_PATHS[@]}"; do
        case "$protected_path" in
            "$path"|"$path"/*)
                contains_pnpm_data=true
                ;;
        esac
    done

    if [ "$contains_pnpm_data" = false ]; then
        rm -rf -- "$path" 2>/dev/null || true
        return 0
    fi

    for protected_path in "${PNPM_PROTECTED_PATHS[@]}"; do
        [ "$path" = "$protected_path" ] && return 0
    done

    if [ -d "$path" ]; then
        while IFS= read -r -d '' child; do
            cleanup_path_preserving_pnpm_data "$child"
        done < <(find "$path" -mindepth 1 -maxdepth 1 -print0 2>/dev/null)
    fi
}

disk_cleanup_light_paths() {
    printf '%s\n' \
        "$HOME/.cache/yarn" \
        "$HOME/.cache/pip" \
        "$HOME/.cache/dotslash" \
        "$HOME/.npm/_cacache" \
        "$HOME/.npm/_npx" \
        "$HOME/.pub-cache/_temp" \
        "$HOME/.android/cache" \
        "$HOME/.gradle/.tmp" \
        "$HOME/.gradle/kotlin-profile" \
        "$HOME/.rustup/tmp" \
        "$HOME/.chromium-browser-snapshots"
}

disk_cleanup_aggressive_paths() {
    printf '%s\n' \
        "$HOME/.cache" \
        "$HOME/.npm" \
        "$HOME/.pub-cache" \
        "$HOME/.gradle/caches" \
        "$HOME/.gradle/wrapper" \
        "$HOME/.dartServer" \
        "$HOME/.local/state/augment" \
        "$HOME/.local/state/nvim" \
        "$HOME/.local/share/nvim" \
        "$HOME/.local/share/MyNeovim" \
        "$HOME/.local/share/claude"
}

disk_cleanup_workspace_patterns() {
    printf '%s\n' \
        ".dart_tool" \
        "build" \
        "dist" \
        ".astro" \
        ".vite" \
        "node_modules" \
        "venv" \
        ".venv" \
        ".pytest_cache" \
        ".mypy_cache" \
        ".ruff_cache" \
        ".turbo" \
        ".next" \
        ".nuxt"
}

cleanup_workspace_build_artifacts() {
    local dir pattern project_root

    for dir in "$HOME"/*/src-tauri/target "$HOME"/*/target; do
        if [ -d "$dir" ] && [ -f "${dir%/target}/Cargo.toml" ]; then
            echo -e "  ${CYAN}Cleaning${NC} $dir"
            rm -rf -- "$dir" 2>/dev/null || true
        fi
    done

    for project_root in "$HOME"/*; do
        [ -d "$project_root" ] || continue
        case "$(basename "$project_root")" in
            .*|Android|Mail|plugins)
                continue
                ;;
        esac
        for pattern in $(disk_cleanup_workspace_patterns); do
            if [ -e "$project_root/$pattern" ]; then
                echo -e "  ${CYAN}Cleaning${NC} $project_root/$pattern"
                rm -rf -- "$project_root/$pattern" 2>/dev/null || true
            fi
            if compgen -G "$project_root/*/$pattern" >/dev/null 2>&1; then
                local nested
                for nested in "$project_root"/*/"$pattern"; do
                    [ -e "$nested" ] || continue
                    echo -e "  ${CYAN}Cleaning${NC} $nested"
                    rm -rf -- "$nested" 2>/dev/null || true
                done
            fi
        done
    done
}

paths_total_bytes() {
    local total=0
    local path size

    while IFS= read -r path; do
        [ -n "$path" ] || continue
        size=$(path_size_bytes "$path")
        [ -n "$size" ] || size=0
        total=$((total + size))
    done

    printf '%s' "$total"
}

disk_cleanup_light_bytes() {
    disk_cleanup_light_paths | paths_total_bytes
}

disk_cleanup_aggressive_bytes() {
    disk_cleanup_aggressive_paths | paths_total_bytes
}

path_size_bytes() {
    local path="$1"
    [ -e "$path" ] || return 0
    du -sb "$path" 2>/dev/null | awk 'NR == 1 {print $1}'
}

agent_history_old_files() {
    local days="$1"
    local root

    if ! [[ "$days" =~ ^[0-9]+$ ]] || [ "$days" -lt 1 ]; then
        return 1
    fi

    for root in "$HOME/.codex/sessions" "$HOME/.claude/projects" "$HOME/.claude/file-history"; do
        [ -d "$root" ] || continue
        find "$root" -type f -mtime +"$days" -print0 2>/dev/null
    done
}

agent_history_old_sizes() {
    local days="$1"
    local root

    if ! [[ "$days" =~ ^[0-9]+$ ]] || [ "$days" -lt 1 ]; then
        return 1
    fi

    for root in "$HOME/.codex/sessions" "$HOME/.claude/projects" "$HOME/.claude/file-history"; do
        [ -d "$root" ] || continue
        find "$root" -type f -mtime +"$days" -printf '%s\n' 2>/dev/null
    done
}

agent_history_old_count() {
    local days="$1"
    agent_history_old_sizes "$days" | awk 'END {print NR + 0}'
}

agent_history_old_bytes() {
    local days="$1"
    agent_history_old_sizes "$days" | awk '{total += $1} END {print total + 0}'
}

agent_history_prune_empty_dirs() {
    local root
    for root in "$HOME/.codex/sessions" "$HOME/.claude/projects" "$HOME/.claude/file-history"; do
        [ -d "$root" ] || continue
        find "$root" -mindepth 1 -type d -empty -delete 2>/dev/null || true
    done
}

cleanup_agent_history_old() {
    local days="$1"
    local count=0
    local file

    if ! [[ "$days" =~ ^[0-9]+$ ]] || [ "$days" -lt 1 ]; then
        echo -e "${RED}Invalid retention:${NC} $days days"
        return 1
    fi

    while IFS= read -r -d '' file; do
        [ -f "$file" ] || continue
        count=$((count + 1))
        if [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
            echo "rm -f $file"
        else
            rm -f -- "$file" 2>/dev/null || true
        fi
    done < <(agent_history_old_files "$days")

    if [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" != "1" ]; then
        agent_history_prune_empty_dirs
    fi

    echo -e "${GREEN}Removed:${NC} $count old agent history file(s)."
}

agent_cache_log_paths() {
    printf '%s\n' \
        "$HOME/.codex/.tmp" \
        "$HOME/.codex/tmp" \
        "$HOME/.codex/cache" \
        "$HOME/.codex/shell_snapshots" \
        "$HOME/.codex/log/codex-tui.log" \
        "$HOME/.claude/cache" \
        "$HOME/.claude/downloads" \
        "$HOME/.claude/paste-cache" \
        "$HOME/.claude/plugins/cache"
}

agent_cache_log_bytes() {
    local total=0
    local path size

    while IFS= read -r path; do
        [ -n "$path" ] || continue
        size=$(path_size_bytes "$path")
        [ -n "$size" ] || size=0
        total=$((total + size))
    done < <(agent_cache_log_paths)

    printf '%s' "$total"
}

cleanup_agent_cache_logs() {
    local path
    while IFS= read -r path; do
        [ -e "$path" ] || continue
        case "$path" in
            "$HOME/.codex/log/codex-tui.log")
                if [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
                    echo ": > $path"
                else
                    : > "$path" 2>/dev/null || true
                fi
                ;;
            "$HOME/.codex/"*|"$HOME/.claude/"*)
                if [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
                    echo "rm -rf $path"
                else
                    rm -rf -- "$path" 2>/dev/null || true
                fi
                ;;
        esac
    done < <(agent_cache_log_paths)

    echo -e "${GREEN}Agent caches/logs cleaned.${NC}"
}

pm2_home_dir() {
    printf '%s' "${PM2_HOME:-$HOME/.pm2}"
}

pm2_logs_bytes() {
    local pm2_home
    pm2_home=$(pm2_home_dir)
    local total=0
    local path size

    for path in "$pm2_home/pm2.log" "$pm2_home/logs"; do
        [ -e "$path" ] || continue
        size=$(path_size_bytes "$path")
        [ -n "$size" ] || size=0
        total=$((total + size))
    done

    printf '%s' "$total"
}

pm2_logrotate_installed() {
    command -v pm2 >/dev/null 2>&1 || return 1
    pm2 describe pm2-logrotate >/dev/null 2>&1
}

pm2_logrotate_status() {
    if pm2_logrotate_installed; then
        printf 'configured'
    else
        printf 'not configured'
    fi
}

truncate_file_zero() {
    local file="$1"
    [ -f "$file" ] || return 0

    if [ "${SHIPGLOWS_PM2_LOG_CLEANUP_DRY_RUN:-0}" = "1" ] || [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo ": > $file"
        return 0
    fi

    : > "$file" 2>/dev/null || true
}

cleanup_pm2_logs() {
    local pm2_home
    pm2_home=$(pm2_home_dir)

    if [ "${SHIPGLOWS_PM2_LOG_CLEANUP_DRY_RUN:-0}" = "1" ] || [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo "pm2 flush"
    elif command -v pm2 >/dev/null 2>&1; then
        pm2 flush >/dev/null 2>&1 || true
    fi

    truncate_file_zero "$pm2_home/pm2.log"

    if [ -d "$pm2_home/logs" ]; then
        if [ "${SHIPGLOWS_PM2_LOG_CLEANUP_DRY_RUN:-0}" = "1" ] || [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
            find "$pm2_home/logs" -type f -name '*.log' -print 2>/dev/null | while IFS= read -r file; do
                echo ": > $file"
            done
        else
            find "$pm2_home/logs" -type f -name '*.log' -exec sh -c ': > "$1"' _ {} \; 2>/dev/null || true
        fi
    fi

    echo -e "${GREEN}PM2 logs cleaned.${NC}"
}

configure_pm2_logrotate() {
    local max_size="${SHIPGLOWS_PM2_LOGROTATE_MAX_SIZE:-50M}"
    local retain="${SHIPGLOWS_PM2_LOGROTATE_RETAIN:-5}"

    if [ "${SHIPGLOWS_PM2_LOG_CLEANUP_DRY_RUN:-0}" = "1" ] || [ "${SHIPGLOWS_DISK_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo "pm2 install pm2-logrotate"
        echo "pm2 set pm2-logrotate:max_size $max_size"
        echo "pm2 set pm2-logrotate:retain $retain"
        echo "pm2 set pm2-logrotate:compress true"
        return 0
    fi

    if ! command -v pm2 >/dev/null 2>&1; then
        echo -e "${YELLOW}PM2 not found; log rotation not configured.${NC}"
        return 0
    fi

    if ! pm2_logrotate_installed; then
        echo -e "${YELLOW}Installing pm2-logrotate to cap future PM2 logs...${NC}"
        if ! pm2 install pm2-logrotate; then
            echo -e "${RED}Failed to install pm2-logrotate.${NC}"
            return 1
        fi
    fi

    pm2 set pm2-logrotate:max_size "$max_size" >/dev/null 2>&1 || true
    pm2 set pm2-logrotate:retain "$retain" >/dev/null 2>&1 || true
    pm2 set pm2-logrotate:compress true >/dev/null 2>&1 || true
    echo -e "${GREEN}PM2 log rotation configured:${NC} max_size=$max_size retain=$retain compress=true"
}

cleanup_pm2_logs_with_rotation() {
    cleanup_pm2_logs
    configure_pm2_logrotate || true
}

print_du_top() {
    local title="$1"
    local path="$2"
    local depth="${3:-1}"
    local limit="${4:-12}"

    [ -d "$path" ] || return 0

    echo -e "${BLUE}${title}${NC}"
    du -xhd"$depth" "$path" 2>/dev/null | sort -h | tail -n "$limit" | while IFS=$'\t' read -r size item; do
        [ -n "$size" ] || continue
        printf "  ${YELLOW}%-8s${NC} %s\n" "$size" "$item"
    done
    echo ""
}

print_top_files_by_size() {
    local title="$1"
    local path="$2"
    local limit="${3:-10}"

    [ -d "$path" ] || return 0

    echo -e "${BLUE}${title}${NC}"
    find "$path" -type f -printf '%s %p\n' 2>/dev/null | sort -nr | head -n "$limit" | while read -r bytes file; do
        [ -n "$bytes" ] || continue
        printf "  ${YELLOW}%-8s${NC} %s\n" "$(format_bytes "$bytes")" "$file"
    done
    echo ""
}

print_project_dir_top() {
    local title="$1"
    local path="$2"
    local limit="${3:-12}"

    [ -d "$path" ] || return 0

    echo -e "${BLUE}${title}${NC}"
    for dir in "$path"/*/; do
        [ -d "$dir" ] || continue
        du -xsh "$dir" 2>/dev/null
    done | sort -h | tail -n "$limit" | while IFS=$'\t' read -r size item; do
        [ -n "$size" ] || continue
        printf "  ${YELLOW}%-8s${NC} %s\n" "$size" "${item%/}"
    done
    echo ""
}

disk_usage_details_menu() {
    local pm2_home
    pm2_home=$(pm2_home_dir)

    ui_screen_header "Disk Details"
    echo -e "${BLUE}Filesystem:${NC}"
    df -h / 2>/dev/null | awk 'NR == 1 || NR == 2 {print "  " $0}'
    echo ""
    echo -e "${BLUE}PM2 logs:${NC} ${YELLOW}$(format_bytes "$(pm2_logs_bytes)")${NC} (${CYAN}rotation: $(pm2_logrotate_status)${NC})"
    echo ""

    print_top_files_by_size "Top PM2 log files" "$pm2_home" 8
    print_du_top "Top /home/$USER entries" "$HOME" 1 14
    print_project_dir_top "Top project/work directories in $PROJECTS_DIR" "$PROJECTS_DIR" 12
    print_du_top "Top root filesystem entries" "/" 1 12
}

disk_cleanup_menu() {
    ui_screen_header "Disk Cleanup"

    local before_bytes
    before_bytes=$(disk_free_bytes)
    local before_human
    before_human=$(disk_free_human)
    local before_used_pct
    before_used_pct=$(disk_used_pct)
    local before_level
    before_level=$(disk_pressure_level "$before_bytes" "$before_used_pct")
    local agent_7_bytes agent_14_bytes agent_cache_bytes
    agent_7_bytes=$(agent_history_old_bytes 7)
    agent_14_bytes=$(agent_history_old_bytes 14)
    agent_cache_bytes=$(agent_cache_log_bytes)
    local light_cleanup_bytes aggressive_cleanup_bytes
    light_cleanup_bytes=$(disk_cleanup_light_bytes)
    aggressive_cleanup_bytes=$(disk_cleanup_aggressive_bytes)
    local pm2_log_bytes
    pm2_log_bytes=$(pm2_logs_bytes)

    echo -e "${BLUE}Free space before:${NC} ${GREEN}${before_human}${NC} (${before_used_pct}% used on /)"
    print_disk_pressure_warning "$before_level" "$before_human" "$before_used_pct"
    echo ""

    echo -e "${BLUE}Options:${NC}"
    echo -e "  ${CYAN}v)${NC} Show disk usage details"
    echo -e "  ${CYAN}p)${NC} PM2 logs - flush + enable rotation (${YELLOW}up to $(format_bytes "$pm2_log_bytes")${NC})"
    echo -e "  ${CYAN}a)${NC} Agent histories - keep last 7 days (${YELLOW}up to $(format_bytes "$agent_7_bytes")${NC})"
    echo -e "  ${CYAN}b)${NC} Agent histories - keep last 14 days (${YELLOW}up to $(format_bytes "$agent_14_bytes")${NC})"
    echo -e "  ${CYAN}c)${NC} Agent caches/logs only (${YELLOW}up to $(format_bytes "$agent_cache_bytes")${NC})"
    echo -e "  ${CYAN}l)${NC} Light disk cleanup - safe dev caches (${YELLOW}up to $(format_bytes "$light_cleanup_bytes")${NC})"
    echo -e "  ${CYAN}g)${NC} Aggressive disk cleanup - heavy caches + workspace artifacts (${YELLOW}up to $(format_bytes "$aggressive_cleanup_bytes")${NC} + project builds)"
    echo ""
    echo -e "  ${CYAN}x)${NC} Back"
    echo ""
    echo -e "${YELLOW}Choose:${NC} \c"

    local choice
    ui_read_choice choice

    if [ -z "$choice" ] || ui_is_back_choice "$choice"; then
        ui_return_back
        return 0
    fi

    echo ""
    if [ "$choice" = "v" ]; then
        disk_usage_details_menu
        return 0
    elif [ "$choice" = "p" ]; then
        echo -e "${YELLOW}This will truncate PM2 daemon/app log files and configure future rotation:${NC}"
        echo -e "  ${CYAN}•${NC} $(pm2_home_dir)/pm2.log"
        echo -e "  ${CYAN}•${NC} $(pm2_home_dir)/logs/*.log"
        echo -e "  ${CYAN}•${NC} pm2-logrotate max_size=${SHIPGLOWS_PM2_LOGROTATE_MAX_SIZE:-50M}, retain=${SHIPGLOWS_PM2_LOGROTATE_RETAIN:-5}, compress=true"
        echo -e "${GREEN}Protected:${NC} PM2 process list, project directories, app files, auth, config, skills, and memories."
        echo ""
        if ! ui_confirm "Flush PM2 logs and enable log rotation now?"; then
            echo -e "${BLUE}Cancelled${NC}"
            return 0
        fi
        cleanup_pm2_logs_with_rotation
    elif [ "$choice" = "a" ]; then
        echo -e "${YELLOW}This will remove old agent history files only:${NC}"
        echo -e "  ${CYAN}•${NC} ~/.codex/sessions files older than 7 days"
        echo -e "  ${CYAN}•${NC} ~/.claude/projects transcript files older than 7 days"
        echo -e "  ${CYAN}•${NC} ~/.claude/file-history files older than 7 days"
        echo -e "${GREEN}Protected:${NC} project directories, auth, config, skills, memories, and the last 7 days of histories."
        echo ""
        if ! ui_confirm "Delete old agent histories and keep the last 7 days?"; then
            echo -e "${BLUE}Cancelled${NC}"
            return 0
        fi
        cleanup_agent_history_old 7
    elif [ "$choice" = "b" ]; then
        echo -e "${YELLOW}This will remove old agent history files only:${NC}"
        echo -e "  ${CYAN}•${NC} ~/.codex/sessions files older than 14 days"
        echo -e "  ${CYAN}•${NC} ~/.claude/projects transcript files older than 14 days"
        echo -e "  ${CYAN}•${NC} ~/.claude/file-history files older than 14 days"
        echo -e "${GREEN}Protected:${NC} project directories, auth, config, skills, memories, and the last 14 days of histories."
        echo ""
        if ! ui_confirm "Delete old agent histories and keep the last 14 days?"; then
            echo -e "${BLUE}Cancelled${NC}"
            return 0
        fi
        cleanup_agent_history_old 14
    elif [ "$choice" = "c" ]; then
        echo -e "${YELLOW}This will remove temporary agent caches and truncate the Codex TUI log:${NC}"
        echo -e "  ${CYAN}•${NC} ~/.codex/.tmp"
        echo -e "  ${CYAN}•${NC} ~/.codex/tmp"
        echo -e "  ${CYAN}•${NC} ~/.codex/cache"
        echo -e "  ${CYAN}•${NC} ~/.codex/shell_snapshots"
        echo -e "  ${CYAN}•${NC} ~/.codex/log/codex-tui.log"
        echo -e "  ${CYAN}•${NC} ~/.claude/cache, downloads, paste-cache, plugins/cache"
        echo -e "${GREEN}Protected:${NC} histories, auth, config, skills, memories, and project directories."
        echo ""
        if ! ui_confirm "Clean agent caches/logs now?"; then
            echo -e "${BLUE}Cancelled${NC}"
            return 0
        fi
        cleanup_agent_cache_logs
    elif [ "$choice" = "l" ]; then
        echo -e "${YELLOW}This will remove:${NC}"
        echo -e "  ${CYAN}•${NC} ~/.cache/yarn"
        echo -e "  ${CYAN}•${NC} ~/.cache/pip"
        echo -e "  ${CYAN}•${NC} ~/.cache/dotslash"
        echo -e "  ${CYAN}•${NC} ~/.npm/_cacache"
        echo -e "  ${CYAN}•${NC} ~/.npm/_npx"
        echo -e "  ${CYAN}•${NC} ~/.pub-cache/_temp"
        echo -e "  ${CYAN}•${NC} ~/.android/cache"
        echo -e "  ${CYAN}•${NC} ~/.gradle/.tmp and ~/.gradle/kotlin-profile"
        echo -e "  ${CYAN}•${NC} ~/.chromium-browser-snapshots"
        echo -e "  ${CYAN}•${NC} ~/.rustup/tmp"
        echo -e "${GREEN}Protected:${NC} full Gradle caches, pub cache packages, Dart analysis cache, project directories, build outputs, node_modules, venvs."
        echo ""
        if ! ui_confirm "Proceed with light cleanup?"; then
            echo -e "${BLUE}Cancelled${NC}"
            return 0
        fi
        cleanup_disk_light
    elif [ "$choice" = "g" ]; then
        echo -e "${YELLOW}This will remove:${NC}"
        echo -e "  ${CYAN}•${NC} ~/.cache (entire cache directory)"
        echo -e "  ${CYAN}•${NC} ~/.npm"
        echo -e "  ${CYAN}•${NC} ~/.pub-cache"
        echo -e "  ${CYAN}•${NC} ~/.gradle/caches and ~/.gradle/wrapper"
        echo -e "  ${CYAN}•${NC} ~/.dartServer"
        echo -e "  ${CYAN}•${NC} ~/.local/state/augment"
        echo -e "  ${CYAN}•${NC} ~/.local/state/nvim, ~/.local/share/nvim, ~/.local/share/MyNeovim"
        echo -e "  ${CYAN}•${NC} ~/.local/share/claude"
        echo -e "  ${CYAN}•${NC} common project artifacts in home workspaces: node_modules, venv/.venv, .dart_tool, build, dist, .astro, .vite, .next, .nuxt, .turbo, pytest/mypy/ruff caches"
        echo -e "  ${CYAN}•${NC} Rust/Tauri target/ build artifacts"
        echo -e "  ${CYAN}•${NC} PM2 daemon/app logs + pm2-logrotate"
        echo -e "${GREEN}Protected:${NC} PNPM home/stores and global binaries, git repos, source files, auth/config, skills, memories, Flutter SDK, Rust toolchains, Google Cloud SDK."
        echo ""
        if [ "$before_level" = "critical" ] || [ "$before_level" = "high" ]; then
            echo -e "${RED}This cleanup is recommended: current disk pressure is ${before_level}.${NC}"
        fi
        if ! ui_confirm "Proceed with aggressive cleanup?"; then
            echo -e "${BLUE}Cancelled${NC}"
            return 0
        fi
        cleanup_disk_aggressive
        cleanup_pm2_logs_with_rotation
    else
        echo -e "${RED}Invalid option${NC}"
        return 1
    fi

    local after_bytes
    after_bytes=$(disk_free_bytes)
    local after_human
    after_human=$(disk_free_human)
    local after_used_pct
    after_used_pct=$(disk_used_pct)
    local after_level
    after_level=$(disk_pressure_level "$after_bytes" "$after_used_pct")

    echo ""
    echo -e "${BLUE}Free space after:${NC} ${GREEN}${after_human}${NC} (${after_used_pct}% used on /)"

    if [ -n "$before_bytes" ] && [ -n "$after_bytes" ] && [ "$after_bytes" -ge "$before_bytes" ]; then
        local freed=$((after_bytes - before_bytes))
        echo -e "${GREEN}Recovered:${NC} $(format_bytes "$freed")"
    fi

    print_disk_pressure_warning "$after_level" "$after_human" "$after_used_pct"
    if [ "$before_level" != "ok" ] && [ "$after_level" = "ok" ]; then
        echo -e "${GREEN}Disk pressure cleared.${NC}"
    fi

    echo ""
    echo -e "  ${CYAN}x)${NC} Return to the main menu"
    echo -e "${YELLOW}Press x (no Enter):${NC} \c"
    local final_choice
    ui_read_choice final_choice
    if ui_is_back_choice "$final_choice"; then
        ui_return_to_main_menu
    fi
}

