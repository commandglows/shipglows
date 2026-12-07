---
artifact: exploration_report
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "shipglows"
created: "2026-12-08"
updated: "2026-12-08"
status: reviewed
source_skill: sg-docs
scope: "convex-december-2026-stack-watch"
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
  - "Mail Convex December Changelog reçu le 2026-12-01 (ID 1a23351ec4419387)."
  - "Scan des package.json locaux du 2026-12-08 : commandglows/site (^1.47.0), communityglows (^1.49.0), communityglows/site (1.46.0), nococaine/backend (^1.48.0), notefinderz/site (^1.46.0), dreamglows/backend (^1.51.0)."
next_review: "2027-03-08"
next_step: "Planifier la montée de convex >= 1.51.0 sur les 5 surfaces sous 1.51 lors du prochain cycle de maintenance dépendances."
---

# Veille stack — Convex (changelog décembre 2026)

Note de veille technique issue du tri Gmail (aucune modification applicative immédiate).

## Inventaire local vérifié (2026-12-08)

- **Déjà en 1.51+** : `dreamglows/backend` (`^1.51.0`).
- **5 surfaces sous `convex` 1.51.0** :
  - `commandglows/site` (`^1.47.0`)
  - `communityglows` (`^1.49.0`)
  - `communityglows/site` (`1.46.0`)
  - `nococaine/backend` (`^1.48.0`)
  - `notefinderz/site` (`^1.46.0`)

## Évolutions utiles pour la stack

- **Durcissement sécurité CLI (`1.50` / `1.51`)** : permissions locales des fichiers d'identifiants CLI resserrées.
- **Actions Node jusqu'à 2 GiB (`>= 1.51.0`)** : utile si des actions serveur lourdes approchent la limite mémoire par défaut.
- **Règle ESLint (`@convex-dev/eslint-plugin` 6.0.0)** : nouvelle règle `no-time-or-random-in-queries` pour éviter les requêtes non déterministes.
- **Export S3 (bêta, offres Pro et Business)** : piste pour les besoins de sauvegarde/export hors dashboard.
- **Plugins agents** : `npx convex plugins install` pour Claude Code et Codex.
- **Composant Stripe (`0.2.0`, dernière API Stripe)** : si utilisé sur un projet, vérifier que `managed_payments` reste activé lors d'une mise à jour.

## Hors périmètre

- **Auth 2.0** : mentionné comme alternative, aucune migration envisagée (Clerk reste le fournisseur unique de la suite).

## Sources

- `https://ship.convex.dev/changelog/convex-1-51-0`
- `https://ship.convex.dev/changelog/convex-1-50-0`
- `https://docs.convex.dev/config/convex.json`
- `https://docs.convex.dev/production/integrations/s3-export`
- `https://docs.convex.dev/auth`
