# ============================================================================
# PM2 DATA CACHING (Performance Optimization)
# ============================================================================

# Global cache variables
PM2_DATA_CACHE=""
PM2_DATA_CACHE_TIME=0
PM2_DATA_CACHE_VALID=false

# -----------------------------------------------------------------------------
# get_pm2_data_cached - Fetch and cache all PM2 application data
#
# Description:
#   Retrieves all PM2 app data in a single call and caches the results.
#   Uses jq for JSON parsing (falls back to python3).
#   Cache is valid for SHIPGLOWS_PM2_CACHE_TTL seconds (default: 5).
#
# Arguments:
#   None
#
# Returns:
#   0 - Success
#   1 - PM2 not installed or error
#
# Outputs:
#   name|status|port|cwd for each PM2 app (one per line)
#
# Cache Behavior:
#   - Returns cached data if age < TTL
#   - Fetches fresh data if cache expired
#   - Global variables: PM2_DATA_CACHE, PM2_DATA_CACHE_TIME
#
# Example:
#   get_pm2_data_cached
# -----------------------------------------------------------------------------
pm2_data_load() {
    local __sgdv_pm2_data_target="$1"
    local __sgdv_pm2_data_now __sgdv_pm2_data_age __sgdv_pm2_data_ttl="${SHIPGLOWS_PM2_CACHE_TTL:-5}"
    __sgdv_pm2_data_now=$(date +%s)
    __sgdv_pm2_data_age=$((__sgdv_pm2_data_now - PM2_DATA_CACHE_TIME))
    [[ "$__sgdv_pm2_data_ttl" =~ ^[0-9]+$ ]] || __sgdv_pm2_data_ttl=5

    if [ "${SHIPGLOWS_PM2_CACHE_ENABLED:-true}" = "true" ] && [ "$PM2_DATA_CACHE_VALID" = "true" ] && [ "$__sgdv_pm2_data_age" -lt "$__sgdv_pm2_data_ttl" ]; then
        log DEBUG "Using cached PM2 data (age: ${__sgdv_pm2_data_age}s)"
        _shipglows_assign "$__sgdv_pm2_data_target" "$PM2_DATA_CACHE"
        return $?
    fi

    log DEBUG "Fetching fresh PM2 data"
    if ! command -v pm2 >/dev/null 2>&1; then
        log WARNING "PM2 not installed"
        return 1
    fi

    local __sgdv_pm2_data_json __sgdv_pm2_data_parsed=""
    if ! __sgdv_pm2_data_json=$(pm2 jlist 2>/dev/null); then
        log WARNING "PM2 application snapshot unavailable"
        return 1
    fi

    if [ "${SHIPGLOWS_PREFER_JQ:-true}" = "true" ] && command -v jq >/dev/null 2>&1; then
        if ! __sgdv_pm2_data_parsed=$(printf '%s' "$__sgdv_pm2_data_json" | jq -r '.[] | "\(.name)|\(.pm2_env.status // "unknown")|\(.pm2_env.env.PORT // "")|\(.pm2_env.pm_cwd // "")"' 2>/dev/null); then
            log WARNING "PM2 returned invalid JSON"
            return 1
        fi
    elif command -v python3 >/dev/null 2>&1; then
        if ! __sgdv_pm2_data_parsed=$(printf '%s' "$__sgdv_pm2_data_json" | python3 -c "
import sys, json
try:
    apps = json.load(sys.stdin)
    for app in apps:
        name = app.get('name', '')
        status = app.get('pm2_env', {}).get('status', 'unknown')
        port = app.get('pm2_env', {}).get('env', {}).get('PORT', '')
        cwd = app.get('pm2_env', {}).get('pm_cwd', '')
        print(f'{name}|{status}|{port}|{cwd}')
except Exception as e:
    import sys
    print(f'ERROR: {e}', file=sys.stderr)
    sys.exit(1)
" 2>/dev/null); then
            log WARNING "PM2 returned invalid JSON"
            return 1
        fi
    else
        log ERROR "No JSON parser available (jq or python3 required)"
        return 1
    fi

    PM2_DATA_CACHE="$__sgdv_pm2_data_parsed"
    PM2_DATA_CACHE_TIME=$__sgdv_pm2_data_now
    PM2_DATA_CACHE_VALID=true
    _shipglows_assign "$__sgdv_pm2_data_target" "$PM2_DATA_CACHE"
}

# Description:
#   Compatibility stdout wrapper around parent-shell pm2_data_load().
get_pm2_data_cached() {
    local data=""
    pm2_data_load data || return 1
    [ -n "$data" ] && printf '%s\n' "$data"
    return 0
}

# -----------------------------------------------------------------------------
# invalidate_pm2_cache - Clear PM2 data cache
#
# Description:
#   Invalidates the PM2 data cache to force a fresh fetch on next access.
#   Should be called after any PM2 state changes (start, stop, delete).
#
# Arguments:
#   None
#
# Returns:
#   0 - Always succeeds
#
# Example:
#   pm2 start app.js
#   invalidate_pm2_cache
# -----------------------------------------------------------------------------
invalidate_pm2_cache() {
    log DEBUG "Invalidating PM2 cache"
    PM2_DATA_CACHE=""
    PM2_DATA_CACHE_TIME=0
    PM2_DATA_CACHE_VALID=false
    invalidate_environment_index_cache
}

invalidate_after_pm2_mutation() {
    invalidate_pm2_cache
    invalidate_registry_cache 2>/dev/null || true
    # Notify a local tunnel watcher without requiring it to poll aggressively.
    # The append-only signal contains no secrets and is safe to miss because
    # the watcher refreshes the complete port snapshot after receiving it.
    local tunnel_event_file="${SHIPGLOWS_TUNNEL_EVENT_FILE:-$SHIPGLOWS_STATE_DIR/tunnel-events.log}"
    mkdir -p "$(dirname "$tunnel_event_file")" 2>/dev/null || true
    printf '%s\n' "${EPOCHREALTIME:-$(date +%s)}" >> "$tunnel_event_file" 2>/dev/null || true
}

ENV_LIST_CACHE=""
ENV_LIST_CACHE_TIME=0
: "${SHIPGLOWS_LIST_CACHE_TTL:=5}"

HOME_FOLDERS_CACHE=""
HOME_FOLDERS_CACHE_DIR=""
HOME_FOLDERS_CACHE_TIME=0
: "${SHIPGLOWS_LIST_CACHE_TTL:=5}"

invalidate_env_list_cache() {
    log DEBUG "Invalidating env list cache"
    ENV_LIST_CACHE=""
    ENV_LIST_CACHE_TIME=0
}

invalidate_home_folders_cache() {
    log DEBUG "Invalidating home folders cache"
    HOME_FOLDERS_CACHE=""
    HOME_FOLDERS_CACHE_TIME=0
}

# -----------------------------------------------------------------------------
# get_pm2_app_data - Extract specific PM2 app data from cache
#
# Description:
#   Retrieves a specific field for a PM2 app from the cached data.
#
# Arguments:
#   $1 - App name
#   $2 - Field to retrieve: "status", "port", "cwd", or empty for all
#
# Returns:
#   0 - App found
#   1 - App not found or cache empty
#
# Outputs:
#   Requested field value(s)
#
# Example:
#   port=$(get_pm2_app_data "myapp" "port")
# -----------------------------------------------------------------------------
get_pm2_app_data() {
    local result=""
    pm2_app_data_load result "$1" "$2" || return 1
    printf '%s\n' "$result"
}

pm2_app_data_load() {
    local __sgdv_pm2_app_target="$1"
    local __sgdv_pm2_app_name="$2"
    local __sgdv_pm2_app_field="$3"  # status, port, or cwd

    local __sgdv_pm2_app_data=""
    pm2_data_load __sgdv_pm2_app_data || return 1
    if [ -z "$__sgdv_pm2_app_data" ]; then
        return 1
    fi

    local __sgdv_pm2_app_row_name __sgdv_pm2_app_status __sgdv_pm2_app_port __sgdv_pm2_app_cwd
    while IFS='|' read -r __sgdv_pm2_app_row_name __sgdv_pm2_app_status __sgdv_pm2_app_port __sgdv_pm2_app_cwd; do
        if [ "$__sgdv_pm2_app_row_name" = "$__sgdv_pm2_app_name" ]; then
            case "$__sgdv_pm2_app_field" in
                status) _shipglows_assign "$__sgdv_pm2_app_target" "$__sgdv_pm2_app_status" ;;
                port) _shipglows_assign "$__sgdv_pm2_app_target" "$__sgdv_pm2_app_port" ;;
                cwd) _shipglows_assign "$__sgdv_pm2_app_target" "$__sgdv_pm2_app_cwd" ;;
                *) _shipglows_assign "$__sgdv_pm2_app_target" "$__sgdv_pm2_app_status|$__sgdv_pm2_app_port|$__sgdv_pm2_app_cwd" ;;
            esac
            return $?
        fi
    done <<< "$__sgdv_pm2_app_data"
    return 1
}

list_pm2_app_names() {
    local data="" name status port cwd
    pm2_data_load data 2>/dev/null || return 1
    while IFS='|' read -r name status port cwd; do
        [ -n "$name" ] && printf '%s\n' "$name"
    done <<< "$data"
}

pm2_app_exists_by_name() {
    local app_name="$1"
    [ -z "$app_name" ] && return 1
    local data="" name status port cwd
    pm2_data_load data 2>/dev/null || return 1
    while IFS='|' read -r name status port cwd; do
        [ "$name" = "$app_name" ] && return 0
    done <<< "$data"
    return 1
}

pm2_daemon_pid() {
    pgrep -u "$(id -u)" -f 'PM2 v[0-9.]+: God Daemon' 2>/dev/null | head -n 1
}

pm2_has_apps() {
    local data=""
    pm2_data_load data 2>/dev/null || return 1
    [ -n "$data" ]
}

pm2_has_running_apps() {
    local data="" name status port cwd
    pm2_data_load data 2>/dev/null || return 1
    while IFS='|' read -r name status port cwd; do
        case "$status" in online|launching) return 0 ;; esac
    done <<< "$data"
    return 1
}

stop_empty_pm2_daemon() {
    local pid
    pid=$(pm2_daemon_pid)

    if [ -z "$pid" ]; then
        echo -e "${GREEN}No PM2 daemon is running for this user.${NC}"
        return 0
    fi

    if pm2_has_running_apps; then
        echo -e "${YELLOW}PM2 apps are running; refusing to stop the PM2 daemon from this cleanup action.${NC}"
        return 1
    fi

    echo -e "${YELLOW}PM2 daemon is running with no registered apps.${NC}"
    if ! ui_confirm "Stop the empty PM2 daemon now?"; then
        echo -e "${BLUE}Skipped.${NC}"
        return 0
    fi

    pm2 kill >/dev/null 2>&1 || true
    invalidate_after_pm2_mutation
    echo -e "${GREEN}Stopped empty PM2 daemon.${NC}"
}

get_pm2_status_by_name() {
    local app_name="$1"
    local status

    if [ -z "$app_name" ]; then
        echo "not-found"
        return 1
    fi

    pm2_app_data_load status "$app_name" "status" || status=""
    if [ -n "$status" ]; then
        echo "$status"
        return 0
    fi

    echo "not-found"
    return 1
}

stop_targets_load() {
    local __sgdv_stop_target="$1" __sgdv_stop_envs="" __sgdv_stop_pm2="" __sgdv_stop_output=""
    local __sgdv_stop_item __sgdv_stop_status __sgdv_stop_port __sgdv_stop_cwd
    environment_names_load __sgdv_stop_envs 2>/dev/null || __sgdv_stop_envs=""
    pm2_data_load __sgdv_stop_pm2 2>/dev/null || __sgdv_stop_pm2=""
    declare -A __sgdv_stop_seen=()
    while IFS= read -r __sgdv_stop_item; do
        [ -n "$__sgdv_stop_item" ] || continue
        if [ -z "${__sgdv_stop_seen[$__sgdv_stop_item]+x}" ]; then
            [ -n "$__sgdv_stop_output" ] && __sgdv_stop_output+=$'\n'
            __sgdv_stop_output+="$__sgdv_stop_item"
            __sgdv_stop_seen[$__sgdv_stop_item]=1
        fi
    done <<< "$__sgdv_stop_envs"
    while IFS='|' read -r __sgdv_stop_item __sgdv_stop_status __sgdv_stop_port __sgdv_stop_cwd; do
        [ -n "$__sgdv_stop_item" ] || continue
        if [ -z "${__sgdv_stop_seen[$__sgdv_stop_item]+x}" ]; then
            [ -n "$__sgdv_stop_output" ] && __sgdv_stop_output+=$'\n'
            __sgdv_stop_output+="$__sgdv_stop_item"
            __sgdv_stop_seen[$__sgdv_stop_item]=1
        fi
    done <<< "$__sgdv_stop_pm2"
    _shipglows_assign "$__sgdv_stop_target" "$__sgdv_stop_output"
}

list_all_stop_targets() {
    local targets=""
    stop_targets_load targets || return 1
    [ -n "$targets" ] && printf '%s\n' "$targets"
    return 0
}

pm2_stop_app_by_name() {
    local app_name="$1"

    if [ -z "$app_name" ]; then
        error "PM2 app name is required"
        return 1
    fi

    if ! command -v pm2 >/dev/null 2>&1; then
        error "PM2 is not installed"
        return 1
    fi

    if pm2 stop "$app_name" 2>/dev/null; then
        pm2 save --force >/dev/null 2>&1
        invalidate_after_pm2_mutation
        success "Projet $app_name arrêté"
        log INFO "Stopped PM2 app: $app_name"
        return 0
    fi

    if pm2_app_exists_by_name "$app_name"; then
        info "Projet $app_name n'est pas en cours d'exécution"
        pm2 save --force >/dev/null 2>&1
        invalidate_pm2_cache
        log DEBUG "PM2 app $app_name exists but was not running"
        return 0
    fi

    info "Projet $app_name n'est pas en cours d'exécution"
    invalidate_pm2_cache
    log DEBUG "PM2 app $app_name does not exist; stop treated as idempotent"
    return 0
}

# ============================================================================
# PORT MANAGEMENT FUNCTIONS
# ============================================================================

# -----------------------------------------------------------------------------
# is_port_in_use - Check if a TCP port is currently in use
#
# Description:
#   Uses ss command to check if a port is listening.
#
# Arguments:
#   $1 - Port number to check
#
# Returns:
#   0 - Port is in use
#   1 - Port is available
#
# Example:
#   if is_port_in_use 3000; then
#       echo "Port 3000 is busy"
#   fi
# -----------------------------------------------------------------------------
__SS_CACHE_DATA=""
__SS_CACHE_TS=0
__SS_CACHE_TTL=2

_ss_refresh_cache() {
    local now
    now=$(date +%s)
    if [ $((now - __SS_CACHE_TS)) -lt "$__SS_CACHE_TTL" ] && [ -n "$__SS_CACHE_DATA" ]; then
        return 0
    fi
    __SS_CACHE_DATA=$(ss -ltn 2>/dev/null)
    __SS_CACHE_TS=$now
}

is_port_in_use() {
    local port=$1
    _ss_refresh_cache
    echo "$__SS_CACHE_DATA" | awk '{print $4}' | grep -E "[:.]${port}$" >/dev/null 2>&1
}

# Get all ports used by PM2 apps (even stopped ones) - OPTIMIZED
get_all_pm2_ports() {
    local ports=""
    pm2_ports_load ports || return 0
    [ -n "$ports" ] && printf '%s ' "$ports"
    return 0
}

pm2_ports_load() {
    local __sgdv_pm2_ports_target="$1"
    if ! command -v pm2 >/dev/null 2>&1; then
        _shipglows_assign "$__sgdv_pm2_ports_target" ""
        return 0
    fi

    local __sgdv_pm2_ports_data=""
    pm2_data_load __sgdv_pm2_ports_data || {
        _shipglows_assign "$__sgdv_pm2_ports_target" ""
        return 0
    }
    if [ -z "$__sgdv_pm2_ports_data" ]; then
        _shipglows_assign "$__sgdv_pm2_ports_target" ""
        return 0
    fi

    local __sgdv_pm2_ports_name __sgdv_pm2_ports_status __sgdv_pm2_ports_port __sgdv_pm2_ports_cwd
    local __sgdv_pm2_ports_output=""
    while IFS='|' read -r __sgdv_pm2_ports_name __sgdv_pm2_ports_status __sgdv_pm2_ports_port __sgdv_pm2_ports_cwd; do
        if [ -n "$__sgdv_pm2_ports_port" ]; then
            [ -n "$__sgdv_pm2_ports_output" ] && __sgdv_pm2_ports_output+=" "
            __sgdv_pm2_ports_output+="$__sgdv_pm2_ports_port"
        fi
    done <<< "$__sgdv_pm2_ports_data"
    _shipglows_assign "$__sgdv_pm2_ports_target" "$__sgdv_pm2_ports_output"
}

# -----------------------------------------------------------------------------
# find_available_port - Find next available port in range
#
# Description:
#   Searches for an available port starting from base_port.
#   Checks both active ports (via ss) and PM2-assigned ports.
#
# Arguments:
#   $1 - Base port to start search (default: SHIPGLOWS_PORT_RANGE_START)
#
# Returns:
#   0 - Available port found
#   1 - No available port in range
#
# Outputs:
#   Available port number to stdout
#
# Notes:
#   - Searches up to SHIPGLOWS_PORT_MAX_ATTEMPTS ports
#   - Avoids race conditions by checking both active and reserved ports
#
# Example:
#   port=$(find_available_port 3000)
# -----------------------------------------------------------------------------
find_available_port() {
    local base_port=${1:-$SHIPGLOWS_PORT_RANGE_START}
    local max_range=$SHIPGLOWS_PORT_MAX_ATTEMPTS
    local port=$base_port

    # Get all ports already assigned in PM2 (atomic read)
    local pm2_ports=""
    pm2_ports_load pm2_ports

    # Search for available port
    while [ $((port - base_port)) -lt $max_range ]; do
        # Double-check: not in use AND not already assigned in PM2
        # This reduces race condition window
        if ! is_port_in_use $port && ! echo "$pm2_ports" | grep -q "\<$port\>"; then
            # Final verification before returning
            if ! is_port_in_use $port; then
                echo $port
                log DEBUG "Found available port: $port"
                return 0
            fi
        fi
        port=$((port + 1))
    done

    error "Impossible de trouver un port disponible après $max_range tentatives"
    log ERROR "Port exhaustion: no ports available in range $base_port-$((base_port + max_range))"
    return 1
}

# Get project status from PM2 - OPTIMIZED
get_pm2_status() {
    local status="" rc=0
    pm2_status_load status "$1" || rc=$?
    [ -n "$status" ] && printf '%s\n' "$status"
    return "$rc"
}

pm2_status_load() {
    local __sgdv_pm2_status_target="$1"
    local __sgdv_pm2_status_identifier="$2"
    local __sgdv_pm2_status_project_dir="" __sgdv_pm2_status_root="" __sgdv_pm2_status_env_name=""
    if [[ "$__sgdv_pm2_status_identifier" == /* ]]; then
        resolve_project_paths_into __sgdv_pm2_status_root __sgdv_pm2_status_project_dir "$__sgdv_pm2_status_identifier" || __sgdv_pm2_status_project_dir=""
        [ -n "$__sgdv_pm2_status_project_dir" ] || { _shipglows_assign "$__sgdv_pm2_status_target" "not-found"; return 1; }
        resolve_environment_pm2_name_into __sgdv_pm2_status_env_name "$__sgdv_pm2_status_root" "$__sgdv_pm2_status_project_dir" || return 1
    else
        __sgdv_pm2_status_env_name="$__sgdv_pm2_status_identifier"
    fi

    if ! command -v pm2 >/dev/null 2>&1; then
        _shipglows_assign "$__sgdv_pm2_status_target" "pm2-not-installed"
        return 1
    fi

    # Use cached data
    local __sgdv_pm2_status_value=""
    pm2_app_data_load __sgdv_pm2_status_value "$__sgdv_pm2_status_env_name" "status" || __sgdv_pm2_status_value=""

    if [ -n "$__sgdv_pm2_status_value" ]; then
        _shipglows_assign "$__sgdv_pm2_status_target" "$__sgdv_pm2_status_value"
        return 0
    else
        _shipglows_assign "$__sgdv_pm2_status_target" "not_found"
        return 0
    fi
}

# Get project directory path


# Get port from PM2 env vars for a project - OPTIMIZED
get_port_from_pm2() {
    local port=""
    pm2_port_load port "$1" || return 1
    printf '%s\n' "$port"
}

pm2_port_load() {
    local __sgdv_pm2_port_target="$1"
    local __sgdv_pm2_port_identifier="$2"
    local __sgdv_pm2_port_project_dir="" __sgdv_pm2_port_root="" __sgdv_pm2_port_env_name=""
    if [[ "$__sgdv_pm2_port_identifier" == /* ]]; then
        resolve_project_paths_into __sgdv_pm2_port_root __sgdv_pm2_port_project_dir "$__sgdv_pm2_port_identifier" || __sgdv_pm2_port_project_dir=""
        [ -n "$__sgdv_pm2_port_project_dir" ] || return 1
        resolve_environment_pm2_name_into __sgdv_pm2_port_env_name "$__sgdv_pm2_port_root" "$__sgdv_pm2_port_project_dir" || return 1
    else
        __sgdv_pm2_port_env_name="$__sgdv_pm2_port_identifier"
    fi

    if ! command -v pm2 >/dev/null 2>&1; then
        return 1
    fi

    # Use cached data
    local __sgdv_pm2_port_value=""
    pm2_app_data_load __sgdv_pm2_port_value "$__sgdv_pm2_port_env_name" "port" || __sgdv_pm2_port_value=""

    if [ -n "$__sgdv_pm2_port_value" ]; then
        _shipglows_assign "$__sgdv_pm2_port_target" "$__sgdv_pm2_port_value"
        return 0
    fi

    return 1
}


# -----------------------------------------------------------------------------
# resolve_project_path - Resolve project directory from identifier
#
# Description:
#   Converts an environment name or path to an absolute project directory.
#   Searches for .flox directory to confirm valid project.
#
# Arguments:
#   $1 - Environment name or absolute path
#
# Returns:
#   0 - Project found
#   1 - Project not found
#
# Outputs:
#   Absolute path to project directory
#
# Search Strategy:
#   1. If absolute path with .flox, return as-is
#   2. Search PROJECTS_DIR for matching name with .flox
#
# Example:
#   path=$(resolve_project_path "myapp")
#   path=$(resolve_project_path "/root/myapp")
# -----------------------------------------------------------------------------
RESOLVE_PATH_CACHE=""
RESOLVE_PATH_CACHE_TIME=0
: "${RESOLVE_PATH_CACHE_TTL:=5}"
ENV_INDEX_CACHE=""
ENV_INDEX_CACHE_LOADED=false
ENV_INDEX_CACHE_FINGERPRINT=""
ENV_INDEX_CACHE_CHECKED_SECONDS=0

invalidate_path_cache() {
    invalidate_environment_index_cache
    invalidate_registry_cache 2>/dev/null || true
}

environment_index_load() {
    local __sgdv_env_index_target="$1"
    local __sgdv_env_index_fingerprint="" __sgdv_env_index_ttl="$SHIPGLOWS_REGISTRY_CACHE_TTL"
    [[ "$__sgdv_env_index_ttl" =~ ^[0-9]+$ ]] || __sgdv_env_index_ttl=300
    if [ -f "$SHIPGLOWS_REGISTRY" ]; then
        __sgdv_env_index_fingerprint=$(stat -c '%Y:%s:%i' "$SHIPGLOWS_REGISTRY" 2>/dev/null || true)
    fi
    if [ "$ENV_INDEX_CACHE_LOADED" = "true" ] && [ ! -e "$SHIPGLOWS_REGISTRY_INVALIDATED_FILE" ] && [ -n "$__sgdv_env_index_fingerprint" ] && [ "$__sgdv_env_index_fingerprint" = "$ENV_INDEX_CACHE_FINGERPRINT" ] && [ $((SECONDS - ENV_INDEX_CACHE_CHECKED_SECONDS)) -lt "$__sgdv_env_index_ttl" ]; then
        _shipglows_assign "$__sgdv_env_index_target" "$ENV_INDEX_CACHE"
        return $?
    fi

    ensure_registry || return 1
    local __sgdv_env_index_data="" __sgdv_env_index_line
    while IFS= read -r __sgdv_env_index_line || [ -n "$__sgdv_env_index_line" ]; do
        [ -n "$__sgdv_env_index_line" ] || continue
        if [ -n "$__sgdv_env_index_data" ]; then
            __sgdv_env_index_data+=$'\n'
        fi
        __sgdv_env_index_data+="$__sgdv_env_index_line"
    done < "$SHIPGLOWS_REGISTRY"
    ENV_INDEX_CACHE="$__sgdv_env_index_data"
    ENV_INDEX_CACHE_LOADED=true
    ENV_INDEX_CACHE_FINGERPRINT=$(stat -c '%Y:%s:%i' "$SHIPGLOWS_REGISTRY" 2>/dev/null || true)
    ENV_INDEX_CACHE_CHECKED_SECONDS=$SECONDS
    _shipglows_assign "$__sgdv_env_index_target" "$ENV_INDEX_CACHE"
}

environment_names_load() {
    local __sgdv_env_names_target="$1" __sgdv_env_names_index="" __sgdv_env_names_output=""
    local __sgdv_env_names_name __sgdv_env_names_status __sgdv_env_names_port __sgdv_env_names_root __sgdv_env_names_launch
    environment_index_load __sgdv_env_names_index || return 1
    while IFS='|' read -r __sgdv_env_names_name __sgdv_env_names_status __sgdv_env_names_port __sgdv_env_names_root __sgdv_env_names_launch; do
        [ -n "$__sgdv_env_names_name" ] || continue
        [ -n "$__sgdv_env_names_output" ] && __sgdv_env_names_output+=$'\n'
        __sgdv_env_names_output+="$__sgdv_env_names_name"
    done <<< "$__sgdv_env_names_index"
    _shipglows_assign "$__sgdv_env_names_target" "$__sgdv_env_names_output"
}

environment_identifiers_load() {
    local __sgdv_env_ids_target="$1" __sgdv_env_ids_index="" __sgdv_env_ids_output=""
    local __sgdv_env_ids_name __sgdv_env_ids_status __sgdv_env_ids_port __sgdv_env_ids_root __sgdv_env_ids_launch
    environment_index_load __sgdv_env_ids_index || return 1
    declare -A __sgdv_env_ids_seen=()
    while IFS='|' read -r __sgdv_env_ids_name __sgdv_env_ids_status __sgdv_env_ids_port __sgdv_env_ids_root __sgdv_env_ids_launch; do
        [ -n "$__sgdv_env_ids_name" ] || continue
        [ -n "$__sgdv_env_ids_launch" ] || __sgdv_env_ids_launch="$__sgdv_env_ids_root"
        if [ -z "${__sgdv_env_ids_seen[$__sgdv_env_ids_name]+x}" ]; then
            [ -n "$__sgdv_env_ids_output" ] && __sgdv_env_ids_output+=$'\n'
            __sgdv_env_ids_output+="$__sgdv_env_ids_name"
            __sgdv_env_ids_seen[$__sgdv_env_ids_name]=1
        fi
        if [ -n "$__sgdv_env_ids_root" ] && [ -z "${__sgdv_env_ids_seen[$__sgdv_env_ids_root]+x}" ]; then
            [ -n "$__sgdv_env_ids_output" ] && __sgdv_env_ids_output+=$'\n'
            __sgdv_env_ids_output+="$__sgdv_env_ids_root"
            __sgdv_env_ids_seen[$__sgdv_env_ids_root]=1
        fi
        if [ -n "$__sgdv_env_ids_launch" ] && [ -z "${__sgdv_env_ids_seen[$__sgdv_env_ids_launch]+x}" ]; then
            [ -n "$__sgdv_env_ids_output" ] && __sgdv_env_ids_output+=$'\n'
            __sgdv_env_ids_output+="$__sgdv_env_ids_launch"
            __sgdv_env_ids_seen[$__sgdv_env_ids_launch]=1
        fi
    done <<< "$__sgdv_env_ids_index"
    _shipglows_assign "$__sgdv_env_ids_target" "$__sgdv_env_ids_output"
}

resolve_project_paths_into() {
    local __sgdv_resolve_root_target="$1" __sgdv_resolve_launch_target="$2" __sgdv_resolve_identifier="$3"
    local __sgdv_resolve_index="" __sgdv_resolve_name __sgdv_resolve_status __sgdv_resolve_port
    local __sgdv_resolve_root __sgdv_resolve_launch __sgdv_resolve_root_match="" __sgdv_resolve_root_count=0
    environment_index_load __sgdv_resolve_index || return 1
    while IFS='|' read -r __sgdv_resolve_name __sgdv_resolve_status __sgdv_resolve_port __sgdv_resolve_root __sgdv_resolve_launch; do
        [ -n "$__sgdv_resolve_launch" ] || __sgdv_resolve_launch="$__sgdv_resolve_root"
        if [ "$__sgdv_resolve_name" = "$__sgdv_resolve_identifier" ] || \
           [ "$__sgdv_resolve_launch" = "$__sgdv_resolve_identifier" ]; then
            _shipglows_assign "$__sgdv_resolve_root_target" "$__sgdv_resolve_root" || return 1
            _shipglows_assign "$__sgdv_resolve_launch_target" "$__sgdv_resolve_launch"
            return $?
        fi
        if [ "$__sgdv_resolve_root" = "$__sgdv_resolve_identifier" ]; then
            __sgdv_resolve_root_match="$__sgdv_resolve_launch"
            __sgdv_resolve_root_count=$((__sgdv_resolve_root_count + 1))
        fi
    done <<< "$__sgdv_resolve_index"

    if [ "$__sgdv_resolve_root_count" -eq 1 ]; then
        _shipglows_assign "$__sgdv_resolve_root_target" "$__sgdv_resolve_identifier" || return 1
        _shipglows_assign "$__sgdv_resolve_launch_target" "$__sgdv_resolve_root_match"
        return $?
    fi
    [ "$__sgdv_resolve_root_count" -eq 0 ] || return 2

    # A newly created absolute Flox environment can be resolved before the
    # cached registry refreshes, but it must still have one unambiguous app.
    if [[ "$__sgdv_resolve_identifier" == /* && -d "$__sgdv_resolve_identifier/.flox" ]]; then
        __sgdv_resolve_launch=""
        resolve_flox_launch_path_into __sgdv_resolve_launch "$__sgdv_resolve_identifier" || return 1
        _shipglows_assign "$__sgdv_resolve_root_target" "$__sgdv_resolve_identifier" || return 1
        _shipglows_assign "$__sgdv_resolve_launch_target" "$__sgdv_resolve_launch"
        return $?
    fi

    return 1
}

resolve_project_path_into() {
    local target="$1" identifier="$2" environment_root="" launch_path=""
    resolve_project_paths_into environment_root launch_path "$identifier" || return 1
    _shipglows_assign "$target" "$environment_root"
}

resolve_project_launch_path_into() {
    local target="$1" identifier="$2" environment_root="" launch_path=""
    resolve_project_paths_into environment_root launch_path "$identifier" || return 1
    _shipglows_assign "$target" "$launch_path"
}

# Description:
#   Compatibility stdout wrapper around parent-shell path resolution.
resolve_project_path() {
    local path=""
    resolve_project_path_into path "$1" || return 1
    printf '%s\n' "$path"
}

# Return a collision-resistant PM2 name for a project directory.
derive_pm2_app_name() {
    local project_dir="${1%/}"
    local role parent candidate project_root

    [ -n "$project_dir" ] || return 1
    role=$(basename "$project_dir")

    case "$role" in
        app|site|lab|worker)
            local found_root=false
            project_root=$(dirname "$project_dir")
            while [ -n "$project_root" ] && [ "$project_root" != "/" ] && [ "$project_root" != "." ]; do
                if [ -d "$project_root/.git" ] || \
                   [ -f "$project_root/package.json" ] || \
                   [ -f "$project_root/pubspec.yaml" ] || \
                   [ -f "$project_root/requirements.txt" ] || \
                   [ -f "$project_root/Cargo.toml" ] || \
                   [ -f "$project_root/go.mod" ]; then
                    found_root=true
                    break
                fi
                project_root=$(dirname "$project_root")
            done
            if [ "$found_root" = "false" ]; then
                project_root=$(dirname "$project_dir")
            fi
            parent=$(basename "$project_root")
            [ -n "$parent" ] && [ "$parent" != "." ] && [ "$parent" != "/" ] || return 1
            parent="${parent%_$role}"
            printf '%s_%s\n' "$parent" "$role"
            ;;
        *)
            printf '%s\n' "$role"
            ;;
    esac
}

# Resolve a running PM2 identity during the environment-root/launch-path
# migration. A legacy root-derived name is accepted only when PM2 confirms the
# exact old cwd, so an unrelated process with the same basename is untouched.
resolve_environment_pm2_name_into() {
    local target="$1" environment_root="$2" launch_path="$3"
    local canonical_name legacy_name legacy_cwd=""
    canonical_name=$(derive_pm2_app_name "$launch_path") || return 1
    if pm2_app_exists_by_name "$canonical_name"; then
        _shipglows_assign "$target" "$canonical_name"
        return $?
    fi

    legacy_name=$(derive_pm2_app_name "$environment_root") || legacy_name=""
    if [ -n "$legacy_name" ] && [ "$legacy_name" != "$canonical_name" ] && pm2_app_exists_by_name "$legacy_name"; then
        pm2_app_data_load legacy_cwd "$legacy_name" "cwd" 2>/dev/null || legacy_cwd=""
        if [ "$legacy_cwd" = "$environment_root" ]; then
            _shipglows_assign "$target" "$legacy_name"
            return $?
        fi
    fi

    _shipglows_assign "$target" "$canonical_name"
}

# List all environments (projects with Flox env)
list_all_environments() {
    local names=""
    environment_names_load names || return 1
    [ -n "$names" ] && printf '%s\n' "$names"
    return 0
}

# List all environment identifiers (for menu selection)
list_all_environment_identifiers() {
    local identifiers=""
    environment_identifiers_load identifiers || return 1
    [ -n "$identifiers" ] && printf '%s\n' "$identifiers"
    return 0
}

home_folders_load() {
    local __sgdv_home_target="$1" __sgdv_home_dir="${2:-$HOME}"
    local __sgdv_home_now
    __sgdv_home_now=$(date +%s)

    if [ "${SHIPGLOWS_ENV_LIST_CACHE_ENABLED:-true}" = "true" ] && [ $((__sgdv_home_now - HOME_FOLDERS_CACHE_TIME)) -lt "${SHIPGLOWS_LIST_CACHE_TTL:-5}" ] && [ -n "$HOME_FOLDERS_CACHE" ] && [ "${HOME_FOLDERS_CACHE_DIR:-}" = "$__sgdv_home_dir" ]; then
        log DEBUG "Using cached home folders (age: $((__sgdv_home_now - HOME_FOLDERS_CACHE_TIME))s)"
        _shipglows_assign "$__sgdv_home_target" "$HOME_FOLDERS_CACHE"
        return $?
    fi

    HOME_FOLDERS_CACHE=$(find "$__sgdv_home_dir" -maxdepth 1 -mindepth 1 -type d ! -name ".*" ! -path "$__sgdv_home_dir" 2>/dev/null | sort)
    HOME_FOLDERS_CACHE_DIR="$__sgdv_home_dir"
    HOME_FOLDERS_CACHE_TIME=$__sgdv_home_now
    _shipglows_assign "$__sgdv_home_target" "$HOME_FOLDERS_CACHE"
}

list_home_folders() {
    local folders=""
    home_folders_load folders "${1:-$HOME}" || return 1
    [ -n "$folders" ] && printf '%s\n' "$folders"
    return 0
}

