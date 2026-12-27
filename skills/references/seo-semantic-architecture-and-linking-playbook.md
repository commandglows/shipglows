---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-semantic-architecture-and-linking-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - skills/201-sg-enrich/SKILL.md
  - skills/references/seo-editorial-question-strategy.md
  - skills/references/content-tree-model.md
  - skills/references/content-quality-rubric.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - tools/shipglows_content_audit.py
depends_on: []
supersedes: []
evidence:
  - "Synthèse critique 2026 des dossiers drive-seo-lot-01/03/05/06/08, seo-et-contenu-drive.md, DONE - Cocon Finlande v2.pdf (16 p.) et des PDF Jeffrey Smith & Matthew Woodward."
  - "Alignement natif sur content-tree-model.md (GoCharbon, NoCocaine, Claiire) et Google SEO Starter Guide / Mueller (2025-2026)."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/seo-semantic-architecture-and-linking-playbook.md selon 99-integration-manifest.md."
---

# Playbook — Cocons Sémantiques Libres, Architecture & Maillage Interne (2026)

**Feuille conditionnelle directe (zéro chaînage vers des feuilles locales sœurs).**

## Activation Gate

Charger cette feuille uniquement lorsque le travail SEO, éditorial ou d’enrichissement couvre :

- la conception ou l’audit d’un cocon sémantique / cluster d’autorité thématique ;
- la structuration de `taxonomy.yaml`, des hubs `hubFor`, de la profondeur de clic ou du graphe `/content-graph.json` ;
- la stratégie de maillage interne (`[[wikilinks]]`, ancres, budgets, rétro-maillage entrant, suppression d’orphelines/impasses) ;
- la détection ou la résolution d’une cannibalisation entre URLs du même domaine.

Ne pas charger pour une correction orthographique, un ajustement CSS ou un audit pur de `robots.txt`/CWV sans dimension d’architecture ni de maillage.

## Frontières de handoff (zéro duplication)

- **Arborescence physique, schémas, URLs & `redirects.json`** : gouvernés par `skills/references/content-tree-model.md` (source unique).
- **Offre avant croissance & opportunités *free-tools*** : `skills/references/offer-and-gtm-growth-doctrine.md`.
- **Outreach off-site, listicles, RP, pages *Alternative to X*** : `skills/references/editorial-pr-and-authority-outreach-playbook.md`.
- **Urgence authentique, preuves/VoC & copy commerciale** : `skills/references/authentic-urgency-doctrine.md`, `skills/references/proof-testimonials-and-voc-doctrine.md`, `skills/references/conversion-pages-and-copy-approval-doctrine.md`.
- **Anti-slop FR/EN & notation globale** : `skills/references/editorial-anti-slop-contract.md` et `skills/references/content-quality-rubric.md`.

> [!CAUTION]
> **Règle impérative de Diane (`conversion-pages-and-copy-approval-doctrine.md`) :** toute modification — **même d’un seul mot** — d’un texte commercial visible (hero, titre commercial, prix, promesse d’offre, CTA ou encart offre intégré à un article/hub) exige un **prompt de validation explicite avant/après auprès de Diane** avant toute édition. Les paragraphes purement informationnels et `[[wikilinks]]` éditoriaux restent modifiables sous gouvernance normale.

---

## 1. Cocons sémantiques libres & autorité thématique en 2026

### 1.1 Pourquoi le cocon fractal 2015–2022 échoue en 2026

1. **Absorption zéro-clic par les Aperçus IA** : déployés en France le 22 juillet 2026, les Aperçus IA / Mode IA captent les micro-feuilles factuelles/dictionnaire (Pew Research juil. 2025 : 8 % clics classiques avec résumé IA vs 15 % sans ; Ahrefs fév. 2026 : **-58 % de CTR en position 1**).
2. **Dérive fractale & *Scaled Content Abuse*** : imposer une symétrie mécanique N×N×N (ex. `Cocon Finlande v2` 3×3×3) force des pages creuses, hors-audience (`corps des cadets`) ou factuellement fausses (`hiiumaa`, île estonienne classée en Finlande). Google pénalise le volume sans utilité (*Scaled Content Abuse*, mars 2024–2026).
3. **Résilience du cocon libre orienté décision** : les moteurs RAG décomposent une question complexe en sous-requêtes parallèles (*query fan-out*). Un cocon libre et asymétrique de **6 à 20 pages denses** à forte valeur E-E-A-T couvre ces sous-problèmes et nourrit la *Preferred Landing Page (PLP)*.

### 1.2 Inversion de priorité (BoFu/MoFu d’abord) & Filtre Aperçu IA

- **Ordre de construction** : démarrer par le **BoFu/MoFu** (comparatifs datés, choix d’outils, coûts réels, arbitrages, objections, guides d’exécution). N’ouvrir une page **ToFu** que si la marque dispose d’une **preuve première main, d’une donnée propre ou d’une nuance** impossible à résumer en 4 lignes par un LLM.
- **Test pré-création « Filtre Aperçu IA »** : si une requête factuelle reçoit un résumé complet qui clôt le besoin sans étape de jugement humain, **ne créer aucune URL dédiée** — répondre en 3 lignes à l’intérieur de la page mère/hub.

### 1.3 Structure Mère / Fille / Petite-Fille / Sœur & glissement sémantique

| Niveau | Rôle éditorial & business | Intention / requête cible | Règle de dimensionnement 2026 |
| --- | --- | --- | --- |
| **Niveau 0/1 — Mère / Hub (`hubFor` ou Pilier / Offre)** | Pose le cadre global, répond à la question structurante, oriente vers chaque sous-problème (texte éditorial autonome, **jamais** une liste sèche de liens). | Tête de thème ou intention décisionnelle large (MoFu/BoFu). | **1 PLP championne unique** par sujet stratégique ; zéro hub squelettique. |
| **Niveau 2 — Filles (sous-problèmes autonomes)** | Traite un blocage majeur (méthode, comparatif, coût, protocole) en partageant naturellement 3–6 entités/concepts avec la mère. | Moyenne/longue traîne à intention de décision ou d’exécution (SERP vérifiée). | **Asymétrique (cocon libre)** : viser 2 à 8 filles selon la richesse réelle (≥ 3–5 supports avant d’ouvrir un sous-nœud actif dans `taxonomy.yaml`). |
| **Niveau 3 — Petites-Filles (optionnel)** | Cas réglementaire précis, protocole technique, erreur coûteuse ou étude chiffrée. | Longue traîne complexe résistante au zéro-clic. | Uniquement si la fille dépasserait son intention ; **zéro feuille dictionnaire**. |
| **Sœurs (même parent)** | Étapes séquentielles ou angles complémentaires. | Intentions adjacentes disjointes (overlap SERP < 70 %). | 1–3 liens croisés utiles (jamais de maillage N×N artificiel). |

- **Glissement sémantique contrôlé** : une branche ne dérive d’un thème à l’autre que si elle suit un **parcours réel du persona** et passe deux filtres : **(1) Filtre bruit/homonymes** (exclure entités parasites) et **(2) Filtre ICP/Offre** (exclure branches encyclopédiques hors mission).
- **Méthode « Taboo » du champ lexical (saine)** : définir **1 intention principale** + **5 à 8 concepts/entités attendus sans reprendre les mots de la requête principale** — utilisés comme aide-mémoire de complétude à la relecture, jamais comme quota de répétition ni score « LSI ».

---

## 2. Adaptation native au modèle ShipGlows (`content-tree-model.md`)

Réconciliation des 7 topologies (Jeffrey Smith) : **conserver le bénéfice thématique de *Topical* + la souplesse de *Virtually Themed***, et **rejeter *Mixed Fruit* ainsi que le silo rigide *« Don’t bleed your silos »* et les URLs profondes cassantes**.

| Couche | Implémentation exacte ShipGlows | Règle d’exploitation & stabilité |
| --- | --- | --- |
| **URL physique (1 seul niveau)** | Articles : `[/<locale>]/<pillar-slug>/<slug>` ; Hubs : `[/<locale>]/<pillar-slug>[/<node-slug>]`. | Stabilité maximale (Mueller juin 2026 : structure URL = signal faible, instabilité = vrai risque). Tout changement de pilier ou renommage ajoute `{ "from", "to", "date" }` dans `redirects.json` (conservé à vie). |
| **Taxonomie logique** | `site/src/content/taxonomy.yaml` (≤ 4 niveaux pilier inclus, zéro nœud fourre-tout `autres`/`divers`/`misc`, labels dans chaque locale). | Fichiers plats sous `articles/<locale>/<slug>.md`. Reclasser un article dans son pilier édite **1 seul champ `topic`**, zéro casse d’URL. |
| **Fil d’Ariane** | `BreadcrumbList` JSON-LD dérivé de `taxonomy.yaml`. | Reflète le **parcours logique utilisateur** (`Pilier > Nœud > Sous-nœud > Article`), non le chemin plat. Chaque URL intermédiaire renvoie HTTP `200`. |
| **Page Mère / PLP** | Article portant `hubFor: <node-id>` (même `slug` que le nœud), affiché comme intro éditoriale du hub. | Tout nœud stratégique doit posséder un `hubFor` éditorial liant dans son corps vers ses filles clés. |
| **Silo virtuel résilient** | Wikilinks `[[slug]]`, `[[slug|ancre naturelle]]`, `[[slug#heading]]`. | Survit à toute reclassification. Wikilink cassé = erreur sur page publiée (warning en brouillon). |
| **Audit du graphe** | `/content-graph.json` + `shipglows-content-audit` + `@shipglows/astro-seo` `auditContentGraph`. | Détecte orphelines, culs-de-sac, liens cassés, absence de `hubFor` et parité de locales sans SaaS payant. |

---

## 3. Maillage interne systématique — Règles 2026

### 3.1 Emplacement, directionnalité & rétro-maillage

- **Contextuel > Navigation** : un lien dans le **corps du texte**, entouré de **10 à 15 mots de contexte sémantique** annonçant la cible, pèse nettement plus qu’un bloc automatique « À lire aussi », un menu ou un footer. **Ne jamais obfusquer en JS ni supprimer le menu principal** pour « retenir du PageRank ».
- **4 flux directionnels** :
  1. **Ascendant (Fille → Mère/Hub, OBLIGATOIRE)** : ≥ 1 wikilink contextuel vers le hub `topic` / PLP, idéalement dans le premier tiers.
  2. **Descendant (Mère/Hub → Filles, OBLIGATOIRE)** : liens éditoriaux dans le corps du `hubFor` vers les filles prioritaires (au-delà du listing automatique).
  3. **Latéral (Sœur ↔ Sœur, SÉLECTIF)** : 1 à 3 liens prolongeant l’étape logique précédente/suivante du lecteur.
  4. **Transversal inter-piliers (Ponts utiles)** : **autorisé** (1–2 liens max) dès qu’il aide vraiment le lecteur (prérequis, sécurité, transition vers l’outil/offre). Fin du dogme *Don’t bleed your silos*.
- **Règle obligatoire de rétro-maillage** : à chaque nouvelle publication ou enrichissement majeur (`201-sg-enrich`), ajouter **2 à 5 `[[wikilinks]]` entrants contextuels** depuis des pages existantes déjà indexées (mère + 1–4 sœurs). Sans liens entrants, une nouvelle URL stagne en *« Détectée, actuellement non indexée »*.
- **Règle des 2 critères éditoriaux sur chaque lien** : **(1) dire clairement où le lien mène** (ancre explicite), **(2) expliquer en une clause pourquoi cliquer** (problème complémentaire résolu).

### 3.2 Ancres & budgets de liens

- **Standard d’ancre** : **2 à 7 mots** descriptifs intégrés grammaticalement à la phrase. **Interdit** : *« cliquez ici »*, *« en savoir plus »*, *« ici »*, *« cet article »*, URLs brutes, et **répétition mécanique 100 % exact-match**.
- **Diversité anti-sur-optimisation (6 familles)** : varier naturellement entre *Topic* (thème large), *Target* (reformulation descriptive de l’intention), *Brand* (marque/produit), *URL/Titre naturel*, *Misc* (contexte) et *Image/NA*. Ne jamais utiliser en ancre sortante vers une autre page le mot-clé principal que la page courante cherche à ranker.
- **Budgets pragmatiques** : **3 à 8 liens internes contextuels** pour un article standard (1 000–2 000 mots) ; **≤ 15–25** sur un grand hub/guide long-form. **Profondeur de clic : ≤ 3 clics** depuis l’accueil (≤ 4 max sur très grand site > 1 000 pages).
- **Liens externes sortants** : encouragés vers les sources primaires/officielles (zéro `nofollow` systématique par peur de « fuite de jus », zéro cap artificiel à 5 liens). **`rel="sponsored"` obligatoire** sur tout lien affilié/sponsorisé + mention explicite avant le 1er lien (Loi FR n° 2023-451).

---

## 4. Détection & résolution de la cannibalisation (5 issues propres)

### 4.1 Détection gratuite (3 signaux croisés)

1. **GSC (`shipglows-gsc.sh`)** : `performance --dimensions query page` sur 28–90 j ; alerte dès que **≥ 2 URLs** captent chacune **≥ 15 % des impressions** sur la même requête hors-marque (ou s’échangent la position dominante / perte CTR > 20 %).
2. **Test d’overlap SERP** : comparer le Top 10 en navigation privée de deux requêtes proches ; **≥ 7 URLs/domaines sur 10 en commun (≥ 70 %)** = **1 seule intention = 1 seule page**.
3. **Audit interne (`site:domaine.fr "sujet"` + `/content-graph.json`)** : repérer les doublons de `title`, promesses ou sous-nœuds `taxonomy.yaml` chevauchants (ainsi que les brouillons concurrents d’un article publié).

### 4.2 Arbre de décision en 5 issues

1. **Fusionner + `301` (`redirects.json`)** : même intention → garder l’URL la plus forte (trafic GSC + backlinks + ancienneté), fusionner la substance unique, poser une `301` directe (0 chaîne) et **réécrire tous les `[[wikilinks]]`** pointant vers l’ancienne URL.
2. **Différencier nettement + hiérarchiser** : intentions réellement distinctes (ex. protocole global vs question de durée) → recadrer `<title>`/`<h1>`/angle et clarifier le rôle de chacune par un lien mutuel explicite.
3. **`noindex, follow`** : page utile aux humains mais sans valeur SEO (filtres, tags sans éditorial, recherche interne). **Ne JAMAIS bloquer dans `robots.txt`**, sinon Google ne lit pas le `noindex`.
4. **`rel="canonical"`** : variante technique légitime (paramètre marketing, tri/pagination).
5. **`410 Gone` + nettoyage** : page obsolète sans équivalent, **après** vérification des backlinks/conversions GSC 16 mois et suppression de tous les `[[wikilinks]]` pointant vers elle.

---

## 5. Checklist d’audit & grille de seuils quantitatifs

### Checklist opérationnelle (10 points)

- [ ] URLs plates `/<pillar>/<slug>` ; zéro sous-dossier sous `articles/<locale>/` ; toute URL déplacée consignée dans `redirects.json` (0 chaîne 301).
- [ ] `taxonomy.yaml` ≤ 4 niveaux, zéro nœud fourre-tout (`autres`/`divers`/`misc`), labels complets dans chaque locale.
- [ ] Chaque pilier et sous-nœud actif dispose d’un `hubFor` éditorial substantiel (non un simple listing) et vise ≥ 3–5 articles supports cohérents.
- [ ] 1 seule PLP désignée par intention majeure (validée par `site:` + GSC `query × page`).
- [ ] Pages prioritaires et hubs accessibles en **≤ 3 clics** depuis l’accueil.
- [ ] `BreadcrumbList` JSON-LD aligné sur `taxonomy.yaml`, toutes URLs intermédiaires en HTTP `200`.
- [ ] Maillage directionnel complet : ≥ 1 lien ascendant par article ; 2–5 liens entrants contextuels ajoutés à chaque publication/enrichissement.
- [ ] Zéro ancre générique, zéro répétition 100 % exact-match, contexte sémantique de 10–15 mots, zéro wikilink cassé.
- [ ] Audit cannibalisation exécuté (GSC `query × page` + overlap SERP 70 %) et résolu selon les 5 issues.
- [ ] Contrôles FR/UE, YMYL & Diane respectés : `rel="sponsored"` + mention avant 1er lien, urgence non commerciale d’abord sur santé/addiction, prompt avant/après Diane si un mot commercial/CTA change.

### Grille de seuils quantitatifs (sources 100 % gratuites)

| Signal mesuré | Vert (sain) | Orange (vigilance) | Rouge (action prioritaire) |
| --- | --- | --- | --- |
| **Pages orphelines éditoriales** (`/content-graph.json`) | `0 %` sur piliers/BoFu ; `< 2 %` global | `2–5 %` | `> 5 %` ou toute page pilier/offre orpheline |
| **Culs-de-sac éditoriaux** (`out_degree == 0`) | `0 %` | `1–5 %` | `> 5 %` |
| **Liens entrants vers un `hubFor` / PLP** | `≥ 5` contextuels depuis ses filles | `2–4` | `0–1` |
| **Liens entrants vers une fille publiée** | `≥ 3` (mère + 1–2 sœurs) | `1–2` | `0` (orpheline) |
| **Profondeur de clic depuis l’accueil** | `≤ 3` clics (`≤ 4` si > 1 000 pages) | `4` (petit site) | `≥ 5` clics |
| **Couverture `hubFor` éditoriale** | `≥ 90 %` des nœuds actifs | `70–89 %` | `< 70 %` ou pilier majeur vide |
| **Liens contextuels / article (1 000–2 000 mots)** | `3–8` liens internes | `1–2` ou `9–15` | `0` ou `> 25` (dilution) |
| **Ancres génériques / wikilinks cassés** | `0 %` | `< 2 %` génériques | tout cassé en prod ou `≥ 2 %` génériques |
| **Cannibalisation GSC** (≥ 2 URLs même requête) | `0` sur requêtes prioritaires | chevauchement secondaire | oscillation ou perte CTR `> 20 %` |
| **Indexation du cocon** (GSC `inspect` échantillon) | `≥ 90 %` indexé sous 30 j | `70–89 %` | `< 70 %` (alerte maillage/qualité) |

---

## 6. Trois exemples concrets Avant / Après (portfolio ShipGlows)

### Exemple 1 — Site éditorial fort volume : GoCharbon (cannibalisation `seo-contenu`)
- **Avant** : sous `topic: seo-contenu`, coexistent `cocon-semantique.md` (publié, 60 lignes) et le brouillon complet `cocon-semantique-seo-2026.md` (206 lignes) ciblant exactement la même requête *« cocon sémantique »* (overlap SERP > 90 %), avec des liens regroupés en liste de fin d’article plutôt qu’en contexte.
- **Après** : fusion du fond 2026 **dans l’URL canonique existante `/seo/cocon-semantique`** (conservation ancienneté + `translationKey`, mise à jour `updatedDate`, suppression du brouillon doublon avant publication) ; liens contextuels dans le corps vers le hub `seo-contenu` (ascendant) et entre `cocon-semantique` ↔ `topical-authority-cocon` ↔ `maillage-interne` ↔ `silos-doux-ranger-tes-articles-par-theme` avec ancres descriptives variées ; `record_seo_change` + suivi GSC J+28.

### Exemple 2 — Domaine sensible YMYL Santé / Addiction : NoCocaine & Claiire
- **Avant** : risque structurel observé dans `nococaine` entre le pilier `sevrage` (guide complet) et le sous-nœud `questions/duree-et-sevrage` (risque de page doublon « durée du sevrage cocaïne »), et tentation classique d’ancres commerciales dès le premier écran d’une page symptôme aigu.
- **Après** : séparation stricte d’intention — `/sevrage` (`hubFor`) porte le protocole global d’accompagnement ; `questions/duree-et-sevrage` traite uniquement les questions temporelles précises et renvoie vers le haut via `[[sevrage|le guide complet pour traverser le sevrage en sécurité]]`. Sur toute page de symptôme/crise (`symptomes`, `sante`, `cardiovasculaire`, `anxiete`) : **aide d’urgence non commerciale en tête** (**15 / 112**, **3114**, **Drogues Info Service 0 800 23 13 13**), sources primaires *peer-reviewed* (HAS, Inserm, Ameli), **zéro CTA commercial, zéro urgence promo, zéro FOMO**, maillage interne apaisé.

### Exemple 3 — SaaS / Produit ShipGlows (cocon libre MoFu/BoFu + free-tool)
- **Avant** : 35 micro-articles ToFu génériques (*« Qu’est-ce qu’un calendrier éditorial ? »*), déconnectés des pages produit/tarifs, 6 pages orphelines, et lien CTA modifié silencieusement pendant un rafraîchissement.
- **Après** : noyau dense de **8 pages à forte intention** (1 hub `hubFor` méthode + 4 filles MoFu/BoFu comparatif/coûts/erreurs/cas vécu + 1 *free-tool* interactif aligné `offer-and-gtm-growth-doctrine.md` + 2 pages produit/tarifs existantes) maillées de manière bidirectionnelle. Toute retouche d’un seul mot sur le CTA ou l’encart offre passe d’abord par validation explicite avant/après de Diane.

---

## 7. Filtres légaux, éthiques & YMYL FR/UE 2026 (rappel synthétique)

- **Interdits absolus** : PBN, NDD expirés détournés (*Expired Domain Abuse*), scraping/traduction auto sans accord (**CPI art. L.122-4**, **Cass. 1re civ. 15 oct. 2025**), cloaking, fermes Web 2.0, *Link Spam*, faux avis / *review gating* (**Directive Omnibus**), failles tierces (**CP art. 323-1 STAD**), cocons fractals *Scaled Content Abuse*.
- **Obligations de maillage commercial** : tout lien affilié/sponsorisé porte `rel="sponsored"` + mention explicite (« Publicité », « Collaboration commerciale », « Liens affiliés ») **avant le premier lien** (**LCEN art. 20**, **Loi n° 2023-451**).
- **Zéro dark pattern & YMYL strict** : aucun piège de navigation, aucune boucle anxieuse vers l’achat ; en santé/addiction (Claiire, NoCocaine), sécurité/urgence non commerciale en priorité absolue et zéro promesse de guérison (**Code santé publique art. L.4161-1**).
- **Règle impérative de Diane** : zéro réécriture silencieuse (même 1 mot) sur toute copie commerciale visible (`conversion-pages-and-copy-approval-doctrine.md`).
