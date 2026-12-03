---
artifact: product_gap_analysis
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-03"
updated: "2026-12-03"
status: draft
source_skill: sg-marketing
scope: upvoty-vs-shared-roadmap-feedback-engine
owner: Diane
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
target_user: "Produits ShipGlows qui exposent une feuille de route publique, des votes et du feedback in-app (CommandGlows, CommunityGlows, ReplayGlows, GoCharbon, DreamGlows)."
linked_artifacts:
  - shipglows_data/business/project-competitors-and-inspirations.md
  - ../shipglows-app-engine/shared/roadmap/README.md
  - ../shipglows-app-engine/typescript/shipglows_feedback_convex/README.md
  - ../shipglows-astro-engine/packages/roadmap/README.md
  - ../shipglows-astro-engine/packages/updates/README.md
depends_on: []
supersedes: []
evidence:
  - "Pages Upvoty lues le 2026-12-03 : /, /features, /features/feedback-boards, /features/roadmap, /features/changelog, /features/integrations, /features/user-sso, /pricing."
  - "Inventaire local du contrat shared/roadmap et de ses implémentations Astro, Convex et Flutter, lu le 2026-12-03."
  - "Comparatifs tiers (tinyteam.io 2026-11-03, featq.com 2026-11-07) : la page pricing et les pages features d'Upvoty se contredisent sur le plan qui inclut chaque feature."
next_step: "Spécifier RF-UPV-01 (notification des votants au passage en shipped) dans shipglows-app-engine/shared/roadmap/api.md."
---

# Gap analysis Upvoty / brique roadmap & feedback partagée

## Décision recommandée

Ne pas viser la parité « portail SaaS ». Upvoty vend un portail hébergé
multi-tenant ; notre brique est intégrée à chaque produit et gagne déjà sur le
SEO, le feedback vocal hors ligne et le pilotage par agents. Les vrais manques
sont ceux qui **ferment la boucle avec l'utilisateur** : le prévenir quand sa
demande avance, lui permettre de discuter un item, et donner à l'admin une
modération web au lieu de la CLI.

## Périmètre comparé

- **Nous** : contrat `shipglows-app-engine/shared/roadmap` ; `@shipglows/astro-roadmap`
  (pages publiques) ; `@shipglows/feedback-convex` (votes, demandes, modération) ;
  `@shipglows/astro-updates` (changelog) ; Flutter `shipglows_user_feedback`
  (envoi, vote, triage ; pas encore branché dans les apps) ; `tools/feedback_triage.py`.
- **Upvoty** : claims marketing du site, non testés dans le produit. Plan d'inclusion
  incertain (pricing vs pages features contradictoires).

## Matrice des gaps

| Capacité | Brique ShipGlows actuelle | Upvoty | Gap | Décision |
| --- | --- | --- | --- | --- |
| Vote / upvote | Authentifié, révocable, idempotent, comptes réels | Upvote + downvote, leaderboards | Downvote, leaderboards | Rejeter (bruit, gamification hors marque) |
| Soumission d'idées | Formulaire avec suggestions de doublons, clé d'idempotence | Boards, champs personnalisés, images/GIF/réactions | Champs perso, médias riches | P3 |
| Statuts roadmap | 5 statuts fixes renommables | Statuts et workflows personnalisés par board | Statuts custom | Rejeter : contrat fixe voulu pour l'agrégation multi-produits |
| Vues roadmap | Kanban, liste, détail, filtres, matrice Valeur × Effort, tuiles teaser | Colonnes, filtres, tags, dates de lancement | Aucun (avance chez nous) | Conserver |
| Commentaires / discussion | Absent | Commentaires sur posts et roadmap | **Gap complet** | P1 |
| Notification des votants | Absent (lien `shippedIn` ↔ `relatedRoadmap` existe) | Auto-notify voters au ship et au changement de statut, digests email | **Gap complet** | P1 |
| Changelog | `astro-updates`, flux Atom, badge, notice « action requise » | Changelog + notification | Pas d'email ni d'in-app push | Couvert par RF-UPV-01 |
| Modération | Statuts pending/approved/merged/rejected, fusion avec transfert de votes, journal d'audit — via CLI | Approbation posts et commentaires dans l'UI, rôles d'équipe, assignations | UI web admin, rôles | P1 (UI), P3 (rôles) |
| Détection de doublons | Titre normalisé | Merge AI | IA sémantique | P2 |
| Feedback privé in-app | Flutter : texte + vocal 2 min, contexte app, outbox hors ligne | Widget web in-app | Widget web embarquable | P2 |
| Auth | Clerk JWT, allowlist admin, blocage | JWT, SAML, OIDC, Google, GitHub, magic link | SAML/OIDC | Hors périmètre (Clerk le couvre si besoin) |
| Segmentation | Comptes bruts | Segments par plan, MRR, rôle ; vote pondéré | Segments | P2 (claims Clerk/Polar) |
| Analytics | Aucune | Tendances, flux d'activité, widget répartition | Tableau de bord | P3 |
| Intégrations | Aucune | Slack, Teams, Jira, Linear, Intercom, HubSpot, Discord, Zapier, webhooks | Webhooks + Slack/Discord | P2 (webhooks d'abord) |
| API / agents | API HTTP contractuelle, producteurs agents, CLI de triage | REST, webhooks, serveur MCP | MCP | P2 (envelopper la CLI de triage) |
| Boards privés | Non | Privé, mot de passe, invitation | Boards privés | P3 |
| i18n | FR/EN, toute locale si textes fournis | 20+ langues portail et emails | Packs de langues | Rejeter tant que les produits sont FR/EN |
| SEO | Canonical, hreflang, OG, breadcrumbs, noindex sur fusions, lecture sans JS | Non mis en avant | Aucun (avance chez nous) | Conserver |
| RGPD | Suppression et fusion de compte | DPA custom en Enterprise | Aucun | Conserver |
| Domaine / branding | Pages servies par le site du produit, thème CSS variables | Domaine custom, CSS custom (payant) | Aucun | Conserver |
| Import | Non | CSV, API, migration Canny/Frill | Import CSV | Rejeter (pas de migration entrante attendue) |
| Coût | Inclus dans l'infra produit | 15–49 $/mois par projet | — | Avantage à afficher |

## Priorisation

| Rang | ID | Feature | Valeur | Différenciation | Levier | Effort | Priorité |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | RF-UPV-01 | Notifier votants et demandeurs au passage `planned` / `shipped` (email, puis in-app) via le lien changelog existant | 5 | 3 | 5 | M | P1 |
| 2 | RF-UPV-02 | Commentaires sur un item roadmap (modérés, auth Clerk, rate limit existant) | 4 | 2 | 4 | M | P1 |
| 3 | RF-UPV-03 | UI web admin : modération des demandes, fusion, audit (aujourd'hui CLI seule) | 4 | 2 | 4 | M | P1 |
| 4 | RF-UPV-04 | Webhooks sortants (nouvelle demande, vote, changement de statut), puis Slack/Discord | 3 | 2 | 4 | S | P2 |
| 5 | RF-UPV-05 | Serveur MCP au-dessus de feedback-convex (réutilise `feedback_triage.py`) | 3 | 4 | 3 | S | P2 |
| 6 | RF-UPV-06 | Segments et vote pondéré depuis les claims Clerk / plan Polar | 3 | 3 | 3 | M | P2 |
| 7 | RF-UPV-07 | Widget feedback web embarquable (parité web du flux Flutter, vocal inclus) | 3 | 4 | 3 | M | P2 |
| 8 | RF-UPV-08 | Détection sémantique des doublons | 2 | 2 | 2 | M | P2 |
| 9 | RF-UPV-09 | Analytics, rôles d'équipe, boards privés, champs personnalisés | 2 | 1 | 2 | L | P3 |

Barèmes : valeur, différenciation et levier sur 5 ; effort S/M/L ; priorité P1–P3.

## Avantages conservés

- Feedback **vocal** et **hors ligne** dans les apps Flutter natives.
- Pages roadmap **SSR indexables** (hreflang, canonical, lecture sans JS) sur le domaine du produit.
- **Matrice Valeur × Effort** et tuiles teaser, absentes du positionnement Upvoty.
- Contenu roadmap **Markdown versionné** et producteurs **agents** natifs (Upvoty n'ajoute l'IA que via MCP).
- Comptes de votes réels uniquement, suppression et fusion de comptes RGPD.
- Aucun abonnement par projet ; un seul contrat pour tous les produits.

## Limites

- Claims Upvoty issus du marketing, non vérifiés en produit ; plans d'inclusion contradictoires.
- La feature Flutter n'est pas encore branchée dans les apps : l'avantage vocal/hors ligne n'est pas encore livré aux utilisateurs.
