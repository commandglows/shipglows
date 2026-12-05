---
artifact: playbook
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: ShipGlows
created: "2026-07-28"
updated: "2026-12-05"
status: draft
source_skill: 001-sg-build
scope: production-health-and-operations
owner: ShipGlows
confidence: medium
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/checklists/production-health-and-operations-checklist.md
  - skills/references/sla-slo-sli-quality-gates.md
depends_on: []
supersedes: []
evidence: ["Initial transversal production master"]
next_step: "/405-sg-prod verify production health for a governed project"
---

# Playbook — Production : santé et opérations

## Purpose

Vérifier la vérité de l’environnement de production, sa santé, son observabilité et sa capacité de récupération.

## Applicability

Tout site, application, API, worker ou intégration déployé et accessible par des utilisateurs ou systèmes externes.

## Inputs

Cible de déploiement, URL/endpoint, logs, SLIs réels (disponibilité, latence `p95`/`p99`, taux d’erreur), SLOs internes et éventuels SLAs déclarés (y compris délais de réponse/correction par sévérité), alertes, dépendances, sauvegardes et contacts d’escalade.

## Execution Order

1. Identifier la cible et le périmètre réellement déployé.
2. Vérifier disponibilité, routes critiques et dépendances.
3. Mesurer les SLIs réels (disponibilité, `p95`/`p99`, taux d’erreur), logs et alertes ; comparer aux SLOs internes et SLAs déclarés (`skills/references/sla-slo-sli-quality-gates.md`).
4. Vérifier sauvegarde, rollback, propriétaires et actions de remédiation en cas de budget d’erreur épuisé ou de dépassement SLA.
5. Documenter les écarts (en distinguant `sla=undeclared` d’un dépassement) et planifier la prochaine revue.

## Decision Gates

- La vérité de production doit être prouvée sur la cible réelle.
- Une alerte ou un seuil SLO/SLA sans propriétaire, action de remédiation ou runbook est incomplet.
- Un dépassement de SLA déclaré bloque la validation propre ou déclenche le rollback/correctif approuvé ; ne jamais inventer de SLA contractuel.
- Une restauration non testée reste une hypothèse.

## Outputs

Rapport de santé, preuves runtime, comparaison SLI/SLO/SLA, findings et actions de remédiation routés, état de récupération et prochaine revue.

## Linked Checklists

- `../checklists/production-health-and-operations-checklist.md`

## Failure Modes

Vérification uniquement en local, logs absents, alerte silencieuse, SLI réduit à une moyenne sans `p95`/`p99`, SLA confondu avec SLO ou inventé sans source, rollback théorique ou dépendance critique non déclarée.
