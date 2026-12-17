# Web Inspector Functions
# Generate CSS selector for an element
generate_css_selector() {
    local element="$1"
    echo "css-selector-for-$element" | sed 's/[^a-zA-Z0-9_-]/-/g'
}

remove_next_script_import_if_unused() {
    local layout_file=$1

    [ -f "$layout_file" ] || return 0

    if grep -q 'shipglows-inspector\|shipglows-inspector' "$layout_file"; then
        return 0
    fi

    if grep -q 'import Script from "next/script";' "$layout_file" && ! grep -q '<Script' "$layout_file"; then
        sed -i '/import Script from "next\/script";/d' "$layout_file"
    fi
}

remove_web_inspector_snippet() {
    local target_file=$1

    [ -f "$target_file" ] || return 0

    perl -0pi -e 's/\s*<!-- shipglows-inspector -->\s*<script src="\/shipglows-inspector\.js" defer><\/script>\s*//g' "$target_file"
    perl -0pi -e 's/\s*<!-- shipglows-inspector -->\s*<script src="\/shipglows-inspector\.js" defer><\/script>\s*//g' "$target_file"
    perl -0pi -e 's/\s*<Script src="\/shipglows-inspector\.js" strategy="afterInteractive" id="shipglows-inspector" \/>\s*//g' "$target_file"
    perl -0pi -e 's/\s*<Script src="\/shipglows-inspector\.js" strategy="afterInteractive" id="shipglows-inspector" \/>\s*//g' "$target_file"
}

web_inspector_is_enabled() {
    if [ -f "public/shipglows-inspector.js" ] || [ -f "public/shipglows-inspector.js" ]; then
        return 0
    fi

    if [ -f "index.html" ] && grep -q 'shipglows-inspector\|shipglows-inspector' "index.html"; then
        return 0
    fi

    local layout=""
    for layout in src/layouts/*.astro \
        app/layout.tsx app/layout.jsx src/app/layout.tsx src/app/layout.jsx \
        apps/*/app/layout.tsx apps/*/app/layout.jsx apps/*/src/app/layout.tsx apps/*/src/app/layout.jsx \
        packages/*/app/layout.tsx packages/*/app/layout.jsx packages/*/src/app/layout.tsx packages/*/src/app/layout.jsx; do
        [ -f "$layout" ] || continue
        if grep -q 'shipglows-inspector\|shipglows-inspector' "$layout"; then
            return 0
        fi
    done

    local app_dir=""
    for app_dir in apps/* packages/*; do
        [ -d "$app_dir" ] || continue
        if [ -f "$app_dir/public/shipglows-inspector.js" ] || [ -f "$app_dir/public/shipglows-inspector.js" ]; then
            return 0
        fi
    done

    return 1
}

# Initialize web inspector
init_web_inspector() {
    local script_path="${SCRIPT_DIR}/injectors/web-inspector.js"
    local style_path="${SCRIPT_DIR}/injectors/web-inspector.css"
    local script_name="shipglows-inspector.js"
    local style_name="shipglows-inspector.css"
    local marker="<!-- shipglows-inspector -->"
    local script_tag='<script src="/shipglows-inspector.js" defer></script>'

    if [ ! -f "$script_path" ]; then
        log ERROR "Web inspector script not found at $script_path"
        echo "Error: Web inspector script not found at $script_path"
        return 1
    fi

    # Step 1: Copy script to project's public/ directory
    mkdir -p public
    cp "$script_path" "public/$script_name"
    if [ -f "$style_path" ]; then
        cp "$style_path" "public/$style_name"
    fi
    echo "Copied web inspector to public/$script_name"

    # Step 2: Add script tag to the appropriate file
    if [ -f "index.html" ]; then
        # Vite/React/Vue projects with root index.html
        if ! grep -q "shipglows-inspector\|shipglows-inspector" "index.html"; then
            sed -i "s|</body>|  ${marker}\n  ${script_tag}\n</body>|" "index.html"
            echo "Injected script tag into index.html"
        else
            echo "Script tag already present in index.html"
        fi
    elif [ -f "package.json" ] && grep -q '"astro"' package.json; then
        # Astro projects: inject into layout files
        local injected=false
        for layout in src/layouts/*.astro; do
            [ -f "$layout" ] || continue
            if grep -q "</body>" "$layout" && ! grep -q "shipglows-inspector\|shipglows-inspector" "$layout"; then
                sed -i "s|</body>|  ${marker}\n  ${script_tag}\n</body>|" "$layout"
                echo "Injected script tag into $layout"
                injected=true
            elif grep -q "shipglows-inspector\|shipglows-inspector" "$layout"; then
                echo "Script tag already present in $layout"
                injected=true
            fi
        done
        if [ "$injected" = false ]; then
            log WARNING "No layout with </body> found for Astro project"
            echo "Warning: No layout with </body> found for Astro project"
        fi
    else
        # Check for Next.js project (direct or monorepo)
        local is_nextjs=false
        local layout_file=""
        local public_dir="public"

        # Direct Next.js detection (next.config.*, next-env.d.ts, or "next" in package.json)
        if [ -f "next.config.ts" ] || [ -f "next.config.js" ] || [ -f "next.config.mjs" ] || [ -f "next-env.d.ts" ] || ([ -f "package.json" ] && grep -q '"next"' package.json); then
            is_nextjs=true
            for candidate in "app/layout.tsx" "app/layout.jsx" "src/app/layout.tsx" "src/app/layout.jsx"; do
                if [ -f "$candidate" ]; then
                    layout_file="$candidate"
                    break
                fi
            done
        fi

        # Monorepo detection (check apps/* and packages/* for Next.js indicators)
        if [ "$is_nextjs" = false ]; then
            for app_dir in apps/* packages/*; do
                [ -d "$app_dir" ] || continue
                # Check for Next.js indicators in this app
                if [ -f "$app_dir/next.config.ts" ] || [ -f "$app_dir/next.config.js" ] || [ -f "$app_dir/next.config.mjs" ] || [ -f "$app_dir/next-env.d.ts" ] || ([ -f "$app_dir/package.json" ] && grep -q '"next"' "$app_dir/package.json"); then
                    is_nextjs=true
                    # Find layout in this app directory
                    for candidate in "$app_dir/app/layout.tsx" "$app_dir/app/layout.jsx" "$app_dir/src/app/layout.tsx" "$app_dir/src/app/layout.jsx"; do
                        if [ -f "$candidate" ]; then
                            layout_file="$candidate"
                            # For monorepos, also copy to the app's public dir
                            if [ -d "$app_dir/public" ]; then
                                cp "$script_path" "$app_dir/public/$script_name"
                                echo "Copied web inspector to $app_dir/public/$script_name"
                            fi
                            break 2
                        fi
                    done
                fi
            done
        fi

        if [ "$is_nextjs" = true ]; then
            if [ -z "$layout_file" ]; then
                log WARNING "Next.js project detected but no app/layout found"
                echo "Warning: Next.js project detected but no app/layout found"
            elif grep -q "shipglows-inspector\|shipglows-inspector" "$layout_file"; then
                echo "Script already present in $layout_file"
            else
                # Add Script import if not present
                if ! grep -q "from ['\"]next/script['\"]" "$layout_file"; then
                    # Add import after the first import line
                    sed -i '0,/^import /s//import Script from "next\/script";\n&/' "$layout_file"
                    echo "Added Script import to $layout_file"
                fi

                # Add Script component before </body>
                local nextjs_script='<Script src="/shipglows-inspector.js" strategy="afterInteractive" id="shipglows-inspector" />'
                if grep -q "</body>" "$layout_file"; then
                    sed -i "s|</body>|        ${nextjs_script}\n      </body>|" "$layout_file"
                    echo "Injected Script component into $layout_file"
                else
                    log WARNING "No </body> tag found in $layout_file"
                    echo "Warning: No </body> tag found in $layout_file"
                fi
            fi
        else
            log WARNING "Could not find injection target (no index.html, Astro layout, or Next.js layout)"
            echo "Warning: Could not find injection target (no index.html, Astro layout, or Next.js layout)"
        fi
    fi

    echo "Web inspector configured"
}

# -----------------------------------------------------------------------------
# toggle_web_inspector - Enable or disable web inspector for a project
#
# Description:
#   Toggles the web inspector injection. If the inspector JS file exists in
#   the project's public/ directory, it removes it and strips injected script
#   tags. If not present, calls init_web_inspector to inject it.
#
# Arguments:
#   $1 - Project directory (absolute path)
#
# Returns:
#   0 - Success
#   1 - Invalid directory
#
# Outputs:
#   "Web inspector enabled" or "Web inspector disabled"
#
# Example:
#   toggle_web_inspector "/root/myapp"
# -----------------------------------------------------------------------------
toggle_web_inspector() {
    local project_dir=$1

    if [ -z "$project_dir" ] || [ ! -d "$project_dir" ]; then
        error "Invalid project directory: $project_dir"
        return 1
    fi

    cd "$project_dir" || return 1

    if web_inspector_is_enabled; then
        # Disable: remove JS file
        rm -f "public/shipglows-inspector.js" "public/shipglows-inspector.css" "public/shipglows-inspector.js"

        # Remove injected lines from index.html
        if [ -f "index.html" ]; then
            remove_web_inspector_snippet "index.html"
        fi

        # Remove from Astro layouts
        for layout in src/layouts/*.astro; do
            [ -f "$layout" ] || continue
            remove_web_inspector_snippet "$layout"
        done

        # Remove from Next.js layouts
        for candidate in "app/layout.tsx" "app/layout.jsx" "src/app/layout.tsx" "src/app/layout.jsx"; do
            [ -f "$candidate" ] || continue
            remove_web_inspector_snippet "$candidate"
            remove_next_script_import_if_unused "$candidate"
        done

        # Remove from monorepo app layouts
        for app_dir in apps/* packages/*; do
            [ -d "$app_dir" ] || continue
            rm -f "$app_dir/public/shipglows-inspector.js" "$app_dir/public/shipglows-inspector.css" "$app_dir/public/shipglows-inspector.js" 2>/dev/null
            for candidate in "$app_dir/app/layout.tsx" "$app_dir/app/layout.jsx" "$app_dir/src/app/layout.tsx" "$app_dir/src/app/layout.jsx"; do
                [ -f "$candidate" ] || continue
                remove_web_inspector_snippet "$candidate"
                remove_next_script_import_if_unused "$candidate"
            done
        done

        echo "Web inspector disabled"
        log INFO "Web inspector disabled for $project_dir"
    else
        # Enable: call init_web_inspector
        init_web_inspector
        echo "Web inspector enabled"
        log INFO "Web inspector enabled for $project_dir"
    fi

    return 0
}

# -----------------------------------------------------------------------------
# stop_project_tcp_listeners - Stop TCP listeners rooted in a project tree
#
# Only socket-owning processes are targeted. Shells, editors, and other
# processes whose cwd happens to be inside the project remain untouched.
# -----------------------------------------------------------------------------
stop_project_tcp_listeners() {
    local project_dir=$1
    local canonical_project_dir=""
    canonical_project_dir=$(readlink -f -- "$project_dir" 2>/dev/null) || {
        error "Impossible de résoudre le chemin du projet: $project_dir"
        return 1
    }

    if ! command -v ss >/dev/null 2>&1; then
        error "Impossible de détecter les devservers manuels: la commande ss est indisponible"
        return 1
    fi

    # Capture both the kernel start time and cwd. The pair is re-read directly
    # before every signal so a recycled PID or a process that moved out of the
    # project scope is never targeted.
    _project_listener_identity_into() {
        local destination=$1 process_pid=$2 stat_line="" stat_fields="" process_cwd=""
        [ -r "/proc/$process_pid/stat" ] || return 1
        IFS= read -r stat_line < "/proc/$process_pid/stat" || return 1
        stat_fields=${stat_line##*) }
        set -- $stat_fields
        [ "$#" -ge 20 ] || return 1
        process_cwd=$(readlink -f -- "/proc/$process_pid/cwd" 2>/dev/null) || return 1
        printf -v "$destination" '%s|%s' "${20}" "$process_cwd"
    }

    _project_listener_scan() {
        local socket_rows="" process_pid="" identity="" process_cwd=""
        socket_rows=$(ss -H -ltnp 2>/dev/null) || return 1
        while IFS= read -r process_pid; do
            [ -n "$process_pid" ] || continue
            _project_listener_identity_into identity "$process_pid" || continue
            process_cwd=${identity#*|}
            case "$process_cwd" in
                "$canonical_project_dir"|"$canonical_project_dir"/*)
                    printf '%s|%s\n' "$process_pid" "$identity"
                    ;;
            esac
        done < <(printf '%s\n' "$socket_rows" | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u)
    }

    _signal_project_listener() {
        local signal_name=$1 process_pid=$2 expected_identity=$3 current_identity="" current_cwd=""
        _project_listener_identity_into current_identity "$process_pid" || return 0
        [ "$current_identity" = "$expected_identity" ] || return 0
        current_cwd=${current_identity#*|}
        case "$current_cwd" in
            "$canonical_project_dir"|"$canonical_project_dir"/*)
                kill "-$signal_name" "$process_pid" 2>/dev/null || true
                ;;
        esac
    }

    local attempt stable_empty_scans=0 listener_rows="" row="" pid="" identity=""
    for attempt in $(seq 1 60); do
        if ! listener_rows=$(_project_listener_scan); then
            error "Impossible d'inspecter les sockets TCP en écoute"
            unset -f _project_listener_identity_into _project_listener_scan _signal_project_listener
            return 1
        fi

        if [ -z "$listener_rows" ]; then
            stable_empty_scans=$((stable_empty_scans + 1))
            if [ "$stable_empty_scans" -ge 10 ]; then
                unset -f _project_listener_identity_into _project_listener_scan _signal_project_listener
                return 0
            fi
        else
            stable_empty_scans=0
            while IFS= read -r row; do
                pid=${row%%|*}
                identity=${row#*|}
                if [ "$attempt" -ge 40 ]; then
                    _signal_project_listener KILL "$pid" "$identity"
                else
                    _signal_project_listener TERM "$pid" "$identity"
                fi
            done <<< "$listener_rows"
        fi
        sleep 0.1
    done

    unset -f _project_listener_identity_into _project_listener_scan _signal_project_listener
    error "Impossible d'obtenir une période stable sans devserver manuel dans $project_dir"
    return 1
}

# -----------------------------------------------------------------------------
# env_remove - Remove an environment completely
#
# Description:
#   Stops the PM2 process and deletes the project directory.
#   This operation is DESTRUCTIVE and cannot be undone.
#
# Arguments:
#   $1 - Environment identifier (name or path)
#
# Returns:
#   0 - Environment removed
#   1 - Error occurred
#
# Side Effects:
#   - Deletes PM2 process
#   - Removes entire project directory (DESTRUCTIVE!)
#   - Invalidates PM2 cache
#
# Warning:
#   This permanently deletes all project files!
#
# Example:
#   env_remove "myapp"
# -----------------------------------------------------------------------------
env_remove() {
    local identifier=$1

    # Validate identifier
    if [ -z "$identifier" ]; then
        error "Environment identifier is required"
        return 1
    fi

    local project_dir="" launch_path=""
    resolve_project_paths_into project_dir launch_path "$identifier" || {
        project_dir=""
        launch_path=""
    }

    if [ -z "$project_dir" ]; then
        warning "Projet $identifier introuvable ou chemin invalide. Impossible de supprimer."
        return 1
    fi

    local env_name
    env_name=$(derive_pm2_app_name "$launch_path")

    # Stop interactive Flutter sessions before removing their working tree.
    stop_flutter_web_sessions_for_project "$project_dir" || return 1

    # Delete PM2 directly to avoid a check-then-act race. A failed delete is
    # acceptable only when the app is already gone by the time we re-check.
    local pm2_delete_rc=0
    pm2 delete "$env_name" 2>/dev/null || pm2_delete_rc=$?
    if [ "$pm2_delete_rc" -ne 0 ] && pm2_app_exists_by_name "$env_name"; then
        error "Impossible de supprimer le processus PM2 $env_name"
        return 1
    fi
    if [ "$pm2_delete_rc" -eq 0 ]; then
        echo -e "${YELLOW}🛑 Arrêt du processus PM2 $env_name...${NC}"
        pm2 save >/dev/null 2>&1
        # Invalidate cache after PM2 state change
        invalidate_after_pm2_mutation
    fi

    # Remove stale proxy routes even when PM2 had no matching app.
    sync_caddy_after_pm2_change

    # Stop only manual devservers that own TCP listening sockets from inside
    # this project. Do this before deleting the working tree, and abort removal
    # if a listener cannot be stopped safely.
    stop_project_tcp_listeners "$project_dir" || return 1

    # Unregister the local Flox environment before deleting its parent tree.
    # Otherwise Flox can retain a stale path in its global environment index.
    if [ -d "$project_dir/.flox" ]; then
        if ! command -v flox >/dev/null 2>&1; then
            error "Impossible de désenregistrer l'environnement Flox: flox est indisponible"
            return 1
        fi
        if ! flox delete --force --dir="$project_dir" >/dev/null 2>&1; then
            error "Impossible de supprimer l'environnement Flox de $project_dir"
            return 1
        fi
    fi

    # Remove project directory (atomic operation)
    if [ -d "$project_dir" ]; then
        log INFO "Removing environment: $env_name at $project_dir"
        rm -rf "$project_dir" || {
            error "Failed to remove directory: $project_dir"
            log ERROR "Failed to remove $project_dir"
            return 1
        }
        success "Projet $env_name supprimé"
    else
        warning "Répertoire $project_dir introuvable (peut-être déjà supprimé ou chemin incorrect)"
    fi

    invalidate_path_cache
    invalidate_env_list_cache
    invalidate_home_folders_cache

    # Rebuild the durable index now, rather than leaving a stale line until a
    # later dashboard or selector happens to refresh it.
    if ! registry_sync; then
        warning "Projet supprimé, mais le registre des environnements n'a pas pu être synchronisé"
        return 1
    fi

    return 0
}

# -----------------------------------------------------------------------------
# env_rename - Rename an environment (PM2 + Flox + directory)
#
# Description:
#   Stops and deletes the PM2 process under the old name, cleans up Flox,
#   renames the project directory, and re-initializes Flox under the new name.
#   Project files are preserved. The environment is NOT restarted automatically.
#
# Arguments:
#   $1 - Old environment identifier (name or path)
#   $2 - New environment name
#
# Returns:
#   0 - Environment renamed
#   1 - Error occurred
#
# Example:
#   env_rename "my-robots-app" "ContentFlowz-app"
# -----------------------------------------------------------------------------
env_rename() {
    local old_identifier=$1
    local new_name="${2,,}"

    # Validate arguments
    if [ -z "$old_identifier" ] || [ -z "$new_name" ]; then
        error "Usage: env_rename <old_name> <new_name>"
        return 1
    fi

    if ! validate_env_name "$new_name"; then
        return 1
    fi

    local old_dir="" old_launch_path=""
    resolve_project_paths_into old_dir old_launch_path "$old_identifier" || {
        old_dir=""
        old_launch_path=""
    }
    if [ -z "$old_dir" ]; then
        warning "Projet $old_identifier introuvable ou chemin invalide."
        return 1
    fi

    local old_name=$(basename "$old_dir")
    local old_pm2_name
    old_pm2_name=$(derive_pm2_app_name "$old_launch_path")
    local parent_dir=$(dirname "$old_dir")
    local new_dir="$parent_dir/$new_name"

    # Check old and new are different
    if [ "$old_name" = "$new_name" ]; then
        warning "L'ancien et le nouveau nom sont identiques."
        return 1
    fi

    # Check new directory doesn't already exist
    if [ -d "$new_dir" ]; then
        error "Le dossier $new_dir existe déjà."
        return 1
    fi

    # Check new name not already used by another PM2 process
    local existing_pm2=""
    if pm2_app_exists_by_name "$new_name"; then
        existing_pm2="$new_name"
    fi
    if [ -n "$existing_pm2" ]; then
        error "Un process PM2 '$new_name' existe déjà."
        return 1
    fi

    log INFO "Renaming environment: $old_name -> $new_name"

    # 1. Stop & delete PM2 process (idempotent)
    pm2 delete "$old_pm2_name" 2>/dev/null && {
        echo -e "${YELLOW}🛑 Process PM2 $old_pm2_name supprimé${NC}"
    }
    invalidate_after_pm2_mutation

    # 2. Clean up Flox environment (registry + watchdog)
    if [ -d "$old_dir/.flox" ] && command -v flox >/dev/null 2>&1; then
        flox delete -f -d "$old_dir" 2>/dev/null && {
            echo -e "${YELLOW}🧹 Environnement Flox nettoyé${NC}"
        }
    fi

    # 3. Rename directory
    mv "$old_dir" "$new_dir" || {
        error "Impossible de renommer $old_dir -> $new_dir"
        return 1
    }
    echo -e "${BLUE}📁 $old_name -> $new_name${NC}"

    # 4. Remove old ecosystem.config.cjs (will be regenerated on next start)
    rm -f "$new_dir/ecosystem.config.cjs"

    # 5. Re-initialize Flox in new directory
    if command -v flox >/dev/null 2>&1; then
        init_flox_env "$new_dir" "$new_name" || {
            warning "Flox init failed — you can re-init manually with env_start"
        }
    fi

    # 6. Save PM2 state (old process removed from dump)
    pm2 save >/dev/null 2>&1
    invalidate_after_pm2_mutation
    invalidate_path_cache
    invalidate_env_list_cache
    invalidate_home_folders_cache

    success "Projet renommé: $old_name → $new_name"
    info "Lance 'env_start \"$new_name\"' pour démarrer avec le nouveau nom"

    return 0
}

# -----------------------------------------------------------------------------
# get_status_icon - Return emoji status icon for a PM2 status string
#
# Arguments:
#   $1 - PM2 status string (online, stopped, errored, error, etc.)
#
# Outputs:
#   Emoji icon to stdout
#
# Example:
#   icon=$(get_status_icon "online")  # Returns 🟢
# -----------------------------------------------------------------------------
get_status_icon() {
    local status=$1
    case "$status" in
        online)        echo "🟢";;
        stopped)       echo "🟡";;
        uninitialized) echo "⚪";;
        errored|error) echo "🔴";;
        *)             echo "⚪";;
    esac
}

