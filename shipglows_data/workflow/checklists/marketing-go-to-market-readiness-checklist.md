---
artifact: checklist
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: ShipGlows
created: "2026-07-28"
updated: "2026-12-08"
status: draft
source_skill: 001-sg-build
scope: marketing-go-to-market-readiness
owner: ShipGlows
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/playbooks/marketing-go-to-market-readiness-playbook.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/editorial-pr-and-authority-outreach-playbook.md
  - skills/references/direct-acquisition-communities-and-paid-playbook.md
depends_on: []
supersedes: []
evidence: ["Initial transversal marketing master"]
next_step: "/009-sg-marketing gtm audit for a governed project"
---

# Checklist maître — Marketing / go-to-market

## Purpose

Vérifier qu’un projet peut être présenté, distribué et appris auprès d’une audience définie.

## Applicability

Avant lancement, campagne, repositionnement ou revue mensuelle/trimestrielle.

## Required Before Start

- audience et problème prioritaire déclarés;
- offre et objectif business définis;
- canaux envisagés listés;
- preuves disponibles séparées des hypothèses.

## Checklist

### Audience, Offre 7 piliers et positionnement

- [ ] `marketing-audience` — L’ICP solvable et ciblable, ses critères d’exclusion et sa douleur financière sont précis.
- [ ] `marketing-positioning` — La différence avec les alternatives et le filtre **AI-compounding** sont vérifiés.
- [ ] `marketing-offer` — Les 7 composantes (ICP, douleur financière, outcome mesurable ≠ features, mécanisme bout-en-bout, garantie légitime, preuve/pilote, pricing ancré ROI) sont cohérentes et conformes au catalogue commercial.

### Distribution, pré-GTM et preuve

- [ ] `marketing-channels` — Product-Channel + Founder-Channel Fit évalués (dont micro-créateurs warm-up/DM/lien dédié et outils gratuits SEO/AEO) ; **1 canal principal** et un **plan 30 jours** sont arrêtés.
- [ ] `marketing-outreach-guardrails` — Leviers activés alignés avec `editorial-pr-and-authority-outreach-playbook.md` et `direct-acquisition-communities-and-paid-playbook.md` : brouillons seuls (envoi, posts et budget humains), conformité `claim-register` / RGPD, fit marché FR vs EN hors communiqués `nofollow`, et fiches de test payantes avec plafond de dépense avant €1 dépensé.
- [ ] `marketing-pre-gtm` — Paiement réel et livraison d’accès, smoke test client vierge, analytics funnel/consentement et observabilité Sentry sont validés (`pre-gtm: ready` ou dérogation opérateur explicite).
- [ ] `marketing-proof` — Les témoignages, chiffres et claims ont une source ou une stratégie pilote explicite.
- [ ] `marketing-funnel` — Le parcours découverte → activation → conversion est décrit et instrumenté.
- [ ] `marketing-assets` — Le kit réseaux sociaux (FR/EN, hors GitHub par défaut) et les visuels de lancement sont versionnés dans `shipglows_data/marketing/assets/` (fidèles au thème et aux limites de claims, médias lourds en Git LFS).

### Expérimentation WIP-3 et apprentissage

- [ ] `marketing-measurement` — Les événements et indicateurs de décision sont liés à `analytics` (zéro zéro inventé).
- [ ] `marketing-experiment` — Plafond **WIP-3** respecté (max 3 expériences actives, inspirées de formats prouvés, 1 variable testée ; cockpit **ContentGlows** par défaut ou repli `gtm.md`).
- [ ] `marketing-review` — Revue **Kill / Improve / Keep** planifiée ; **automatisation réservée aux seuls gagnants prouvés**.

## Completion Rule

Le cycle est complet quand audience, offre, canal, preuve et mesure sont cohérents, et qu’un apprentissage suivant est planifié.

## Linked Playbook

- `../playbooks/marketing-go-to-market-readiness-playbook.md`

## Exceptions

Une hypothèse non validée reste une hypothèse; elle ne doit pas être transformée en claim public vérifié.
