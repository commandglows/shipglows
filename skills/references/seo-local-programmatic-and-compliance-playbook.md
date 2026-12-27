---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-local-programmatic-and-compliance-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/406-sg-seo/SKILL.md
  - skills/201-sg-enrich/SKILL.md
  - skills/references/seo-editorial-question-strategy.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/authentic-urgency-doctrine.md
  - tools/shipglows_analytics_audit.py
depends_on: []
supersedes: []
evidence:
  - "Synthèse critique 2026 du dossier drive-seo-lot-02.md (Local SEO Definitive Guide), SRTs 10/03, 10/04, 11/03, Kyle Roof M3 Local Business Organization (slides 1-8 + audit NY/Phoenix AZ) et Olivier Andrieu (120 p.)."
  - "Vérifications droit FR/UE & Google 2026 : Code conso / DGCCRF, Directive Omnibus, LCEN, Loi 2023-451, RGPD/CNIL (délib. 2020-091, Kaspr déc. 2024), CPI, Cass. 1re civ. 15 oct. 2025, AI Act Règlement UE 2024/1689 Art. 50 (2 août 2026), Code santé publique L.4161-1, Google Spam Policies & GBP Guidelines."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/seo-local-programmatic-and-compliance-playbook.md selon 99-integration-manifest.md."
---

# Playbook — SEO Local Propre, pSEO Anti-Doorway & Conformité FR/UE / YMYL (2026)

**Feuille conditionnelle directe (zéro chaînage vers des feuilles locales sœurs).**

## Activation Gate

Charger cette feuille lorsque le travail SEO ou éditorial concerne :

- un établissement local, une zone desservie, une fiche Google Business Profile (GBP), des citations NAP FR/UE ou un JSON-LD `LocalBusiness` ;
- la création ou l’audit d’une famille de pages générées / programmatiques (annuaire d’outils, comparatifs en série, pages multi-zones) ;
- un contrôle de conformité légale/éthique FR/UE 2026 (DGCCRF, Directive Omnibus/avis, LCEN/affiliation, RGPD/CNIL, CPI, AI Act, santé/YMYL).

Ne pas charger pour une retouche technique isolée sans dimension locale, programmatique ni réglementaire.

## Frontières de handoff (zéro duplication)

- **Témoignages on-site, hiérarchie de preuves, consentement & VoC** : `skills/references/proof-testimonials-and-voc-doctrine.md`.
- **Urgence légitime & interdiction promo santé/addiction** : `skills/references/authentic-urgency-doctrine.md`.
- **Pages de conversion (hero, FAQ objections, pricing) & verrou Diane 1-mot** : `skills/references/conversion-pages-and-copy-approval-doctrine.md`.
- **Annuaires curatés, comparateurs, pages alternatives & PR réactif** : `skills/references/editorial-pr-and-authority-outreach-playbook.md`.
- **Offre avant croissance & *free-tools*** : `skills/references/offer-and-gtm-growth-doctrine.md`.

> [!CAUTION]
> **Règle impérative de Diane (`conversion-pages-and-copy-approval-doctrine.md`) :** toute modification — **même d’un seul mot** — d’un texte commercial visible (page de vente, landing, pricing, hero, promesse offre, CTA commercial, encart offre ou FAQ décisionnelle) exige un **prompt de validation explicite avant/après auprès de Diane** avant édition.

---

## 1. SEO Local propre (2026)

### 1.1 Google Business Profile (GBP) — hygiène anti-suspension
- **Unicité préalable** : vérifier qu’aucune fiche n’existe déjà avant d’en créer une (les doublons diluent et déclenchent des suspensions).
- **Nom légal exact, zéro bourrage** : raison sociale/enseigne réelle uniquement. Les mots-clés vont dans la **catégorie principale** (levier n° 1), les **catégories secondaires véridiques**, les **Services/Produits**, la description naturelle (≤ 750 car.) et le site.
- **Adresse physique vs Service-Area Business (SAB)** : adresse affichée uniquement si accueil physique avec personnel aux horaires déclarés. **Interdiction absolue** des boîtes postales, domiciliations mail-only ou bureaux virtuels vides. Si intervention chez le client : mode **SAB**, **adresse masquée**, rayon réaliste (~2 h de trajet max).
- **Complétude & vérification vidéo** : horaires réguliers + exceptionnels, attributs exacts (PMR, paiement, langues), photos réelles et nettes (**sans géotagging EXIF inutile** — Google le supprime à l’upload), Q&A utiles, Posts ponctuels informatifs. Préparer la **vérification vidéo continue** et éviter les rafales d’éditions sensibles (nom/téléphone/adresse) sur une fiche récente.

### 1.2 Cohérence NAP & socle FR/UE 2026 (5 piliers — zéro spam)
- **NAP rigoureusement identique** (`Name, Address, Phone`, formatage inclus) entre site, GBP et annuaires. Ne jamais exposer de fausse adresse pour un SAB.
- **5 piliers FR/UE prioritaires** (corrigeant les listes 2020 obsolètes sans PagesJaunes/SIRENE et avec `factual.com` mort) :
  1. **Google Business Profile** (`business.google.com`)
  2. **Apple Business Connect** (`businessconnect.apple.com` — Plans, Siri, Apple Intelligence)
  3. **PagesJaunes** (`pagesjaunes.fr`)
  4. **Annuaire des Entreprises officiel** (`annuaire-entreprises.data.gouv.fr` — cohérence INSEE/SIREN/SIRET/RNE)
  5. **Bing Places for Business** (`bingplaces.com`) + **Mappy** (`mappy.com`)
  - *Compléments uniquement si légitimes métier* : Doctolib, TheFork, CCI/CMA, fédérations pro, `jaccede.com` (accessibilité PMR des ERP), Kompass/Europages (B2B/export), OpenStreetMap/Waze.
- **Audit NAP en 3 couleurs** : **Vert** (exact, 0 doublon), **Jaune** (écart cosmétique), **Rouge** (erreur ou doublon → corriger **avant** toute nouvelle inscription). **10–20 présences irréprochables > 135 annuaires automatisés.**

### 1.3 Pages locales utiles & JSON-LD `LocalBusiness` vérifié
- **Pages locales anti-doorway (méthode SIL raisonnée)** : partir d’une zone réellement desservie. Chaque page locale porte de vraies preuves : chantiers/cas réels + photos, contraintes locales spécifiques, équipe/délais/frais exacts, FAQ locale issue de vraies questions, carte ciblée uniquement sur la page locale correspondante (ou footer en mono-ville). **Zéro bloc de villes empilées en footer.**
- **CRO local (règle des 3 secondes)** : contact prioritaire (téléphone ou RDV) visible **sans scroller** sur mobile et desktop, contraste texte/fond élevé, couleur d’action constante, appel *click-to-call* mobile si pertinent. *(Validation Diane obligatoire avant édition de tout copy/CTA commercial visible.)*
- **JSON-LD `LocalBusiness` (zéro copier-coller aveugle)** :
  - `https://schema.org`, sous-type exact (`Plumber`, `Dentist`, `Restaurant`, `LocalBusiness`…), `@id`, `name`, `url`, `telephone` (E.164), `image`/`logo`, `address` (`PostalAddress` — omis ou réduit à `areaServed` si SAB sans accueil public), `geo`, `hasMap`, `openingHoursSpecification`, `sameAs` (profils officiels actifs uniquement — jamais Google+).
  - **Validation croisée obligatoire** : `address` ↔ `geo` ↔ `hasMap` ↔ texte visible ↔ GBP (prévention des bugs types *NY address + Phoenix Medspa GPS* observés dans des templates de cours) + test **Rich Results Test** ET **Schema.org Validator**.
  - **Interdiction absolue** du *self-serving `AggregateRating` / `Review`* sur son propre `LocalBusiness` ou `Organization`.

### 1.4 Avis Google éthiques & protocole 4 temps contre les faux avis
- **Collecte neutre et universelle** : utiliser le **lien officiel natif GBP (`g.page/r/.../review`) + QR code** (plus besoin de `bit.ly` tiers), rythme régulier, **tous les clients sans pré-filtrage**. **Zéro *review gating***, zéro remise/cadeau contre avis, zéro avis de proches/salariés, zéro mot-clé imposé.
- **Protocole 4 temps face à un faux avis 1 étoile** *(un prospect ne fuit pas un 1 étoile isolé, il fuit le silence)* :
  1. **Vérifier** en interne (client réel, homonyme, erreur d’établissement, concurrent).
  2. **Répondre publiquement en ≤ 4 lignes, calme et factuel** (zéro donnée personnelle RGPD, zéro débat agressif) : remercier, noter factuellement l’absence de dossier correspondant, inviter à vérifier via contact direct.
  3. **Signaler dans l’outil officiel Google** sous le **motif exact** (*faux contenu*, *conflit d’intérêts*, *hors sujet* — jamais « haineux » par défaut), documenter et faire appel si refus.
  4. **Escalade proportionnée** : forum d’aide GBP, **SignalConso** si campagne malveillante/concurrence déloyale organisée, juridique uniquement si diffamation grave avérée.

---

## 2. SEO Programmatique propre (pSEO 2026 anti-Doorway / anti-*Scaled Content Abuse*)

Google sanctionne ***Scaled Content Abuse*** (mars 2024–2026, IA ou humain = même règle) et ***Doorway Abuse***.

### 2.1 Go / No-Go Gate à 5 critères obligatoires (avant toute génération)
1. **Jeu de données propriétaire, structuré ou vérifié** (source maintenable : tests réels, tarifs datés, compatibilités, données publiques enrichies — jamais un croisement cartésien de mots-clés).
2. **Intention distincte prouvée** : test d’overlap SERP obligatoire — si **≥ 7 à 9 résultats / 10** sont identiques entre deux variantes (ex. singulier/pluriel, synonymes proches), **1 seule page**.
3. **Utilité autonome par page** : la page résout une vraie tâche sans être un entonnoir vide vers une autre URL.
4. **Capacité de maintenance réelle** : propriétaire désigné pour actualiser prix, statuts et disponibilités.
5. **Surface déclarée** dans `content-map.md` / `page-intent-map.md` et `claim-register.md` (zéro note ou test inventés).

### 2.2 Différenciation substantielle, Hub-and-Spoke & Pilote obligatoire
- **Anti-*mad-libs*** : pas de simple substitution `{service} + {ville}` ou `{A} vs {B}`. Chaque page doit contenir des **données propres vérifiées**, une **analyse décisionnelle spécifique** (*« idéal si / à éviter si »*, compromis concrets), et une **utilité structurée/interactive** (tableau comparatif daté, calculatrice, captures), le tout rendu en **HTML SSR/SSG** (texte + liens + JSON-LD visibles sans JS).
- **Architecture Hub-and-Spoke ≤ 3 clics** : `Hub index` → `Sous-hubs par usage réel` → `Spokes` + maillage horizontal pertinent + sitemaps XML segmentés si volume important.
- **Hygiène d’indexation des facettes** : **≤ 1 critère de filtre indexable** disposant d’au moins **3 items qualifiés** et d’une demande prouvée ; sinon `<meta name="robots" content="noindex, follow">` (retiré du sitemap, **jamais** bloqué dans `robots.txt`) ou `rel="canonical"` vers le hub.
- **Protocole obligatoire Pilote → Mesure → Scale** :
  1. Lancer **10 à 30 pages pilotes** (combinaisons à plus forte demande prouvée).
  2. Soumettre le sitemap et suivre **4 à 8 semaines** via **`shipglows-gsc.sh`** (`inspect` + performances : surveiller *« Explorée / Détectée, actuellement non indexée »*, impressions, CTR, clics, absence de cannibalisation).
  3. Verdict ***Kill / Improve / Scale*** : ne scaler que sur indexation saine et utilité prouvée.

---

## 3. Filtre légal, éthique & YMYL FR/UE 2026 (socle transverse)

| Cadre juridique / gouvernance | Textes clés (2026) | Obligations opérationnelles SEO & contenu | Risques / sanctions |
| --- | --- | --- | --- |
| **1. Pratiques commerciales & prix** | **Code conso L.121-2, L.121-3, L.121-4, L.112-1-1, L.217-3** ; **DGCCRF** / SignalConso | Allégations chiffrées/comparatives prouvées et datées ; **prix TTC** clairs ; prix de référence 30 j (zéro faux prix barré) ; garantie légale 2 ans ; zéro fausse urgence ou faux compteur social. | 2 ans / **300 000 €** (**750 000 €** en ligne / **10 % CA**). |
| **2. Avis clients & anti-*review gating*** | **Directive Omnibus (UE 2019/2161)** ; **Code conso L.121-4 27°–28°, L.111-7-2, D.111-16–19** | Zéro faux avis, zéro achat/échange, zéro *review gating*, zéro fausse mention « avis vérifiés ». Si avis affichés sur site : date d’avis, date d’expérience, mode de contrôle, critères de tri et signalement gratuit. | 2 ans / **300 000 €–750 000 €** / **10 % CA** + suspension GBP. |
| **3. Mentions légales & affiliation/sponsoring** | **LCEN art. 19–20** ; **Loi n° 2023-451** (9 juin 2023) ; Google Link Spam | Mentions légales permanentes et directes. Tout lien affilié/sponsorisé : **(a) mention humaine claire** (« Publicité », « Collaboration commerciale », « Liens affiliés ») **avant le 1er lien / au-dessus de la ligne de flottaison** + **(b) `rel="sponsored"`**. | Mentions : 1 an / **75 000 €** (×5 morale). Pub cachée : 2 ans / **300 000 €**. |
| **4. RGPD, CNIL, Outreach, IP & Travail** | **RGPD** ; **CNIL délib. 2020-091** & **décision Kaspr (5 déc. 2024)** ; **CPCE L.34-5** ; **CPI L.122-4 & L.713-2** ; **Cass. 1re civ. 15 oct. 2025** ; **Code travail L.1132-1** ; **CP 323-1 STAD** ; **ANJ** | Privilégier l’analytics **exempté CNIL** (`@shipglows/astro-analytics` + opt-out, zéro tracker tiers sans CMP, **zéro tracker tiers sur routes santé/addiction**). Outreach B2B : adresses pro liées à la fonction, info source art. 14, désinscription, **zéro scraping LinkedIn opaque** (amende Kaspr **240 000 €**). Zéro traduction/scraping sans accord écrit. Zéro champ « Nationalité » en recrutement. Zéro exploitation de failles ni jeux non agréés. | CNIL : **20 M€ / 4 % CA** ; contrefaçon pénale/civile ; ANJ : 5 ans / 750 000 €. |
| **5. AI Act UE & Spam Policies Google** | **Règlement (UE) 2024/1689 Art. 50** (2 août 2026) & Art. 99 ; **Google Spam Policies 2024–2026** | Information claire si interaction IA, marquage médias synthétiques, supervision humaine effective sur sujets d’intérêt public/santé. Zéro *Scaled Content Abuse*, *Site Reputation Abuse* (durci janv. 2025), *Expired Domain Abuse*, *Doorway Abuse*, *date spoofing*. | AI Act : **15 M€ / 3 % CA** ; désindexation / actions manuelles. |
| **6. Santé, Santé mentale & Addiction (YMYL)** | **Code santé publique L.4161-1** ; **Code conso L.121-2** ; doctrines ShipGlows (Claiire, NoCocaine) | Zéro promesse thérapeutique/guérison ni diagnostic ; sources *peer-reviewed* (HAS, Inserm, OMS, PubMed) ; **aide d’urgence non commerciale prioritaire** sur pages de crise/danger ; **zéro dark pattern, zéro urgence promo, zéro FOMO, zéro sollicitation intrusive d’avis**, zéro tracker pub tiers ; témoignages volontaires, consentis et anonymisés uniquement. | Pénal santé publique + tromperie + préjudice humain + déclassement YMYL. |
| **7. Verrou copy commerciale de Diane** | `conversion-pages-and-copy-approval-doctrine.md` | **Toute modification — même d’un seul mot — d’un texte commercial visible** exige un **prompt avant/après validé par Diane** avant édition. Zéro réécriture silencieuse. | Non-conformité gouvernance fondatrice. |

---

## 4. Checklists opérationnelles & Exemples Avant / Après

### Checklist Local + pSEO + Conformité (10 points)
- [ ] GBP : nom légal strict, catégorie exacte, adresse physique légitime **ou** SAB masquée (~2 h), vérification vidéo prête, lien avis officiel `g.page/r/.../review` sans *review gating*.
- [ ] NAP FR/UE identique sur les 5 piliers (GBP, Apple Business Connect, PagesJaunes, `annuaire-entreprises.data.gouv.fr`, Bing Places/Mappy) — audit Vert/Jaune/Rouge.
- [ ] JSON-LD `LocalBusiness` validé par recoupement (`address` ↔ `geo` ↔ `hasMap` ↔ texte visible ↔ GBP), `https://schema.org`, 0 `AggregateRating` *self-serving*.
- [ ] pSEO : 5/5 critères Go/No-Go validés (dataset vérifié, overlap SERP < 70 %, utilité autonome, maintenance, surface déclarée).
- [ ] Facettes combinées < 3 items en `noindex, follow` (jamais bloquées dans `robots.txt`) ; pilote **10–30 pages suivi 4–8 sem. GSC** avant tout scale.
- [ ] Mentions légales LCEN accessibles + **mention affiliation avant 1er lien + `rel="sponsored"`**.
- [ ] Analytics exempté CNIL (`@shipglows/astro-analytics`) ; zéro tracker tiers sur routes santé/addiction (`shipglows-analytics-audit`).
- [ ] Zéro traduction/scraping non autorisé (CPI L.122-4 / Cass. 15 oct. 2025) ; supervision humaine AI Act Art. 50.
- [ ] YMYL Claiire/NoCocaine : sources *peer-reviewed*, urgence d’abord sans CTA, zéro dark pattern.
- [ ] Validation explicite avant/après de Diane sur tout mot commercial visible modifié.

### Trois exemples concrets Avant / Après (portfolio ShipGlows)

| Cas | ❌ AVANT (Rejeté — Spam / Doorway / Illégal) | ✅ APRÈS (2026 — Propre & Conforme) |
| --- | --- | --- |
| **Annuaire d’apps / outils (type NoteFinderz)** | 500 fiches IA `{App X} : avis et prix` sans test ni différence, 50 pages de filtres vides indexées (`/notes-ios-gratuit-hors-ligne-etudiant/` à 1 outil). | Pilote de 20–30 fiches sur **matrice vérifiée et datée** (sync hors-ligne, export, chiffrement, tarif TTC, plateformes), verdict *« idéal si / à éviter si »*, `noindex, follow` sur toute facette < 3 outils, mesure GSC 4–8 sem. avant scale. |
| **Comparatifs outils (type GoCharbon `A vs B`)** | 120 paires croisées au kilomètre sans test, notes inventées `4,8/5`, liens affiliés cachés en footer sans `rel="sponsored"`. | Uniquement les paires à **demande prouvée**, critères vérifiés et datés (tarifs TTC 2026, conformité CNIL/RGPD FR, limites), **mention affiliation avant 1er lien + `rel="sponsored"`**, verdict par profil (solo / PME / agence). |
| **Établissement local / multi-zones** | 80 pages `{Plombier}+{Commune}` copiées-collées, faux avis filtrés, boîte postale affichée, JSON-LD copié avec GPS d’une autre ville. | 5–10 pôles **réellement desservis** avec chantiers locaux réels, délais/frais exacts, SAB si pas d’accueil public, lien avis natif neutre sans *review gating*, JSON-LD vérifié par recoupement (`address` ↔ `geo` ↔ `hasMap` ↔ GBP). |
