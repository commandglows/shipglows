---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-08"
updated: "2026-12-08"
status: reviewed
source_skill: sg-docs
scope: "agent-loop-harness-ecosystem-watch"
owner: "Diane"
confidence: medium
risk_level: low
security_impact: yes
docs_impact: yes
linked_systems:
  - "shipglows_data/workflow/BACKLOG.md"
depends_on: []
supersedes: []
evidence:
  - "Mails du 2026-12-02 : Unlearn (1a235fb773e034c8), Google Antigravity (1a238ebd46875b3e) et DeepLearning.AI (1a237b59e516211d)."
  - "Les métriques et affirmations citées proviennent des annonces éditeurs et n'ont pas été testées localement sur nos dépôts."
next_review: "2027-03-08"
next_step: "Confronter ces patterns aux contrats d'orchestration et de revue existants (ShipGlows / ShipGlows App) lors du prochain cycle d'évolution."
---

# Veille stack — Boucles d'agents, revue et harnais (Unlearn, Antigravity, DeepLearning.AI)

Synthèse des pistes techniques issues des mails du 2 décembre 2026 pour le framework ShipGlows et l'orchestration d'agents (aucune intégration immédiate).

## Unlearn — Patterns d'orchestration et de sûreté

- **Boucle d'agent événementielle sans polling** : attente passive sur événements/CI sans boucle de scrutation active (`https://unlearn.dev/tldrs/what-is-an-event-driven-agent-loop`).
- **Propriété explicite du code** : déclarer à l'agent qui possède quelles zones du code avant modification (`https://unlearn.dev/blog/tell-your-agent-who-owns-the-code`).
- **Audit des règles d'accès avant mise en production** : vérifier systématiquement les règles d'accès aux données d'une application construite avec l'IA avant l'arrivée d'utilisateurs réels (`https://unlearn.dev/blog/check-your-ai-built-app-s-access-rules-before-real-users-do`).
- **Pyramide de tests agentiques** : structuration des niveaux de vérification pour systèmes à agents (`https://unlearn.dev/tldrs/what-is-the-agentic-testing-pyramid`).
- **Détection d'agent silencieux / bloqué** : signaux et reprise quand un agent cesse de progresser sans échouer explicitement (`https://unlearn.dev/tldrs/why-your-agent-goes-quiet-when-its-stuck`).
- **Auto-revue vs revue à contexte neuf (*fresh-context review*)** : comparaison entre auto-correction dans le même contexte et relecture par un contexte vierge (`https://unlearn.dev/comparisons/self-review-vs-fresh-context-review`).

## Google Antigravity — Évolution plateforme

- Nouveautés annoncées : gamme Gemini 4 (`Hydrogen`, `Neon`, `Carbon`), mode `Orchestrator`, coordination multi-agents `/swarm`, écosystème de plugins, agents distants et workflows (`https://antigravity.google/docs/changelog`, `https://antigravity.google/blog/plugin-ecosystem-momentum`).

## DeepLearning.AI — Harnais d'agents

- Cours gratuit *Agent Harness Engineering* : garde-fous pour les clés API, gestion mémoire et OpenWorker Harness SDK (`https://bit.ly/4ttZ4WY`).
