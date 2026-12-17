
shipglows_cli_migrate_state() {
    local new_dir="${SHIPGLOWS_STATE_DIR:-$HOME/.shipglows}"
    local legacy_dir="${SHIPGLOWS_LEGACY_STATE_DIR:-$HOME/.shipglows}"

    mkdir -p "$new_dir" 2>/dev/null || return 1
    chmod 700 "$new_dir" 2>/dev/null || true
    [ -d "$legacy_dir" ] || return 0
    [ "$legacy_dir" = "$new_dir" ] && return 0

    local path
    for path in \
        "secrets" \
        "envs.reg" \
        "flutter-web-sessions.tsv" \
        "session/session_id" \
        "runtime" \
        "logs" \
        "menu-status.cache" \
        "menu-status.lock"
    do
        if [ ! -e "$new_dir/$path" ] && [ -e "$legacy_dir/$path" ]; then
            mkdir -p "$(dirname "$new_dir/$path")" 2>/dev/null || true
            cp -pR "$legacy_dir/$path" "$new_dir/$path" 2>/dev/null || true
        fi
    done
}

shipglows_cli_read_state_file() {
    local rel="$1"
    local primary="${SHIPGLOWS_STATE_DIR:-$HOME/.shipglows}/$rel"
    local legacy="${SHIPGLOWS_LEGACY_STATE_DIR:-$HOME/.shipglows}/$rel"
    if [ -e "$primary" ]; then
        printf '%s\n' "$primary"
        return 0
    fi
    if [ -e "$legacy" ]; then
        printf '%s\n' "$legacy"
        return 0
    fi
    return 1
}

shipglows_cli_migrate_state || true

# ============================================================================
# ERROR HANDLING SETUP
# ============================================================================

# Enable strict mode if configured
if [ "$SHIPGLOWS_STRICT_MODE" = "true" ]; then
    set -euo pipefail
fi

# Error trap handler
error_trap_handler() {
    local exit_code=$?
    local line_number=$1
    log ERROR "Script failed at line $line_number with exit code $exit_code"
    error "Script execution failed (line $line_number, code $exit_code)"
}

# Install error trap if configured
if [ "$SHIPGLOWS_ERROR_TRAPS" = "true" ]; then
    trap 'error_trap_handler ${LINENO}' ERR
fi

# Cleanup trap for temporary files
TEMP_FILES=()
cleanup_temp_files() {
    for file in "${TEMP_FILES[@]}"; do
        [ -f "$file" ] && rm -f "$file" 2>/dev/null || true
    done
}
trap cleanup_temp_files EXIT

# Register a temp file for cleanup
register_temp_file() {
    TEMP_FILES+=("$1")
}

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
LIGHT_BLUE='\033[38;5;117m'
NC='\033[0m'

# Config (use centralized config values)
PROJECTS_DIR="${SHIPGLOWS_PROJECTS_DIR}"

