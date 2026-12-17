# -----------------------------------------------------------------------------
# shipglows_init_project - Initialize ShipGlows tracking files for a project
#
# Description:
#   Cleans up legacy central tracker symlinks and creates CHANGELOG.md directly
#   in the project dir.
#   Safe to call multiple times — skips files that already exist.
#
# Arguments:
#   $1 - project_name (e.g. "myapp")
#   $2 - project_dir  (e.g. "/root/myapp")
#
# Side Effects:
#   - Removes legacy project TASKS.md symlinks that point into central shipglows_data
#   - Creates [project_dir]/CHANGELOG.md (if missing)
#
# Returns:
#   0 - Tracking is initialized or already current
# -----------------------------------------------------------------------------
shipglows_init_project() {
    local project_name="$1"
    local project_dir="$2"
    local project_tasks_file="$project_dir/TASKS.md"
    local changed=0

    if [ -L "$project_tasks_file" ]; then
        local current_tasks_target=""
        current_tasks_target=$(readlink "$project_tasks_file" 2>/dev/null || true)
        case "$current_tasks_target" in
            *"/shipglows_data/projects/"*"/TASKS.md")
            rm -f "$project_tasks_file"
            changed=1
            log INFO "Removed legacy ShipGlows TASKS.md symlink for $project_name: $current_tasks_target"
            ;;
            *)
            log INFO "Left project TASKS.md symlink untouched for $project_name: $current_tasks_target"
            ;;
        esac
    fi

    # Create CHANGELOG.md directly in project dir (lives in git repo)
    if [ ! -f "$project_dir/CHANGELOG.md" ]; then
        local today
        today=$(date +%Y-%m-%d)
        cat > "$project_dir/CHANGELOG.md" << CHANGELOG_EOF
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased] — $today

### Added
- Initial project setup
CHANGELOG_EOF
        changed=1
        log INFO "Created CHANGELOG.md for $project_name"
    fi

    log INFO "ShipGlows project tracking is project-local; central registry initialization skipped for $project_name"

    # Detect project-scoped MCP integrations from explicit project signals.
    local enable_clerk_mcp=0
    local enable_vercel_mcp=0
    local enable_convex_mcp=0
    local enable_supabase_mcp=0
    if [ -f "$project_dir/package.json" ] && grep -Eq '"@clerk/[^"]+"' "$project_dir/package.json" 2>/dev/null; then
        enable_clerk_mcp=1
    elif grep -RIsE \
        --exclude-dir=node_modules \
        --exclude-dir=.git \
        --exclude-dir=.next \
        --exclude-dir=dist \
        --exclude-dir=build \
        --exclude-dir=.vercel \
        'clerkMiddleware|ClerkProvider|@clerk/' \
        "$project_dir" >/dev/null 2>&1; then
        enable_clerk_mcp=1
    fi
    if [ -f "$project_dir/vercel.json" ] || [ -f "$project_dir/.vercel/project.json" ]; then
        enable_vercel_mcp=1
    elif [ -f "$project_dir/package.json" ] && grep -Eq '"(@vercel/[^"]+|vercel)"' "$project_dir/package.json" 2>/dev/null; then
        enable_vercel_mcp=1
    fi
    if [ -d "$project_dir/convex" ] || [ -f "$project_dir/convex.json" ] || [ -f "$project_dir/convex.config.ts" ] || [ -f "$project_dir/convex.config.js" ]; then
        enable_convex_mcp=1
    elif [ -f "$project_dir/package.json" ] && grep -Eq '"(convex|@convex-dev/[^"]+)"' "$project_dir/package.json" 2>/dev/null; then
        enable_convex_mcp=1
    fi
    if [ -d "$project_dir/supabase" ] || [ -f "$project_dir/supabase/config.toml" ] || [ -f "$project_dir/supabase/.temp/project-ref" ]; then
        enable_supabase_mcp=1
    elif [ -f "$project_dir/package.json" ] && grep -Eq '"(@supabase/[^"]+|supabase)"' "$project_dir/package.json" 2>/dev/null; then
        enable_supabase_mcp=1
    elif grep -RIsE \
        --exclude-dir=node_modules \
        --exclude-dir=.git \
        --exclude-dir=.next \
        --exclude-dir=dist \
        --exclude-dir=build \
        --exclude-dir=.vercel \
        '@supabase/|supabase\.auth|createClient\(' \
        "$project_dir" >/dev/null 2>&1; then
        enable_supabase_mcp=1
    fi

    local clerk_block=""
    local vercel_block=""
    local convex_block=""
    local supabase_block=""
    [ "$enable_clerk_mcp" -eq 1 ] && clerk_block=$',\n    "clerk": {\n      "url": "https://mcp.clerk.com/mcp"\n    }'
    [ "$enable_vercel_mcp" -eq 1 ] && vercel_block=$',\n    "vercel": {\n      "url": "https://mcp.vercel.com"\n    }'
    [ "$enable_convex_mcp" -eq 1 ] && convex_block=$',\n    "convex": {\n      "command": "npx",\n      "args": ["-y", "convex@latest", "mcp", "start"]\n    }'
    [ "$enable_supabase_mcp" -eq 1 ] && supabase_block=$',\n    "supabase": {\n      "url": "https://mcp.supabase.com/mcp"\n    }'

    # Configure codebase-mcp, Context7, and detected project MCPs using the current ShipGlows checkout.
    local shipglows_root
    shipglows_root="$(cd "$(dirname "$(dirname "${BASH_SOURCE[0]}")")" && pwd)"
    local mcp_server="$shipglows_root/tools/codebase-mcp/server.py"
    if [ -f "$mcp_server" ]; then
        local claude_dir="$project_dir/.claude"
        local settings_file="$claude_dir/settings.json"
        mkdir -p "$claude_dir"
        if [ ! -f "$settings_file" ]; then
            cat > "$settings_file" << MCP_EOF
{
  "mcpServers": {
    "codebase": {
      "command": "python3",
      "args": ["$mcp_server", "$project_dir"]
    },
    "context7": {
      "command": "npx",
      "args": ["-y", "@upstash/context7-mcp@latest"]
    }${clerk_block}${vercel_block}${convex_block}${supabase_block}
  },
  "disabledMcpServers": ["codebase"]
}
MCP_EOF
            changed=1
            log INFO "Configured project MCPs for $project_name"
        elif ! grep -q "codebase-mcp" "$settings_file"; then
            # settings.json exists but no codebase entry — merge it
            if _mcp_settings_merge_entry "$settings_file" "codebase" "1" "command" "python3" "$mcp_server" "$project_dir"; then
                changed=1
                log INFO "Merged codebase-mcp into existing settings.json for $project_name"
            fi
        fi
        if ! grep -q '"context7"' "$settings_file"; then
            if _mcp_settings_merge_entry "$settings_file" "context7" "0" "command" "npx" "-y" "@upstash/context7-mcp@latest"; then
                changed=1
                log INFO "Merged Context7 MCP into existing settings.json for $project_name"
            fi
        fi
        if [ "$enable_clerk_mcp" -eq 1 ] && ! grep -q '"clerk"' "$settings_file"; then
            if _mcp_settings_merge_entry "$settings_file" "clerk" "0" "url" "https://mcp.clerk.com/mcp"; then
                changed=1
                log INFO "Merged Clerk MCP into existing settings.json for $project_name"
            fi
        fi
        if [ "$enable_vercel_mcp" -eq 1 ] && ! grep -q '"vercel"' "$settings_file"; then
            if _mcp_settings_merge_entry "$settings_file" "vercel" "0" "url" "https://mcp.vercel.com"; then
                changed=1
                log INFO "Merged Vercel MCP into existing settings.json for $project_name"
            fi
        fi
        if [ "$enable_convex_mcp" -eq 1 ] && ! grep -q '"convex"' "$settings_file"; then
            if _mcp_settings_merge_entry "$settings_file" "convex" "0" "command" "npx" "-y" "convex@latest" "mcp" "start"; then
                changed=1
                log INFO "Merged Convex MCP into existing settings.json for $project_name"
            fi
        fi
        if [ "$enable_supabase_mcp" -eq 1 ] && ! grep -q '"supabase"' "$settings_file"; then
            if _mcp_settings_merge_entry "$settings_file" "supabase" "0" "url" "https://mcp.supabase.com/mcp"; then
                changed=1
                log INFO "Merged Supabase MCP into existing settings.json for $project_name"
            fi
        fi
    fi

    if [ "$changed" -eq 1 ]; then
        echo -e "${GREEN}📋 Tracking ShipGlows prêt pour $project_name${NC}"
    fi

    return 0
}

# -----------------------------------------------------------------------------
# deploy_github_project - Deploy a project from GitHub repository
#
# Description:
#   Clone and catalogue a GitHub repository:
#   - Creates project directory
#   - Clones repository from GitHub
#   - Catalogues supported launch surfaces without initializing or starting them
#   - Refuses an existing destination without modifying it
#
# Arguments:
#   $1 - Repository name (e.g., "my-repo")
#
# Returns:
#   0 - Successfully deployed
#   1 - Error occurred
#
# Outputs:
#   Progress messages and catalogue result to stdout
#
# Side Effects:
#   - Creates directory in PROJECTS_DIR
#   - Clones git repository
#   - Atomically refreshes the project registry
#
# Example:
#   deploy_github_project "my-awesome-app"
# -----------------------------------------------------------------------------
deploy_github_project() {
    local repo_identifier=$1

    if [ -z "$repo_identifier" ]; then
        error "Usage: deploy_github_project <repo-name>"
        return 1
    fi

    # Validate repo name
    if ! validate_repo_name "$repo_identifier"; then
        error "Invalid repository name: $repo_identifier"
        return 1
    fi

    local repo_name="${repo_identifier##*/}"

    echo ""
    echo -e "${GREEN}📦 Repository: $repo_name${NC}"
    echo -e "${BLUE}🚀 Starting deployment...${NC}"
    echo ""

    # Project setup
    local project_name="${repo_name,,}"  # lowercase
    local project_dir="$PROJECTS_DIR/$project_name"

    # Check if project already exists
    local existing_project=""
    resolve_project_path_into existing_project "$project_name" || existing_project=""
    [ -n "$existing_project" ] || { [ -e "$project_dir" ] && existing_project="$project_dir"; }
    if [ -n "$existing_project" ]; then
        echo -e "${YELLOW}⚠️  Project $project_name already exists at $existing_project${NC}"
        echo -e "${BLUE}Existing project files were left unchanged.${NC}"
        return 1
    fi

    # Create project directory
    echo -e "${YELLOW}Creating project directory: $project_dir${NC}"
    mkdir -p "$project_dir"

    # Clone repository
    local repo_full_name="$repo_identifier"
    if [[ "$repo_full_name" != */* ]]; then
        local github_user
        github_user=$(get_github_username)
        if [ -z "$github_user" ]; then
            error "Could not determine GitHub username"
            rm -rf "$project_dir"
            return 1
        fi
        repo_full_name="$github_user/$repo_name"
    fi

    if [[ ! "$repo_full_name" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]] || [[ "$repo_full_name" == -* ]] || [[ "$project_dir" == -* ]]; then
        error "Invalid repository identifier or target directory"
        if [[ -n "$project_dir" && "$project_dir" != -* ]]; then
            rm -rf -- "$project_dir"
        fi
        return 1
    fi

    local repo_url="git@github.com:$repo_full_name.git"
    echo -e "${YELLOW}Cloning (SSH): $repo_url${NC}"
    echo ""

    if git clone -- "$repo_url" "$project_dir"; then
        echo ""
        echo -e "${GREEN}✅ Repository cloned successfully${NC}"
    else
        echo ""
        log ERROR "Failed to clone repository: $repo_url"
        echo -e "${RED}❌ Failed to clone repository${NC}"
        echo -e "${YELLOW}Please check:${NC}"
        echo -e "  • Repository exists: https://github.com/$repo_full_name"
        echo -e "  • SSH key is configured: ssh -T git@github.com"
        echo -e "  • Or use: gh auth login --with-token"
        rm -rf "$project_dir"
        return 1
    fi

    # Catalogue every runnable surface without creating Flox state, installing
    # dependencies, or starting a process. Clone and start are separate actions.
    if ! registry_sync; then
        log ERROR "Failed to register cloned project surfaces: $project_name"
        echo -e "${RED}❌ Failed to register cloned project surfaces${NC}"
        return 1
    fi

    local registered_launch_paths=()
    local registered_name registered_status registered_port registered_root registered_launch registered_extra
    while IFS='|' read -r registered_name registered_status registered_port registered_root registered_launch registered_extra; do
        case "$registered_launch" in
            "$project_dir"|"$project_dir"/*) ;;
            *) continue ;;
        esac
        [ -n "$registered_launch" ] && [ -z "$registered_extra" ] || continue
        registered_launch_paths+=("$registered_launch")
    done < "$SHIPGLOWS_REGISTRY"

    if [ "${#registered_launch_paths[@]}" -eq 0 ]; then
        log ERROR "No runnable surface detected after clone: $project_name"
        echo -e "${RED}❌ No runnable application detected in the cloned repository${NC}"
        return 1
    fi

    echo ""
    echo -e "${GREEN}✅ Repository cloned and ${#registered_launch_paths[@]} application(s) catalogued${NC}"
    echo -e "${BLUE}No environment was initialized and no process was started.${NC}"
    return 0
}

# ============================================================================
# HEADER & STATUS DISPLAY
# ============================================================================

# ------------------------------------------------------------------------------
# pm2_health_scan — Check PM2 for excessive restarts
# ------------------------------------------------------------------------------
# Returns lines: "name|restarts" for apps where restarts > threshold (default 10)
pm2_health_scan() {
    local threshold="${1:-10}"
    get_pm2_health_data 2>/dev/null | awk -F'|' -v t="$threshold" '$3 ~ /^[0-9]+$/ && $3 > t && $2 != "stopped" {print $1 "|" $3}'
}

# ------------------------------------------------------------------------------
# print_pm2_health_warning — Show PM2 restart warning banner
# ------------------------------------------------------------------------------
print_pm2_health_warning() {
    local unhealthy
    unhealthy=$(pm2_health_scan 10 2>/dev/null)
    if [ -n "$unhealthy" ]; then
        echo -e "${RED}⚠️  PM2 — $(echo "$unhealthy" | wc -l) process(es) with excessive restarts:${NC}"
        echo "$unhealthy" | while IFS='|' read -r name restarts; do
            echo -e "${RED}   • $name: ${restarts} restarts — check with: pm2 logs $name${NC}"
        done
    fi
}

print_header() {
    read_menu_status_cache >/dev/null 2>&1 || true
    refresh_menu_status_cache_async_if_stale

    local status_left="FREE Disk: ..."
    local status_right="Up: ..."
    local free_human="${MENU_STATUS_FREE_HUMAN:-}"
    local mem_human="${MENU_STATUS_MEM_HUMAN:-}"

    # Disk and RAM probes are cheap, so fall back to live values on first paint
    # instead of showing placeholders while the async cache warms up.
    if [ -z "$free_human" ]; then
        free_human=$(disk_free_human 2>/dev/null || true)
    fi
    if [ -z "$mem_human" ]; then
        mem_human=$(mem_available_human 2>/dev/null || true)
    fi

    if [ -n "$free_human" ]; then
        status_left="FREE Disk: $(header_storage_human "$free_human")"
        if [ -n "$mem_human" ] && [ "$mem_human" != "?" ]; then
            status_left="${status_left} | FREE RAM: $(header_storage_human "$mem_human")"
        fi
    elif [ -n "$mem_human" ] && [ "$mem_human" != "?" ]; then
        status_left="FREE RAM: $(header_storage_human "$mem_human")"
    fi
    if [ -n "$MENU_STATUS_UPDATES_TOTAL" ]; then
        status_right="Up: $MENU_STATUS_UPDATES_TOTAL"
    fi

    local session_header_block=""
    if [ "$SHIPGLOWS_SESSION_ENABLED" = "true" ]; then
        init_session 2>/dev/null
        session_header_block=$(session_banner_header_block 2>/dev/null || true)
    fi

    ui_header "ShipGlows DevServer" "" "$status_left" "$status_right" "$session_header_block"

    if [ -n "${MENU_STATUS_PM2_UNHEALTHY:-}" ]; then
        echo -e "${RED}⚠️  PM2 — $(echo "$MENU_STATUS_PM2_UNHEALTHY" | tr ';' '\n' | wc -l) process(es) with excessive restarts. Press s) System, then h) Health Check${NC}"
    fi

    if [ "${MENU_STATUS_LOW_SPACE:-0}" = "1" ]; then
        local header_used_pct
        header_used_pct=$(disk_used_pct 2>/dev/null || true)
        local header_free_human="${free_human:-}"
        if [ -z "$header_free_human" ]; then
            header_free_human=$(disk_free_human 2>/dev/null || true)
        fi
        local header_level
        header_level=$(disk_pressure_level "" "$header_used_pct" 2>/dev/null || echo "warning")
        print_disk_pressure_warning "$header_level" "$header_free_human" "$header_used_pct"
    fi
    print_memory_pressure_warning "${MENU_STATUS_LOW_MEM:-0}"

    local long_count="${MENU_STATUS_LONG_COUNT:-}"
    if [ -z "$long_count" ]; then
        long_count=$(mem_long_running_processes 2>/dev/null | wc -l)
    fi
    if [ "${long_count:-0}" -gt 0 ]; then
        echo -e "${YELLOW}⚠️  ${long_count} process(es) running ${SHIPGLOWS_PROCESS_LONG_RUNNING_HOURS:-24}h+ — press s) System, then h) Health Check${NC}"
    fi

    echo ""
}

print_memory_pressure_warning() {
    case "${1:-0}" in
        critical)
            echo -e "${RED}⚠️  CRITICAL memory/swap pressure. Press h) Health Check, then e) Emergency rescue.${NC}"
            ;;
        warning|1)
            # `1` keeps caches written by older CLI versions readable.
            echo -e "${YELLOW}⚠️  Memory pressure rising. Press h) Health Check.${NC}"
            ;;
    esac
}

