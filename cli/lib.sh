#!/bin/bash
# ============================================================================
# ShipGlows Shared Library
# ============================================================================
#
# Description:
#   Core library containing all reusable functions for ShipGlows CLI.
#   Handles environment management, PM2 operations, port allocation,
#   Flox integration, validation, logging, and caching.
#
# Dependencies:
#   - pm2 (required)
#   - node (required)
#   - flox (optional)
#   - git (optional)
#   - jq (optional, preferred for JSON parsing)
#   - python3 (optional, fallback for JSON parsing)
#
# Author: ShipGlows Team
# Version: 2.0.0
# Date: 2026-01-24
# ============================================================================

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Load configuration. A malformed private-data config must stop the CLI before
# it can operate with an ambiguous persistence destination.
source "$SCRIPT_DIR/config.sh" || {
    printf 'ShipGlows CLI configuration could not be loaded.\n' >&2
    return 1 2>/dev/null || exit 1
}

# Module loader. The body of this library lives in cli/lib/NN-*.sh: contiguous
# slices of the former single file, sourced here in numeric order and in THIS
# shell (never a subprocess), because the PM2/registry/env caches persist
# through parent-shell variables. Sourcing stays lazy: no module runs
# `pm2 jlist`, `registry_sync` or a Flox scan at load. Modules are resolved
# next to this file exactly like config.sh above. Keep the list below in sync
# with the files in cli/lib/ (tests/cli/lib-split-integrity.sh enforces it).
for _sg_lib_module in \
    01-bootstrap \
    02-ui \
    03-disk \
    04-memory-processes \
    05-caddy-catalog-monitor \
    06-updates-menu-status \
    07-selection-secrets-logging-validation \
    08-registry \
    09-pm2-cache-ports \
    10-session \
    11-project-detection-flox \
    12-dev-command-flutter-web \
    13-env-start-stop \
    14-inspector-remove-rename \
    15-health-dashboard \
    16-init-deploy-header \
    17-actions-main \
    18-actions-codex-turso-blacksmith \
    19-publish-menu-help
do
    if [ ! -f "$SCRIPT_DIR/lib/$_sg_lib_module.sh" ]; then
        printf 'ShipGlows CLI library module missing: %s\n' "$SCRIPT_DIR/lib/$_sg_lib_module.sh" >&2
        unset _sg_lib_module
        return 1 2>/dev/null || exit 1
    fi
    source "$SCRIPT_DIR/lib/$_sg_lib_module.sh"
done
unset _sg_lib_module
