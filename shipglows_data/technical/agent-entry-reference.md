---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "1.7.0"
project: "ShipGlows"
created: "2026-12-04"
updated: "2026-12-28"
status: active
source_skill: manual
scope: "agent-entry-reference"
owner: "Diane"
confidence: "high"
risk_level: "medium"
security_impact: "yes"
docs_impact: "yes"
linked_systems: ["AGENT.md", "CLAUDE.md", "shipglows_data/technical/README.md", "shipglows_data/technical/code-docs-map.md", "shipglows_data/technical/context.md", "tools/doc_patch.py", "tools/normative_preservation_check.py"]
depends_on: []
supersedes: []
evidence: ["Repository structure and active context docs", "shipglows_data/editorial/content-map.md added as the content routing artifact", "Canonical path resolution added for ShipGlows-owned tools and references", "Technical documentation layer added for code-proximate agent routing", "Blacksmith CI/SSH Access routing added for APK build and log debugging.", "Business registries added for project competitors/inspirations and affiliate programs.", "App blueprints system added: app-blueprints.md contract, flutter-crud-content blueprint from ContentGlowz, Blueprint Gate in 001-sg-build.", "Operator decision 2026-08-14: two-tier mutation approval keeps explicit consent while reducing ceremony for exact local routine reversible actions.", "Operator correction 2026-08-17: factual append-only additions of supplied public links to an exact internal register are directly authorized and do not prompt twice.", "Compaction 2026-12-04: Route By Task, Context Docs and the web research environment moved verbatim from AGENT.md; AGENT.md keeps role, read order, approval, Git, build and Doppler NONE rules with pointers here.", "2026-12-06: Added routes for cli-agent-contract.md, security_pattern_probe.py, and Code & Test Suite Tidy Lane 5.", "2026-12-16: Switched Web Research Environment to free-first order (HTTP/local browser and free Alexandria indexes before paid Alexandria/DeepSeek/Firecrawl/Parallel fallback; quota-limited MCPs like Consensus on request/deliberate arbitration only).", "2026-12-27: Added routes for shared capabilities reuse gate (`shipglows capabilities`), consolidated direct audit indexing (`tools/audit_pass.py`), and Convex/Python engineering playbooks.", "2026-12-28: Added ai_code_slop routing alongside anti-pattern and adversarial review playbooks."]
next_review: "2027-06-27"
next_step: "/sg-docs technical audit"
---

# Agent Entry Reference

Détail sorti de `AGENT.md` lors de la compaction du 2026-12-04. `AGENT.md` garde les règles d'entrée (rôle, ordre de lecture, approbations, Git, builds, Doppler NONE) et renvoie ici par ancre. Lire une section sans charger le document : `python tools/doc_patch.py inspect shipglows_data/technical/agent-entry-reference.md --section <ancre>`.

## Route By Task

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
- Si la tache touche memoire par zone, graphe AST (`2.2`) ou verification d'impact pre-commit, lire `skills/references/zone-memory-and-impact-gate.md`, `shipglows_data/technical/native-code-context-graph.md`, et `shipglows_data/technical/codebase-mcp.md` (`zone_memory_lookup`, `precommit_impact_check`, `shipglows_data/memory/`).
- Si la tache touche une revue adversariale (`shipglows review`), l'analyse anti-patterns ou les résidus de code IA (`ai_code_slop` et guides anti-slop par langage), lire `skills/references/adversarial-code-review-playbook.md` et `skills/references/code-antipattern-audit-playbook.md`.
- Si la tache touche qualification de bug, securite OWASP, invariants/property testing ou seuils SLA/SLO, lire selon le besoin `skills/references/bug-validation-gate.md`, `skills/references/owasp-stack-vulnerability-class-checklist.md`, `skills/references/executable-invariants-and-property-testing.md`, et `skills/references/sla-slo-sli-quality-gates.md`.
- Si la tache touche inspection DOM/CSS live via Hoverify MCP ou navigateur gere, lire `skills/references/hoverify-mcp.md`, `local/scraping/README.md`, ou `skills/references/web-research-fallback.md`.
- Pour inspecter ou patcher proprement une doc ou resoudre une reference sans surcharger le contexte, utiliser `python tools/doc_patch.py inspect|apply` (`shipglows doc`) et `python tools/resource_resolver.py` (`shipglows resource`).
- Si la tache touche les harnais executables par surface d'application (`shipglows_data/workflow/verification/<surface>.md`) ou l'anti-triche verification/Atlas, lire `skills/references/app-verification-harness.md` (`python tools/shipglows_app_verify.py scaffold|validate|sync-check|audit-diff`).
- Si la tache touche la fidelite d'execution sur chantier long ou boucle `708-sg-blitz`/`709-sg-auto` (skips explicites, disjoncteur apres 2 echecs sur une meme hypothese, journal TSV), lire `skills/references/long-chantier-execution-fidelity.md` (`python tools/chantier_decision_log.py init|append|validate|summary`).
- Si la tache touche une revue croisee multi-modeles (`--cross-model`), une arene de conception lecture seule (*« arène »*, *« council »*) ou l'affectation de modeles par role, lire `skills/references/multi-model-council-and-arena.md` (`python tools/council_synthesis.py plan|synthesize`) et `skills/704-sg-model/references/model-routing.md`.
- Si la tache touche l'anti-slop editorial FR/EN ou la capitalisation post-chantier vers `shipglows_data/memory/`, lire `skills/references/editorial-anti-slop-contract.md` (`python tools/editorial_slop_probe.py scan|diff`) et `skills/references/post-chantier-zone-reflection.md` (`python -m tools.zone_memory reflect-candidates`).
- Si la tâche touche le contrat CLI unifié des agents (`--envelope`, `-Envelope`, `--exit-codes sysexits`, `shipglows schema|run|mcp|workflow`) ou ses évaluations hors ligne, lire `shipglows_data/technical/cli-agent-contract.md` et `tools/cli_agent_evals.py`.
- Si la tâche touche la sonde statique locale sécurité/supply-chain (schéma `1.1`, 19 classes OWASP, `--fail-on-incomplete`, empreintes `[fp:<hash>]`), lire `tools/security_pattern_probe.py` (`scan`/`diff`/`baseline`) et `skills/references/owasp-application-security-awareness.md`.
- Si la tâche touche le tri et nettoyage de code ou suites de tests (voie 5 `shipglows tidy code|tests`, signaux `flaky_timer_tests`/`type_redundant_tests`), lire `skills/references/code-and-test-tidy-playbook.md`.
- Si la tâche touche la réutilisation de briques partagées, l'impact inter-dépôts ou l'audit mécanique par type de package (`--kind critical_code|ui_interface|data_bank|contract_tooling`), utiliser `shipglows capabilities search|impact|audit` et lire `skills/references/shared-capabilities-reuse-gate.md`.
- Si la tâche touche l'indexation consolidée d'audits projet directs ou le suivi couverture partielle vs complète dans `shipglows_data/workflow/AUDIT_LOG.md`, lire `skills/references/audit-pass.md` (`python tools/audit_pass.py`).
- Si la tâche touche des conventions ou migrations Convex 1.52+ ou Python 3.15 / `uv` / Ruff, lire `skills/references/convex-engineering-playbook.md` et `skills/references/python-engineering-playbook.md`.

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

## Web Research Environment

External web research keeps its dedicated environment with free tools first: use
`doppler run --project dotfiles --config dev -- shipglows-search "..."`, which
tries local SearXNG first, then DeepSeek, then Firecrawl, then Parallel and lists matching Firecrawl Alexandria
structured sources (`alexandria_tools`); start scientific and US-law lookups with the free indexes `shipglows-alexandria papers|paper|gov` and free `shipglows-alexandria find` before paid `run`. Use `shipglows-fetch <url>` to read
a page, RSS/Atom feed, or YouTube video (free tiers first: plain HTTP, zero-cookie `yt-dlp` subtitles + optional Groq/OpenAI Whisper transcription, local `agent-browser`, local Crawl4AI, before paid Alexandria records for routed URLs or DeepSeek/Firecrawl/Parallel fallbacks; pass `--no-paid` to forbid paid tiers);
`shipglows-scraping up` starts the free local stack; for interactive browser proof or Kernel cloud browser sessions use `shipglows-browse` (`tools/shipglows_browse.py`), and for live DOM/CSS inspection on localhost use Hoverify MCP (`skills/references/hoverify-mcp.md`); reserve quota-limited MCPs like `consensus` for explicit operator requests or deliberate arbitration when free sources do not suffice; on exit 3 use the agent's native web search
(`skills/references/web-research-fallback.md`).
