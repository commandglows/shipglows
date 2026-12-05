---
artifact: playbook
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: ShipGlows
created: "2026-07-28"
updated: "2026-12-05"
status: draft
source_skill: 001-sg-build
scope: performance-project-readiness-and-monitoring
owner: ShipGlows
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/checklists/performance-project-readiness-and-monitoring-checklist.md
  - skills/references/sla-slo-sli-quality-gates.md
depends_on: []
supersedes: []
evidence: ["Initial transversal performance master"]
next_step: "/010-sg-technical audit performance for a governed project"
---

# Playbook — Performance projet : readiness et monitoring

## Purpose

Mesurer la performance utile au projet, fixer des budgets, corriger les régressions et conserver des preuves comparables.

## Applicability

Sites, applications, APIs et parcours dont la vitesse, la consommation de ressources ou la stabilité influencent l’expérience ou le coût.

## Inputs

Surfaces et parcours prioritaires, appareils, profils de build (`profile` / `hosted` / `production`) et réseaux cibles, métriques SLIs (`p95`/`p99`, débit, taux d’erreur, budgets client), objectifs internes (SLO), éventuels engagements (SLA), baseline figée et accès aux environnements.

## Execution Order

1. Déclarer périmètre, parcours et conditions de mesure reproductibles (sans comparer debug et profile/hosted).
2. Capturer une baseline figée à partir de la médiane d’au moins 3 mesures comparables.
3. Séparer et définir SLIs mesurés, SLOs internes (plus stricts, avec budget d’erreur) et éventuels SLAs déclarés + actions de remédiation (`skills/references/sla-slo-sli-quality-gates.md`).
4. Identifier les goulots (latence de queue `p95`/`p99`, charge maximale/saturation, taux d’erreur) et prioriser les corrections.
5. Re-mesurer avant/après par médiane d’au moins 3 mesures sous conditions identiques.
6. Planifier le contrôle récurrent (local ou CI manuelle) et archiver la preuve.

## Decision Gates

- Une comparaison sans conditions identiques ou sur une seule mesure bruitée est insuffisante.
- Une moyenne ne peut jamais masquer une dérive `p95`/`p99` ou un pic d’erreurs sous charge.
- Un dépassement de SLO ouvre/escalade une tâche technique ; un dépassement de SLA déclaré bloque la livraison ou déclenche la remédiation prévue (ne jamais inventer de SLA contractuel).
- Une métrique indisponible reste `needs_review`, jamais un pass implicite.

## Outputs

Baseline figée (médiane `n>=3`), mesures avant/après, grille SLI/SLO/SLA, quality gates (`p95`/`p99`, charge, erreur), findings et remédiations routés, exception documentée et prochaine date de revue.

## Linked Checklists

- `../checklists/performance-project-readiness-and-monitoring-checklist.md`

## Failure Modes

Métriques non reproductibles ou issues d’une seule passe, moyenne utilisée à la place des quantiles `p95`/`p99`, SLA inventé sans base, absence d’action corrective sur dépassement, optimisation d’un écran non représentatif, ou conclusion basée uniquement sur un score synthétique.
