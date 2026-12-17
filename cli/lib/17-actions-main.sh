# ============================================================================
# ACTION HANDLERS — Main Menu
# ============================================================================

action_dashboard() { show_dashboard; }
action_shipglows_overview() { show_shipglows_menu; }

action_deploy() {
    ui_screen_header "Deploy Environment"

    local deploy_choice
    deploy_choice=$(printf '%s\n' \
        "🔍 Auto-detect project in $PROJECTS_DIR" \
        "📁 Custom local path" \
        "🚀 Deploy from GitHub" \
        "Cancel" | ui_choose "Choose source:") || {
        ui_return_back
        return 0
    }

    if ui_is_back_selection "$deploy_choice"; then
        ui_return_back
        return 0
    fi

    case "$deploy_choice" in
        *Auto-detect*)
            echo -e "${BLUE}🔍 Scanning $PROJECTS_DIR for projects...${NC}"

            EXISTING_ENVS=$(scan_flox_projects | while IFS='|' read -r _ project_dir; do
                [ -n "$project_dir" ] && printf '%s\n' "$project_dir"
            done | sort -u)

            NEW_PROJECTS=$(find "$PROJECTS_DIR" -maxdepth 4 \
                \( -name "node_modules" -o -name ".git" -o -name "venv" -o -name ".venv" \
                   -o -name "__pycache__" -o -name "target" -o -name ".next" -o -name ".nuxt" \
                   -o -name "dist" -o -name ".cache" -o -name ".pnpm" -o -name ".yarn" \) -prune \
                -o -type f \( -name "package.json" -o -name "requirements.txt" -o -name "Cargo.toml" -o -name "go.mod" -o -name "pubspec.yaml" \) -print 2>/dev/null | while read -r manifest; do
                proj_dir=$(dirname "$manifest")
                case "$proj_dir" in
                    "$PROJECTS_DIR"/.*) continue ;;
                esac
                case "$(basename "$(dirname "$proj_dir")")" in
                    packages|scripts) continue ;;
                esac
                if [ ! -d "$proj_dir/.flox" ]; then
                    echo "$proj_dir"
                fi
            done | sort -u)

            PROJECTS=$(printf "%s\n%s" "$EXISTING_ENVS" "$NEW_PROJECTS" | grep -v "^$" | sort -u)

            if [ -z "$PROJECTS" ]; then
                echo -e "${YELLOW}⚠️  No projects detected${NC}"
                echo -e "${BLUE}💡 Tip: Use Custom path or Deploy from GitHub${NC}"
            else
                SELECTED_PROJECT=$(echo "$PROJECTS" | ui_choose "Detected projects:")
                if [ -n "$SELECTED_PROJECT" ]; then
                    log INFO "Menu: starting project $SELECTED_PROJECT"
                    echo -e "${GREEN}✅ Starting: $SELECTED_PROJECT${NC}"
                    env_start "$SELECTED_PROJECT"
                fi
            fi
            ;;
        *Custom*)
            CUSTOM_PATH=$(ui_input "Path (absolute):" "$PROJECTS_DIR/my-project")
            if [ -z "$CUSTOM_PATH" ]; then
                echo -e "${RED}❌ Path required${NC}"
            elif ! validate_project_path "$CUSTOM_PATH"; then
                echo -e "${RED}❌ Invalid or unsafe path${NC}"
            else
                env_start "$CUSTOM_PATH"
            fi
            ;;
        *GitHub*)
            ui_screen_header "Deploy from GitHub"
            echo -e "${BLUE}🔍 Fetching your GitHub repos...${NC}"
            echo ""
            GITHUB_REPOS=$(list_github_repos)
            if [ -z "$GITHUB_REPOS" ]; then
                echo -e "${YELLOW}All your GitHub repos are already deployed (or no repos found).${NC}"
                return
            fi
            local selected_repo_line
            selected_repo_line=$(echo "$GITHUB_REPOS" | ui_filter_choose "Search GitHub repo")
            SELECTED_REPO="${selected_repo_line%%:*}"
            if [ -n "$SELECTED_REPO" ]; then
                if ! validate_repo_name "$SELECTED_REPO"; then
                    echo -e "${RED}❌ Invalid repository name${NC}"
                    return
                fi
                echo ""
                echo -e "${GREEN}📦 Selected repo: $SELECTED_REPO${NC}"
                echo -e "${BLUE}🚀 Deploying...${NC}"
                echo ""
                deploy_github_project "$SELECTED_REPO"
            fi
            ;;
        *)
            ui_return_back
            return 0
            ;;
    esac
}

action_restart() {
    ui_screen_header "Restart Environment"
    ENV_NAME=$(select_environment "Select environment to restart")
    if [ -n "$ENV_NAME" ]; then
        log INFO "Menu: restarting $ENV_NAME"
        env_restart "$ENV_NAME"
    fi
}

action_stop() {
    ui_screen_header "Stop Environment"
    ENV_NAME=$(select_stop_target "Select environment to stop")
    if [ -n "$ENV_NAME" ]; then
        log INFO "Menu: stopping $ENV_NAME"
        echo -e "${YELLOW}🛑 Stopping $ENV_NAME...${NC}"
        env_stop "$ENV_NAME"
        echo -e "${GREEN}✅ Environment $ENV_NAME stopped!${NC}"
    fi
}

action_remove() {
    ui_screen_header "Remove Environment" danger
    echo -e "${YELLOW}⚠️  WARNING: This will permanently delete the project!${NC}"
    echo ""
    ENV_NAME=$(select_environment "Select environment to remove")
    if [ -n "$ENV_NAME" ]; then
        resolve_project_path_into PROJECT_DIR "$ENV_NAME" || PROJECT_DIR=""
        echo ""
        echo -e "${RED}⚠️  You are about to delete:${NC}"
        echo -e "${YELLOW}   Environment: $ENV_NAME${NC}"
        echo -e "${YELLOW}   Directory: $PROJECT_DIR${NC}"
        echo ""
        if ui_confirm "Confirm deletion?"; then
            log INFO "Menu: removing environment $ENV_NAME (dir: $PROJECT_DIR)"
            if env_remove "$ENV_NAME"; then
                echo -e "${GREEN}✅ Environment removed!${NC}"
            else
                echo -e "${RED}❌ Environment removal incomplete${NC}"
            fi
        else
            echo -e "${BLUE}Cancelled - nothing was deleted${NC}"
        fi
    fi
}

action_rename() {
    ui_screen_header "Rename Environment"
    ENV_NAME=$(select_environment "Select environment to rename")
    if [ -n "$ENV_NAME" ]; then
        resolve_project_path_into PROJECT_DIR "$ENV_NAME" || PROJECT_DIR=""
        echo ""
        echo -e "${BLUE}   Current name: $ENV_NAME${NC}"
        echo -e "${BLUE}   Directory: $PROJECT_DIR${NC}"
        echo ""
        echo -e "${YELLOW}Enter new name:${NC}"
        local new_name
        new_name=$(ui_input "New name" "$ENV_NAME")
        if [ -n "$new_name" ]; then
            new_name="${new_name,,}"
            if ui_confirm "Rename '$ENV_NAME' → '$new_name'?"; then
                log INFO "Menu: renaming environment $ENV_NAME -> $new_name"
                env_rename "$ENV_NAME" "$new_name"
            else
                echo -e "${BLUE}Cancelled${NC}"
            fi
        fi
    fi
}

action_start_all() { ui_screen_header "Start All Environments"; batch_start_all; }
action_stop_all() { ui_screen_header "Stop All Environments"; batch_stop_all; }
action_restart_all() { ui_screen_header "Restart All Environments"; batch_restart_all; }
action_mobile() { show_mobile_guide; }

action_flutter_web() {
    ui_screen_header "Flutter Web Dev"
    local choice
    echo -e "  ${CYAN}s)${NC} Start session"
    echo -e "  ${CYAN}l)${NC} Hot Reload"
    echo -e "  ${CYAN}r)${NC} Hot Restart"
    echo -e "  ${CYAN}a)${NC} Attach terminal"
    echo -e "  ${CYAN}t)${NC} Stop session"
    echo -e "  ${CYAN}v)${NC} Show sessions"
    echo ""
    echo -e "  ${CYAN}x)${NC} Back"
    echo ""
    echo -e "${YELLOW}Choose:${NC} \c"
    ui_read_choice choice

    if [ -z "$choice" ] || ui_is_back_choice "$choice"; then
        ui_return_back
        return 0
    fi

    case "$choice" in
        s)
            local project_dir
            project_dir=$(select_flutter_web_project) || return 1
            start_flutter_web_tmux_session "$project_dir"
            ;;
        l)
            send_flutter_web_key "r" "Hot reload"
            ;;
        r)
            send_flutter_web_key "R" "Hot restart"
            ;;
        a)
            attach_flutter_web_session
            ;;
        t)
            stop_flutter_web_session
            ;;
        v)
            show_flutter_web_sessions
            ;;
        *)
            echo -e "${RED}Invalid option${NC}"
            ;;
    esac
}

action_health() {
    ui_screen_header "Health Check"
    system_monitor_menu
    echo ""
    echo -e "${BLUE}━━━ App Health (PM2) ━━━${NC}"
    health_check_all verbose
    echo ""
    ui_flush_pending_input
    echo -e "${BLUE}Options:${NC}"
    echo -e "  ${CYAN}r)${NC} Refresh current processes"
    echo -e "  ${CYAN}e)${NC} Emergency rescue (verified orphaned developer tools)"
    echo -e "  ${CYAN}v)${NC} Disk details (largest files/directories)"
    echo -e "  ${CYAN}d)${NC} Disk cleanup (files: agent histories/caches/package caches)"
    echo -e "  ${CYAN}s)${NC} Safe process cleanup (RAM/processes only)"
    echo -e "  ${CYAN}m)${NC} MCP process cleanup (local servers)"
    echo -e "  ${CYAN}p)${NC} Stop empty PM2 daemon"
    echo -e "  ${CYAN}c)${NC} Stop all Caddy if no PM2 apps"
    echo -e "  ${CYAN}a)${NC} Auto-fix PM2 app issues"
    echo -e "  ${CYAN}g)${NC} Aggressive process cleanup"
    echo ""
    echo -e "  ${CYAN}x)${NC} Back"
    echo ""
    echo -e "${YELLOW}Choose:${NC} \c"

    local health_choice
    ui_read_choice health_choice

    if [ -z "$health_choice" ] || ui_is_back_choice "$health_choice"; then
        ui_return_back
        return 0
    fi

    case "$health_choice" in
        r)
            ui_skip_next_pause
            return 0
            ;;
        e)
            clear
            emergency_process_rescue_menu
            ;;
        v)
            clear
            disk_usage_details_menu
            ;;
        g)
            clear
            aggressive_cleanup_menu
            ;;
        d)
            clear
            disk_cleanup_menu
            refresh_menu_status_cache_sync >/dev/null 2>&1 || true
            ;;
        s)
            clear
            clean_all_safe_targets
            ;;
        m)
            clear
            mcp_cleanup_menu
            ;;
        p)
            clear
            ui_screen_header "Stop Empty PM2 Daemon"
            stop_empty_pm2_daemon
            ;;
        c)
            clear
            ui_screen_header "Stop Caddy"
            stop_all_caddy_if_no_pm2_apps
            ;;
        a)
            clear
            ui_screen_header "Auto-fix PM2 App Issues"
            auto_fix_known_issues
            echo ""
            echo -e "${BLUE}Updated health status:${NC}"
            echo ""
            health_check_all verbose
            ;;
        *)
            echo -e "${RED}Invalid option${NC}"
            ;;
    esac
}

action_reboot_vm() {
    ui_screen_header "Reboot VM" danger
    echo -e "${YELLOW}Cette action redémarre toute la machine.${NC}"
    echo -e "${YELLOW}Elle coupera les sessions SSH, tmux, Codex, PM2, Caddy et tous les process utilisateur.${NC}"
    echo ""

    if ! ui_confirm "Reboot this VM now?"; then
        echo -e "${BLUE}Cancelled - VM not rebooted.${NC}"
        return 0
    fi

    log WARNING "VM reboot requested from ShipGlows menu"
    if [ "${SHIPGLOWS_REBOOT_DRY_RUN:-0}" = "1" ]; then
        if [ "$(id -u)" -eq 0 ]; then
            echo "systemctl reboot"
        else
            echo "sudo systemctl reboot"
        fi
        return 0
    fi

    echo -e "${RED}Rebooting now...${NC}"
    if [ "$(id -u)" -eq 0 ]; then
        systemctl reboot
    else
        sudo systemctl reboot
    fi
}

action_exit() { echo -e "${GREEN}👋 Goodbye!${NC}"; exit 0; }

