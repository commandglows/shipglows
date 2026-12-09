---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: "shipglows"
created: "2026-12-08"
updated: "2026-12-09"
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
  - "Mail Unlearn Radar Week 7 du 2026-11-23 (ID 1a20962e3350fc95) : campagne wfx-loot (vol de secrets via GitHub Actions, 1 835+ dépôts touchés) et verrouillage des workflows par SHA/lockfile."
  - "Mail Techmeme du 2026-11-24 (ID 1a20b297f4243349) : Anthropic Claude Ship (PR GitHub), benchmark GPT-6.2 Astra vs Claude Fable 5.2, GLM-5.4."
next_review: "2027-03-08"
next_step: "Durcir la politique de portée minimale/rotation des jetons GitHub, épingler les GitHub Actions par empreinte SHA/lockfile et renforcer les garde-fous anti-proactivité hors périmètre dans les règles d'orchestration (sg-engineering / sg-development)."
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

## Complément sécurité GitHub Actions et veille IA/CI (23–24/11/2026)

- **Campagne `wfx-loot` sur GitHub Actions** (`Unlearn Radar Week 7`, 23/11/2026) : injection d'un voleur de secrets dans des workflows via comptes GitHub compromis (1 835+ dépôts touchés selon Aikido). Action différée : épingler chaque action GitHub par empreinte SHA/lockfile et faire échouer la CI si le lockfile est désynchronisé (toujours en CI manuelle uniquement). Repères annexes Unlearn : coût tokens x2 du skill *Modern Web Guidance* et émulateur local AWS gratuit pour agents.
- **Veille IA / revue de PR** (`Techmeme`, 24/11/2026) : bêta **Anthropic Claude Ship** (revue, correction et approbation de PR GitHub selon politiques d'équipe, Team/Enterprise), benchmark **GPT-6.2 Astra vs Claude Fable 5.2** (qualité proche, Fable >5x plus cher en tokens — repère arbitrage coût/modèle), et modèle open-weight GLM-5.4.

## Sources

- Archive Techmeme (2026-11-28) : `https://us14.campaign-archive.com/?e=1e93bcc17f&u=94ccd3ae223561415b05892ab&id=e58e86c0a4`
- Proactivité et perception de sabotage : `https://www.dbreunig.com/2026/11/27/proactivity-can-read-as-sabotage.html`
- Cyberattaque SAP / jetons GitHub : `https://www.securityweek.com/sap-confirms-cyberattack-source-code-reportedly-compromised/`
- Enquête BCE sur l'usage de l'IA en Europe : `https://www.bloomberg.com/news/articles/2026-11-27/european-workers-ai-use-on-par-with-that-of-us-peers-ecb-says`
- Brèche US Air Force Cloud One : `https://www.reuters.com/world/hackers-breach-us-air-force-flagship-cloud-one-computing-platform-2026-11-27/`
- WebBrain : `https://www.webbrain.one`
- Verrouillage GitHub Actions (`wfx-loot`) : `https://unlearn.dev/blog/lock-your-github-actions-now-that-agents-write-workflows`
- Benchmark Modern Web Guidance : `https://unlearn.dev/comparisons/modern-web-guidance-vs-no-guidance`
- Émulateur local AWS : `https://unlearn.dev/tldrs/what-is-a-service-emulator`
- Anthropic Claude Ship : `https://www.zdnet.com/innovation/claude-ship-code-how-to-try/`
- Benchmark GPT-6.2 Astra vs Claude Fable 5.2 : `https://thenewstack.io/gpt-6-2-astra-vs-claude-fable-5-2/`
- GLM-5.4 : `https://z.ai/blog/glm-5.4`
