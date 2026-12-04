---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.9.0"
project: "ShipGlows"
created: "2026-04-25"
updated: "2026-12-04"
status: draft
source_skill: manual
scope: "agent-entrypoint"
owner: "unknown"
confidence: "high"
risk_level: "low"
security_impact: "none"
docs_impact: "yes"
linked_systems: ["shipglows_data/technical/agent-entry-reference.md", "CLAUDE.md", "shipglows_data/technical/context.md", "shipglows_data/technical/context-function-tree.md", "shipglows_data/editorial/content-map.md", "README.md", "shipglows_data/technical/", "shipglows_data/technical/code-docs-map.md", "shipglows_data/technical/blacksmith.md", "skills/references/canonical-paths.md", "shipglows_data/business/project-competitors-and-inspirations.md", "shipglows_data/business/affiliate-programs.md", "skills/references/app-blueprints.md", "skills/app-blueprints/README.md"]
depends_on: []
supersedes: []
evidence: ["Compaction 2026-12-04: per-task routes, the context document catalog and the web research environment moved verbatim to shipglows_data/technical/agent-entry-reference.md; the evidence history moved there too."]
next_step: "/sg-docs update AGENT.md"
---

# AGENT

## Role

Ce fichier est le point d'entree rapide pour un agent qui arrive dans le repo. Il ne doit pas dupliquer toute la doc. Il doit diriger vers le bon contexte le plus vite possible.

## Read Order

### Project execution: Doppler NONE

Explicit operator decision, 2026-10-07: build, test and launch this ShipGlows CLI
project directly, without Doppler. Do not create, select or borrow a Doppler
configuration to execute this project. This overrides the general Doppler
build/run instruction for this repository. Be concise and preserve unrelated work.

Recherche web (`shipglows-search`, `shipglows-fetch`) : environnement dédié, détail dans `shipglows_data/technical/agent-entry-reference.md#web-research-environment` (lire avant toute recherche web ou lecture de page).
That research-only configuration does not apply to project execution.

### Context routing

1. Lire `CLAUDE.md` pour les contraintes du repo.
2. Lire `shipglows_data/technical/context.md` pour la carte operative du projet.
3. Lire `shipglows_data/technical/context-function-tree.md` si la tache touche les scripts Bash principaux ou `lib.sh`.
4. Lire `shipglows_data/technical/code-docs-map.md` si la tache touche du code, un outil, une skill, un template, le site public ou la documentation technique.
5. Lire `shipglows_data/editorial/content-map.md` si la tache touche contenu, repurposing, blog, docs publiques, landing pages, FAQ ou cocons semantiques.
6. Lire `README.md` pour la vue d'ensemble publique et les workflows officiels.

## Route By Task

  - Pour tout fichier interne ShipGlows, resoudre depuis `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}`. Cela inclut `skills/`, `skills/references/`, `templates/`, `tools/`, `shipglows_data/workflow/playbooks/spec-driven-workflow.md` et `shipglows_data/technical/metadata-migration-guide.md`. Le repo courant ne sert de racine que pour les artefacts et le code du projet audite ou modifie.
- Routes par tâche détaillées (skills, CLI, CI/Blacksmith, blueprints, docs, contenu, business, architecture) : `shipglows_data/technical/agent-entry-reference.md#route-by-task` (lire quand le type de tâche n'est pas clair ou qu'une route spécifique s'applique).

## Context Docs

- Catalogue des documents de contexte (rôle de chaque doc) : `shipglows_data/technical/agent-entry-reference.md#context-docs` (lire quand il faut choisir un document de contexte précis).

## Rules

- Avant toute mutation intentionnelle, lire `skills/references/mutation-plan-approval.md`, utiliser `🧭 VALIDATION RAPIDE` uniquement si tous ses critères cumulatifs sont établis, sinon présenter `🧭 PLAN À VALIDER`, puis attendre une approbation explicite donnée après le message. La demande initiale ne vaut pas approbation; `git push` reste toujours soumis au plan complet.
- Exception directe : une demande explicite d'ajout factuel, local et append-only de liens publics fournis par l'opérateur dans un registre interne exact est déjà l'autorisation; elle ne déclenche pas une seconde demande d'approbation. Toute analyse, claim, réécriture, cible ambiguë ou autre effet conserve la règle générale.
- Ne pas lire tout le repo avant d'identifier la zone utile.
- Sur hote Linux ARM64 (`aarch64`/`arm64`), ne pas lancer de build Android release local: pas de `flutter build apk --release`, `flutter build appbundle --release`, `./gradlew assembleRelease` ou `./gradlew bundleRelease`; router les APK/AAB vers Blacksmith ou une CI Linux x64. Localement, limiter Flutter a `flutter analyze`, `flutter test` et `flutter build web --release`.
- Utiliser `shipglows_data/technical/context.md` comme index, pas comme verite absolue.
- Si `shipglows_data/technical/context.md` et le code divergent, le code gagne et la doc doit etre corrigee.
- Pour une tache locale, lire seulement la doc specialisee necessaire.
- Pour une tache ambigue ou transverse, lire `shipglows_data/technical/context.md` avant de parcourir le code.
