user_caddy_enabled() {
    [ "${SHIPGLOWS_USER_CADDY_ENABLED:-true}" = "true" ] && command -v caddy >/dev/null 2>&1
}

ensure_user_caddy_dir() {
    mkdir -p "$SHIPGLOWS_USER_CADDY_DIR" "$SHIPGLOWS_USER_CADDY_STORAGE_DIR" 2>/dev/null || return 1
    chmod 700 "$SHIPGLOWS_USER_CADDY_DIR" "$SHIPGLOWS_USER_CADDY_STORAGE_DIR" 2>/dev/null || true
}

user_caddy_pid() {
    local pid=""
    if [ -f "$SHIPGLOWS_USER_CADDY_PID_FILE" ]; then
        pid=$(sed -n '1p' "$SHIPGLOWS_USER_CADDY_PID_FILE" 2>/dev/null)
        if [[ "$pid" =~ ^[0-9]+$ ]] && ps -p "$pid" -o args= 2>/dev/null | grep -Fq "$SHIPGLOWS_USER_CADDYFILE"; then
            printf '%s' "$pid"
            return 0
        fi
    fi
    return 1
}

user_caddy_is_running() {
    user_caddy_pid >/dev/null
}

cli_capability_read_row() {
    local capability_id="$1" implementation_function="$2"
    if declare -F "$implementation_function" >/dev/null 2>&1; then
        printf '%s|available|\n' "$capability_id"
    else
        printf '%s|unavailable|implementationUnavailable\n' "$capability_id"
    fi
}

cli_capability_rows() {
    cli_capability_read_row "project.catalog.read" "refresh_cli_project_catalog"
    cli_capability_read_row "project.create" "refresh_cli_project_catalog"
    cli_capability_read_row "project.runtime.status.read" "pm2_data_load"
    cli_capability_read_row "preview.status.read" "user_caddy_routes_load"
    cli_capability_read_row "workspace.status.read" "flutter_web_registry_lines"
    cli_capability_read_row "system.health.read" "action_health"
    cli_capability_read_row "system.storage.read" "disk_free_bytes"
    cli_capability_read_row "system.memory.read" "mem_available_kb"
    cli_capability_read_row "toolchain.status.read" "show_tools_status"
    cli_capability_read_row "updates.status.read" "updates_total_cached"
    cli_capability_read_row "agents.status.read" "codex_configured_mcp_names"
    cli_capability_read_row "mcp.status.read" "codex_configured_mcp_names"

    printf '%s|disabled|approvalRequired\n' \
        "project.runtime.start" \
        "project.runtime.stop" \
        "project.runtime.restart" \
        "preview.refresh" \
        "workspace.open" \
        "workspace.close" \
        "agent.session.open"

    printf '%s|disabled|operatorOnly\n' \
        "system.logs.read" \
        "system.cleanup" \
        "system.process.stop" \
        "system.reboot" \
        "system.update" \
        "toolchain.install" \
        "mcp.configure" \
        "credentials.manage" \
        "proxy.configure" \
        "environment.remove" \
        "release.publish" \
        "shipglows.install"
}

write_cli_capability_snapshot() {
    local rows_file="$1" output_file="$2" max_bytes="$3"
    command -v node >/dev/null 2>&1 || return 1

    node - "$rows_file" "$output_file" "$max_bytes" <<'NODE' 2>/dev/null
const fs = require('fs');
const [rowsFile, outputFile, maxBytesRaw] = process.argv.slice(2);
const schemaVersion = 'shipglows.cli-capabilities.v1';
const knownIds = new Set([
  'project.catalog.read', 'project.create', 'project.runtime.status.read', 'preview.status.read',
  'workspace.status.read', 'system.health.read', 'system.storage.read',
  'system.memory.read', 'toolchain.status.read', 'updates.status.read',
  'agents.status.read', 'mcp.status.read', 'project.runtime.start',
  'project.runtime.stop', 'project.runtime.restart', 'preview.refresh',
  'workspace.open', 'workspace.close', 'agent.session.open', 'system.logs.read',
  'system.cleanup', 'system.process.stop', 'system.reboot', 'system.update',
  'toolchain.install', 'mcp.configure', 'credentials.manage', 'proxy.configure',
  'environment.remove', 'release.publish', 'shipglows.install',
]);
const validStates = new Set(['available', 'unavailable', 'degraded', 'disabled']);
const maxBytes = Number(maxBytesRaw);
if (!Number.isInteger(maxBytes) || maxBytes < 1024 || maxBytes > 1048576) process.exit(1);

const seen = new Set();
const capabilities = [];
for (const line of fs.readFileSync(rowsFile, 'utf8').split(/\r?\n/).filter(Boolean)) {
  const fields = line.split('|');
  if (fields.length !== 3) process.exit(1);
  const [id, state, reasonCode] = fields;
  if (!knownIds.has(id) || seen.has(id) || !validStates.has(state)) process.exit(1);
  if (reasonCode && !/^[a-z][a-zA-Z0-9]{0,63}$/.test(reasonCode)) process.exit(1);
  seen.add(id);
  capabilities.push({id, state, ...(reasonCode ? {reasonCode} : {})});
}
capabilities.sort((left, right) => left.id.localeCompare(right.id));
const json = JSON.stringify({schemaVersion, generatedAt: new Date().toISOString(), capabilities}, null, 2) + '\n';
if (Buffer.byteLength(json) > maxBytes) process.exit(1);
fs.writeFileSync(outputFile, json, {mode: 0o600, flag: 'w'});
NODE
}

refresh_cli_capability_snapshot() {
    local snapshot_file="$SHIPGLOWS_CLI_CAPABILITIES_FILE"
    local snapshot_dir rows_file candidate
    snapshot_dir=$(dirname "$snapshot_file")
    mkdir -p "$snapshot_dir" 2>/dev/null || return 1
    chmod 700 "$snapshot_dir" 2>/dev/null || true
    rows_file=$(mktemp "$snapshot_dir/.capabilities-rows.XXXXXX") || return 1
    candidate=$(mktemp "$snapshot_dir/.capabilities-v1.XXXXXX") || return 1
    register_temp_file "$rows_file"
    register_temp_file "$candidate"
    chmod 600 "$rows_file" 2>/dev/null || true
    cli_capability_rows > "$rows_file" || return 1
    write_cli_capability_snapshot "$rows_file" "$candidate" "$SHIPGLOWS_CLI_CAPABILITIES_MAX_BYTES" || {
        rm -f "$rows_file" "$candidate" 2>/dev/null || true
        return 1
    }
    chmod 600 "$candidate" 2>/dev/null || true
    mv -f "$candidate" "$snapshot_file" || return 1
    chmod 600 "$snapshot_file" 2>/dev/null || true
    rm -f "$rows_file" 2>/dev/null || true
}

stop_user_caddy() {
    local pid
    pid=$(user_caddy_pid || true)

    if [ -z "$pid" ]; then
        rm -f "$SHIPGLOWS_USER_CADDY_PID_FILE" 2>/dev/null || true
        echo -e "${GREEN}User Caddy is not running.${NC}"
        return 0
    fi

    echo -e "${YELLOW}Stopping user Caddy:${NC} PID $pid"
    if [ "${SHIPGLOWS_USER_CADDY_DRY_RUN:-0}" = "1" ] || [ "${SHIPGLOWS_AGGRESSIVE_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo "kill -TERM $pid"
        return 0
    fi

    kill -TERM "$pid" 2>/dev/null || true
    sleep 1
    if ps -p "$pid" >/dev/null 2>&1; then
        kill -KILL "$pid" 2>/dev/null || true
    fi
    rm -f "$SHIPGLOWS_USER_CADDY_PID_FILE" 2>/dev/null || true
    echo -e "${GREEN}Stopped user Caddy.${NC}"
}

refresh_cli_project_catalog() {
    command -v node >/dev/null 2>&1 || return 1

    local catalog_file="$SHIPGLOWS_CLI_PROJECT_CATALOG_FILE"
    local catalog_dir pm2_file flutter_file registry_file candidate pm2_data=""
    catalog_dir=$(dirname "$catalog_file")
    mkdir -p "$catalog_dir" 2>/dev/null || return 1
    chmod 700 "$catalog_dir" 2>/dev/null || true
    pm2_file=$(mktemp "$catalog_dir/.catalog-pm2.XXXXXX") || return 1
    flutter_file=$(mktemp "$catalog_dir/.catalog-flutter.XXXXXX") || return 1
    registry_file="${SHIPGLOWS_CLI_PROJECT_REGISTRY_FILE:-$SHIPGLOWS_STATE_DIR/cli-project-registry.v1.json}"
    candidate=$(mktemp "$catalog_dir/.catalog-v1.XXXXXX") || return 1
    register_temp_file "$pm2_file"
    register_temp_file "$flutter_file"
    register_temp_file "$candidate"
    chmod 600 "$pm2_file" "$flutter_file" "$candidate" 2>/dev/null || true

    pm2_data_load pm2_data 2>/dev/null || pm2_data=""
    [ -n "$pm2_data" ] && printf '%s\n' "$pm2_data" > "$pm2_file"

    local name port cwd session status
    while IFS='|' read -r name port cwd session; do
        [ -n "$name" ] || continue
        status="stopped"
        if command -v tmux >/dev/null 2>&1 && tmux has-session -t "$session" 2>/dev/null; then
            status="online"
        fi
        printf '%s|%s|%s|%s|%s\n' "$name" "$status" "$port" "$cwd" "$session" >> "$flutter_file"
    done < <(flutter_web_registry_lines false)

    if ! node - "$pm2_file" "$flutter_file" "$registry_file" "$catalog_file" "$candidate" \
        "$SHIPGLOWS_CLI_PROJECT_CATALOG_MAX_PROJECTS" "$SHIPGLOWS_CLI_PROJECT_CATALOG_MAX_BYTES" <<'NODE' 2>/dev/null
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const [pm2File, flutterFile, registryFile, previousFile, outputFile, maxProjectsRaw, maxBytesRaw] = process.argv.slice(2);
const maxProjects = Number(maxProjectsRaw);
const maxBytes = Number(maxBytesRaw);
const schemaVersion = 'shipglows.cli-project-catalog.v1';
const safeText = (value, max = 255) => typeof value === 'string' && value.length > 0 && value.length <= max && !/[\u0000-\u001f|]/.test(value);
const validStatus = new Set(['online', 'launching', 'stopped', 'errored', 'unknown']);
const normalizeStatus = value => validStatus.has(value) ? value : 'unknown';
const validPort = value => Number.isInteger(value) && value >= 1 && value <= 65535;
const validTmuxSession = value => typeof value === 'string' && /^[A-Za-z0-9._-]{1,128}$/.test(value);
const canonicalPath = value => path.resolve(value);
const slugify = value => value.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 48) || 'project';
const digest = value => crypto.createHash('sha256').update(value).digest('hex');
const reservedPreviewSlugs = new Set(['app', 'api', 'runner', 'www']);
const readLines = file => fs.readFileSync(file, 'utf8').split(/\r?\n/).filter(Boolean);
const registrations = (() => {
  try {
    const data = JSON.parse(fs.readFileSync(registryFile, 'utf8'));
    if (data.schemaVersion !== 'shipglows.cli-project-registry.v1' || !Array.isArray(data.projects)) throw new Error('invalid registry');
    return data.projects;
  } catch (error) {
    if (error && error.code === 'ENOENT') return [];
    throw error;
  }
})();
let previous = {projects: []};
try {
  previous = JSON.parse(fs.readFileSync(previousFile, 'utf8'));
  if (previous.schemaVersion !== schemaVersion || !Array.isArray(previous.projects)) previous = {projects: []};
} catch {}
const priorByCwd = new Map(previous.projects.filter(p => safeText(p.cwd, 4096)).map(p => [canonicalPath(p.cwd), p]));
const projects = new Map();
const ingest = (line, source) => {
  const fields = line.split('|');
  if ((source === 'pm2' && fields.length !== 4) || (source === 'flutter-web' && fields.length !== 5)) throw new Error('invalid source row');
  const [displayName, rawStatus, rawPort, rawCwd, tmuxSession = ''] = fields;
  if (!safeText(displayName) || !safeText(rawCwd, 4096) || (tmuxSession && !validTmuxSession(tmuxSession))) throw new Error('invalid project fields');
  // PM2 also supervises internal ShipGlows services. Only port-bearing PM2
  // applications are preview projects; workspace-only projects come from the
  // explicit Flutter/tmux registry instead.
  if (source === 'pm2' && rawPort === '') return;
  const cwd = canonicalPath(rawCwd);
  const status = normalizeStatus(rawStatus);
  const port = rawPort === '' ? null : Number(rawPort);
  if (port !== null && !validPort(port)) throw new Error('invalid project port');
  const prior = priorByCwd.get(cwd);
  const id = prior && /^prj_[a-f0-9]{32}$/.test(prior.id) ? prior.id : `prj_${digest(cwd).slice(0, 32)}`;
  const previewSlug = prior && /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(prior.previewSlug) && !reservedPreviewSlugs.has(prior.previewSlug)
    ? prior.previewSlug : `${slugify(displayName).slice(0, 42)}-${digest(cwd).slice(0, 8)}`;
  // tmuxSession is the runner's workspace base (it creates `<base>-terminal`
  // and `<base>-nvim`), never the Flutter runtime session. Deriving it from the
  // stable id keeps one name for PM2 and Flutter projects across renames.
  const incoming = {id, displayName, previewSlug, status, source, cwd, port, tmuxSession: `sg-${id}`};
  const current = projects.get(cwd);
  if (!current) return projects.set(cwd, incoming);
  const currentLive = /^(online|launching)$/.test(current.status);
  const incomingLive = /^(online|launching)$/.test(status);
  if (currentLive && incomingLive && current.port !== port) throw new Error('conflicting live project ports');
  const preferred = incomingLive && !currentLive ? incoming : current;
  preferred.source = current.source === source ? source : 'pm2+flutter-web';
  projects.set(cwd, preferred);
};
for (const line of readLines(pm2File)) ingest(line, 'pm2');
for (const line of readLines(flutterFile)) ingest(line, 'flutter-web');
for (const entry of registrations) {
  if (!entry || !/^prj_[a-f0-9]{32}$/.test(entry.id) || !safeText(entry.displayName, 120) ||
      !safeText(entry.cwd, 4096) || !/^[0-9]+$/.test(entry.repositoryId) ||
      !/^[A-Za-z0-9_.-]{1,100}\/[A-Za-z0-9_.-]{1,100}$/.test(entry.repositoryFullName) ||
      !/^[A-Za-z][A-Za-z0-9_-]{7,128}$/.test(entry.ownerAccountId) ||
      !/^\d{4}-\d{2}-\d{2}T/.test(entry.createdAt)) throw new Error('invalid registered project');
  const cwd = canonicalPath(entry.cwd);
  const prior = projects.get(cwd);
  const previewSlug = prior ? prior.previewSlug : `${slugify(entry.displayName).slice(0, 42)}-${digest(entry.id).slice(0, 8)}`;
  const project = prior || {id: entry.id, displayName: entry.displayName, previewSlug, status: 'stopped', source: 'github', cwd, port: null, tmuxSession: null};
  if (project.id !== entry.id) throw new Error('registered identity conflict');
  Object.assign(project, {displayName: entry.displayName, ownerAccountId: entry.ownerAccountId,
    repository: {id: entry.repositoryId, fullName: entry.repositoryFullName}, createdAt: entry.createdAt});
  projects.set(cwd, project);
}
const result = [...projects.values()].sort((a, b) => a.id.localeCompare(b.id));
if (!Number.isInteger(maxProjects) || maxProjects < 1 || result.length > maxProjects) throw new Error('catalog project boundary exceeded');
const ids = new Set(), slugs = new Set(), tmuxSessions = new Set(), livePorts = new Map();
for (const item of result) {
  if (reservedPreviewSlugs.has(item.previewSlug) || ids.has(item.id) || slugs.has(item.previewSlug) ||
      (item.tmuxSession && tmuxSessions.has(item.tmuxSession))) throw new Error('duplicate or reserved catalog identity');
  ids.add(item.id); slugs.add(item.previewSlug);
  if (item.tmuxSession) tmuxSessions.add(item.tmuxSession);
  if (/^(online|launching)$/.test(item.status)) {
    if (!validPort(item.port)) throw new Error('live project without a port');
    if (livePorts.has(item.port) && livePorts.get(item.port) !== item.id) throw new Error('duplicate live port');
    livePorts.set(item.port, item.id);
  }
}
const json = JSON.stringify({schemaVersion, generatedAt: new Date().toISOString(), projects: result}, null, 2) + '\n';
if (!Number.isInteger(maxBytes) || maxBytes < 1024 || Buffer.byteLength(json) > maxBytes) throw new Error('catalog byte boundary exceeded');
fs.writeFileSync(outputFile, json, {mode: 0o600});
NODE
    then
        rm -f "$pm2_file" "$flutter_file" "$candidate" 2>/dev/null || true
        return 1
    fi

    chmod 600 "$candidate" 2>/dev/null || true
    mv -f "$candidate" "$catalog_file" || return 1
    chmod 600 "$catalog_file" 2>/dev/null || true
    rm -f "$pm2_file" "$flutter_file" 2>/dev/null || true
    refresh_cli_capability_snapshot || true
}

user_caddy_routes_load() {
    local __sgdv_caddy_target="$1" __sgdv_caddy_routes=""
    [ -f "$SHIPGLOWS_CLI_PROJECT_CATALOG_FILE" ] || return 1
    __sgdv_caddy_routes=$(node - "$SHIPGLOWS_CLI_PROJECT_CATALOG_FILE" "$SHIPGLOWS_PREVIEW_DOMAIN" <<'NODE'
const fs = require('fs');
const [file, domain] = process.argv.slice(2);
if (domain.length > 253 || domain.split('.').some(label => !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label))) process.exit(1);
const data = JSON.parse(fs.readFileSync(file, 'utf8'));
const reservedPreviewSlugs = new Set(['app', 'api', 'runner', 'www']);
if (data.schemaVersion !== 'shipglows.cli-project-catalog.v1' || !Array.isArray(data.projects)) process.exit(1);
for (const item of data.projects) {
  if (!/^(online|launching)$/.test(item.status)) continue;
  if (!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(item.previewSlug) || reservedPreviewSlugs.has(item.previewSlug)) process.exit(1);
  if (!Number.isInteger(item.port) || item.port < 1 || item.port > 65535) process.exit(1);
  console.log(`${item.previewSlug}.${domain}|${item.port}`);
}
NODE
    ) || return 1
    _shipglows_assign "$__sgdv_caddy_target" "$__sgdv_caddy_routes"
}

user_caddy_routes_from_pm2() {
    local routes=""
    user_caddy_routes_load routes || return 1
    [ -n "$routes" ] && printf '%s\n' "$routes"
    return 0
}

write_user_caddyfile() {
    local routes="$1"
    local route_lines=""
    local name port route_index=0 candidate

    while IFS='|' read -r name port; do
        [ -n "$name" ] || continue
        route_index=$((route_index + 1))
        route_lines="${route_lines}    @preview_${route_index} host ${name}"$'\n'
        route_lines="${route_lines}    handle @preview_${route_index} {"$'\n'
        route_lines="${route_lines}        reverse_proxy 127.0.0.1:${port}"$'\n'
        route_lines="${route_lines}    }"$'\n'
    done <<< "$routes"

    ensure_user_caddy_dir || return 1

    candidate=$(mktemp "$SHIPGLOWS_USER_CADDY_DIR/.Caddyfile.XXXXXX") || return 1
    register_temp_file "$candidate"
    cat > "$candidate" << EOF
{
    admin off
    storage file_system $SHIPGLOWS_USER_CADDY_STORAGE_DIR
}

http://$SHIPGLOWS_USER_CADDY_BIND:$SHIPGLOWS_USER_CADDY_PORT {
    bind $SHIPGLOWS_USER_CADDY_BIND
    log {
        output file $SHIPGLOWS_USER_CADDY_LOG_FILE {
            roll_size 5mb
            roll_keep 3
            roll_keep_for 168h
        }
    }
    encode gzip
${route_lines}    respond "ShipGlows preview unavailable" 404
}
EOF
    caddy fmt --overwrite "$candidate" >/dev/null 2>&1 || true
    caddy validate --config "$candidate" --adapter caddyfile >/dev/null 2>&1 || {
        rm -f "$candidate" 2>/dev/null || true
        return 1
    }
    chmod 600 "$candidate" 2>/dev/null || true
    if [ -f "$SHIPGLOWS_USER_CADDYFILE" ]; then
        cp -f "$SHIPGLOWS_USER_CADDYFILE" "${SHIPGLOWS_USER_CADDYFILE}.previous" || return 1
        chmod 600 "${SHIPGLOWS_USER_CADDYFILE}.previous" 2>/dev/null || true
    fi
    mv -f "$candidate" "$SHIPGLOWS_USER_CADDYFILE"
}

start_user_caddy() {
    if ! user_caddy_enabled; then
        return 0
    fi

    ensure_user_caddy_dir || {
        warning "Impossible de créer le runtime Caddy utilisateur: $SHIPGLOWS_USER_CADDY_DIR"
        return 1
    }

    if [ "${SHIPGLOWS_USER_CADDY_DRY_RUN:-0}" = "1" ]; then
        echo "caddy run --config $SHIPGLOWS_USER_CADDYFILE --adapter caddyfile"
        return 0
    fi

    stop_user_caddy >/dev/null 2>&1 || true

    if is_port_in_use "$SHIPGLOWS_USER_CADDY_PORT"; then
        warning "Port user Caddy déjà occupé: $SHIPGLOWS_USER_CADDY_PORT"
        return 1
    fi

    if ! caddy validate --config "$SHIPGLOWS_USER_CADDYFILE" --adapter caddyfile >/dev/null 2>&1; then
        if [ -f "${SHIPGLOWS_USER_CADDYFILE}.previous" ]; then
            mv -f "${SHIPGLOWS_USER_CADDYFILE}.previous" "$SHIPGLOWS_USER_CADDYFILE" 2>/dev/null || true
        fi
        warning "Caddyfile utilisateur invalide: $SHIPGLOWS_USER_CADDYFILE"
        return 1
    fi

    nohup caddy run --config "$SHIPGLOWS_USER_CADDYFILE" --adapter caddyfile >> "$SHIPGLOWS_USER_CADDY_STDOUT_FILE" 2>&1 &
    printf '%s\n' "$!" > "$SHIPGLOWS_USER_CADDY_PID_FILE"
    sleep 0.5

    if user_caddy_is_running; then
        rm -f "${SHIPGLOWS_USER_CADDYFILE}.previous" 2>/dev/null || true
        echo -e "${GREEN}User Caddy running:${NC} http://$SHIPGLOWS_USER_CADDY_BIND:$SHIPGLOWS_USER_CADDY_PORT"
        return 0
    fi

    if [ -f "${SHIPGLOWS_USER_CADDYFILE}.previous" ]; then
        mv -f "${SHIPGLOWS_USER_CADDYFILE}.previous" "$SHIPGLOWS_USER_CADDYFILE" 2>/dev/null || true
    fi
    warning "User Caddy did not stay running; see $SHIPGLOWS_USER_CADDY_STDOUT_FILE"
    return 1
}

refresh_user_caddy_from_pm2() {
    if [ "${SHIPGLOWS_USER_CADDY_ENABLED:-true}" != "true" ]; then
        return 0
    fi

    if ! command -v caddy >/dev/null 2>&1; then
        warning "Caddy non installé; proxy utilisateur ignoré."
        return 0
    fi

    refresh_cli_project_catalog || {
        warning "Catalogue projet invalide; configuration Caddy prÃ©cÃ©dente conservÃ©e."
        return 1
    }
    local routes=""
    user_caddy_routes_load routes || routes=""
    if [ -z "$routes" ]; then
        stop_user_caddy
        return 0
    fi

    if [ "${SHIPGLOWS_USER_CADDY_DRY_RUN:-0}" = "1" ]; then
        echo "User Caddy routes:"
        printf '%s\n' "$routes"
        echo "write $SHIPGLOWS_USER_CADDYFILE"
        echo "listen http://$SHIPGLOWS_USER_CADDY_BIND:$SHIPGLOWS_USER_CADDY_PORT"
        return 0
    fi

    write_user_caddyfile "$routes" || {
        warning "Proxy web utilisateur ignoré; l'accès direct via localhost reste disponible."
        return 1
    }
    start_user_caddy
}

sync_caddy_after_pm2_change() {
    if pm2_has_running_apps; then
        refresh_user_caddy_from_pm2 || true
    else
        stop_user_caddy || true
        stop_caddy_if_no_pm2_apps || true
    fi
}

stop_all_caddy_if_no_pm2_apps() {
    if pm2_has_running_apps; then
        echo -e "${YELLOW}PM2 apps are running; skipping Caddy stop.${NC}"
        return 1
    fi

    stop_user_caddy || true
    stop_caddy_if_no_pm2_apps || true
}

caddy_service_active() {
    systemctl is-active --quiet caddy 2>/dev/null
}

stop_caddy_if_no_pm2_apps() {
    if ! command -v systemctl >/dev/null 2>&1; then
        return 0
    fi

    if ! caddy_service_active; then
        echo -e "${GREEN}Caddy is not running.${NC}"
        return 0
    fi

    if pm2_has_running_apps; then
        echo -e "${YELLOW}PM2 apps are running; skipping Caddy stop.${NC}"
        return 1
    fi

    echo -e "${YELLOW}Caddy is running while no PM2 apps are online.${NC}"
    if [ "${SHIPGLOWS_AGGRESSIVE_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo "sudo systemctl stop caddy"
        return 0
    fi

    if sudo systemctl stop caddy; then
        echo -e "${GREEN}Stopped Caddy.${NC}"
    else
        echo -e "${RED}Failed to stop Caddy.${NC}"
        return 1
    fi
}

aggressive_user_process_groups() {
    ps -eo pid=,ppid=,pgid=,user=,etimes=,rss=,comm=,args= --no-headers 2>/dev/null | awk -v user="$(id -un)" '
        $4 == user {
            pid=$1; pgid=$3; etime=$5; rss=$6; comm=$7
            args=""
            for (i=8; i<=NF; i++) args=args (args == "" ? "" : " ") $i
            # tmux may inherit the foreground process group of a client.
            # Never terminate a group that contains its server: doing so
            # removes its socket and leaves panes with a stale $TMUX value.
            if (comm ~ /^tmux(:|$)/) has_tmux[pgid]=1
            kind=""
            if (comm == "codex" || (comm == "node" && args ~ /\/codex( |$)/)) kind="codex"
            else if (comm == "ranger" || args ~ /\/ranger( |$)/) kind="ranger"
            if (kind != "") {
                count[pgid]++
                rss_sum[pgid]+=rss
                if (etime > etime_max[pgid]) etime_max[pgid]=etime
                if (kinds[pgid] == "") kinds[pgid]=kind
                else if (kinds[pgid] !~ "(^|,)" kind "(,|$)") kinds[pgid]=kinds[pgid] "," kind
                if (pids[pgid] == "") pids[pgid]=pid
                else pids[pgid]=pids[pgid] "," pid
                if (cmd[pgid] == "") cmd[pgid]=comm " " args
            }
        }
        END {
            for (pgid in count) {
                if (!has_tmux[pgid]) {
                    print pgid "|" count[pgid] "|" rss_sum[pgid] "|" etime_max[pgid] "|" kinds[pgid] "|" pids[pgid] "|" cmd[pgid]
                }
            }
        }
    ' | sort -t'|' -k4,4nr
}

show_aggressive_user_process_groups() {
    local groups
    groups=$(aggressive_user_process_groups)
    if [ -z "$groups" ]; then
        echo -e "${GREEN}No Codex/node-wrapper/ranger process groups detected.${NC}"
        return 0
    fi

    echo -e "${BLUE}━━━ Aggressive User Process Groups ━━━${NC}"
    printf "  ${CYAN}%-8s %-5s %-8s %-8s %-14s %-s${NC}\n" "PGID" "PROCS" "RSS" "UPTIME" "KIND" "PIDS"
    while IFS='|' read -r pgid count rss etime kinds pids cmd; do
        printf "  ${YELLOW}%-8s %-5s %-8s %-8s %-14s${NC} %-s\n" \
            "$pgid" "$count" "$(mcp_format_rss "$rss")" "$(mcp_format_elapsed "$etime")" "$kinds" "$pids"
    done <<< "$groups"
}

stop_process_group_term_then_optional_kill() {
    local pgid="$1"
    local label="$2"

    if ! [[ "$pgid" =~ ^[0-9]+$ ]]; then
        echo -e "${RED}Invalid process group:${NC} $pgid"
        return 1
    fi

    echo -e "${YELLOW}Stopping:${NC} $label"
    if [ "${SHIPGLOWS_AGGRESSIVE_CLEANUP_DRY_RUN:-0}" = "1" ]; then
        echo "kill -TERM -$pgid"
        return 0
    fi

    kill -TERM "-$pgid" 2>/dev/null || true
    sleep 1
    if ps -o pid= -g "$pgid" 2>/dev/null | grep -q '[0-9]'; then
        if ui_confirm "Process group $pgid is still running. Force kill it?"; then
            kill -KILL "-$pgid" 2>/dev/null || true
        fi
    fi
}

aggressive_cleanup_menu() {
    local groups mcp_groups pm2_pid caddy_running target_count=0
    groups=$(aggressive_user_process_groups)
    mcp_groups=$(mcp_process_groups)
    pm2_pid=$(pm2_daemon_pid)

    ui_screen_header "Aggressive Cleanup" danger
    echo -e "${YELLOW}Targets:${NC} Codex conversations, Codex node wrappers, ranger, MCP servers, empty PM2 daemon, and Caddy when no PM2 app is online."
    echo -e "${YELLOW}Protected:${NC} ssh, tmux server, shell sessions, systemd, root services except Caddy."
    echo ""

    if [ -n "$groups" ]; then
        show_aggressive_user_process_groups
        target_count=$((target_count + $(printf '%s\n' "$groups" | sed '/^[[:space:]]*$/d' | wc -l)))
    else
        echo -e "${GREEN}No Codex/node-wrapper/ranger process groups detected.${NC}"
    fi

    if [ -n "$mcp_groups" ]; then
        echo ""
        show_mcp_process_groups
        target_count=$((target_count + $(printf '%s\n' "$mcp_groups" | sed '/^[[:space:]]*$/d' | wc -l)))
    fi

    if [ -n "$pm2_pid" ] && ! pm2_has_running_apps; then
        echo -e "${YELLOW}Empty PM2 daemon:${NC} PID $pm2_pid"
        target_count=$((target_count + 1))
    fi

    if user_caddy_is_running && ! pm2_has_running_apps; then
        echo -e "${YELLOW}User Caddy:${NC} PID $(user_caddy_pid)"
        target_count=$((target_count + 1))
    fi

    if caddy_service_active && ! pm2_has_running_apps; then
        echo -e "${YELLOW}Legacy system Caddy:${NC} active, no PM2 apps online"
        target_count=$((target_count + 1))
    fi

    if [ "$target_count" -eq 0 ]; then
        echo -e "${GREEN}No aggressive cleanup targets found.${NC}"
        return 0
    fi

    echo ""
    if ! ui_confirm "Aggressively stop $target_count target(s) now? This can close Codex conversations."; then
        echo -e "${BLUE}Cancelled - no process stopped.${NC}"
        return 0
    fi

    if [ -n "$groups" ]; then
        while IFS='|' read -r pgid count rss etime kinds pids cmd; do
            [ -n "$pgid" ] || continue
            stop_process_group_term_then_optional_kill "$pgid" "PGID $pgid · $kinds · $(mcp_format_rss "$rss") · $(mcp_format_elapsed "$etime")"
        done <<< "$groups"
    fi

    if [ -n "$mcp_groups" ]; then
        while IFS='|' read -r pgid count rss etime providers ancestors pids tty cmd; do
            [ -n "$pgid" ] || continue
            stop_process_group_term_then_optional_kill "$pgid" "MCP PGID $pgid · $providers · $(mcp_format_rss "$rss") · $(mcp_format_elapsed "$etime")"
        done <<< "$mcp_groups"
    fi

    if [ -n "$pm2_pid" ] && ! pm2_has_running_apps; then
        if [ "${SHIPGLOWS_AGGRESSIVE_CLEANUP_DRY_RUN:-0}" = "1" ]; then
            echo "pm2 kill"
        else
            pm2 kill >/dev/null 2>&1 || true
            invalidate_after_pm2_mutation
            echo -e "${GREEN}Stopped empty PM2 daemon.${NC}"
        fi
    fi

    if ! pm2_has_running_apps; then
        stop_user_caddy || true
        stop_caddy_if_no_pm2_apps || true
    fi
}

# mem_alerts - Generate alerts for concerning memory situations
# Output: one alert per line (severity|message)
mem_alerts() {
    local alerts=()

    # Combine available RAM with active swap/PSI pressure.
    local memory_level
    memory_level=$(mem_system_pressure_level)
    if [ "$memory_level" = "warning" ] || [ "$memory_level" = "critical" ]; then
        local avail swap_pct psi_some psi_full
        avail=$(mem_available_human)
        local total
        total=$(mem_total_human)
        swap_pct=$(mem_swap_used_pct)
        psi_some=$(mem_psi_avg10 some)
        psi_full=$(mem_psi_avg10 full)
        alerts+=("${memory_level}|Memory pressure ${memory_level}: ${avail} available of ${total}; swap ${swap_pct}%; PSI some/full ${psi_some}/${psi_full}")
    fi

    local swap_total_kb
    swap_total_kb=$(mem_swap_total_kb)
    if [[ "$swap_total_kb" =~ ^[0-9]+$ ]] && [ "$swap_total_kb" -eq 0 ]; then
        alerts+=("warning|Swap is not configured; memory spikes have no swap buffer")
    fi

    local orphaned_groups
    orphaned_groups=$(orphaned_dev_tool_groups)
    if [ -n "$orphaned_groups" ]; then
        local orphaned_count
        orphaned_count=$(printf '%s\n' "$orphaned_groups" | wc -l)
        alerts+=("warning|${orphaned_count} verified orphaned developer tool group(s); use Emergency rescue")
    fi

    # Check for long-running heavy processes
    local long_running
    long_running=$(mem_long_running_processes)
    if [ -n "$long_running" ]; then
        local count
        count=$(echo "$long_running" | wc -l)
        alerts+=("warning|${count} process(es) running ${SHIPGLOWS_PROCESS_LONG_RUNNING_HOURS:-24}h+ with >100MB RAM")
    fi

    local mcp_groups
    mcp_groups=$(mcp_process_groups)
    if [ -n "$mcp_groups" ]; then
        local mcp_count
        mcp_count=$(printf '%s\n' "$mcp_groups" | wc -l)
        alerts+=("info|${mcp_count} local MCP process group(s) detected; use Health Check -> MCP process cleanup if they are no longer needed")
    fi

    # Check if any single process uses > 25% of total RAM
    local total_kb
    total_kb=$(mem_total_kb)
    if [ -n "$total_kb" ] && [ "$total_kb" -gt 0 ]; then
        local threshold_kb=$(( total_kb / 4 ))
        ps axo pid,rss,comm --sort=-rss --no-headers 2>/dev/null | head -5 | while read -r pid rss comm; do
            if [ "$rss" -ge "$threshold_kb" ]; then
                local rss_mb=$(( rss / 1024 ))
                echo "warning|Process '${comm}' (PID ${pid}) using ${rss_mb}MB — over 25% of total RAM"
            fi
        done
    fi

    # Print collected alerts
    for alert in "${alerts[@]}"; do
        echo "$alert"
    done
}

# system_monitor_menu - Interactive system resource monitor
system_monitor_menu() {
    echo -e "${GREEN}🖥️  System Monitor${NC}"
    echo ""

    # --- RAM Overview ---
    local avail total used_kb avail_kb total_kb used_pct
    avail=$(mem_available_human)
    total=$(mem_total_human)
    avail_kb=$(mem_available_kb)
    total_kb=$(mem_total_kb)
    if [ -n "$avail_kb" ] && [ -n "$total_kb" ] && [ "$total_kb" -gt 0 ]; then
        used_kb=$((total_kb - avail_kb))
        used_pct=$((used_kb * 100 / total_kb))
    else
        used_pct="?"
    fi

    echo -e "${BLUE}━━━ Memory Overview ━━━${NC}"
    echo -e "  Available: ${GREEN}${avail}${NC}  /  Total: ${CYAN}${total}${NC}  (${YELLOW}${used_pct}%${NC} used)"

    # Visual bar
    print_usage_bar "$used_pct"
    echo ""

    # --- Disk Overview ---
    local disk_free disk_total disk_used disk_pct disk_level disk_fs
    disk_free=$(disk_free_human)
    disk_total=$(disk_total_human)
    disk_used=$(disk_used_human)
    disk_pct=$(disk_used_pct)
    disk_level=$(disk_pressure_level "" "$disk_pct")
    disk_fs=$(disk_filesystem)

    echo -e "${BLUE}━━━ Disk Overview ━━━${NC}"
    if [ -n "$disk_free" ] && [ -n "$disk_total" ]; then
        echo -e "  Available: ${GREEN}${disk_free}${NC}  /  Total: ${CYAN}${disk_total}${NC}  (${YELLOW}${disk_pct:-?}%${NC} used)"
        if [ -n "$disk_used" ]; then
            echo -e "  Used: ${YELLOW}${disk_used}${NC}  /  Filesystem: ${CYAN}${disk_fs:-/}${NC} mounted on ${CYAN}/${NC}"
        fi
        print_usage_bar "$disk_pct" 30 "${SHIPGLOWS_DISK_HIGH_PCT:-90}" "${SHIPGLOWS_DISK_WARN_PCT:-85}"
        if [ "$disk_level" = "ok" ]; then
            echo -e "  Status: ${GREEN}OK${NC}"
        else
            print_disk_pressure_warning "$disk_level" "$disk_free" "$disk_pct"
        fi
    else
        echo -e "  ${YELLOW}Disk metrics unavailable${NC}"
    fi
    echo ""

    # --- Alerts ---
    local alerts
    alerts=$(mem_alerts)
    if [ -n "$alerts" ]; then
        echo -e "${RED}━━━ Alerts ━━━${NC}"
        while IFS='|' read -r severity msg; do
            case "$severity" in
                critical) echo -e "  ${RED}🔴 $msg${NC}" ;;
                warning)  echo -e "  ${YELLOW}🟠 $msg${NC}" ;;
                info)     echo -e "  ${BLUE}🔵 $msg${NC}" ;;
            esac
        done <<< "$alerts"
        echo ""
    fi

    # --- Long-running processes ---
    local long_procs
    long_procs=$(mem_long_running_processes)
    if [ -n "$long_procs" ]; then
        echo -e "${YELLOW}━━━ Long-Running Processes (${SHIPGLOWS_PROCESS_LONG_RUNNING_HOURS:-24}h+, >100MB) ━━━${NC}"
        printf "  ${CYAN}%-10s %-7s %5s %7s %8s  %-s${NC}\n" "USER" "PID" "%MEM" "RSS" "UPTIME" "COMMAND"
        while IFS='|' read -r user pid pmem rss elapsed comm; do
            printf "  ${YELLOW}%-10s %-7s %5s %7s %8s${NC}  %s\n" "$user" "$pid" "$pmem" "$rss" "$elapsed" "$comm"
        done <<< "$long_procs"
        echo ""
    fi

    # --- Top processes ---
    echo -e "${BLUE}━━━ Top Processes by Memory ━━━${NC}"
    printf "  ${CYAN}%-10s %-7s %5s %7s %8s  %-s${NC}\n" "USER" "PID" "%MEM" "RSS" "UPTIME" "COMMAND"
    local top_procs
    top_procs=$(mem_top_processes)
    if [ -n "$top_procs" ]; then
        while IFS='|' read -r user pid pmem rss elapsed comm; do
            # Highlight long-running or heavy processes
            local line_color=""
            if [[ "$elapsed" == *d* ]]; then
                line_color="${YELLOW}"
            fi
            printf "  ${line_color}%-10s %-7s %5s %7s %8s${NC}  %s\n" "$user" "$pid" "$pmem" "$rss" "$elapsed" "$comm"
        done <<< "$top_procs"
    fi
    echo ""

    # --- MCP groups ---
    local mcp_groups
    mcp_groups=$(mcp_process_groups)
    if [ -n "$mcp_groups" ]; then
        show_mcp_process_groups
        echo ""
    fi

    # --- Swap ---
    local swap_total swap_used
    swap_total=$(mem_swap_total_kb)
    swap_used=$(awk '/^SwapFree:/ {print $2}' /proc/meminfo 2>/dev/null)
    if [ -n "$swap_total" ] && [ "$swap_total" -gt 0 ]; then
        local swap_used_kb=$((swap_total - swap_used))
        echo -e "${BLUE}━━━ Swap ━━━${NC}"
        echo -e "  Used: $(( swap_used_kb / 1024 ))M  /  Total: $(( swap_total / 1024 ))M"
    else
        echo -e "${BLUE}Swap:${NC} none configured"
    fi
}

