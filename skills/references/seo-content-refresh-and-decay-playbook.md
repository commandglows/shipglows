---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 201-sg-enrich
scope: seo-content-refresh-and-decay-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/201-sg-enrich/SKILL.md
  - skills/201-sg-enrich/references/enrichment-workflow.md
  - skills/406-sg-seo/SKILL.md
  - skills/406-sg-seo/references/gsc-evidence-workflow.md
  - skills/references/content-quality-rubric.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - tools/shipglows_gsc.py
  - tools/editorial_slop_probe.py
depends_on: []
supersedes: []
evidence:
  - "Synthèse critique 2026 des dossiers drive-seo-lot-03/04/05/06/07, Ahrefs Academy (5.4 Blog Audit), Matthew Woodward (S11 #01 Quick Wins & #07 Content Updates), Income School Project 24 (Interlinking) et SEO Buddy."
  - "Alignement direct sur shipglows-gsc, ContentGlows record_seo_change / get_search_console_impact, Google dateModified guidance et jugement Mehta sept. 2025 (NavBoost)."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/seo-content-refresh-and-decay-playbook.md selon 99-integration-manifest.md."
---

# Playbook — Rafraîchissement d’articles, Content Decay & Content Relaunch (`201-sg-enrich`, 2026)

**Feuille conditionnelle directe (zéro chaînage vers des feuilles locales sœurs).**

## Activation Gate

Charger cette feuille lorsque le travail (`201-sg-enrich` ou `406-sg-seo monitoring/audit`) porte sur :

- la détection ou la remédiation du déclin éditorial (*Content Decay*) via Google Search Console ou ContentGlows ;
- un audit de blog / tri du parc existant (*Conserver / Rafraîchir / Réécrire / Fusionner+301 / Noindex-410*) ;
- un rafraîchissement *Striking Distance* (positions 4–20) ou une défense préventive des top performers ;
- la mise à jour d’un article existant sans casser ce qui génère déjà des clics ni pratiquer de *freshness fakery*.

Ne pas charger pour la création d’un article neuf ni pour une correction typographique isolée.

## Frontières de handoff (zéro duplication)

- **Acquisition GSC read-only & `record_seo_change` / `get_search_console_impact`** : `skills/406-sg-seo/references/gsc-evidence-workflow.md`.
- **Preuves/VoC, urgence authentique, pages commerciales & copy** : `proof-testimonials-and-voc-doctrine.md`, `authentic-urgency-doctrine.md`, `conversion-pages-and-copy-approval-doctrine.md`.
- **Anti-slop FR/EN & notation globale** : `editorial-anti-slop-contract.md` (`tools/editorial_slop_probe.py`) et `content-quality-rubric.md`.
- **Exécution *content-only* sans build** : pour des articles, liens internes, métadonnées ou Markdown purs → **zéro build, test, lint, `astro sync` ni compilation** ; vérification par lecture directe des fichiers modifiés et du schéma déclaré.

> [!CAUTION]
> **Règle impérative de Diane (`conversion-pages-and-copy-approval-doctrine.md`) :** même pendant un rafraîchissement `201-sg-enrich`, toute modification — **même d’un seul mot** — d’un texte commercial visible (CTA, encart d’offre, titre commercial, promesse produit, FAQ décisionnelle) exige un **prompt de validation explicite avant/après auprès de Diane** avant édition.

---

## 1. Détection multi-signaux du *Content Decay* (stack gratuite)

Auditer et optimiser le parc existant **avant** de produire du neuf (capital backlinks déjà acquis, avantage fraîcheur, réalignement d’intention rapide). **Toujours séparer les requêtes de marque et hors-marque** avant de conclure.

| Signal | Mesure / seuil objectif | Source ShipGlows | Cause probable |
| --- | --- | --- | --- |
| **Chute CTR à position stable** | Perte relative CTR **> 20 %** sur 28 j vs 28 j préc. (impressions ±10 %, position ±1) | `shipglows-gsc.sh ctr-alerts` ou ContentGlows `get_search_console_impact` | AI Overview, titre/meta désalignés, concurrent plus frais ou vidéo dominante |
| **Érosion tendancielle** | Baisse continue des clics/impressions sur **3 mois complets** vs trimestre préc. ou N-1 (hors saisonnalité) | `report-monthly` + `performance` (`page`, `query`, `country`, `device`) | Obsolescence, dérive d’intention SERP, meilleur *Information Gain* concurrent |
| **Striking Distance Tier 1** | Position moyenne **4–10** + fortes impressions + CTR inférieur à la courbe propre du site | `performance --dimensions page query` (API gratuite 50 000 lignes/j) | Levier rapide : réponse directe, entités manquantes, preuves, titre, liens entrants |
| **Striking Distance Tier 2** | Position moyenne **11–20** + fort *Business Potential* (2–3) | `performance --dimensions page query` | Format/intention 3 C décalés, manque de profondeur utile ou maillage faible |
| **Cannibalisation multi-URLs** | **≥ 2 URLs** captent chacune **≥ 15 %** des impressions sur la même requête hors-marque (ou alternent en pos.) | `performance --dimensions query page` (90 j) | Fragmentation de signal → candidat à **Fusion + `301`** ou différenciation |
| **Obsolescence factuelle** | Millésimes dépassés, prix/API/lois caducs, captures d’anciennes UI, liens 404, termes flottants (« récemment ») | Audit direct du texte + sources primaires | Perte de confiance E-E-A-T et risque de citation fausse par les LLM |

> **Discipline de sprint — Quick Wins vs Chantiers structurels :** plafonner strictement à **5 opportunités *Quick Wins* actives par sprint** (pos. 4–10, CTR faible, maillage entrant manquant, réalignement format SERP, liens/captures cassés). Remonter en `Chantier potentiel` (`406-sg-seo`) tout problème systémique (cannibalisation sur tout un pilier, > 10 % d’orphelines, CWV `INP > 200 ms` ou `LCP > 2,5 s`, refonte taxonomie).

---

## 2. Matrice de triage 5 voies (Blog Audit & Content Relaunch)

*Données requises avant arbitrage :* GSC **16 mois** + conversions/engagement analytics + backlinks connus + inspection SERP live (3 C + AI Overviews).

| Voie | Conditions de déclenchement | Action autorisée | Garde-fous critiques |
| --- | --- | --- | --- |
| **1. Conserver tel quel** | Trafic stable/croissant, Top 3 aligné 3 C, faits exacts, 0 cannibalisation. | Ne **pas** réécrire (optionnel : 1–2 liens entrants depuis de nouveaux articles). | Évite le *churn* inutile et le risque de casser un Top 3. |
| **2. Rafraîchissement ciblé** | (a) Défense préventive d’un **top performer** sur sujet évolutif ; (b) position 4–15 ; (c) perte CTR ou obsolescence partielle, mais intention alignée. | Garder URL/slug + sections qui rankent ; actualiser chiffres/lois/captures/liens ; ajouter 1 passage atomique 40–60 mots, 1 tableau daté ou 1 preuve originale ; ajouter 2–5 `[[wikilinks]]` entrants. | Préserver les passages Top 3 protégés ; `updatedDate` modifiée **uniquement** si apport substantiel. |
| **3. Réécriture structurelle** | L’intention/format SERP a basculé (ex. étude de cas → tutoriel pas-à-pas), contenu sans *Information Gain*, mais URL dotée d’ancienneté ou de liens. | **Conserver l’URL/slug** ; rebâtir le plan sur le format 3 C actuel et le *query fan-out* ; remplacer le fluff par des preuves originales (y compris **raccourcir** si boursouflé). | Valider tout changement de CTA/encart offre avec Diane ; ne jamais supprimer une section qui capte des requêtes secondaires utiles. |
| **4. Fusionner + `301`** | Cannibalisation avérée sur le même *Parent Topic* / la même intention, ou micro-articles minces redondants. | Choisir l’URL survivante (meilleur trafic + backlinks + slug durable) ; y fusionner la substance unique ; poser une **`301` directe** (0 chaîne `A→B→C`) dans `redirects.json` ; réécrire tous les `[[wikilinks]]` internes vers la cible finale. | Zéro lien interne pointant vers une URL redirigée ; retirer l’ancienne URL du sitemap. |
| **5. `noindex` ou `410 Gone`** | **`noindex`** : utile à l’humain mais 0 valeur SEO (filtres, tags vides, archives). **`410`** : obsolète, 0 clic/impression sur 16 mois, 0 conversion, 0 backlink utile, aucun équivalent. | **`<meta name="robots" content="noindex, follow">`** (retrait du sitemap) ou **`410 Gone`** (+ nettoyage des liens internes). Si backlinks utiles présents → `301` vers un hub parent, jamais `410`. | **Ne JAMAIS bloquer une URL `noindex` dans `robots.txt`**. **Ne jamais élaguer massivement un jeune site à faible autorité.** Ne pas désindexer les pages auteur riches (E-E-A-T). |

---

## 3. Protocole anti-régression en 6 étapes (`201-sg-enrich`)

### Étape 1 — Photographie Baseline & Zone protégée
- Capturer la baseline GSC (28 j + 3 mois) : clics, impressions, CTR, top requêtes (marque vs hors-marque) et URLs internes concurrentes.
- Lister explicitement les **passages protégés** (H2/H3, tableaux, définitions générateurs de clics en pos. 1–3) : **interdiction de les effacer**.
- Relire les contrats projet (`business.md`, `product.md`, `content-map.md`, `page-intent-map.md`, `claim-register.md`).

### Étape 2 — Verrou URL / slug & conformité
- **Ne JAMAIS changer l’URL ni le slug** d’un article sain lors d’un rafraîchissement (même pour optimiser le CTR ou un mot-clé).
- Préserver la locale exacte, le frontmatter, la voix de l’auteur et la compatibilité JSON-LD.

### Étape 3 — Test format SERP 3 C, audit factuel & *Information Gain*
- Vérifier le format dominant du Top 5 actuel : **autoriser le raccourcissement radical** si la page souffre de remplissage hors-intention (retour terrain vérifié : supprimer 22 000 mots hors-sujet a fait remonter les rangs).
- Auditer chaque chiffre, date, API, prix, loi FR/UE, capture et lien externe (réparer les 404). **Droit d’auteur (CPI art. L.122-4)** : lors des recherches en anglais, **ne jamais traduire un article étranger sans autorisation écrite** — produire uniquement une synthèse originale sourcée.
- Injecter ≥ 1 source d’*Information Gain* vérifiable (test terrain, données propres, tableau HTML daté, exemple chiffré, limites honnêtes). Sur YMYL santé/addiction (Claiire, NoCocaine) : sources *peer-reviewed* obligatoires.

### Étape 4 — Réécriture ciblée, UX anti-rebond & maillage orienté clic
- **UX anti-rebond (*NavBoost* : `goodClicks` / `lastLongestClicks`)** :
  - ligne de flottaison utile (titre + début de réponse visibles sans bannière géante) ;
  - ***Sticky Intro* (3–6 lignes max)** : zéro opener IA, confirmer au lecteur qu’il est au bon endroit, livrer l’essentiel ;
  - sommaire ancré sur guides longs, `<h2>`/`<h3>` lisibles au scan (~1 tous les 200–300 mots), images non cliquables vers `.png` bruts ;
  - vidéo intégrée légère (lazy/facade) **uniquement** si elle aide à comprendre ou si la SERP est vidéo ;
  - **zéro dark pattern** (pas de pop-up agressif ni mur opt-in bloquant un guide/étude publique).
- **Maillage interne orienté clic (sortant + rétro-maillage entrant)** :
  1. *Dire clairement où le lien mène* (ancre descriptive 2–7 mots, zéro « cliquez ici ») ;
  2. *Vendre le clic* (expliquer en une clause quel problème complémentaire la cible résout) ;
  3. *Anti-cannibalisation d’ancre* : ne jamais poser sur un lien sortant l’ancre exacte de la requête principale de la page courante ;
  4. **Rétro-maillage entrant** : ajouter **2 à 5 `[[wikilinks]]` entrants** contextuels depuis des pages existantes du cluster vers la page enrichie.
- **Verrou commercial Diane** : stop avant édition + prompt avant/après pour tout mot commercial ou CTA modifié.

### Étape 5 — Honnêteté stricte de fraîcheur (ZÉRO *Freshness Fakery*)
- **Mettre à jour `updatedDate` / `dateModified` UNIQUEMENT si la révision est substantielle** : ≥ **20–30 %** de matière factuelle/structurelle modifiée, mise à jour de chiffres/tarifs/lois/versions critiques, ajout d’une nouvelle section ou preuve originale, ou refonte d’intention.
- **Interdit** : changer la date ou le millésime du titre (« 2025 → 2026 ») pour une retouche orthographique, un ajustement mineur de lien ou une reformulation cosmétique.

### Étape 6 — QA, journalisation `record_seo_change`, IndexNow & attente J+28
- Contrôler les fichiers modifiés directement (zéro build sur contenu pur) + `tools/editorial_slop_probe.py diff --fail-on high` + notation `content-quality-rubric.md`.
- Vérifier que les FAQ/sous-questions correspondent strictement à *cette* page (zéro copier-coller d’un autre article) et ne promettre aucun rich snippet `FAQPage` (retiré le 7 mai 2026) ni `HowTo`.
- **Une fois réellement en ligne** (jamais sur un brouillon) : appeler `record_seo_change` (ContentGlows) avec la date publique exacte + déclencher **IndexNow** si configuré.
- **Fenêtre d’attente J+28 obligatoire** : laisser Google/Bing réévaluer sans sur-éditer la page pendant 28 jours, puis comparer J-28 vs J+1..28 (jour de changement exclu) via `get_search_console_impact` (sans attribuer une causalité absolue en cas de changements simultanés ou Core Update).

---

## 4. Checklist de contrôle `201-sg-enrich` (alignée `content-quality-rubric.md`)

- [ ] **Triage 5 voies validé** (pas d’enrichissement mécanique d’une URL à fusionner ou à laisser intacte).
- [ ] **Baseline GSC + passages Top 3 protégés** documentés ; URL/slug **verrouillés** (ou `301` directe approuvée).
- [ ] **Format SERP 3 C aligné** (zéro remplissage ; raccourcissement accepté si hors-intention).
- [ ] **Anti-slop (`editorial_slop_probe.py diff`)** : 0 `ai_opener`, 0 `unsubstantiated_claim`, 0 `buzzword_cliche`, 0 `antithesis_tic`, 0 `hedge_filler`, < 3 tirets cadratins `—` par paragraphe.
- [ ] **Information Gain & proximité source** : ≥ 1 apport original vérifiable, chiffres/lois sourcés à proximité, 0 traduction EN sans accord (CPI L.122-4), 0 fait/preuve inventés.
- [ ] **Maillage & FAQ** : 2–5 `[[wikilinks]]` entrants ajoutés, 2 règles éditoriales respectées, FAQ cohérente avec l’intention, 0 promesse `FAQPage`/`HowTo`.
- [ ] **Conformité FR/UE, YMYL & Diane** : `rel="sponsored"` + mention avant 1er lien si affiliation ; YMYL Claiire/NoCocaine (*peer-reviewed*, urgence sans CTA, 0 pression) ; validation Diane avant tout mot commercial/CTA modifié.
- [ ] **Fraîcheur honnête** : `updatedDate` modifiée uniquement si révision substantielle (≥ 20–30 % ou faits critiques).
- [ ] **Verdict rubric & suivi** : statut explicite (`ready` / `needs revision` / `blocked` / `publishable with caveats`), `record_seo_change` + IndexNow + revue J+28 planifiée.

---

## 5. Trois exemples concrets Avant / Après

### Exemple 1 — Faux refresh cosmétique vs vrai rafraîchissement anti-régression
- **Avant** : changement de titre *« Audit SEO 2024 »* → *« Audit SEO 2026 »* + `updatedDate` forcée + 150 mots de remplissage ajoutés en bas + suppression accidentelle du tableau comparatif H2 qui générait 65 % des clics sur `checklist audit seo gratuit`.
- **Après** : slug `/checklist-audit-seo/` et tableau H2 protégé intacts ; retrait des outils morts (`Mobile-Friendly Test` retiré déc. 2023, `FID` remplacé par `INP ≤ 200 ms`) ; ajout d’une vraie section crawlers IA 3 niveaux + vérification sitemap GSC (`sitemaps` API) ; mise à jour honnête de `updatedDate` + `record_seo_change` + contrôle J+28.

### Exemple 2 — Consolidation de 4 vieux articles cannibalisés
- **Avant** : 4 articles séparés (`checklist seo 2021`, `audit seo rapide`, `erreurs seo débutant`, `comment auditer son site`) avec 0 à 12 clics/mois chacun et des liens dispersés.
- **Après** : fusion dans **1 guide pilier** (*Parent Topic* : audit SEO débutant) sur l’URL la mieux liée, **`301` directes** dans `redirects.json` depuis les 3 doublons, réécriture de tous les `[[wikilinks]]` internes vers la cible survivante, retrait des 3 anciennes URLs du sitemap, suivi J+28.

### Exemple 3 — Refresh *Striking Distance* (position 9, CTR 0,9 %)
- **Avant** : 2 400 impressions/mois en position 9 ; 600 mots d’introduction vague avant la réponse ; 0 lien entrant depuis les articles forts du cluster.
- **Après** : inspection SERP live (le Top 5 ouvre par un tableau comparatif chiffré) → raccourcissement de l’intro en *Sticky Intro* + bloc atomique 50 mots, ajout d’un tableau daté et d’un exemple vécu vérifiable, réalignement `<title>`/`<meta description>` sans clickbait, ajout de 3 `[[wikilinks]]` entrants contextuels, `record_seo_change` + IndexNow + attente 28 j avant nouvelle retouche.
