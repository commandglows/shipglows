# ============================================================================
# ENV REGISTRY — single source of truth for env status
# Updated by env_start/env_stop, read by show_dashboard (no subprocesses)
# ============================================================================

SHIPGLOWS_REGISTRY="${SHIPGLOWS_REGISTRY:-$SHIPGLOWS_STATE_DIR/envs.reg}"
SHIPGLOWS_REGISTRY="$SHIPGLOWS_REGISTRY"
SHIPGLOWS_REGISTRY_SYNCED=false
SHIPGLOWS_REGISTRY_SYNCED=false
SHIPGLOWS_REGISTRY_CHECKED_AT=0
: "${SHIPGLOWS_REGISTRY_CACHE_TTL:=300}"
: "${SHIPGLOWS_REGISTRY_LOCK_ATTEMPTS:=20}"
: "${SHIPGLOWS_REGISTRY_LOCK_INTERVAL:=0.05}"
# Longer than the default 1s acquisition budget, so a writer observed between
# mkdir and its pid write cannot be reclaimed by the same contending call.
: "${SHIPGLOWS_REGISTRY_EMPTY_LOCK_GRACE_SECONDS:=2}"

SHIPGLOWS_REGISTRY_INVALIDATED_FILE="${SHIPGLOWS_REGISTRY_INVALIDATED_FILE:-${SHIPGLOWS_REGISTRY}.invalidated}"
SHIPGLOWS_REGISTRY_LOCK_DIR="${SHIPGLOWS_REGISTRY_LOCK_DIR:-${SHIPGLOWS_REGISTRY}.lock}"

# Bash 4 printf -v follows dynamic scope. Destination-variable APIs therefore
# reserve __sgdv_* for function-specific internal locals; public callers must
# use ordinary names. Distinct per-function suffixes keep nested APIs safe.
_shipglows_assign() {
    local __sgdv_assign_target="${1:-}"
    local __sgdv_assign_value="${2-}"
    [[ "$__sgdv_assign_target" =~ ^[a-zA-Z_][a-zA-Z0-9_]*$ ]] || return 1
    printf -v "$__sgdv_assign_target" '%s' "$__sgdv_assign_value"
}

# Return whether a directory contains a supported application launch target.
# Run command detection in a subshell because several legacy detectors change
# their working directory while inspecting manifests.
flox_launch_target_is_supported() {
    local launch_path="$1" command=""
    [ -d "$launch_path" ] || return 1
    if [ ! -f "$launch_path/package.json" ] && \
       [ ! -f "$launch_path/requirements.txt" ] && \
       [ ! -f "$launch_path/pyproject.toml" ] && \
       [ ! -f "$launch_path/Cargo.toml" ] && \
       [ ! -f "$launch_path/go.mod" ] && \
       [ ! -f "$launch_path/pubspec.yaml" ]; then
        return 1
    fi
    command=$(detect_dev_command "$launch_path" 2>/dev/null || true)
    [ -n "$command" ] && [ "$command" != "echo 'No dev command detected'" ]
}

# A nested Flox root owns its entire subtree. Parent environments must not
# claim launch targets from that independently managed environment.
flox_path_crosses_nested_environment() {
    local environment_root="${1%/}" candidate="${2%/}" cursor="$candidate"
    while [ "$cursor" != "$environment_root" ] && [ "$cursor" != "/" ]; do
        [ -d "$cursor/.flox" ] && return 0
        cursor=$(dirname "$cursor")
    done
    return 1
}

# Emit every supported application launch target below a project boundary.
# Direct applications win. Otherwise scan only ordinary project directories:
# hidden implementation trees and surfaces deeper than the native Windows
# catalogue boundary are not user-launchable project surfaces.
list_project_launch_paths() {
    local project_root="${1%/}" candidate_file="" manifest="" candidate=""
    [ -d "$project_root" ] || return 1

    if flox_launch_target_is_supported "$project_root"; then
        printf '%s\n' "$project_root"
        return 0
    fi

    candidate_file=$(mktemp "${TMPDIR:-/tmp}/shipglows-flox-launch.XXXXXX" 2>/dev/null) || return 1
    register_temp_file "$candidate_file"
    if ! find "$project_root" -mindepth 1 -maxdepth 4 \
        \( -name "node_modules" -o -name ".git" -o -name "venv" -o -name ".venv" \
           -o -name "__pycache__" -o -name "target" -o -name ".next" -o -name ".nuxt" \
           -o -name "dist" -o -name ".cache" -o -name ".pnpm" -o -name ".yarn" \
           -o -type d -name ".*" \) -prune \
        -o -type f \( -name "package.json" -o -name "requirements.txt" -o -name "pyproject.toml" \
           -o -name "Cargo.toml" -o -name "go.mod" -o -name "pubspec.yaml" \) -print0 \
        > "$candidate_file" 2>/dev/null; then
        rm -f "$candidate_file" 2>/dev/null || true
        return 1
    fi

    declare -A seen_candidates=()
    while IFS= read -r -d '' manifest; do
        candidate=$(dirname "$manifest")
        [ -z "${seen_candidates[$candidate]+x}" ] || continue
        seen_candidates["$candidate"]=1
        flox_path_crosses_nested_environment "$project_root" "$candidate" && continue
        flox_launch_target_is_supported "$candidate" || continue
        printf '%s\n' "$candidate"
    done < "$candidate_file"
    rm -f "$candidate_file" 2>/dev/null || true
}

list_flox_launch_paths() {
    local environment_root="${1%/}"
    [ -d "$environment_root/.flox" ] || return 1
    list_project_launch_paths "$environment_root"
}

# Resolve the one application launched inside a Flox environment. Callers that
# operate on a root path must still reject ambiguity and require an explicit
# registered surface instead of silently choosing alphabetically.
resolve_flox_launch_path_into() {
    local target="$1" environment_root="${2%/}" candidate=""
    local candidates=()
    while IFS= read -r candidate; do
        [ -n "$candidate" ] && candidates+=("$candidate")
    done < <(list_flox_launch_paths "$environment_root")

    if [ "${#candidates[@]}" -eq 1 ]; then
        _shipglows_assign "$target" "${candidates[0]}"
        return $?
    fi
    if [ "${#candidates[@]}" -gt 1 ]; then
        log ERROR "Ambiguous Flox environment $environment_root: multiple launch targets (${candidates[*]})"
        return 2
    fi
    log WARNING "Skipping Flox environment without a supported launch target: $environment_root"
    return 1
}

# Emit one canonical name|environment_root|launch_path record for every native
# application surface owned by a Flox environment.
scan_flox_projects() {
    [ -d "$PROJECTS_DIR" ] || return 0

    local scan_file
    scan_file=$(mktemp "${TMPDIR:-/tmp}/shipglows-flox-scan.XXXXXX" 2>/dev/null) || return 1
    register_temp_file "$scan_file"

    if ! find "$PROJECTS_DIR" -maxdepth 4 \
        \( -name "node_modules" -o -name ".git" -o -name "venv" -o -name ".venv" \
           -o -name "__pycache__" -o -name "target" -o -name ".next" -o -name ".nuxt" \
           -o -name "dist" -o -name ".cache" -o -name ".pnpm" -o -name ".yarn" \) -prune \
        -o -type d -name ".flox" -print0 -prune > "$scan_file" 2>/dev/null; then
        rm -f "$scan_file" 2>/dev/null || true
        return 1
    fi

    local flox_dir environment_root launch_path name
    declare -A seen_names=()
    while IFS= read -r -d '' flox_dir; do
        environment_root="${flox_dir%/.flox}"
        [ -d "$environment_root/.flox" ] || continue
        while IFS= read -r launch_path; do
            [ -n "$launch_path" ] || continue
            case "$environment_root$launch_path" in
                *'|'*|*$'\n'*)
                    log WARNING "Skipping Flox project with unsupported registry path"
                    continue
                    ;;
            esac
            name=$(derive_pm2_app_name "$launch_path") || continue
            case "$name" in
                ''|*'|'*|*$'\n'*) continue ;;
            esac
            if [ -n "${seen_names[$name]+x}" ]; then
                log WARNING "Skipping duplicate environment name: $name"
                continue
            fi
            seen_names[$name]=1
            printf '%s|%s|%s\n' "$name" "$environment_root" "$launch_path"
        done < <(list_flox_launch_paths "$environment_root")
    done < "$scan_file"

    rm -f "$scan_file" 2>/dev/null || true
}

# Discover runnable surfaces in cloned Git repositories without creating Flox
# state. Each uninitialized surface owns its future environment directory.
scan_workspace_projects() {
    [ -d "$PROJECTS_DIR" ] || return 0

    local repo_file
    repo_file=$(mktemp "${TMPDIR:-/tmp}/shipglows-repositories.XXXXXX" 2>/dev/null) || return 1
    register_temp_file "$repo_file"
    if ! find "$PROJECTS_DIR" -mindepth 1 -maxdepth 4 \
        \( -type d -name ".*" ! -name ".git" \) -prune \
        -o -type d -name ".git" -print0 -prune > "$repo_file" 2>/dev/null; then
        rm -f "$repo_file" 2>/dev/null || true
        return 1
    fi

    local git_dir repo_root launch_path environment_root name cursor
    declare -A seen_names=()
    while IFS= read -r -d '' git_dir; do
        repo_root="${git_dir%/.git}"
        while IFS= read -r launch_path; do
            [ -n "$launch_path" ] || continue
            environment_root="$launch_path"
            cursor="$launch_path"
            while [ "$cursor" != "$repo_root" ] && [ "$cursor" != "/" ]; do
                if [ -d "$cursor/.flox" ]; then
                    environment_root="$cursor"
                    break
                fi
                cursor=$(dirname "$cursor")
            done
            if [ "$cursor" = "$repo_root" ] && [ -d "$repo_root/.flox" ]; then
                environment_root="$repo_root"
            fi
            name=$(derive_pm2_app_name "$launch_path") || continue
            case "$name$environment_root$launch_path" in
                ''|*'|'*|*$'\n'*) continue ;;
            esac
            [ -z "${seen_names[$name]+x}" ] || continue
            seen_names[$name]=1
            printf '%s|%s|%s\n' "$name" "$environment_root" "$launch_path"
        done < <(list_project_launch_paths "$repo_root")
    done < "$repo_file"
    rm -f "$repo_file" 2>/dev/null || true
}

# Merge runtime-owned Flox environments with clone catalogue entries. Flox
# records win, while launch-path deduplication keeps one durable row per app.
scan_managed_projects() {
    local combined_file name environment_root launch_path extra
    combined_file=$(mktemp "${TMPDIR:-/tmp}/shipglows-managed-projects.XXXXXX" 2>/dev/null) || return 1
    register_temp_file "$combined_file"
    if ! scan_flox_projects > "$combined_file" || ! scan_workspace_projects >> "$combined_file"; then
        rm -f "$combined_file" 2>/dev/null || true
        return 1
    fi

    declare -A seen_launch_paths=() seen_names=()
    while IFS='|' read -r name environment_root launch_path extra; do
        [ -n "$name" ] && [ -n "$environment_root" ] && [ -n "$launch_path" ] && [ -z "$extra" ] || continue
        [ -z "${seen_launch_paths[$launch_path]+x}" ] || continue
        if [ -n "${seen_names[$name]+x}" ]; then
            log WARNING "Skipping duplicate environment name: $name"
            continue
        fi
        seen_launch_paths[$launch_path]=1
        seen_names[$name]=1
        printf '%s|%s|%s\n' "$name" "$environment_root" "$launch_path"
    done < "$combined_file"
    rm -f "$combined_file" 2>/dev/null || true
}

registry_is_valid() {
    local file="${1:-$SHIPGLOWS_REGISTRY}"
    [ -f "$file" ] || return 1

    local name status port environment_root launch_path extra
    while IFS='|' read -r name status port environment_root launch_path extra || [ -n "$name$status$port$environment_root$launch_path$extra" ]; do
        [ -n "$name" ] || return 1
        [ -z "$extra" ] || return 1
        [[ "$environment_root" == /* ]] || return 1
        if [ "$status" = "uninitialized" ]; then
            [ -d "$environment_root" ] || return 1
        else
            [ -d "$environment_root/.flox" ] || return 1
        fi
        [ -n "$launch_path" ] || launch_path="$environment_root"
        [[ "$launch_path" == /* ]] && [ -d "$launch_path" ] || return 1
        case "$launch_path" in "$environment_root"|"$environment_root"/*) ;; *) return 1 ;; esac
        case "$name$status$port$environment_root$launch_path" in *$'\n'*) return 1 ;; esac
    done < "$file"
    return 0
}

registry_is_current() {
    local file="${1:-$SHIPGLOWS_REGISTRY}" name status port environment_root launch_path extra
    registry_is_valid "$file" || return 1
    while IFS='|' read -r name status port environment_root launch_path extra || [ -n "$name$status$port$environment_root$launch_path$extra" ]; do
        [ -n "$launch_path" ] && [ -z "$extra" ] || return 1
    done < "$file"
    return 0
}

_registry_empty_lock_is_stale() {
    local grace="$SHIPGLOWS_REGISTRY_EMPTY_LOCK_GRACE_SECONDS" mtime="" now=""
    if ! [[ "$grace" =~ ^[0-9]+$ ]] || [ "$grace" -lt 1 ]; then
        grace=2
    fi

    mtime=$(stat -c '%Y' "$SHIPGLOWS_REGISTRY_LOCK_DIR" 2>/dev/null) || return 1
    now=$(date +%s 2>/dev/null) || return 1
    [[ "$mtime" =~ ^[0-9]+$ && "$now" =~ ^[0-9]+$ ]] || return 1
    [ "$now" -ge "$mtime" ] || return 1
    [ $((now - mtime)) -ge "$grace" ]
}

_registry_acquire_lock() {
    local attempt=0 pid=""
    while [ "$attempt" -lt "$SHIPGLOWS_REGISTRY_LOCK_ATTEMPTS" ]; do
        if mkdir "$SHIPGLOWS_REGISTRY_LOCK_DIR" 2>/dev/null; then
            printf '%s\n' "$BASHPID" > "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid"
            return 0
        fi

        pid=""
        if [ -r "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid" ]; then
            IFS= read -r pid < "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid" || pid=""
        fi
        if [ -n "$pid" ]; then
            # A live owner always wins, regardless of lock age. Only an
            # explicit dead PID is safe to reclaim.
            if ! kill -0 "$pid" 2>/dev/null; then
                rm -f "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid" 2>/dev/null || true
                rmdir "$SHIPGLOWS_REGISTRY_LOCK_DIR" 2>/dev/null || true
                continue
            fi
        elif _registry_empty_lock_is_stale; then
            # Remove only an empty directory. If its owner writes pid between
            # the age check and rmdir, rmdir fails and the live lock survives.
            if rmdir "$SHIPGLOWS_REGISTRY_LOCK_DIR" 2>/dev/null; then
                continue
            fi
        fi

        sleep "$SHIPGLOWS_REGISTRY_LOCK_INTERVAL"
        attempt=$((attempt + 1))
    done
    return 1
}

_registry_release_lock() {
    local pid=""
    if [ -r "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid" ]; then
        IFS= read -r pid < "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid" || pid=""
    fi
    [ "$pid" = "$BASHPID" ] || return 0
    rm -f "$SHIPGLOWS_REGISTRY_LOCK_DIR/pid" 2>/dev/null || true
    rmdir "$SHIPGLOWS_REGISTRY_LOCK_DIR" 2>/dev/null || true
}

invalidate_environment_index_cache() {
    ENV_INDEX_CACHE=""
    ENV_INDEX_CACHE_LOADED=false
    ENV_INDEX_CACHE_FINGERPRINT=""
    ENV_INDEX_CACHE_CHECKED_SECONDS=0
    ENV_LIST_CACHE=""
    ENV_LIST_CACHE_TIME=0
    RESOLVE_PATH_CACHE=""
    RESOLVE_PATH_CACHE_TIME=0
}

invalidate_registry_cache() {
    invalidate_environment_index_cache
    mkdir -p "$(dirname "$SHIPGLOWS_REGISTRY")" 2>/dev/null || return 1
    : > "$SHIPGLOWS_REGISTRY_INVALIDATED_FILE" 2>/dev/null || return 1
    SHIPGLOWS_REGISTRY_SYNCED=false
    SHIPGLOWS_REGISTRY_SYNCED=false
    SHIPGLOWS_REGISTRY_CHECKED_AT=0
}

ensure_registry() {
    local registry_valid=false registry_current=false
    registry_is_valid "$SHIPGLOWS_REGISTRY" && registry_valid=true
    registry_is_current "$SHIPGLOWS_REGISTRY" && registry_current=true

    local stale=true now mtime=0 ttl="$SHIPGLOWS_REGISTRY_CACHE_TTL"
    [[ "$ttl" =~ ^[0-9]+$ ]] || ttl=300
    now=$(date +%s)
    if [ "$SHIPGLOWS_REGISTRY_SYNCED" = "true" ] && [ "$registry_valid" = "true" ] && [ "$registry_current" = "true" ] && [ ! -e "$SHIPGLOWS_REGISTRY_INVALIDATED_FILE" ] && [ $((now - SHIPGLOWS_REGISTRY_CHECKED_AT)) -lt "$ttl" ]; then
        return 0
    fi
    if [ "$registry_valid" = "true" ] && [ "$registry_current" = "true" ] && [ ! -e "$SHIPGLOWS_REGISTRY_INVALIDATED_FILE" ]; then
        mtime=$(stat -c %Y "$SHIPGLOWS_REGISTRY" 2>/dev/null || printf '0')
        if [ $((now - mtime)) -lt "$ttl" ]; then
            stale=false
        fi
    fi

    if [ "$stale" = "false" ]; then
        SHIPGLOWS_REGISTRY_SYNCED=true
        SHIPGLOWS_REGISTRY_SYNCED=true
        SHIPGLOWS_REGISTRY_CHECKED_AT=$now
        return 0
    fi

    if registry_sync; then
        return 0
    fi

    # A refresh failure never destroys a complete last-known-good snapshot.
    if [ "$registry_valid" = "true" ]; then
        log WARNING "Registry refresh unavailable; using last-known-good snapshot"
        return 0
    fi
    log ERROR "Environment registry is unavailable and could not be rebuilt"
    return 1
}

registry_sync() {
    local registry_dir
    registry_dir=$(dirname "$SHIPGLOWS_REGISTRY")
    mkdir -p "$registry_dir" 2>/dev/null || return 1
    chmod 700 "$registry_dir" 2>/dev/null || true
    _registry_acquire_lock || return 1

    local discovery_file snapshot_file
    discovery_file=$(mktemp "$registry_dir/.envs.discovery.XXXXXX" 2>/dev/null) || {
        _registry_release_lock
        return 1
    }
    snapshot_file=$(mktemp "$registry_dir/.envs.reg.XXXXXX" 2>/dev/null) || {
        rm -f "$discovery_file" 2>/dev/null || true
        _registry_release_lock
        return 1
    }
    register_temp_file "$discovery_file"
    register_temp_file "$snapshot_file"
    chmod 600 "$discovery_file" "$snapshot_file" 2>/dev/null || true

    if ! scan_managed_projects > "$discovery_file"; then
        rm -f "$discovery_file" "$snapshot_file" 2>/dev/null || true
        _registry_release_lock
        return 1
    fi

    local pm2_data=""
    local pm2_available=true
    pm2_data_load pm2_data 2>/dev/null || pm2_available=false

    declare -A environment_roots=() launch_paths=() environment_to_name=() launch_to_name=()
    declare -A previous_status=() previous_port=() previous_status_by_launch=() previous_port_by_launch=()
    declare -A previous_status_by_environment=() previous_port_by_environment=()
    declare -A seen=() seen_launch_paths=()
    local name environment_root launch_path status port cwd extra canonical_name
    while IFS='|' read -r name environment_root launch_path extra; do
        [ -n "$name" ] && [ -n "$environment_root" ] && [ -n "$launch_path" ] && [ -z "$extra" ] || continue
        environment_roots[$name]="$environment_root"
        launch_paths[$name]="$launch_path"
        if [ -z "${environment_to_name[$environment_root]+x}" ]; then
            environment_to_name["$environment_root"]="$name"
        else
            environment_to_name["$environment_root"]="__ambiguous__"
        fi
        launch_to_name["$launch_path"]="$name"
    done < "$discovery_file"

    if registry_is_valid "$SHIPGLOWS_REGISTRY"; then
        while IFS='|' read -r name status port environment_root launch_path extra; do
            previous_status[$name]="$status"
            previous_port[$name]="$port"
            if [ -n "$launch_path" ]; then
                previous_status_by_launch[$launch_path]="$status"
                previous_port_by_launch[$launch_path]="$port"
            fi
            previous_status_by_environment[$environment_root]="$status"
            previous_port_by_environment[$environment_root]="$port"
        done < "$SHIPGLOWS_REGISTRY"
    fi

    if [ "$pm2_available" = "true" ]; then
        while IFS='|' read -r name status port cwd extra; do
            [ -n "$name" ] && [ -z "$extra" ] || continue
            canonical_name="$name"
            if [ -n "$cwd" ]; then
                canonical_name="${launch_to_name[$cwd]:-${environment_to_name[$cwd]:-$name}}"
                [ "$canonical_name" = "__ambiguous__" ] && canonical_name="$name"
            fi
            if [ -n "${environment_roots[$canonical_name]:-}" ]; then
                name="$canonical_name"
            fi
            environment_root="${environment_roots[$name]:-}"
            launch_path="${launch_paths[$name]:-}"
            [ -n "$environment_root" ] && [ -d "$environment_root/.flox" ] && [ -d "$launch_path" ] || continue
            case "$name$status$port$environment_root$launch_path" in *'|'*|*$'\n'*) continue ;; esac

            if [ -n "${seen_launch_paths[$launch_path]:-}" ]; then
                continue
            fi
            seen_launch_paths["$launch_path"]="$name"

            printf '%s|%s|%s|%s|%s\n' "$name" "${status:-unknown}" "$port" "$environment_root" "$launch_path" >> "$snapshot_file"
            seen["$name"]=1
        done <<< "$pm2_data"
    fi

    while IFS='|' read -r name environment_root launch_path extra; do
        [ -n "$name" ] && [ -n "$environment_root" ] && [ -n "$launch_path" ] && [ -z "$extra" ] || continue
        if [ -n "${seen_launch_paths[$launch_path]:-}" ]; then
            continue
        fi
        if [ -d "$environment_root/.flox" ]; then
            status="stopped"
        else
            status="uninitialized"
        fi
        port=""
        if [ "$pm2_available" = "false" ] && [ -n "${previous_status[$name]+x}" ]; then
            status="${previous_status[$name]}"
            port="${previous_port[$name]:-}"
        elif [ "$pm2_available" = "false" ] && [ -n "${previous_status_by_launch[$launch_path]+x}" ]; then
            status="${previous_status_by_launch[$launch_path]}"
            port="${previous_port_by_launch[$launch_path]:-}"
        elif [ "$pm2_available" = "false" ] && \
             [ "${environment_to_name[$environment_root]:-__ambiguous__}" != "__ambiguous__" ] && \
             [ -n "${previous_status_by_environment[$environment_root]+x}" ]; then
            status="${previous_status_by_environment[$environment_root]}"
            port="${previous_port_by_environment[$environment_root]:-}"
        fi
        printf '%s|%s|%s|%s|%s\n' "$name" "$status" "$port" "$environment_root" "$launch_path" >> "$snapshot_file"
    done < "$discovery_file"

    if ! registry_is_valid "$snapshot_file"; then
        rm -f "$discovery_file" "$snapshot_file" 2>/dev/null || true
        _registry_release_lock
        return 1
    fi

    chmod 600 "$snapshot_file" 2>/dev/null || true
    if ! mv -f "$snapshot_file" "$SHIPGLOWS_REGISTRY" 2>/dev/null; then
        rm -f "$discovery_file" "$snapshot_file" 2>/dev/null || true
        _registry_release_lock
        return 1
    fi
    rm -f "$discovery_file" "$SHIPGLOWS_REGISTRY_INVALIDATED_FILE" 2>/dev/null || true
    _registry_release_lock

    invalidate_environment_index_cache
    SHIPGLOWS_REGISTRY_SYNCED=true
    SHIPGLOWS_REGISTRY_SYNCED=true
    SHIPGLOWS_REGISTRY_CHECKED_AT=$(date +%s)
    return 0
}

registry_update() {
    local target_name="$1" target_status="$2" target_port="$3" target_environment_root="${4:-}" target_launch_path="${5:-}"
    case "$target_name$target_status$target_port$target_environment_root$target_launch_path" in *'|'*|*$'\n'*) return 1 ;; esac
    if ! registry_is_valid "$SHIPGLOWS_REGISTRY"; then
        ensure_registry || return 1
    fi
    _registry_acquire_lock || return 1

    local registry_dir tmp_file name status port environment_root launch_path extra
    registry_dir=$(dirname "$SHIPGLOWS_REGISTRY")
    tmp_file=$(mktemp "$registry_dir/.envs.update.XXXXXX" 2>/dev/null) || {
        _registry_release_lock
        return 1
    }
    register_temp_file "$tmp_file"
    chmod 600 "$tmp_file" 2>/dev/null || true

    local updated=false
    while IFS='|' read -r name status port environment_root launch_path extra; do
        [ -n "$launch_path" ] || launch_path="$environment_root"
        if [ "$name" = "$target_name" ]; then
            [ -n "$target_environment_root" ] || target_environment_root="$environment_root"
            [ -n "$target_launch_path" ] || target_launch_path="$launch_path"
            printf '%s|%s|%s|%s|%s\n' "$target_name" "$target_status" "$target_port" "$target_environment_root" "$target_launch_path" >> "$tmp_file"
            updated=true
        else
            printf '%s|%s|%s|%s|%s\n' "$name" "$status" "$port" "$environment_root" "$launch_path" >> "$tmp_file"
        fi
    done < "$SHIPGLOWS_REGISTRY"

    if [ "$updated" = "false" ]; then
        [ -n "$target_environment_root" ] && [ -d "$target_environment_root/.flox" ] || {
            rm -f "$tmp_file" 2>/dev/null || true
            _registry_release_lock
            return 1
        }
        if [ -z "$target_launch_path" ]; then
            resolve_flox_launch_path_into target_launch_path "$target_environment_root" || {
                rm -f "$tmp_file" 2>/dev/null || true
                _registry_release_lock
                return 1
            }
        fi
        printf '%s|%s|%s|%s|%s\n' "$target_name" "$target_status" "$target_port" "$target_environment_root" "$target_launch_path" >> "$tmp_file"
    fi

    if ! registry_is_valid "$tmp_file" || ! mv -f "$tmp_file" "$SHIPGLOWS_REGISTRY" 2>/dev/null; then
        rm -f "$tmp_file" 2>/dev/null || true
        _registry_release_lock
        return 1
    fi
    chmod 600 "$SHIPGLOWS_REGISTRY" 2>/dev/null || true
    rm -f "$SHIPGLOWS_REGISTRY_INVALIDATED_FILE" 2>/dev/null || true
    _registry_release_lock
    invalidate_environment_index_cache
    SHIPGLOWS_REGISTRY_SYNCED=true
    SHIPGLOWS_REGISTRY_SYNCED=true
    SHIPGLOWS_REGISTRY_CHECKED_AT=$(date +%s)
    return 0
}

