---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-09"
updated: "2026-12-09"
status: reviewed
source_skill: sg-docs
scope: "parallel-eval-harness-decisions-mcp2-watch"
owner: "Diane"
confidence: medium
risk_level: low
security_impact: yes
docs_impact: yes
linked_systems:
  - "tools/shipglows_parallel.py"
  - "shipglows_data/technical/parallel-web-search-cli.md"
  - "shipglows_data/workflow/BACKLOG.md"
depends_on: []
supersedes: []
evidence:
  - "Parallel emails reviewed on 2026-12-09: Parallel MCP 2.0 is live (2026-11-05), Everything Parallel shipped in October (2026-11-07), Introducing Parallel for Startups (2026-11-13), Open-sourcing our eval harness (2026-11-18), Introducing Parallel for Healthcare (2026-11-19)."
  - "Official docs fetched on 2026-12-09 via shipglows-fetch: https://parallel.ai/mcp, https://docs.parallel.ai/integrations/mcp/installation, and https://docs.parallel.ai/resources/eu-data-residency."
  - "Active MCP agent configs migrated on 2026-12-09 to https://mcp.parallel.ai/mcp (free tier, unauthenticated); shipglows-parallel updated for fail-closed --eu / SHIPGLOWS_PARALLEL_REGION=eu routing."
next_review: "2027-03-09"
next_step: "After claiming Parallel for Startups credits ($250), decide whether to switch MCP clients from free tier to ?login / Bearer auth and evaluate parallel-search-evals on a custom ShipGlows/ContentGlows benchmark suite."
---

# Veille stack — Parallel MCP 2.0, Eval Harness, Decisions API et Résidence UE

Veille issue des annonces officielles Parallel Web Systems reçues dans Gmail et confrontée à la documentation officielle le 9 décembre 2026.

## 1. Parallel MCP 2.0 unifié (`https://mcp.parallel.ai/mcp`)

- **Nouveautés** : serveur Streamable HTTP unique exposant `web_search`, `web_fetch`, `web_decisions` (réponse typée oui/non/score sourcée sur le web en direct), `image_search` (`fast` sans clé), `find_verticals`, `search_vertical`, et `web_research` (après connexion).
- **Décision appliquée** : les configurations agents locales (T3 Code, Claude Code CLI, Codex CLI, Gemini CLI et catalogue `dotfiles/mcp/mcp-servers.json`) pointent désormais sur `https://mcp.parallel.ai/mcp` en mode **gratuit sans clé API ni `?login`**, tant que le compte Parallel de Diane reste à sec (`HTTP 402` sur `shipglows-parallel`).
- **Suite après crédits** : une fois les 250 $ *Parallel for Startups* obtenus sur `parallel.ai/startups`, possibilité de basculer vers `?login` ou `Authorization: Bearer` (Doppler `dotfiles/dev`) pour débloquer `web_research` et les quotas étendus (600 req/min). Note : l'ancien connecteur distant `claude.ai Parallel Search` dans `claude.ai` reste géré côté interface web Claude.

## 2. Banc d'évaluation open-source (`parallel-search-evals`) & Decisions API

- **Dépôt** : `https://github.com/parallel-web/parallel-search-evals` (annoncé le 2026-11-18).
- **Apports techniques utiles pour nos evals d'agents** :
  - adaptateurs natifs par fournisseur (OpenRouter, OpenAI, Anthropic, Google) conservant *tool calling* et protocoles de raisonnement ;
  - comparaison systématique avec/sans outils (`baseline` vs modes de recherche), budget fixe d'appels outils, suivi du coût par appel et reprise après coupure réseau ;
  - prise en charge de suites de questions et grilles de notation personnalisées (+ *agent skill* inclus pour exécution par Claude Code / Codex).
- **Decisions API** (`web_decisions` dans MCP 2.0 / OpenRouter `parallel/decisions-fast`) : piste légère pour les tâches de qualification ou triage qui attendent un score, un choix ou une probabilité sourcée plutôt qu'un long rapport.

## 3. Résidence de données UE (`eu.parallel.ai`) — prérequis Enterprise vérifié

- **Constat documentaire (`https://docs.parallel.ai/resources/eu-data-residency`)** : le point d'accès européen offre la zéro-rétention sur `POST /v1/search` (`mode="basic"` uniquement, ≤ 20 résultats sur l'index UE sans fetch temps réel) et `POST /v1/extract` (≤ 20 URLs ; `fetch_policy.timeout_seconds=0` pour cache seul), mais **requiert un contrat Enterprise + DPA** (indisponible en offre *self-serve*).
- **Garde-fou implémenté dans `shipglows-parallel`** : ajout de `--eu` et `SHIPGLOWS_PARALLEL_REGION=eu` avec liste blanche stricte (`api.parallel.ai` vs `eu.parallel.ai`, pas d'URL arbitraire) et refus *fail-closed* si un mode différent de `basic`, > 20 résultats ou `research` / `monitor` sont demandés.

## 4. Index Santé / PubMed (*Parallel for Healthcare*)

- **Intérêt** : amélioration incluse d'office dans l'API (PubMed, ClinicalTrials.gov, FDA/CMS).
- **Positionnement Claiire** : complément utile pour la recherche web générale, mais **ne remplace jamais le MCP `consensus`** qui reste la source scientifique prioritaire obligatoire pour tout contenu Claiire.
