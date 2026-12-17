project_has_doppler_manifest() {
    local project_dir=$1

    [ -f "$project_dir/doppler.yaml" ] || [ -f "$project_dir/.doppler.yaml" ]
}

project_has_doppler_scope() {
    local project_dir=$1
    local doppler_state_file="$HOME/.doppler/.doppler.yaml"

    [ -f "$doppler_state_file" ] || return 1
    grep -Fq "    $project_dir:" "$doppler_state_file"
}

should_enable_doppler() {
    local project_dir=$1
    local mode="${SHIPGLOWS_DOPPLER_MODE:-auto}"

    if ! command -v doppler >/dev/null 2>&1; then
        return 1
    fi

    case "$mode" in
        always)
            return 0
            ;;
        never)
            return 1
            ;;
        auto|*)
            if project_has_doppler_manifest "$project_dir" || project_has_doppler_scope "$project_dir"; then
                return 0
            fi
            return 1
            ;;
    esac
}

# ============================================================================
# ENVIRONMENT LIFECYCLE OPERATIONS
# ============================================================================

# -----------------------------------------------------------------------------
# project_runtime_settings_load - Read the supported project-local runtime settings
#
# The file is deliberately parsed as data, never sourced as shell code. This
# keeps project metadata/configuration separate from executable startup logic.
# Its schema is deliberately closed: comments, blank lines, and the explicit
# settings below are accepted; all other lines fail loudly rather than letting
# a typo silently fall back to a potentially unsafe default.
# -----------------------------------------------------------------------------
project_runtime_settings_load() {
    local project_dir=$1
    local port_target=$2
    local auto_repair_target=$3
    local settings_file="$project_dir/.shipglows.env"
    local setting_port=""
    local setting_auto_repair="true"
    local line value

    if [ -f "$settings_file" ]; then
        while IFS= read -r line || [ -n "$line" ]; do
            line="${line%$'\r'}"
            case "$line" in
                ""|\#*) continue ;;
                SHIPGLOWS_ENV_PORT=*)
                    setting_port="${line#SHIPGLOWS_ENV_PORT=}"
                    ;;
                SHIPGLOWS_AUTO_REPAIR=*)
                    value="${line#SHIPGLOWS_AUTO_REPAIR=}"
                    case "$value" in
                        true|false) setting_auto_repair="$value" ;;
                        *)
                            error "Valeur invalide dans $settings_file : SHIPGLOWS_AUTO_REPAIR doit être true ou false"
                            return 1
                            ;;
                    esac
                    ;;
                *)
                    error "Ligne non prise en charge dans $settings_file : $line"
                    error "Clés autorisées : SHIPGLOWS_ENV_PORT et SHIPGLOWS_AUTO_REPAIR"
                    return 1
                    ;;
            esac
        done < "$settings_file"
    fi

    printf -v "$port_target" '%s' "$setting_port"
    printf -v "$auto_repair_target" '%s' "$setting_auto_repair"
}

# -----------------------------------------------------------------------------
# parse_ecosystem_config_static - Safely extract PORT and Doppler usage from
# ecosystem.config.cjs without executing JavaScript via require()/eval().
# Output: "<port>|<true|false>"
# -----------------------------------------------------------------------------
parse_ecosystem_config_static() {
    local pm2_config="$1"
    if [ ! -f "$pm2_config" ] || ! command -v node >/dev/null 2>&1; then
        printf '|false\n'
        return 0
    fi

    node -e '
const fs = require("fs");
const filePath = process.argv[1];
const fail = () => { process.stdout.write("|false\n"); process.exit(0); };
try {
  const st = fs.statSync(filePath);
  if (!st.isFile() || st.size > 262144) fail();
  let src = fs.readFileSync(filePath, "utf8");
  if (src.charCodeAt(0) === 0xFEFF) src = src.slice(1);
  let i = 0;
  const n = src.length;
  const skipWsComments = () => {
    while (i < n) {
      const ch = src[i];
      if (ch === " " || ch === "\t" || ch === "\r" || ch === "\n") {
        i++;
      } else if (ch === "/" && src[i + 1] === "/") {
        i += 2;
        while (i < n && src[i] !== "\n") i++;
      } else if (ch === "/" && src[i + 1] === "*") {
        const end = src.indexOf("*/", i + 2);
        if (end === -1) throw new Error("unterminated comment");
        i = end + 2;
      } else {
        break;
      }
    }
  };
  const readString = (quote) => {
    i++;
    let out = "";
    while (i < n) {
      const ch = src[i++];
      if (ch === quote) return out;
      if (ch === "\n" || ch === "\r") throw new Error("raw newline in string");
      if (ch === "\\") {
        if (i >= n) throw new Error("eof in escape");
        const esc = src[i++];
        if (esc === "n") out += "\n";
        else if (esc === "r") out += "\r";
        else if (esc === "t") out += "\t";
        else if (esc === "b") out += "\b";
        else if (esc === "f") out += "\f";
        else if (esc === "v") out += "\v";
        else if (esc === "0") out += "\0";
        else if (esc === "\r") { if (src[i] === "\n") i++; }
        else if (esc === "\n") {}
        else if (esc === "x") {
          const hex = src.slice(i, i + 2);
          if (!/^[0-9a-fA-F]{2}$/.test(hex)) throw new Error("bad hex");
          out += String.fromCharCode(parseInt(hex, 16));
          i += 2;
        } else if (esc === "u") {
          if (src[i] === "{") {
            const close = src.indexOf("}", i + 1);
            if (close === -1) throw new Error("bad unicode");
            const hex = src.slice(i + 1, close);
            if (!/^[0-9a-fA-F]{1,6}$/.test(hex)) throw new Error("bad unicode");
            out += String.fromCodePoint(parseInt(hex, 16));
            i = close + 1;
          } else {
            const hex = src.slice(i, i + 4);
            if (!/^[0-9a-fA-F]{4}$/.test(hex)) throw new Error("bad unicode");
            out += String.fromCharCode(parseInt(hex, 16));
            i += 4;
          }
        } else {
          out += esc;
        }
      } else {
        out += ch;
      }
    }
    throw new Error("unterminated string");
  };
  const readIdent = () => {
    const start = i;
    if (!/[A-Za-z_$]/.test(src[i] || "")) return null;
    i++;
    while (i < n && /[A-Za-z0-9_$]/.test(src[i])) i++;
    return src.slice(start, i);
  };
  const parseValue = () => {
    skipWsComments();
    if (i >= n) throw new Error("eof");
    const ch = src[i];
    if (ch === "{") return parseObject();
    if (ch === "[") return parseArray();
    if (ch === "\"" || ch === "\x27") return readString(ch);
    if (ch === "-" || (ch >= "0" && ch <= "9")) {
      const m = /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/.exec(src.slice(i));
      if (!m) throw new Error("bad number");
      i += m[0].length;
      return Number(m[0]);
    }
    const id = readIdent();
    if (id === "true") return true;
    if (id === "false") return false;
    if (id === "null") return null;
    throw new Error("unexpected token");
  };
  const parseArray = () => {
    i++;
    const arr = [];
    while (true) {
      skipWsComments();
      if (src[i] === "]") { i++; return arr; }
      arr.push(parseValue());
      skipWsComments();
      if (src[i] === ",") { i++; continue; }
      if (src[i] === "]") { i++; return arr; }
      throw new Error("expected , or ]");
    }
  };
  const parseObject = () => {
    i++;
    const obj = Object.create(null);
    while (true) {
      skipWsComments();
      if (src[i] === "}") { i++; return obj; }
      let key;
      if (src[i] === "\"" || src[i] === "\x27") key = readString(src[i]);
      else {
        key = readIdent();
        if (key === null) throw new Error("expected key");
      }
      skipWsComments();
      if (src[i] !== ":") throw new Error("expected :");
      i++;
      const val = parseValue();
      if (key !== "__proto__") obj[key] = val;
      skipWsComments();
      if (src[i] === ",") { i++; continue; }
      if (src[i] === "}") { i++; return obj; }
      throw new Error("expected , or }");
    }
  };

  skipWsComments();
  if (src.startsWith("module", i)) {
    const saved = i;
    if (readIdent() === "module") {
      skipWsComments();
      if (src[i] !== ".") throw new Error("expected .");
      i++;
      skipWsComments();
      if (readIdent() !== "exports") throw new Error("expected exports");
      skipWsComments();
      if (src[i] !== "=") throw new Error("expected =");
      i++;
    } else {
      i = saved;
    }
  }
  const cfg = parseValue();
  skipWsComments();
  if (src[i] === ";") { i++; skipWsComments(); }
  if (i !== n) throw new Error("trailing tokens");

  const app = cfg && Array.isArray(cfg.apps) ? cfg.apps[0] : null;
  if (!app || typeof app !== "object") fail();
  let port = "";
  const rawPort = app.env && typeof app.env === "object" ? app.env.PORT : undefined;
  if (rawPort !== undefined && rawPort !== null) {
    const pStr = String(rawPort);
    if (/^[1-9][0-9]{0,4}$/.test(pStr)) {
      const pNum = Number(pStr);
      if (pNum >= 1 && pNum <= 65535) port = pStr;
    }
  }
  const hasDoppler = Array.isArray(app.args)
    && app.args.filter((a) => typeof a === "string").join(" ").includes("doppler run");
  process.stdout.write(`${port}|${hasDoppler ? "true" : "false"}\n`);
} catch (e) {
  fail();
}
' -- "$pm2_config" 2>/dev/null
}

# -----------------------------------------------------------------------------
# write_ecosystem_config - Generate ecosystem.config.cjs via JSON serialization
# -----------------------------------------------------------------------------
write_ecosystem_config() {
    local pm2_config="$1"
    local env_name="$2"
    local project_dir="$3"
    local pm2_launch_cmd="$4"
    local is_expo="$5"
    local port="$6"
    local is_astro_project="$7"

    if command -v node >/dev/null 2>&1; then
        printf '%s\0' "$env_name" "$project_dir" "$pm2_launch_cmd" "$is_expo" "$port" "$is_astro_project" | node -e '
const fs = require("fs");
const outPath = process.argv[1];
const fields = fs.readFileSync(0, "utf8").split("\0");
if (fields.length < 6) process.exit(1);
const [name, cwd, launchCmd, isExpo, portRaw, isAstro] = fields;
const app = {
  name,
  cwd,
  script: "bash",
  args: ["-lc", launchCmd],
};
if (isExpo === "true") {
  app.autorestart = false;
  app.watch = false;
} else {
  const port = Number(portRaw);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    process.exit(1);
  }
  app.env = { PORT: port };
  if (isAstro === "true") {
    app.env.ASTRO_DEV_BACKGROUND = "0";
  }
  app.autorestart = true;
  app.max_restarts = 3;
  app.min_uptime = "10s";
  app.restart_delay = 2000;
  app.watch = false;
}
const content =
  "module.exports = " +
  JSON.stringify({ apps: [app] }, null, 2)
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029") +
  ";\n";
const tmpPath = `${outPath}.tmp.${process.pid}`;
try {
  fs.writeFileSync(tmpPath, content, "utf8");
  fs.renameSync(tmpPath, outPath);
} catch (err) {
  try { fs.unlinkSync(tmpPath); } catch (_) {}
  process.exit(1);
}
' -- "$pm2_config"
    elif command -v python3 >/dev/null 2>&1; then
        printf '%s\0' "$env_name" "$project_dir" "$pm2_launch_cmd" "$is_expo" "$port" "$is_astro_project" | python3 -c '
import json, os, sys
out_path = sys.argv[1]
fields = sys.stdin.read().split("\0")
if len(fields) < 6:
    sys.exit(1)
name, cwd, launch_cmd, is_expo, port_raw, is_astro = fields[:6]
app = {"name": name, "cwd": cwd, "script": "bash", "args": ["-lc", launch_cmd]}
if is_expo == "true":
    app["autorestart"] = False
    app["watch"] = False
else:
    port = int(port_raw)
    if port < 1 or port > 65535:
        sys.exit(1)
    env = {"PORT": port}
    if is_astro == "true":
        env["ASTRO_DEV_BACKGROUND"] = "0"
    app["env"] = env
    app["autorestart"] = True
    app["max_restarts"] = 3
    app["min_uptime"] = "10s"
    app["restart_delay"] = 2000
    app["watch"] = False
content = "module.exports = " + json.dumps({"apps": [app]}, indent=2) + ";\n"
tmp_path = f"{out_path}.tmp.{os.getpid()}"
try:
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(content)
    os.replace(tmp_path, out_path)
except Exception:
    try:
        os.unlink(tmp_path)
    except OSError:
        pass
    sys.exit(1)
' "$pm2_config"
    else
        return 1
    fi
}

# -----------------------------------------------------------------------------
# pm2_app_restart_count - Query restart_time for a PM2 app without interpolation
# -----------------------------------------------------------------------------
pm2_app_restart_count() {
    local target_name="${1:-}"
    [ -n "$target_name" ] || return 0
    command -v python3 >/dev/null 2>&1 || return 0
    pm2 jlist 2>/dev/null | python3 -c '
import json, sys
target = sys.argv[1]
try:
    apps = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if not isinstance(apps, list):
    sys.exit(0)
for app in apps:
    if isinstance(app, dict) and app.get("name") == target:
        print(app.get("pm2_env", {}).get("restart_time", 0))
' "$target_name" 2>/dev/null
}

# -----------------------------------------------------------------------------
# _mcp_settings_merge_entry - Merge one MCP entry into .claude/settings.json
# -----------------------------------------------------------------------------
_mcp_settings_merge_entry() {
    local settings_file="$1"
    local server_name="$2"
    local disable_server="$3"
    local mode="$4"
    shift 4
    local tmp_file
    tmp_file=$(mktemp) || return 1
    if python3 -c '
import json, sys
settings_path, server_name, disable_server, mode = sys.argv[1:5]
rest = sys.argv[5:]
with open(settings_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)
if mode == "command":
    entry = {"command": rest[0], "args": rest[1:]}
elif mode == "url":
    entry = {"url": rest[0]}
else:
    sys.exit(1)
cfg.setdefault("mcpServers", {})[server_name] = entry
if disable_server == "1":
    disabled = cfg.setdefault("disabledMcpServers", [])
    if server_name not in disabled:
        disabled.append(server_name)
print(json.dumps(cfg, indent=2))
' "$settings_file" "$server_name" "$disable_server" "$mode" "$@" > "$tmp_file"; then
        mv "$tmp_file" "$settings_file"
    else
        rm -f "$tmp_file"
        return 1
    fi
}

# -----------------------------------------------------------------------------
# env_start - Start a development environment with PM2 + Flox
#
# Description:
#   Starts a project environment using PM2 for process management and
#   Flox for dependency isolation. Automatically:
#   - Validates identifier
#   - Initializes Flox environment if needed
#   - Detects dev command for project
#   - Allocates/reuses port
#   - Creates PM2 ecosystem config
#   - Injects web inspector
#   - Starts PM2 process
#
# Arguments:
#   $1 - Environment identifier (name or absolute path)
#
# Returns:
#   0 - Environment started successfully
#   1 - Error occurred
#
# Side Effects:
#   - Creates ecosystem.config.cjs in project directory
#   - Invalidates PM2 cache
#   - Kills existing PM2 process if running
#   - May modify vite.config.js or astro.config.mjs for port config
#
# Example:
#   env_start "myapp"
#   env_start "/root/custom/path"
# -----------------------------------------------------------------------------
env_start() {
    local identifier=$1 # Can be env_name or custom_path
    local environment_root=""
    local project_dir=""
    local env_name=""
    local pm2_config=""

    # Validate identifier
    if [ -z "$identifier" ]; then
        error "Environment identifier is required"
        return 1
    fi

    # If it looks like a path, validate it
    if [[ "$identifier" == /* ]]; then
        if ! validate_project_path "$identifier"; then
            return 1
        fi
    else
        if ! validate_env_name "$identifier"; then
            return 1
        fi
    fi

    resolve_project_paths_into environment_root project_dir "$identifier" || {
        environment_root=""
        project_dir=""
    }
    if [ -z "$environment_root" ] || [ -z "$project_dir" ]; then
        error "Projet introuvable pour l'identifiant: $identifier"
        return 1
    fi
    
    env_name=$(derive_pm2_app_name "$project_dir")
    pm2_config="$project_dir/ecosystem.config.cjs"

    local project_port="" project_auto_repair="true" runtime_settings_root="$project_dir"
    if [ "$environment_root" != "$project_dir" ] && [ ! -f "$project_dir/.shipglows.env" ] && [ -f "$environment_root/.shipglows.env" ]; then
        runtime_settings_root="$environment_root"
    fi
    project_runtime_settings_load "$runtime_settings_root" project_port project_auto_repair || return 1

    local project_type
    project_type=$(detect_project_type "$project_dir")
    local project_lang="${project_type%%:*}"

    # A catalogued surface may not have runtime state yet. Initialize Flox only
    # when that exact surface is explicitly started; never mutate its repo root
    # merely because the repository was cloned.
    if [ ! -d "$environment_root/.flox" ]; then
        echo -e "${YELLOW}⚠️  Pas d'environnement Flox détecté${NC}"
        ensure_launch_flox_environment_into environment_root "$environment_root" "$project_dir" "$env_name" || return 1
        registry_update "$env_name" "stopped" "" "$environment_root" "$project_dir" || \
            warning "Environnement Flox créé, mais le registre n'a pas pu être rafraîchi immédiatement"
    elif [ "$project_lang" = "dart" ] || [ "$project_lang" = "flutter" ]; then
        init_flox_env "$environment_root" "$env_name" || return 1
    fi

    # Auto-install node_modules if missing (prevents "binary not found" restarts)
    if [ "$project_lang" = "nodejs" ] && [ -f "$project_dir/package.json" ]; then
        if [ ! -d "$project_dir/node_modules" ] || [ -z "$(ls -A "$project_dir/node_modules" 2>/dev/null)" ]; then
            echo -e "${YELLOW}⚠️  node_modules manquant, installation des dépendances...${NC}"
            local pm_file=""
            local pm_choice_status=0
            pm_file=$(detect_node_package_manager "$project_dir")
            if [ "$pm_file" = "npm" ]; then
                pm_file=$(prompt_node_package_manager_choice "$project_dir" "$pm_file")
                pm_choice_status=$?
                if [ $pm_choice_status -eq 20 ]; then
                    info "Migration pnpm déléguée à Codex pour $env_name"
                    return 20
                fi
                [ $pm_choice_status -ne 0 ] && return 1
            fi
            case "$pm_file" in
                pnpm) (cd "$project_dir" && flox activate --dir "$environment_root" -- pnpm install) 2>&1 | grep -v "Progress:" || true ;;
                yarn) (cd "$project_dir" && flox activate --dir "$environment_root" -- yarn install) 2>&1 | grep -v "Progress:" || true ;;
                *)
                    local npm_output
                    npm_output=$(cd "$project_dir" && flox activate --dir "$environment_root" -- npm install 2>&1)
                    if echo "$npm_output" | grep -q "ERESOLVE"; then
                        echo -e "${YELLOW}⚠️  Conflit de peer deps, retry avec --legacy-peer-deps...${NC}"
                        (cd "$project_dir" && flox activate --dir "$environment_root" -- npm install --legacy-peer-deps) 2>&1 | grep -v "npm WARN" || true
                    else
                        echo "$npm_output" | grep -v "npm WARN" || true
                    fi
                    ;;
            esac
            echo -e "${GREEN}✅ Dépendances installées${NC}"
        fi
    fi

    # Auto-create Python venv if missing (prevents "python3 not found" restarts)
    if [ "$project_lang" = "python" ] && { [ -f "$project_dir/requirements.txt" ] || [ -f "$project_dir/requirements.lock" ]; }; then
        if [ ! -f "$project_dir/venv/bin/python3" ]; then
            echo -e "${YELLOW}⚠️  venv Python manquant, création...${NC}"
            if flox activate --dir "$environment_root" -- python3 -m venv "$project_dir/venv" 2>/dev/null; then
                local req_file=""
                [ -f "$project_dir/requirements-dev.lock" ] && req_file="requirements-dev.lock" \
                || [ -f "$project_dir/requirements.lock" ] && req_file="requirements.lock" \
                || [ -f "$project_dir/requirements-dev.txt" ] && req_file="requirements-dev.txt" \
                || [ -f "$project_dir/requirements.txt" ] && req_file="requirements.txt"
                if [ -n "$req_file" ]; then
                    flox activate --dir "$environment_root" -- bash -lc 'cd -- "$1" && source venv/bin/activate && pip install -r "$2" 2>&1 | tail -3' _ "$project_dir" "$req_file" 2>/dev/null || true
                fi
                echo -e "${GREEN}✅ Venv Python créé et dépendances installées${NC}"
            else
                echo -e "${RED}❌ Échec création venv Python${NC}"
            fi
        fi
    fi

    # Detect dev command
    local dev_cmd=$(detect_dev_command "$project_dir")

    if [ -z "$dev_cmd" ] || [ "$dev_cmd" = "echo 'No dev command detected'" ]; then
        warning "Aucune commande de dev détectée pour $env_name"
        return 1
    fi

    # Astro 7 automatically detaches `astro dev` when it detects an AI agent.
    # PM2 is already the process supervisor here, so keep Astro in the
    # foreground or PM2 will supervise a short-lived launcher and report a
    # false crash loop. Astro documents ASTRO_DEV_BACKGROUND=0 as the opt-out.
    local is_astro_project=false
    if [ -f "$project_dir/astro.config.mjs" ] || [ -f "$project_dir/astro.config.ts" ] || \
       grep -q '"astro"' "$project_dir/package.json" 2>/dev/null; then
        is_astro_project=true
    fi

    # Governance check: warn about non-conformant architecture (lock file in parent but not in project dir)
    local governance_nonconformant=false
    if [ -f "package.json" ] && [ -d "$project_dir" ]; then
        if [ ! -f "$project_dir/pnpm-lock.yaml" ] && [ -f "$project_dir/../pnpm-lock.yaml" ]; then
            governance_nonconformant=true
            echo -e "${YELLOW}⚠️  ARCHITECTURE NON-CONFORMANTE${NC}"
            echo -e "   lock pnpm trouvé au niveau parent mais absent du répertoire du projet."
            echo -e "   ${CYAN}Cette configuration peut causer des problèmes de compatibilité PM2.${NC}"
        elif [ ! -f "$project_dir/yarn.lock" ] && [ -f "$project_dir/../yarn.lock" ]; then
            governance_nonconformant=true
            echo -e "${YELLOW}⚠️  ARCHITECTURE NON-CONFORMANTE${NC}"
            echo -e "   lock yarn trouvé au niveau parent mais absent du répertoire du projet."
            echo -e "   ${CYAN}Cette configuration peut causer des problèmes de compatibilité PM2.${NC}"
        fi

        if [ "$governance_nonconformant" = "true" ]; then
            echo -e "   Exécutez: ${GREEN}sg fix-architecture $env_name${NC} pour migrer vers une structure conforme."
            local docs_choice
            docs_choice=$(printf '%s\n' \
                "Continuer sans corriger" \
                "Ouvrir Codex pour corriger la conformité docs / governance" \
                "Annuler le démarrage" \
                | ui_choose "Architecture non-conformante détectée pour $env_name. Que veux-tu faire ?") || return 1

            case "$docs_choice" in
                "Continuer sans corriger")
                    echo -e "${YELLOW}Démarrage poursuivi avec l'architecture actuelle.${NC}"
                    ;;
                "Ouvrir Codex pour corriger la conformité docs / governance")
                    launch_codex_docs_compliance "$project_dir" || return 1
                    return 20
                    ;;
                *)
                    return 1
                    ;;
            esac
        fi
    fi

    # Expo/React Native projects use a tunnel — no fixed port needed
    local is_expo=false
    if [[ "$dev_cmd" == *"expo start"* ]]; then
        is_expo=true
    fi

    # Migrate an exact legacy PM2 process whose identity came from the Flox
    # root. It must be removed before port reuse is evaluated, otherwise the
    # same environment could be relaunched as a duplicate on another port.
    local existing_pm2_name=""
    resolve_environment_pm2_name_into existing_pm2_name "$environment_root" "$project_dir" || existing_pm2_name="$env_name"
    if [ "$existing_pm2_name" != "$env_name" ]; then
        warning "Migration PM2: $existing_pm2_name -> $env_name"
        pm2 delete "$existing_pm2_name" >/dev/null 2>&1 || {
            error "Impossible de remplacer l'ancien processus PM2 $existing_pm2_name"
            return 1
        }
        invalidate_after_pm2_mutation
    fi

    local port=""
    local doppler_prefix=""
    local doppler_enabled=false
    # An explicit process environment wins for one launch; otherwise the
    # project-local settings file is the durable source of truth.
    local requested_port="${SHIPGLOWS_ENV_PORT:-$project_port}"
    if [ -n "$requested_port" ] && ! [[ "$requested_port" =~ ^[1-9][0-9]{0,4}$ ]] || \
       { [ -n "$requested_port" ] && { [ "$requested_port" -lt 1024 ] || [ "$requested_port" -gt 65535 ]; }; }; then
        error "SHIPGLOWS_ENV_PORT doit être un port entre 1024 et 65535"
        return 1
    fi
    # Check for existing port and doppler in ecosystem.config.cjs - static non-executing parse
    if [ -f "$pm2_config" ]; then
        local config_data="" parsed_port="" parsed_has_doppler="false"
        config_data="$(parse_ecosystem_config_static "$pm2_config" 2>/dev/null || true)"
        if [ -n "$config_data" ]; then
            IFS='|' read -r parsed_port parsed_has_doppler <<< "$config_data"
            port="$parsed_port"
            if [ "$parsed_has_doppler" = "true" ]; then
                doppler_prefix="doppler run -- "
                doppler_enabled=true
            fi
        fi
    fi

    if [ "$doppler_enabled" != "true" ] && should_enable_doppler "$project_dir"; then
        doppler_prefix="doppler run -- "
        doppler_enabled=true
    fi

    # Validate Doppler actually works before keeping it enabled
    if [ "$doppler_enabled" = "true" ]; then
        if ! doppler run -- echo "doppler_ok" 2>/dev/null | grep -q "doppler_ok"; then
            echo -e "${YELLOW}⚠️  Doppler configuré mais injoignable (projet/token manquant) — désactivation${NC}"
            doppler_prefix=""
            doppler_enabled=false
        fi
    fi

    # A requested port is an explicit operator contract: it overrides the
    # persisted ecosystem port and must never silently fall back elsewhere.
    if [ "$is_expo" = "false" ] && [ -n "$requested_port" ]; then
        port="$requested_port"
        echo -e "${BLUE}🔌 Port forcé demandé: $port${NC}"
    fi

    # If no persistent port found, find an available one (skip for Expo tunnel projects)
    if [ "$is_expo" = "true" ]; then
        echo -e "${BLUE}📱 Projet Expo — pas de port fixe (tunnel Metro)${NC}"
    elif [ -z "$port" ]; then
        port=$(find_available_port 3000)
        [ -z "$port" ] && return 1
        echo -e "${BLUE}🔌 Nouveau port assigné: $port${NC}"
    else
        # Refresh cache to avoid using stale PM2 state when deciding port reuse
        invalidate_pm2_cache

        # Verify persistent port isn't already taken by another PM2 app
        local other_app="" pm2_snapshot="" pm2_name pm2_status pm2_port pm2_cwd
        pm2_data_load pm2_snapshot || pm2_snapshot=""
        while IFS='|' read -r pm2_name pm2_status pm2_port pm2_cwd; do
            if [ "$pm2_port" = "$port" ] && [ "$pm2_name" != "$env_name" ]; then
                other_app="$pm2_name"
                break
            fi
        done <<< "$pm2_snapshot"

        # Detect if the port is currently used by this same app (normal during start/redeploy)
        local self_status="" self_port=""
        pm2_app_data_load self_status "$env_name" "status" || self_status=""
        pm2_app_data_load self_port "$env_name" "port" || self_port=""
        local self_owns_port="false"
        if [ "$self_status" = "online" ] && [ "$self_port" = "$port" ] && is_port_in_use "$port"; then
            self_owns_port="true"
        fi

        if [ -n "$other_app" ]; then
            if [ -n "$requested_port" ]; then
                error "Port forcé $port déjà utilisé par $other_app"
                return 1
            fi
            warning "Port $port (persistant) déjà utilisé par $other_app, recherche d'un nouveau port..."
            port=$(find_available_port 3000)
            [ -z "$port" ] && return 1
            echo -e "${BLUE}🔌 Nouveau port assigné: $port${NC}"
        elif is_port_in_use "$port" && [ "$self_owns_port" != "true" ]; then
            if [ -n "$requested_port" ]; then
                error "Port forcé $port déjà utilisé par un autre processus"
                return 1
            fi
            warning "Port $port (persistant) déjà utilisé par un autre processus, recherche d'un nouveau port..."
            port=$(find_available_port 3000)
            [ -z "$port" ] && return 1
            echo -e "${BLUE}🔌 Nouveau port assigné: $port${NC}"
        else
            echo -e "${BLUE}🔌 Port persistant réutilisé: $port${NC}"
        fi
    fi
    
    echo -e "${BLUE}🚀 Commande: $dev_cmd${NC}"
    if [ "$doppler_enabled" = "true" ]; then
        echo -e "${BLUE}🔐 Doppler: activé (${SHIPGLOWS_DOPPLER_MODE:-auto})${NC}"
    else
        echo -e "${BLUE}🔐 Doppler: désactivé${NC}"
    fi

    # Keep every non-Expo PM2 process inside its project Flox environment.
    # Python virtualenvs can intentionally rely on shared libraries supplied by
    # Flox, so launching the venv directly makes imports such as uvicorn fail.
    # PORT is exported before Flox activation and, when Doppler is enabled,
    # remains the final value after Doppler injects its environment.
    local final_cmd="${dev_cmd//\$PORT/$port}"
    local runtime_cmd="$final_cmd"
    if [ "$is_expo" = "false" ]; then
        local escaped_final_cmd escaped_environment_root
        escaped_final_cmd=$(escape_single_quotes_for_bash "$final_cmd")
        escaped_environment_root=$(escape_single_quotes_for_bash "$environment_root")
        runtime_cmd="export PORT=$port && flox activate --dir '$escaped_environment_root' -- bash -lc '$escaped_final_cmd'"
    fi
    local escaped_runtime_cmd
    escaped_runtime_cmd=$(escape_single_quotes_for_bash "$runtime_cmd")

    local pm2_launch_cmd=""
    if [ "$is_expo" = "true" ]; then
        pm2_launch_cmd="$escaped_runtime_cmd"
    elif [ -n "$doppler_prefix" ]; then
        pm2_launch_cmd="${doppler_prefix}bash -lc '$escaped_runtime_cmd'"
    else
        # PM2 passes this value directly as bash -lc's command argument, so
        # quoting it a second time would turn the inner command into a
        # literal filename (for example, './venv/bin/python main.py').
        pm2_launch_cmd="$runtime_cmd"
    fi
    # Create persistent ecosystem file via JSON serialization (Expo has no PORT)
    if ! write_ecosystem_config "$pm2_config" "$env_name" "$project_dir" "$pm2_launch_cmd" "$is_expo" "$port" "$is_astro_project" || [ ! -f "$pm2_config" ]; then
        error "Impossible de créer $pm2_config"
        return 1
    fi

    echo -e "${GREEN}✅ ecosystem.config.cjs prêt${NC}"

    # Check existing process for excessive restarts before deleting it
    local old_name="$env_name"
    local old_restarts
    old_restarts=$(pm2_app_restart_count "$old_name")
    if [ -n "$old_restarts" ] && [ "$old_restarts" -gt 10 ]; then
        echo -e "${RED}⚠️  ATTENTION: $env_name avait déjà $old_restarts redémarrages avant ton action. Consulte les logs: pm2 logs $env_name${NC}"
    fi

    # Remove a legacy basename-only PM2 entry only when it belongs to this
    # exact project. This safely reconciles app/site/lab/worker migrations.
    local legacy_env_name
    legacy_env_name=$(basename "$project_dir")
    if [ "$legacy_env_name" != "$env_name" ]; then
        local legacy_cwd=""
        pm2_app_data_load legacy_cwd "$legacy_env_name" "cwd" 2>/dev/null || legacy_cwd=""
        if [ "$legacy_cwd" = "$project_dir" ]; then
            pm2 delete "$legacy_env_name" 2>/dev/null || true
            invalidate_after_pm2_mutation
        fi
    fi

    # Atomic cleanup of existing process (Priority 3 #11: Fix race condition)
    # Use pm2 delete with idempotent operation (no check-then-act)
    pm2 delete "$env_name" 2>/dev/null || true
    invalidate_after_pm2_mutation

    # Kill any lingering processes on the port to avoid zombies (skip for Expo)
    if [ "$is_expo" = "false" ] && command -v fuser >/dev/null 2>&1; then
        fuser -k "$port/tcp" 2>/dev/null || true
    fi

    # Small delay to ensure port is fully released
    sleep 0.5

    local pm2_start_output=""
    if ! pm2_start_output=$(pm2 start "$pm2_config" 2>&1); then
        printf '%s\n' "$pm2_start_output"
        error "Échec du démarrage PM2 pour $env_name"
        return 1
    fi
    pm2 save >/dev/null 2>&1

    # Invalidate cache after PM2 state change
    invalidate_after_pm2_mutation
    invalidate_home_folders_cache

    local started_status=""
    pm2_status_load started_status "$env_name" || true
    if [ "$started_status" != "online" ] && [ "$started_status" != "launching" ]; then
        error "PM2 n'a pas démarré $env_name correctement (statut: ${started_status:-unknown})"
        return 1
    fi

    # Quick post-start check: verify process didn't crash immediately
    local new_restarts
    new_restarts=$(pm2_app_restart_count "$env_name")
    if [ -n "$new_restarts" ] && [ "$new_restarts" -gt 0 ]; then
        echo -e "${RED}⚠️  $env_name a déjà redémarré $new_restarts fois après démarrage. Consulte: pm2 logs $env_name${NC}"
    fi

    if [ "$is_expo" = "true" ]; then
        success "Projet $env_name (Expo) démarré — URL tunnel dans: pm2 logs $env_name"
        log INFO "Started Expo environment: $env_name at $project_dir"
    else
        success "Projet $env_name démarré sur le port $port"
        log INFO "Started environment: $env_name on port $port at $project_dir"
        refresh_user_caddy_from_pm2 || true
    fi

    # Clean up legacy central-tracker symlinks without recreating central data.
    if [ -L "$project_dir/TASKS.md" ]; then
        local project_tasks_target=""
        project_tasks_target=$(readlink "$project_dir/TASKS.md" 2>/dev/null || true)
        case "$project_tasks_target" in
            *"/shipglows_data/projects/"*"/TASKS.md")
                shipglows_init_project "$env_name" "$project_dir"
                ;;
        esac
    fi
    registry_update "$env_name" "online" "$port" "$environment_root" "$project_dir"
}

# -----------------------------------------------------------------------------
# env_stop - Stop a running environment
#
# Description:
#   Stops a PM2-managed environment gracefully.
#
# Arguments:
#   $1 - Environment identifier (name or path)
#
# Returns:
#   0 - Environment stopped or already stopped
#   1 - Error occurred
#
# Side Effects:
#   - Invalidates PM2 cache
#   - Saves PM2 process list
#
# Example:
#   env_stop "myapp"
# -----------------------------------------------------------------------------
env_stop() {
    local identifier=$1

    # Validate identifier
    if [ -z "$identifier" ]; then
        error "Environment identifier is required"
        return 1
    fi

    local environment_root="" project_dir=""
    resolve_project_paths_into environment_root project_dir "$identifier" || {
        environment_root=""
        project_dir=""
    }
    local pm2_app_name=""
    local canonical_pm2_name=""

    if [ -n "$project_dir" ]; then
        canonical_pm2_name=$(derive_pm2_app_name "$project_dir")
        resolve_environment_pm2_name_into pm2_app_name "$environment_root" "$project_dir" || pm2_app_name="$canonical_pm2_name"
    elif pm2_app_exists_by_name "$identifier"; then
        pm2_app_name="$identifier"
        warning "Projet $identifier introuvable sur disque; arrêt de l'entrée PM2 orpheline."
    else
        warning "Projet $identifier introuvable ou chemin invalide."
        return 1
    fi

    local stop_rc=0
    pm2_stop_app_by_name "$pm2_app_name" || stop_rc=$?
    registry_update "${canonical_pm2_name:-$pm2_app_name}" "stopped" ""
    if [ "$stop_rc" -eq 0 ]; then
        sync_caddy_after_pm2_change
    fi
    return "$stop_rc"
}

