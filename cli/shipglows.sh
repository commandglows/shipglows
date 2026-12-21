#!/bin/bash

# ShipGlows - Development Environment Manager
# Manages Flox environments, PM2 processes, and Caddy reverse proxy
#
# Architecture:
#   lib.sh       — shared library (actions, utilities, ui_* wrappers)
#   shipglows_devserver_gum.sh  — pure gum menus (when gum is installed)
#   shipglows_devserver_bash.sh — pure bash menus (fallback)

SCRIPT_SOURCE="${BASH_SOURCE[0]}"
while [ -L "$SCRIPT_SOURCE" ]; do
    SCRIPT_LINK_DIR="$(cd -P "$(dirname "$SCRIPT_SOURCE")" && pwd)"
    SCRIPT_SOURCE="$(readlink "$SCRIPT_SOURCE")"
    case "$SCRIPT_SOURCE" in
        /*) ;;
        *) SCRIPT_SOURCE="$SCRIPT_LINK_DIR/$SCRIPT_SOURCE" ;;
    esac
done
SCRIPT_DIR="$(cd -P "$(dirname "$SCRIPT_SOURCE")" && pwd)"
source "$SCRIPT_DIR/python-runtime.sh"

# Read-only project memory search, independent of server bootstrap.
if [ "${1:-}" = "recall" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_install_hint >&2
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/../tools/memory_search.py" --project-root "$PWD" "$@"
fi

# Self-update is deliberately independent from the legacy DevServer bootstrap.
# `s u` remains the package-update menu action; `shipglows update` owns only
# the ShipGlows runtime and delegates its writes to the canonical bootstrap.
if [ "${1:-}" = "update" ]; then
    shift
    exec bash "$SCRIPT_DIR/shipglows_update.sh" "$@"
fi

# Skill distribution is a lightweight control plane. It must remain usable
# without bootstrapping the DevServer menu or its local prerequisites.
if [ "${1:-}" = "skills" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows skill commands"
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/shipglows_skills.py" "$@"
fi

# The environment control plane is intentionally independent from the legacy
# DevServer prerequisite/menu bootstrap. Its inspect/plan/status paths must not
# create setup markers or require Flox, PM2, Caddy, Gum, or fzf.
if [ "${1:-}" = "env" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows environment commands"
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/environment/shipglows_environment.py" "$@"
fi

# Durable private data is intentionally an explicit capability, never ambient
# agent context. This control plane has no menu/bootstrap side effects.
if [ "${1:-}" = "private-data" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows private-data commands"
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/private_data.py" "$@"
fi

# Resource and document tools are lightweight control planes like private-data:
# they bypass the DevServer menu/bootstrap and pass arguments through unchanged.
if [ "${1:-}" = "resource" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows resource commands"
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/../tools/resource_resolver.py" "$@"
fi

if [ "${1:-}" = "doc" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows doc commands"
        exit 2
    fi
    if [ ! -f "$SCRIPT_DIR/../tools/doc_patch.py" ]; then
        echo "ShipGlows doc control-plane script not found: tools/doc_patch.py is missing from this checkout." >&2
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/../tools/doc_patch.py" "$@"
fi

if [ "${1:-}" = "check-pins" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows check-pins commands"
        exit 2
    fi
    if [ ! -f "$SCRIPT_DIR/../tools/check_pins.py" ]; then
        echo "ShipGlows check-pins script not found: tools/check_pins.py is missing from this checkout." >&2
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/../tools/check_pins.py" "$@"
fi

if [ "${1:-}" = "house-rules" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows house-rules commands"
        exit 2
    fi
    if [ ! -f "$SCRIPT_DIR/../tools/house_rules.py" ]; then
        echo "ShipGlows house-rules script not found: tools/house_rules.py is missing from this checkout." >&2
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/../tools/house_rules.py" "$@"
fi

if [ "${1:-}" = "capabilities" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows capabilities commands"
        exit 2
    fi
    if [ ! -f "$SCRIPT_DIR/../tools/shared_capabilities.py" ]; then
        echo "ShipGlows capabilities script not found: tools/shared_capabilities.py is missing from this checkout." >&2
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/../tools/shared_capabilities.py" "$@"
fi

# Closed application control plane. Input and output are JSON; it bypasses the
# interactive DevServer bootstrap and accepts no shell command fragments.
if [ "${1:-}" = "project" ]; then
    shift
    if ! shipglows_python3_ready; then
        shipglows_python3_diagnose "ShipGlows project commands"
        echo '{"status":"unavailable","code":"pythonUnavailable"}' >&2
        exit 2
    fi
    exec python3 "$SCRIPT_DIR/project_control.py" "$@"
fi

# Publishes shipglows.cli-project-catalog.v1 and prints its path, like
# `s project-catalog` on Windows. Local consumers (the ShipGlows app runner)
# call it instead of listing projects themselves.
if [ "${1:-}" = "project-catalog" ]; then
    if [ "$#" -gt 2 ] || { [ "$#" -eq 2 ] && [ "$2" != "--json" ]; }; then
        echo "Usage: shipglows project-catalog [--json]" >&2
        exit 2
    fi
    source "$SCRIPT_DIR/lib.sh"
    if ! refresh_cli_project_catalog; then
        echo "ShipGlows could not publish the project catalogue." >&2
        exit 1
    fi
    if [ "${2:-}" = "--json" ]; then
        cat "$SHIPGLOWS_CLI_PROJECT_CATALOG_FILE"
    else
        printf '%s\n' "$SHIPGLOWS_CLI_PROJECT_CATALOG_FILE"
    fi
    exit 0
fi

# Readwise is independent from the DevServer and its prerequisites.
if [ "${1:-}" = "readwise" ]; then
    shift
    exec bash "$SCRIPT_DIR/shipglows-readwise.sh" "$@"
fi

# Unified agent CLI contract surfaces (schema, workflow, runner, thin MCP stdio).
# These run directly without DevServer menu or Flox/PM2/Caddy bootstrap.
for _sg_contract_cmd in schema workflow run mcp glows-mcp; do
    if [ "${1:-}" = "$_sg_contract_cmd" ]; then
        shift
        if ! shipglows_python3_ready; then
            shipglows_python3_diagnose "ShipGlows $_sg_contract_cmd commands"
            exit 2
        fi
        case "$_sg_contract_cmd" in
            schema)   exec python3 "$SCRIPT_DIR/contract/shipglows_schema.py" "$@" ;;
            workflow) exec python3 "$SCRIPT_DIR/contract/shipglows_workflow.py" "$@" ;;
            run)      exec python3 "$SCRIPT_DIR/contract/shipglows_run.py" "$@" ;;
            mcp)       exec python3 "$SCRIPT_DIR/contract/mcp_server.py" "$@" ;;
            glows-mcp) exec python3 "$SCRIPT_DIR/contract/mcp_gateway.py" "$@" ;;
        esac
    fi
done
unset _sg_contract_cmd

source "$SCRIPT_DIR/lib.sh"

# Load the right menu frontend
if [ "$HAS_GUM" = true ]; then
    source "$SCRIPT_DIR/shipglows_devserver_gum.sh"
else
    source "$SCRIPT_DIR/shipglows_devserver_bash.sh"
fi

# Main entry point
main() {
    if [ "${1:-}" = "codex" ] || [ "${1:-}" = "co" ]; then
        run_menu_shortcut "$@"
        exit $?
    fi

    local marker="${SHIPGLOWS_SETUP_MARKER:-$HOME/.shipglows_setup_done}"
    local legacy_marker="$HOME/.shipglows_setup_done"

    if [ ! -f "$marker" ] && [ -f "$legacy_marker" ]; then
        mkdir -p "$(dirname "$marker")" 2>/dev/null || true
        cp -p "$legacy_marker" "$marker" 2>/dev/null || touch "$marker"
    fi

    if [ ! -f "$marker" ]; then
        clear
        print_header
        if ! check_prerequisites; then
            ui_pause "Appuie sur une touche pour quitter..."
            exit 1
        fi
        touch "$marker"
        ui_pause
    else
        if ! check_prerequisites "quiet"; then
            clear
            print_header
            check_prerequisites
            ui_pause "Appuie sur une touche pour quitter..."
            exit 1
        fi
    fi

    if [ "$#" -gt 0 ]; then
        local shortcut_status=0
        run_menu_shortcut "$@" || shortcut_status=$?
        exit "$shortcut_status"
    else
        run_menu
    fi
}

main "$@"
