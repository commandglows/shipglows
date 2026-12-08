---
artifact: playbook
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
  - shipglows_data/workflow/checklists/marketing-go-to-market-readiness-checklist.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/editorial-pr-and-authority-outreach-playbook.md
  - skills/references/direct-acquisition-communities-and-paid-playbook.md
depends_on: []
supersedes: []
evidence: ["Initial transversal marketing master"]
next_step: "/009-sg-marketing gtm audit for a governed project"
---

# Playbook — Marketing : readiness go-to-market

## Purpose

Relier une offre claire à une audience, un canal, une preuve et une boucle d’apprentissage mesurable.

## Applicability

Avant lancement public, changement d’offre, nouveau canal ou revue périodique d’acquisition.

## Inputs

Audience, problème, promesse, offre, alternatives, canaux, preuves, contraintes et objectifs.

## Execution Order

1. **Offer-Before-Growth Gate**: valider les 7 composantes de l’offre (ICP solvable et ciblable, douleur financière, résultat mesurable ≠ features, mécanisme bout-en-bout, garantie légitime, preuve ou stratégie pilote, pricing ancré ROI) et le filtre **AI-compounding** (`skills/references/offer-and-gtm-growth-doctrine.md`).
2. **Product-Channel + Founder-Channel Fit**: évaluer le spectre complet (dont micro-créateurs warm-up + DM + lien dédié, et SEO/AEO par outils gratuits), classer le top 3 et verrouiller **1 canal principal** avec un plan d’actions **30 jours**.
3. **Pre-GTM Readiness Gate**: vérifier paiement réel et livraison d’accès, smoke test nouveau client vierge, événements funnel/UTM/consentement, Sentry et indexation (`skills/references/pre-gtm-launch-readiness-gate.md`) avant d’envoyer du trafic.
4. **Rapid Experimentation (WIP-3)** & **Playbooks d’acquisition conditionnels**: lancer au maximum 3 expériences parallèles inspirées de formats prouvés (cockpit **ContentGlows** via MCP par défaut, ou repli `gtm.md` hors ContentGlows / tests non éditoriaux). Lorsqu’un levier éditorial/RP ou direct/payant est activé, charger uniquement le guide adapté (`skills/references/editorial-pr-and-authority-outreach-playbook.md` ou `skills/references/direct-acquisition-communities-and-paid-playbook.md`) : brouillons agent seuls, envoi/publication/budget strictement humains, et fit marché/langue FR vs EN vérifié.
5. **Revue Kill / Improve / Keep & Automatisation**: décider chaque semaine sur métriques honnêtes (`Kill`, `Improve` 1 variable, `Keep`) et **automatiser uniquement les gagnants prouvés**.

## Decision Gates

- `offer-gate: incomplete (soft-blocked)` si les 7 composantes ou la thèse AI-compounding manquent (contournable uniquement pour exploration/pilote explicite de l’opérateur).
- `pre-gtm: incomplete (soft-blocked)` tant que paiement réel, smoke test vierge, funnel live et Sentry ne sont pas vérifiés (sauf dérogation explicite opérateur).
- Une promesse non prouvée devient une limite ou un finding.
- Un canal sans audience, message ou mesure n’est pas prêt ; jamais d’automatisation sur un format non prouvé, ni d’envoi/publication/dépense média sans validation humaine explicite.
- Les communiqués de presse payants majoritairement `nofollow` ne remplacent ni les RP éditoriales gagnées ni le fit marché/langue (FR spécialisé vs EN/US).
- Les décisions business restent distinctes des contrôles techniques.

## Outputs

Fiche audience/offre, matrice canal-message, preuves, hypothèses testables et prochaine revue.

## Linked Checklists

- `../checklists/marketing-go-to-market-readiness-checklist.md`

## Failure Modes

Audience vague, promesse générique, canal choisi sans hypothèse, preuve inventée ou acquisition non mesurée.
