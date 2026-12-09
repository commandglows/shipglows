---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: "shipglows"
created: "2026-12-09"
updated: "2026-12-09"
status: reviewed
source_skill: sg-docs
scope: "openrouter-dpa-privacy-2027-watch"
owner: "Diane"
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - "shipglows_data/workflow/BACKLOG.md"
depends_on: []
supersedes: []
evidence:
  - "Mail OpenRouter Privacy Policy & DPA reçu le 2026-12-08 (ID 1a253403c1a608a1)."
  - "Lecture directe le 2026-12-09 de https://openrouter.ai/privacy (Last Updated: December 2, 2026) et https://openrouter.ai/data-processing-agreement (Last Updated: December 2, 2026, effective January 10, 2027)."
  - "Audit local du 2026-12-08 (git grep -i openrouter) : 0 usage sur claiire et nococaine ; 4 surfaces exposées (contentglows, replayglows, dreamglows/obsidian, shipglows_app)."
  - "Mail Unlearn Radar Week 9 reçu le 2026-12-08 (ID 1a25643b461aa2da) : retrait API OpenAI GPT-5/o3 le 2026-12-11 et durcissement sécurité routeurs IA."
  - "Audit local du 2026-12-09 (git grep texte sur 9 dépôts ShipGlows) : 0 appel en production sur gpt-5 ou o3 (uniquement exemples commentés et tests dans shipglows_app)."
  - "Mail Techmeme du 2026-11-23 (ID 1a205f3a868d20fb) : fuites ZDR confirmées sur OpenRouter (endpoints MiniMax/Novita/StreamLake/AtlasCloud, 579 requêtes) et Vercel (recherche HD Moore / 2M canaries)."
next_review: "2027-01-05"
next_step: "Auditer le routage ZDR, l'épinglage fournisseur (order, allow_fallbacks: false, data_collection: deny), l'exclusion web search/plugins (section 2(d)(i)), le filtrage de secrets avant sortie et l'absence de données sensibles/biométriques sur les 4 surfaces avant le 10 janvier 2027."
---

# Veille conformité — OpenRouter Privacy Policy et DPA (applicable le 10/01/2027)

Note de veille sécurité et conformité issue du tri Gmail (aucune modification applicative immédiate).

## Périmètre vérifié dans nos dépôts (audit du 2026-12-08)

- **Aucune exposition sur les surfaces sensibles grand public** : **0 usage** détecté dans `claiire` et `nococaine`.
- **4 surfaces exposées à contrôler** :
  - `contentglows` (lab / app / guards)
  - `replayglows` (`backend/convex/openai.ts`, préférences, écrans)
  - `dreamglows` (plugin Obsidian)
  - `shipglows_app` (app / services / guards)

## Changements clés vérifiés dans la documentation OpenRouter

- **Date d'entrée en vigueur du DPA** : mise à jour publiée le 2 décembre 2026, **applicable le 10 janvier 2027**.
- **Zero Data Retention (ZDR)** : OpenRouter ne conserve pas durablement les payloads API après achèvement de la requête et de la réponse (hors traitement transitoire en mémoire, tampon/cache de courte durée nécessaire au transport/sécurité et obligations légales).
- **Exclusion explicite du ZDR (Section 2(d)(i))** : le Zero Data Retention **ne s'applique pas** aux fragments de payload transmis à une fonctionnalité de **recherche web, un plugin ou un outil**.
- **Données sensibles / biométriques** : l'envoi d'images, audio ou vidéo contenant la voix ou le visage d'une personne vers un modèle réalisant un traitement biométrique relève des régimes de données sensibles/biométriques (RGPD UE/UK, CCPA, BIPA) sous la responsabilité du client.
- **Fournisseurs de modèles en aval** : OpenRouter ne contrôle pas l'utilisation des inputs/outputs par les fournisseurs LLM tiers (y compris l'entraînement éventuel) ; le routage et les conditions fournisseur doivent être vérifiés côté client.

## Action différée (échéance : avant le 10 janvier 2027)

- Auditer `contentglows`, `replayglows`, `dreamglows` et `shipglows_app` pour confirmer :
  1. Le routage ZDR actif là où requis ;
  2. La désactivation ou l'encadrement strict des options de recherche web et plugins OpenRouter ;
  3. L'absence de transmission de données personnelles sensibles ou biométriques sans base légale ni consentement.

## Complément durcissement routeurs LLM et retrait modèles (Unlearn Radar, 2026-12-08)

- **Retrait API OpenAI `GPT-5` et `o3` le 11/12/2026** : audit local du 09/12/2026 propre en production sur l'ensemble des 9 dépôts inspectés (`contentglows`, `replayglows`, `dreamglows`, `shipglows_app`, `claiire`, `nococaine`, `communityglows`, `commandglows`, `shipglows`). Seuls des exemples commentés (`runner.env.example`), des motifs de métadonnées/routage et des tests dans `shipglows_app` (plus des fixtures) mentionnent ces noms. Point de vigilance : vérifier uniquement d'éventuels overrides manuels ou variables Doppler en cours d'exécution ; en cas de bascule, appliquer un logging comparatif avant coupure.
- **Durcissement OpenRouter / routeurs IA** à contrôler lors de l'audit DPA avant le 10/01/2027 :
  - Épinglage explicite des fournisseurs (`order`) et blocage des replis implicites (`allow_fallbacks: false`) pour éviter les routages vers des tiers non audités ;
  - Refus de collecte (`data_collection: deny`) et activation effective de `zdr: true` (requêtes + réglages compte) ;
  - Nettoyage/filtrage des secrets avant sortie du prompt (au-delà de Gitleaks, qui peut laisser passer certains mots de passe ou IP privées) ;
  - Détection d'éventuelles lectures non autorisées par jetons canaris (ex. clés canaris AWS via `canarytokens.org`).
- **Preuve terrain de fuites ZDR (Ars Technica / HD Moore, 23/11/2026)** : des chercheurs ayant injecté 2M de canaris ont mis en évidence des fuites sur OpenRouter et Vercel malgré les flags ZDR actifs ; OpenRouter a dû retirer le label ZDR sur des endpoints MiniMax (`MiniMax`, `Novita`, `StreamLake`, `AtlasCloud`) après 579 requêtes potentiellement lues par un tiers entre le 23/09 et le 19/10 — confirmant que `zdr: true` seul ne suffit pas sans épinglage strict des fournisseurs, refus de fallback/collecte et filtrage préalable des secrets.

## Sources

- `https://openrouter.ai/privacy`
- `https://openrouter.ai/data-processing-agreement`
- `https://unlearn.dev/radar`
- `https://unlearn.dev/tldrs/how-to-swap-models-safely`
- `https://unlearn.dev/tldrs/who-else-reads-your-prompts`
- `https://unlearn.dev/blog/choose-who-gets-your-prompts-pin-your-providers`
- `https://unlearn.dev/blog/plant-a-fake-key-in-your-agents-context-and-find-out-whos-reading`
- `https://unlearn.dev/comparisons/send-everything-vs-scrub-secrets-before-the-prompt-leaves`
- `https://arstechnica.com/security/2026/11/a-leaky-ai-supply-chain-is-exposing-secret-user-data-at-an-alarming-rate/`
- `https://x.com/hdmoore/status/2123451306685661416`
- `https://x.com/miaai_lab/status/2124054476893851731`
