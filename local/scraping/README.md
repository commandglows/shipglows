# Recherche et scraping auto-hébergés

Stack Docker locale, écoutant uniquement sur `127.0.0.1`, pour privilégier les outils gratuits et éviter les appels payants à Alexandria, DeepSeek, Firecrawl et Parallel. En secours (ou sur demande via `--provider alexandria`), `shipglows-fetch` lit les pages routées via Firecrawl Alexandria (voir ci-dessous) : un enregistrement structuré coûte quelques crédits mais reste utile quand un site bloque le gratuit.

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

shipglows-search "requête"                 # SearXNG → DeepSeek → Firecrawl → Parallel, + outils Alexandria correspondants (gratuit)
shipglows-fetch https://exemple.com/page   # HTTP simple → agent-browser → Crawl4AI → Alexandria (URL routées en secours) → DeepSeek → Firecrawl → Parallel, Markdown en JSON
shipglows-alexandria routes                # URL lues via Alexandria (hors ligne)
shipglows-alexandria find --url https://www.npmjs.com/package/react   # outils Alexandria d'un site (gratuit)
shipglows-alexandria run npmjs-com packages/get_package --options '{"name":"react"}'   # exécution plafonnée (payant)
shipglows-alexandria papers "question"      # index de littérature biomédicale et arXiv (gratuit)
shipglows-alexandria gov "question" --jurisdiction us-ca   # index du droit américain (gratuit)
shipglows-browse open https://exemple.com  # navigateur pilotable (agent-browser) avec garde-fous : snapshot, click, fill, screenshot…
```

`shipglows-fetch` privilégie les paliers gratuits : il lit d'abord chaque page en HTTP simple, sans navigateur (≈ 0,3 s par page, en parallèle), et convertit le HTML ainsi que les flux RSS/Atom (RSS 2.0, Atom 1.0, RDF) nativement en Markdown sans dépendance externe. Une vidéo YouTube (hors chaînes/playlists) est lue sans cookies ni navigateur depuis les données du lecteur intégrées au HTML (titre, chaîne, date, durée, description) complétées par les sous-titres gratuits via `yt-dlp` (`--no-cookies`), et en l'absence de sous-titres par une transcription audio Whisper via Groq (`GROQ` / `GROQ_API_KEY`) puis OpenAI (`OPENAI_API_KEY`) sous Doppler `dotfiles/dev` (mode `auto` jusqu'à 30 min, `--transcribe force` jusqu'à 2 h, `--transcribe off` pour désactiver l'audio, `--lang fr,en` pour forcer les langues). Seules les pages vides sans JavaScript, en erreur HTTP ou non-HTML/non-flux passent au navigateur : d'abord agent-browser (Chrome for Testing, sans Docker, une session jetable par page, 3 en parallèle, ignoré si la CLI est absente ou si `SHIPGLOWS_FETCH_BROWSER=off`), puis Crawl4AI pour ce qui reste, en un seul appel `/crawl`. Mesuré sur 6 sites : 6 s au lieu de 13 s, et ≈ 1 s au lieu de 4 à 6 s pour une page statique seule. Jusqu'à dix URL par appel. Options : `--query "..."` (ne garde que les passages pertinents : filtre par mots en HTTP, BM25 dans Crawl4AI, objectif Parallel en secours), `--full` (page ou flux entier au lieu du contenu principal/résumés), `--max-chars` (40 000 par défaut, `0` = tout), `--provider` (`--provider alexandria` pour demander directement la fiche structurée d'une URL routée), `--transcribe`, `--lang`. Les bandeaux cookies et la navigation sont retirés ; une page toujours bloquée ou illisible après les paliers gratuits passe en secours aux paliers payants : Alexandria (pour les URL routées), DeepSeek, Firecrawl puis Parallel, sauf avec `--no-paid` (ou `SHIPGLOWS_FETCH_PAID=off`), qui saute Alexandria, le navigateur cloud Kernel, DeepSeek, Firecrawl et Parallel et s'arrête aux étages gratuits. Exit 3 : une URL a échoué partout.

Pas de mode furtif ni de contournement anti-bot : les sites protégés passent par l'API Firecrawl.

## Alexandria : sources structurées pour la recherche

[Firecrawl Alexandria](https://docs.firecrawl.dev/features/alexandria) est un catalogue d'environ 640 fournisseurs de données typées et sourcées (≈ 4 500 outils, 37 catégories : dépôts SEC et registres d'entreprises, droit et réglementation, littérature scientifique et essais cliniques, vulnérabilités, paquets, emplois, prix, immobilier, réseaux sociaux…). Il entre dans la recherche ShipGlows de quatre façons :

1. **`shipglows-search`** : chaque requête (et son `--objective`) est rapprochée gratuitement du catalogue, en parallèle de la recherche web. La sortie ajoute `alexandria_tools` (fournisseur, capacité, prix, description) : ce sont les sources primaires structurées à interroger au lieu de scraper des pages. Les opérateurs `site:`/`-mot`/`after:` sont retirés avant ce rapprochement. `SHIPGLOWS_SEARCH_ALEXANDRIA=off` le désactive.
2. **`shipglows-fetch`, secours structuré** : lorsqu'une URL qui correspond à une route (tableau ci-dessous, `shipglows-alexandria routes`) échoue sur les paliers gratuits — ou avec `--provider alexandria` — elle est lue comme l'enregistrement derrière la page : JSON compact (champs vides, horodatages techniques, doublons HTML des champs texte et listes volumineuses retirés sauf `--full`), une requête par URL, 3 en parallèle, sans navigateur. Sinon, les paliers payants suivants (DeepSeek, Firecrawl, Parallel) prennent le relais.
3. **`shipglows-fetch`, indices** : pour une page lue autrement, la sortie ajoute `alexandria_tools`, les outils du même site qui acceptent cette URL (classés par motif d'URL documenté ; découverte gratuite, en parallèle, cache d'une semaine par domaine dans le dossier temporaire). Exemple : un dépôt GitHub lu en HTTP propose `github-com/repositories/releases`, `issues`, `repo_advisories`… `SHIPGLOWS_FETCH_ALEXANDRIA_HINTS=off` les coupe.
4. **`shipglows-alexandria`** : `find --query "…"` / `--url` / `--provider` (gratuit), `run <fournisseur> <capacité> --options '{…}'` (payant, plafonné), et les index Firecrawl gratuits `papers "<question>"` (littérature biomédicale et arXiv : métadonnées, résumés, identifiants), `paper <id> --query "…"` (passages du texte intégral) et `gov "<question>"` (droit fédéral et des États américains, règlements, décisions ; filtres `--jurisdiction us-ca`, `--court`, `--cites`, `--domain`).

| Route | Capacité | Pourquoi |
|-------|----------|----------|
| `npmjs.com/package/<nom>` (et `/v/<version>`) | `npmjs-com/packages/get_package(_version)` | défi anti-bot ; `--full` ajoute le README |
| `pypi.org/project/<nom>/` | `pypi-org/packages/project` | ≈ 2 k caractères au lieu de ≈ 53 k ; sans le README |
| `crates.io/crates/<nom>` | `crates-io/packages/get_crate` | application JavaScript |
| `hub.docker.com/_/<image>`, `/r/<org>/<image>` | `hub-docker-com/container-images/get_repository` | application JavaScript |
| `huggingface.co/<org>/<modèle>`, `/datasets/…` | `huggingface-co/hub/card` | carte du modèle ou du jeu de données |
| questions Stack Exchange | `stackexchange-com/questions/question` | défi anti-bot ; question + réponses en Markdown |
| fils Reddit (`/r/<sub>/comments/<id>`) | `scrapecreators/reddit/post-comments` (1 crédit) | Reddit bloque le scraping ; post + commentaires |
| posts X (`/status/<id>`) | `x-com/posts/lookup` | connexion exigée sur la page |
| posts LinkedIn (`/posts/…`) | `scrapecreators/linkedin/post` (1 crédit) | connexion exigée sur la page |
| `arxiv.org/abs|pdf|html/<id>` | `arxiv-org/papers/get_paper` | métadonnées et résumé |
| `pubmed.ncbi.nlm.nih.gov/<pmid>/` | `pubmed-ncbi-nlm-nih-gov/publications/article` | résumé structuré, MeSH ; références sauf `--full` |
| `pmc.ncbi.nlm.nih.gov/articles/PMC<n>/` | `pubmed-ncbi-nlm-nih-gov/publications/full_text` | texte intégral par sections |
| `europepmc.org/article/…` | `europepmc-org/publications/get` | articles liés sauf `--full` |
| `nature.com/articles/<id>` | `nature-com/papers/get_article` (`--full` : `get_article_text`) | références sauf `--full` |
| `doi.org/10.…` | `doi-org/identifiers/resolve` | métadonnées du DOI sans passer par l'éditeur |
| `clinicaltrials.gov/study/NCT…` | `clinicaltrials-gov/clinical-trials/study` | application JavaScript ; protocole et résultats, centres sauf `--full` |
| EUR-Lex (`?uri=CELEX:…`) | `eu-institutions-law-eur-lex-official/law/act` (`--full` : `act_text`) | ≈ 4 k caractères au lieu de ≈ 415 k pour le RGPD |
| `law.cornell.edu/uscode/text/…`, `/cfr/text/…` | `law-cornell-edu/legislation/get_us_code_section` / `get_cfr_section` | texte de la section |
| `annuaire-entreprises.data.gouv.fr/entreprise/…` | `recherche-entreprises-api-gouv-fr/companies/get_company` | fiche entreprise structurée |
| `data.inpi.fr/entreprises/<siren>` | `data-inpi-fr/intellectual-property-registers/get_company` | application JavaScript |
| `cve.org/CVERecord?id=CVE-…`, `nvd.nist.gov/vuln/detail/CVE-…` | `cve-org/vulnerabilities/cve_record` / `nvd-nist-gov/vulnerabilities/cve` | configurations CPE sauf `--full` |
| `ycombinator.com/companies/<slug>` | `ycombinator-com/companies/company` | fiche structurée |
| `apps.apple.com/…/id<n>` | `apps-apple-com/apps/app` | fiche structurée |
| `amazon.com/…/dp/<ASIN>` | `amazon-com/products/product` | captcha |

Chaque route a été exécutée en réel le 2026-12-03 avant ajout. La route Semantic Scholar a été retirée, car le fournisseur était limité en débit deux fois de suite ; l'outil reste proposé en indice. Sur npm, PyPI, Stack Overflow et GitHub, la cascade gratuite mettait ≈ 32 s et renvoyait pour npm et Stack Overflow une page de défi anti-bot ; Alexandria répond en un appel.

- **Coût** : prix catalogue par appel (5 crédits en général, 1 pour Reddit et LinkedIn), refusé au-delà de `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS` (5 par défaut ; `0` désactive l'exécution). Gratuits : `routes`, `find`, la découverte de `shipglows-search` et des indices, `papers`, `paper` et `gov` (solde vérifié inchangé le 2026-12-03). Chaque URL porte sa clé d'idempotence quotidienne (`x-request-id`) : relue le même jour UTC, elle rejoue la première réponse sans nouvelle facturation (vérifié). Le champ `credits` reste le prix catalogue. Certains outils coûtent bien plus (ex. `carbon-arc/analysis/text_to_insight` : 1 000 crédits) : le plafond les bloque, `--max-credits` les autorise au cas par cas.
- **Débit** : Firecrawl limite les requêtes simultanées d'une équipe : au plus 3 en parallèle, et un 429 est réessayé en respectant `Retry-After`.
- **Clé** : `FIRECRAWL_API_KEY` (Doppler `dotfiles/dev`). Absente : routes, indices et découverte sont sautés sans erreur.
- **Limites** : un enregistrement remplace la page, pas forcément tout son texte (pas de README PyPI, métadonnées arXiv plutôt que le PDF). Pour la page brute : `--provider http`. Un fournisseur qui exige des conditions d'utilisation renvoie l'URL d'acceptation (action d'un admin Firecrawl), puis la cascade continue.
- **Étendre** : `shipglows-alexandria find --url <url> --detail` liste les outils du domaine et leurs options. Ajouter une route seulement si l'enregistrement couvre ce qu'un agent lit sur la page et si le HTTP gratuit est nettement plus gros ou bloqué ; l'exécuter en réel avant de l'ajouter.

## agent-browser

`npm i -g agent-browser` suffit en mode cloud Kernel (sans Chrome local), et `agent-browser install` (Chrome for Testing, ~200 Mo) complète le mode local ; sans lui, `shipglows-fetch` saute ce palier. `shipglows-browse` transmet tout à `agent-browser` avec : session `shipglows` jetable (ou `--session`), `AGENT_BROWSER_CONTENT_BOUNDARIES=1`, `AGENT_BROWSER_MAX_OUTPUT=50000`. `--profile`, `--auto-connect`, `--cdp`, `--state` (navigateur personnel) et `KERNEL_PROFILE_NAME` (profil cloud persistant) sont refusés sauf `SHIPGLOWS_BROWSE_ALLOW_PERSONAL=1`. En mode cloud Kernel (`-p kernel` / `--provider kernel` ou `SHIPGLOWS_BROWSE_PROVIDER=kernel|auto`), la clé `KERNEL_API_KEY` vient de Doppler `dotfiles/dev`, avec par défaut `KERNEL_HEADLESS=true`, `KERNEL_STEALTH=false` et `KERNEL_TIMEOUT_SECONDS=300` (session `shipglows-fetch` éphémère bornée sans profil persistant). Identifiants : coffre `agent-browser auth save|login`, jamais dans un prompt. Les extensions se testent avec `s extension-lab`.

## Nouvel ordinateur

1. Installer Docker Desktop (`winget install Docker.DockerDesktop`) et le lancer.
2. Lancer l'installeur ShipGlows : il crée les commandes et démarre la stack si Docker tourne. Sinon : `shipglows-scraping up`.

`up` crée une seule fois `local/scraping/.env` (ignoré par Git) avec le token Crawl4AI : sans token, Crawl4AI n'écoute que dans son conteneur. Les conteneurs ont `restart: unless-stopped` et redémarrent avec Docker Desktop.

## Réglages

- `SHIPGLOWS_SEARXNG_URL`, `SHIPGLOWS_CRAWL4AI_URL` : autre adresse ; `off` désactive le fournisseur local.
- Stack injoignable : `shipglows-search`/`shipglows-fetch` la relancent en arrière-plan (Docker Desktop compris) et passent au fournisseur suivant pour la requête en cours. `SHIPGLOWS_SCRAPING_AUTOSTART=off` désactive ce redémarrage.
- `SHIPGLOWS_FETCH_ALEXANDRIA=off` : désactive le palier Alexandria et ses indices ; `SHIPGLOWS_FETCH_ALEXANDRIA_HINTS=off` coupe seulement les indices ; `SHIPGLOWS_SEARCH_ALEXANDRIA=off` coupe les outils proposés par `shipglows-search` ; `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS` plafonne le prix d'un appel (5 par défaut, `0` = jamais).
- `SHIPGLOWS_FETCH_HTTP=off` : désactive la lecture HTTP simple (tout passe par le navigateur).
- `SHIPGLOWS_BROWSE_PROVIDER=local|kernel|auto` : choisit le moteur de `shipglows-browse` et du palier navigateur de `shipglows-fetch` (`auto` passe sur Kernel dès que `KERNEL_API_KEY` est présent sous Doppler `dotfiles/dev`, sinon Chrome local ; `--provider local` ou `-p local` force le mode local ; `KERNEL_TIMEOUT_SECONDS=300`, `KERNEL_HEADLESS=true`, `KERNEL_STEALTH=false` par défaut, `KERNEL_PROFILE_NAME` refusé sauf `SHIPGLOWS_BROWSE_ALLOW_PERSONAL=1`).
- `SHIPGLOWS_YOUTUBE_SUBTITLES=off`, `SHIPGLOWS_YOUTUBE_TRANSCRIBE=auto|force|off`, `SHIPGLOWS_YOUTUBE_LANGS=fr,en` : pilotage YouTube sans cookies (`yt-dlp`, puis `ffmpeg` + Whisper Groq/OpenAI).
- Un service arrêté ou une réponse vide passe au fournisseur suivant après une seule tentative. `--after-date` et `--location` sautent SearXNG.

## Limites

- Les moteurs amont de SearXNG (Google, Bing, DuckDuckGo…) peuvent limiter une IP qui interroge beaucoup : la cascade bascule alors sur Firecrawl.
- Crawl4AI n'a pas de proxies résidentiels : les sites très protégés restent pour l'API Firecrawl.
