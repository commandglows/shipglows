# ============================================================================
# ACTION HANDLERS — Grouped Menus
# ============================================================================

action_view_logs() {
    ui_screen_header "View Application Logs"
    ENV_NAME=$(select_environment "Select environment to view logs")
    if [ -n "$ENV_NAME" ]; then view_environment_logs "$ENV_NAME"; fi
}

action_navigate() {
    ui_screen_header "Navigate Projects"
    local HOME_DIR
    HOME_DIR=$(eval echo "~")
    local folders=() folder_data=""
    home_folders_load folder_data "$HOME_DIR" || folder_data=""
    [ -n "$folder_data" ] && mapfile -t folders <<< "$folder_data"
    if [ ${#folders[@]} -eq 0 ]; then
        echo -e "${RED}❌ No folders found in $HOME_DIR${NC}"
    else
        local SELECTED
        SELECTED=$(ui_choose --folders "Select folder to open:" "${folders[@]}") || return 0
        if [ -n "$SELECTED" ]; then
            echo -e "${GREEN}📁 Opening: $SELECTED${NC}"
            cd "$SELECTED" && exec $SHELL
        fi
    fi
}

action_open_code() {
    ui_screen_header "Open Code Directory"
    local HOME_DIR
    HOME_DIR=$(eval echo "~")
    local folders=() folder_data=""
    home_folders_load folder_data "$HOME_DIR" || folder_data=""
    [ -n "$folder_data" ] && mapfile -t folders <<< "$folder_data"
    if [ ${#folders[@]} -eq 0 ]; then
        echo -e "${RED}❌ No folders found in $HOME_DIR${NC}"
    else
        local SELECTED
        SELECTED=$(ui_choose --folders "Select folder to open:" "${folders[@]}") || return 0
        if [ -n "$SELECTED" ]; then
            echo -e "${GREEN}📂 Opening: $SELECTED${NC}"
            cd "$SELECTED" && exec $SHELL
        fi
    fi
}

action_inspector() {
    ui_screen_header "Toggle Web Inspector"
    ENV_NAME=$(select_environment "Select environment for web inspector")
    if [ -n "$ENV_NAME" ]; then
        resolve_project_launch_path_into PROJECT_DIR "$ENV_NAME" || PROJECT_DIR=""
        if [ -z "$PROJECT_DIR" ]; then
            echo -e "${RED}❌ Project not found: $ENV_NAME${NC}"
        else
            log INFO "Menu: toggling web inspector for $ENV_NAME ($PROJECT_DIR)"
            toggle_web_inspector "$PROJECT_DIR"
            env_restart "$ENV_NAME"
        fi
    fi
}

action_session() {
    ui_screen_header "Session Identity Management"
    display_session_banner
    echo ""
    get_session_info
    echo ""
    local session_choice
    session_choice=$(printf '%s\n' "Reset Session Identity" "Back" | ui_choose "Options:") || {
        ui_return_back
        return 0
    }
    if ui_is_back_selection "$session_choice"; then
        ui_return_back
        return 0
    fi
    if [ "$session_choice" = "Reset Session Identity" ]; then
        reset_session
        echo ""
        echo -e "${GREEN}New session identity:${NC}"
        display_session_banner
    fi
}

action_local_connection_info() {
    ui_screen_header "Local Connection Setup"
    echo -e "${BLUE}This screen gives the address to enter in the local ShipGlows menu.${NC}"
    echo -e "${YELLOW}On your local machine: open 'urls', press 'c', then enter this server address.${NC}"
    echo ""

    local public_ip
    public_ip=$(curl -4 -s --max-time 5 https://ip.me 2>/dev/null || true)
    if [[ "$public_ip" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
        echo -e "  ${BLUE}Server IP:${NC}   ${GREEN}$public_ip${NC}"
    else
        echo -e "  ${BLUE}Server IP:${NC}   ${YELLOW}not detected automatically${NC}"
    fi

    echo -e "  ${BLUE}SSH user:${NC}    ${GREEN}$(whoami)${NC}"
    echo -e "  ${BLUE}SSH target:${NC}  ${GREEN}$(whoami)@${public_ip:-SERVER_IP}${NC}"
    echo ""
    echo -e "${YELLOW}The server does not need your local IP for tunnels.${NC}"
    echo -e "${YELLOW}Your local machine initiates SSH to this server, then ShipGlows opens tunnels from there.${NC}"
}

action_mcp_auth_setup() {
    ui_screen_header "MCP Auth Setup"
    echo -e "${BLUE}Run MCP OAuth from your local machine, not from this remote server.${NC}"
    echo -e "${YELLOW}Your browser receives a localhost callback, so the local ShipGlows helper must create the temporary SSH tunnel.${NC}"
    echo ""

    echo -e "${CYAN}1. Install the local ShipGlows scripts on your local machine:${NC}"
    echo -e "   ${GREEN}git clone <shipglows-repo-url> ~/.shipglows/runtime${NC}"
    echo -e "   ${GREEN}cd ~/.shipglows/runtime/local${NC}"
    echo -e "   ${GREEN}./install.sh${NC}"
    echo ""
    echo -e "${BLUE}   macOS/Linux/WSL:${NC} use ${GREEN}./install.sh${NC}"
    echo -e "${BLUE}   Windows PowerShell:${NC} use ${GREEN}.\\install_local.ps1${NC}"
    echo ""

    echo -e "${CYAN}2. Configure this server from your local machine:${NC}"
    echo -e "   ${GREEN}source ~/.bashrc${NC}  ${YELLOW}# or restart your terminal${NC}"
    echo -e "   ${GREEN}urls${NC}"
    echo -e "   ${YELLOW}Choose:${NC} c) Configure new server"
    echo -e "   ${YELLOW}Enter:${NC} user@server-ip, plus your SSH key path if needed"
    echo ""
    echo -e "${BLUE}Need this server address?${NC} In this remote ShipGlows menu, use:"
    echo -e "   ${GREEN}c) Local Setup - Show server address for tunnels${NC}"
    echo ""

    echo -e "${CYAN}3. Run the MCP login command on your local machine:${NC}"
    echo -e "   ${GREEN}shipglows-mcp-login vercel${NC}"
    echo -e "   ${GREEN}shipglows-mcp-login supabase${NC}"
    echo -e "   ${GREEN}shipglows-mcp-login all${NC}"
    echo ""
    echo -e "${CYAN}4. For Clerk CLI auth, run this from your local machine:${NC}"
    echo -e "   ${GREEN}shipglows-clerk-login${NC}"
    echo -e "   ${YELLOW}This launches 'clerk auth login' on the server and tunnels its localhost callback.${NC}"
    echo ""
    echo -e "${YELLOW}If Codex says the provider is missing on the remote server, add it there first:${NC}"
    echo -e "   ${GREEN}codex mcp add vercel --url https://mcp.vercel.com${NC}"
    echo -e "   ${GREEN}codex mcp add supabase --url https://mcp.supabase.com/mcp${NC}"
    echo ""
    echo -e "${BLUE}ShipGlows does not read or store OAuth tokens; Codex, Clerk, and the provider own the token exchange.${NC}"
}

CODEX_MCP_DEFINITIONS=(
    "openaiDeveloperDocs|OpenAI Docs - official API docs"
    "context7|Context7 - library docs"
    "playwright|Playwright - browser"
    "convex|Convex - backend"
    "supabase|Supabase - database/auth/storage"
    "vercel|Vercel - deploys/logs"
    "vercel-gocharbon|Vercel GoCharbon - project deploys/logs"
    "clerk|Clerk - auth docs"
    "dataforseo|DataForSEO - SEO data"
)

codex_mcp_known_names() {
    local definition
    for definition in "${CODEX_MCP_DEFINITIONS[@]}"; do
        printf '%s\n' "${definition%%|*}"
    done
}

codex_mcp_label_for_name() {
    local name="$1"
    local definition
    for definition in "${CODEX_MCP_DEFINITIONS[@]}"; do
        if [ "${definition%%|*}" = "$name" ]; then
            printf '%s' "${definition#*|}"
            return 0
        fi
    done
    printf '%s' "$name"
}

codex_mcp_name_for_label() {
    local label="$1"
    local definition
    for definition in "${CODEX_MCP_DEFINITIONS[@]}"; do
        if [ "${definition#*|}" = "$label" ]; then
            printf '%s' "${definition%%|*}"
            return 0
        fi
    done
    return 1
}

codex_mcp_is_valid_name() {
    [[ "${1:-}" =~ ^[A-Za-z0-9_.-]+$ ]]
}

codex_mcp_contains() {
    local needle="$1"
    shift
    local item
    for item in "$@"; do
        [ "$item" = "$needle" ] && return 0
    done
    return 1
}

codex_configured_mcp_names() {
    local config_file="${CODEX_HOME:-$HOME/.codex}/config.toml"
    [ -f "$config_file" ] || return 0

    awk '
        match($0, /^\[mcp_servers\.([A-Za-z0-9_-]+)\][[:space:]]*$/, m) {
            print m[1]
        }
    ' "$config_file" | sort -u
}

codex_mcp_selection_summary() {
    if [ "$#" -eq 0 ]; then
        printf 'aucun MCP'
        return 0
    fi

    local first=true
    local name
    for name in "$@"; do
        if [ "$first" = true ]; then
            first=false
        else
            printf ', '
        fi
        printf '%s' "$name"
    done
}

codex_select_workspace() {
    local current_label="Current directory: $PWD"
    local home_label="Home: $HOME"
    local choose_label="Choose a project folder"
    local selected

    selected=$(printf '%s\n' "$current_label" "$choose_label" "$home_label" "Back" | ui_choose "Codex workspace:") || return 1
    if ui_is_back_selection "$selected"; then
        ui_return_back
        return 1
    fi

    case "$selected" in
        "$current_label")
            printf '%s\n' "$PWD"
            ;;
        "$home_label")
            printf '%s\n' "$HOME"
            ;;
        "$choose_label")
            local folders=()
            local folder
            while IFS= read -r folder; do
                folders+=("$folder")
            done < <(find "$HOME" -maxdepth 1 -type d ! -name ".*" ! -path "$HOME" 2>/dev/null | sort)

            if [ ${#folders[@]} -eq 0 ]; then
                echo -e "${RED}❌ No project folders found in $HOME${NC}" >&2
                return 1
            fi

            selected=$(printf '%s\n' "${folders[@]}" "Back" | ui_choose "Choose workspace folder:") || return 1
            if ui_is_back_selection "$selected"; then
                ui_return_back
                return 1
            fi
            printf '%s\n' "$selected"
            ;;
        *)
            return 1
            ;;
    esac
}

codex_select_custom_mcps() {
    if [ "$HAS_GUM" = true ] && command -v gum >/dev/null 2>&1; then
        local labels=()
        local definition
        for definition in "${CODEX_MCP_DEFINITIONS[@]}"; do
            labels+=("${definition#*|}")
        done

        local selected_labels
        selected_labels=$(printf '%s\n' "${labels[@]}" | gum choose --no-limit --header "ShipGlows DevServer · Select MCPs, then Enter")
        local rc=$?
        [ $rc -ne 0 ] && return $rc

        local label name
        while IFS= read -r label; do
            [ -z "$label" ] && continue
            name=$(codex_mcp_name_for_label "$label") || continue
            printf '%s\n' "$name"
        done <<< "$selected_labels"
        return 0
    fi

    local selected=()
    local keys=()
    local choice=""
    local definition key name label mark

    while true; do
        clear
        ui_screen_header "Codex MCPs"
        echo -e "${BLUE}Toggle MCPs. Press Enter to launch.${NC}"
        echo ""

        keys=()
        local i=0
        for definition in "${CODEX_MCP_DEFINITIONS[@]}"; do
            name="${definition%%|*}"
            label="${definition#*|}"
            key=$(ui_letter_key "$i")
            keys+=("$key|$name")
            if codex_mcp_contains "$name" "${selected[@]}"; then
                mark="[x]"
            else
                mark="[ ]"
            fi
            echo -e "  ${CYAN}${key})${NC} $mark $label"
            ((i++))
        done

        echo ""
        echo -e "  ${CYAN}Enter)${NC} Launch"
        echo -e "  ${CYAN}x)${NC} Back"
        echo ""
        echo -e "${YELLOW}Choose:${NC} \c"
        ui_read_choice choice

        if [ -z "$choice" ]; then
            printf '%s\n' "${selected[@]}"
            return 0
        fi
        if ui_is_back_choice "$choice"; then
            ui_return_back
            return 1
        fi

        local matched_name=""
        for definition in "${keys[@]}"; do
            key="${definition%%|*}"
            name="${definition#*|}"
            if [ "$choice" = "$key" ]; then
                matched_name="$name"
                break
            fi
        done

        if [ -z "$matched_name" ]; then
            echo -e "${RED}Invalid choice${NC}" >&2
            sleep 1
            continue
        fi

        if codex_mcp_contains "$matched_name" "${selected[@]}"; then
            local next=()
            for name in "${selected[@]}"; do
                [ "$name" != "$matched_name" ] && next+=("$name")
            done
            selected=("${next[@]}")
        else
            selected+=("$matched_name")
        fi
    done
}

codex_select_mcp_preset() {
    local choice
    echo -e "${BLUE}Codex MCP preset:${NC}" >&2
    echo -e "  ${CYAN}f)${NC} Fast - no MCP" >&2
    echo -e "  ${CYAN}b)${NC} Browser - Playwright" >&2
    echo -e "  ${CYAN}k)${NC} Backend - Convex + Supabase" >&2
    echo -e "  ${CYAN}d)${NC} Deploy - Vercel" >&2
    echo -e "  ${CYAN}a)${NC} Auth - Clerk + Supabase" >&2
    echo -e "  ${CYAN}o)${NC} Docs - Context7" >&2
    echo -e "  ${CYAN}c)${NC} Custom selection" >&2
    echo "" >&2
    echo -e "  ${CYAN}x)${NC} Back" >&2
    echo "" >&2
    echo -e "${YELLOW}Choose:${NC} \c" >&2
    ui_read_choice choice

    if [ -z "$choice" ] || ui_is_back_choice "$choice"; then
        ui_return_back
        return 1
    fi

    case "$choice" in
        f) ;;
        b) printf 'playwright\n' ;;
        k) printf 'convex\nsupabase\n' ;;
        d) printf 'vercel\n' ;;
        a) printf 'clerk\nsupabase\n' ;;
        o) printf 'context7\nopenaiDeveloperDocs\n' ;;
        c) codex_select_custom_mcps ;;
        *) return 1 ;;
    esac
}

codex_launcher_help() {
    echo -e "${BLUE}Usage:${NC} sg codex [--dir PATH] [mcp ...]"
    echo ""
    echo "Without MCP arguments, ShipGlows opens the interactive launcher."
    echo ""
    echo "Known MCP names:"
    codex_mcp_known_names | sed 's/^/  - /'
}

codex_launch_with_mcps() {
    local workspace="$1"
    shift || true

    if [ -z "$workspace" ] || [ ! -d "$workspace" ]; then
        echo -e "${RED}❌ Invalid Codex workspace:${NC} ${workspace:-<empty>}" >&2
        return 1
    fi

    if ! command -v codex >/dev/null 2>&1; then
        echo -e "${RED}❌ Codex CLI not found in PATH.${NC}" >&2
        echo -e "${YELLOW}Run the ShipGlows installer or install @openai/codex for this user.${NC}" >&2
        return 1
    fi

    local args=("-C" "$workspace")
    local configured_names=()
    local configured_name
    while IFS= read -r configured_name; do
        [ -n "$configured_name" ] && configured_names+=("$configured_name")
    done < <(codex_configured_mcp_names)

    for configured_name in "${configured_names[@]}"; do
        if codex_mcp_is_valid_name "$configured_name"; then
            args+=("-c" "mcp_servers.${configured_name}.enabled=false")
        fi
    done

    local name
    for name in "$@"; do
        if ! codex_mcp_is_valid_name "$name"; then
            echo -e "${RED}❌ Invalid MCP name:${NC} $name" >&2
            return 1
        fi
        if ! codex_mcp_contains "$name" "${configured_names[@]}"; then
            echo -e "${RED}❌ MCP not registered in Codex config:${NC} $name" >&2
            echo -e "${YELLOW}Run the ShipGlows installer or add this MCP before launching it.${NC}" >&2
            return 1
        fi
        args+=("-c" "mcp_servers.${name}.enabled=true")
    done

    echo -e "${GREEN}Launching Codex${NC}"
    echo -e "  ${BLUE}Workspace:${NC} $workspace"
    echo -e "  ${BLUE}MCP:${NC} $(codex_mcp_selection_summary "$@")"
    echo ""

    if [ "${SHIPGLOWS_CODEX_DRY_RUN:-0}" = "1" ]; then
        printf 'codex'
        printf ' %q' "${args[@]}"
        printf '\n'
        return 0
    fi

    exec codex "${args[@]}"
}

action_codex_launcher() {
    local workspace="$PWD"
    local selected_mcps=()

    if [ "$#" -gt 0 ]; then
        while [ "$#" -gt 0 ]; do
            case "$1" in
                -h|--help)
                    codex_launcher_help
                    return 0
                    ;;
                -C|--dir|--cd)
                    if [ -z "${2:-}" ]; then
                        echo -e "${RED}❌ Missing path after $1${NC}" >&2
                        return 2
                    fi
                    workspace="$2"
                    shift 2
                    ;;
                --all|all)
                    while IFS= read -r name; do
                        selected_mcps+=("$name")
                    done < <(codex_mcp_known_names)
                    shift
                    ;;
                --none|none|fast)
                    selected_mcps=()
                    shift
                    ;;
                *)
                    local raw="$1"
                    local parts=()
                    local part
                    IFS=',' read -ra parts <<< "$raw"
                    for part in "${parts[@]}"; do
                        [ -n "$part" ] && selected_mcps+=("$part")
                    done
                    shift
                    ;;
            esac
        done
    else
        clear
        ui_screen_header "Codex Launcher"
        echo -e "${BLUE}MCPs stay disabled globally. This launch enables only what you choose.${NC}"
        echo ""

        workspace=$(codex_select_workspace) || return 0
        local preset_output=""
        preset_output=$(codex_select_mcp_preset) || return 0
        while IFS= read -r name; do
            [ -n "$name" ] && selected_mcps+=("$name")
        done <<< "$preset_output"
    fi

    codex_launch_with_mcps "$workspace" "${selected_mcps[@]}"
}

action_mcp_menu() {
    ui_screen_header "MCP / Codex"

    local choice
    choice=$(printf '%s\n' \
        "Launch Codex with selected MCPs" \
        "MCP Auth Setup - Local OAuth login tunnel" \
        "Back" | ui_choose "MCP / Codex:") || {
        ui_return_back
        return 0
    }

    case "$choice" in
        "Launch Codex with selected MCPs")
            action_codex_launcher
            ;;
        "MCP Auth Setup - Local OAuth login tunnel")
            action_mcp_auth_setup
            ;;
        *)
            ui_return_back
            ;;
    esac
}

turso_cli_path() {
    command -v turso 2>/dev/null || true
}

turso_auth_output_is_logged_in() {
    local output="$1"
    [ -n "$output" ] || return 1
    ! printf '%s\n' "$output" | grep -Eqi 'not logged in|please login|not authenticated|unauthenticated'
}

turso_print_status() {
    local cli_path
    cli_path=$(turso_cli_path)

    echo -e "${BLUE}Statut Turso côté serveur${NC}"
    if [ -n "$cli_path" ]; then
        local version
        version=$(turso --version 2>/dev/null | head -1 || true)
        echo -e "  ${GREEN}✓${NC} CLI installé: ${CYAN}$cli_path${NC}"
        [ -n "$version" ] && echo -e "  ${BLUE}Version:${NC} $version"

        local auth_output
        auth_output=$(turso auth whoami 2>&1 || true)
        if turso_auth_output_is_logged_in "$auth_output"; then
            echo -e "  ${GREEN}✓${NC} Auth Turso active pour cet utilisateur serveur"
            printf '%s\n' "$auth_output"
        else
            echo -e "  ${YELLOW}⚠${NC} Auth Turso non détectée pour cet utilisateur serveur"
            [ -n "$auth_output" ] && printf '%s\n' "$auth_output"
        fi
    else
        echo -e "  ${YELLOW}⚠${NC} CLI Turso non installé dans le PATH global"
        echo -e "  ${BLUE}Si Turso est fourni par Flox projet:${NC} utilise le login local avec --project-dir."
    fi

    echo ""
    echo -e "${YELLOW}ShipGlows ne lit pas et ne stocke pas le token Turso.${NC}"
}

turso_show_login_guide() {
    ui_screen_header "Turso Login distant"
    turso_print_status
    echo ""
    echo -e "${CYAN}Flow recommandé depuis ta machine locale${NC}"
    echo -e "  ${GREEN}1.${NC} Installer les scripts locaux ShipGlows si besoin:"
    echo -e "     ${GREEN}cd ~/.shipglows/runtime/local && ./install.sh${NC}"
    echo -e "  ${GREEN}2.${NC} Configurer ce serveur dans le menu local:"
    echo -e "     ${GREEN}urls${NC} ${YELLOW}→${NC} ${GREEN}c) Configurer nouveau serveur${NC}"
    echo -e "  ${GREEN}3.${NC} Lancer le login Turso distant:"
    echo -e "     ${GREEN}urls${NC} ${YELLOW}→${NC} ${GREEN}d) Turso - Login et checks distants${NC}"
    echo -e "     ${GREEN}puis${NC} ${YELLOW}→${NC} ${GREEN}l) Login Turso distant${NC}"
    echo -e "     ${BLUE}ou:${NC} ${GREEN}shipglows-turso-login${NC}"
    echo ""
    echo -e "${CYAN}Si Turso est dans un env Flox projet côté serveur${NC}"
    echo -e "     ${GREEN}urls${NC} détecte les env Flox Turso et te propose la bonne liste."
    echo -e "     ${BLUE}En manuel seulement:${NC} ${GREEN}shipglows-turso-login --project-dir /home/<user>/<projet>${NC}"
    echo ""
    echo -e "${BLUE}Ce flow lance Turso en mode headless sur le serveur, ouvre ou affiche l'URL locale, puis vérifie l'auth.${NC}"
    echo -e "${YELLOW}Turso ne suit pas toujours le modèle callback de Blacksmith/Supabase; le mode headless est le chemin remote recommandé.${NC}"
}

turso_show_contentflow_checks() {
    ui_screen_header "Turso ContentFlow Checks"
    turso_print_status
    echo ""
    echo -e "${CYAN}Après login Turso distant, depuis ta machine locale:${NC}"
    echo -e "  ${GREEN}shipglows-turso-ssh contentflow-prod2${NC}"
    echo ""
    echo -e "${CYAN}Si Turso est dans l'env Flox ContentFlow côté serveur:${NC}"
    echo -e "  ${GREEN}urls${NC} ${YELLOW}→${NC} ${GREEN}d) Turso - Login et checks distants${NC} ${YELLOW}→${NC} ${GREEN}c) Checks ContentFlow${NC}"
    echo -e "  ${BLUE}En manuel seulement:${NC} ${GREEN}shipglows-turso-ssh --project-dir /home/<user>/<projet> contentflow-prod2${NC}"
    echo ""
    echo -e "${BLUE}Checks lancés par le helper:${NC}"
    echo -e "  ${GREEN}SELECT name FROM sqlite_master WHERE type='table' AND name IN ('jobs','CustomerPersona','UserSettings','Project','UserProviderCredential');${NC}"
    echo -e "  ${GREEN}PRAGMA table_info(jobs);${NC}"
    echo -e "  ${GREEN}PRAGMA table_info(CustomerPersona);${NC}"
}

turso_show_security_note() {
    ui_screen_header "Turso Security"
    echo -e "${CYAN}Politique ShipGlows${NC}"
    echo -e "  ${GREEN}✓${NC} Utiliser le CLI officiel Turso."
    echo -e "  ${GREEN}✓${NC} Laisser Turso gérer son fichier de session sous ~/.config/turso."
    echo -e "  ${GREEN}✓${NC} Vérifier l'auth via ${CYAN}turso auth whoami${NC} seulement."
    echo -e "  ${YELLOW}•${NC} Ne jamais afficher, copier dans un rapport, ou stocker un token Turso."
    echo -e "  ${YELLOW}•${NC} Préférer ${CYAN}shipglows-turso-login${NC} au transfert de config quand un login navigateur est possible."
    echo ""
    echo -e "${BLUE}Fallback disponible:${NC} ${GREEN}shipglows-turso-ssh${NC} peut copier ~/.config/turso vers le serveur si tu veux transférer une session déjà connectée."
}

action_turso_setup() {
    while true; do
        clear
        ui_screen_header "Turso"
        turso_print_status
        echo ""

        local choice
        choice=$(printf '%s\n' \
            "Login distant guidé" \
            "Checks ContentFlow jobs/CustomerPersona" \
            "Sécurité / auth" \
            "Back" | ui_choose "Turso:") || {
            ui_return_back
            return 0
        }

        if ui_is_back_selection "$choice"; then
            ui_return_back
            return 0
        fi

        clear
        case "$choice" in
            "Login distant guidé")
                turso_show_login_guide
                ;;
            "Checks ContentFlow jobs/CustomerPersona")
                turso_show_contentflow_checks
                ;;
            "Sécurité / auth")
                turso_show_security_note
                ;;
            *)
                ui_return_back
                return 0
                ;;
        esac

        ui_pause "Appuie sur une touche pour revenir au menu Turso..."
    done
}

blacksmith_cli_path() {
    command -v blacksmith 2>/dev/null || true
}

blacksmith_credentials_file() {
    printf '%s/.blacksmith/credentials\n' "$HOME"
}

blacksmith_is_connected() {
    local credentials_file
    credentials_file=$(blacksmith_credentials_file)
    [ -s "$credentials_file" ]
}

blacksmith_print_status() {
    local cli_path
    cli_path=$(blacksmith_cli_path)

    echo -e "${BLUE}Statut local Blacksmith${NC}"
    if [ -n "$cli_path" ]; then
        local version
        version=$(blacksmith --version 2>/dev/null | head -1 || true)
        echo -e "  ${GREEN}✓${NC} CLI installé: ${CYAN}$cli_path${NC}"
        [ -n "$version" ] && echo -e "  ${BLUE}Version:${NC} $version"
    else
        echo -e "  ${YELLOW}⚠${NC} CLI non installé"
    fi

    if [ -n "$cli_path" ] && blacksmith_is_connected; then
        echo -e "  ${GREEN}✓${NC} T'inquiète, c'est bon, t'es connecté."
    elif [ -n "$cli_path" ]; then
        echo -e "  ${YELLOW}⚠${NC} Connexion non détectée"
        echo -e "  ${BLUE}À faire depuis ta machine locale:${NC}"
        echo -e "     ${GREEN}urls${NC} ${YELLOW}→${NC} ${GREEN}Login Blacksmith (distant)${NC}"
        echo -e "  ${YELLOW}Blacksmith utilise un callback localhost; en remote il faut le tunnel SSH local.${NC}"
    else
        echo -e "  ${BLUE}À lancer dans un terminal pour installer l'outil officiel:${NC}"
        echo -e "     ${GREEN}curl -fsSL https://get.blacksmith.sh | sh${NC}"
    fi

    echo ""
    echo -e "${BLUE}GitHub App:${NC} se configure dans le navigateur sur ${CYAN}https://app.blacksmith.sh${NC}"
    echo -e "${BLUE}SSH Access:${NC} réglage organisation Blacksmith; commande SSH affichée dans le step ${CYAN}Setup runner${NC} quand le job tourne."
    echo -e "${YELLOW}ShipGlows ne lit pas et ne stocke pas le token Blacksmith.${NC}"
}

blacksmith_show_setup_checklist() {
    ui_screen_header "Blacksmith Setup"
    blacksmith_print_status
    echo ""
    echo -e "${CYAN}Checklist officielle-first${NC}"
    echo -e "  ${GREEN}1.${NC} Installer le CLI officiel si absent:"
    echo -e "     ${GREEN}curl -fsSL https://get.blacksmith.sh | sh${NC}"
    echo -e "  ${GREEN}2.${NC} Connecter le compte GitHub/Blacksmith depuis ta machine locale:"
    echo -e "     ${GREEN}urls${NC} ${YELLOW}→${NC} ${GREEN}Login Blacksmith (distant)${NC}"
    echo -e "  ${GREEN}3.${NC} Installer la GitHub App Blacksmith sur les repos concernés:"
    echo -e "     ${CYAN}https://app.blacksmith.sh${NC}"
    echo -e "  ${GREEN}4.${NC} Activer SSH Access côté organisation si tu veux debugger les runners:"
    echo -e "     ${CYAN}https://app.blacksmith.sh${NC} ${YELLOW}→${NC} ${CYAN}Settings > Features > SSH Access${NC}"
    echo -e "  ${GREEN}5.${NC} Dans chaque repo projet, utiliser le menu Blacksmith > Testbox projet si besoin."
    echo ""
    echo -e "${BLUE}Note:${NC} le MCP Blacksmith non officiel n'est pas installé par défaut."
}

blacksmith_select_project_path() {
    local choice
    choice=$(printf '%s\n' \
        "Répertoire courant ($(pwd -P))" \
        "Environnement ShipGlows déployé" \
        "Chemin personnalisé" \
        "Back" | ui_choose "Projet pour Testbox:") || return 1

    if ui_is_back_selection "$choice"; then
        return 1
    fi

    local project_dir=""
    case "$choice" in
        "Répertoire courant "*)
            project_dir=$(pwd -P)
            ;;
        "Environnement ShipGlows déployé")
            local env_name
            env_name=$(select_environment "Sélectionne l'environnement projet") || return 1
            resolve_project_launch_path_into project_dir "$env_name" 2>/dev/null || project_dir=""
            ;;
        "Chemin personnalisé")
            project_dir=$(ui_input "Chemin projet absolu:" "$PROJECTS_DIR/my-project")
            ;;
        *)
            return 1
            ;;
    esac

    [ -n "$project_dir" ] || return 1
    if ! validate_project_path "$project_dir"; then
        echo -e "${RED}❌ Chemin projet invalide ou non sûr: $project_dir${NC}" >&2
        return 1
    fi
    printf '%s\n' "$project_dir"
}

blacksmith_show_testbox_project_guide() {
    ui_screen_header "Blacksmith Testbox"
    blacksmith_print_status
    echo ""

    local project_dir
    project_dir=$(blacksmith_select_project_path) || {
        ui_should_skip_next_pause >/dev/null 2>&1 || true
        echo -e "${BLUE}Retour au menu Blacksmith.${NC}"
        return 0
    }

    local quoted_project_dir
    printf -v quoted_project_dir '%q' "$project_dir"

    echo ""
    echo -e "${CYAN}Projet sélectionné:${NC} ${GREEN}$project_dir${NC}"
    if [ ! -d "$project_dir/.git" ]; then
        echo -e "${YELLOW}⚠ Ce dossier ne semble pas être un repo Git. Testbox s'appuie sur GitHub Actions.${NC}"
    fi
    if [ ! -d "$project_dir/.github/workflows" ]; then
        echo -e "${YELLOW}⚠ Aucun workflow GitHub Actions détecté dans .github/workflows.${NC}"
        echo -e "${YELLOW}  Crée ou récupère d'abord un workflow CI, puis relance l'init Testbox.${NC}"
    fi

    echo ""
    echo -e "${BLUE}À lancer dans un terminal depuis ce serveur quand tu veux initialiser Testbox:${NC}"
    echo -e "   ${GREEN}cd $quoted_project_dir${NC}"
    echo -e "   ${GREEN}blacksmith testbox init${NC}"
    echo ""
    echo -e "${BLUE}Après init, Blacksmith génère un workflow .github/workflows/blacksmith-testbox.yml et une skill agent côté repo.${NC}"
    echo -e "${YELLOW}Le menu ne lance pas cette commande automatiquement, car c'est un assistant interactif qui peut écrire dans le repo.${NC}"
}

blacksmith_show_runner_tags() {
    ui_screen_header "Blacksmith Runners"
    blacksmith_print_status
    echo ""
    echo -e "${CYAN}Tags courants${NC}"
    echo -e "  ${GREEN}ubuntu-latest${NC}  → ${GREEN}blacksmith-2vcpu-ubuntu-2404${NC}"
    echo -e "  ${GREEN}windows-latest${NC} → ${GREEN}blacksmith-2vcpu-windows-2025${NC}"
    echo -e "  ${GREEN}macos-latest${NC}   → ${GREEN}blacksmith-6vcpu-macos-latest${NC}"
    echo ""
    echo -e "${CYAN}Android release depuis un hôte ARM64${NC}"
    echo -e "  ${YELLOW}Ne lance pas de build APK/AAB release local.${NC}"
    echo -e "  ${BLUE}Utilise un workflow GitHub Actions sur un runner x64 Blacksmith, par exemple:${NC}"
    echo -e "     ${GREEN}runs-on: blacksmith-4vcpu-ubuntu-2404${NC}"
    echo ""
    echo -e "${BLUE}Pour une migration manuelle, remplace seulement le tag runs-on du job concerné.${NC}"
    echo -e "${BLUE}ShipGlows guide la décision, mais ne patche pas les workflows automatiquement dans cette version.${NC}"
}

blacksmith_show_ssh_access_guide() {
    ui_screen_header "Blacksmith SSH Access"
    blacksmith_print_status
    echo ""
    echo -e "${CYAN}Quand l'utiliser${NC}"
    echo -e "  ${GREEN}✓${NC} Build APK/AAB ou CI Blacksmith en échec avec logs insuffisants."
    echo -e "  ${GREEN}✓${NC} Besoin d'inspecter outputs, Gradle, Android SDK/NDK, disque, CPU/RAM."
    echo -e "  ${YELLOW}•${NC} Pas nécessaire pour un simple typecheck/lint dont les logs sont clairs."
    echo ""
    echo -e "${CYAN}Prérequis${NC}"
    echo -e "  ${GREEN}1.${NC} SSH Access activé par un admin dans Blacksmith ${YELLOW}→${NC} Settings > Features."
    echo -e "  ${GREEN}2.${NC} Ta clé SSH est ajoutée à ton compte GitHub."
    echo -e "  ${GREEN}3.${NC} Tu es l'utilisateur GitHub qui a déclenché le job."
    echo -e "  ${GREEN}4.${NC} Le job est encore vivant, ou retenu par Monitor VM retention / keepalive."
    echo ""
    echo -e "${CYAN}Connexion${NC}"
    echo -e "  ${GREEN}1.${NC} Ouvre le run GitHub Actions / Blacksmith."
    echo -e "  ${GREEN}2.${NC} Ouvre le step ${CYAN}Setup runner${NC}."
    echo -e "  ${GREEN}3.${NC} Copie la commande complète ${GREEN}ssh -p ... runner@...vm.blacksmith.sh${NC}."
    echo -e "  ${GREEN}4.${NC} Colle-la dans ton terminal local."
    echo -e "  ${YELLOW}Le port peut changer selon le job; ne suppose jamais ${GREEN}-p 64000${YELLOW}.${NC}"
    echo ""
    echo -e "${CYAN}Option confort dans ~/.ssh/config local${NC}"
    echo -e "  ${GREEN}Host *.vm.blacksmith.sh${NC}"
    echo -e "  ${GREEN}    StrictHostKeyChecking no${NC}"
    echo -e "  ${GREEN}    UserKnownHostsFile /dev/null${NC}"
    echo ""
    echo -e "${CYAN}Keepalive workflow en cas d'échec${NC}"
    echo -e "  ${BLUE}Place ce step à la fin du job à debugger, après les steps de build/upload.${NC}"
    echo -e "  ${BLUE}Il ne tourne qu'après un échec et garde la VM SSH ouverte 30 minutes.${NC}"
    echo -e "  ${GREEN}- name: Keep runner available after failure${NC}"
    echo -e "  ${GREEN}  if: failure()${NC}"
    echo -e "  ${GREEN}  run: |${NC}"
    echo -e "  ${GREEN}    echo \"Failure detected; use the Blacksmith setup step SSH command.\"${NC}"
    echo -e "  ${GREEN}    sleep 1800${NC}"
    echo -e "  ${YELLOW}Sans keepalive ou VM retention, Blacksmith supprime le host dès la fin du job.${NC}"
    echo ""
    echo -e "${BLUE}Agents:${NC} ${GREEN}sg-prod${NC} possède le debug Logs/Run History/Metrics/SSH; ${GREEN}sg-deploy${NC} doit router vers sg-prod."
    echo -e "${YELLOW}Ne jamais copier de secrets, tokens, cookies ou valeurs d'env depuis le runner dans un rapport.${NC}"
}

blacksmith_show_security_note() {
    ui_screen_header "Blacksmith Security"
    echo -e "${CYAN}Politique ShipGlows${NC}"
    echo -e "  ${GREEN}✓${NC} Utiliser l'intégration officielle Blacksmith: GitHub App, runners, CLI Testbox."
    echo -e "  ${GREEN}✓${NC} Laisser Blacksmith et GitHub gérer l'auth."
    echo -e "  ${GREEN}✓${NC} Vérifier seulement la présence locale du CLI et du fichier credentials."
    echo -e "  ${GREEN}✓${NC} Utiliser SSH Access seulement pour inspecter un runner live ou retenu."
    echo -e "  ${YELLOW}•${NC} Ne pas lire, afficher, copier ou stocker le contenu du token."
    echo -e "  ${YELLOW}•${NC} Ne pas copier les valeurs de variables d'environnement depuis un runner SSH."
    echo -e "  ${YELLOW}•${NC} Ne pas installer le MCP Blacksmith non officiel par défaut."
    echo ""
    echo -e "${BLUE}Le statut connecté repose sur la présence du fichier credentials Blacksmith côté serveur.${NC}"
    echo -e "${BLUE}Si Blacksmith refuse ensuite une commande, repasse par le menu local et suis le message du CLI.${NC}"
}

action_blacksmith_setup() {
    while true; do
        clear
        ui_screen_header "Blacksmith"
        blacksmith_print_status
        echo ""

        local choice
        choice=$(printf '%s\n' \
            "Setup checklist" \
            "Testbox projet" \
            "Runner tags / Android release" \
            "SSH Access / debug runner" \
            "Sécurité / auth" \
            "Back" | ui_choose "Blacksmith:") || {
            ui_return_back
            return 0
        }

        if ui_is_back_selection "$choice"; then
            ui_return_back
            return 0
        fi

        clear
        case "$choice" in
            "Setup checklist")
                blacksmith_show_setup_checklist
                ;;
            "Testbox projet")
                blacksmith_show_testbox_project_guide
                ;;
            "Runner tags / Android release")
                blacksmith_show_runner_tags
                ;;
            "SSH Access / debug runner")
                blacksmith_show_ssh_access_guide
                ;;
            "Sécurité / auth")
                blacksmith_show_security_note
                ;;
            *)
                ui_return_back
                return 0
                ;;
        esac

        ui_pause "Appuie sur une touche pour revenir au menu Blacksmith..."
    done
}

