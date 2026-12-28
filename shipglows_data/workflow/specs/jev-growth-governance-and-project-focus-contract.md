---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: "ShipGlows"
created: "2026-12-27"
created_at: "2026-12-27 22:10:00 UTC"
updated: "2026-12-28"
updated_at: "2026-12-28 15:00:00 UTC"
status: active
source_skill: 900-shipglows-core
source_model: "Gemini Neon (High)"
scope: "jev-growth-governance-and-project-focus-contract"
owner: "Diane"
user_story: "En tant que fondatrice pilotant plusieurs produits et marques à des stades de maturité différents, je veux une architecture Jev unifiée dans ShipGlows Core (filtrage growth multi-sources avec scoring pondéré par maturité et focus, cadre de routage skill/modèle, et règles d'usage de Jev comme outil interne des agents), afin que chaque projet dispose d'un filtrage fin versionné dans sa gouvernance Git tout en gardant l'autorité d'exécution strictement côté humain."
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - "skills/references/canonical-paths.md"
  - "skills/references/canonical-project-governance-placement.md"
  - "skills/references/jev-growth-actions-catalog.v1.json"
  - "skills/references/jev-routing-catalog.v1.json"
  - "skills/references/jev-growth-governance.md"
  - "skills/references/schemas/jev-growth-actions-catalog-v1.schema.json"
  - "skills/references/schemas/jev-growth-profile-v1.schema.json"
  - "skills/references/schemas/jev-routing-catalog-v1.schema.json"
  - "templates/jev_growth_profile.json"
  - "tools/validate_jev_growth_profile.py"
  - "tools/test_jev_growth_profile.py"
  - "tools/validate_jev_routing_catalog.py"
  - "tools/test_jev_routing_catalog.py"
  - "shipglows_data/workflow/specs/shipglows-data-project-umbrella-documentation-architecture.md"
  - "shipglows_data/workflow/specs/project-lifecycle-checklist-operating-model.md"
  - "shipglows_data/workflow/specs/shared-source-analysis-contract-and-email-adapters.md"
depends_on:
  - artifact: "skills/references/canonical-paths.md"
    artifact_version: "2.8.0"
    required_status: active
  - artifact: "skills/references/canonical-project-governance-placement.md"
    artifact_version: "1.4.0"
    required_status: active
  - artifact: "shipglows_data/workflow/specs/shipglows-data-project-umbrella-documentation-architecture.md"
    artifact_version: "1.0.5"
    required_status: ready
  - artifact: "shipglows_data/workflow/specs/project-lifecycle-checklist-operating-model.md"
    artifact_version: "1.0.3"
    required_status: ready
supersedes: []
evidence:
  - "Décision opératrice 2026-12-27 : enregistrer la configuration déclarative Jev dans la gouvernance Git des projets en modèle à deux niveaux (socle commun dans ShipGlows Core + spécialisation par projet dans Git, autonomie et goûts CEO strictement hors Git)."
  - "Décision opératrice 2026-12-27 : chaque app étant à un niveau différent de développement sur toutes les dimensions, le profil projet trace la maturité par dimension, les priorités sémantiques de growth, les thèmes de focus et les pondérations (en complément de l'historique d'audits) pour un filtrage fin par Jev."
  - "Décision opératrice 2026-12-27 : architecture Core prête pour tous les futurs flux filtrés par Jev (multi-sources), structurée en 3 blocs alignés sur les 10 niveaux d'usage Jev (Bloc 1 growth/filtrage multi-sources + scoring composite, Bloc 2 routage skill/agent/modèle, Bloc 3 Jev comme outil interne des agents), avec livraison immédiate du socle concret du Bloc 1 dans Core."
  - "Livraison Core 2026-12-27 : catalogue socle v1 (9 mini-actions + 4 axes de scoring composite + 8 familles de sources), deux schémas JSON stricts, modèle projet, référence de gouvernance, placement officiel et validateur fail-closed Python livrés sur main ; aucun test ou contrôle automatique exécuté conformément à la politique opératrice."
next_step: "Ouvrir le chantier d'intégration Bloc 1 côté `shipglows_app` (passerelle Jev avec type `score`, unification emails + signaux, lecteur de profil Git + overlay privé), ou déployer des profils pilotes sur 2 à 3 projets."
---

# Spec: Jev Unified Architecture, Growth Governance And Project Focus Contract

## Title

Architecture unifiée Jev (3 blocs) et contrat de gouvernance growth & focus projet dans ShipGlows Core

## Status

active — architecture unifiée Jev (3 blocs) cadrée et socle concret du Bloc 1 livré dans ShipGlows Core sur `main` le 2026-12-27 (catalogue v1 des 9 mini-actions et 4 axes de scoring, schémas JSON stricts, modèle projet, référence de gouvernance, placement officiel et validateur fail-closed). Le branchement applicatif côté `shipglows_app` et les contrats détaillés des Blocs 2 et 3 restent des chantiers dédiés distincts.

## User Story

En tant que fondatrice pilotant plusieurs produits et marques à des stades de maturité différents, je veux une architecture Jev unifiée dans ShipGlows Core (filtrage growth multi-sources avec scoring pondéré par maturité et focus, cadre de routage skill/modèle, et règles d'usage de Jev comme outil interne des agents), afin que chaque projet dispose d'un filtrage fin versionné dans sa gouvernance Git tout en gardant l'autorité d'exécution strictement côté humain.

## Minimal Behavior Contract

ShipGlows Core fixe une architecture Jev en trois couches indépendantes — les **sources** (emails, signaux, veille web, communautés, retours clients, captures ou tout futur flux normalisé), le **cerveau déclaratif de filtrage** (catalogue socle extensible + profil projet dans `shipglows_data/business/jev-growth-profile.json` ou overlay privé), et l'**autorité opératrice** (autonomie, budget, goûts CEO, toujours hors Git). Pour le Bloc 1 livré dès cette phase, chaque projet déclare sa maturité sur 6 axes, ses thèmes prioritaires et écartés, ses pondérations de scoring composite, les sources applicables et au plus 12 mini-actions actives (socle de 9 actions + max 3 actions sur mesure). Toute configuration invalide, dépassant les plafonds, contenant un champ d'autorité ou un secret est rejetée en mode fail-closed sans blocage silencieux ; un projet sans profil continue de fonctionner avec le socle par défaut en mode suggestion. Le cas limite le plus facile à manquer est la dérive silencieuse : un profil périmé au-delà de `next_review`, un critère confidentiel commité dans un dépôt public, ou un agent tentant d'élever son autonomie via Git.

## Architecture Cible ShipGlows Core : Les 3 Blocs Jev (10 niveaux)

L'architecture Core découple proprement trois responsabilités complémentaires afin d'éviter toute refonte de schéma lors des évolutions futures :

### Bloc 1 — Filtrage multi-sources, scoring composite et mini-actions growth (Niveaux 1 à 4) — *Livré dans Core dès cette phase*
- **Sources extensibles :** le contrat ne dépend jamais d'un seul canal ; il s'applique uniformément aux emails, newsletters, signaux techniques, veille concurrente/web, retours utilisateurs, mentions communautaires, favoris/captures ou toute future source normalisée.
- **Profil projet en gouvernance Git :** chaque projet porte dans `shipglows_data/business/jev-growth-profile.json` (avec overlay privé optionnel pour les dépôts publics ou projets sans dépôt) sa maturité par dimension, ses thèmes de focus et exclusions temporaires, ses pondérations de scoring composite (niveau 3 : ajustement par poids numériques 0..3 sans réécrire de consignes) et ses mini-actions actives.
- **Décision en deux temps :** identification des 1 à 3 projets pertinents, puis évaluation Jev (`noul` / `choice` / `score`) limitée aux actions et critères actifs de chaque projet retenu, filtrée par seuils de confiance et planchers de sévérité (niveau 4).

### Bloc 2 — Routage d'intention, de skill, d'agent et de modèle (Niveau 5) — *Livré dans Core (v1)*
- **Principe :** placer une décision Jev quasi gratuite en amont d'une exécution coûteuse pour sélectionner le bon skill public (`sg-*`), le profil d'agent adapté (`fast`, `browser`, `editorial`, `heavy`) et le palier de modèle / effort minimum suffisant.
- **Catalogue déclaratif Core :** `skills/references/jev-routing-catalog.v1.json`, validé par `skills/references/schemas/jev-routing-catalog-v1.schema.json` et `tools/validate_jev_routing_catalog.py` (sans noms de fournisseurs figés ni clés). Le choix effectif des modèles, la facturation et les plafonds restent exclusivement côté application / opératrice.
- **Sécurité & priorité humaine :** un routage Jev ne peut jamais contourner une barrière d'autorité (ex. texte commercial, écriture canonique, push/déploiement, accès privé) ni rétrograder une demande sécuritaire critique ; tout choix manuel explicite de modèle, d'effort ou de commande reste strictement prioritaire.

### Bloc 3 — Jev comme outil interne des agents (Niveaux 6 à 10) — *Cadre réservé Core, implémentation ultérieure*
- **Garde-fous embarqués (Niveau 6) :** compléter le garde-fou destructif existant sur les commandes shell par des vérifications ciblées avant écriture sur les zones sensibles (secrets, invariants bloquants, textes commerciaux visibles, fichiers hors périmètre).
- **Auto-compactage piloté par changement de tâche (Niveau 7) :** compléter les seuils de remplissage existants du harnais Pi par une question binaire Jev détectant un changement franc de tâche ou de phase avant de déclencher le compactage.
- **Lecture / filtrage de fichiers et pré-contrôle agentique (Niveaux 8, 9, 10) :** doter les agents d'un outil strictement en lecture seule (« Demander à Jev ») capable d'interroger 1 fichier ou des dizaines de fichiers en parallèle (code, articles SEO, fiches annuaire, docs de gouvernance) ou de pré-classer un échec sans charger ces fichiers dans le contexte du modèle principal.
- **Règles d'or Core :** l'outil reste en lecture seule, expurge tout secret avant appel, respecte le budget Jev journalier, et les réponses de Jev servent uniquement de filtrage ou de pré-contrôle — jamais de preuve finale suffisante pour valider un changement risqué ou contourner un contrôle humain.

## Success Behavior

- Preconditions: ShipGlows Core expose le catalogue socle v1, les schémas JSON stricts, le modèle projet, la référence de gouvernance et le validateur déterministe.
- Trigger: Validation d'un catalogue ou d'un profil projet (par humain, agent ou outillage Core), puis consommation future par `shipglows_app` lors du filtrage d'une source entrante.
- User/operator result: Chaque projet reflète fidèlement son stade de maturité, ses priorités sémantiques actuelles, ses pondérations de scoring et ses mini-actions actives, tout en restant éditable dans Git (ou par proposition d'agent validée par Diane).
- System effect: Artefacts JSON et Markdown canoniques dans ShipGlows Core, validables mécaniquement sans dépendance externe.
- Success proof: Validateur Python Core couvrant le catalogue v1, le modèle projet, des profils pilotes à maturités distinctes et tous les rejets fail-closed (clés d'autorité, secrets, plafonds, collisions d'identifiants, confidentialité public/privé).
- Silent success: Interdit. Un profil obsolète (`next_review` dépassé) ou invalide retourne un statut explicite (`stale` ou `invalid`) et jamais un échec silencieux.

## Error Behavior

- Expected failures: JSON malformé, clé inconnue, tentative de déclarer autonomie/régime/permission/budget/commande dans Git, dépassement de 12 actions actives ou de 3 actions custom, identifiant socle inconnu, collision d'identifiant custom avec le socle, poids hors bornes, secret détecté, dépôt public avec marqueur `private_only`, profil absent ou périmé.
- User/operator response: Liste précise des erreurs bloquantes ou de l'alerte de fraîcheur (`stale`) ; côté consommateur applicatif, repli sûr sur les actions socles par défaut en mode suggestion uniquement.
- System effect: Rejet fail-closed sans élévation de privilège ni mutation silencieuse.
- Must never happen: Un fichier versionné dans Git qui active un lancement automatique, affaiblit un garde-fou destructif ou un plancher de sévérité, injecte des instructions système libres dans Jev, ou commite des critères confidentiels dans un dépôt public.
- Silent failure: Interdit.

## Problem

Aujourd'hui :
- Les 6 actions de dispatch signaux dans `shipglows_app` sont figées dans le code et ne couvrent pas plusieurs fonctions quotidiennes de growth (SEO dédié, partenariats/affiliation, veille concurrente/positionnement).
- Le tri email utilise encore 4 étiquettes génériques séparées des signaux, et aucun contrat commun ne prépare l'arrivée d'autres flux filtrés par Jev (veille, retours, communautés, captures).
- Les projets du portefeuille avancent à des rythmes différents selon leurs dimensions, mais Jev ne dispose ni d'un profil de maturité/focus par projet ni d'un scoring pondéré ajustable par des poids numériques.
- Les niveaux avancés de Jev (routage modèle/skill, compactage au changement de tâche, filtrage de fichiers par les agents) risquent de fragmenter l'architecture s'ils ne partagent pas dès maintenant un cadre Core commun.

## Solution

Verrouiller dans ShipGlows Core une architecture Jev en 3 blocs et livrer immédiatement le socle complet du Bloc 1 :
1. Un **catalogue socle versionné** de 9 mini-actions growth mutuellement exclusives et de 4 critères de scoring composite (niveau 3), chacun relié à son skill public canonique.
2. Un **contrat déclaratif de profil projet** (`shipglows_data/business/jev-growth-profile.json` + overlay privé) couvrant sources applicables, maturité sur 6 axes, pondérations numériques, thèmes de focus/exclusion et actions actives (plafonnées à 12 dont 3 custom max), strictement isolé de l'autorité opératrice.
3. Des **schémas JSON stricts**, une référence concise, un modèle projet et un **validateur fail-closed** Core.

## Base Catalog V1 (9 Core Growth Mini-Actions & 4 Composite Scoring Dimensions)

### 9 Mini-Actions Growth Socles

Chaque mini-action sert uniquement de **porte d'entrée de décision pour Jev** ; le skill complet n'est exécuté qu'après validation humaine (ou régime autorisé côté opératrice hors Git).

| # | ID stable | Libellé produit | Critère distinctif pour Jev | Canal | Skill / usine cible | Continuité |
|---|---|---|---|---|---|---|
| 1 | `content_create` | Créer un nouveau contenu | Nouveau sujet, angle éditorial, article, post ou newsletter inspiré de la source | `content` | `sg-content` | Existant (signaux) |
| 2 | `content_improve` | Enrichir un contenu existant | Mettre à jour, corriger ou approfondir une page ou un article déjà publié | `content` | `sg-content` | Existant (signaux) |
| 3 | `seo_opportunity` | Opportunité SEO / visibilité | Mot-clé, intention de recherche, maillage, mouvement SERP/GSC ou angle organique à capter | `content` | `sg-seo` | **Nouveau (growth)** |
| 4 | `distribution_partnership` | Partenariat, affiliation ou relais | Opportunité d'acquisition externe : partenaire, programme d'affiliation, sponsoring, média ou communauté | `growth` | `sg-marketing` | **Nouveau (growth)** |
| 5 | `market_positioning` | Veille concurrente & positionnement | Mouvement concurrent, pricing, promesse, objection client ou différenciation d'offre à ajuster | `growth` | `sg-marketing` | **Nouveau (growth)** |
| 6 | `feature_idea` | Idée produit ou expérience | Nouveau besoin utilisateur, amélioration de parcours ou friction UX à évaluer | `codable` | `sg-experience` / `sg-planning` | Existant (signaux) |
| 7 | `code_improve` | Amélioration technique / outillage | Mise à jour d'outillage, architecture, performance ou simplification technique | `codable` | `sg-engineering` | Existant (signaux) |
| 8 | `directory_update` | Mise à jour d'annuaire | Ajout, modification ou retrait d'une fiche pour un produit annuaire | `codable` | Usine `directory_update` | Existant (signaux) |
| 9 | `incident_maintenance` | Incident, sécurité ou maintenance | Panne, faille, bug critique, dépendance vulnérable ou alerte d'exploitation | `codable` | Usine `incident_maintenance` / `sg-bug` | Existant (signaux) |

### 4 Axes de Scoring Composite (Niveau 3 Jev)

En complément du choix d'actions, le catalogue socle définit 4 critères notés sur une échelle bornée (`0..2`) dont chaque projet règle librement la pondération numérique (`0.0..3.0`) selon sa phase :
1. `focus_alignment` — Alignement direct avec les thèmes prioritaires actuels du projet.
2. `business_impact` — Impact potentiel concret sur acquisition, conversion, rétention ou revenu.
3. `time_sensitivity` — Urgence ou fenêtre d'opportunité limitée dans le temps.
4. `execution_readiness` — Clarté et actionnabilité immédiate (versus simple bruit ou spéculation).

## Per-Project Profile Contract (`shipglows_data/business/jev-growth-profile.json`)

- **Emplacement canonique :** `shipglows_data/business/jev-growth-profile.json` pour tout projet gouverné en Git.
- **Confidentialité & repli :** les dépôts publics imposent `visibility: "public_safe"` (critères métier neutres uniquement). Tout critère confidentiel ou tout projet sans dépôt Git actif utilise l'overlay privé opérateur (`<private-memory>/projects/<slug>.jev-growth.json`).
- **Structure déclarative autorisée :**
  1. `schema_version` (`1`), `project_slug`, `visibility` (`public_safe` | `private_only`), `reviewed_at`, `next_review`, `last_audit_ref` (optionnel).
  2. `sources` : liste des familles de sources pertinentes pour ce projet (`email`, `newsletter`, `technical_signal`, `web_watch`, `customer_feedback`, `community_social`, `capture_bookmark`, `research_paper`) et éventuelles sources ignorées.
  3. `maturity` : niveau par dimension (`product`, `content_editorial`, `acquisition_seo`, `distribution_partnerships`, `monetization`, `reliability_ops`) sur 4 niveaux (`not_applicable` | `foundation` | `traction` | `scale`).
  4. `scoring_weights` : pondérations numériques (`0.0..3.0`) sur les 4 axes de scoring composite (`focus_alignment`, `business_impact`, `time_sensitivity`, `execution_readiness`).
  5. `focus_themes` (1 à 7 thèmes prioritaires avec `id`, `label`, `why_now`, `priority`) et `deprioritized_themes` (0 à 7 thèmes temporairement écartés avec `id`, `label`, `reason`).
  6. `enabled_core_actions` (sous-ensemble des 9 IDs socles), `action_context_overrides` (courtes précisions métier bornées sans changer canal ni skill), `custom_actions` (0 à 3 max). Plafond strict combiné : **12 actions actives**.
- **Strictement interdit dans le JSON Git :** `autonomy`, `regime`, `auto_launch`, `permissions`, `approval`, `budget`, `daily_cap`, `ceo_weights`, `ceo_taste`, `command`, `shell`, `system_prompt`, ou tout secret/token.

## Scope In

- Spécification canonique de l'architecture unifiée Jev en 3 blocs (statut `ready`).
- Livraison complète du socle Core du Bloc 1 :
  - Catalogue socle `skills/references/jev-growth-actions-catalog.v1.json`.
  - Schémas JSON stricts `skills/references/schemas/jev-growth-actions-catalog-v1.schema.json` et `skills/references/schemas/jev-growth-profile-v1.schema.json`.
  - Modèle prêt à l'emploi `templates/jev_growth_profile.json`.
  - Référence concise `skills/references/jev-growth-governance.md` + enregistrement dans `skills/references/canonical-project-governance-placement.md`.
  - Validateur déterministe fail-closed `tools/validate_jev_growth_profile.py` et tests contractuels `tools/test_jev_growth_profile.py`.

## Scope Out

- Aucune modification de code dans `shipglows_app` (runner, SQLite, Pi harness, Flutter) dans ce chantier Core.
- Implémentation détaillée des contrats Blocs 2 et 3 (registre de routage modèle/skill, outil Pi « Demander à Jev », compactage par changement de tâche) : chantiers dédiés ultérieurs s'appuyant sur les frontières posées ici.
- Création de profils dans les dépôts projets existants : déploiement pilote après livraison Core.

## Constraints

- **Séparation autorité / déclaration :** `additionalProperties: false` dans les schémas et rejet fail-closed de toute clé d'autorité, permission, budget ou commande dans Git.
- **Compatibilité ascendante :** les 6 identifiants historiques de `shipglows_app` sont préservés à l'identique.
- **Sobriété Jev :** plafond strict à 12 actions actives par projet (recommandé 6–10), max 3 actions custom, textes courts et bornés.
- **Budget de contexte Core :** `skills/references/jev-growth-governance.md` est une feuille chargée uniquement à la demande, sans impact sur le chargement par défaut des skills.
- **Zéro dépendance externe :** le validateur Core utilise uniquement la bibliothèque standard Python.
- **SLI / SLO / SLA :** `None, because` Core fournit uniquement des contrats déclaratifs, schémas et un validateur statique ; les budgets temps réel appartiennent au runtime `shipglows_app`.

## Dependencies

- Runtime: Python 3 (stdlib uniquement) pour `tools/validate_jev_growth_profile.py`.
- Document contracts: `canonical-paths.md` (2.8.0), `canonical-project-governance-placement.md` (1.3.0), `shipglows-data-project-umbrella-documentation-architecture.md` (1.0.5), `project-lifecycle-checklist-operating-model.md` (1.0.3).
- Metadata gaps: `None`.

## Invariants

- Un dépôt Git ne peut jamais élever l'autonomie d'exécution d'une action ni affaiblir un garde-fou destructif ou un plancher de sévérité.
- Chaque mini-action pointe vers un skill public canonique ou une usine déclarée, sans dupliquer la logique des skills.
- Le nombre total d'actions actives par projet ne dépasse jamais 12 (et 3 custom max).
- Les dépôts publics ne contiennent jamais de profil `private_only` ni de secret.
- Un projet sans `jev-growth-profile.json` retombe proprement sur le socle par défaut en mode suggestion.
- Les futurs Blocs 2 et 3 respectent les mêmes invariants : Jev filtre, oriente ou pré-contrôle sans jamais détenir d'autorité humaine ni d'accès non filtré aux secrets.
- Protected executable law & proof boundary: `tools/validate_jev_growth_profile.py` et `tools/test_jev_growth_profile.py` vérifient mécaniquement toutes les règles déclaratives et anti-escalade ; l'exécution Jev en production reste du ressort du chantier `shipglows_app`.

## Links & Consequences

- Upstream systems: gouvernance projet (`shipglows_data/business/`), historique d'audits (`shipglows_data/workflow/audits/`), skills métier (`sg-content`, `sg-seo`, `sg-marketing`, `sg-experience`, `sg-planning`, `sg-engineering`, `sg-bug`, `sg-maintenance`, `sg-private`).
- Downstream systems: futur chantier `shipglows_app` (passerelle Jev avec type `score`, unification emails + signaux + futures sources, lecteur de profil Git + overlay privé, projection Vision CEO), futurs chantiers Core/App Blocs 2 et 3, `sg-docs` / `sg-init`.
- Cross-cutting checks: anti-injection, non-escalade de privilèges, isolation public/privé, budget de chargement des skills Core.

## Documentation Coherence

- `skills/references/canonical-project-governance-placement.md` officialise `shipglows_data/business/jev-growth-profile.json`.
- `skills/references/jev-growth-governance.md` documente la doctrine des 3 blocs, le placement, la fraîcheur et l'isolation public/privé.
- `templates/jev_growth_profile.json` fournit le modèle de démarrage.

## Edge Cases

- **App naissante vs app mature :** les axes non pertinents sont marqués `not_applicable` et les actions inutiles (ex. `directory_update`, `seo_opportunity`) restent désactivées.
- **Profil périmé :** `next_review` dépassé retourne un statut `stale` explicite sans couper le filtrage.
- **Collision d'ID custom :** toute action custom réutilisant un ID socle est rejetée.
- **Tentative d'escalade dans Git :** toute clé `autonomy`, `regime`, `auto_launch`, `permissions`, `budget`, `command`, etc. est rejetée en erreur bloquante.
- **Dépôt public avec marqueur privé ou secret :** rejet bloquant en validation mode `--public-repo`.
- **Proposition d'évolution par un agent :** autorisée comme proposition/diff sur le profil déclaratif, toujours soumise à validation humaine et sans aucun effet sur l'autonomie hors Git.

## Implementation Tasks

- [x] Task 1 (Cadrage 3 blocs & validation Diane): Enrichir la spec avec l'architecture unifiée 3 blocs (multi-sources + scoring composite, routage, outil agent) et passer la spec en `ready`.
  - File: `shipglows_data/workflow/specs/jev-growth-governance-and-project-focus-contract.md`
  - Action: Spec passée en `ready` suite aux arbitrages validés par Diane le 2026-12-27.
  - User story link: Fixer une architecture Core prête pour tous les usages Jev.
  - Depends on: `None`
  - Validate with: Accord explicite de Diane.
  - Notes: Validé.
- [x] Task 2 (Catalogue socle & schémas JSON Bloc 1): Créer le catalogue v1 (9 actions + 4 axes de scoring + familles de sources) et les deux schémas JSON stricts.
  - File: `skills/references/jev-growth-actions-catalog.v1.json`, `skills/references/schemas/jev-growth-actions-catalog-v1.schema.json`, `skills/references/schemas/jev-growth-profile-v1.schema.json`
  - Action: Créer les fichiers canoniques avec `additionalProperties: false` et plafonds stricts.
  - User story link: Unifier et rendre éditable le socle growth multi-sources.
  - Depends on: Task 1
  - Validate with: `tools/validate_jev_growth_profile.py` (sur demande ou avant push).
  - Notes: Livré.
- [x] Task 3 (Modèle projet & doctrine de gouvernance): Créer le template projet, la référence concise et mettre à jour `canonical-project-governance-placement.md`.
  - File: `templates/jev_growth_profile.json`, `skills/references/jev-growth-governance.md`, `skills/references/canonical-project-governance-placement.md`
  - Action: Documenter le placement, la fraîcheur, la séparation public/privé et les frontières des 3 blocs sans impacter le chargement par défaut des skills.
  - User story link: Permettre le déploiement sur chaque dépôt Git projet.
  - Depends on: Task 2
  - Validate with: Revue de cohérence documentaire.
  - Notes: Livré.
- [x] Task 4 (Validateur fail-closed & tests contractuels): Créer le validateur stdlib Python et ses tests unitaires couvrant le catalogue, le template, des profils à maturités variées et tous les rejets fail-closed.
  - File: `tools/validate_jev_growth_profile.py`, `tools/test_jev_growth_profile.py`
  - Action: Implémenter la validation complète (schéma, clés d'autorité interdites, secrets, plafonds, collisions, visibilité, fraîcheur).
  - User story link: Garantir la fiabilité et la sécurité des profils Git avant branchement applicatif.
  - Depends on: Task 3
  - Validate with: Tests unitaires ciblés lorsque demandés ou avant push.
  - Notes: Livré ; le branchement runtime côté `shipglows_app` fera l'objet d'un chantier dédié dans `shipglows_app`.
