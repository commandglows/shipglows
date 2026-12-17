action_publish() {
    ui_screen_header "Publish to Web"
    if ! command -v caddy >/dev/null 2>&1; then
        echo -e "${RED}❌ Caddy not installed${NC}"
        echo -e "${YELLOW}Install with: sudo apt install caddy${NC}"
        return
    fi
    echo -e "${BLUE}📡 Detecting public IP...${NC}"
    PUBLIC_IP=$(curl -4 -s https://ip.me 2>/dev/null)
    if [ -n "$PUBLIC_IP" ] && validate_public_ipv4 "$PUBLIC_IP"; then
        echo -e "${BLUE}📡 Detected Public IP: ${GREEN}$PUBLIC_IP${NC}"
    else
        echo -e "${YELLOW}⚠️  Could not detect public IP${NC}"
        PUBLIC_IP=$(ui_input "Enter public IP:")
        validate_public_ipv4 "$PUBLIC_IP" || return
    fi
    echo ""
    CACHED_SUBDOMAIN=$(load_secret "DUCKDNS_SUBDOMAIN" 2>/dev/null) || true
    CACHED_TOKEN=$(load_secret "DUCKDNS_TOKEN" 2>/dev/null) || true
    if [ -n "$CACHED_SUBDOMAIN" ] && [ -n "$CACHED_TOKEN" ]; then
        if validate_duckdns_subdomain "$CACHED_SUBDOMAIN" && validate_duckdns_token "$CACHED_TOKEN"; then
            echo -e "${GREEN}📋 Cached subdomain: ${CYAN}$CACHED_SUBDOMAIN${NC}"
            if ui_confirm "Use cached DuckDNS credentials?"; then
                DUCKDNS_SUBDOMAIN="$CACHED_SUBDOMAIN"
                DUCKDNS_TOKEN="$CACHED_TOKEN"
            else
                CACHED_SUBDOMAIN=""
                CACHED_TOKEN=""
            fi
        else
            warning "Cached DuckDNS credentials are invalid and will be ignored"
            CACHED_SUBDOMAIN=""
            CACHED_TOKEN=""
        fi
    fi
    if [ -z "$CACHED_SUBDOMAIN" ] || [ -z "$CACHED_TOKEN" ]; then
        DUCKDNS_SUBDOMAIN=$(ui_input "DuckDNS Subdomain (without .duckdns.org):" "my-subdomain")
        validate_duckdns_subdomain "$DUCKDNS_SUBDOMAIN" || return
        DUCKDNS_TOKEN=$(ui_input "DuckDNS Token:" "your-token-here" "--password")
        validate_duckdns_token "$DUCKDNS_TOKEN" || return
        save_secret "DUCKDNS_SUBDOMAIN" "$DUCKDNS_SUBDOMAIN"
        save_secret "DUCKDNS_TOKEN" "$DUCKDNS_TOKEN"
    fi
    echo ""
    echo -e "${BLUE}🌐 Updating DuckDNS...${NC}"
    DUCKDNS_RESPONSE=$(
        curl -fsS --get "https://www.duckdns.org/update" \
            --data-urlencode "domains=$DUCKDNS_SUBDOMAIN" \
            --data-urlencode "token=$DUCKDNS_TOKEN" \
            --data-urlencode "ip=$PUBLIC_IP" \
            2>/dev/null
    )
    if [ "$DUCKDNS_RESPONSE" = "OK" ]; then
        log INFO "DuckDNS updated: $DUCKDNS_SUBDOMAIN → $PUBLIC_IP"
        echo -e "${GREEN}✅ DuckDNS updated successfully${NC}"
    else
        log ERROR "DuckDNS update failed for $DUCKDNS_SUBDOMAIN: $DUCKDNS_RESPONSE"
        echo -e "${RED}❌ DuckDNS update failed: $DUCKDNS_RESPONSE${NC}"
        return
    fi
    echo ""
    ENV_NAME=$(select_environment "Select environment to publish")
    [ -z "$ENV_NAME" ] && return
    pm2_port_load PORT "$ENV_NAME" || PORT=""
    if [ -z "$PORT" ]; then echo -e "${RED}❌ Could not get port for $ENV_NAME${NC}"; return; fi
    DOMAIN="${DUCKDNS_SUBDOMAIN}.duckdns.org"
    CADDYFILE="/etc/caddy/Caddyfile"
    [ -f "$CADDYFILE" ] && sudo cp "$CADDYFILE" "${CADDYFILE}.backup.$(date +%s)" 2>/dev/null
    echo -e "${BLUE}🔧 Generating Caddyfile with all online environments...${NC}"
    ROUTES=""
    environment_names_load ALL_ENVS || ALL_ENVS=""
    SELECTED_INCLUDED=false
    if [ -n "$ALL_ENVS" ]; then
        while IFS= read -r env; do
            [ -z "$env" ] && continue
            local env_status="" env_port=""
            pm2_status_load env_status "$env" || true
            pm2_port_load env_port "$env" || env_port=""
            if [ "$env_status" = "online" ] && [ -n "$env_port" ]; then
                ROUTES="${ROUTES}    reverse_proxy /${env}* localhost:${env_port}"$'\n'
                echo -e "  ${GREEN}✓${NC} /${env} → localhost:${env_port}"
                [ "$env" = "$ENV_NAME" ] && SELECTED_INCLUDED=true
            fi
        done <<< "$ALL_ENVS"
    fi
    if [ "$SELECTED_INCLUDED" = "false" ]; then
        ROUTES="${ROUTES}    reverse_proxy /${ENV_NAME}* localhost:${PORT}"$'\n'
        echo -e "  ${GREEN}✓${NC} /${ENV_NAME} → localhost:${PORT} (selected)"
    fi
    sudo tee "$CADDYFILE" > /dev/null << EOF
${DOMAIN} {
${ROUTES}    encode gzip
}
EOF
    log INFO "Caddyfile generated for $DOMAIN with routes for all online environments"
    echo -e "${GREEN}✅ Caddyfile generated with all routes${NC}"
    echo -e "${BLUE}🔄 Starting/reloading system Caddy for explicit HTTPS publish...${NC}"
    sudo systemctl start caddy 2>/dev/null || true
    if sudo systemctl reload caddy; then
        log INFO "Caddy reloaded successfully for $DOMAIN"
        echo -e "${GREEN}✅ Caddy reloaded${NC}"
        echo ""
        echo -e "${GREEN}🎉 SUCCESS! Published URLs:${NC}"
        if [ -n "$ALL_ENVS" ]; then
            while IFS= read -r env; do
                [ -z "$env" ] && continue
                local env_s="" env_p=""
                pm2_status_load env_s "$env" || true
                pm2_port_load env_p "$env" || env_p=""
                [ "$env_s" = "online" ] && [ -n "$env_p" ] && echo -e "${CYAN}   https://$DOMAIN/$env${NC}"
            done <<< "$ALL_ENVS"
        fi
        local selected_status=""
        pm2_status_load selected_status "$ENV_NAME" || true
        if ! echo "$ALL_ENVS" | grep -q "^${ENV_NAME}$" || [ "$selected_status" != "online" ]; then
            echo -e "${CYAN}   https://$DOMAIN/$ENV_NAME${NC} (selected)"
        fi
        echo ""
    else
        log ERROR "Failed to reload Caddy for $DOMAIN"
        echo -e "${RED}❌ Failed to reload Caddy${NC}"
        echo -e "${YELLOW}Check logs with: sudo journalctl -u caddy -n 50${NC}"
    fi
}

action_adv_help() { show_help; }
action_cleanup() {
    local rc=0
    disk_cleanup_menu || rc=$?
    # An explicit return to the root menu must not wait on the status refresh.
    # That refresh can take several seconds under disk pressure, which makes
    # the completed cleanup screen appear stuck after the operator presses x.
    if [ "${SHIPGLOWS_RETURN_TO_MAIN_MENU:-false}" = "true" ]; then
        return "$rc"
    fi
    if ui_should_skip_next_pause; then
        ui_skip_next_pause
        return "$rc"
    fi
    refresh_menu_status_cache_sync >/dev/null 2>&1 || true
    return "$rc"
}
action_updates() {
    local rc=0
    updates_menu || rc=$?
    if ui_should_skip_next_pause; then
        ui_skip_next_pause
        return "$rc"
    fi
    refresh_menu_status_cache_sync >/dev/null 2>&1 || true
    return "$rc"
}
action_tools() { show_tools_status; }
action_install_sdk() { install_sdk_menu; }

# ============================================================================
# MENU ITEM DEFINITIONS (shared between gum and bash menus)
# ============================================================================

MAIN_MENU_ITEMS=(
    "d|📊 Dashboard|action_dashboard"
    "e|🚀 Deploy / Start|action_deploy"
    "m|🧭 Environments|action_environments_menu"
    "t|🧰 Tools|action_tools_web_menu"
    "s|⚙️ System|action_system_menu"
    "a|🤖 Agents|action_agents_ci_menu"
    "f|🚢 ShipGlows|action_shipglows_overview"
    "h|❓ Help|action_adv_help"
    "x|👋 Exit|action_exit"
)

ENVIRONMENT_MENU_ITEMS=(
    "r|🔄 Restart|action_restart"
    "t|🛑 Stop|action_stop"
    "w|🗑️ Remove|action_remove"
    "y|✏️ Rename|action_rename"
    "a|▶️ Start All|action_start_all"
    "o|⏹️ Stop All|action_stop_all"
    "b|🔁 Restart All|action_restart_all"
    "l|📝 Logs|action_view_logs"
    "n|📁 Navigate|action_navigate"
    "x|↩️ Back|__EXIT__"
)

TOOLS_WEB_MENU_ITEMS=(
    "g|📱 Flutter Web - tmux hot reload|action_flutter_web"
    "p|🌐 Publish - Configure HTTPS (Caddy + DuckDNS)|action_publish"
    "i|🔍 Inspector - Toggle browser web inspector|action_inspector"
    "m|🤳 Mobile Guide - Setup Android + Expo|action_mobile"
    "f|📦 Install SDK - Flutter, Dart...|action_install_sdk"
    "v|🧪 Tools Status - Voir les outils installés|action_tools"
    "x|↩️ Back|__EXIT__"
)

SYSTEM_MENU_ITEMS=(
    "h|🩺 Health Check - RAM, disk, processes, crash loops|action_health"
    "u|⬆️ Updates - Check & update packages|action_updates"
    "k|🧹 Cleanup - Disk details, PM2 logs, caches|action_cleanup"
    "0|🔌 Reboot VM - Restart this server|action_reboot_vm"
    "j|🔐 Session Identity - View or reset session|action_session"
    "c|🌐 Local Setup - Show server address for tunnels|action_local_connection_info"
    "x|↩️ Back|__EXIT__"
)

AGENTS_CI_MENU_ITEMS=(
    "g|🐙 GitHub Login - gh auth for deploys|action_github_auth"
    "q|🧠 MCP / Codex - Auth and launcher|action_mcp_menu"
    "u|🗄️ Turso - DB auth and schema checks|action_turso_setup"
    "z|🏗️ Blacksmith - CI runners and Testbox setup|action_blacksmith_setup"
    "x|↩️ Back|__EXIT__"
)

# Legacy: ADVANCED_MENU_ITEMS kept for action_advanced fallback
ADVANCED_MENU_ITEMS=(
    "x|↩️ Back|__EXIT__"
)

print_menu_shortcut_usage() {
    echo -e "${BLUE}Usage:${NC} sg [menu shortcut ...]" >&2
    echo -e "${BLUE}Examples:${NC} sg t    |    sg m n    |    sg a q" >&2
    echo -e "${BLUE}Codex launcher:${NC} sg codex [mcp ...]" >&2
    echo "" >&2
    echo -e "${BLUE}Available menu keys:${NC}" >&2

    local item key label action
    for item in "${MAIN_MENU_ITEMS[@]}"; do
        IFS='|' read -r key label action <<< "$item"
        [ "$key" = "---" ] && continue
        [ -z "$action" ] && continue
        echo -e "  ${CYAN}${key})${NC} ${label}" >&2
    done
}

menu_items_for_action() {
    case "${1:-}" in
        action_environments_menu) printf '%s\n' "${ENVIRONMENT_MENU_ITEMS[@]}" ;;
        action_tools_web_menu) printf '%s\n' "${TOOLS_WEB_MENU_ITEMS[@]}" ;;
        action_system_menu) printf '%s\n' "${SYSTEM_MENU_ITEMS[@]}" ;;
        action_agents_ci_menu) printf '%s\n' "${AGENTS_CI_MENU_ITEMS[@]}" ;;
        action_advanced) printf '%s\n' "${ADVANCED_MENU_ITEMS[@]}" ;;
        *) return 1 ;;
    esac
}

resolve_menu_shortcut_action() {
    local raw_choice="${1:-}"
    shift || true
    local items=("$@")

    if [ ${#items[@]} -eq 0 ]; then
        items=("${MAIN_MENU_ITEMS[@]}")
    fi

    local choice
    choice=$(_ui_normalize_choice "$raw_choice")

    [ -n "$choice" ] || return 1

    local item key label action label_choice
    for item in "${items[@]}"; do
        IFS='|' read -r key label action <<< "$item"
        [ "$key" = "---" ] && continue
        [ -z "$action" ] && continue

        if [ "$choice" = "$(_ui_normalize_choice "$key")" ]; then
            printf '%s\n' "$action"
            return 0
        fi

        label_choice=$(_ui_normalize_choice "$label")
        if [ "$choice" = "$label_choice" ]; then
            printf '%s\n' "$action"
            return 0
        fi
    done

    return 1
}

run_menu_shortcut() {
    if [ "${1:-}" = "codex" ] || [ "${1:-}" = "co" ]; then
        shift
        action_codex_launcher "$@"
        return $?
    fi

    if [ "$#" -lt 1 ]; then
        error "Expected at least one menu shortcut argument."
        print_menu_shortcut_usage
        return 2
    fi

    local current_items=("${MAIN_MENU_ITEMS[@]}")
    local action=""
    local token menu_items index=0

    for token in "$@"; do
        if ! action=$(resolve_menu_shortcut_action "$token" "${current_items[@]}"); then
            error "Unknown ShipGlows menu shortcut at position $((index + 1)): $token"
            print_menu_shortcut_usage
            return 2
        fi

        if menu_items=$(menu_items_for_action "$action"); then
            mapfile -t current_items <<< "$menu_items"
        elif [ $index -lt $(($# - 1)) ]; then
            error "Menu shortcut path is too deep after: $token"
            print_menu_shortcut_usage
            return 2
        fi

        index=$((index + 1))
    done

    log INFO "Menu shortcut path: $* -> $action"
    "$action"
}

# action_advanced needs to be defined after ADVANCED_MENU_ITEMS
# Each menu file (shipglows_devserver_gum.sh / shipglows_devserver_bash.sh) provides its own implementation
show_shipglows_menu() {
    local CHANGELOG_FILE="$(dirname "$(dirname "${BASH_SOURCE[0]}")")/CHANGELOG.md"

    while true; do
        clear
        ui_screen_header "ShipGlows Overview"

        echo -e "${BLUE}Project data is read from each project's local shipglows_data/ corpus.${NC}"
        echo ""

        echo -e "${GREEN}Choose:${NC}"
        echo ""
        echo -e "  ${CYAN}t)${NC} 📋 Tasks       — Browse all projects & tasks"
        echo -e "  ${CYAN}p)${NC} 🔴 Priorities  — Show P0 & P1 tasks only"
        echo -e "  ${CYAN}c)${NC} 📝 Changelog   — View recent changes"
        echo -e "  ${CYAN}a)${NC} 📊 Audit Log   — Review quality scores"
        echo ""
        echo -e "  ${CYAN}x)${NC} ← Back"
        echo ""
        echo -e "${YELLOW}Your choice:${NC} \c"
        ui_read_choice sg_choice

        case $sg_choice in
            t)
                echo -e "${YELLOW}Open a project-local:${NC} shipglows_data/workflow/TASKS.md"
                sleep 2
                ;;
            p)
                echo -e "${YELLOW}Priorities are project-local:${NC} shipglows_data/workflow/TASKS.md"
                sleep 2
                ;;
            c)
                if [ -f "$CHANGELOG_FILE" ]; then
                    less -R "$CHANGELOG_FILE"
                else
                    echo -e "${RED}❌ CHANGELOG.md not found at:${NC} $CHANGELOG_FILE"
                    sleep 2
                fi
                ;;
            a)
                echo -e "${YELLOW}Audit logs are project-local:${NC} shipglows_data/workflow/AUDIT_LOG.md"
                sleep 2
                ;;
            x|q)
                ui_return_back
                return 0
                ;;
            *)
                echo -e "${RED}❌ Invalid option${NC}"
                sleep 1
                ;;
        esac
    done
}

# Help documentation (paginated)
show_help() {
    local page=1
    local total_pages=4

    while true; do
        clear
        ui_screen_header "ShipGlows Help (Page $page/$total_pages)"

        case $page in
            1)
                echo -e "${GREEN}🚀 QUICKSTART GUIDE${NC}"
                echo ""
                echo -e "${YELLOW}First time? Follow these steps:${NC}"
                echo ""
                echo -e "  ${CYAN}Step 1:${NC} ${GREEN}Have a project ready${NC}"
                echo -e "         Place your project in ${YELLOW}$PROJECTS_DIR${NC}"
                echo -e "         (or clone from GitHub using Deploy → ${YELLOW}c${NC} Deploy from GitHub)"
                echo ""
                echo -e "  ${CYAN}Step 2:${NC} ${GREEN}Start your project${NC}"
                echo -e "         From main menu, press ${YELLOW}e${NC} (Deploy)"
                echo -e "         Then press ${YELLOW}a${NC} (Auto-detect)"
                echo -e "         Select your project from the list"
                echo ""
                echo -e "  ${CYAN}Step 3:${NC} ${GREEN}Access your app${NC}"
                echo -e "         Your app runs on ${YELLOW}http://localhost:<port>${NC}"
                echo -e "         Check the Dashboard (${YELLOW}d${NC}) to see the port"
                echo ""
                echo -e "  ${CYAN}Step 4:${NC} ${GREEN}Publish to web (optional)${NC}"
                echo -e "         Press ${YELLOW}t${NC} (Tools) then ${YELLOW}p${NC} (Publish)"
                echo ""
                echo -e "${BLUE}┌───────────────────────────────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC} ${YELLOW}Quick Reference:${NC}                                              ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}   ${CYAN}d${NC} Dashboard  ${CYAN}e${NC} Deploy/Start  ${CYAN}m${NC} Environments  ${CYAN}t${NC} Tools       ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}   ${CYAN}s${NC} System  ${CYAN}a${NC} Agents  ${CYAN}f${NC} ShipGlows  ${CYAN}h${NC} Help  ${CYAN}x${NC} Exit         ${BLUE}│${NC}"
                echo -e "${BLUE}└───────────────────────────────────────────────────────────────┘${NC}"
                ;;
            2)
                echo -e "${GREEN}📐 HOW SHIPGLOWS WORKS${NC}"
                echo ""
                echo -e "${BLUE}┌─────────────────────────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC}  You select a project from the menu                      ${BLUE}│${NC}"
                echo -e "${BLUE}└─────────────────────────────────────────────────────────┘${NC}"
                echo -e "                              ${YELLOW}│${NC}"
                echo -e "                              ${YELLOW}▼${NC}"
                echo -e "${BLUE}┌─────────────────────────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC}  ShipGlows checks: does project have ${CYAN}.flox${NC} directory?  ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  ${GREEN}✓ Yes${NC} → use existing    ${YELLOW}✗ No${NC} → create & configure     ${BLUE}│${NC}"
                echo -e "${BLUE}└─────────────────────────────────────────────────────────┘${NC}"
                echo -e "                              ${YELLOW}│${NC}"
                echo -e "                              ${YELLOW}▼${NC}"
                echo -e "${BLUE}┌─────────────────────────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC}  Auto-detect project type & dev command:                 ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  • package.json → ${CYAN}npm/yarn/pnpm dev${NC}                     ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  • requirements.txt → ${CYAN}./venv/bin/python main.py${NC}        ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  • Cargo.toml → ${CYAN}cargo run${NC}                              ${BLUE}│${NC}"
                echo -e "${BLUE}└─────────────────────────────────────────────────────────┘${NC}"
                echo -e "                              ${YELLOW}│${NC}"
                echo -e "                              ${YELLOW}▼${NC}"
                echo -e "${BLUE}┌─────────────────────────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC}  Create ${CYAN}ecosystem.config.cjs${NC} for PM2:                   ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  ${YELLOW}script:${NC} bash -c \"flox activate -- <dev command>\"       ${BLUE}│${NC}"
                echo -e "${BLUE}└─────────────────────────────────────────────────────────┘${NC}"
                echo -e "                              ${YELLOW}│${NC}"
                echo -e "                              ${YELLOW}▼${NC}"
                echo -e "${BLUE}┌─────────────────────────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC}  PM2 manages the process:                                ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  ${GREEN}• Auto-restart on crash${NC}                                ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  ${GREEN}• Logs captured${NC}                                        ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}  ${GREEN}• Port management${NC}                                      ${BLUE}│${NC}"
                echo -e "${BLUE}└─────────────────────────────────────────────────────────┘${NC}"
                ;;
            3)
                echo -e "${GREEN}🛠️  SUPPORTED TECHNOLOGIES${NC}"
                echo ""
                echo -e "${BLUE}┌──────────────────┬────────────────────────────────────┐${NC}"
                echo -e "${BLUE}│${NC} ${YELLOW}Language/Stack${NC}   ${BLUE}│${NC} ${YELLOW}Detection & Commands${NC}               ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}Node.js${NC}          ${BLUE}│${NC} package.json                       ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → npm/yarn/pnpm install & dev      ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}JavaScript${NC}       ${BLUE}│${NC} package.json + .js/.mjs/.cjs       ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → npm/pnpm dev (Node runtime)      ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}TypeScript${NC}       ${BLUE}│${NC} tsconfig.json + .ts/.tsx           ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → native via Vite/Astro/Next/tsx   ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}Vue${NC}              ${BLUE}│${NC} vue / @astrojs/vue in package.json ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → Vite, Vue CLI, Astro islands     ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}Python${NC}           ${BLUE}│${NC} requirements.txt / pyproject.toml  ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → venv + pip install + python      ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}Rust${NC}             ${BLUE}│${NC} Cargo.toml                         ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → cargo run                        ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}Go${NC}               ${BLUE}│${NC} go.mod                             ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → go run .                         ${BLUE}│${NC}"
                echo -e "${BLUE}├──────────────────┼────────────────────────────────────┤${NC}"
                echo -e "${BLUE}│${NC} ${CYAN}Flutter/Dart${NC}     ${BLUE}│${NC} pubspec.yaml                       ${BLUE}│${NC}"
                echo -e "${BLUE}│${NC}                  ${BLUE}│${NC} → flutter web / dart run          ${BLUE}│${NC}"
                echo -e "${BLUE}└──────────────────┴────────────────────────────────────┘${NC}"
                echo ""
                echo -e "${GREEN}📦 FRAMEWORKS AUTO-DETECTED${NC}"
                echo ""
                echo -e "  ${CYAN}•${NC} Next.js     → ${YELLOW}npm dev -p \$PORT${NC}"
                echo -e "  ${CYAN}•${NC} Astro       → ${YELLOW}npm dev -- --port \$PORT --host${NC}"
                echo -e "  ${CYAN}•${NC} Vite        → ${YELLOW}npm dev -- --port \$PORT --host${NC}"
                echo -e "  ${CYAN}•${NC} Vue (Vite)  → ${YELLOW}npm dev -- --port \$PORT --host${NC}"
                echo -e "  ${CYAN}•${NC} Vue CLI     → ${YELLOW}vue-cli-service serve --port \$PORT${NC}"
                echo -e "  ${CYAN}•${NC} Astro + Vue → ${YELLOW}@astrojs/vue islands via astro dev${NC}"
                echo -e "  ${CYAN}•${NC} Nuxt        → ${YELLOW}npm dev --port \$PORT${NC}"
                echo -e "  ${CYAN}•${NC} Expo        → ${YELLOW}npx expo start --dev-client --tunnel${NC}"
                echo -e "  ${CYAN}•${NC} Flutter Web → ${YELLOW}flutter run -d web-server --web-port \$PORT${NC}"
                echo -e "  ${CYAN}•${NC} Dart        → ${YELLOW}dart pub get && dart run${NC}"
                echo -e "  ${CYAN}•${NC} Django      → ${YELLOW}python manage.py runserver 0.0.0.0:\$PORT${NC}"
                echo -e "  ${CYAN}•${NC} Flask/FastAPI → ${YELLOW}python app.py${NC} or ${YELLOW}python main.py${NC}"
                echo ""
                echo -e "${GREEN}🔧 ENVIRONMENT ISOLATION${NC}"
                echo ""
                echo -e "  ${CYAN}Flox${NC} provides reproducible, isolated environments"
                echo -e "  Each project gets its own dependencies via Nix"
                ;;
            4)
                echo -e "${GREEN}🔍 WEB INSPECTOR (Visual Selection)${NC}"
                echo ""
                echo -e "  Inject a visual element selector into your web app:"
                echo ""
                echo -e "  ${CYAN}•${NC} Inject/remove manually via ${YELLOW}Tools & Web → Inspector${NC}"
                echo -e "  ${CYAN}•${NC} Shows numbered buttons on every ${YELLOW}<div>${NC} element"
                echo -e "  ${CYAN}•${NC} ${GREEN}Click${NC} → Copy XPath to clipboard"
                echo -e "  ${CYAN}•${NC} ${GREEN}Long-press${NC} → Screenshot menu:"
                echo -e "      - Copy to clipboard"
                echo -e "      - Download PNG"
                echo -e "      - Upload & copy URL (imgbb)"
                echo ""
                echo -e "${GREEN}🖥️  ERUDA CONSOLE${NC}"
                echo ""
                echo -e "  Mobile-friendly developer console injected with the inspector script:"
                echo ""
                echo -e "  ${CYAN}•${NC} View console.log output"
                echo -e "  ${CYAN}•${NC} Inspect network requests"
                echo -e "  ${CYAN}•${NC} View DOM elements"
                echo -e "  ${CYAN}•${NC} Debug JavaScript errors"
                echo -e "  ${CYAN}•${NC} Check storage (localStorage, cookies)"
                echo ""
                echo -e "${YELLOW}💡 Both tools are injected via:${NC}"
                echo -e "   ${CYAN}injectors/web-inspector.js${NC}"
                ;;
        esac

        echo ""
        echo -e "${CYAN}──────────────────────────────────────────────────${NC}"
        echo -e "  ${CYAN}p${NC} Previous   ${CYAN}n${NC} Next   ${CYAN}a-d${NC} Jump   ${CYAN}x${NC} Back"
        echo -e "${CYAN}──────────────────────────────────────────────────${NC}"
        echo ""
        echo -e "${YELLOW}[$page/$total_pages]:${NC} \c"
        ui_read_choice help_choice

        case $help_choice in
            ""|n)
                if [ $page -lt $total_pages ]; then
                    page=$((page + 1))
                fi
                ;;
            p|b)
                if [ $page -gt 1 ]; then
                    page=$((page - 1))
                fi
                ;;
            x|q)
                ui_return_back
                return
                ;;
            a) page=1 ;;
            b) page=2 ;;
            c) page=3 ;;
            d) page=4 ;;
        esac
    done
}
show_mobile_guide() {
    clear
    ui_screen_header "Guide Mobile — Expo + Android"
    echo -e "Ce guide configure ton téléphone Android pour le dev en live."
    echo -e "Suis les étapes dans l'ordre. Ce qui est déjà fait sera ignoré."
    echo ""
    ui_pause "Appuie sur une touche pour commencer..."

    # ── ÉTAPE 1 : EAS CLI ──────────────────────────────────────────────────
    clear
    ui_screen_header "ÉTAPE 1/4 — Installation de EAS CLI"
    if command -v eas >/dev/null 2>&1; then
        local eas_ver
        eas_ver=$(eas --version 2>/dev/null | head -1)
        echo -e "  ${GREEN}✅ EAS CLI déjà installé${NC} ($eas_ver)"
    else
        echo -e "  ${YELLOW}⚠️  EAS CLI non trouvé. Installation...${NC}"
        echo ""
        npm install -g eas-cli
        if command -v eas >/dev/null 2>&1; then
            echo -e "  ${GREEN}✅ EAS CLI installé${NC}"
        else
            echo -e "  ${RED}❌ Échec de l'installation. Vérifie que npm est dispo.${NC}"
            echo ""
            ui_pause "Appuie sur une touche pour quitter le guide..."
            return 1
        fi
    fi
    echo ""
    ui_pause "Appuie sur une touche pour l'étape suivante..."

    # ── ÉTAPE 2 : Connexion EAS ────────────────────────────────────────────
    clear
    ui_screen_header "ÉTAPE 2/4 — Connexion Expo"
    local eas_user
    eas_user=$(eas whoami 2>/dev/null)
    if [ -n "$eas_user" ] && [[ "$eas_user" != *"Not logged"* ]]; then
        echo -e "  ${GREEN}✅ Connecté en tant que: $eas_user${NC}"
    else
        echo -e "  ${YELLOW}⚠️  Pas connecté à Expo. Lance la connexion...${NC}"
        echo ""
        eas login
        eas_user=$(eas whoami 2>/dev/null)
        if [ -n "$eas_user" ] && [[ "$eas_user" != *"Not logged"* ]]; then
            echo -e "  ${GREEN}✅ Connecté en tant que: $eas_user${NC}"
        else
            echo -e "  ${RED}❌ Connexion échouée. Réessaie depuis le guide.${NC}"
            echo ""
            ui_pause "Appuie sur une touche pour quitter..."
            return 1
        fi
    fi
    echo ""
    ui_pause "Appuie sur une touche pour l'étape suivante..."

    # ── ÉTAPE 3 : Build APK ────────────────────────────────────────────────
    clear
    ui_screen_header "ÉTAPE 3/4 — Build APK développement"
    echo -e "  ${BLUE}ℹ️  C'est la seule étape longue (10-15 min).${NC}"
    echo -e "  ${BLUE}   Le build tourne sur les serveurs Expo, pas sur ce serveur.${NC}"
    echo -e "  ${BLUE}   Tu fais ça UNE SEULE FOIS. Ensuite, l'APK reste sur ton tel.${NC}"
    echo ""

    # Lister les projets Expo disponibles
    local expo_projects=""
    for d in "$PROJECTS_DIR"/*/; do
        [ -f "${d}package.json" ] || continue
        if grep -q '"expo"' "${d}package.json" 2>/dev/null || grep -q '"expo-router"' "${d}package.json" 2>/dev/null; then
            expo_projects="$expo_projects$(basename "$d")\n"
        fi
    done
    expo_projects=$(printf "%b" "$expo_projects" | grep -v "^$")

    if [ -z "$expo_projects" ]; then
        echo -e "  ${YELLOW}⚠️  Aucun projet Expo trouvé dans $PROJECTS_DIR${NC}"
        echo -e "  ${BLUE}   Déploie d'abord ton projet depuis le menu principal (e = Deploy).${NC}"
        echo ""
        ui_pause "Appuie sur une touche pour quitter..."
        return 0
    fi

    local selected_project
    selected_project=$(echo "$expo_projects" | ui_choose "Sélectionne ton projet Expo:")

    if [ -z "$selected_project" ]; then
        echo -e "${BLUE}Annulé${NC}"
        return 0
    fi

    local project_dir="$PROJECTS_DIR/$selected_project"
    echo ""
    echo -e "  ${GREEN}Projet: $selected_project${NC}"
    echo ""
    echo -e "  ${YELLOW}Lancer le build Android? (o/y/N):${NC} \c"
    ui_read_choice build_confirm
    echo ""

    if [[ "$build_confirm" =~ ^(o|oui|y|yes)$ ]]; then
        echo ""
        echo -e "  ${BLUE}🔨 Build en cours... (ne ferme pas ce terminal)${NC}"
        echo ""
        cd "$project_dir" && eas build --profile development --platform android
        echo ""
        echo -e "  ${GREEN}✅ Build terminé ! Télécharge l'APK depuis le lien ci-dessus.${NC}"
        echo -e "  ${BLUE}   Installe-le sur ton téléphone Android.${NC}"
    else
        echo -e "  ${BLUE}Build ignoré — si tu as déjà l'APK sur ton tel, c'est bon.${NC}"
    fi
    echo ""
    ui_pause "Appuie sur une touche pour l'étape suivante..."

    # ── ÉTAPE 4 : Démarrer le serveur Metro ───────────────────────────────
    clear
    ui_screen_header "ÉTAPE 4/4 — Serveur développement"
    echo -e "  ${BLUE}Démarrage de $selected_project avec tunnel Expo...${NC}"
    echo ""
    env_start "$selected_project"
    echo ""

    # Attendre quelques secondes que le tunnel s'initialise
    echo -e "  ${BLUE}⏳ Attente de l'URL du tunnel (15 sec)...${NC}"
    sleep 15

    # Extraire l'URL du tunnel depuis les logs PM2
    local tunnel_url
    tunnel_url=$(pm2 logs "$selected_project" --lines 50 --nostream 2>/dev/null \
        | grep -oE 'https?://[a-zA-Z0-9._-]+\.exp\.direct[^ ]*' \
        | tail -1)

    echo ""
    ui_screen_header "Tout est prêt !" success
    if [ -n "$tunnel_url" ]; then
        echo -e "  ${YELLOW}URL du tunnel:${NC}"
        echo -e "  ${CYAN}$tunnel_url${NC}"
        echo ""
        echo -e "  ${BLUE}1. Ouvre l'APK dev build sur ton téléphone${NC}"
        echo -e "  ${BLUE}2. Entre cette URL ou scanne le QR${NC}"
        echo -e "  ${BLUE}3. Modifie ton code → l'app se recharge automatiquement 🎉${NC}"
    else
        echo -e "  ${YELLOW}URL pas encore visible — vérifie les logs:${NC}"
        echo -e "  ${CYAN}pm2 logs $selected_project --lines 30${NC}"
        echo ""
        echo -e "  ${BLUE}1. Ouvre l'APK dev build sur ton téléphone${NC}"
        echo -e "  ${BLUE}2. Entre l'URL exp:// depuis les logs${NC}"
        echo -e "  ${BLUE}3. Modifie ton code → l'app se recharge automatiquement 🎉${NC}"
    fi
    echo ""
    ui_pause "Appuie sur une touche pour revenir au menu..."
}

# PM2 health is evaluated lazily by the menu/header and health surfaces. Library
# sourcing must remain side-effect free for shortcuts that do not need PM2.
