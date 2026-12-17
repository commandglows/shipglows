# GitHub repo operations
list_github_repos() {
    if ! command -v gh >/dev/null 2>&1; then
        error "GitHub CLI (gh) n'est pas installé"
        info "Installation: apt install gh"
        return 1
    fi

    if ! gh auth status >/dev/null 2>&1; then
        error "Non authentifié sur GitHub"
        info "Authentification: gh auth login"
        return 1
    fi

    local all_repos
    all_repos=$(gh api --paginate \
        '/user/repos?affiliation=owner,organization_member&per_page=100&sort=updated' \
        --jq '.[] | "\(.full_name): \(.description // "")"' 2>/dev/null | \
        awk -v limit="$SHIPGLOWS_GITHUB_REPO_LIMIT" 'NR <= limit')

    if [ -z "$all_repos" ]; then
        return 0
    fi

    # Filter out repos already deployed (directory exists in PROJECTS_DIR)
    while IFS= read -r line; do
        local repo_identifier="${line%%:*}"
        local repo_name="${repo_identifier##*/}"
        local repo_name_lower="${repo_name,,}"
        if [ ! -d "$PROJECTS_DIR/$repo_name_lower" ] && [ ! -d "$PROJECTS_DIR/$repo_name" ]; then
            echo "$line"
        fi
    done <<< "$all_repos"
}

# Validate a GitHub repository name or owner/name identifier.
validate_repo_name() {
    local repo=$1

    if [ -z "$repo" ]; then
        error "Repository name cannot be empty"
        return 1
    fi

    # GitHub owner and repo names: alphanumeric, dash, underscore, dot.
    if [[ ! "$repo" =~ ^[a-zA-Z0-9._-]+(/[a-zA-Z0-9._-]+)?$ ]]; then
        error "Invalid repository name: $repo"
        return 1
    fi

    return 0
}

get_github_username() {
    gh api user --jq .login 2>/dev/null
}

github_auth_is_logged_in() {
    command -v gh >/dev/null 2>&1 || return 1
    gh auth status -h github.com >/dev/null 2>&1
}

action_github_auth() {
    ui_screen_header "GitHub Login"

    if ! command -v gh >/dev/null 2>&1; then
        echo -e "${RED}❌ GitHub CLI (gh) is not installed.${NC}"
        echo -e "${YELLOW}Run the ShipGlows installer or install GitHub CLI, then retry.${NC}"
        return 1
    fi

    echo -e "${BLUE}GitHub CLI:${NC} ${GREEN}$(gh --version | head -n1)${NC}"
    echo ""

    if github_auth_is_logged_in; then
        local github_user
        github_user=$(get_github_username)
        echo -e "${GREEN}✓ GitHub authenticated${NC}"
        [ -n "$github_user" ] && echo -e "  ${BLUE}Account:${NC} ${GREEN}$github_user${NC}"
        echo ""
        echo -e "${BLUE}Current gh auth status:${NC}"
        gh auth status -h github.com || true
        echo ""
        echo -e "${YELLOW}ShipGlows uses this auth for Deploy from GitHub and repo listing.${NC}"
        return 0
    fi

    echo -e "${YELLOW}GitHub is not authenticated for this server user.${NC}"
    echo -e "${BLUE}ShipGlows will use the official GitHub CLI login flow.${NC}"
    echo -e "${YELLOW}Tokens stay in gh's credential storage; ShipGlows does not read or store them.${NC}"
    echo ""
    echo -e "${BLUE}Recommended command:${NC}"
    echo -e "  ${GREEN}gh auth login --hostname github.com --git-protocol ssh --scopes repo,read:org${NC}"
    echo ""

    if ! ui_confirm "Start GitHub login now?"; then
        echo -e "${BLUE}Cancelled${NC}"
        return 0
    fi

    if [ "${SHIPGLOWS_GITHUB_AUTH_DRY_RUN:-0}" = "1" ]; then
        echo "gh auth login --hostname github.com --git-protocol ssh --scopes repo,read:org"
        return 0
    fi

    gh auth login --hostname github.com --git-protocol ssh --scopes repo,read:org
    local rc=$?
    echo ""
    if [ "$rc" -eq 0 ] && github_auth_is_logged_in; then
        echo -e "${GREEN}✓ GitHub login complete${NC}"
        gh auth setup-git >/dev/null 2>&1 || true
    else
        echo -e "${RED}❌ GitHub login did not complete.${NC}"
        echo -e "${YELLOW}You can retry from this menu or run the command manually.${NC}"
        return "${rc:-1}"
    fi
}

# Detect whether a pubspec project is Flutter or plain Dart
detect_pubspec_kind() {
    local project_dir=$1

    cd "$project_dir" || return 1

    if [ ! -f "pubspec.yaml" ]; then
        return 1
    fi

    if grep -Eq '^[[:space:]]*flutter:' "pubspec.yaml"; then
        echo "flutter"
    else
        echo "dart"
    fi
}

# Detect a likely Dart entrypoint for server-style apps
detect_dart_entrypoint() {
    local project_dir=$1

    cd "$project_dir" || return 1

    if [ -f "bin/server.dart" ]; then
        echo "bin/server.dart"
    elif [ -f "bin/main.dart" ]; then
        echo "bin/main.dart"
    elif [ -f "main.dart" ]; then
        echo "main.dart"
    elif [ -f "bin/${project_dir##*/}.dart" ]; then
        echo "bin/${project_dir##*/}.dart"
    fi
}

# Detect project type and return package manager info
detect_project_type() {
    local project_dir=$1
    local pubspec_kind=""
    
    cd "$project_dir" || return 1
    
    if [ -f "package-lock.json" ]; then
        echo "nodejs:npm"
    elif [ -f "pnpm-lock.yaml" ]; then
        echo "nodejs:pnpm"
    elif [ -f "yarn.lock" ]; then
        echo "nodejs:yarn"
    elif [ -f "package.json" ]; then
        echo "nodejs:npm"
    elif [ -f "requirements.txt" ] || [ -f "pyproject.toml" ]; then
        echo "python:pip"
    elif [ -f "Cargo.toml" ]; then
        echo "rust:cargo"
    elif [ -f "go.mod" ]; then
        echo "go:go"
    elif [ -f "pubspec.yaml" ]; then
        pubspec_kind=$(detect_pubspec_kind "$project_dir")
        if [ "$pubspec_kind" = "dart" ]; then
            echo "dart:dart"
        else
            echo "flutter:flutter"
        fi
    else
        echo "generic:none"
    fi
}

detect_node_package_manager() {
    local project_dir=$1

    if [ -f "$project_dir/pnpm-lock.yaml" ]; then
        echo "pnpm"
    elif [ -f "$project_dir/yarn.lock" ]; then
        echo "yarn"
    elif [ -f "$project_dir/package-lock.json" ]; then
        echo "npm"
    elif [ -f "$project_dir/package.json" ]; then
        echo "npm"
    else
        echo ""
    fi
}

migrate_node_project_to_pnpm() {
    local project_dir=$1

    if [ ! -f "$project_dir/package.json" ]; then
        error "Aucun package.json trouvé pour la migration pnpm"
        return 1
    fi

    echo -e "${BLUE}🔁 Migration Node.js vers pnpm...${NC}"
    echo -e "${YELLOW}Cette action va créer ou mettre à jour pnpm-lock.yaml puis réinstaller les dépendances.${NC}"

    if ! ui_confirm "Continuer avec la migration pnpm ?"; then
        echo -e "${BLUE}❌ Migration annulée${NC}"
        return 1
    fi

    (
        cd "$project_dir" || exit 1
        flox install pnpm >/dev/null 2>&1 || true
        if command -v corepack >/dev/null 2>&1; then
            corepack enable >/dev/null 2>&1 || true
        fi
        if [ -f "package-lock.json" ]; then
            flox activate -- pnpm import 2>&1 | grep -v "Progress:" || true
        fi
        rm -rf node_modules
        flox activate -- pnpm install 2>&1 | grep -v "Progress:" || true
    )
    local rc=$?

    if [ $rc -ne 0 ]; then
        error "Échec de la migration pnpm"
        info "Projet: $project_dir"
        info "Essai manuel: cd \"$project_dir\" && pnpm install"
        return 1
    fi

    echo -e "${GREEN}✅ Migration pnpm terminée${NC}"
    return 0
}

launch_codex_pnpm_migration() {
    local project_dir=$1
    local codex_prompt

    if [ -z "$project_dir" ] || [ ! -d "$project_dir" ]; then
        error "Workspace invalide pour ouvrir Codex"
        return 1
    fi

    if ! command -v codex >/dev/null 2>&1; then
        error "Codex CLI introuvable dans le PATH"
        info "Installe Codex avec ShipGlows avant de lancer la migration guidée."
        return 1
    fi

    codex_prompt="Le projet de ce workspace utilise actuellement npm. Migre-le proprement vers pnpm: inspecte package.json et les lockfiles, convertis depuis package-lock.json si besoin, regenere les dependances avec pnpm, mets a jour les fichiers necessaires, puis valide avec des checks proportionnes. Si le workflow ShipGlows /010-sg-technical migrate pnpm est disponible ici, utilise-le."

    if [ -r /dev/tty ]; then
        printf '%b' "${BLUE}🧭 Ouverture de Codex pour la migration pnpm...${NC}\n" > /dev/tty
        printf '%b' "${YELLOW}Le demarrage ShipGlows s'arrete ici pour te laisser finir la migration dans Codex.${NC}\n\n" > /dev/tty
        codex -C "$project_dir" "$codex_prompt" < /dev/tty > /dev/tty 2>&1
    else
        echo -e "${BLUE}🧭 Ouverture de Codex pour la migration pnpm...${NC}"
        echo -e "${YELLOW}Le demarrage ShipGlows s'arrete ici pour te laisser finir la migration dans Codex.${NC}"
        codex -C "$project_dir" "$codex_prompt"
    fi
}

launch_codex_docs_compliance() {
    local project_dir=$1
    local codex_prompt

    if [ -z "$project_dir" ] || [ ! -d "$project_dir" ]; then
        error "Workspace invalide pour ouvrir Codex"
        return 1
    fi

    if ! command -v codex >/dev/null 2>&1; then
        error "Codex CLI introuvable dans le PATH"
        info "Installe Codex avec ShipGlows avant de lancer la conformité docs."
        return 1
    fi

    codex_prompt="Applique la skill ShipGlows 300-sg-docs en mode docs compliance sur ce workspace: audite la topologie de gouvernance, corrige l'architecture non-conformante détectée (lockfile manquant au niveau projet alors qu'il est présent au niveau parent), propose la structure correcte et applique les corrections nécessaires pour rendre le projet conforme."

    if [ -r /dev/tty ]; then
        printf '%b' "${BLUE}🧭 Ouverture de Codex pour la conformité docs / governance...${NC}\n" > /dev/tty
        printf '%b' "${YELLOW}Le demarrage ShipGlows s'arrete ici pour te laisser finir la conformité dans Codex.${NC}\n\n" > /dev/tty
        codex -C "$project_dir" "$codex_prompt" < /dev/tty > /dev/tty 2>&1
    else
        echo -e "${BLUE}🧭 Ouverture de Codex pour la conformité docs / governance...${NC}"
        echo -e "${YELLOW}Le demarrage ShipGlows s'arrete ici pour te laisser finir la conformité dans Codex.${NC}"
        codex -C "$project_dir" "$codex_prompt"
    fi
}

launch_codex_environment_repair() {
    local project_dir=$1
    local env_name=$2
    local failure_reason=${3:-"un problème de démarrage"}
    local codex_prompt

    if [ -z "$project_dir" ] || [ ! -d "$project_dir" ]; then
        error "Workspace invalide pour ouvrir Codex"
        return 1
    fi

    if ! command -v codex >/dev/null 2>&1; then
        error "Codex CLI introuvable dans le PATH"
        info "Installe Codex avec ShipGlows avant de lancer la réparation guidée."
        return 1
    fi

    codex_prompt="L'environnement ShipGlows ${env_name} rencontre ${failure_reason}. Travaille uniquement dans ce workspace: ${project_dir}. Inspecte l'état PM2 et les logs récents de ${env_name}, identifie la cause racine, corrige les fichiers de code ou de configuration responsables, puis lance les vérifications proportionnées pour confirmer la réparation. Ne modifie pas d'autres projets, ne supprime pas de données sans justification, et ne commit/push pas. À la fin, résume la cause, les fichiers modifiés et les validations effectuées."

    if [ -r /dev/tty ] && [ -t 0 ]; then
        printf '%b' "${BLUE}🧭 Ouverture de Codex dans ${project_dir} pour diagnostiquer et réparer...${NC}\n" > /dev/tty
        printf '%b' "${YELLOW}Le démarrage ShipGlows s'arrête ici pour te laisser résoudre le problème dans Codex.${NC}\n\n" > /dev/tty
        codex -C "$project_dir" "$codex_prompt" < /dev/tty > /dev/tty 2>&1
    else
        echo -e "${BLUE}🧭 Ouverture de Codex dans ${project_dir} pour diagnostiquer et réparer...${NC}"
        echo -e "${YELLOW}Le démarrage ShipGlows s'arrête ici pour te laisser résoudre le problème dans Codex.${NC}"
        codex -C "$project_dir" "$codex_prompt"
    fi
}

offer_codex_environment_repair() {
    local project_dir=$1
    local env_name=$2
    local failure_reason=${3:-"un problème de démarrage"}
    local choice

    choice=$(printf '%s\n' \
        "Ouvrir Codex dans le workspace pour diagnostiquer et réparer" \
        "Retourner au menu" \
        | ui_choose "${env_name}: ${failure_reason}. Que veux-tu faire ?") || return 1

    case "$choice" in
        "Ouvrir Codex dans le workspace pour diagnostiquer et réparer")
            launch_codex_environment_repair "$project_dir" "$env_name" "$failure_reason"
            return $?
            ;;
        *)
            return 1
            ;;
    esac
}

prompt_node_package_manager_choice() {
    local project_dir=$1
    local current_pm=$2
    local choice

    echo -e "${BLUE}Astuce ShipGlows:${NC} garde npm pour un démarrage immédiat, ou ouvre Codex pour une vraie migration guidée vers ${CYAN}pnpm${NC}."

    choice=$(printf '%s\n' \
        "Conserver npm et continuer" \
        "Ouvrir Codex pour migrer vers pnpm" \
        "Annuler le démarrage" \
        | ui_choose "Gestionnaire détecté: ${current_pm}. Que veux-tu faire ?") || return 1

    case "$choice" in
        "Conserver npm et continuer")
            echo "npm"
            return 0
            ;;
        "Ouvrir Codex pour migrer vers pnpm")
            launch_codex_pnpm_migration "$project_dir" || return 1
            return 20
            ;;
        *)
            return 1
            ;;
    esac
}

validate_flox_runtime_package_token() {
    local token=$1

    if [ -z "$token" ]; then
        return 1
    fi

    if [[ ! "$token" =~ ^[A-Za-z0-9][A-Za-z0-9._+-]*(@[A-Za-z0-9][A-Za-z0-9._+-]*)?$ ]]; then
        return 1
    fi

    if [[ "$token" == -* ]]; then
        return 1
    fi

    if [[ "$token" == *"@"* ]]; then
        local version_part="${token#*@}"
        if [[ "$version_part" == -* ]] || [ -z "$version_part" ]; then
            return 1
        fi
    fi

    return 0
}

ensure_flox_runtime_packages() {
    local project_dir=$1
    local lang=$2
    local pm=$3
    local package_var_name=""
    local package_spec=""
    local runtime_label=""
    local runtime_check_cmd=""
    local -a runtime_packages=()
    local token=""

    case "$lang" in
        dart)
            package_var_name="SHIPGLOWS_FLOX_DART_PACKAGES"
            package_spec="${SHIPGLOWS_FLOX_DART_PACKAGES:-}"
            runtime_label="Dart"
            runtime_check_cmd="dart --version"
            ;;
        flutter)
            package_var_name="SHIPGLOWS_FLOX_FLUTTER_PACKAGES"
            package_spec="${SHIPGLOWS_FLOX_FLUTTER_PACKAGES:-}"
            runtime_label="Flutter"
            runtime_check_cmd="flutter --version"
            ;;
        *)
            return 0
            ;;
    esac

    read -r -a runtime_packages <<< "$package_spec"
    if [ ${#runtime_packages[@]} -eq 0 ]; then
        error "Aucun paquet Flox configuré pour le runtime $runtime_label"
        info "Projet: $project_dir"
        info "Type détecté: $lang ($pm)"
        info "Variable attendue: $package_var_name"
        return 1
    fi

    for token in "${runtime_packages[@]}"; do
        if ! validate_flox_runtime_package_token "$token"; then
            error "Valeur invalide pour $package_var_name: $token"
            info "Projet: $project_dir"
            info "Type détecté: $lang ($pm)"
            info "Format accepté: package ou package@version (ex: flutter@3.41.5-sdk-links)"
            info "Refusés: chemins, flake installables, tokens commençant par '-', quotes et caractères shell"
            return 1
        fi
    done

    if (cd "$project_dir" && flox activate -- bash -lc "$runtime_check_cmd" >/dev/null 2>&1); then
        echo -e "${GREEN}✅ Runtime $runtime_label déjà disponible dans Flox${NC}"
        return 0
    fi

    local package_string="${runtime_packages[*]}"
    echo -e "${BLUE}📦 Projet $runtime_label détecté — provisioning Flox (${package_string})...${NC}"

    if ! flox install -d "$project_dir" "${runtime_packages[@]}"; then
        error "Échec du provisioning runtime Flox"
        info "Projet: $project_dir"
        info "Type détecté: $lang ($pm)"
        info "Paquet(s): $package_string"
        info "Retry: flox install -d \"$project_dir\" $package_string"
        info "Override: export $package_var_name='<package>'"
        return 1
    fi

    if ! (cd "$project_dir" && flox activate -- bash -lc "$runtime_check_cmd" >/dev/null 2>&1); then
        error "Le runtime $runtime_label n'est pas disponible après installation Flox"
        info "Projet: $project_dir"
        info "Type détecté: $lang ($pm)"
        info "Paquet(s): $package_string"
        info "Vérification manuelle: (cd \"$project_dir\" && flox activate -- $runtime_check_cmd)"
        info "Override: export $package_var_name='<package>'"
        return 1
    fi

    echo -e "${GREEN}✅ Runtime $runtime_label prêt dans Flox${NC}"
    return 0
}

python_runtime_command() {
    local project_dir=$1

    cd "$project_dir" || return 1

    if [ -d ".shipglows-pydeps" ]; then
        echo "PYTHONPATH=./.shipglows-pydeps python3"
    elif [ -d ".shipglows-pydeps" ]; then
        echo "PYTHONPATH=./.shipglows-pydeps python3"
    elif [ -x ".venv/bin/python" ] && ./.venv/bin/python -m pip --version >/dev/null 2>&1; then
        echo "./.venv/bin/python"
    elif [ -x "venv/bin/python" ] && ./venv/bin/python -m pip --version >/dev/null 2>&1; then
        echo "./venv/bin/python"
    else
        echo "python3"
    fi
}

# Resolve the runtime environment for an explicitly selected launch surface.
# Existing shared/owned Flox roots are reused; catalog-only surfaces initialize
# Flox in their own launch directory on first start.
ensure_launch_flox_environment_into() {
    local target="$1" environment_root="$2" launch_path="$3" env_name="$4"
    if [ -d "$environment_root/.flox" ]; then
        _shipglows_assign "$target" "$environment_root"
        return $?
    fi
    init_flox_env "$launch_path" "$env_name" || return 1
    _shipglows_assign "$target" "$launch_path"
}

# Create or init Flox environment for project
init_flox_env() {
    local project_dir=$1
    local project_name=$2

    log INFO "Initializing Flox environment: $project_name at $project_dir"

    # Check if flox is installed
    if ! command -v flox >/dev/null 2>&1; then
        error "Flox is not installed"
        info "Install with: curl -fsSL https://flox.dev/install | bash"
        return 1
    fi

    cd "$project_dir" || return 1

    # Detect project type
    local project_type
    project_type=$(detect_project_type "$project_dir")
    local lang
    lang=$(echo "$project_type" | cut -d: -f1)
    local pm
    pm=$(echo "$project_type" | cut -d: -f2)

    if [ -d ".flox" ]; then
        if [ "$lang" = "dart" ] || [ "$lang" = "flutter" ]; then
            echo -e "${BLUE}🔄 Environnement Flox existant — vérification runtime $lang...${NC}"
            ensure_flox_runtime_packages "$project_dir" "$lang" "$pm" || return 1
        fi
        log DEBUG "Flox environment already exists for $project_name ($lang)"
        return 0
    fi

    echo -e "${BLUE}🔧 Création de l'environnement Flox...${NC}"

    echo -e "${BLUE}📦 Type détecté: $lang ($pm)${NC}"

    # Init flox environment
    if ! flox init -d "$project_dir" 2>/dev/null; then
        error "Échec de l'initialisation Flox"
        return 1
    fi

    # Install packages based on project type
    case "$lang" in
        nodejs)
            echo -e "${BLUE}📦 Installation de Node.js...${NC}"
            flox install nodejs 2>&1 | tail -1
            # Install package manager if needed
            if [ "$pm" = "pnpm" ]; then
                echo -e "${BLUE}📦 Installation de pnpm...${NC}"
                flox install pnpm 2>&1 | tail -1
            elif [ "$pm" = "yarn" ]; then
                echo -e "${BLUE}📦 Installation de yarn...${NC}"
                flox install yarn 2>&1 | tail -1
            fi
            ;;
        python)
            echo -e "${BLUE}🐍 Installation de Python et pip...${NC}"
            if ! flox install $SHIPGLOWS_FLOX_PYTHON_PACKAGES 2>&1 | tail -1; then
                warning "Impossible d'installer les paquets Python Flox configurés"
            fi
            ;;
        rust)
            echo -e "${BLUE}🦀 Installation de Rust...${NC}"
            flox install rustc cargo
            ;;
        go)
            echo -e "${BLUE}🐹 Installation de Go...${NC}"
            flox install go
            ;;
        dart)
            ensure_flox_runtime_packages "$project_dir" "$lang" "$pm" || return 1
            ;;
        flutter)
            ensure_flox_runtime_packages "$project_dir" "$lang" "$pm" || return 1
            ;;
        generic)
            echo -e "${YELLOW}📄 Projet générique - environnement Flox de base${NC}"
            ;;
    esac
    
    # Install project dependencies if needed
    if [ "$lang" = "nodejs" ]; then
        echo -e "${BLUE}📦 Installation des dépendances du projet...${NC}"
        cd "$project_dir"
        if [ "$pm" = "npm" ]; then
            pm=$(prompt_node_package_manager_choice "$project_dir" "$pm") || return 1
        fi
        if [ "$pm" = "pnpm" ] && [ -f "pnpm-lock.yaml" ]; then
            flox activate -- pnpm install 2>&1 | grep -v "Progress:" || true
        elif [ "$pm" = "yarn" ] && [ -f "yarn.lock" ]; then
            flox activate -- yarn install 2>&1 | grep -v "Progress:" || true
        elif [ -f "package.json" ]; then
            local npm_output
            npm_output=$(flox activate -- npm install 2>&1)
            if echo "$npm_output" | grep -q "ERESOLVE"; then
                echo -e "${YELLOW}⚠️  Conflit de peer deps détecté, retry avec --legacy-peer-deps...${NC}"
                flox activate -- npm install --legacy-peer-deps 2>&1 | grep -v "npm WARN" || true
            else
                echo "$npm_output" | grep -v "npm WARN" || true
            fi
        fi
        echo -e "${GREEN}✅ Dépendances installées${NC}"
    elif [ "$lang" = "python" ]; then
        echo -e "${BLUE}🐍 Configuration de l'environnement Python...${NC}"
        cd "$project_dir"
        local py_runtime_cmd="python3"
        local pydeps_dir=".shipglows-pydeps"
        local installed_ok=false

        if ! flox activate -- python3 --version >/dev/null 2>&1; then
            warning "Python3 n'est pas disponible dans Flox après l'initialisation"
        fi

        # Prefer an isolated venv when the host Python supports it.
        if [ ! -x ".venv/bin/python" ] && [ ! -x "venv/bin/python" ]; then
            echo -e "${BLUE}   Creating Python venv...${NC}"
            flox activate -- python3 -m venv .venv >/dev/null 2>&1 || true
        fi

        if [ -x ".venv/bin/python" ]; then
            py_runtime_cmd="./.venv/bin/python"
        elif [ -x "venv/bin/python" ]; then
            py_runtime_cmd="./venv/bin/python"
        fi

        # Install requirements if they exist
        if [ -f "requirements.txt" ]; then
            echo -e "${BLUE}   Installing requirements.txt...${NC}"
            if [ "$py_runtime_cmd" = "./.venv/bin/python" ] || [ "$py_runtime_cmd" = "./venv/bin/python" ]; then
                "$py_runtime_cmd" -m ensurepip --upgrade >/dev/null 2>&1 || true
                "$py_runtime_cmd" -m pip install -r requirements.txt -q 2>&1 && installed_ok=true || true
            fi

            if [ "$installed_ok" != "true" ]; then
                mkdir -p "$pydeps_dir"
                flox activate -- python3 -m pip install --break-system-packages --target "$pydeps_dir" -r requirements.txt -q 2>&1 && installed_ok=true || true
            fi
        elif [ -f "pyproject.toml" ]; then
            echo -e "${BLUE}   Installing from pyproject.toml...${NC}"
            if [ "$py_runtime_cmd" = "./.venv/bin/python" ] || [ "$py_runtime_cmd" = "./venv/bin/python" ]; then
                "$py_runtime_cmd" -m ensurepip --upgrade >/dev/null 2>&1 || true
                "$py_runtime_cmd" -m pip install -e . -q 2>&1 && installed_ok=true || true
            fi

            if [ "$installed_ok" != "true" ]; then
                mkdir -p "$pydeps_dir"
                flox activate -- python3 -m pip install --break-system-packages --target "$pydeps_dir" . -q 2>&1 && installed_ok=true || true
            fi
        fi

        if [ "$installed_ok" = "true" ]; then
            echo -e "${GREEN}✅ Dépendances Python installées${NC}"
        else
            warning "Les dépendances Python n'ont pas pu être installées automatiquement"
        fi
        echo -e "${GREEN}✅ Environnement Python configuré${NC}"
    fi
    
    # Fix port configuration in project files
    fix_port_config "$project_dir"
        
    success "Environnement Flox créé pour $project_name"
    return 0
}

