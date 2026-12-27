---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-onpage-intent-eeat-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - skills/201-sg-enrich/SKILL.md
  - skills/references/seo-editorial-question-strategy.md
  - skills/references/public-author-and-social-identity-contract.md
  - skills/references/content-quality-rubric.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - tools/shipglows_seo_audit.py
depends_on: []
supersedes: []
evidence:
  - "Synthèse critique 2026 des dossiers drive-seo-lot-03/04/05/07, Kyle Roof (On Page SEO), Matt Diggity (Medic Buster Update), Jeffrey Smith (Keyword Modifiers), Matthew Woodward (Content Spec) et Ahrefs Academy (4.1, 5.1, 5.2, 7.2)."
  - "Recoupements Google Search Central 2024-2026 (dépréciations FAQPage 7 mai 2026, HowTo sept. 2023, Sitelinks Searchbox nov. 2024, Spammy Structured Markup, E-E-A-T/YMYL)."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/seo-onpage-intent-eeat-playbook.md selon 99-integration-manifest.md."
---

# Playbook — SEO On-Page Scientifique, Intention, Briefs, E-E-A-T / YMYL & Schema (2026)

**Feuille conditionnelle directe (zéro chaînage vers des feuilles locales sœurs).**

## Activation Gate

Charger cette feuille lorsque l’audit, le cadrage ou l’enrichissement porte sur :

- la qualification d’une intention de recherche (SERP live 3 C, modificateurs, *Business Potential 0–3*, *Traffic Potential*) ;
- la rédaction d’un brief SEO/GEO ou l’audit on-page scientifique (Groupes A/B/C, NLP/entités, *Tag Totals*, absence de bourrage) ;
- la création d’actifs éditoriaux naturellement citables (*Linkable Assets* HTML) ;
- l’audit/renforcement E-E-A-T, YMYL (santé, santé mentale, addiction) ou données structurées JSON-LD.

Ne pas charger pour un contrôle technique pur de sitemaps/redirections sans dimension sémantique, de crédibilité ou de schéma.

## Frontières de handoff (zéro duplication)

- **Sélection de question prioritaire** : `skills/references/seo-editorial-question-strategy.md`.
- **Identité d’auteur, `sameAs`, `ProfilePage` & registre `diane`** : `skills/references/public-author-and-social-identity-contract.md`.
- **Outreach PR réactif, listicles, annuaires, pages *Alternative to X* & newswires** : `skills/references/editorial-pr-and-authority-outreach-playbook.md`.
- **Outils gratuits GTM & offre 7 composantes** : `skills/references/offer-and-gtm-growth-doctrine.md`.
- **Preuves, témoignages, VoC & urgence authentique** : `skills/references/proof-testimonials-and-voc-doctrine.md` et `skills/references/authentic-urgency-doctrine.md`.
- **Anti-slop FR/EN & notation globale** : `skills/references/editorial-anti-slop-contract.md` et `skills/references/content-quality-rubric.md`.

> [!CAUTION]
> **Règle impérative de Diane (`conversion-pages-and-copy-approval-doctrine.md`) :** toute modification — **même d’un seul mot** — d’un texte commercial visible (hero, `<title>`/`<h1>` de page de vente, prix, promesse d’offre, CTA ou encart offre dans un article) exige un **prompt de validation explicite avant/après auprès de Diane** avant toute édition.

---

## 1. Intention de recherche (4 familles × 3 C) & Taxonomie des modificateurs

### 1.1 Le modèle des 3 C sur la SERP live (avant tout brief)

Les 4 intentions classiques (*Informationnelle*, *Investigation commerciale*, *Transactionnelle*, *Navigationnelle*) ne suffisent jamais. Avant de rédiger ou d’optimiser, inspecter la **SERP live** (même langue, même pays, mobile + desktop) pour qualifier les **3 C** :

1. **Content Type** (surface dominante) : guide éditorial, page produit, page catégorie, outil gratuit, fiche locale. *Règle :* si le Top 10 est 100 % éditorial, ne jamais y forcer une page de vente.
2. **Content Format** (structure dominante) : tutoriel pas-à-pas, liste/comparatif, guide débutant, étude de cas, calculateur/modèle, `X vs Y`. *(Ex. réécrire une étude de cas en tutoriel pas-à-pas aligné Top 10 débloque le rang sans nouveaux liens.)*
3. **Content Angle** (promesse dominante) : millésime actuel, niveau débutant vs avancé, rapidité/simplicité, gratuité, conformité FR/CNIL, approche chiffrée.

**Couche SERP 2026 obligatoire** : relever la présence d’**Aperçus IA / AI Overview**, de **vidéos dominantes** (impossible à battre en texte seul), de **forums/Reddit**, ou d’une **intention mixte/ambiguë** (SERP éclatée = plafond de trafic structurel).

**Deux tests anti-hors-intention** :
- *En création* : empathie sur le but réel avant de choisir la requête (ne jamais forcer un sujet technique précis sur une requête large au plus gros volume).
- *En audit (« Blind Peer Test »)* : masquer le titre et le mot-clé cible et demander à un lecteur neutre *« De quoi parle réellement ce texte ? »*.

### 1.2 Six familles de modificateurs de requêtes (FR / EN)

| Famille d’intention | Modificateurs typiques FR / EN | Risque zéro-clic / AIO | Format gagnant 2026 |
| --- | --- | :---: | --- |
| **1. Informationnel** | `qu’est-ce que`, `définition`, `comment fonctionne`, `pourquoi`, `guide`, `tutoriel`, `étapes` | **Élevé** (définitions) / **Moyen** (tutos) | Réponse directe *answer-first* + *Information Gain* (méthode, captures, cas chiffré, limites). |
| **2. Investigation commerciale** | `prix`, `tarif`, `coût`, `avis`, `test`, `meilleur`, `top`, `comparatif`, `gratuit vs payant` | **Faible à moyen** | Tableau comparatif daté à critères explicites + tests de première main + verdict par profil. |
| **3. Comparaison / Alternative** | `X vs Y`, `X ou Y`, `alternative à X`, `remplacer X`, `pourquoi quitter X` | **Faible** | Comparaison honnête point par point (avantages, limites, migration, prix TTC vérifié). |
| **4. Transactionnel / Outil** | `outil`, `logiciel`, `app`, `calculateur`, `simulateur`, `modèle`, `checklist`, `essai gratuit` | **Très faible** | *Message matching* immédiat ou *free-tool* interactif SSR + pont honnête vers l’offre. |
| **5. Dépannage / Douleur aiguë** | `ne marche pas`, `erreur`, `bloqué`, `résoudre`, `comment arrêter`, `crise`, `rechute` | **Moyen** | Arbre de diagnostic/correctifs vérifiés. **En santé/addiction** : urgence/secours d’abord, zéro pitch. |
| **6. Contextuel / Local / FR** | `en France`, `conforme CNIL`, `RGPD`, `tarif TTC`, `pour PME`, `[ville]` | **Faible** | Ancrage réglementaire/marché FR réel (zéro clonage mécanique de pages villes). |

---

## 2. Priorisation Valeur Business (0–3) & Quatuor d’évaluation

### 2.1 Grille *Business Potential* (0 à 3)

| Score | Définition | Décision éditoriale | Adaptation stricte YMYL (Claiire / NoCocaine) |
| :---: | --- | --- | --- |
| **3** | Le produit est la **solution directe** au problème cherché. | **Priorité absolue** (BoFu / MoFu fort). | Aide directe structurée (ex. gérer un craving, suivi quotidien) — aide immédiate d’abord, zéro pression. |
| **2** | Le produit s’intègre **naturellement** au workflow, même si le lecteur peut faire sans. | **Priorité haute** (*Product-Led Content*). | Guide pratique validé scientifiquement prolongeant la méthode sans promesse de guérison. |
| **1** | Mention du produit **marginale / tangentielle**. | **Rejeté par défaut**, sauf exception *Linkable Asset* stratégique ou pilier E-E-A-T documenté. | Ressource de référence sourcée PubMed/INSERM renforçant E-E-A-T, zéro pitch commercial forcé. |
| **0** | Aucun lien naturel avec l’offre ni l’audience. | **Rejet systématique**, quel que soit le volume brut. | Hors périmètre d’aide ou hors expertise démontrable → ne pas publier. |

### 2.2 Quatuor d’évaluation (rejet des métriques vanité isolées)

Ne **jamais** arbitrer sur un volume de mot-clé isolé, un score DA/DR tiers seul, ou la colonne « Concurrence » de Google Ads Keyword Planner (qui mesure uniquement les enchères SEA) :

1. **Preuve de demande observée** : GSC, VoC, support, forums/Reddit, ContentGlows Audience Watch (antidote à la *malédiction du savoir*). Sinon étiqueter `hypothèse non validée`.
2. **Traffic Potential global du sujet** : trafic total capté par la page #1 sur l’ensemble de ses variantes (souvent **5× à 12×** le volume du mot-clé principal seul).
3. **Parent Topic & Medium Tail** : regrouper les variantes synonymes sous **1 page pilier** plutôt que créer 5 micro-pages concurrentes.
4. **Faisabilité réelle par domaines référents** : examiner le nombre de **domaines référents uniques** des pages du Top 10 (hors géants hors-catégorie).

---

## 3. SEO On-Page scientifique 2026 & NLP / Entités

### 3.1 Hiérarchie des zones de signal (Groupes A / B / C)

| Groupe | Zones | Rôle 2026 | Règle d’exécution |
| --- | --- | --- | --- |
| **Groupe A (Socle)** | `<title>`, `<h1>` unique, slug canonique, **1er paragraphe (40–80 mots)** | Fixe entité principale, intention et promesse (SERP + extraction IA). | Entité tôt dans `<title>` (mesuré en pixels, jamais *Title Case* forcé en FR), `<h1>` aligné, slug stable (ne jamais renommer une vieille URL saine), réponse directe dès l’ouverture. |
| **Groupe B (Structure)** | `<h2>` / `<h3>`, **ancres internes entrantes/sortantes** | Déploie sous-intentions, attributs d’entités et topologie sémantique. | Sous-titres informatifs utiles au scan ; nombre de `<h2>` proportionné au Top 5 (*Tag Totals*) ; ancres descriptives variées. |
| **Groupe C (Preuve & CTR)** | Corps, `alt` descriptifs, listes/tableaux, `<meta name="description">` | Démontre l’expérience vécue et soutient le CTR sans clickbait. | Tableaux/listes uniquement pour clarifier ; `alt` factuel (accessibilité d’abord) ; meta description écrite pour le clic qualifié. |

### 3.2 Trois lois empiriques modernisées

1. ***No SEO Currency*** : chaque couloir (A, B, C) est diagnostiqué séparément ; répéter des mots dans 10 `<h2>` ne compense jamais un `<title>` ou un lead flou.
2. ***The Over/Under* & *Tag Totals*** : une même page peut **sous-couvrir** une sous-intention/preuve attendue tout en **sur-optimisant** un sous-signal (ex. 20 `<h2>` contre 5–7 sur le Top 5, ou répétition exacte mécanique).
3. ***Non-Existence of a Factor*** : passer de **0 à 1** (ajouter une sous-question absente, une preuve vécue, un tableau daté ou un encart auteur) surpasse largement le passage de 5 à 15 occurrences.

### 3.3 Méthode comparative Top 5–8 & optimisation NLP / Entités

- **Preuve empirique anti-bourrage** : 75 % des pages Top 10 n’ont aucune occurrence exacte du mot-clé cible (étude Ahrefs 2 M requêtes). **~80 % de l’on-page = satisfaction exacte de l’intention**.
- **Règle d’or** : *« Do not fluff content to just achieve the word count. »* La fourchette de longueur du Top 5–8 (hors Wikipédia/Amazon/gov) sert de garde-fou structurel, jamais de quota de remplissage.
- **Fin définitive du mythe « LSI »** : Google n’utilise pas de LSI, mais des *embeddings*, la reconnaissance d’entités nommées (NER) et la résolution de coréférence.
- **Clarté syntaxique Sujet–Prédicat–Objet (SPO)** : rédiger des phrases déclaratives nettes reliant explicitement **Entité A → Relation → Entité B / Attribut vérifié** (*« L’application X propose… »*, jamais *« Celle-ci aide à gérer tout cela »*). **Zéro pronom ambigu** dans les définitions, chiffres et conclusions.
- **Saillance d’entité** : entité principale nommée dès `<title>`, `<h1>` et 1re phrase ; cohérence entre texte visible, `Organization` JSON-LD, `sameAs` et `public-identity-registry.json`.

---

## 4. Gabarit de Brief SEO/GEO exécutable (10 blocs) & QA pré-rédaction (7 pts)

Séparer la **Charte éditoriale** (*comment* écrire : ton, voix, éthique) du **Brief** (*quoi* écrire pour cette page précise) :

1. **Cadrage & Gouvernance** : marque, persona, locale, `topic` (`taxonomy.yaml`), niveau YMYL, surface (`enrichir existant` vs `nouvelle page approuvée`), URL canonique.
2. **Preuve de demande & Intention** : question client réelle + source datée (sinon `hypothèse non validée`), requête principale + modificateurs, *Business Potential (0–3)*, *Traffic Potential*, SERP live 3 C + AI Overviews.
3. **Anti-cannibalisation & Rôle PLP** : résultat `taxonomy.yaml` + `site:` + GSC `query × page`, rôle (`hubFor` / fille / soutien), chevauchement évité.
4. **Entités & concepts attendus** : liste courte d’entités métier/normes/produits à couvrir naturellement (zéro quota de répétition).
5. **Sous-questions exactes** : 3–6 sous-questions issues PAA/GSC/SAV filtrées strictement sur l’intention de *cette* page.
6. **Veille SERP Top 3–5 (*Good / Bad / Information Gain*)** : points forts concurrents, failles/obsolescences, angle différenciant unique.
7. **Plan Answer-First & GEO** : `<title>` (≤ 580 px), `<h1>`, lead 40–60 mots extractible, H2/H3 autonomes, tableaux/exemples prévus (0 objectif mécanique de mots).
8. **Preuves, E-E-A-T & *Brand Advocacy*** : preuves première main, sources primaires datées (ou *peer-reviewed* si YMYL), limites honnêtes, mention naturelle de la marque et prochaine étape pertinente (exception sécurité si urgence). *Rappel :* valider avec Diane tout mot commercial/CTA modifié.
9. **Maillage interne (`[[wikilinks]]`)** : sortants (mère + 2–4 sœurs + pont éventuel) + **2–5 pages existantes à modifier en entrée dès publication**.
10. **Mesure** : baseline GSC 28 j, métrique primaire, revue J+28 (`record_seo_change`).

**Checklist QA pré-rédaction (7 points — anti-bug copier-coller)** :
- [ ] Zéro résidu copié-collé d’un brief précédent (titre, description, plan cohérents avec *ce* sujet).
- [ ] FAQ / sous-questions 100 % alignées sur l’intention (pas de hors-sujet).
- [ ] Zéro variable oubliée (`X`), année dépassée ou tarif non sourcé.
- [ ] SERP réelle inspectée (3 C + AIO) avant de fixer format et longueur.
- [ ] Preuves première main / sources primaires (ou *peer-reviewed* YMYL) assignées avant rédaction.
- [ ] Maillage sortant **et** entrant (2–5 pages existantes) identifiés.
- [ ] Garde-fou YMYL et prompt Diane planifiés si texte commercial/CTA concerné.

---

## 5. Actifs naturellement citables (*Linkable Assets* HTML)

- **Distinction *Linkreators* vs acheteurs** : les journalistes, chercheurs et blogueurs lient ce qui renforce leur propre crédibilité. Utiliser l’***Authority Sculpting*** : un actif éditorial de référence attire les liens, puis irrigue par maillage interne sémantique les pages offres/catégories.
- **Format gagnant 2026** : **100 % public en HTML** (jamais enfermé derrière un PDF opt-in — ~3× plus de liens observés).
  1. **Étude chiffrée (*Industry Study*)** : 8–12 constats résumés en haut pour les journalistes, graphiques neutres citables, méthodologie + limites transparentes (sans jamais inventer de donnée).
  2. **Guide de référence (*Go-To Guidebook*)** : 7–10 chapitres orientés bénéfice, sommaire ancré, progression bases → avancé → cas vécus.
  3. **Outil gratuit utilitaire** : renvoyer vers `offer-and-gtm-growth-doctrine.md` (free-tool GTM) et tout outreach vers `editorial-pr-and-authority-outreach-playbook.md` (draft-only, envoi humain).

---

## 6. E-E-A-T & YMYL 2026 (avec protection stricte santé/addiction)

### 6.1 Socle vérifiable site-wide (toutes marques)
- **Identité d’auteur réelle** : résolution via `public-author-and-social-identity-contract.md` (`defaultAuthorId: diane`, séparation `Person` / `Organization` / `Project`, zéro byline générique non déclarée type « L’équipe », zéro faux persona).
- **Pages de confiance** : À propos incarnée, mentions légales complètes (**LCEN art. 19**), confidentialité (**RGPD/CNIL**), politique éditoriale & de correction, contact public approuvé.
- **Expérience première main & sources primaires** : captures non retouchées, tests datés, protocoles reproductibles, liens sortants d’autorité au plus près de chaque affirmation.
- **Transparence affiliation / sponsoring (FR)** : mention explicite (« Publicité », « Collaboration commerciale », « Liens affiliés ») **avant le premier lien / au-dessus de la ligne de flottaison** (**Loi n° 2023-451**, jamais cachée en footer ni simple `*`) + `rel="sponsored"`.
- **Honnêteté des dates** : `dateModified` mis à jour uniquement sur révision substantielle réelle.

### 6.2 Exigences strictes YMYL — Santé, Santé mentale & Addiction (Claiire, NoCocaine)
1. **Sourçage *peer-reviewed* obligatoire** : HAS, Inserm, Ameli, Anses, OMS, MILDECA, OFDT, NIDA, PubMed — sinon statut `needs proof` ou `blocked` (`content-quality-rubric.md`).
2. **Zéro promesse thérapeutique ou de guérison** (**Code de la santé publique art. L.4161-1** & **Code conso L.121-2/3**).
3. **Distinction claire Information / Outil vs Avis médical** (ne remplace pas un médecin, addictologue ou psychologue).
4. **Aide d’urgence non commerciale prioritaire en tête de page** sur toute requête de crise, symptôme aigu ou détresse (**15 / 112**, **3114**, **Drogues Info Service 0 800 23 13 13**, CSAPA ; équivalents locaux en EN) — **zéro CTA payant ni pitch commercial**.
5. **Zéro dark pattern & posture calme** : pas de compte à rebours, FOMO, culpabilisation, badge « plus populaire » ni sollicitation intrusive d’avis.
6. **Supervision humaine & transparence IA (AI Act Art. 50)** : aucun texte santé généré par IA publié sans vérification humaine des faits/sources ; **interdiction absolue** d’inventer un comité médical ou un `reviewedBy` fictif.

---

## 7. Données structurées propres (JSON-LD 2026) & anti-*Spammy Schema*

| Type JSON-LD | Statut Google 2026 | Usage & garde-fous |
| --- | --- | --- |
| `Article` / `BlogPosting` | **Actif** | `https://schema.org`, `headline` = `<h1>`, dates honnêtes, `author` (`Person` du registre) ≠ `publisher` (`Organization`). |
| `BreadcrumbList` | **Actif** | **Chaque URL intermédiaire doit renvoyer HTTP `200`** (zéro 404). |
| `Organization` / `LocalBusiness` | **Actif** | `@id` stable ; `sameAs` limité aux profils officiels vérifiés (jamais d’accueil générique `instagram.com`). |
| `Person` + `ProfilePage` | **Actif** | Faits, bio et profils déclarés dans le registre uniquement. |
| `SoftwareApplication` / `Product` | **Actif** | Tarifs TTC et états conformes au catalogue ; zéro fausse promo ou note fictive. |
| `MedicalWebPage` | **Conditionnel YMYL** | `reviewedBy` uniquement si un professionnel de santé réel, nommé et vérifiable a effectivement relu la page. |
| **`FAQPage`** | **Rich results RETIRÉS (7 mai 2026)** | Ne plus viser ni promettre de rich snippet FAQ. Une FAQ HTML claire reste utile pour l’UX/GEO. |
| **`HowTo` / `Sitelinks Searchbox` / `rel="publisher"`** | **RETIRÉS / OBSOLÈTES** | Ne plus implémenter (`HowTo` sept. 2023, `SearchAction` 21 nov. 2024, `rel="publisher"` 2019). |

**4 règles anti-action manuelle *Spammy Structured Markup*** : (1) parité stricte 100 % avec le texte visible ; (2) zéro `AggregateRating` / `Review` *self-serving* ou non vérifiable ; (3) JSON-LD valide `https://schema.org` servi en **SSR/SSG** (contrôlé par `shipglows-seo-audit` + Rich Results Test + Schema.org Validator) ; (4) pas de duplication site-wide de `Product`/`MedicalWebPage` dans le layout global.

---

## 8. Grille de seuils quantitatifs, checklist & exemples Avant / Après

| Signal | Seuil d’alerte | Action |
| --- | --- | --- |
| **Ratio `H2` (*Tag Totals*)** | `> 2×` la médiane du Top 5 SERP | Regrouper les micro-sections artificielles. |
| **Diversité ancres internes** | `> 60–70 %` sur la même ancre exacte | Varier entre *Topic*, *Target*, *Brand* et formulations naturelles. |
| **Parité HTML brut vs JS** (`shipglows-seo-audit`) | Texte principal ou JSON-LD absent sans JS | Passer contenu critique et JSON-LD en SSR/SSG. |
| **GSC marque vs hors-marque** | CTR global interprété sans séparation | Toujours isoler les requêtes marque avant d’évaluer un décrochage. |
| **Délai réaliste (*Time to Win*)** | Promesse Top 3 en 30 j sur sujet concurrentiel | Cadrer honnêtement (3–12 mois selon autorité/concurrence). |

**Checklist express (6 points)** : [ ] 3 C + AIO vérifiés sur SERP live ; [ ] *Business Potential* ≥ 2 (ou 1 justifié *Linkable Asset*) + *Traffic Potential* vérifié ; [ ] Groupes A/B/C propres + triplets SPO sans LSI ni remplissage ; [ ] Auteur/E-E-A-T/pages de confiance + `rel="sponsored"`/mention avant 1er lien ; [ ] JSON-LD SSR fidèle au visible sans type retiré vendu comme rich snippet ; [ ] YMYL strict & validation Diane sur tout mot commercial modifié.

### Exemples Avant / Après

1. **On-Page Groupe A + NLP (guide technique)** :
   - *Avant* : `<title>` *Meilleur outil SEO 2026 | Outil SEO gratuit | Audit SEO complet* — Intro : *« Dans le monde en constante évolution du digital, celui-ci révolutionne votre visibilité grâce à de nombreuses études. »*
   - *Après* : `<title>` *Audit SEO technique d’un site Astro : méthode gratuite en 5 étapes* — Intro : *« Un audit SEO technique sur Astro vérifie cinq couches : indexation Search Console, balises canoniques et redirections, parité HTML/JavaScript, données structurées JSON-LD et Core Web Vitals mobiles (LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1). »*
2. **Alignement 3 C** :
   - *Avant* : article technique « espionner les pubs Google Ads concurrentes » ciblant la requête large *recherche publicitaire* (SERP généraliste → rebond).
   - *Après* : réalignement sur *analyse concurrents Google Ads* (tutoriel pas-à-pas + captures + *Business Potential 3* → trafic qualifié).
3. **YMYL Santé / Addiction (NoCocaine) + Schema propre** :
   - *Avant* : *« Vainquez votre addiction en 21 jours ! Offre -50 % pendant 2h. »* + auteur fictif *« L’équipe médicale »* + `MedicalWebPage` avec `reviewedBy: Dr. Martin` inexistant + `AggregateRating` invisible.
   - *Après* : encart d’urgence non commercial en tête (**Drogues Info Service 0 800 23 13 13**, **15 / 112**, **CSAPA**), texte factuel sourcé HAS/INSERM précisant que l’app ne remplace pas un suivi médical, `Article` (et non faux `MedicalWebPage`), `author: Diane` résolu depuis le registre, zéro urgence promo, zéro fausse note.
