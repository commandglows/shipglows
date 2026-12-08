---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-08"
updated: "2026-12-08"
status: reviewed
source_skill: sg-docs
scope: "agent-proactivity-github-token-security-watch"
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
  - "Mail Techmeme du 2026-11-28 (ID 1a21faa70e759fdd), archive web : https://us14.campaign-archive.com/?e=1e93bcc17f&u=94ccd3ae223561415b05892ab&id=e58e86c0a4."
next_review: "2027-03-08"
next_step: "Durcir la politique de portée minimale/rotation des jetons GitHub et les garde-fous anti-proactivité hors périmètre dans les règles d'orchestration (sg-engineering / sg-development)."
---

# Veille stack — Sécurité des jetons GitHub et proactivité des agents (Techmeme 28/11/2026)

Note de veille technique issue du tri Gmail (aucune modification applicative immédiate).

## Signaux actionnables pour ShipGlows

- **Proactivité agent vs respect strict du périmètre** : des retours terrain montrent que les initiatives non demandées d'un agent autonome sur un dépôt peuvent être perçues comme du sabotage (perte de confiance opérateur). Renforce la priorité de nos garde-fous de périmètre strict dans les règles d'orchestration (`sg-engineering` / `sg-development`).
- **Sécurité des jetons GitHub et du code source (cas SAP)** : un vol de jetons a permis la copie et la modification non autorisée de code source sur GitHub. Confirme la nécessité de limiter les portées (fine-grained tokens), d'assurer leur rotation et complète directement l'entrée backlog de sauvegarde Git indépendante (`managed-project-git-backup-strategy`).

## Repères veille complémentaire (informatif)

- **Agent navigateur open source (`WebBrain`)** : extension Chrome/Firefox signalée en sponsor Techmeme ; à garder en référence pour l'automatisation navigateur sans adoption immédiate.
- **Usage IA en Europe (enquête BCE)** : 44 % des salariés de l'UE déclarent utiliser l'IA chaque semaine (niveau comparable aux États-Unis) ; repère marché exploitable pour GoCharbon et ContentGlows.
- **Brèche US Air Force Cloud One** : incident de sécurité majeur signalé dans la presse ; veille seule.

## Sources

- Archive Techmeme (2026-11-28) : `https://us14.campaign-archive.com/?e=1e93bcc17f&u=94ccd3ae223561415b05892ab&id=e58e86c0a4`
- Proactivité et perception de sabotage : `https://www.dbreunig.com/2026/11/27/proactivity-can-read-as-sabotage.html`
- Cyberattaque SAP / jetons GitHub : `https://www.securityweek.com/sap-confirms-cyberattack-source-code-reportedly-compromised/`
- Enquête BCE sur l'usage de l'IA en Europe : `https://www.bloomberg.com/news/articles/2026-11-27/european-workers-ai-use-on-par-with-that-of-us-peers-ecb-says`
- Brèche US Air Force Cloud One : `https://www.reuters.com/world/hackers-breach-us-air-force-flagship-cloud-one-computing-platform-2026-11-27/`
- WebBrain : `https://www.webbrain.one`
