# ============================================================================
# UPDATE CHECK UTILITIES
# ============================================================================

UPDATE_CACHE_TIME=0
UPDATE_CACHE_TOTAL=""
UPDATE_CACHE_APT=0
UPDATE_CACHE_NPM=0
UPDATE_CACHE_PIP=0
UPDATE_CACHE_RUSTUP=0
UPDATE_CACHE_TTL=300
SHIPGLOWS_MENU_STATUS_CACHE_FILE="${SHIPGLOWS_MENU_STATUS_CACHE_FILE:-${SHIPGLOWS_SECRETS_DIR}/menu-status.cache}"
SHIPGLOWS_MENU_STATUS_LOCK_FILE="${SHIPGLOWS_MENU_STATUS_LOCK_FILE:-${SHIPGLOWS_SECRETS_DIR}/menu-status.lock}"
SHIPGLOWS_MENU_STATUS_CACHE_FILE="$SHIPGLOWS_MENU_STATUS_CACHE_FILE"
SHIPGLOWS_MENU_STATUS_LOCK_FILE="$SHIPGLOWS_MENU_STATUS_LOCK_FILE"
MENU_STATUS_CACHE_FILE="$SHIPGLOWS_MENU_STATUS_CACHE_FILE"
MENU_STATUS_LOCK_FILE="$SHIPGLOWS_MENU_STATUS_LOCK_FILE"

run_with_timeout() {
    if command -v timeout >/dev/null 2>&1; then
        timeout 6s "$@"
    else
        "$@"
    fi
}

count_apt_updates() {
    if ! command -v apt >/dev/null 2>&1; then
        echo 0
        return
    fi
    local out
    out=$(run_with_timeout apt list --upgradable 2>/dev/null || true)
    echo "$out" | tail -n +2 | sed '/^$/d' | wc -l
}

count_npm_updates() {
    if ! command -v npm >/dev/null 2>&1; then
        echo 0
        return
    fi
    local out
    out=$(run_with_timeout npm -g outdated --parseable --depth=0 2>/dev/null || true)
    echo "$out" | sed '/^$/d' | wc -l
}

count_pnpm_updates() {
    if ! command -v pnpm >/dev/null 2>&1; then
        echo 0
        return
    fi
    local out
    out=$(run_with_timeout pnpm -g outdated --parseable 2>/dev/null || true)
    echo "$out" | sed '/^$/d' | wc -l
}

count_pip_updates() {
    if command -v python3 >/dev/null 2>&1; then
        local out
        out=$(run_with_timeout python3 -m pip list --outdated --format=columns 2>/dev/null || true)
        echo "$out" | tail -n +3 | sed '/^$/d' | wc -l
        return
    fi
    if command -v pip >/dev/null 2>&1; then
        local out
        out=$(run_with_timeout pip list --outdated --format=columns 2>/dev/null || true)
        echo "$out" | tail -n +3 | sed '/^$/d' | wc -l
        return
    fi
    echo 0
}

count_rustup_updates() {
    if ! command -v rustup >/dev/null 2>&1; then
        echo 0
        return
    fi
    local out
    out=$(run_with_timeout rustup update --check 2>/dev/null || true)
    echo "$out" | grep -ci "available"
}

updates_refresh_cache() {
    local now
    now=$(date +%s)
    if [ $((now - UPDATE_CACHE_TIME)) -lt $UPDATE_CACHE_TTL ] && [ -n "$UPDATE_CACHE_TOTAL" ]; then
        return
    fi

    UPDATE_CACHE_APT=$(count_apt_updates)
    UPDATE_CACHE_NPM=$(count_npm_updates)
    UPDATE_CACHE_PNPM=$(count_pnpm_updates)
    UPDATE_CACHE_PIP=$(count_pip_updates)
    UPDATE_CACHE_RUSTUP=$(count_rustup_updates)

    UPDATE_CACHE_TOTAL=$((UPDATE_CACHE_APT + UPDATE_CACHE_NPM + UPDATE_CACHE_PNPM + UPDATE_CACHE_PIP + UPDATE_CACHE_RUSTUP))
    UPDATE_CACHE_TIME=$now
}

updates_total_cached() {
    updates_refresh_cache
    echo "$UPDATE_CACHE_TOTAL"
}

# -----------------------------------------------------------------------------
# read_menu_status_cache - Read cached header status values from disk
#
# Outputs (globals):
#   MENU_STATUS_TS, MENU_STATUS_FREE_HUMAN, MENU_STATUS_UPDATES_TOTAL,
#   MENU_STATUS_LOW_SPACE, MENU_STATUS_MEM_HUMAN, MENU_STATUS_MEM_TOTAL_HUMAN,
#   MENU_STATUS_LOW_MEM
# -----------------------------------------------------------------------------
read_menu_status_cache() {
    MENU_STATUS_TS=0
    MENU_STATUS_FREE_HUMAN=""
    MENU_STATUS_UPDATES_TOTAL=""
    MENU_STATUS_LOW_SPACE=0
    MENU_STATUS_MEM_HUMAN=""
    MENU_STATUS_MEM_TOTAL_HUMAN=""
    MENU_STATUS_LOW_MEM=0
    MENU_STATUS_PM2_UNHEALTHY=""
    MENU_STATUS_LONG_COUNT=""
    MENU_STATUS_UPDATES_APT=""
    MENU_STATUS_UPDATES_NPM=""
    MENU_STATUS_UPDATES_PNPM=""
    MENU_STATUS_UPDATES_PIP=""
    MENU_STATUS_UPDATES_RUSTUP=""

    [ -f "$MENU_STATUS_CACHE_FILE" ] || return 1

    while IFS='=' read -r key value; do
        case "$key" in
            ts) MENU_STATUS_TS="$value" ;;
            free_human) MENU_STATUS_FREE_HUMAN="$value" ;;
            updates_total) MENU_STATUS_UPDATES_TOTAL="$value" ;;
            low_space) MENU_STATUS_LOW_SPACE="$value" ;;
            mem_human) MENU_STATUS_MEM_HUMAN="$value" ;;
            mem_total_human) MENU_STATUS_MEM_TOTAL_HUMAN="$value" ;;
            low_mem) MENU_STATUS_LOW_MEM="$value" ;;
            pm2_unhealthy) MENU_STATUS_PM2_UNHEALTHY="$value" ;;
            long_count) MENU_STATUS_LONG_COUNT="$value" ;;
            updates_apt) MENU_STATUS_UPDATES_APT="$value" ;;
            updates_npm) MENU_STATUS_UPDATES_NPM="$value" ;;
            updates_pnpm) MENU_STATUS_UPDATES_PNPM="$value" ;;
            updates_pip) MENU_STATUS_UPDATES_PIP="$value" ;;
            updates_rustup) MENU_STATUS_UPDATES_RUSTUP="$value" ;;
        esac
    done < "$MENU_STATUS_CACHE_FILE"

    return 0
}

# -----------------------------------------------------------------------------
# refresh_menu_status_cache_sync - Recompute and persist menu header status
#
# Returns:
#   0 - Cache written
#   1 - Failed to compute/write cache
# -----------------------------------------------------------------------------
refresh_menu_status_cache_sync() {
    mkdir -p "$SHIPGLOWS_SECRETS_DIR" 2>/dev/null || true

    local now
    now=$(date +%s)
    local free_human
    free_human=$(disk_free_human)
    updates_refresh_cache
    local updates_total=$UPDATE_CACHE_TOTAL
    local low_space=0
    if disk_is_low_space; then
        low_space=1
    fi
    local mem_human
    mem_human=$(mem_available_human)
    local mem_total_human
    mem_total_human=$(mem_total_human)
    local low_mem
    low_mem=$(mem_system_pressure_level)

    local pm2_unhealthy=""
    if command -v pm2 >/dev/null 2>&1; then
        pm2_unhealthy=$(pm2_health_scan 10 2>/dev/null | head -5 | tr '\n' ';')
    fi

    local long_count
    long_count=$(mem_long_running_processes 2>/dev/null | wc -l)

    local tmp_file
    tmp_file=$(mktemp "${MENU_STATUS_CACHE_FILE}.tmp.XXXXXX" 2>/dev/null) || return 1
    register_temp_file "$tmp_file"

    {
        echo "ts=$now"
        echo "free_human=$free_human"
        echo "updates_total=$updates_total"
        echo "low_space=$low_space"
        echo "mem_human=$mem_human"
        echo "mem_total_human=$mem_total_human"
        echo "low_mem=$low_mem"
        echo "pm2_unhealthy=$pm2_unhealthy"
        echo "long_count=$long_count"
        echo "updates_apt=$UPDATE_CACHE_APT"
        echo "updates_npm=$UPDATE_CACHE_NPM"
        echo "updates_pnpm=$UPDATE_CACHE_PNPM"
        echo "updates_pip=$UPDATE_CACHE_PIP"
        echo "updates_rustup=$UPDATE_CACHE_RUSTUP"
    } > "$tmp_file"

    mv "$tmp_file" "$MENU_STATUS_CACHE_FILE" 2>/dev/null || return 1
    chmod 600 "$MENU_STATUS_CACHE_FILE" 2>/dev/null || true
    return 0
}

# -----------------------------------------------------------------------------
# refresh_menu_status_cache_async_if_stale - Background cache refresh
#
# Behavior:
#   - Returns immediately
#   - Refreshes only when cache is missing/stale
#   - Uses PID lock to avoid concurrent expensive refreshes
# -----------------------------------------------------------------------------
refresh_menu_status_cache_async_if_stale() {
    local ttl="${SHIPGLOWS_MENU_STATUS_CACHE_TTL:-120}"
    if ! [[ "$ttl" =~ ^[0-9]+$ ]]; then
        ttl=120
    fi

    local now cache_ts=0
    now=$(date +%s)

    if read_menu_status_cache && [ -n "$MENU_STATUS_TS" ]; then
        cache_ts="$MENU_STATUS_TS"
    fi

    if [ $((now - cache_ts)) -lt "$ttl" ]; then
        return 0
    fi

    if [ -f "$MENU_STATUS_LOCK_FILE" ]; then
        local existing_pid
        existing_pid=$(cat "$MENU_STATUS_LOCK_FILE" 2>/dev/null || true)
        if [ -n "$existing_pid" ] && kill -0 "$existing_pid" 2>/dev/null; then
            return 0
        fi
    fi

    (
        echo "$BASHPID" > "$MENU_STATUS_LOCK_FILE"
        refresh_menu_status_cache_sync >/dev/null 2>&1 || true
        rm -f "$MENU_STATUS_LOCK_FILE" 2>/dev/null || true
    ) >/dev/null 2>&1 &
}

updates_menu() {
    ui_screen_header "Updates Summary"

    # Refresh globals from disk cache before display
    read_menu_status_cache >/dev/null 2>&1 || true

    local apt npm pnpm pip rustup total

    # Prefer header async cache (MENU_STATUS_*), fall back to last sync (UPDATE_CACHE_*)
    apt=${MENU_STATUS_UPDATES_APT:-${UPDATE_CACHE_APT:-0}}
    npm=${MENU_STATUS_UPDATES_NPM:-${UPDATE_CACHE_NPM:-0}}
    pnpm=${MENU_STATUS_UPDATES_PNPM:-${UPDATE_CACHE_PNPM:-0}}
    pip=${MENU_STATUS_UPDATES_PIP:-${UPDATE_CACHE_PIP:-0}}
    rustup=${MENU_STATUS_UPDATES_RUSTUP:-${UPDATE_CACHE_RUSTUP:-0}}
    total=${MENU_STATUS_UPDATES_TOTAL:-${UPDATE_CACHE_TOTAL:-}}

    ( refresh_menu_status_cache_sync >/dev/null 2>&1 & ) 2>/dev/null || true

    if [ -z "$total" ]; then
        echo -e "${BLUE}⏳ Checking package updates (async)...${NC}"
        refresh_menu_status_cache_async_if_stale
        local wait_count=0 max_wait=15 running lock_pid
        while [ $wait_count -lt $max_wait ]; do
            sleep 2
            wait_count=$((wait_count + 1))
            running=false
            if [ -f "$MENU_STATUS_LOCK_FILE" ]; then
                lock_pid=$(cat "$MENU_STATUS_LOCK_FILE" 2>/dev/null || true)
                if [ -n "$lock_pid" ] && kill -0 "$lock_pid" 2>/dev/null; then
                    running=true
                fi
            fi
            if ! $running; then
                read_menu_status_cache >/dev/null 2>&1 || true
                total=${MENU_STATUS_UPDATES_TOTAL:-}
                [ -n "$total" ] && break
                break
            fi
            echo -n "."
        done
        echo ""
        if [ -z "$total" ]; then
            echo -e "${BLUE}⏳ Running update check...${NC}"
            updates_refresh_cache
            apt=$UPDATE_CACHE_APT
            npm=$UPDATE_CACHE_NPM
            pnpm=$UPDATE_CACHE_PNPM
            pip=$UPDATE_CACHE_PIP
            rustup=$UPDATE_CACHE_RUSTUP
            total=$UPDATE_CACHE_TOTAL
        else
            apt=${MENU_STATUS_UPDATES_APT:-${UPDATE_CACHE_APT:-0}}
            npm=${MENU_STATUS_UPDATES_NPM:-${UPDATE_CACHE_NPM:-0}}
            pnpm=${MENU_STATUS_UPDATES_PNPM:-${UPDATE_CACHE_PNPM:-0}}
            pip=${MENU_STATUS_UPDATES_PIP:-${UPDATE_CACHE_PIP:-0}}
            rustup=${MENU_STATUS_UPDATES_RUSTUP:-${UPDATE_CACHE_RUSTUP:-0}}
        fi
    fi
    echo ""

    echo -e "${BLUE}Pending updates:${NC}"
    echo -e "  ${CYAN}•${NC} apt:     ${YELLOW}${apt}${NC}"
    echo -e "  ${CYAN}•${NC} npm -g:  ${YELLOW}${npm}${NC}"
    echo -e "  ${CYAN}•${NC} pnpm:    ${YELLOW}${pnpm}${NC}"
    echo -e "  ${CYAN}•${NC} pip:     ${YELLOW}${pip}${NC}"
    echo -e "  ${CYAN}•${NC} rustup:  ${YELLOW}${rustup}${NC}"
    echo -e "  ${CYAN}•${NC} Total:   ${GREEN}${total}${NC}"
    echo ""

    echo -e "${BLUE}Options:${NC}"
    echo -e "  ${CYAN}a)${NC} apt       ${CYAN}n)${NC} npm -g    ${CYAN}p)${NC} pnpm"
    echo -e "  ${CYAN}i)${NC} pip       ${CYAN}r)${NC} rustup    ${CYAN}u)${NC} Update All"
    echo ""
    echo -e "  ${CYAN}x)${NC} Back"
    echo ""
    echo -e "${YELLOW}Your choice:${NC} \c"
    ui_read_choice update_choice

    case $update_choice in
        a)
            if command -v apt >/dev/null 2>&1; then
                if sudo -n true 2>/dev/null; then
                    echo -e "${GREEN}🔧 Updating apt...${NC}"
                    sudo apt update && sudo apt upgrade -y
                else
                    echo -e "${YELLOW}⚠ apt needs sudo — skipped${NC}"
                fi
            else
                echo -e "${YELLOW}apt not available${NC}"
            fi
            UPDATE_CACHE_TIME=0
            updates_refresh_cache
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            updates_menu
            return 0
            ;;
        n)
            if command -v npm >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating npm globals...${NC}"
                npm -g update
            else
                echo -e "${YELLOW}npm not available${NC}"
            fi
            UPDATE_CACHE_TIME=0
            updates_refresh_cache
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            updates_menu
            return 0
            ;;
        p)
            if command -v pnpm >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating pnpm globals...${NC}"
                pnpm -g update
            else
                echo -e "${YELLOW}pnpm not available${NC}"
            fi
            UPDATE_CACHE_TIME=0
            updates_refresh_cache
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            updates_menu
            return 0
            ;;
        i)
            if command -v python3 >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating pip packages...${NC}"
                python3 -m pip list --outdated --format=freeze 2>/dev/null | cut -d= -f1 | \
                    xargs -n1 python3 -m pip install -U 2>/dev/null || true
            elif command -v pip >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating pip packages...${NC}"
                pip list --outdated --format=freeze 2>/dev/null | cut -d= -f1 | \
                    xargs -n1 pip install -U 2>/dev/null || true
            else
                echo -e "${YELLOW}pip not available${NC}"
            fi
            UPDATE_CACHE_TIME=0
            updates_refresh_cache
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            updates_menu
            return 0
            ;;
        r)
            if command -v rustup >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating rustup toolchains...${NC}"
                rustup update
            else
                echo -e "${YELLOW}rustup not available${NC}"
            fi
            UPDATE_CACHE_TIME=0
            updates_refresh_cache
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            updates_menu
            return 0
            ;;
        u)
            echo -e "${YELLOW}This will run system and global package updates.${NC}"
            if ! ui_confirm "Proceed with Update All?"; then
                echo -e "${BLUE}Cancelled${NC}"
                return 0
            fi

            if command -v apt >/dev/null 2>&1; then
                if sudo -n true 2>/dev/null; then
                    echo -e "${GREEN}🔧 Updating apt...${NC}"
                    sudo apt update && sudo apt upgrade -y
                else
                    echo -e "${YELLOW}⚠ apt needs sudo — skipped${NC}"
                fi
            fi

            if command -v npm >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating npm globals...${NC}"
                npm -g update
            fi

            if command -v pnpm >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating pnpm globals...${NC}"
                pnpm -g update
            fi

            if command -v python3 >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating pip packages...${NC}"
                python3 -m pip list --outdated --format=freeze 2>/dev/null | cut -d= -f1 | \
                    xargs -n1 python3 -m pip install -U 2>/dev/null || true
            elif command -v pip >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating pip packages...${NC}"
                pip list --outdated --format=freeze 2>/dev/null | cut -d= -f1 | \
                    xargs -n1 pip install -U 2>/dev/null || true
            fi

            if command -v rustup >/dev/null 2>&1; then
                echo -e "${GREEN}🔧 Updating rustup toolchains...${NC}"
                rustup update
            fi

            echo -e "${GREEN}✅ Updates complete${NC}"
            UPDATE_CACHE_TIME=0
            updates_refresh_cache
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            ;;
        x|q)
            ui_return_back
            return 0
            ;;
        *)
            ;;
    esac
}

