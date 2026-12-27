---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-geo-ai-citations-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - skills/406-sg-seo/references/seo-ai-visibility-review.md
  - skills/406-sg-seo/references/gsc-evidence-workflow.md
  - skills/201-sg-enrich/SKILL.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - tools/shipglows_seo_audit.py
  - tools/shipglows_gsc.py
depends_on: []
supersedes: []
evidence:
  - "Synthèse critique 2026 des dossiers drive-seo-lot-03/04/06/07, Income School Project 24 (Blog Post Recipe 2021, volatilité snippets 71,43 %), SEO Buddy Checklist (91 pts) et Matthew Woodward (BWT)."
  - "Documentation officielle Google Search Central (AI Overviews France juil. 2026, AI Mode query fan-out, Google-Extended, JSON-LD pré-indexation, GSC scope generativeAi mai 2026), OpenAI, Anthropic, Perplexity et Bing Webmaster Tools / IndexNow."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/seo-geo-ai-citations-playbook.md selon 99-integration-manifest.md."
---

# Playbook — Visibilité Citations IA / GEO, Answer Targets & Bing / IndexNow (2026)

**Feuille conditionnelle directe (zéro chaînage vers des feuilles locales sœurs).**

## Activation Gate

Charger cette feuille lorsque l’audit, la mise en ligne, le suivi mensuel ou l’enrichissement concerne :

- les Aperçus IA / AI Mode de Google, ChatGPT Search, Perplexity, Claude Search ou Microsoft Copilot ;
- la structuration de passages atomiques citables (*Answer Targets* 2026) et l’*Information Gain* ;
- les règles `robots.txt` des crawlers IA, les conflits WAF/Cloudflare, le rendu HTML brut vs JS, le JSON-LD SSR ou `/llms.txt` ;
- **Bing Webmaster Tools**, **IndexNow** ou la mesure mensuelle des clics/citations IA (`scope: generativeAi`).

Ne pas charger pour des micro-retouches CSS ou des corrections internes sans impact découverte IA.

## Frontières de handoff (zéro duplication)

- **Offre & *free-tools* d’acquisition SEO/AEO** : `skills/references/offer-and-gtm-growth-doctrine.md`.
- **Autorité off-site, listicles, RP réactives, pages *Alternative to X*** : `skills/references/editorial-pr-and-authority-outreach-playbook.md`.
- **Authentification GSC, `report-monthly` & JSON `seo-visibility`** : `skills/406-sg-seo/references/gsc-evidence-workflow.md`.
- **Preuves/VoC, urgence authentique & anti-slop** : `proof-testimonials-and-voc-doctrine.md`, `authentic-urgency-doctrine.md`, `editorial-anti-slop-contract.md`.

> [!CAUTION]
> **Règle impérative de Diane (`conversion-pages-and-copy-approval-doctrine.md`) :** toute modification — **même d’un seul mot** — d’un texte commercial visible (hero, titre commercial, CTA, encart offre dans un article/FAQ décisionnelle) exige un **prompt de validation explicite avant/après auprès de Diane** avant toute édition. **Zéro promesse** de citation IA, de position 0 ou de trafic garanti.

---

## 1. Des *Answer Targets* 2021 aux citations RAG / GEO 2026

En 2021, l’*Answer Target* (Project 24 : ≤ 300 car.) visait un *Featured Snippet* (déjà **71,43 % de rotation annuelle**). En 2026 — avec **Google AI Overviews** (déployé en France le 22 juillet 2026), **AI Mode** (*query fan-out* + RAG), **ChatGPT Search**, **Perplexity** et **Claude Search** — les définitions encyclopédiques sont absorbées en **zéro-clic**. L’objectif devient d’être **la source primaire citable à fort *Information Gain*** sur des questions où le lecteur a encore une raison réelle de cliquer (méthode reproductible, tableau daté, outil gratuit, preuve terrain, offre vérifiée).

### 1.1 Standard du passage atomique citable (40–60 mots)

- **Placement** : immédiatement sous un `<h2>` ou `<h3>` formulé comme une vraie question client ou une sous-décision concrète.
- **Phrase 1 directe** : sujet nommé + verbe + conclusion chiffrée ou règle de décision claire (suivie de 1–2 phrases de condition/nuance/preuve).
- **100 % autonome hors contexte** : nommer explicitement l’entité, le produit ou le concept — **zéro pronom orphelin** (« il », « cela », « cette méthode ») et **zéro renvoi anaphorique** (« comme vu ci-dessus »).
- **Portée & limite collées dans le bloc** : date, pays, public et condition d’applicabilité intégrés *dans* le même passage atomique (crucial en juridique, technique et santé/YMYL pour éviter qu’un LLM ne transforme une nuance en vérité absolue).

### 1.2 Séquence d’ouverture modernisée & couverture *Query Fan-Out*

1. **Titre `<h1>` / `<title>` honnête** aligné sur l’intention (zéro clickbait).
2. **Contexte problème (2–3 phrases max)** : zéro intro IA générique, zéro définition scolaire.
3. **Réponse directe atomique (40–60 mots ou tableau/liste compacte)** avec date/périmètre.
4. **Relance de valeur (*Read On* utile, 1–2 phrases)** : annonce ce qu’un résumé IA ne remplace pas (protocole, tableau comparatif vérifié, calculateur, cas vécu, pièges).
5. **Sections `<h2>`/`<h3>` couvrant le *query fan-out*** : traiter dans la même page pilier les sous-questions naturelles parallèles (critères de choix, coûts/seuils, limites, alternatives, erreurs fréquentes, mise en œuvre) sans découper en micro-articles redondants.

---

## 2. Les 6 sources légitimes d’*Information Gain* (anti-paraphrase IA)

Résumer le Top 10 de Google produit **0 % d’*Information Gain*** (méthode `R.U.E.` fermée interdite comme unique source). Ancrer chaque page importante sur au moins **1 des 6 apports originaux** :

1. **Observation / test produit de première main** : protocole reproductible, captures non retouchées, mesures datées, limites constatées.
2. **Données propriétaires anonymisées** : agrégats/benchmarks internes avec méthodologie, taille d’échantillon et date visibles (zéro PII).
3. **Citation d’expert / praticien nommé** avec consentement explicite de publication.
4. **Synthèse VoC anonymisée** : frictions/objections réelles issues du support ou de communautés (séparation stricte « vocabulaire VoC ≠ preuve statistique »).
5. **Comparatif HTML `<table>` factuel et daté** : 2–5 options selon critères mesurables, unités, devises TTC, pays éligibles et limites réelles (jamais un tableau collé en image).
6. **Outil gratuit utilitaire / artefact interactif** : calculateur, diagnostic, checklist vérifiable (coordonné avec `offer-and-gtm-growth-doctrine.md`).

**Proximité affirmation–source & *Entity Home*** : placer chaque source primaire datée **dans la même phrase ou juste après** le chiffre/fait/loi (jamais reléguée en bloc générique de pied de page). Maintenir un nom de marque, d’auteur et d’organisation identique entre texte visible, pages de confiance, `sameAs` et JSON-LD.

---

## 3. Hygiène technique des crawlers IA (2026)

Exécuter d’abord **`shipglows-seo-audit page <url>` / `site <url>`** (100 % gratuit, déterministe).

| Couche | Règle 2026 | Pièges & nuances critiques |
| --- | --- | --- |
| **`robots.txt` à 3 niveaux** | 1. **Training** : `GPTBot`, `ClaudeBot`, `Google-Extended`, `Applebot-Extended`, `CCBot` (choix éditorial propriétaire).<br>2. **Search Retrieval** : `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot` (**autoriser** sur pages publiques pour rester citable).<br>3. **On-Demand Fetch** : `ChatGPT-User`, `Claude-User`, `Perplexity-User`. | • **`Google-Extended` ne bloque NI Google Search, NI AI Overviews, NI AI Mode** (pilotés par `Googlebot` + `nosnippet` / `data-nosnippet` / `max-snippet`).<br>• `ChatGPT-User` et `Perplexity-User` peuvent ignorer `robots.txt` ; `Claude-User` le respecte.<br>• **WAF / Cloudflare** : un réglage *Block AI Bots* peut écraser `robots.txt` et couper silencieusement `OAI-SearchBot` ou `PerplexityBot` → vérifier par probe HTTP.<br>• Délai de propagation `robots.txt` : ~24 h. |
| **HTML brut vs rendu JS** | **100 % du contenu critique**, réponses atomiques, tableaux, liens internes et sources en **HTML SSR / SSG**. | La majorité des bots IA ne rendent pas le JS client : un shell JS vide = invisible au RAG. |
| **JSON-LD en SSR** | `Article`/`BlogPosting`, `Organization`, `Person`, `BreadcrumbList`, `SoftwareApplication`/`Product` alignés au visible. | Le JSON-LD alimente le graphe d’entités **en pré-indexation** (non lu à la volée pendant le prompt). **`FAQPage` rich results retirés le 7 mai 2026** ; `HowTo` sept. 2023. |
| **`/llms.txt`** | Optionnel et court (index Markdown des pages canoniques) pour SaaS/docs. | **Zéro sur-promesse** : non requis par Google et aucune citation garantie. |

---

## 4. Protocole Bing Webmaster Tools & IndexNow (levier critique Copilot & ChatGPT Search)

**Microsoft Copilot** s’appuie directement sur l’index Bing, et **ChatGPT Search** combine l’index Bing et `OAI-SearchBot` pour le *grounding* temps réel. Ignorer Bing crée une invisibilité directe dans ces moteurs IA.

1. **Onboarding express (2 min/site)** : importer les propriétés vérifiées et sitemaps dans Bing Webmaster Tools **directement depuis Google Search Console** (zéro DNS supplémentaire).
2. **Déploiement IndexNow** : exposer `/<key>.txt` à la racine du site et notifier `https://api.indexnow.org/indexnow` (ou via Cloudflare *Crawler Hints* / hook post-déploiement Vercel) à chaque publication, mise à jour substantielle (`updatedDate`) ou `301`/suppression — recrawl quasi immédiat au lieu de jours/semaines.
3. **Accès bots** : vérifier dans `robots.txt` et le WAF que `bingbot` **et** `OAI-SearchBot` ne sont ni bloqués ni challengés par un CAPTCHA.
4. **Suivi GEO BWT mensuel** : consulter le rapport **AI Performance** (requêtes de *grounding* et citations Copilot/Bing) et déclarer les **Connected Pages** officielles (cohérentes avec `sameAs`).

---

## 5. Mesure honnête de la visibilité IA

- **Données officielles GSC (`shipglows-gsc.sh report-monthly`)** : utilise `scope: generativeAi` (historique depuis le **18 mai 2026** ; Web texte, Web multimodal, Discover ; **pas** de position moyenne ni de dimension requête). Calcul exact : `part IA = clics IA / clics Web ordinaires` (ne jamais sommer les pages pour estimer le total propriété ; `null` ≠ `0`).
- **Panel mensuel reproductible (10–20 requêtes non-marquées)** : questions clients réelles stables (langue/marché identiques) testées sur surface autorisée (ChatGPT Search / Perplexity / Google AI Overviews), consignant résumé, URLs réellement citées, concurrents nommés et mentions tierces publiques (ex. Reddit, presse).
- **Discipline d’honnêteté** : distinguer signal observé et causalité prouvée ; **zéro promesse** de citation, position ou part de voix.

---

## 6. Checklist, grille d’audit GEO & exemples Avant / Après

### Checklist opérationnelle (8 points)
- [ ] Passages atomiques 40–60 mots sous H2/H3 interrogatifs/décisionnels, 0 pronom orphelin, portée/date collées dans le bloc.
- [ ] ≥ 1 source d’*Information Gain* vérifiable présente (test, données propres, tableau HTML `<table>` daté, outil gratuit).
- [ ] Sources primaires datées placées juste à côté de chaque chiffre/loi/version (*claim-source proximity*).
- [ ] Parité HTML brut vs JS validée (`shipglows-seo-audit`), JSON-LD SSR fidèle au visible.
- [ ] `robots.txt` à 3 niveaux + probe WAF vérifiant `OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `bingbot`, `Googlebot`.
- [ ] Bing Webmaster Tools importé + IndexNow actif + *Connected Pages* alignées `sameAs`.
- [ ] Suivi GSC `scope: generativeAi` + panel 10–20 requêtes non-marquées (sans promesse de citation).
- [ ] YMYL santé/addiction respecté + validation Diane avant tout mot commercial/CTA modifié.

### Grille d’audit rapide GEO

| Dimension | Conforme (Vert) | À corriger (Orange/Rouge) |
| --- | --- | --- |
| **Accessibilité bots RAG** | `OAI-SearchBot`, `PerplexityBot`, `bingbot`, `Googlebot` HTTP 200 non challengés | Blocage WAF/Cloudflare ou `robots.txt` trop large |
| **Rendu HTML brut** | Texte principal + tableaux + JSON-LD présents sans JS | Shell JS vide ou tableaux en images PNG |
| **Citabilité** | Passages 40–60 mots autonomes + sources adjacentes + `<table>` daté | Pavés flous, pronoms orphelins, affirmations sans source |
| **Bing / IndexNow** | BWT importé + push IndexNow actif + suivi *AI Performance* | Absent ou `bingbot` bloqué |
| **Mesure** | `generativeAi` mensuel + panel 10–20 requêtes stables | Promesse « citation garantie » ou confusion `null` = `0` |

### Exemples Avant / Après

1. **Passage atomique *Answer Target* (comparatif monétisation / SaaS)** :
   - *Avant (2021 + fluff IA)* : *« Dans le monde en constante évolution du digital, Ezoic est un levier incontournable sans seuil minimum de trafic. Poursuivez pour installer 15 emplacements publicitaires. »* *(Faux/périmé + destructeur CWV + opener IA.)*
   - *Après (2026 — 54 mots + portée datée)* : *« En décembre 2026, Mediavine Journey accepte les sites français dès 5 000 sessions mensuelles (domaine > 4 mois), tandis qu’Ezoic exige 250 000 utilisateurs actifs mensuels (seuil relevé en février 2026) et Raptive 25 000 pages vues avec ≥ 50 % de trafic anglophone. Le tableau ci-dessous compare éligibilité FR, impact Core Web Vitals et revenu net. »*
2. **Hygiène `robots.txt` & WAF** :
   - *Avant* : activation du bouton Cloudflare *Block all AI bots* en pensant bloquer uniquement l’entraînement, ce qui coupe aussi `OAI-SearchBot` et `PerplexityBot` tout en croyant que bloquer `Google-Extended` retire le site des AI Overviews.
   - *Après* : politique `robots.txt` explicite en 3 niveaux (`training` décidé séparément, `search_retrieval` ouvert), exception WAF vérifiée par probe HTTP `shipglows-seo-audit`, et rappel que les Aperçus IA Google dépendent de `Googlebot` + `max-snippet`.
3. **Passage atomique YMYL Santé / Addiction (Claiire / NoCocaine)** :
   - *Avant* : *« De nombreuses études montrent que notre méthode garantit de stopper les envies en 7 jours sans effort. Essayez avant la fin de l’offre ! »*
   - *Après* : *« En addictologie clinique, un épisode aigu de craving atteint généralement son pic en quelques minutes puis décroît le plus souvent en 15 à 30 minutes, avec des variations selon les déclencheurs [source clinique primaire datée HAS/NIDA]. Ces repères ne remplacent pas un avis médical : en cas de détresse aiguë, contacter le 15, le 112 ou Drogues Info Service (0 800 23 13 13). »*

---

## 7. Filtres légaux FR/UE 2026, YMYL & zéro dark pattern

- **AI Act UE (Règlement 2024/1689, Art. 50 — 2 août 2026)** : informer clairement les utilisateurs interagissant avec une IA, marquer les médias synthétiques, et assurer un contrôle éditorial humain effectif (surtout sur les sujets d’intérêt public et santé).
- **Transparence commerciale & droit d’auteur** : mention explicite + `rel="sponsored"` avant tout lien affilié (**Loi 2023-451**), zéro *Scaled Content Abuse*, zéro fabrication de statistiques/études/citations.
- **YMYL Santé / Addiction (Claiire, NoCocaine)** : sources *peer-reviewed* obligatoires, nuance et limite médicale **collées dans le même passage atomique**, aide d’urgence en tête sans pitch commercial, zéro urgence promo/FOMO.
- **Règle impérative de Diane** : zéro changement silencieux (même 1 mot) sur un texte commercial visible ou CTA (`conversion-pages-and-copy-approval-doctrine.md`).
