---
artifact: playbook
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
  - shipglows_data/workflow/checklists/analytics-measurement-readiness-and-quality-checklist.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/client-measurement-clis.md
  - tools/shipglows_analytics_audit.py
depends_on: []
supersedes: []
evidence: ["Initial transversal analytics master"]
next_step: "/010-sg-technical audit analytics for a governed project"
---

# Playbook — Analytics : mesure et qualité

## Purpose

Rendre les décisions mesurables sans collecter plus de données que nécessaire ni exposer de données sensibles.

## Applicability

Tout projet ayant des objectifs d’acquisition, activation, conversion, usage, rétention ou support mesurables.

## Inputs

Objectifs, événements métier, surfaces, consentement, politique de données, outils autorisés et propriétaires.

## Execution Order

1. Déclarer objectifs et événements utiles.
2. Vérifier la base légale, le consentement et la minimisation.
3. Implémenter les événements et paramètres nécessaires.
4. Tester collecte, attribution et qualité ; avant toute ouverture de trafic commercial (`skills/references/pre-gtm-launch-readiness-gate.md`), vérifier en conditions réelles le déclenchement de bout en bout du funnel (`UTM -> signup -> first_success -> conversion/purchase`) et le respect du consentement.
5. Documenter les limites et planifier une revue.

## Socle Astro & exemption CNIL (par défaut)

- **Mesure first-party sans cookie** via `@shipglows/astro-analytics` (`<Analytics />` vers `https://api.contentglows.com/a/collect`, coupée automatiquement en dev, preview Vercel et sur les routes sensibles/privées ; première collecte différée hors LCP).
- **Information et droit d’opposition obligatoires** : `<AnalyticsPrivacyNotice />` ou `<AnalyticsOptOut />` dans la politique de confidentialité de chaque locale active (identifiant local 13 mois max non prolongé, conservation brute 25 mois max, agrégats ≥ 10 visiteurs).
- **Zéro tracker non exempté ou doublon** : aucun `onthe.io`, GA/Meta/Hotjar sans consentement, aucun ancien `/a/s.js`, aucun doublon `@vercel/analytics` (Speed Insights reste optionnel pour la télémétrie vitesse).
- **Attribution des achats & consentement** : `data-sg-checkout` sans bandeau (`sg_site`, `sg_page`, `sg_src` uniquement) ; UTM et référent d’entrée strictement réservés au mode consenti (`setAnalyticsConsent(true)`, choix valable 6 mois).
- **CSP & domaine vérifié** : autoriser `https://api.contentglows.com` dans `connect-src` si une CSP restrictive est déclarée, et vérifier le domaine dans ContentGlows.
- **Contrôle déterministe systématique** : exécuter `shipglows-analytics-audit site <repo>` (ou `portfolio --workspace <dir>`) avec `shipglows stack scan -ProjectPath <repo> -Checks` et activer `shipglowsAnalyticsGate()` au build.

## Decision Gates

- Aucun événement ne doit être collecté sans finalité et propriétaire.
- Une donnée non fiable ne doit pas alimenter une décision présentée comme certaine.
- Toute donnée personnelle ou sensible non nécessaire est un finding de sécurité/confidentialité.

## Outputs

Plan de mesure, matrice événements, preuves de test, limites connues et prochaine revue.

## Linked Checklists

- `../checklists/analytics-measurement-readiness-and-quality-checklist.md`

## Failure Modes

Événements orphelins, doublons, consentement contourné, paramètres excessifs, ou dashboards sans définition métier.
