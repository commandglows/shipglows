---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.24.0"
project: "shipglows"
created: "2026-04-25"
updated: "2026-12-28"
status: draft
source_skill: 102-sg-start
scope: "context"
owner: "unknown"
confidence: "high"
risk_level: "medium"
security_impact: "none"
docs_impact: "yes"
linked_systems: ["cli/shipglows.sh", "cli/lib.sh", "cli/lib/", "cli/config.sh", "cli/install.sh", "cli/windows/", "install-shipglows.ps1", "local/local.sh", "skills/", "skills/900-shipglows-core/", "skills/references/app-blueprints.md", "skills/app-blueprints/", "shipglows_data/workflow/playbooks/spec-driven-workflow.md", "shipglows_data/technical/context-function-tree.md", "shipglows_data/editorial/content-map.md", "shipglows_data/technical/", "shipglows_data/business/project-competitors-and-inspirations.md", "shipglows_data/business/affiliate-programs.md"]
depends_on: []
supersedes: []
evidence: ["README.md", "CLAUDE.md", "shipglows_data/editorial/content-map.md", function extraction from core shell scripts, "shipglows_data/technical/* as code-proximate subsystem documentation", "Business registries added for project competitors/inspirations and affiliate programs.", "2026-07-17 DevServer startup/cache implementation: lazy atomic registry, pruned Flox discovery, parent-shell cache APIs.", "2026-08-13 Linux Flox environment-root and launch-path separation with registry and PM2 migration coverage.", "2026-08-19 Linux clone/start separation with uninitialized catalogue entries and first-start Flox initialization.", "Métier-first public hierarchy and autonomous execution specification.", "2026-12-05 Alignment with codebase-mcp v21 tools, zone memory, graph schema 2.2, doc/resource tools, compaction auditors, adversarial review ledger, and quality/browser guardrails.", "2026-12-06 Alignment with cli/contract/ (agent envelope, error registry, schema exports, thin MCP bridge, resumable workflows, offline evals), security_pattern_probe schema 1.1, and Code & Test Suite Tidy Lane 5.", "2026-12-20 Added check-pins, house-rules, mutation_check (23 security mutations), glows-mcp 4-meta-tool gateway with Windows path confinement, and 3 SHA-pinned reusable workflow_call templates.", "2026-12-27 Docs alignment: added audit_pass/audit_cadence_status, package_kind --kind filter, content-only zero-checks rule, 303-sg-resume point/catchup mode, updated shipglows_app/site/ reference, branding link label, and resolution hierarchy.", "2026-12-28 Added 8 deterministic ai_code_slop detectors to tools/code_antipattern_probe.py and wired guardrails across audits, verify, maintain, check, scaffold, web/Vue playbooks, and generalist roles."]
next_step: "/sg-docs update shipglows_data/technical/context.md"
---

# CONTEXT

## Purpose

Ce fichier donne la carte operative minimale de ShipGlows. Il sert a gagner du temps au debut d'un nouveau thread et a orienter vers le bon sous-contexte.

## What ShipGlows Is

ShipGlows combine deux couches :

- un gestionnaire d'environnements avec backend serveur Linux (Flox, PM2, Caddy, DuckDNS) et backend local Windows natif (PowerShell, registre JSON, localhost)
- un systeme de skills pour travail spec-first, verification, audit, documentation et shipping

La frontière de dépôt est explicite : `shipglows` contient le système DX (skills, CLI/DevServer, TUI, outils locaux, installateurs et gouvernance interne), tandis que `shipglows_app` contient séparément le site public et le SaaS. `900-shipglows-core` maintient le premier et ne possède pas les mutations produit du second.

## Entry Points

- `cli/shipglows.sh`: point d'entree du CLI.
- `sg codex` / `sg co`: raccourci de lancement Codex qui court-circuite le
  cleanup des environnements et ouvre une session avec MCP choisis pour ce run.
- `cli/lib.sh`: chargeur mince du coeur des actions, validations, integrations systeme et menus ; il source `cli/lib/NN-*.sh` (tranches contigues de l'ancien fichier unique, ordre numerique = ordre de chargement, meme shell). Carte module -> section : `context-function-tree.md`, section `lib.sh`.
- `cli/config.sh`: configuration centralisee et validation.
- `cli/install.sh`: bootstrap serveur et configuration de l'environnement utilisateur.
- `cli/windows/`: DevServer Windows natif pour Astro, Vite, extensions navigateur, serveurs Node déclarés (recette `server`), Python/FastAPI et Flutter Web, sans WSL.
- `install-shipglows.ps1`: bootstrap Windows public, choix tunnel local ou DevServer full.
- `install-shipglows.sh`: bootstrap Unix/Termux, dispatch par plateforme et refus explicites. Matrice : `shipglows_data/technical/bootstrap-matrix.md`.
- `local/local.sh`: UX locale des tunnels SSH.
- `skills/`: workflows AI orientes taches.
- `#feature:<term>`: indice de navigation technique optionnel pour la recuperation par behavior index; ce n'est pas un langage de commande, et le texte libre reste actif.
- `skills/references/app-blueprints.md`: systeme de blueprints — squelettes de specs globales pour archetypes d'applications recurrentes, utilises par `001-sg-build` (Blueprint Gate), `100-sg-spec` (pre-remplissage de spec), et `306-sg-scaffold` (conventions de structure).
- `skills/app-blueprints/`: catalogue des blueprints disponibles.

## Repo Map

- `cli/shipglows.sh`, `cli/lib.sh` + `cli/lib/`, `cli/config.sh`, `cli/install.sh`: couche serveur/CLI.
- `local/`: outils locaux d'acces a un serveur ShipGlows.
- `skills/`: skills ShipGlows pour exploration, spec, execution, verif, docs, audits.
- `tui/`: cockpit terminal optionnel en lecture seule pour projets, taches, audits, specs et diagnostics.
- `templates/`: templates d'artefacts versionnes.
- `tools/shipglows_metadata_lint.py`: linter des frontmatters ShipGlows.
- `tools/project_favicon_audit.py`: audit lecture seule stdlib du favicon canonique (`shipglows_data/branding/assets/logo/favicon.svg` ou `app-icon.png` `512x512` + copies de surface) et des 9 empreintes SHA-256 d'icônes par défaut Flutter/Vite, adossé à `skills/references/project-favicon-contract.md` et intégré à `tools/shipglows_ui_audit.py` et `shipglows stack scan -Checks`.
- `tools/code_antipattern_probe.py`: sonde locale stdlib sans dependance externe (CRAP, signaux structurels, duplicatas, hotspots churn × complexite, faux garde-fous IA, signaux faible preuve et tests fragiles/redondants `flaky_timer_tests`/`type_redundant_tests`, résidus IA `ai_code_slop` (8 détecteurs déterministes) via `scan`/`diff`), adossee a `skills/references/code-antipattern-audit-playbook.md`.
- `tools/security_pattern_probe.py`: sonde statique locale sécurité et supply-chain stdlib sans dependance externe (schema `1.1`, 19 classes de vulnerabilites, journal d'exhaustivite fail-closed `--fail-on-incomplete`, flux/taint local par fonction, empreintes `[fp:<hash>]`, `scan`/`diff`/`baseline`), adossee a `skills/references/owasp-application-security-awareness.md` et `skills/references/owasp-stack-vulnerability-class-checklist.md`.
- `cli/contract/` et `tools/cli_agent_evals.py`: couche contrat agent stdlib (enveloppe JSON 7 cles opt-in `--envelope`/`-Envelope`, registre de 26 codes d'erreur et `--exit-codes sysexits`, masquage centralise, double guidance `next_actions`/`operator_actions`, catalogue auto-descriptif `schema`, executeur strict `run`, pont MCP stdio `mcp`, passerelle MCP compacte 4 meta-outils `glows-mcp` (`mcp_gateway.py`) + confinement chemins portable/Windows (`path_confinement.py`), moteur de workflows resumables SQLite WAL `workflow` avec verrous OS et verrou d'arret operateur, et evaluations hors ligne), decrite dans `shipglows_data/technical/cli-agent-contract.md` et `skills/references/app-agent-control-contract.md`.
- `tools/check_pins.py`, `tools/house_rules.py`, `tools/mutation_check.py` et `.github/workflows/reusable-*.yml`: controles supply-chain des 6 moteurs partages (`engine-refs`/lockfiles/wrappers), audit de derive SHA-256 inter-depots (`shipglows-required-gate.yml`, `run-provide-engines.sh`, blocs d'instructions geres), tests de mutation securite zero dependance (23 mutations ciblees avec restauration garantie), et 3 workflows GitHub `workflow_call` epingles par SHA decrits dans `shipglows_data/technical/github-actions.md`.
- `skills/references/code-and-test-tidy-playbook.md`: voie 5 de `shipglows tidy` (`tidy code` / `tidy tests`), nettoyage de code mort et tri 7 categories des suites de tests avec liste dure de protection.
- Pour réutiliser une brique ou identifier les produits touchés, consulter `skills/references/shared-capabilities-reuse-gate.md`. `shipglows capabilities` propose `search`, `impact`, `audit` (avec filtre `--kind critical_code|ui_interface|data_bank|contract_tooling`) et `sync --check` en lecture seule. Seul un `sync` autorisé régénère le référentiel privé. Les outils MCP `shared_capabilities_search` et `shared_capabilities_impact` couvrent les deux premières opérations.
- `tools/audit_pass.py` et `tools/audit_cadence_status.py` : indexation consolidée et verrouillée des audits directs et des passes partielles Blitz dans `shipglows_data/workflow/AUDIT_LOG.md`, sans renouveler une revue complète depuis une passe partielle.
- Règle contenu pur (`9ddfc89f`) : zéro build, zéro test, zéro lint ni vérification technique sur les changements purement contenu ; mode `point`/`catchup` disponible via `303-sg-resume` (`skills/303-sg-resume/references/catchup-playbook.md`).
- `tools/code_context_graph.py` et `tools/zone_memory.py`: graphe de contexte AST multi-langages (schema `2.2`) et porte d'impact + memoire par zone (`shipglows_data/memory/`), exposes aussi dans `tools/codebase-mcp/` (24 outils MCP). Pour retrouver une décision par sujet, utiliser `s recall --query "<sujet>"` à la racine du projet ou `memory_search` dans le MCP. Vérifier ensuite les règles applicables aux fichiers concernés.
- `tools/doc_patch.py`, `tools/markdown_sections.py`, `tools/resource_resolver.py`: lecture/patch atomique par section (`shipglows doc inspect|apply`) et decouverte progressive de references (`shipglows resource`).
- `tools/skill_budget_audit.py`, `tools/skill_activation_budget.py`, `tools/skill_invocation_check.py`, `tools/resource_dependency_graph.py`, `tools/reference_anchor_lint.py`, `tools/orphan_reference_audit.py`: auditeurs de compaction, graphe d'activation, ancres et references orphelines.
- `shipglows_data/memory/`: memoire technique durable par zone fonctionnelle ou module.
- `tools/shipglows_app_verify.py`: generation, validation, synchro Atlas v2.0 en lecture seule et garde anti-triche (`audit-diff`) des harnais executables `shipglows_data/workflow/verification/<surface>.md`.
- `tools/chantier_decision_log.py`: journal TSV append-only 8 colonnes pour chantiers longs (`skip: <reason>`, disjoncteur apres 2 echecs sur une meme hypothese).
- `tools/council_synthesis.py` et `skills/references/multi-model-council-and-arena.md`: planification par role/famille de modeles et synthese lecture seule pour revues croisees (`shipglows review --cross-model`) et arenes de conception (`sg-planning explore` arene).
- `tools/editorial_slop_probe.py`, `skills/references/editorial-anti-slop-contract.md` et `skills/references/post-chantier-zone-reflection.md`: sonde prose FR/EN anti-slop (`scan`/`diff`) et reflexion post-chantier lecture seule vers `shipglows_data/memory/` (`zone_memory.py reflect-candidates`).
- `shipglows_data/workflow/playbooks/spec-driven-workflow.md`: doctrine de workflow.
- `shipglows_data/technical/metadata-migration-guide.md`: doctrine de migration metadata.
- `shipglows_data/editorial/content-map.md`: carte des surfaces de contenu, pages piliers, cocons semantiques et destinations de repurposing.
- `shipglows_data/technical/`: couche interne de documentation technique proche du code.
- `install-shipglows.sh` et `install-shipglows.ps1`: points d'entree publics stables conserves a la racine; les lanceurs runtime et outils restent sous `cli/`.
- trackers/docs legacy de racine (`TASKS.md`, `AUDIT_LOG.md`, `concurrent.md`, autres notes historiques): dette de migration ou facades de compatibilite, pas source de verite durable quand un artefact canonique existe sous `shipglows_data/`.
- `shipglows_data/business/business.md`, `shipglows_data/business/product.md`, `shipglows_data/branding/branding.md`, `shipglows_data/business/gtm.md`: contrats business, produit et promesse publique.
- `shipglows_data/business/project-competitors-and-inspirations.md`: registre par projet des concurrents, alternatives, inspirations et anti-patterns.
- `shipglows_data/business/affiliate-programs.md`: registre par projet des affiliations, referrals, partners, disclosures et contraintes non secretes.
- `shipglows_data/technical/architecture.md`, `shipglows_data/technical/guidelines.md`: contrats structurels et techniques.

## Core Flows

### 1. Server CLI Flow

```text
cli/shipglows.sh
  -> source lib.sh
     -> declarations only; no PM2 query or Flox scan
  -> select menu frontend
  -> main()
  -> check_prerequisites()
  -> run_menu()
  -> action_* handlers
  -> env_start / env_stop / env_restart / env_remove / publish / dashboard
```

### 2. Environment Lifecycle

```text
project path
  -> validate_project_path
  -> detect_project_type
  -> init_flox_env
  -> detect_dev_command
  -> find_available_port
  -> PM2 start/update
  -> invalidate_after_pm2_mutation
  -> atomic registry_update or lazy ensure_registry
  -> refresh user-mode Caddy routes from online PM2 apps
  -> dashboard / health / publish
```

### 2b. Native Windows DevServer Flow

```text
public PowerShell bootstrap
  -> explicit local/full mode
  -> full: install native files and user-scoped developer tools
  -> PATH-backed s.cmd / shipglows-dev.cmd
  -> PowerShell shortcut or interactive action
  -> project detection -> dependency setup -> localhost process
  -> atomic JSON registry + PID/start-time/executable/signature reconciliation
```

The Windows installer also provisions profile-independent wrappers for npm,
pnpm, selected coding agents, and the collision-safe shortcuts `c`, `co`,
`cor`, `oc`, `kc`, `re`, and `ch`. On Windows, `re` opens a fresh PowerShell
session and `ch` clears persisted PowerShell history before opening a clean
session. Supported `s` paths are deliberately limited to native
equivalents; Flox, PM2 and Caddy paths remain Linux-only.

### 3. Local Tunnel Flow

```text
local/local.sh
  -> select connection
  -> fetch remote session identity
  -> inspect active remote ports (PM2 + Flutter Web tmux registry)
  -> start_tunnels / stop_tunnels / show_status
```

### 4. Flutter Web Interactive Flow

```text
lib.sh::action_flutter_web
  -> select Flutter project
  -> ensure project Flox runtime
  -> start flutter run -d web-server inside tmux
  -> record port in SHIPGLOWS_FLUTTER_WEB_SESSIONS_FILE
  -> send r/R to tmux for hot reload / hot restart
```

### 5. Skill Workflow

```text
shipglows -> public métier owner -> clarification only when material ->
project -> business/brand/product -> outcome -> surface -> work item -> spec or bounded contract ->
implementation -> proof -> documentation reflection -> closure
```

La surface publique comprend le routeur `shipglows` et quatorze métiers :

- Créer : `sg-development`, `sg-design`, `sg-experience`
- Qualité : `sg-bug`, `sg-engineering`, `sg-maintenance`
- Publier : `sg-release`
- Développer l’audience : `sg-content`, `sg-marketing`, `sg-seo`
- Gouverner : `sg-docs`
- Organiser : `sg-planning`, `sg-private`, `sg-help`

Les noms numériques restent des moteurs internes. Les propriétaires publics les
choisissent et les enchaînent sans demander à l’opérateur de micro-manager le
workflow. `sg-content` possède les docs et contenus publics ; `sg-docs` possède
la documentation interne, la gouvernance et les métadonnées. `sg-engineering`
possède aussi les moteurs internes de sync, accès/entitlements et parité.

Avant de questionner, le propriétaire consulte les contrats et le code utiles.
Il ne pose qu’une question numérotée à la fois, uniquement quand une décision
business, de périmètre, de sécurité, d’autorisation ou d’effet externe manque.
Une fois le besoin exécutable par un agent frais, il le mène de A à Z ; les
choix de playbook, de moteur, de structure de code, de validation et de handoff
restent internes.

`sg-development` utilise l’actuel moteur `001-sg-build`. Son Blueprint Gate
cherche un blueprint correspondant à la requête et pré-remplit architecture,
stack, modèles et routes pour les moteurs aval (`100-sg-spec`,
`306-sg-scaffold`).

Workflow legacy (sans blueprint) :
```text
sg-explore -> exploration_report -> sg-spec -> sg-ready -> sg-start -> sg-verify -> sg-end
```

Fast paths existent aussi :

- `sg-fix` pour bug-first
- `sg-start` pour tache petite et claire
- `sg-docs metadata` pour migration frontmatter

### 6. Codex MCP Launcher Flow

```text
sg codex OR menu MCP / Codex launcher
  -> choose workspace
  -> choose MCP preset or custom MCPs
  -> exec codex -C <workspace> -c mcp_servers.<name>.enabled=true
```

Les MCP Codex restent desactives par defaut dans `~/.codex/config.toml`; le
launcher active uniquement les MCP demandes pour la nouvelle session.

## Technical Decisions

- PM2 est la source d'etat d'execution. Le cache PM2 doit etre invalide apres mutation.
- Le sourcing de `cli/lib.sh` reste paresseux : aucun `pm2 jlist`, `registry_sync` ou scan Flox avant qu'une action en ait besoin.
- `cli/lib.sh` source ses modules `cli/lib/NN-*.sh` dans le meme shell (jamais un sous-processus : les caches PM2/registre persistent via des variables du shell parent). Les chemins derives de `BASH_SOURCE` dans un module remontent d'un niveau pour retrouver `cli/`. Garde-fou : `tests/cli/lib-split-integrity.sh`.
- `scan_managed_projects` fusionne les environnements Flox et les surfaces de dépôts Git cataloguées sans runtime. Chaque `.flox` définit une racine d'environnement distincte de son chemin de lancement; une surface clonée sans Flox reste valide avec le statut `uninitialized`.
- `ensure_registry` fournit l'index persistant `name|status|port|environment_root|launch_path`, accepte les surfaces `uninitialized` et migre atomiquement les anciennes lignes à quatre champs.
- Les caches qui doivent survivre entre deux appels utilisent les APIs a variable de destination dans le shell parent; les wrappers stdout restent des surfaces de compatibilite.
- Le registre environnement est ecrit par fichier temporaire voisin + validation + `mv` atomique, avec verrou borne et conservation du dernier snapshot valide.
- Caddy local est gere par ShipGlows en mode utilisateur et suit l'etat PM2:
  start rafraichit les routes, stop/stop-all l'arrete quand aucune app PM2
  n'est online. Le service systeme Caddy est legacy/public et ne doit pas rester
  actif sans app PM2.
- L'allocation de port doit eviter collisions runtime et collisions PM2 cachees.
- Les operations destructives doivent rester idempotentes.
- Les paths projet doivent etre absolus et valides.
- Les docs ShipGlows actives doivent avoir un frontmatter versionne.
- La racine du repo ne doit pas redevenir une deuxieme couche de gouvernance active; quand une doc canonique existe sous `shipglows_data/`, la version racine doit etre supprimee ou reduite a une facade explicite.
- Les changements de code mappes par `shipglows_data/technical/code-docs-map.md` doivent produire un `Documentation Update Plan` ou une justification no-impact.
- `shipglows_data/editorial/content-map.md` doit rester structurel : surfaces, roles, clusters et regles de mise a jour, pas backlog editorial.
- Les focus tags ne sont pas de simples rappels de contexte : ils peuvent biaiser le owner skill, la surface d'artefact et la posture d'execution sur le tour courant.
- Les trackers operationnels (`TASKS.md`, `AUDIT_LOG.md`, `PROJECTS.md`) ne recoivent pas de frontmatter.
- Les contenus runtime applicatifs gardent leur propre schema de frontmatter.

## Invariants

- Appeler `invalidate_pm2_cache` apres `start`, `stop`, `delete`, `restart` ou tout changement PM2.
- Invalider ensemble PM2, registre et index noms/paths via `invalidate_after_pm2_mutation` apres une mutation runtime.
- Ne pas parser la structure JS/JSON a coups de grep si une voie fiable existe deja.
- Ne pas editer manuellement des fichiers regeneres comme les configs d'ecosystem runtime.
- Operations PM2 idempotentes (`pm2 delete "app" 2>/dev/null || true`), jamais check-then-act ; `validate_project_path()` exige des chemins absolus.
- Sur un hote Linux ARM64, ne pas lancer de build Android release (APK/AAB) : les router vers Blacksmith ou un runner Linux x64.
- Garder clones de reference et caches caches (`~/.local/share/.go`, `.fzf`, `.keyboard`), jamais en dossiers visibles de `~`.
- Ne pas transformer une passe metadata en rewrite complet de documentation.
- Un succes utilisateur doit etre observable ; un echec doit etre observable ou recuperable, sauf justification explicite.

## Hotspots

- `lib.sh::env_start`: plus gros noeud fonctionnel.
- `lib.sh::resolve_flox_launch_path_into`, `scan_flox_projects`, `ensure_registry`, `environment_index_load`: chemin critique paresseux pour les selecteurs d'environnement et les frontieres Flox.
- `lib.sh::env_start` et `init_flox_env`: auto-install Node avec guidage package manager quand `npm` est detecte, et chemin de migration pnpm optionnel.
- `lib.sh::show_dashboard`: aggregation d'etat.
- `lib.sh::deploy_github_project`: deploy depuis GitHub.
- `lib.sh::action_publish`: integration Caddy + DuckDNS.
- `local/local.sh::main`: UX locale complete pour tunnels.
- `lib.sh::action_flutter_web`: session Flutter Web interactive en tmux et hot reload.
- `tui/`: lecture consolidee de `shipglows_data/workflow/*`, diagnostics, specs, et filtres multi-projets.
- `skills/300-sg-docs/SKILL.md`: logique de migration metadata et audit documentaire.
- `skills/references/entrypoint-routing.md`: routeur canonique, y compris les implications d'execution des focus tags.
- `shipglows_data/technical/code-docs-map.md`: fichier partage qui mappe code, docs primaires, validations et triggers de mise a jour.
- Garde-fous de revue, bugs, sécurité et qualité : `shipglows review` (revue adversariale avec registre transparent `Dismissed / Écarté`), `tools/security_pattern_probe.py` (19 classes sécurité/supply-chain, `--fail-on-incomplete`), `skills/references/code-and-test-tidy-playbook.md` (voie 5 `tidy code`/`tidy tests`), `skills/references/adversarial-code-review-playbook.md`, `skills/references/bug-validation-gate.md`, `skills/references/owasp-stack-vulnerability-class-checklist.md`, `skills/references/executable-invariants-and-property-testing.md`, `skills/references/sla-slo-sli-quality-gates.md`.
- Inspection UI/web : `skills/references/hoverify-mcp.md` (Hoverify MCP) et `tools/shipglows_browse.py` (mode navigateur cloud Kernel inclus).
- Harnais & chantiers longs : `skills/references/app-verification-harness.md` (aucune suppression/affaiblissement d'assertion sans spec) et `skills/references/long-chantier-execution-fidelity.md` (challenge de premisse apres 2 echecs consecutifs + skips explicites).
- Multi-modeles, editorial & capitalisation : `multi-model-council-and-arena.md` (<= 1 tour contradictoire, repli mono-modele honnete, lecture seule), `editorial-anti-slop-contract.md` (suppression du remplissage sans perte de nuance), et `post-chantier-zone-reflection.md` (aucun bruit si rien de durable ; `blocking` sur accord explicite).

## Where To Edit What

- Changer le comportement de lancement d'app : `cli/lib.sh` autour de `env_start`, `detect_project_type`, `detect_dev_command`, `fix_port_config`.
- Changer le dashboard ou la sante : `cli/lib.sh` autour de `show_dashboard`, `health_check_all`, `diagnose_app_errors`.
- Changer le launcher Codex ou les presets MCP : `cli/lib.sh` autour de `action_codex_launcher`, puis `cli/install.sh` si les defaults Codex changent.
- Changer la publication web : `cli/lib.sh` autour de `action_publish`.
- Changer les tunnels locaux : `local/local.sh` et `local/dev-tunnel.sh`.
- Changer le mode Flutter Web interactif : `cli/lib.sh` autour de `action_flutter_web`, puis `local/remote-helpers.sh` si le tunnel doit découvrir de nouveaux ports.
- Changer le workflow d'agent : `skills/` + `shipglows_data/workflow/playbooks/spec-driven-workflow.md`.
- Changer le DevServer Windows, ses raccourcis ou ses wrappers : `cli/windows/`, puis `shipglows_data/technical/runtime-cli.md` et `shipglows_data/technical/installer-and-user-scope.md`.
- Changer le contrat CLI agent, les schémas ou les workflows résumables : `cli/contract/`, `tools/cli_agent_evals.py`, puis `shipglows_data/technical/cli-agent-contract.md` et `shipglows_data/technical/runtime-cli.md`.
- Changer les sondes statiques de sécurité/supply-chain ou le tri de code/tests : `tools/security_pattern_probe.py`, `tools/code_antipattern_probe.py`, puis les playbooks sécurité/tidy référencés dans `shipglows_data/technical/code-docs-map.md`.
- Changer les regles metadata : `skills/300-sg-docs/SKILL.md`, `tools/shipglows_metadata_lint.py`, `shipglows_data/technical/metadata-migration-guide.md`, `templates/`.
- Changer la documentation technique proche du code : `shipglows_data/technical/code-docs-map.md` puis le doc primaire dans `shipglows_data/technical/`.
- Changer l'UI shell (sélecteurs, menus, headers) : `cli/lib.sh` autour des primitives `ui_choose`, `ui_filter_choose`, `ui_text_center`, `ui_list_filter`, `ui_traffic_color`.
- Changer la decouverte, les frontieres Flox ou les caches DevServer : `cli/lib.sh` autour de `resolve_flox_launch_path_into`, `scan_flox_projects`, `ensure_registry`, `resolve_project_paths_into`, `pm2_data_load`, `environment_index_load` et `invalidate_after_pm2_mutation`.
- Changer la TUI (dashboard, filtres, tri, statuts) : `tui/src/statusMaps.ts` (mappings partagés), `tui/src/sources/` (lecture/parsing), `tui/src/viewModels/dashboard.ts` (logique de vue), `tui/src/views/dashboardView.ts` (rendu).
- Changer la cartographie editoriale, les destinations de contenu ou les cocons semantiques : `shipglows_data/editorial/content-map.md`, puis `shipglows_app/site/src/pages/docs.astro` (dépôt séparé) ou les surfaces concernees.
- Changer le positionnement, l'audience ou le scope produit : `shipglows_data/business/business.md`, `shipglows_data/business/product.md`, `shipglows_data/business/gtm.md`, `shipglows_data/branding/branding.md`.
- Changer les concurrents, alternatives, inspirations marche, anti-patterns ou notes de differenciation par projet : `shipglows_data/business/project-competitors-and-inspirations.md`.
- Changer les programmes d'affiliation, referral, sponsorship, partner ou disclosure commerciale : `shipglows_data/business/affiliate-programs.md`.
- Changer la structure technique globale : `shipglows_data/technical/architecture.md`, `shipglows_data/technical/guidelines.md`, puis `lib.sh` ou les scripts concernes.

## Read First By Task

- CLI principal : `CLAUDE.md`, `shipglows_data/technical/context-function-tree.md`, `cli/shipglows.sh`, `cli/lib.sh`.
- Install / bootstrap : `cli/install.sh`, `cli/config.sh`, `README.md`.
- Skill / workflow : `README.md`, `shipglows_data/workflow/playbooks/spec-driven-workflow.md`, puis la skill cible.
- Metadata docs : `shipglows_data/technical/metadata-migration-guide.md`, `skills/300-sg-docs/SKILL.md`, `tools/shipglows_metadata_lint.py`.
- Docs techniques / code change : `shipglows_data/technical/code-docs-map.md`, puis le doc primaire mappe.
- Tunnels / acces local : `local/README.md`, `local/local.sh`, `local/dev-tunnel.sh`.
- Produit / business / site : `shipglows_data/business/business.md`, `shipglows_data/business/product.md`, `shipglows_data/branding/branding.md`, `shipglows_data/business/gtm.md`, puis les registres `shipglows_data/business/project-competitors-and-inspirations.md` et `shipglows_data/business/affiliate-programs.md` si la tache touche marche, inspirations, differenciation ou monetisation partenaire.
- Contenu / repurposing : `shipglows_data/editorial/content-map.md`, `007-sg-content repurpose <source>`, puis la surface cible.
- Architecture / conventions : `shipglows_data/technical/architecture.md`, `shipglows_data/technical/guidelines.md`, `CLAUDE.md`.

## Linked Docs

- [AGENT.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/AGENT.md)
- [CLAUDE.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/CLAUDE.md)
- [README.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/README.md)
- [context-function-tree.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/technical/context-function-tree.md)
- [content-map.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/editorial/content-map.md)
- [technical/README.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/technical/README.md)
- [technical/code-docs-map.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/technical/code-docs-map.md)
- [shipglows_data/workflow/playbooks/spec-driven-workflow.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/workflow/playbooks/spec-driven-workflow.md)
- [shipglows_data/technical/metadata-migration-guide.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/technical/metadata-migration-guide.md)
- [business/business.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/business/business.md)
- [business/product.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/business/product.md)
- [branding/branding.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/branding/branding.md)
- [business/gtm.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/business/gtm.md)
- [business/project-competitors-and-inspirations.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/business/project-competitors-and-inspirations.md)
- [business/affiliate-programs.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/business/affiliate-programs.md)
- [technical/architecture.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/technical/architecture.md)
- [technical/guidelines.md](${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/technical/guidelines.md)

## Maintenance Rule

Mettre a jour `shipglows_data/technical/context.md` quand un changement modifie :

- les entry points reels
- un flux technique majeur
- les hotspots
- un invariant critique
- la destination officielle des docs de contexte
- la carte `shipglows_data/technical/code-docs-map.md` ou les docs techniques primaires
- les surfaces de contenu ou regles de repurposing officielles
