---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-09"
updated: "2026-12-09"
status: reviewed
source_skill: sg-docs
scope: "blacksmith-proof-webmcp-agent-readiness-watch"
owner: "Diane"
confidence: medium
risk_level: low
security_impact: no
docs_impact: yes
linked_systems:
  - "shipglows_data/workflow/BACKLOG.md"
depends_on: []
supersedes: []
evidence:
  - "Mail Kenny from Blacksmith 'Proof is generally available' reçu le 2026-12-09 (ID 1a25b6990eb46346)."
  - "Mail DeepLearning.AI 'Make your web apps easier for AI agents to use' reçu le 2026-12-09 (ID 1a25bbe6c6438b4b)."
next_review: "2027-02-01"
next_step: "Évaluer sur demande explicite un essai manuel de Blacksmith Proof (sous plafond mensuel) et un audit WebMCP / agent-readiness sur une surface web publique."
---

# Veille stack — Blacksmith Proof (GA) et WebMCP / Agent-Readiness

Note de veille technique issue du tri Gmail (aucune modification applicative ou CI immédiate). Les éléments ci-dessous proviennent uniquement des mails éditeurs reçus le 9 décembre 2026 (les pages de documentation liées n'ont pas encore été auditées en détail).

## 1. Blacksmith Proof (Disponibilité générale)

- **Source mail** : Kenny from Blacksmith (`1a25b6990eb46346`, 2026-12-09).
- **Proposition** : exécution et vérification automatisée de PR (tests API, tests de charge, captures et vidéos UI) à partir d'un fichier `.blacksmith/PROOF.md`, avec publication des preuves avant merge.
- **Tarification annoncée** : facturation à l'usage (compute + tokens) avec plafond mensuel administrateur.
- **Garde-fou ShipGlows obligatoire** : la CI GitHub et Blacksmith reste **strictement manuelle** dans nos dépôts (aucun déclenchement automatique sur PR ou push sans accord explicite de Diane). Si Proof est évalué plus tard, ce devra être uniquement sur déclenchement manuel et avec plafond budgétaire vérifié.
- **Liens** :
  - `https://app.blacksmith.sh/proof`
  - `https://docs.blacksmith.sh/proof/pricing`

## 2. DeepLearning.AI — Adapting Web Applications for AI Agents (WebMCP / MCP Apps)

- **Source mail** : DeepLearning.AI (`1a25bbe6c6438b4b`, 2026-12-09), cours gratuit d'Assaf Elovic et Liad Yosef.
- **Sujets clés** :
  - Scoring d'« agent-readiness » d'un site ou d'une application web ;
  - **WebMCP** : exposition d'actions web comme outils structurés exploitables par des agents ;
  - **MCP Apps** : interfaces et workflows *human-in-the-loop*, catalogues IA et *agent skills* ;
  - Encadrement authentification et paiements côté agents.
- **Intérêt ShipGlows** : piste de veille produit pour mesurer et améliorer la compatibilité agents IA de nos surfaces web publiques (ex. ContentGlows, NoteFinderz, CommandGlows) lorsque le chantier sera priorisé.
- **Lien** :
  - `https://info.deeplearning.ai/make-your-web-apps-easier-for-ai-agents-to-use-1`
