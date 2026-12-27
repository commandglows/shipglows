---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 007-sg-content
scope: editorial-pillar-cluster-anti-slop-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/007-sg-content/SKILL.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/200-sg-redact/SKILL.md
  - skills/200-sg-redact/references/redaction-research-and-planning.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/201-sg-enrich/SKILL.md
  - skills/201-sg-enrich/references/enrichment-research.md
  - skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md
  - skills/references/content-quality-rubric.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/content-tree-model.md
  - skills/references/seo-editorial-question-strategy.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse des formations Drive lues en lecture seule (Content Inc., Authority Hacker Pro 03/04/15, Authority Hacker AI/Stats/Surveys, Écrire pour le web, ChatGPT SEO, Antoine BM La Carte, Foundr Issues 28 & 67) et vérifications Google Aperçus IA FR / AI Act / DGCCRF 2026."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/editorial-pillar-cluster-anti-slop-playbook.md selon 99-integration-manifest.md"
---

# Playbook Éditorial — Pilier / Cluster, Rédaction Web & Workflow IA Anti-Slop

Direct conditional leaf; it chains to no skill-local sibling references.

## Activation Gate & Gouvernance Obligatoire

Charger ce playbook lors de la **stratégie de cluster/silo éditorial**, de la **rédaction long-form**, de l'**enrichissement d'articles existants** ou de la **production éditoriale assistée par IA**. Ne pas le charger pour une correction orthographique atomique, un changement de code, ni pour le SEO technique pur (crawl, logs, netlinking avancé).

- **Validation commerciale impérative de Diane :** toute modification d'un texte commercial visible (page de vente, offre, appel à l'action commercial, comparatif publié, accroche commerciale publique) exige la validation explicite de Diane par prompt intégré avant édition.
- **Protection stricte des marques santé, santé mentale et addiction (ex. Claiire, NoCocaine, YMYL) :** interdiction absolue des allégations thérapeutiques/minceur non autorisées (**Règlement CE n° 1924/2006 — EFSA**), des témoignages fabriqués, des conseils de substitution médicale ou de la pression commerciale en contexte de vulnérabilité. Exiger des sources cliniques/institutionnelles primaires et placer l'aide immédiate en premier sur toute page de crise.
- **Zéro build sur contenu pur :** les modifications purement éditoriales se vérifient par lecture directe, schéma de collection et probe anti-slop lorsque applicable — jamais par build, lint de code ou test logiciel non demandé.
- **Frontières partagées :** le stockage et la taxonomie restent régis par `skills/references/content-tree-model.md` ; la sélection d'une question prioritaire reste dans `skills/references/seo-editorial-question-strategy.md` ; l'urgence et les preuves/VoC suivent `skills/references/authentic-urgency-doctrine.md` et `skills/references/proof-testimonials-and-voc-doctrine.md`.

---

## 1. Stratégie Éditoriale Propriétaire (*Content Inc.* Actualisé 2026)

### 1.1 Socle stratégique en 6 décisions

1. **The Sweet Spot (3 axes)** : croiser une connaissance/douleur client réelle et une compétence démontrable, évaluées selon la **taille**, la **forme/limites** et la **profondeur honnête**, pour **une seule audience précise** (éviter les blogs ciblant « 18 publics »).
2. **The Content Tilt & Test de disparition** : choisir un angle éditorial à faible concurrence fondé sur une expertise ou une preuve réelle. Poser le test : *« Si ce média disparaissait demain, manquerait-il vraiment à quelqu'un ? »*. Résumer en un **énoncé de mission en 3 blocs** : `audience principale + type de contenu + bénéfice direct`.
3. **Positionnement de profondeur & méthode nommée** : privilégier la crédibilité durable sur la viralité généraliste (*le premier, le spécialiste, le seul, ou le différent*). Structurer une thèse pilier mémorable : **`Problème avec X → Pourquoi X échoue → Vraie solution Y → Comment mettre Y en place`**.
4. **Hiérarchie de contrôle 2026** : bâtir d'abord ses actifs propriétaires (**1. Newsletter / Email**, **2. Site / Blog propriétaire**), puis **3. YouTube** (durée de vie recherche), loin devant les terrains loués à portée algorithmique bridée (**LinkedIn, X, Meta**).
5. **Horizon réaliste** : prévoir **12 à 18 mois** de régularité avant une traction monétisable significative ; financer la montée par des revenus transitoires honnêtes plutôt que par la précipitation.
6. **Les 9 blocages à surveiller** (*Pulizzi*) : parler de soi au lieu du lecteur ; trop vendre ; manquer de régularité ; courir après les partages sociaux ; point de vue mou ; absence de processus éditorial ; absence de CTA clair ; enfermement sur 1 seule plateforme sans diversification progressive ; ignorer les retours du terrain.

*(Si un site média vise une revente à terme : tenir un P&L propre, documenter les SOP, ne jamais transférer un compte Amazon Partenaires, et en France rédiger tout acte sous droit français avec mention distincte des droits cédés — **`CPI art. L.131-3`** — plutôt qu'un contrat US copié-collé.)*

---

## 2. Architecture Pilier / Cluster & Maillage Interne

### 2.1 Cartographie Silo / Hub & Spoke en 4 colonnes

Avant de rédiger un lot d'articles, vérifier sa place dans `taxonomy.yaml` (`content-tree-model.md`) et dresser une table à 4 colonnes :

`| Hub / Pilier | Niveau (Hub / Sous-hub / Satellite) | Page & URL prévue | Rôle funnel & promesse unique |`

### 2.2 Matrice des 7 types d'articles (TOFU / MOFU / BOFU)

| Type d'article | Rôle | Objectif & exigence 2026 |
| --- | --- | --- |
| **Page Pilier / Étude / Page Statistiques** | Autorité Hub | **Linkable asset** : 20–40 % de stats inédites ou enquête propriétaire, Top 10–15 chiffres en tête, H2 résultat-d'abord, visuels maison. |
| **Guide Pratique (*How-To*)** | TOFU → MOFU | Étapes numérotées + réponse directe en tête + captures réelles + ponts naturels vers offres/guides liés. |
| **Liste Stratégique (*List Post*)** | TOFU | Critères de sélection explicites, exemples concrets (zéro inflation artificielle à « 75 astuces »). |
| **Question / FAQ Satellite** | TOFU ciblé | Réponse 40–60 mots en tête (snippet / Aperçu IA) + source. **En 2026 : fusionner dans un hub ou enrichir d'un vrai cas terrain** — bannir les micro-articles de 400 mots. |
| **Comparatif (*Roundup*)** | BOFU | Critères **strictement identiques** pour chaque outil, retours terrain vérifiés, concurrents non affiliés inclus, verdict par profil d'usage. |
| **Alternatives (`X alternatives`)** | BOFU | Identifier les vraies limites du leader puis comparer selon des critères homogènes avec recommandation argumentée. |
| **Test individuel (*Single Review*)** | BOFU ultime | Expérience réelle obligatoire, captures propres, avantages *et* limites assumées. |

### 2.3 Circulation d'autorité & SOP de maillage interne

- **Transfert Hub → BOFU :** les pages commerciales attirent peu de liens externes ; les pages piliers, guides et études captent l'autorité et transmettent des liens contextuels vers les pages comparatives/offres pertinentes.
- **SOP à chaque publication :** rechercher sur le site les articles existants qui mentionnent déjà le sujet (`site:domaine.fr "expression"`) et ajouter des liens contextuels entrants (aucune page orpheline).
- **Hygiène des ancres :** ancres descriptives et naturelles (jamais « cliquez ici » ni « lire plus »), cohérence thématique stricte, aucun faux plafond arbitraire à 5 liens internes, liens externes proches des affirmations vers des **sources primaires**.

### 2.4 Sourcing de sujets anti-chambre-d'écho

Ne pas recopier le top 3 Google. Puiser dans : **questions support/ventes, commentaires lecteurs, erreurs récurrentes clients, communautés (Reddit, Quora, forums métier), coups de gueule argumentés contre les mauvaises pratiques**.

- **Filtre PEAC** (*Écrire pour le web*) : chaque sujet doit être **P**ratique, **E**ngageant/vivant, **A**mbitieux dans son angle et **C**rédible (preuves).
- **Tableau d'intention cachée :** `Requête | Intention explicite & cachée | Blocage sous-jacent | Actif différenciant` (checklist, calculateur, tableau de décision, étude sourcée) pour ne pas disparaître sous les **Aperçus IA Google (déployés en France le 22 juillet 2026)**.

---

## 3. Pré-Rédaction & Workflow IA Anti-Slop en 4 Étapes

### 3.1 Cadre de pré-rédaction (avant tout LLM)

- **Protocole *Feel / Know / Do*** (*Alexandra Franzen*) : fixer avant d'écrire ce que le lecteur doit *ressentir*, *savoir* et *faire*, le « petit miracle » pratique emporté, et **une seule grande idée** par texte.
- **Clarté > esprit malin** (*Oli Gardner*) : promesse immédiate et explicite ; **1 article = 1 angle = 1 promesse tenue** + contrôle factuel **5 W** (*Qui, Quoi, Où, Quand, Pourquoi/Comment*).
- **Diagnostic de blocage rédactionnel** (anti-mythe *ego depletion*) : une procrastination persistante signale presque toujours un angle flou ou un sujet mal cadré, pas un manque de volonté.

### 3.2 Les 4 étapes du workflow IA humain-dans-la-boucle

1. **Étape 1 — Lecture humaine & *Super-Outline* pondéré :** lire d'abord les 3 à 4 meilleures ressources existantes (*impossible de repérer une hallucination sans maîtriser le sujet*). Extraire leurs H2/H3, dédupliquer et attribuer des étoiles (`***` = incontournable, `*` = angle différenciant), puis lister explicitement les **angles morts**.
2. **Étape 2 — Brief éditorial profond (80 % de la qualité finale) :** structure `H2/H3/H4` en puces factuelles contenant :
   - Audience précise, intention et objectif du lecteur (plus les titres des 5 derniers articles du site pour la cohérence).
   - **Point de vue (POV) & bio réelle** de l'auteur (zéro persona inventé).
   - **Différenciateur explicite** face au top 3 Google.
   - **Sources primaires FR/UE vérifiées** (Légifrance, CNIL, DGCCRF, ARPP, Service Public, URSSAF, INSEE, `data.gouv.fr`, Eurostat, études primaires).
   - Questions/objections réelles issues de Reddit ou des retours clients.
3. **Étape 3 — Premier jet section par section (ZÉRO one-shot) :**
   - **Interdit de générer l'article entier en un seul prompt.** Rédiger **section par section** avec le brief exact + contexte précédent.
   - **Rédiger le Chapô / Intro et la Conclusion EN DERNIER**, une fois les chiffres et exemples vérifiés.
   - Injecter la voix de marque (*« ami expert qui partage du vécu pratique »*, casse exacte des marques) et la **blacklist anti-slop** : pas d'évidences introductives, voix active, pas d'adjectifs paresseux (*« incontournable », « révolutionnaire », « fantastique »*), pas de jargon vide, pas de ton scolaire/corporate, pas de discours auto-centré marque, pas de murs de texte ni d'abus d'emojis/gras.
   - **Fact-checking immédiat** de chaque section avant d'enchaîner.
4. **Étape 4 — Preuves réelles, édition 18 points & responsabilité humaine :**
   - Insérer **manuellement** captures d'écran annotées, graphiques maison, exemples vérifiés et liens primaires.
   - Passer la **relecture critique en 18 points** (préserver 100 % des chiffres/cas, conserver l'arborescence H2/H3, couper répétitions/remplissage/hyperboles, passer en voix active, remplacer chaque adjectif vague par une observation concrète, contrôler l'exactitude des localisations culturelles — zéro traduction littérale).
   - Exiger un **journal explicite des modifications** (*Editorial Feedback*), passer le probe `editorial-anti-slop-contract.md`, puis valider par une **relecture humaine assumant la responsabilité éditoriale** (**AI Act art. 50(4)**).

---

## 4. Micro-Style Web, Scannabilité & Preuves Originales (*Non-Commodity Content*)

### 4.1 Pyramide inversée & 5 zones chaudes

Sur écran, **79 %** des lecteurs scannent en diagonale, la décision se joue en **6 secondes**, et **95 %** lisent le chapô en entier.

1. **URL propre et stable** (mots-clés courts séparés par des tirets, conforme `content-tree-model.md`).
2. **Titre H1** : ≤ 10 mots (budget SEO ≤ 60 car. selon gouvernance projet), promesse claire sans clickbait.
3. **Chapô (< 50 mots)** : rédigé en dernier, visuellement distinct, complète le titre sans le répéter. **Première phrase d'accroche ≤ 11 mots** recommandée.
4. **Intertitres H2/H3 informatifs** : hiérarchie HTML stricte ; pour les études/données, format **« résultat-d'abord »** (énoncer la conclusion chiffrée, jamais un teaser flou).
5. **Liens & médias utiles** : images **WebP / AVIF** compressées avec `alt` descriptif (zéro « image prétexte » ni mots-clés bourrés dans l'`alt` du logo) ; **annoncer format et poids** avant le clic sur tout fichier téléchargeable (PDF, XLSX, ZIP).

### 4.2 Micro-style & densité

- **1 phrase = 1 idée** ; voix active ; pronoms directs ; couper « ce sont… qui/que », les participes présents empilés et les adverbes creux.
- **Zéro date relative** (*« la semaine prochaine »*, *« récemment »*) : toujours une **date absolue explicite** ; expliciter tout sigle à la 1re occurrence.
- **Confort visuel :** paragraphes courts, listes/encadrés ciblés, **jamais de soulignement** (confondu avec un lien) ni de longs blocs en italique.
- **Densité > compteur de mots :** 600 mots précis, prouvés et actionnables valent mieux que 2 000 mots dilués.
- **Délestage** : envoyer les specs techniques ou grilles tarifaires exhaustives vers un encart ou une page dédiée pour préserver la lecture.

### 4.3 Preuves originales face aux Aperçus IA (22 juil. 2026)

- **Règle des 20–40 % de statistiques uniques :** ne jamais compiler uniquement les mêmes chiffres que le top 5 Google. Croiser sources institutionnelles (INSEE, `data.gouv.fr`, Eurostat, ONU, Our World in Data), Google Trends comparatifs et données propres. Afficher un **Top 10–15 stats clés** en tête, chacune sourcée à la donnée primaire.
- **Protocole d'enquête propriétaire :** **≤ 25 questions / < 5 min** ; ouvrir par **3–4 filtres démographiques/d'expérience** pour le **croisement de données (*cross-referencing*)** qui crée des résultats inédits ; préférer des choix nets (avec option transparente « Non concerné / Ne sait pas » si pertinent pour ne pas fausser les résultats tout en évitant les moyennes molles) ; publier **méthodologie et taille d'échantillon exacte** en toute honnêteté.
- **Audit critique des avis tiers :** privilégier la **tendance datée sur 18 mois** plutôt que la note moyenne brute, expliciter le **biais d'autosélection** et distinguer incident isolé vs défaut structurel.

---

## 5. QA Éditoriale, Rafraîchissement & Filtres 2026

### 5.1 Les 5 tests bloquants de l'éditeur (avant mise en ligne)

1. Le brief et l'angle unique sont respectés de bout en bout.
2. Chaque chiffre, fait, prix, outil et date est vérifié à la source primaire.
3. Scannabilité réelle (paragraphes courts, H2 informatifs, zéro mur de texte, chapô < 50 mots).
4. Médias authentiques non génériques (captures réelles, schémas/graphiques maison, zéro image prétexte IA).
5. **Test de fierté sociale :** *« Serait-on fier de partager cet article sur son propre profil professionnel ? »* *(Tant qu'un commentaire QA reste ouvert, la publication est bloquée.)*

### 5.2 Réactualisation réelle & *Decay Checklist* (zéro *fake freshness*)

- **Interdiction absolue du *fake freshness*** : ne jamais changer l'année dans le titre ou la date de mise à jour sans refonte factuelle et éditoriale réelle.
- **Checklist d'obsolescence 2026** à passer lors de tout enrichissement : outils fermés/rachetés (ex. OpenAI AI Text Classifier juil. 2023, DALL-E 2/3 API mai 2026, ContentFly/Draft.co août 2026, Google+, PeerFly, Mashable FR), taux d'affiliation/tarifs/multiples de cession modifiés, statistiques pré-Aperçus IA (ex. Chitika 2013), seuils légaux/fiscaux FR pré-2026 (Décret 1 000 € HT, Opt-in B2C 11 août 2026, CNIL pixels avril 2026, AI Act art. 50, PFU 31,4 %, URSSAF BIC/BNC 2026).

### 5.3 Pratiques explicitement REJETÉES en 2026

| Pratique bannie | Motif de rejet 2026 |
| --- | --- |
| Génération IA one-shot + prompts placebo (« 100 % unique », « 20 ans d'expérience ») | Slop générique, hallucinations, risque *Scaled Content Abuse* (mars 2024) |
| Paraphrase / spinning d'articles tiers | Zéro gain d'information, plagiat déguisé, pénalités qualité |
| Détecteurs IA punitifs (GPTZero, etc.) comme critère de validation | **> 61 % de faux positifs** sur auteurs non natifs (Stanford) ; OpenAI Classifier fermé juil. 2023 |
| Mythes SEO (`mots-clés LSI`, `meta keywords`, `<priority>` XML, plafond arbitraire 5 liens) | Inexistant / ignoré par Google depuis des années |
| *Skyscraper* gonflé artificiellement & Question Posts vides 400 mots | Détruit la rétention mobile ; cannibalisé par les Aperçus IA FR |
| Fausses expériences produit, *personas* fictifs, avis simulés sans test | Tromperie consommateur (Omnibus), ruine E-E-A-T |
| Images IA prétexte ou stock banal à la place d'une preuve | Signal immédiat de contenu générique non vérifié |
| Outsourcing low-cost à la chaîne (2,7 c/mot) / *fake freshness* | Qualité inférieure, *Low/Lowest quality* dans les Rater Guidelines |

---

## 6. Checklists, Grille d'Audit (/20) & Exemples Avant / Après

### 6.1 Grille d'audit éditorial rapide (note /20 ; < 14 = révision)

| Critère | Points | Seuil |
| --- | ---: | --- |
| Positionnement, angle unique & rôle cluster/maillage (`site:`) | /4 | ≥ 3 |
| Preuves originales (sources primaires, 20–40 % inédit, captures réelles) | /4 | ≥ 3 |
| Architecture & micro-style web (pyramide inversée, chapô < 50 mots, H2 informatifs, dates absolues) | /4 | ≥ 3 |
| Anti-slop & voix humaine (workflow 4 étapes, probe déterministe, fierté sociale) | /4 | ≥ 3 |
| Conformité FR/UE 2026 & éthique (AI Act art. 50(4), CE 1924/2006, zéro *fake freshness*, santé) | /4 | **4/4 bloquant** |

### 6.2 Exemples Avant / Après concrets

| Élément | Avant (slop / flou / daté) | Après (clair, sourcé, anti-slop) |
| --- | --- | --- |
| **H2 d'étude** | *Qui paie le plus cher ses campagnes : les indépendants ou les équipes internes ?* | *Les équipes SEO internes paient 75 % plus cher par lien que les sites indépendants* |
| **Donnée croisée** | *29 % des propriétaires d'animaux dépensent 204 $/mois.* | *Les propriétaires de chiens dépensent 28 % de plus par mois que ceux de chats (échantillon n=…)* |
| **Chapô / Intro** | *Bienvenue dans notre guide ultime ! Dans le monde en constante évolution du SEO, plongeons dans les secrets incontournables…* | *79 % de vos lecteurs scannent vos articles en moins de 6 secondes. Voici comment structurer un pilier en pyramide inversée, avec un chapô sous 50 mots et des preuves originales, pour retenir et convertir.* |
| **Style & date** | *Les nouvelles règles annoncées la semaine prochaine par la CNIL obligeront à faire un véritable audit complet.* | *À compter du 15 mai 2026, les règles de la Commission nationale de l'informatique et des libertés (CNIL) imposent à chaque entreprise de documenter sa collecte de données.* |
| **Adjectifs visuels** | *Une solution révolutionnaire et fantastique pour gérer vos contenus.* | *Un workflow en 4 étapes qui bloque chaque chiffre non sourcé avant publication et divise le temps de relecture par deux.* |
| **Brief IA** | *Agis comme un expert SEO avec 20 ans d'expérience. Écris 2 000 mots 100 % uniques avec des mots-clés LSI.* | *Super-Outline pondéré (`***`/`*`), POV & bio réelle, différenciateur vs top 3 SERP, insights Reddit, sources primaires FR/UE, rédaction section par section, intro/conclusion en dernier, édition 18 points.* |
