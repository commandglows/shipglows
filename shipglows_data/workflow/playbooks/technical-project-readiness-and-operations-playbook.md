---
artifact: playbook
metadata_schema_version: "1.0"
artifact_version: "0.4.0"
project: ShipGlows
created: "2026-07-28"
updated: "2026-12-06"
status: draft
source_skill: 001-sg-build
scope: technical-project-readiness-and-operations
owner: ShipGlows
confidence: medium
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/checklists/technical-project-readiness-and-operations-checklist.md
  - skills/references/code-antipattern-audit-playbook.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/sla-slo-sli-quality-gates.md
  - tools/code_antipattern_probe.py
depends_on: []
supersedes: []
evidence: ["Initial transversal technical master"]
next_step: "/010-sg-technical audit technical readiness for a governed project"
---

# Playbook — Technique : readiness et opérations

## Purpose

Vérifier qu’un projet possède une base technique exploitable, documentée et maintenable avant son lancement.

## Applicability

Sites, applications, APIs et intégrations avant lancement, migration ou revue technique mensuelle.

## Inputs

Architecture, environnements, dépôt, dépendances, surfaces, déploiement, observabilité et propriétaires.

## Execution Order

1. Déclarer architecture, surfaces et environnements.
2. Vérifier build, tests, invariants exécutables / tests de propriétés proportionnels sur la logique critique (`skills/references/executable-invariants-and-property-testing.md`), hygiène code mort et signal/bruit des tests (`skills/references/code-and-test-tidy-playbook.md`, en évitant les timers réels fragiles et assertions redondantes avec le typage statique interne), dépendances, configuration et l’`Anti-Pattern & Risk Gate` (`skills/references/code-antipattern-audit-playbook.md` / `tools/code_antipattern_probe.py`).
3. Vérifier déploiement, routes critiques, intégrations et quality gates SLI/SLO/SLA applicables (`skills/references/sla-slo-sli-quality-gates.md`).
4. Vérifier documentation, observabilité, frontières de preuve (vérifié vs non vérifié) et récupération.
5. Router les écarts puis planifier le cycle suivant.

## Decision Gates

- Un environnement non déclaré reste `needs_review`.
- Un contrôle technique non prouvé ne peut pas être considéré comme vérifié ; toute preuve d’invariant ou de propriété déclare explicitement sa frontière vérifiée vs non vérifiée et ne doit jamais être affaiblie pour obtenir du vert.
- Les quality gates automatisés SLI/SLO/SLA restent locaux ou en CI manuelle sur les dépôts concernés, avec action de remédiation définie en cas de dépassement.
- Les contrôles spécialisés restent dans leurs propres masters : sécurité, SEO, performance et production.

## Outputs

État technique, preuves (incluant frontière de preuve et quality gates), findings routés, exceptions et prochaine revue.

## Linked Checklists

- `../checklists/technical-project-readiness-and-operations-checklist.md`

## Failure Modes

Configuration implicite, dépendance non suivie, build non reproductible, invariants métier/sécurité réduits à de la prose ou affaiblis, seuils de qualité absents ou non mesurés, documentation absente ou correction locale sans recontrôle.
