---
artifact: checklist
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-07-28"
updated: "2026-12-19"
status: active
source_skill: 001-sg-build
scope: analytics-measurement-readiness-and-quality
owner: ShipGlows
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/workflow/playbooks/analytics-measurement-readiness-and-quality-playbook.md
  - skills/references/client-measurement-clis.md
  - tools/shipglows_analytics_audit.py
depends_on: []
supersedes: []
evidence: ["Initial transversal analytics master"]
next_step: "/010-sg-technical audit analytics for a governed project"
---

# Checklist maître — Analytics

## Purpose

Vérifier que la mesure est utile, exacte, documentée et respectueuse des contraintes de données.

## Applicability

Avant lancement, après modification d’un parcours ou selon une revue mensuelle/trimestrielle.

## Required Before Start

- objectifs et décisions à mesurer déclarés;
- surfaces et événements prioritaires listés;
- outil de mesure et propriétaire identifiés;
- politique de consentement et de conservation disponible.

## Checklist

### Plan de mesure

- [ ] `analytics-objectives` — Les objectifs et décisions métier sont explicités.
- [ ] `analytics-events` — Les événements, propriétés et conversions nécessaires sont définis.
- [ ] `analytics-ownership` — Chaque métrique possède un propriétaire et une définition.

### Confidentialité et conformité

- [ ] `analytics-data-minimization` — Les données collectées sont nécessaires et minimisées.
- [ ] `analytics-consent` — Le consentement et les règles de déclenchement sont vérifiés lorsque requis.
- [ ] `analytics-retention-access` — Accès, conservation et suppression sont documentés.
- [ ] `analytics-cnil-exemption` — Sur Astro, `@shipglows/astro-analytics` est branché sans cookie (13 mois / 25 mois / seuil 10 visiteurs) et exclut les routes sensibles ou privées.
- [ ] `analytics-opt-out` — `<AnalyticsPrivacyNotice />` ou `<AnalyticsOptOut />` est présent dans la politique de confidentialité de chaque locale active.
- [ ] `analytics-no-legacy-trackers` — Aucun script tiers non exempté (`onthe.io`, GA/Meta…), aucun ancien `/a/s.js` et aucun doublon `@vercel/analytics` ne subsistent.
- [ ] `analytics-csp-collect` — `https://api.contentglows.com` est autorisé dans `connect-src` si la CSP est restrictive, et le domaine est vérifié dans ContentGlows.

### Qualité et exploitation

- [ ] `analytics-instrumentation` — Les événements se déclenchent sur les parcours attendus.
- [ ] `analytics-duplicates` — Les doublons, événements manquants et valeurs aberrantes sont contrôlés.
- [ ] `analytics-attribution` — Les limites d’attribution et de filtrage sont documentées.
- [ ] `analytics-checkout-attribution` — `data-sg-checkout` est posé sur les liens/formulaires d’achat ; les UTM restent conditionnées au consentement.
- [ ] `analytics-audit-cli` — `shipglows-analytics-audit site <repo>` et `shipglowsAnalyticsGate()` passent sans erreur.
- [ ] `analytics-review` — Une prochaine revue de qualité est planifiée.

## Completion Rule

Le cycle est complet quand les métriques prioritaires sont définies, les contraintes de données vérifiées, les parcours testés et les limites documentées.

## Linked Playbook

- `../playbooks/analytics-measurement-readiness-and-quality-playbook.md`

## Exceptions

Un accès ou une source indisponible est `needs_review`; aucune estimation ne doit être présentée comme une mesure vérifiée.
