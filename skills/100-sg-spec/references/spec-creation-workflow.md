---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "2.0.0"
project: ShipGlows
created: "2026-05-01"
updated: "2026-12-16"
status: active
source_skill: 100-sg-spec
scope: spec-creation-workflow-compatibility-index
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/100-sg-spec/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "Wave 6 replaced the monolithic workflow with direct leaf packs."
next_step: none
---

# Spec Creation Workflow — Compatibility Index

Do not load this index during execution. The activation contract directly selects:

- `spec-intake-and-investigation.md`
- `spec-contract-authoring.md`
- `spec-review-and-persistence.md`

**Rapport final :** — Résumer le résultat en langage courant. Présenter la décision dans un seul prompt T3 Code. Exemple de fiche uniquement sur demande explicite.

```text
🧱 CHANTIER (spec) : [titre]
🎯 VERDICT (HH:mm) : brouillon enregistré

[Résumé du contrat produit et des décisions encore ouvertes]

1. ✅ Continuer comme prévu — préparer le chantier pour l'implémentation.
2. 🧭 Réorienter — modifier le périmètre, les priorités ou une décision produit.
3. ⏸ Mettre en pause — conserver le brouillon pour plus tard.


```
