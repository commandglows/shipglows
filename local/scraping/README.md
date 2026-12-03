# Recherche et scraping auto-hébergés

Stack Docker locale, écoutant uniquement sur `127.0.0.1`, pour éviter les appels payants à Firecrawl et Parallel. En tête de cascade, `shipglows-fetch` lit les pages routées via Firecrawl Alexandria (voir ci-dessous) : un enregistrement structuré coûte quelques crédits mais économise des tokens et des détours navigateur.

| Service | URL | Utilisé par |
|---------|-----|-------------|
| SearXNG | `http://127.0.0.1:8888` | `shipglows-search` (premier fournisseur) |
| Crawl4AI | `http://127.0.0.1:11235` | `shipglows-fetch`, pour les pages que le HTTP simple ne lit pas ; playground `/playground` |

## Commandes

```bash
shipglows-scraping up        # installe/démarre : Docker Desktop si arrêté, token, conteneurs, attente de disponibilité
shipglows-scraping status    # Docker, conteneurs, santé des deux services (exit 1 si pas prêt)
shipglows-scraping logs crawl4ai
shipglows-scraping down      # arrête et supprime les conteneurs

shipglows-search "requête"                 # SearXNG → DeepSeek → Firecrawl → Parallel
shipglows-fetch https://exemple.com/page   # Alexandria (URL routées) → HTTP simple → agent-browser → Crawl4AI → DeepSeek → Firecrawl → Parallel, Markdown en JSON
shipglows-alexandria routes                # URL lues via Alexandria (hors ligne)
shipglows-alexandria find --url https://www.npmjs.com/package/react   # outils Alexandria d'un site (gratuit)
shipglows-alexandria run npmjs-com packages/get_package --options '{"name":"react"}'   # exécution plafonnée (payant)
shipglows-browse open https://exemple.com  # navigateur pilotable (agent-browser) avec garde-fous : snapshot, click, fill, screenshot…
```

`shipglows-fetch` lit d'abord chaque page en HTTP simple, sans navigateur (≈ 0,3 s par page, en parallèle), et convertit le HTML ainsi que les flux RSS/Atom (RSS 2.0, Atom 1.0, RDF) nativement en Markdown sans dépendance externe. Une vidéo YouTube (hors chaînes/playlists) est lue sans cookies ni navigateur depuis les données du lecteur intégrées au HTML (titre, chaîne, date, durée, description) complétées par les sous-titres gratuits via `yt-dlp` (`--no-cookies`), et en l'absence de sous-titres par une transcription audio Whisper via Groq (`GROQ` / `GROQ_API_KEY`) puis OpenAI (`OPENAI_API_KEY`) sous Doppler `dotfiles/dev` (mode `auto` jusqu'à 30 min, `--transcribe force` jusqu'à 2 h, `--transcribe off` pour désactiver l'audio, `--lang fr,en` pour forcer les langues). Seules les pages vides sans JavaScript, en erreur HTTP ou non-HTML/non-flux passent au navigateur : d'abord agent-browser (Chrome for Testing, sans Docker, une session jetable par page, 3 en parallèle, ignoré si la CLI est absente ou si `SHIPGLOWS_FETCH_BROWSER=off`), puis Crawl4AI pour ce qui reste, en un seul appel `/crawl`. Mesuré sur 6 sites : 6 s au lieu de 13 s, et ≈ 1 s au lieu de 4 à 6 s pour une page statique seule. Jusqu'à dix URL par appel. Options : `--query "..."` (ne garde que les passages pertinents : filtre par mots en HTTP, BM25 dans Crawl4AI, objectif Parallel en secours), `--full` (page ou flux entier au lieu du contenu principal/résumés), `--max-chars` (40 000 par défaut, `0` = tout), `--provider`, `--transcribe`, `--lang`. Les bandeaux cookies et la navigation sont retirés ; une page en erreur HTTP ou détectée comme bloquée passe à Firecrawl. Exit 3 : une URL a échoué partout.

Pas de mode furtif ni de contournement anti-bot : les sites protégés passent par l'API Firecrawl.

## Alexandria (premier palier)

[Firecrawl Alexandria](https://docs.firecrawl.dev/features/alexandria) expose des fournisseurs de données typées (registres de paquets, Q&A, stores, e-commerce, dépôts publics…). Pour une URL qui correspond à une route de `tools/shipglows_alexandria.py` (`shipglows-alexandria routes`), `shipglows-fetch` demande d'abord l'enregistrement derrière la page plutôt que la page elle-même : JSON compact (champs vides, horodatages techniques et doublons HTML des champs Markdown retirés), une requête par URL routée, en parallèle, sans navigateur. Les autres URL, ou un enregistrement en échec, suivent la cascade habituelle.

| Route | Capacité | Pourquoi |
|-------|----------|----------|
| `npmjs.com/package/<nom>` (et `/v/<version>`) | `npmjs-com/packages/get_package(_version)` | page derrière un défi anti-bot ; `--full` ajoute le README |
| `pypi.org/project/<nom>/` | `pypi-org/packages/project` | ≈ 3 k caractères au lieu de ≈ 53 k (historique `versions`/`files` retiré sauf `--full`) ; sans le README |
| `crates.io/crates/<nom>` | `crates-io/packages/get_crate` | application JavaScript : évite le navigateur |
| questions Stack Exchange (`/questions/<id>`, `/q/<id>`) | `stackexchange-com/questions/question` | page derrière un défi anti-bot ; question + réponses en Markdown |
| `apps.apple.com/…/id<n>` | `apps-apple-com/apps/app` | fiche structurée |
| `amazon.com/…/dp/<ASIN>` | `amazon-com/products/product` | page derrière un captcha |

Mesuré le 2026-12-03 sur npm, PyPI, Stack Overflow et GitHub : la cascade gratuite met ≈ 32 s, et pour npm et Stack Overflow elle renvoie une page de défi anti-bot ou passe par un fournisseur payant ; Alexandria répond en un appel.

- **Coût** : 5 crédits Firecrawl par page routée (prix catalogue), refusé au-delà de `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS` (5 par défaut ; `0` désactive l'exécution). La découverte (`routes`, `find`) est gratuite. Chaque URL porte sa clé d'idempotence quotidienne (`x-request-id`) : relue le même jour UTC (avec les mêmes options), elle rejoue la première réponse sans nouvelle facturation — vérifié le 2026-12-03 (solde inchangé). Le champ `credits` de la sortie reste le prix catalogue de l'appel.
- **Clé** : `FIRECRAWL_API_KEY` (Doppler `dotfiles/dev`). Absente : le palier est sauté.
- **Limites** : l'enregistrement remplace la page, pas forcément tout son texte (pas de README PyPI, métadonnées de paquet plutôt que la page rendue). Pour la page brute : `--provider http`. Une route dont le fournisseur exige des conditions d'utilisation renvoie l'URL d'acceptation (action d'un admin Firecrawl) puis passe au HTTP.
- **Étendre** : `shipglows-alexandria find --url <url> --detail` liste les outils du domaine et leurs options ; ajouter une route seulement si l'enregistrement couvre ce qu'un agent lit sur la page et si le HTTP gratuit est nettement plus gros ou bloqué. Les tâches de données hors URL (dépôts SEC, prix, emplois…) passent par `shipglows-alexandria find --query` puis `run`.

## agent-browser

`npm i -g agent-browser && agent-browser install` (Chrome for Testing, ~200 Mo) ; sans lui, `shipglows-fetch` saute ce palier. `shipglows-browse` transmet tout à `agent-browser` avec : session `shipglows` jetable (ou `--session`), `AGENT_BROWSER_CONTENT_BOUNDARIES=1`, `AGENT_BROWSER_MAX_OUTPUT=50000`. `--profile`, `--auto-connect`, `--cdp` et `--state` (navigateur personnel) sont refusés sauf `SHIPGLOWS_BROWSE_ALLOW_PERSONAL=1`. Identifiants : coffre `agent-browser auth save|login`, jamais dans un prompt. Les extensions se testent avec `s extension-lab`.

## Nouvel ordinateur

1. Installer Docker Desktop (`winget install Docker.DockerDesktop`) et le lancer.
2. Lancer l'installeur ShipGlows : il crée les commandes et démarre la stack si Docker tourne. Sinon : `shipglows-scraping up`.

`up` crée une seule fois `local/scraping/.env` (ignoré par Git) avec le token Crawl4AI : sans token, Crawl4AI n'écoute que dans son conteneur. Les conteneurs ont `restart: unless-stopped` et redémarrent avec Docker Desktop.

## Réglages

- `SHIPGLOWS_SEARXNG_URL`, `SHIPGLOWS_CRAWL4AI_URL` : autre adresse ; `off` désactive le fournisseur local.
- Stack injoignable : `shipglows-search`/`shipglows-fetch` la relancent en arrière-plan (Docker Desktop compris) et passent au fournisseur suivant pour la requête en cours. `SHIPGLOWS_SCRAPING_AUTOSTART=off` désactive ce redémarrage.
- `SHIPGLOWS_FETCH_ALEXANDRIA=off` : désactive le palier Alexandria ; `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS` plafonne le prix d'un appel (5 par défaut, `0` = jamais).
- `SHIPGLOWS_FETCH_HTTP=off` : désactive la lecture HTTP simple (tout passe par le navigateur).
- `SHIPGLOWS_YOUTUBE_SUBTITLES=off`, `SHIPGLOWS_YOUTUBE_TRANSCRIBE=auto|force|off`, `SHIPGLOWS_YOUTUBE_LANGS=fr,en` : pilotage YouTube sans cookies (`yt-dlp`, puis `ffmpeg` + Whisper Groq/OpenAI).
- Un service arrêté ou une réponse vide passe au fournisseur suivant après une seule tentative. `--after-date` et `--location` sautent SearXNG.

## Limites

- Les moteurs amont de SearXNG (Google, Bing, DuckDuckGo…) peuvent limiter une IP qui interroge beaucoup : la cascade bascule alors sur Firecrawl.
- Crawl4AI n'a pas de proxies résidentiels : les sites très protégés restent pour l'API Firecrawl.
