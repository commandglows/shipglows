---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.8.3"
project: "ShipGlows"
created: "2026-04-25"
updated: "2026-11-22"
status: draft
source_skill: manual
scope: "agent-entrypoint"
owner: "unknown"
confidence: "high"
risk_level: "low"
security_impact: "none"
docs_impact: "yes"
linked_systems: ["CLAUDE.md", "shipglows_data/technical/context.md", "shipglows_data/technical/context-function-tree.md", "shipglows_data/editorial/content-map.md", "README.md", "shipglows_data/technical/", "shipglows_data/technical/code-docs-map.md", "shipglows_data/technical/blacksmith.md", "skills/references/canonical-paths.md", "shipglows_data/business/project-competitors-and-inspirations.md", "shipglows_data/business/affiliate-programs.md", "skills/references/app-blueprints.md", "skills/app-blueprints/README.md"]
depends_on: []
supersedes: []
evidence: ["Repository structure and active context docs", "shipglows_data/editorial/content-map.md added as the content routing artifact", "Canonical path resolution added for ShipGlows-owned tools and references", "Technical documentation layer added for code-proximate agent routing", "Blacksmith CI/SSH Access routing added for APK build and log debugging.", "Business registries added for project competitors/inspirations and affiliate programs.", "App blueprints system added: app-blueprints.md contract, flutter-crud-content blueprint from ContentGlowz, Blueprint Gate in 001-sg-build.", "Operator decision 2026-08-14: two-tier mutation approval keeps explicit consent while reducing ceremony for exact local routine reversible actions.", "Operator correction 2026-08-17: factual append-only additions of supplied public links to an exact internal register are directly authorized and do not prompt twice."]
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

External web research keeps its dedicated environment: use
`doppler run --project dotfiles --config dev -- shipglows-search "..."`, which
tries local SearXNG, then DeepSeek, then Firecrawl, then Parallel and lists matching Firecrawl Alexandria
structured sources (`alexandria_tools`; query them with `shipglows-alexandria find|run|papers|gov`), and `shipglows-fetch <url>` to read
a page, RSS/Atom feed, or YouTube video (Alexandria records first for routed URLs — registries, papers, trials, law, Reddit/X/LinkedIn posts — then plain HTTP, zero-cookie `yt-dlp` subtitles + optional Groq/OpenAI Whisper transcription, then agent-browser, then the local Crawl4AI browser for JavaScript pages);
`shipglows-scraping up` starts the free local stack; on exit 3 use the agent's native web search
(`skills/references/web-research-fallback.md`).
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
  - Sur le poste Windows de l'operatrice, la racine est `C:\Users\Diane\ShipGlows\shipglows` (canal `linked`, voir `%USERPROFILE%\.shipglows\development-channel.json`). La variable `SHIPGLOWS_ROOT` reste prioritaire ; ce chemin sert de repli documente, pas de substitut.
- Si la tache touche la creation d'une app ou l'utilisation du Blueprint Gate (consommation), lire `$SHIPGLOWS_ROOT/skills/references/app-blueprints.md` puis `$SHIPGLOWS_ROOT/skills/app-blueprints/README.md`; le Blueprint Gate appartient à `001-sg-build`.
- Si la tache touche l'extraction d'un blueprint depuis une app existante (creation/maintenance interne ShipGlows), lire `$SHIPGLOWS_ROOT/skills/references/app-blueprints.md` puis `$SHIPGLOWS_ROOT/skills/app-blueprints/README.md`; la creation d'un blueprint appartient à `900-shipglows-core build`.
- Si la tache touche le CLI principal, commencer par `cli/shipglows.sh`, `cli/lib.sh`, puis `shipglows_data/technical/context.md`.
- Si la tache touche le setup serveur ou Codex, lire `cli/install.sh`, `cli/config.sh`, puis `shipglows_data/technical/context.md`.
- Si la tache touche le bootstrap d'installation (`install-shipglows.sh`, `install-shipglows.ps1`, `local/install.sh`, runtime Python), lire `shipglows_data/technical/bootstrap-matrix.md`, puis `shipglows_data/technical/python-runtime-provisioning.md`.
- Si la tache touche les tunnels SSH locaux, lire `local/local.sh`, `local/dev-tunnel.sh`, puis `shipglows_data/technical/context-function-tree.md`.
- Si la tache touche Blacksmith, runners CI, Testboxes, logs CI, APK/AAB Android, SSH Access runner ou debugging de build GitHub Actions, lire `shipglows_data/technical/blacksmith.md`; pour une verification deploy/logs, router via `skills/405-sg-prod/SKILL.md`, et pour une release complete via `skills/004-sg-deploy/SKILL.md`.
- Si la tache touche les skills, lire `README.md`, `shipglows_data/workflow/playbooks/spec-driven-workflow.md`, puis les `skills/*/SKILL.md` concernes.
  - Si la tache touche une spec, son delta `ADDED/MODIFIED/REMOVED` ou sa cloture, lire `skills/references/capability-spec-delta.md`; les exigences en vigueur par capacite sont dans `shipglows_data/workflow/specs/capabilities/`.
  - Si la tache touche la metadata des docs, lire `$SHIPGLOWS_ROOT/shipglows_data/technical/metadata-migration-guide.md`, `$SHIPGLOWS_ROOT/tools/shipglows_metadata_lint.py`, puis `$SHIPGLOWS_ROOT/skills/300-sg-docs/SKILL.md`.
- Si la tache touche un code area mappe, lire `shipglows_data/technical/code-docs-map.md`, puis le doc primaire dans `shipglows_data/technical/`. `AGENT.md` reste canonique; `AGENTS.md` ne doit etre qu'un symlink de compatibilite vers `AGENT.md`.
- Si la tache touche contenu, repurposing, blog, docs publiques, landing pages ou cocons semantiques, lire `shipglows_data/editorial/content-map.md`, puis `skills/007-sg-content/references/repurpose-playbook.md` si la demande transforme une source en contenu.
- Si la tache touche produit, audience, priorites ou scope, lire `shipglows_data/business/business.md`, `shipglows_data/business/product.md`, puis `shipglows_data/business/gtm.md` si la demande touche la promesse publique.
- Si la tache touche concurrents, alternatives, inspirations, references marche, differenciation ou anti-patterns par projet, lire `shipglows_data/business/project-competitors-and-inspirations.md`, puis `shipglows_data/business/gtm.md`.
- Si la tache touche affiliation, referral, sponsorship, partner programs, liens remuneres ou disclosure commerciale, lire `shipglows_data/business/affiliate-programs.md`, puis `shipglows_data/business/gtm.md`.
- Si la tache touche architecture ou conventions techniques, lire `shipglows_data/technical/architecture.md`, `shipglows_data/technical/guidelines.md`, puis `shipglows_data/technical/context.md`.

## Context Docs

- `CLAUDE.md`: contraintes minimales non deductibles du code (poste Windows, sessions gerees, pointeurs "Avant de modifier X, lire Y").
- `shipglows_data/technical/context.md`: architecture, entry points, flux, hotspots, invariants, ou modifier quoi.
- `shipglows_data/technical/context-function-tree.md`: arbre de fonctions des scripts principaux.
- `shipglows_data/editorial/content-map.md`: surfaces de contenu, pages piliers, cocons semantiques, destinations de repurposing.
- `shipglows_data/workflow/playbooks/spec-driven-workflow.md`: doctrine de travail spec-first et artefacts.
- `shipglows_data/technical/metadata-migration-guide.md`: doctrine de migration frontmatter.
- `shipglows_data/technical/README.md`: index interne des docs techniques proches du code.
- `shipglows_data/technical/code-docs-map.md`: map code -> docs, validations et triggers de mise a jour.
- `shipglows_data/technical/blacksmith.md`: Blacksmith CI, APK builds, logs, Run History, Metrics, SSH Access, Testboxes.
- `shipglows_data/business/business.md`: contrat business.
- `shipglows_data/business/product.md`: contrat produit.
- `shipglows_data/branding/branding.md`: contrat de marque.
- `shipglows_data/business/gtm.md`: contrat de promesse publique et de distribution.
- `shipglows_data/business/project-competitors-and-inspirations.md`: registre des concurrents, alternatives, inspirations et anti-patterns par projet.
- `shipglows_data/business/affiliate-programs.md`: registre des programmes d'affiliation, referral, partner et disclosure par projet.
- `shipglows_data/technical/architecture.md`: contrat de structure technique.
- `shipglows_data/technical/guidelines.md`: conventions techniques et de contribution.
- `skills/references/app-blueprints.md`: systeme de blueprints (squelettes de specs globales pour archetypes d'applications). Lire avant `001-sg-build` pour toute creation d'app.
- `skills/app-blueprints/`: catalogue des blueprints disponibles, indexes dans `README.md`.

## Rules

- Avant toute mutation intentionnelle, lire `skills/references/mutation-plan-approval.md`, utiliser `🧭 VALIDATION RAPIDE` uniquement si tous ses critères cumulatifs sont établis, sinon présenter `🧭 PLAN À VALIDER`, puis attendre une approbation explicite donnée après le message. La demande initiale ne vaut pas approbation; `git push` reste toujours soumis au plan complet.
- Exception directe : une demande explicite d'ajout factuel, local et append-only de liens publics fournis par l'opérateur dans un registre interne exact est déjà l'autorisation; elle ne déclenche pas une seconde demande d'approbation. Toute analyse, claim, réécriture, cible ambiguë ou autre effet conserve la règle générale.
- Ne pas lire tout le repo avant d'identifier la zone utile.
- Sur hote Linux ARM64 (`aarch64`/`arm64`), ne pas lancer de build Android release local: pas de `flutter build apk --release`, `flutter build appbundle --release`, `./gradlew assembleRelease` ou `./gradlew bundleRelease`; router les APK/AAB vers Blacksmith ou une CI Linux x64. Localement, limiter Flutter a `flutter analyze`, `flutter test` et `flutter build web --release`.
- Utiliser `shipglows_data/technical/context.md` comme index, pas comme verite absolue.
- Si `shipglows_data/technical/context.md` et le code divergent, le code gagne et la doc doit etre corrigee.
- Pour une tache locale, lire seulement la doc specialisee necessaire.
- Pour une tache ambigue ou transverse, lire `shipglows_data/technical/context.md` avant de parcourir le code.
