# Tasks — ShipGlows

> **Priority:** 🔴 P0 blocker · 🟠 P1 high · 🟡 P2 normal · 🟢 P3 low · ⚪ deferred
> **Status:** 📋 todo · 🔄 in progress · ✅ done · ⛔ blocked · 💤 deferred
> **Priority last updated:** 2026-12-17 UTC · criteria: balanced (`impact`, `blockers`, `risk`, `high-roi`)
> **Recommended next execution target:** exécuter le validateur de chaînage décisionnel Atlas sur le projet pilote (`atlas-decision-trace-validator`)
> **Site public :** le site vit dans le dépôt `shipglows_app` (`site/`) depuis le 2026-08-02 ; les tâches marquées `→ shipglows_app` ci-dessous restent ici tant qu'elles n'ont pas été reportées dans son tracker

---

## Active product chantiers

🟠 [ShipGlows] task: Spécifier et piloter l’ingestion de sources agnostique avec Readwise Reader comme premier adaptateur, une sélection explicite `shipglows-ready`, un accès agent read-only par défaut et une preuve d’export/récupération | status: todo | area: source-intelligence | id: provider-agnostic-source-ingestion-readwise-pilot | decision: shipglows_data/technical/decisions/provider-agnostic-source-ingestion-with-readwise-reader-pilot.md | source: décision opératrice 2026-08-26 | next: réviser la spec d’analyse de sources autour du contrat d’adaptateur et du pilote Reader
🟠 [ShipGlows] task: Finaliser l’Atlas de protection des surfaces approuvées et sa roadmap produit | status: in_progress | area: product-atlas | id: approved-surface-protection-and-product-atlas | spec: shipglows_data/workflow/specs/approved-surface-protection-and-product-atlas.md | evidence: registre v2, overlay local, contexte redacted, import atomique, baseline Git propre et préflight intégré aux phases agents testés; validation navigateur reste à réaliser | evidence complémentaire: raccourcis opérateur Copy, Design, Fonction et Focus exécutables depuis le 2026-12-18 (pas de raccourci Surface, décision opératrice) | next: reprendre la preuve navigateur sur le projet pilote
🟠 [ShipGlows] task: Reprendre la preuve navigateur et fonctionnelle du pilote Atlas Best Fried Chicken sur un environnement dev/preview disponible | status: todo | area: product-atlas-verification | id: best-fried-chicken-atlas-browser-proof | spec: shipglows_data/workflow/specs/approved-surface-protection-and-product-atlas.md | evidence: les preuves locales existent, mais le dépôt et le serveur pilote ne sont pas disponibles dans cet environnement | next: retrouver le dépôt pilote, régénérer le contexte Atlas et exécuter le paquet de vérification différé
🟠 [ShipGlows] task: Matérialiser le validateur en lecture seule du chaînage décisionnel Atlas dans les contrats business, produit, specs et preuves | status: in_progress | area: product-atlas-decision-trace | id: atlas-decision-trace-validator | spec: shipglows_data/workflow/specs/approved-surface-protection-and-product-atlas.md | evidence: validateur en lecture seule et index dérivé livrés le 2026-12-17 (tools/shipglows_atlas_decision_trace.py, 15 tests) ; sur ce dépôt : aucune trace matérialisée, 78 avertissements d’héritage, aucun conflit | next: confirmer les hypothèses de format (grammaire des ID, colonnes Amont/Aval/covers_ids, emplacement des preuves) puis l’exécuter sur le projet pilote
🟠 [ShipGlows → shipglows_app] task: Auditer et améliorer le score de préparation IA du site ShipGlows (schémas, structure, indexabilité, vitesse, llms.txt et sitemap) | status: todo | area: site-ai-readiness | source: décision utilisateur 2026-08-08 | next: /406-sg-seo audit AI readiness
🟡 [ShipGlows] task: Écrire l’article « Comment ShipGlows transforme une conversation ratée en règle durable » (capture → audit → routage → correction à la source), avec deux cas réels en avant/après : correction tardive d’une erreur détectée et rapports trop détaillés pour une opératrice non développeuse | status: todo | area: site-content | id: article-conversation-audit-to-durable-rule | source: shipglows_data/workflow/conversation-audits/2026-05-30-batch-agent-excellence-audit.md, shipglows_data/workflow/conversations/conversation-shipglows-questions-contextuelles-des-skills.md, ../commandglows/shipglows_data/workflow/conversations/conversation-sf-prod-dernier-run-blacksmith-ci-20260528-200007.md | evidence: règles issues du cas dans skills/references/intent-to-outcome-execution.md (réparer avant de signaler) et skills/references/reporting-contract.md (report=user court) | decision: garder l’audit source jusqu’à publication, puis le supprimer | next: /sg-content repurpose de l’audit et des deux conversations, idéalement après la tâche user-owned-conversation-audit-corrections
🟡 [ShipGlows] task: Permettre à un utilisateur du framework de corriger un défaut d’agent sans modifier ShipGlows : l’audit de conversation propose une correction « chez moi » (règle dans son CLAUDE.md/AGENT.md ou skill réservée à l’utilisateur) en plus du routage vers les skills du framework | status: todo | area: conversation-audit | id: user-owned-conversation-audit-corrections | source: décision opératrice 2026-10-24 | evidence: skills/705-sg-conversation-audit route uniquement vers les skills ShipGlows; aucun espace de skills utilisateur n’existe | next: /sg-planning spec du point d’extension utilisateur et de sa priorité face aux règles du framework

---

## Bootstrap universel

| Pri | Task | Status |
|-----|------|--------|
| 🟠 | Faire échouer les scripts avec un diagnostic précis et actionnable quand un runtime requis manque au lieu de dépendre d'erreurs secondaires | 📋 todo |
| 🟠 | Corriger la configuration Playwright MCP pour pointer le Chromium ARM64 local au lieu de Google Chrome stable absent | 🔄 in progress |
| 🟡 | Évaluer s'il faut fournir un wrapper unique (`bootstrap` / `doctor`) pour vérifier et installer les prérequis avant usage | 📋 todo |
| 🟡 | Vérifier que `README.md`, `AGENT.md`, `shipglows_data/technical/context.md` et `shipglows_data/technical/guidelines.md` racontent le même contrat de bootstrap (les `CONTEXT.md` / `GUIDELINES.md` racine sont des reliquats de migration, non sources) | 📋 todo |

🟡 [ShipGlows] task: Porter le menu local `urls` complet vers PowerShell natif, avec une parité explicitement définie avant code | status: deferred | area: windows-local-menu | id: windows-native-urls-parity | evidence: le bootstrap Windows, OpenSSH et un tunnel manuel sont vérifiés; le menu Unix/Termux reste Bash-only | decision: utiliser provisoirement la console navigateur Hetzner pour le CLI Unix et les URLs HTTPS publiques pour les aperçus | next: spécifier les actions Windows supportées et la stratégie de QA sur Windows PowerShell 5.1

---

## Reprises du 28 novembre réévaluées le 22 décembre 2026

### Validations par chantier

| Pri | Task | Status |
|-----|------|--------|
| 🟡 | Vérifier qu’un audit mixte alimente les tâches techniques et la feuille de route éditoriale — `shipglows_data/workflow/specs/project-lifecycle-checklist-operating-model.md` | 📋 todo |
| 🟡 | Tester sur téléphone le filtre projet et le panneau d’activité de la TUI (BUG-2026-05-19-001 et BUG-2026-05-20-001) — `shipglows_data/workflow/specs/shipglows-terminal-tui-v1.md` | 📋 todo |
| 🟡 | Vérifier le runtime PowerShell livré avec la distribution Windows actuelle — `shipglows_data/workflow/specs/canonical-windows-powershell-runtime.md` | 📋 todo |
| 🟡 | Recontrôler les écarts de synchronisation des runtimes avant de clore la préparation technique — `shipglows_data/workflow/specs/universal-implementation-excellence-preflight.md` | 📋 todo |

### Arbitrages par chantier

| Pri | Task | Status |
|-----|------|--------|
| 🟡 | Historique des conversations • choisir une politique de conservation et d’export privé par projet — `shipglows_data/workflow/research/versionner-historique-conversations-par-projet.md` | 📋 todo |
| 🟡 | Historique des conversations • préciser les limites de sauvegarde et de restauration selon cette politique — `shipglows_data/workflow/explorations/2026-07-26-agent-history-project-local-backup.md` | 📋 todo |
| 🟡 | Comparer les sept critères de réutilisation des chantiers aux règles actuelles — `shipglows_data/workflow/specs/existing-chantier-check-before-new-specs.md` | 📋 todo |
| 🟡 | Distinguer les migrations restantes vers shipglows_data de la synchronisation différée — `shipglows_data/workflow/specs/shipglows-data-project-umbrella-documentation-architecture.md` | 📋 todo |
| 🟡 | Réévaluer la portée du support Ubuntu avec Flox et Termux — `shipglows_data/workflow/specs/ubuntu-24-04-only-support-contract.md` | 📋 todo |
| 🟡 | Site • vérifier que les pages publiques présentent les bénéfices attendus — `shipglows_data/workflow/specs/public-benefit-first-language-for-shipglows-skills.md` | 📋 todo |
| 🟡 | Site • vérifier si le guide Git est déjà publié avant toute réécriture — `shipglows_data/workflow/specs/public-git-persistence-positioning-and-article.md` | 📋 todo |

---

## Documentation contracts

| Pri | Task | Status |
|-----|------|--------|
| 🟠 | Relire et shipper les docs `BUSINESS.md`, `PRODUCT.md`, `BRANDING.md`, `GTM.md`, `ARCHITECTURE.md`, `GUIDELINES.md` après la passe de durcissement en cours | 🔄 in progress |
| 🟡 | Normaliser à terme le schéma metadata si on veut éliminer la différence `linked_systems` / `linked_artifacts` | 📋 todo |

---

## Skills

🟡 [ShipGlows] task: Réconcilier l’index des alias runtime des skills avec les noms canoniques et de compatibilité | status: deferred | area: skills-runtime-index | id: reconcile-skill-alias-index | source: excellence verification 2026-07-18 | evidence: l’écart du linter est identique sur HEAD et non bloquant pour la synchronisation runtime | next: définir le périmètre de compatibilité avant correction

| Pri | Task | Status |
|-----|------|--------|
| 🟠 | Créer une skill `sg-prs` pour trier les PR GitHub ouvertes (`gh`), vérifier repo/branches/diffs/checks, regrouper Dependabot quand possible, merger les PRs vertes et fermer/commenter les PRs obsolètes selon une politique explicite | 📋 todo |

---

## Historical completed work

> Imported from the master tracker to keep local ShipGlows context coherent. These items are historical context, not active backlog.

---

## Backlog

| Pri | Task | Status |
|-----|------|--------|
| 🟢 | Ajouter un handoff contenu à `sg-research` et `009-sg-marketing market` quand leurs rapports recommandent des contenus publics, avec sources, claims et route vers `sg-content` | 💤 deferred |
| 🟢 | Renforcer `sg-audit` master pour charger explicitement les corpus éditorial/technique quand l'audit touche des surfaces publiques, claims ou docs mappées | 💤 deferred |
| 🟢 | Ajouter une micro-intégration `technical-docs-corpus` à `sg-content`/`sg-repurpose` quand les opportunités ou handoffs touchent des docs techniques internes | 💤 deferred |
| 🟢 | Étudier `models.dev` comme source externe pour actualiser la référence `sg-model` sans hardcoder prix, limites, capacités et fenêtres de contexte | 💤 deferred |
| 🟢 | Étudier OpenPostern comme inspiration pour les skills de codage et veille technologique: vendor-risk score, CVE/NVD, CISA KEV, SSL/TLS, DNS, headers HTTP, news sécurité IA et recommandations actionnables | 💤 deferred |
| 🟢 | Étudier Alpic comme inspiration pour packager, déployer, monitorer et distribuer des MCP servers / ChatGPT Apps liés aux skills ShipGlows | 💤 deferred |
| 🟢 | Idée à cadrer : créer une brique partagée de journaux opérationnels append-only (`OPERATIONS_LOG.md` / `DEPENDENCY_LOG.md`) pour tracer les runs importants sans remplacer `specs/`, `shipglows_data/workflow/bugs/`, `TASKS.md` ni `CHANGELOG.md` | 💤 deferred |
| 🟢 | Cadrer plus tard le mécanisme de synchronisation `project repo -> master` pour `shipglows_data` (symlink, copie, index généré, ingestion web app ou autre) dans une spec dédiée | 💤 deferred |
| 🟢 | DevServer Windows : confirmer avec un téléphone branché que l'arrêt rapide de `s start` après un échec de build ou d'installation Android (Flutter et Tauri, livré les 2026-12-17/18 sur la foi des messages du SDK) se déclenche bien sur un vrai échec | 📋 todo |
| 🟡 | DevServer Windows : `s update` mettait environ 17 min sur ce poste (2026-12-18 : 1021 s avec téléchargements, 552 s sans). Cause principale corrigée le 2026-12-18 : la synchronisation des 28 racines de projets réconciliait le registre à chaque racine (5 à 8 s par passe, 179 s en tout, 44 s après correction). Ensuite (même jour) : recherche des services 74 → 10 s, résolutions npm en parallèle, détection des surfaces 117 → 23 s ; mesure réelle à 398 s avant ce dernier correctif, gonflée par une nouvelle version Supabase non installable, le réseau et Android. Mesure finale le même jour : 375 s (synchronisation 43 s, activation 66 s, agents 79 s), sur un poste chargé (Android 75 s, réseau lent). Supabase désactivé sur ce poste (`~/.shipglows/services.json`), plus de nouvelle tentative. Une mise à jour suivante a pris 522 s, toutes étapes ralenties ensemble (synchronisation 116 s contre 43 s, écriture de `environment.md` 57 s contre 17 s) : charge du poste, cause non établie. Reste : durée très variable d'un passage à l'autre, pas d'affichage de progression | 📋 todo |
| 🟡 | DevServer Windows : pendant `s update` du 2026-12-18, les étapes « Installing the ShipGlows machine CLI toolbox » (157 s) et « Installing the exact supabase machine CLI » ont échoué sans faire échouer la mise à jour. Cause : `aqua:supabase/cli@3.6.0` ne s'installe pas (« no checksum entry found for supabase_windows_amd64.tar.gz », défaut amont) ; la boîte à outils garde désormais la version installée la plus récente | ✅ done |
| 🟡 | DevServer Windows : `tests/windows/update-command.ps1` échoue déjà sur « allowlist must contain exact WinGet package ID jdx.mise » (le test cherchait l'ancien format de la liste ; aligné le 2026-12-18, ainsi que son contrôle de la résolution npm) | ✅ done |
| 🟡 | DevServer Windows : `tests/windows/static-development-environment.ps1` échoue déjà (« Windows installed agent instructions are missing: clear bounded request ») : il exige dans le bloc d'instructions installé le texte complet du plan de mutation, retiré lors de sa compaction sous le plafond de 2500 caractères ; décider quelles phrases restent normatives puis aligner le test | 📋 todo |
| 🟡 | CLI Linux : `tests/cli/github-deploy-path-resolution.sh` échoue sur l'hôte Linux (« No runnable surface detected after clone: gocharbon_quiz »), à l'identique avant et après le découpage de `lib.sh` (7d450d96 et 0456ac2d, constaté le 2026-12-18) ; cause non cherchée | 📋 todo |

🟢 [ShipGlows] task: Évaluer models.dev comme registre externe optionnel pour `sg-model` | status: deferred | area: model-routing | source: veille utilisateur https://models.dev/ 2026-06-10
🟢 [ShipGlows] task: Évaluer OpenPostern comme pattern pour enrichir `sg-veille`, `010-sg-technical deps`, `010-sg-technical audit` et les skills de codage avec scoring vendor-risk et signaux sécurité actionnables | status: deferred | area: tech-watch-security-skills | source: veille utilisateur https://betalist.com/startups/openpostern et https://openpostern.com/ 2026-06-10
🟢 [ShipGlows] task: Évaluer Alpic comme référence d'infrastructure MCP/ChatGPT Apps pour packaging, déploiement, monitoring, sécurité et distribution de skills ou serveurs MCP ShipGlows | status: deferred | area: mcp-app-distribution | source: veille utilisateur https://alpic.ai/ et https://alpic.ai/blog/deploy-chatgpt-apps-on-alpic 2026-06-10
🟢 [ShipGlows] task: Réévaluer plus tard les redondances entre profils nommés et focus tags puis supprimer les doublons de gouvernance si le runtime profils les remplace proprement | status: deferred | area: operator-profiles-governance | source: décision utilisateur 2026-06-28 | next: après implémentation runtime des profils
🟠 [ShipGlows] task: Formaliser la sémantique stable de la convention `%Profile`, ses règles d'interaction avec les focus tags et sa visibilité de handoff/reporting, sans prétendre à une primitive runtime native Codex ni créer de pseudo-runtime maison opaque | status: todo | area: operator-profiles-governance | source: décision utilisateur 2026-06-28 | next: /100-sg-spec named profile convention semantics
🟠 [ShipGlows] task: Créer un client OAuth Desktop Google, télécharger son fichier JSON et autoriser le profil GSC local en lecture seule | status: todo | area: seo-gsc-auth | source: décision utilisateur 2026-08-10 | spec: shipglows_data/workflow/specs/google-search-console-api-cli.md | next: créer les identifiants OAuth Desktop dans Google Cloud Console puis lancer le consentement GSC

---

### Audit: Code

| Pri | Task | Status |
|-----|------|--------|
| 🟡 | Confirmer le redémarrage déjà observé sur nococaine et vérifier la détection de commande dev quand un projet Flutter contient un `package.json` uniquement Convex (`BUG-2026-05-04-004`) | 🔄 in progress |
| 🟡 | Vérifier sur projet neuf et ancien que le suivi reste dans `shipglows_data` sans créer de lien `TASKS.md` ni écraser un fichier utilisateur (`BUG-2026-05-05-001`) | 🔄 in progress |

### Audit: Perf (2026-04-29) — Score: B

## Audit Findings
<!-- Populated by /sg-audit — dated sections with Fixed: / Remaining: -->
🟡 [ShipGlows → shipglows_app] task: Justifier explicitement le mode unique du theme site dans la gouvernance ou ajouter une couverture multi-mode et une architecture de preference coherente | status: todo | area: site-theme-architecture | spec: shipglows_data/workflow/specs/shipglows-site-token-hardening-and-visual-standardization.md | next: /102-sg-start ShipGlows site token hardening and visual standardization

### Audit: Deps

🟠 [ShipGlows → shipglows_app] task: Verify the site Astro advisory (`GHSA-j687-52p2-xcff`) against the resolved Astro 7.x version; the site already declares `astro ^7.3.5`, so no astro@6 migration is needed | status: todo | area: site-deps | next: check the resolved astro version in the lockfile against the advisory range
🟡 [ShipGlows] task: Add a committed lockfile and pin the tui toolchain for reproducible dependency audits | status: todo | area: tui-deps | next: bun install --lockfile-only
