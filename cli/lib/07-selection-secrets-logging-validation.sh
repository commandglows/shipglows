# ============================================================================
# ENVIRONMENT SELECTION
# ============================================================================

# -----------------------------------------------------------------------------
# select_environment - Interactive environment picker with status icons
#
# Arguments:
#   $1 - Prompt text (optional, default: "Select an environment")
#
# Outputs:
#   Selected environment name to stdout
#
# Returns:
#   0 - Selection made
#   1 - Cancelled or no environments
# -----------------------------------------------------------------------------
select_environment() {
    local prompt_text="${1:-Select an environment}"

    local all_envs=""
    environment_names_load all_envs || all_envs=""

    if [ -z "$all_envs" ]; then
        echo -e "${RED}No environments found${NC}" >&2
        return 1
    fi

    # Fetch PM2 data once and build a lookup to avoid repeated pm2 jlist calls.
    local pm2_data=""
    pm2_data_load pm2_data || pm2_data=""

    local options=()
    while IFS= read -r env; do
        local status="not_found"
        if [ -n "$pm2_data" ]; then
            local pm2_name pm2_status pm2_port pm2_cwd
            while IFS='|' read -r pm2_name pm2_status pm2_port pm2_cwd; do
                if [ "$pm2_name" = "$env" ]; then
                    status="$pm2_status"
                    break
                fi
            done <<< "$pm2_data"
            [ -z "$status" ] && status="not_found"
        fi
        local icon
        icon=$(get_status_icon "$status")
        options+=("${icon} ${env}")
    done <<< "$all_envs"

    # Use ui_choose for selection
    local selected
    selected=$(ui_choose "$prompt_text" "${options[@]}") || return 1

    # Strip the icon prefix to return just the environment name
    echo "$selected" | sed 's/^[^ ]* //'
    return 0
}

select_stop_target() {
    local prompt_text="${1:-Select environment to stop}"

    local all_envs=""
    stop_targets_load all_envs || all_envs=""

    if [ -z "$all_envs" ]; then
        echo -e "${RED}No environments or PM2 apps found${NC}" >&2
        return 1
    fi

    local pm2_data=""
    pm2_data_load pm2_data || pm2_data=""

    local options=()
    while IFS= read -r env; do
        local status="not_found"
        if [ -n "$pm2_data" ]; then
            local pm2_name pm2_status pm2_port pm2_cwd
            while IFS='|' read -r pm2_name pm2_status pm2_port pm2_cwd; do
                if [ "$pm2_name" = "$env" ]; then
                    status="$pm2_status"
                    break
                fi
            done <<< "$pm2_data"
            [ -z "$status" ] && status="not_found"
        fi
        local icon
        icon=$(get_status_icon "$status")
        options+=("${icon} ${env}")
    done <<< "$all_envs"

    local selected
    selected=$(ui_choose "$prompt_text" "${options[@]}") || return 1

    echo "$selected" | sed 's/^[^ ]* //'
    return 0
}

# ============================================================================
# CREDENTIAL CACHE
# ============================================================================

# Secrets file path
SHIPGLOWS_SECRETS_FILE="${SHIPGLOWS_SECRETS_FILE:-${SHIPGLOWS_SECRETS_DIR}/secrets}"
SHIPGLOWS_SECRETS_FILE="$SHIPGLOWS_SECRETS_FILE"

# -----------------------------------------------------------------------------
# save_secret - Save a key=value pair to the secrets file
#
# Arguments:
#   $1 - Key name
#   $2 - Value (will NOT be logged or echoed)
#
# Side Effects:
#   Creates ~/.shipglows/ (chmod 700) and secrets file (chmod 600) if needed
# -----------------------------------------------------------------------------
save_secret() {
    local key="$1"
    local value="$2"

    if [[ ! "$key" =~ ^[A-Z0-9_]+$ ]]; then
        log ERROR "Invalid secret key name: $key"
        return 1
    fi

    case "$value" in
        *$'\n'*|*$'\r'*)
            log ERROR "Invalid secret value for $key (control characters)"
            return 1
            ;;
    esac

    if [ -L "$SHIPGLOWS_SECRETS_DIR" ] || [ -L "$SHIPGLOWS_SECRETS_FILE" ]; then
        log ERROR "Refusing symlinked secrets path"
        return 1
    fi

    local old_umask
    old_umask=$(umask)
    umask 077

    # Create directory with restricted permissions
    if [ ! -d "$SHIPGLOWS_SECRETS_DIR" ]; then
        if ! mkdir -p "$SHIPGLOWS_SECRETS_DIR"; then
            umask "$old_umask"
            return 1
        fi
        chmod 700 "$SHIPGLOWS_SECRETS_DIR"
    fi

    # Create or update secrets file
    if [ ! -f "$SHIPGLOWS_SECRETS_FILE" ]; then
        if ! touch "$SHIPGLOWS_SECRETS_FILE"; then
            umask "$old_umask"
            return 1
        fi
        chmod 600 "$SHIPGLOWS_SECRETS_FILE"
    else
        # Ensure permissions are correct
        chmod 600 "$SHIPGLOWS_SECRETS_FILE"
    fi

    local tmp_file
    if ! tmp_file=$(mktemp "${SHIPGLOWS_SECRETS_FILE}.tmp.XXXXXX"); then
        umask "$old_umask"
        return 1
    fi
    chmod 600 "$tmp_file"

    if ! SHIPGLOWS_SECRET_KEY="$key" SHIPGLOWS_SECRET_VALUE="$value" awk '
        BEGIN {
            key = ENVIRON["SHIPGLOWS_SECRET_KEY"]
            value = ENVIRON["SHIPGLOWS_SECRET_VALUE"]
            found = 0
        }
        index($0, key "=") == 1 {
            print key "=" value
            found = 1
            next
        }
        { print }
        END {
            if (!found) {
                print key "=" value
            }
        }
    ' "$SHIPGLOWS_SECRETS_FILE" > "$tmp_file"; then
        rm -f "$tmp_file"
        umask "$old_umask"
        return 1
    fi

    if [ -L "$SHIPGLOWS_SECRETS_FILE" ]; then
        rm -f "$tmp_file"
        umask "$old_umask"
        log ERROR "Refusing symlinked secrets path"
        return 1
    fi

    mv "$tmp_file" "$SHIPGLOWS_SECRETS_FILE"
    chmod 600 "$SHIPGLOWS_SECRETS_FILE"
    umask "$old_umask"

    log INFO "Secret saved: $key (value hidden)"
}

# -----------------------------------------------------------------------------
# load_secret - Load a value from the secrets file
#
# Arguments:
#   $1 - Key name
#
# Outputs:
#   Value to stdout
#
# Returns:
#   0 - Key found
#   1 - Key not found or file doesn't exist
# -----------------------------------------------------------------------------
load_secret() {
    local key="$1"

    if [[ ! "$key" =~ ^[A-Z0-9_]+$ ]]; then
        return 1
    fi

    if [ -L "$SHIPGLOWS_SECRETS_DIR" ] || [ -L "$SHIPGLOWS_SECRETS_FILE" ] || [ ! -f "$SHIPGLOWS_SECRETS_FILE" ]; then
        return 1
    fi

    local line=""
    while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in
            "${key}="*)
                printf '%s\n' "${line#*=}"
                return 0
                ;;
        esac
    done < "$SHIPGLOWS_SECRETS_FILE"

    return 1
}

# ============================================================================
# STRUCTURED LOGGING
# ============================================================================

# Ensure log directory exists
init_logging() {
    if [ "$SHIPGLOWS_LOGGING_ENABLED" = "true" ]; then
        mkdir -p "$SHIPGLOWS_LOG_DIR" 2>/dev/null || true
        touch "$SHIPGLOWS_LOG_FILE" 2>/dev/null || true

        # Rotate old logs
        if [ -f "$SHIPGLOWS_LOG_FILE" ]; then
            local log_size=$(stat -f%z "$SHIPGLOWS_LOG_FILE" 2>/dev/null || stat -c%s "$SHIPGLOWS_LOG_FILE" 2>/dev/null || echo 0)
            # Rotate if larger than 10MB
            if [ "$log_size" -gt 10485760 ]; then
                mv "$SHIPGLOWS_LOG_FILE" "$SHIPGLOWS_LOG_FILE.$(date +%s)" 2>/dev/null || true

                # Clean old logs
                find "$SHIPGLOWS_LOG_DIR" -name "*.log.*" -mtime +$SHIPGLOWS_LOG_RETENTION_DAYS -delete 2>/dev/null || true
            fi
        fi
    fi
}

# Structured logging function
log() {
    local level=$1
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')

    # Check if logging is enabled
    if [ "$SHIPGLOWS_LOGGING_ENABLED" != "true" ]; then
        return 0
    fi

    # Check log level filtering
    local level_priority=0
    case "$level" in
        DEBUG) level_priority=0 ;;
        INFO) level_priority=1 ;;
        WARNING) level_priority=2 ;;
        ERROR) level_priority=3 ;;
    esac

    local config_priority=1  # Default to INFO
    case "$SHIPGLOWS_LOG_LEVEL" in
        DEBUG) config_priority=0 ;;
        INFO) config_priority=1 ;;
        WARNING) config_priority=2 ;;
        ERROR) config_priority=3 ;;
    esac

    # Only log if level meets threshold
    if [ $level_priority -lt $config_priority ]; then
        return 0
    fi

    # Format: [TIMESTAMP] [LEVEL] message
    local log_entry="[$timestamp] [$level] $message"

    # Append to log file
    echo "$log_entry" >> "$SHIPGLOWS_LOG_FILE" 2>/dev/null || true
}

# Initialize logging on load
init_logging

# ============================================================================
# JSON PARSING UTILITIES (Priority 3 #9: jq over Python)
# ============================================================================

# -----------------------------------------------------------------------------
# parse_json - Parse JSON data with jq or python fallback
#
# Description:
#   Parses JSON using jq if available (faster), falls back to python3.
#   Automatically chooses best available tool.
#
# Arguments:
#   $1 - JQ expression (e.g., '.[] | .name')
#   stdin - JSON data to parse
#
# Returns:
#   Parsed output
#
# Example:
#   echo '{"name":"test"}' | parse_json '.name'
# -----------------------------------------------------------------------------
parse_json() {
    local jq_expr=$1

    # Prefer jq if available and configured
    if [ "$SHIPGLOWS_PREFER_JQ" = "true" ] && command -v jq >/dev/null 2>&1; then
        jq -r "$jq_expr" 2>/dev/null || {
            log ERROR "jq parsing failed with expression: $jq_expr"
            return 1
        }
    elif command -v python3 >/dev/null 2>&1; then
        # Fallback to python3
        # Convert jq expression to python (basic support)
        python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    # Note: This is a simplified fallback, not full jq compatibility
    print(data)
except Exception as e:
    print(f'ERROR: {e}', file=sys.stderr)
    sys.exit(1)
" 2>/dev/null || {
            log ERROR "python3 JSON parsing failed"
            return 1
        }
    else
        log ERROR "No JSON parser available (install jq or python3)"
        error "No JSON parser available"
        return 1
    fi
}

# ============================================================================
# PREREQUISITE & VALIDATION FUNCTIONS
# ============================================================================

# -----------------------------------------------------------------------------
# check_prerequisites - Validate required and optional tools are installed
#
# Description:
#   Checks for critical tools (pm2, node) and warns about missing optional
#   tools (flox, git, jq, python3). Shows a clear visual summary so the user
#   always knows the state. Fails if critical tools are missing.
#
# Arguments:
#   $1 - "quiet" to skip the summary (default: verbose)
#
# Returns:
#   0 - All required tools present
#   1 - Missing required tools
# -----------------------------------------------------------------------------
check_prerequisites() {
    local mode="${1:-verbose}"
    local missing=()
    local warnings=()
    local ok_count=0
    local total_count=0

    # All tools: name|required|version_cmd
    local -a tools=(
        "node|required|node --version"
        "pm2|required|pm2 --version"
        "git|optional|git --version"
        "flox|optional|flox --version 2>&1 | head -1"
        "caddy|optional|caddy version 2>&1 | head -1"
        "python3|optional|python3 --version"
        "jq|optional|jq --version"
        "gh|optional|gh --version 2>&1 | head -1"
        "fuser|optional|fuser -V 2>&1 | head -1"
    )

    if [ "$mode" != "quiet" ]; then
        echo -e "${BLUE}🔍 Vérification des outils...${NC}"
        echo ""
    fi

    for entry in "${tools[@]}"; do
        local cmd="${entry%%|*}"
        local rest="${entry#*|}"
        local level="${rest%%|*}"
        local ver_cmd="${rest#*|}"
        total_count=$((total_count + 1))

        if command -v "$cmd" >/dev/null 2>&1; then
            ok_count=$((ok_count + 1))
            if [ "$mode" != "quiet" ]; then
                local ver
                ver=$(eval "$ver_cmd" 2>/dev/null | head -1 | sed 's/^[[:space:]]*//')
                echo -e "  ${GREEN}✅ $cmd${NC} — $ver"
            fi
        else
            if [ "$level" = "required" ]; then
                missing+=("$cmd")
                [ "$mode" != "quiet" ] && echo -e "  ${RED}❌ $cmd${NC} — ${RED}REQUIS, manquant !${NC}"
            else
                warnings+=("$cmd")
                [ "$mode" != "quiet" ] && echo -e "  ${YELLOW}⚠️  $cmd${NC} — optionnel, non installé"
            fi
        fi
    done

    if [ "$mode" != "quiet" ]; then
        echo ""
        if [ ${#missing[@]} -gt 0 ]; then
            echo -e "${RED}╔══════════════════════════════════════════════════════════╗${NC}"
            echo -e "${RED}║  ⛔  Outils requis manquants : ${missing[*]}${NC}"
            echo -e "${RED}║  Lancez : ${YELLOW}sudo ./install.sh${RED} pour installer${NC}"
            echo -e "${RED}╚══════════════════════════════════════════════════════════╝${NC}"
        elif [ ${#warnings[@]} -gt 0 ]; then
            echo -e "  ${GREEN}$ok_count/$total_count outils OK${NC} — ${YELLOW}${#warnings[@]} optionnel(s) manquant(s)${NC}"
        else
            echo -e "  ${GREEN}✅ $ok_count/$total_count outils OK — tout est prêt !${NC}"
        fi
        echo ""
    fi

    if [ ${#missing[@]} -gt 0 ]; then
        return 1
    fi

    return 0
}

# show_tools_status - Display full tools status (for menu use)
show_tools_status() {
    ui_screen_header "État des outils"
    check_prerequisites "verbose"
    echo -e "${BLUE}💡 Pour installer les outils manquants :${NC}"
    echo -e "   ${CYAN}sudo ./install.sh${NC}"
    echo ""
}

# -----------------------------------------------------------------------------
# install_sdk_menu - Interactive menu to install optional development SDKs
#
# Description:
#   Allows manual installation of global SDKs that are NOT required by ShipGlows
#   but useful for development (Flutter/Dart, etc.).
#   Requires sudo for system-wide installation.
# -----------------------------------------------------------------------------
install_sdk_menu() {
    local flutter_install_dir="/opt/flutter"
    local flutter_profile="/etc/profile.d/flutter.sh"

    ui_screen_header "Install SDK"

    # Flutter status
    local flutter_status
    if command -v flutter >/dev/null 2>&1; then
        local flutter_ver
        flutter_ver=$(flutter --version 2>&1 | head -n1)
        flutter_status="${GREEN}installed${NC} — $flutter_ver"
    else
        flutter_status="${YELLOW}not installed${NC}"
    fi

    echo -e "  ${CYAN}f)${NC} Flutter + Dart  [$flutter_status]"
    echo ""
    echo -e "  ${CYAN}x)${NC} Back"
    echo ""
    echo -e "${YELLOW}Your choice:${NC} \c"
    ui_read_choice sdk_choice

    case $sdk_choice in
        f)
            if command -v flutter >/dev/null 2>&1; then
                echo -e "${GREEN}Flutter is already installed.${NC}"
                echo -e "  Version: $(flutter --version 2>&1 | head -n1)"
                echo -e "  Dart:    $(dart --version 2>&1)"
                echo ""
                echo -e "${BLUE}To update: flutter upgrade${NC}"
                return 0
            fi

            # Requires root
            if [ "$EUID" -ne 0 ]; then
                echo -e "${RED}Installation requires root privileges.${NC}"
                echo -e "${YELLOW}Run: ${CYAN}sudo sg${YELLOW} then Tools & Web > Install SDK${NC}"
                return 1
            fi

            echo -e "${BLUE}Installing Flutter SDK to $flutter_install_dir...${NC}"
            echo ""

            # Migration: move existing per-user SDK if present
            local old_sdk="$HOME/.flutter-sdk"
            if [ -d "$old_sdk" ] && [ ! -d "$flutter_install_dir" ]; then
                echo -e "${YELLOW}Found existing SDK at $old_sdk${NC}"
                if ui_confirm "Migrate to $flutter_install_dir?"; then
                    mv "$old_sdk" "$flutter_install_dir"
                    chown -R root:root "$flutter_install_dir"
                    chmod -R a+rX "$flutter_install_dir"
                    echo -e "${GREEN}SDK migrated.${NC}"
                fi
            fi

            # Fresh install if not yet present
            if [ ! -d "$flutter_install_dir" ]; then
                git clone -b stable https://github.com/flutter/flutter.git "$flutter_install_dir"
            fi

            # Configure system-wide PATH
            echo "export PATH=\"$flutter_install_dir/bin:\$PATH\"" > "$flutter_profile"
            export PATH="$flutter_install_dir/bin:$PATH"

            if command -v flutter >/dev/null 2>&1; then
                # Disable telemetry
                flutter config --no-analytics >/dev/null 2>&1 || true
                dart --disable-analytics >/dev/null 2>&1 || true
                # Pre-cache web tools (main use case on server)
                echo -e "${BLUE}Running flutter precache --web...${NC}"
                flutter precache --web >/dev/null 2>&1 || true
                echo ""
                echo -e "${GREEN}Flutter installed successfully!${NC}"
                echo -e "  $(flutter --version 2>&1 | head -n1)"
                echo -e "  $(dart --version 2>&1)"
                echo ""
                echo -e "${BLUE}All users will have flutter/dart in PATH after next login.${NC}"
                echo -e "${BLUE}For current session: ${CYAN}source $flutter_profile${NC}"
            else
                echo -e "${RED}Flutter installation failed.${NC}"
                echo -e "${YELLOW}Manual install: git clone -b stable https://github.com/flutter/flutter.git $flutter_install_dir${NC}"
            fi
            ;;
        x|q)
            ui_return_back
            return 0
            ;;
        *)
            ;;
    esac
}

# -----------------------------------------------------------------------------
# validate_project_path - Validate project directory path for security
#
# Description:
#   Validates a project path to prevent security vulnerabilities:
#   - Path traversal attacks (.. sequences)
#   - Command injection (special characters)
#   - Access to unsafe directories
#   - Non-existent paths
#
# Arguments:
#   $1 - Path to validate
#
# Returns:
#   0 - Path is valid and safe
#   1 - Path is invalid or unsafe
#
# Security:
#   Blocks: .., ;, &, |, $, backticks
#   Allows only: /root/*, /home/*, /opt/*
#
# Example:
#   validate_project_path "/root/myapp" || exit 1
# -----------------------------------------------------------------------------
validate_project_path() {
    local path=$1

    # Must not be empty
    if [ -z "$path" ]; then
        error "Path cannot be empty"
        return 1
    fi

    # Must be absolute path
    if [[ "$path" != /* ]]; then
        error "Path must be absolute (start with /)"
        return 1
    fi

    # Must start with /root or be a known safe directory
    if [[ "$path" != "/root" ]] && [[ "$path" != /root/* ]] && \
       [[ "$path" != "/home" ]] && [[ "$path" != /home/* ]] && \
       [[ "$path" != "/opt" ]] && [[ "$path" != /opt/* ]]; then
        error "Path must be under /root, /home, or /opt for safety"
        return 1
    fi

    # Must not contain path traversal attempts
    if [[ "$path" == *..* ]]; then
        error "Path cannot contain '..' (path traversal blocked)"
        return 1
    fi

    # Must not contain suspicious characters
    if [[ "$path" =~ [\;\&\|\$\`] ]]; then
        error "Path contains invalid characters"
        return 1
    fi

    # ShipGlows convention: project paths are lowercase from creation time.
    # This prevents case-sensitive mismatches between folders, PM2 names, and aliases.
    if [ "$path" != "${path,,}" ]; then
        error "Path must be lowercase: $path"
        return 1
    fi

    # Must exist and be a directory
    if [ ! -d "$path" ]; then
        error "Path does not exist or is not a directory: $path"
        return 1
    fi

    return 0
}

# -----------------------------------------------------------------------------
# validate_env_name - Validate environment/project name
#
# Description:
#   Ensures environment names follow safe naming conventions.
#
# Arguments:
#   $1 - Environment name to validate
#
# Returns:
#   0 - Name is valid
#   1 - Name is invalid
#
# Rules:
#   - Only lowercase alphanumeric, dash, underscore, dot allowed
#   - Cannot start with dash or dot
#   - Cannot be empty
#
# Example:
#   validate_env_name "my-app" || exit 1
# -----------------------------------------------------------------------------
validate_env_name() {
    local name=$1

    if [ -z "$name" ]; then
        error "Environment name cannot be empty"
        return 1
    fi

    # Must contain only lowercase alphanumeric, dash, underscore, dot
    if [[ ! "$name" =~ ^[a-z0-9._-]+$ ]]; then
        error "Environment name can only contain lowercase letters, numbers, dash, underscore, dot"
        return 1
    fi

    # Must not start with dash or dot
    if [[ "$name" =~ ^[-.] ]]; then
        error "Environment name cannot start with dash or dot"
        return 1
    fi

    return 0
}

# -----------------------------------------------------------------------------
# validate_duckdns_subdomain - Validate a DuckDNS subdomain before DNS/Caddy use
#
# Arguments:
#   $1 - Subdomain without .duckdns.org
#
# Returns:
#   0 - Subdomain is valid
#   1 - Subdomain is invalid
# -----------------------------------------------------------------------------
validate_duckdns_subdomain() {
    local subdomain=$1

    if [ -z "$subdomain" ]; then
        error "DuckDNS subdomain cannot be empty"
        return 1
    fi

    if [[ ! "$subdomain" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]]; then
        error "DuckDNS subdomain must be lowercase letters, numbers, or internal dashes only"
        return 1
    fi

    return 0
}

# -----------------------------------------------------------------------------
# validate_duckdns_token - Validate a DuckDNS token before persistence/use
#
# Arguments:
#   $1 - DuckDNS token
#
# Returns:
#   0 - Token shape is acceptable
#   1 - Token shape is invalid
# -----------------------------------------------------------------------------
validate_duckdns_token() {
    local token=$1

    if [ -z "$token" ]; then
        error "DuckDNS token cannot be empty"
        return 1
    fi

    if [[ ! "$token" =~ ^[A-Za-z0-9._-]{16,128}$ ]]; then
        error "DuckDNS token contains invalid characters or length"
        return 1
    fi

    return 0
}

# -----------------------------------------------------------------------------
# validate_public_ipv4 - Validate an IPv4 address used for DuckDNS updates
#
# Arguments:
#   $1 - IPv4 address
#
# Returns:
#   0 - Address is valid
#   1 - Address is invalid
# -----------------------------------------------------------------------------
validate_public_ipv4() {
    local ip=$1

    if [[ ! "$ip" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
        error "Public IP must be an IPv4 address"
        return 1
    fi

    local IFS=.
    local octets=($ip)
    local octet
    for octet in "${octets[@]}"; do
        if [ "$octet" -gt 255 ]; then
            error "Public IP contains an invalid octet"
            return 1
        fi
    done

    return 0
}

# Helper functions (with logging)
success() {
    echo -e "${GREEN}✅${NC} $1"
    log INFO "SUCCESS: $1"
}

error() {
    echo -e "${RED}❌${NC} $1"
    log ERROR "$1"
}

info() {
    echo -e "${BLUE}ℹ️${NC} $1"
    log INFO "$1"
}

warning() {
    echo -e "${YELLOW}⚠️${NC} $1"
    log WARNING "$1"
}

