---
artifact: playbook
metadata_schema_version: "1.0"
artifact_version: "0.4.0"
project: ShipGlows
created: "2026-07-28"
updated: "2026-12-06"
status: draft
source_skill: 001-sg-build
scope: maintenance-freshness-and-dependency-operations
owner: ShipGlows
confidence: medium
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/checklists/maintenance-freshness-and-dependency-operations-checklist.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/sla-slo-sli-quality-gates.md
  - skills/references/owasp-application-security-awareness.md
  - tools/security_pattern_probe.py
depends_on: []
supersedes: []
evidence: ["Initial transversal maintenance master"]
next_step: "/002-sg-maintain review maintenance for a governed project"
---

# Playbook — Maintenance : fraîcheur et upkeep

## Purpose

Préserver dans le temps la sécurité, la santé, la documentation et la qualité d’un projet sans recréer sa checklist.

## Applicability

Tout projet actif, avec une cadence hebdomadaire, mensuelle, trimestrielle ou déclenchée par événement.

## Inputs

Dépendances, alertes, changements récents, incidents, délais de réponse/correction par sévérité (si SLA Dev déclaré) et dérives SLO/budget d’erreur (`skills/references/sla-slo-sli-quality-gates.md`), documentation, sauvegardes, contrôles de sécurité et propriétaires.

## Execution Order

1. Ouvrir la revue selon la cadence et le cycle.
2. Contrôler dépendances, sécurité (`skills/references/owasp-application-security-awareness.md` et `tools/security_pattern_probe.py scan`, incluant l’hygiène chaîne d’approvisionnement : GitLeaks, délai d’âge minimal des dépendances, cloisonnement des secrets/clés SSH CI et épinglage MCP), production, dérives SLO/SLA (sans inventer de SLA contractuel), hygiène périodique du code mort et élagage signal/bruit de la suite de tests (`skills/references/code-and-test-tidy-playbook.md`), contenu et documentation applicables.
3. Classer les écarts et créer uniquement les follow-ups nécessaires.
4. Vérifier les corrections et archiver les preuves.
5. Créer le prochain cycle sans modifier l’historique.

## Decision Gates

- Une routine récurrente reste active après sa complétion.
- Un changement de cadence ne réécrit pas les cycles historiques.
- Les suivis techniques, éditoriaux et incidents restent dans leurs trackers respectifs.
- Toute dérive récurrente de SLO ou dépassement de délai Dev/Perf déclaré déclenche une action de remédiation routée, sans inventer d’engagement contractuel absent du projet.

## Outputs

Instance clôturée, preuves, revue SLO/SLA (si applicable), tâches/follow-ups routés, exceptions et prochaine occurrence.

## Linked Checklists

- `../checklists/maintenance-freshness-and-dependency-operations-checklist.md`

## Failure Modes

Checklist réinitialisée, dépendance ignorée, dérive SLO ou retard P0/P1 silencieusement reconduit d’un cycle à l’autre, documentation périmée, tâche dupliquée ou routine clôturée définitivement après un seul passage.
