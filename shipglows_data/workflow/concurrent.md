---
artifact: veille_concurrents_inspirations
project: shipglows
created: "2026-05-11"
updated: "2026-10-20"
status: reviewed
source_skill: sg-veille
scope: "inspirations techniques pour ShipGlows CLI, serveur et skills"
confidence: medium
---
https://github.com/volcengine/OpenViking
https://github.com/semantica-agi/semantica
https://trailhq.com/graft
https://github.com/edonadei/caliper
https://github.com/ibelick/ui-skills



# Concurrents et inspirations — ShipGlows

## Lecture projet

ShipGlows gère l'environnement serveur, PM2, Caddy, Flox, les skills et la mémoire opérationnelle. Les liens utiles sont ceux qui améliorent la validation d'agents, le monitoring, le tunnel, la documentation et les rapports actionnables.

## Liens prioritaires

| Lien | Type | Score | Usage concret |
|---|---:|:---:|---|
| [Spec27](https://betalist.com/startups/spec27) | Inspiration skills / validation | 9/10 | Très pertinent pour transformer les specs ShipGlows en tests d'agents: critères d'acceptation, cas limites, non-régression. |
| [frp](https://github.com/fatedier/frp) | Inspiration infra | 8/10 | Benchmark technique pour tunnels rapides entre serveur, machine locale et apps en dev. À comparer au modèle Caddy/DuckDNS/SSH actuel. |
| [DiffHook](https://betalist.com/startups/diffhook) | Inspiration monitoring | 7/10 | Pattern de surveillance de pages, docs, dépendances ou changements concurrents déclenchant une tâche ShipGlows. |
| [MemoryPlugin](https://betalist.com/startups/memoryplugin) | Inspiration mémoire agent | 7/10 | Intéressant pour cadrer la mémoire cross-skills sans fuite de contexte ni dérive. |
| [Web-Analytics.ai](https://web-analytics.ai/) | Inspiration reporting | 7/10 | Format de rapports hebdo en langage clair pour `sg-status`, `sg-review` ou dashboard ShipGlows App. |
| [Airbin](https://betalist.com/startups/airbin) | Inspiration workspace | 6/10 | Workspace privé de fichiers + recherche: proche d'une interface lisible sur `shipglows_data`. |

## À surveiller

| Lien | Type | Score | Pourquoi |
|---|---:|:---:|---|
| [VenturOS](https://betalist.com/startups/venturos) | Inspiration pilotage | 6/10 | Comparable à un OS exécutif; utile pour priorités, reviews et décisions. |
| [BundleUp](https://betalist.com/startups/bundleup) | Inspiration intégrations | 5/10 | Peut inspirer une couche unifiée pour GitHub, Vercel, Supabase, Convex, analytics. |
| [Impulse AI](https://betalist.com/startups/impulse-ai) | Inspiration déploiement IA | 5/10 | À surveiller si ShipGlows orchestre des déploiements modèles/agents. |

## Décision

- Décidé le 2026-10-20 : `frp` reste un simple benchmark technique, pas une alternative de tunnel. Le POC prévu (spec supprimée, `git:9e2e3ee8:shipglows_data/workflow/archives/abandoned-specs/frp-preview-tunnel-poc.md`) est abandonné ; sa checklist fail-closed vit dans `shipglows_data/technical/local-tunnels-and-mcp-login.md`.
