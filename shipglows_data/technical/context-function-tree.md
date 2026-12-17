---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.12.0"
project: "shipglows"
created: "2026-04-25"
updated: "2026-12-17"
status: draft
source_skill: 102-sg-start
scope: "context"
owner: "unknown"
confidence: "medium"
risk_level: "low"
security_impact: "none"
docs_impact: "yes"
linked_systems: ["cli/shipglows.sh", "cli/lib.sh", "cli/lib/", "cli/shipglows_devserver_gum.sh", "cli/shipglows_devserver_bash.sh", "cli/config.sh", "cli/install.sh", "cli/windows/ShipGlows.DevServer.psm1", "cli/windows/shipglows-devserver.ps1", "cli/windows/ShipGlows.DevServerCli.ps1", "cli/windows/install-devserver.ps1", "local/local.sh", "local/dev-tunnel.sh"]
depends_on: []
supersedes: []
evidence: ["Function extraction from shipglows.sh, lib.sh, config.sh, install.sh, local/local.sh, local/dev-tunnel.sh", "Blacksmith setup menu helpers added to lib.sh", "Blacksmith OAuth callback tunnel added to local tooling", "Blacksmith SSH Access guide added to the setup menu", "Codex MCP on-demand launcher added to lib.sh", "Grouped root menu and submenu wrappers added to menu frontends", "Root menu shortcuts aligned with visible menu labels", "Disk overview helpers added to the Health Check monitor", "Agent history and cache cleanup helpers added", "PM2 log cleanup/rotation and disk usage detail helpers added", "Turso setup menu helpers added to lib.sh", "Clerk CLI OAuth callback tunnel added to local tooling", "Local tunnel auth flows grouped under one authentication submenu", "Password-to-key promotion helpers and local menu flow added with independent key-only verification", "Lazy atomic environment registry and parent-shell cache APIs added on 2026-07-17", "Linux Flox environment-root and launch-path resolution added on 2026-08-13", "Native Windows shared project catalogue, atomic discovery index, and identity-resolved picker flow added on 2026-08-15", "Linux clone/start separation and uninitialized catalogue discovery added on 2026-08-19", "Native Windows capability snapshot producer mapped on 2026-08-30", "cli/lib.sh split into cli/lib/NN-*.sh modules on 2026-12-17 (mechanical, no behaviour change)"]
next_step: "/sg-docs update CONTEXT-FUNCTION-TREE.md"
---

# Context / Arbre de Fonctions

- Windows command (`s.cmd`, `shipglows-dev.cmd`)
  - Windows PowerShell 5.1 bootstrap
    - validate/reuse or securely acquire portable PowerShell 7.6.5
    - set `SHIPGLOWS_MANAGED_PWSH` to the canonical absolute executable
    - enter the DevServer frontend under PowerShell Core
      - navigation, background catalog, Flutter supervisor and developer corpus reuse the same executable

## Purpose

Ce document sert de point d'entree rapide pour comprendre la structure fonctionnelle de ShipGlows sans relire tout `lib.sh` (chargeur mince + modules `cli/lib/NN-*.sh`).

## Runtime Map

```text
cli/shipglows.sh
  -> readwise -> cli/shipglows-readwise.sh -> cli/shipglows_readwise.py (before DevServer bootstrap)
  -> source cli/lib.sh
  -> source cli/shipglows_devserver_gum.sh or cli/shipglows_devserver_bash.sh
  -> main()
     -> run_menu_shortcut() for early codex/co launch
     -> check_prerequisites()
     -> run_menu() OR run_menu_shortcut()

run_menu()
  -> MAIN_MENU_ITEMS root actions
  -> grouped submenu wrappers
  -> action_* handlers
  -> core environment functions in lib.sh
  -> PM2 / Flox / user Caddy / local tooling

run_menu_shortcut()
  -> action_codex_launcher() for codex/co
  -> resolve_menu_shortcut_action()
  -> menu_items_for_action()
  -> MAIN_MENU_ITEMS visible root actions
  -> grouped submenu item arrays when a shortcut path continues
  -> action_* handler
```

## File Roles

- `cli/shipglows.sh`: point d'entree du CLI.
- `cli/lib.sh`: chargeur mince du coeur applicatif ; il source `cli/lib/NN-*.sh` dans l'ordre, dans le meme shell.
- `cli/lib/NN-*.sh`: coeur applicatif. UI, validation, PM2, Flox, sessions, dashboard, deploy, publish (carte des modules dans la section `lib.sh`).
- `cli/lib.sh::refresh_cli_capability_snapshot`: publie atomiquement le contrat prive `shipglows.cli-capabilities.v1`; il inventorie seulement des capacites fermees et n'execute aucune action SaaS.
- `cli/config.sh`: variables d'environnement et validation de config.
- `cli/install.sh`: bootstrap serveur, aliases, Codex config, liens de skills.
- `local/local.sh`: menu local pour tunnels SSH et statut distant.
- `local/dev-tunnel.sh`: tunnel manager non interactif base sur PM2 distant.
- `cli/windows/ShipGlows.DevServer.psm1`: detection Astro/Vite/extensions navigateur/Python/Flutter, registre, ports, dependances, readiness et processus Windows.
- `cli/windows/ShipGlows.DevServer.psm1::Write-SgCliCapabilitySnapshot`: publie atomiquement le snapshot ferme partage avec les conversations et le runner; sa lecture ne lance aucune commande CLI.
- `cli/windows/shipglows-devserver.ps1`: entree mince; parametres, garde du runtime gere, actions immediates (`s h`, `s x`, `env`, `private-data`, `resource`, `doc`, outils contrat) puis chargement de `ShipGlows.DevServerCli.ps1` dans sa propre portee.
- `cli/windows/ShipGlows.DevServerCli.ps1`: menu, actions longues et chemins courts `s ...`; ne s'execute jamais seul.
- `cli/windows/install-devserver.ps1`: outils Windows, PATH et wrappers `.cmd`.
- `cli/windows/ShipGlows.InstallerEngine.psm1`: operations longues et evenements d'installation, sans UI.
- `cli/windows/ShipGlows.InstallerConsole.psm1`: consentements, loader interactif et rendu non interactif.

## Function Tree

### `cli/shipglows.sh`

```text
main
  -> check_prerequisites
  -> run_menu OR run_menu_shortcut
```

### `cli/config.sh`

```text
shipglows_print_config
shipglows_validate_config
```

### `cli/install.sh`

```text
logging
  -> success
  -> error
  -> info
  -> warning

codex / shell setup
  -> configure_statusline
  -> configure_codex_tui
  -> configure_codex_rmcp
  -> configure_codex_*_mcp
  -> ensure_skill_link
  -> configure_skills
  -> configure_aliases
  -> configure_data
  -> setup_user
```

### Native Windows

```text
install-devserver.ps1
  -> ShipGlows.InstallerConsole.psm1 (questions et rendu)
  -> ShipGlows.InstallerEngine.psm1 (cycle des operations)
     -> Invoke-SgBoundedProcess (transport, timeout et progression)
  -> Install-SgCommandWrappers
  -> Install-SgGum / Install-SgWingetPackage / Install-SgPnpm / Install-SgFlutter
  -> Install-SgOptionalAgent
  -> Disable-SgBlockedPowerShellShim
  -> Install-SgApplicationCommandWrapper
  -> Install-SgAgentShortcut (c/co/cor/oc/kc)

shipglows-devserver.ps1
  -> Test-SgImmediateAction / Show-SgShortcutHelp (sans module ni corps complet)
  -> ShipGlows.DevServerCli.ps1 (AST dot-source, meme portee, exit inchange)
  -> Resolve-SgAction (long action or supported s shortcut path)
  -> Invoke-Menu OR one-shot action
  -> Get-SelectedProject
     -> Get-SgProjectCatalog
     -> Read-SgChoice label-to-identity mapping
     -> Resolve-SgProjectCatalogEntry revalidation
  -> Invoke-Navigate OR Start/Stop/Restart/Logs
  -> ShipGlows.DevServer.psm1
     -> Get-SgWorkspaceProjectCandidates (memory/persistent cache)
        -> Find-SgWorkspaceProjectCandidates (single bounded linear scan)
        -> Write-SgProjectIndex (validated atomic replacement)
     -> Reconcile-SgRegistry (live-state authority; probes run in an unlocked dry pass, the locked pass reuses them)
     -> Invoke-SgRegistryMutation (registry.lock held only to read/merge/write; holder recorded in registry.lock.owner.json)
     -> Get-SgRuntimeProcessReport / Get-SgRegistryLockState (s doctor, s unlock: classify managed pwsh processes, stop orphans after confirmation)
     -> Get-SgExcludedPortRanges / Get-SgPortExclusion / Get-SgPortExclusionReport (Windows-excluded TCP ranges: Test-SgPortAllocatable rejects them, Reserve-SgProjectPort reassigns, s doctor lists them)
     -> Get-SgDynamicPortRange / Get-SgDynamicPortOverlap / Get-SgDynamicPortHint (Windows ephemeral TCP range overlapping the managed range: s doctor and busy configured-port errors name the elevated netsh fix)
     -> registry/process lifecycle functions
```

### `local/dev-tunnel.sh`

```text
remote session identity
  -> fetch_server_session_info
```

### `local/local.sh`

```text
connection management
  -> load_current_connection
  -> save_current_connection
  -> add_saved_connection
  -> promote_connection_state_to_key
  -> install_ssh_key_for_current_server
  -> get_saved_connections
  -> select_connection

SSH key promotion helpers (`local/remote-helpers.sh`)
  -> validate_ssh_public_key_file
  -> prepare_identity_public_key
  -> generate_shipglows_identity
  -> install_remote_ssh_public_key
  -> verify_ssh_key_only

remote session info
  -> fetch_server_session_info
  -> get_server_session_info
  -> display_server_session_banner

menu / local UX
  -> print_header
  -> show_menu
  -> run_auth_menu
  -> run_mcp_login_menu
  -> run_clerk_login_menu
  -> run_blacksmith_login_menu
  -> pause
  -> main

remote OAuth callback tunnels
  -> local/mcp-login.sh
  -> local/clerk-login.sh
  -> local/blacksmith-login.sh

tunnel lifecycle
  -> get_active_ports
  -> get_tunnel_processes
  -> get_tunnel_pids
  -> is_local_tunnel_ready
  -> verify_tunnels_ready
  -> start_tunnels
  -> show_urls
  -> stop_tunnels
  -> show_status
```

### `lib.sh`

Layout (split mecanique, aucun changement de comportement) : `cli/lib.sh` est un
chargeur mince (en-tete, `SCRIPT_DIR`, `config.sh`) qui source dans l'ordre, dans
le meme shell, les modules `cli/lib/NN-*.sh`. Chaque module est une tranche
contigue de l'ancien fichier unique ; l'ordre numerique est l'ordre de chargement
et les noms de fonctions ci-dessous sont inchanges. Les `BASH_SOURCE` de
`shipglows_init_project` et `show_shipglows_menu` remontent d'un niveau pour
retrouver `cli/`. `ui_back_label` reste defini deux fois dans `02-ui.sh`.
Invariants verifies par `tests/cli/lib-split-integrity.sh`.

| Module | Contenu |
| --- | --- |
| `01-bootstrap.sh` | migration d'etat, mode strict, trap d'erreur, fichiers temporaires |
| `02-ui.sh` | couleurs, detection gum, primitives `ui_*` |
| `03-disk.sh` | cache df, pression disque, nettoyages, historique agents, logs PM2, menus disque |
| `04-memory-processes.sh` | `mem_*`, groupes de processus MCP/orphelins, rescue d'urgence, `clean_all_safe_targets` |
| `05-caddy-catalog-monitor.sh` | Caddy utilisateur, snapshot de capacites, catalogue projets, nettoyage agressif, `system_monitor_menu` |
| `06-updates-menu-status.sh` | comptage des mises a jour, cache de statut du menu, `updates_menu` |
| `07-selection-secrets-logging-validation.sh` | selection d'environnement, secrets, logs, JSON, prerequis, validation, `success`/`error`/`info`/`warning` |
| `08-registry.sh` | registre d'environnements, scans Flox/workspace, verrou et sync |
| `09-pm2-cache-ports.sh` | cache PM2, caches de listes, ports, index d'environnements, resolution de chemins |
| `10-session.sh` | identite de session |
| `11-project-detection-flox.sh` | GitHub, `detect_*`, migration pnpm, reparation Codex, `init_flox_env` |
| `12-dev-command-flutter-web.sh` | `fix_port_config`, `detect_dev_command`, sessions Flutter Web tmux |
| `13-env-start-stop.sh` | Doppler, reglages runtime, config ecosysteme, `env_start`, `env_stop` |
| `14-inspector-remove-rename.sh` | web inspector, `stop_project_tcp_listeners`, `env_remove`, `env_rename` |
| `15-health-dashboard.sh` | sante, operations batch, `show_dashboard`, `env_restart`, logs |
| `16-init-deploy-header.sh` | `shipglows_init_project`, `deploy_github_project`, en-tete et statut |
| `17-actions-main.sh` | handlers `action_*` du menu racine, Flutter Web, health, reboot |
| `18-actions-codex-turso-blacksmith.sh` | actions des menus groupes, launcher MCP/Codex, Turso, Blacksmith |
| `19-publish-menu-help.sh` | `action_publish`, definitions de menus, raccourcis, `show_help`, guide mobile |

```text
bootstrap / safety
  -> error_trap_handler
  -> cleanup_temp_files
  -> register_temp_file

UI helpers
  -> ui_choose
  -> ui_filter_choose
  -> ui_letter_key
  -> ui_letter_list
  -> ui_back_label
  -> ui_text_center
  -> ui_list_filter
  -> ui_traffic_color
  -> _ui_choose_short_list
  -> ui_read_choice
  -> ui_run_menu_action
  -> ui_input
  -> ui_confirm
  -> ui_box_header (deprecated: use ui_screen_header or ui_text_center)
  -> ui_header
  -> ui_screen_header
  -> ui_action_header (deprecated: alias for ui_screen_header)
  -> ui_spinner
  -> ui_pause
  -> ui_skip_next_pause
  -> ui_return_back
  -> ui_return_to_main_menu
  -> ui_should_return_to_main_menu
  -> ui_should_skip_next_pause
  -> ui_flush_pending_input
     -> _ui_drain_tty_until_quiet (idle-fast, bounded when bytes are pending)
  -> ui_is_back_choice
  -> ui_is_back_selection

visible menu keys
  -> print_menu_shortcut_usage
  -> resolve_menu_shortcut_action
  -> run_menu_shortcut

menu frontends
  -> cli/shipglows_devserver_gum.sh::_gum_run_menu
  -> cli/shipglows_devserver_gum.sh::_gum_run_nested_menu
  -> cli/shipglows_devserver_bash.sh::_bash_run_menu
  -> cli/shipglows_devserver_bash.sh::_bash_run_nested_menu
  -> action_environments_menu
  -> action_tools_web_menu
  -> action_system_menu
  -> action_agents_ci_menu

Codex launcher
  -> action_mcp_menu
  -> action_codex_launcher
  -> codex_select_workspace
  -> codex_select_mcp_preset
  -> codex_select_custom_mcps
  -> codex_launch_with_mcps

Turso setup
  -> action_turso_setup
  -> turso_print_status
  -> turso_show_login_guide
  -> turso_show_contentflow_checks
  -> turso_show_security_note

system health
  -> disk_free_bytes
  -> disk_free_human
  -> disk_total_human
  -> disk_used_human
  -> disk_filesystem
  -> disk_used_pct
  -> disk_warn_threshold_bytes
  -> disk_gb_to_bytes
  -> disk_pressure_level
  -> disk_is_low_space
  -> print_disk_pressure_warning
  -> format_bytes
  -> print_usage_bar
  -> cleanup_disk_light
  -> cleanup_disk_aggressive
  -> path_size_bytes
  -> agent_history_old_files
  -> agent_history_old_sizes
  -> agent_history_old_count
  -> agent_history_old_bytes
  -> agent_history_prune_empty_dirs
  -> cleanup_agent_history_old
  -> agent_cache_log_paths
  -> agent_cache_log_bytes
  -> cleanup_agent_cache_logs
  -> pm2_home_dir
  -> pm2_logs_bytes
  -> pm2_logrotate_installed
  -> pm2_logrotate_status
  -> truncate_file_zero
  -> cleanup_pm2_logs
  -> configure_pm2_logrotate
  -> cleanup_pm2_logs_with_rotation
  -> print_du_top
  -> print_top_files_by_size
  -> print_project_dir_top
  -> disk_usage_details_menu
  -> disk_cleanup_menu
  -> mem_available_kb
  -> mem_total_kb
  -> mem_available_human
  -> mem_total_human
  -> mem_is_low
  -> mem_top_processes
  -> mem_long_running_processes
  -> mem_alerts
  -> system_monitor_menu

updates / caches
  -> run_with_timeout
  -> count_apt_updates
  -> count_npm_updates
  -> count_pip_updates
  -> count_rustup_updates
  -> updates_refresh_cache
  -> updates_total_cached
  -> read_menu_status_cache
  -> refresh_menu_status_cache_sync
  -> refresh_menu_status_cache_async_if_stale
  -> updates_menu

secrets / logging / parsing
  -> save_secret
  -> load_secret
  -> init_logging
  -> log
  -> parse_json

setup / prerequisites
  -> check_prerequisites
  -> show_tools_status
  -> install_sdk_menu

Blacksmith setup guidance
  -> blacksmith_cli_path
  -> blacksmith_credentials_file
  -> blacksmith_is_connected
  -> blacksmith_print_status
  -> blacksmith_show_setup_checklist
  -> blacksmith_select_project_path
  -> blacksmith_show_testbox_project_guide
  -> blacksmith_show_runner_tags
  -> blacksmith_show_ssh_access_guide
  -> blacksmith_show_security_note
  -> action_blacksmith_setup

validation
  -> validate_project_path
  -> validate_env_name
  -> validate_repo_name

status messaging
  -> success
  -> error
  -> info
  -> warning

PM2 / ports
  -> pm2_data_load (parent-shell snapshot owner)
  -> get_pm2_data_cached (compatibility stdout wrapper)
  -> invalidate_pm2_cache
  -> invalidate_after_pm2_mutation
  -> pm2_app_data_load
  -> pm2_status_load
  -> pm2_port_load
  -> get_pm2_app_data (compatibility stdout wrapper)
  -> list_pm2_app_names
  -> pm2_app_exists_by_name
  -> get_pm2_status_by_name
  -> list_all_stop_targets
  -> pm2_stop_app_by_name
  -> is_port_in_use
  -> get_all_pm2_ports
  -> find_available_port
  -> get_pm2_status
  -> get_port_from_pm2

user Caddy lifecycle
  -> refresh_user_caddy_from_pm2
  -> sync_caddy_after_pm2_change
  -> stop_user_caddy
  -> stop_caddy_if_no_pm2_apps
  -> aggressive_cleanup_menu

Flutter Web interactive dev
  -> flutter_web_sessions_file
  -> flutter_web_session_name
  -> list_flutter_web_projects
  -> flutter_web_registry_lines
  -> start_flutter_web_tmux_session
  -> send_flutter_web_key
  -> action_flutter_web

environment discovery
  -> flox_launch_target_is_supported
  -> flox_path_crosses_nested_environment
  -> list_project_launch_paths
  -> list_flox_launch_paths
  -> resolve_flox_launch_path_into
  -> scan_flox_projects
  -> scan_workspace_projects
  -> scan_managed_projects
  -> ensure_registry
     -> registry_sync (bounded lock, validated temporary file, atomic replace)
     -> registry_is_current (legacy four-field migration gate)
  -> registry_update
  -> environment_index_load
  -> environment_names_load
  -> environment_identifiers_load
  -> resolve_project_paths_into (environment root + application launch path)
  -> resolve_project_path_into
  -> resolve_project_launch_path_into
  -> resolve_project_path (compatibility stdout wrapper)
  -> resolve_environment_pm2_name_into (bounded legacy PM2 identity migration)
  -> list_all_environments (compatibility stdout wrapper)
  -> list_all_environment_identifiers (compatibility stdout wrapper)
  -> select_environment
  -> select_stop_target

session identity
  -> init_session
  -> get_session_id
  -> generate_hash_art
  -> get_session_code
  -> display_session_banner
  -> reset_session
  -> get_session_info
  -> get_session_info_for_ssh

GitHub / project detection
  -> list_github_repos
  -> get_github_username
  -> detect_pubspec_kind
  -> detect_dart_entrypoint
  -> detect_project_type
  -> validate_flox_runtime_package_token
  -> ensure_flox_runtime_packages
  -> python_runtime_command
  -> ensure_launch_flox_environment_into
  -> init_flox_env
  -> fix_port_config
  -> detect_dev_command

Doppler helpers
  -> escape_single_quotes_for_bash
  -> project_has_doppler_manifest
  -> project_has_doppler_scope
  -> should_enable_doppler

environment lifecycle
  -> env_start
  -> env_stop
  -> stop_project_tcp_listeners
  -> env_remove
  -> env_rename
  -> env_restart

Flutter Web removal support
  -> stop_flutter_web_sessions_for_project
  -> flutter_web_remove_registry_entry

web inspector
  -> generate_css_selector
  -> remove_next_script_import_if_unused
  -> remove_web_inspector_snippet
  -> web_inspector_is_enabled
  -> init_web_inspector
  -> toggle_web_inspector

health / dashboard
  -> get_status_icon
  -> get_pm2_health_data
  -> detect_crash_loop
  -> diagnose_app_errors
  -> health_check_all
  -> auto_fix_known_issues
  -> batch_stop_all
  -> batch_start_all
  -> batch_restart_all
  -> show_dashboard

logs / deploy / publish support
  -> view_environment_logs
  -> shipglows_init_project
  -> deploy_github_project

CLI action wrappers
  -> action_dashboard
  -> action_shipglows_overview
  -> action_deploy
  -> action_restart
  -> action_stop
  -> action_remove
  -> action_rename
  -> action_start_all
  -> action_stop_all
  -> action_restart_all
  -> action_mobile
  -> action_health
  -> action_reboot_vm
  -> action_exit
  -> action_view_logs
  -> action_navigate
  -> action_open_code
  -> action_inspector
  -> action_session
  -> action_publish
  -> action_adv_help
  -> action_cleanup
  -> action_updates
  -> action_tools
  -> action_install_sdk
  -> action_mcp_menu
  -> action_codex_launcher
  -> action_turso_setup
  -> action_blacksmith_setup

menu / docs surfaces
  -> show_shipglows_menu
  -> show_help
  -> show_mobile_guide
```

## Read-First Paths

Si tu dois modifier le comportement principal du CLI :

1. `shipglows.sh`
2. `lib.sh`
3. `config.sh`
4. `cli/shipglows_devserver_gum.sh` or `cli/shipglows_devserver_bash.sh`

Si tu dois modifier le workflow local SSH :

1. `local/local.sh`
2. `local/dev-tunnel.sh`
3. `lib.sh` for shared remote session helpers

Si tu dois modifier l'installation :

1. `install.sh`
2. `config.sh`
3. `README.md`

## Hotspots

- `env_start`: plus gros noeud fonctionnel pour lancement, detection, port, PM2, Flox et refresh Caddy utilisateur; PM2 travaille depuis le chemin de lancement tandis que Flox s'active depuis la racine d'environnement.
- `list_project_launch_paths` / `scan_managed_projects` / `ensure_registry` / `environment_index_load`: chemin critique du catalogue et des environnements; il doit rester lazy, atomique, cataloguer sans mutation et respecter les frontières `.flox` imbriquées.
- `show_dashboard`: vue centrale d'etat et aggregation PM2.
- `deploy_github_project`: clone et catalogue depuis GitHub sans initialisation ni démarrage implicite.
- `action_publish`: publication Caddy + DuckDNS.
- `local/local.sh main`: UX locale de tunnels SSH.

### `tui/` (Terminal UI)

```text
main.ts
  -> createCliRenderer
  -> readDashboardData (sources/readers.ts)
  -> buildDashboardViewModel (viewModels/dashboard.ts)
  -> mountOpenTuiDashboard (views/dashboardView.ts)

sources/readers.ts
  -> readDashboardData
  -> discoverLocalProjects
  -> parseSpecs
  -> summarizeTasks (sources/summarizers.ts)
  -> summarizeAudits (sources/summarizers.ts)

sources/canonicalRecords.ts
  -> parseCanonicalRecords
  -> splitCanonicalCells
  -> unescapeCanonicalField
  -> taskDedupeKey / auditDedupeKey / specDedupeKey
  -> registerDedupe

sources/summarizers.ts
  -> summarizeTasks
  -> summarizeAudits
  -> listProjectLines / listSpecLines
  -> buildDetailLines
  -> filteredSummaryLines

viewModels/dashboard.ts
  -> buildDashboardViewModel
  -> reduceDashboardViewState
  -> filteredProjects / filteredSpecs / filteredSummaryLines
  -> trafficFromSpecStatus (imported from statusMaps.ts)

views/dashboardView.ts
  -> renderDashboardStyledText
  -> pushSection / pushLine
  -> lineColor (imported from statusMaps.ts)
  -> statusColor (imported from statusMaps.ts)

statusMaps.ts (shared)
  -> trafficFromSpecStatus / trafficFromAudit / trafficFromStatus
  -> trafficPriority
  -> statusColor
  -> parseMarkdownTableRows / cellFor / cleanInlineMarkdown
```

Si tu dois modifier la TUI :

1. `tui/src/sources/sourcePolicy.ts` pour les règles de lecture
2. `tui/src/sources/canonicalRecords.ts` pour le parsing canonical
3. `tui/src/sources/summarizers.ts` pour les résumés tasks/audits
4. `tui/src/viewModels/dashboard.ts` pour le filtrage/tri/navigation
5. `tui/src/views/dashboardView.ts` pour le rendu et les entrées clavier
6. `tui/src/statusMaps.ts` pour les mappings de statut/couleur partagés

## Notes

- `lib.sh` combine logique metier, UI, operations systeme et menu wrappers. C'est pratique, mais c'est aussi le principal point de complexite du repo.
- Les invalidations PM2 (`invalidate_pm2_cache`) sont critiques apres start/stop/delete.
- Le frontend de menu est delegue a `cli/shipglows_devserver_gum.sh` ou `cli/shipglows_devserver_bash.sh`, non detailles ici.
