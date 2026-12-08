---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-08"
updated: "2026-12-08"
status: reviewed
source_skill: sg-docs
scope: "google-play-april-2027-adaptive-permissions-watch"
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
  - "Mail Google Play Newsletter de novembre reçu le 2026-11-27 (ID 1a21eec5aec79e1e)."
  - "Audit local du 2026-12-08 sur les 8 manifestes Android Flutter (commandglows, contentglows, dreamglows, replayglows, nococaine, beatglows, shipglows_app, claiire) : tous propres."
next_review: "2027-01-15"
next_step: "Intégrer la vérification adaptative grands écrans, pliables et redimensionnement dans la checklist pré-release Android (sg-release / sg-design) avant mars 2027."
---

# Veille stack — Google Play (échéance avril 2027 et permissions)

Note de veille technique issue du tri Gmail (aucune modification applicative immédiate).

## Constat sur nos dépôts (audit du 2026-12-08)

- **8 `AndroidManifest.xml` Flutter contrôlés** (`commandglows`, `contentglows`, `dreamglows`, `replayglows`, `nococaine`, `beatglows`, `shipglows_app`, `claiire`) : **tous propres**.
- Aucun verrouillage d'orientation détecté.
- Aucune permission sensible `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `READ_SMS` ou `READ_CALL_LOG`.

## Points clés de la newsletter Google Play

- **Exigences de qualité adaptative (avril 2027)** : prise en charge obligatoire de toutes les tailles d'écran (dont grands écrans, tablettes et pliables, redimensionnement et affichage adaptatif) pour les applications ; exigences grands écrans et pliables également applicables aux jeux.
- **Principe de moindre privilège (localisation)** : demander uniquement le niveau d'accès à la position strictement nécessaire à la fonctionnalité.
- **Permissions SMS et journal d'appels (`SMS` / `Call Log`)** : rappels stricts de conformité et justification d'usage avant toute soumission Play Store.

## Action différée

- Intégrer la vérification des mises en page grands écrans, pliables et du redimensionnement dans la checklist pré-release Android (`sg-release` / `sg-design`) avant mars 2027 (échéance Google Play d'avril 2027).
