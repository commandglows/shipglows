---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 006-sg-design
scope: visual-hierarchy-dashboard-craft-and-screen-critique
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/006-sg-design/SKILL.md
  - skills/006-sg-design/references/design-reference-index.md
  - skills/006-sg-design/references/design-audit-playbook.md
  - skills/008-sg-customer/SKILL.md
  - skills/references/design-system-token-contract.md
  - skills/references/landing-page-experience-coherence.md
  - skills/references/functional-excellence-contract.md
depends_on: []
supersedes: []
evidence:
  - "Blitz ux-design-parcours (2026-12-27) : synthèse d’écarts visuels opérationnels sur 006-sg-design/008-sg-customer, sources vérifiées Medina (2019/2022), Forte (2023), Oakley & Schewe (2020), Grandin, Assenheim et W3C WCAG 2.2/COGA. Note : la vidéo Refactoring UI (.mp4) n’a pas pu être lue par le lecteur média ACP — zéro leçon vidéo non observée n’est inventée ici."
next_review: "2027-06-27"
next_step: "Revoir et brancher via 99-integration-manifest.md ; compléter éventuellement après déblocage optionnel de la vidéo Refactoring UI."
---

# Hiérarchie Visuelle, Design Systems & Revue Critique d’Écrans

Feuille conditionnelle directe (aucun chaînage vers d’autres feuilles locales selon `skill-instruction-layering.md`).

> **Rappel impératif — Texte commercial visible (verrou 1 mot de Diane) :** Toute modification d’un texte commercial visible (hero, titre, sous-titre, slogan, CTA y compris encart d’offre, bloc d’objection, FAQ décisionnelle, garantie, texte tarifaire, email commercial) — **même d’un seul mot** — exige la validation explicite de Diane via un prompt intégré T3 Code affichant : (1) la surface cible, (2) le texte exact `Avant`, (3) le texte exact `Après`, (4) la justification en 1 ligne. Aucune réécriture silencieuse pendant une passe de polish visuel ou de revue d’écran.
>
> **Garde-fou `claim-register.md` :** Ne jamais présenter une grille visuelle ou ergonomique comme une certification légale publique (`RGAA`/`EAA`/`WCAG`/`RGPD`).

---

## Activation Gate & Frontière de propriété

- **Charger quand :** conception, refactorisation, audit UI (`006-sg-design interface | audit ui`) ou critique de composition (`008-sg-customer critique`) d’un **écran applicatif, dashboard, workspace, liste, tableau, vue de détail ou panneau de réglages** (ou en complément visuel d’une landing page une fois la déduplication sémantique résolue).
- **Ne pas charger quand :** tâche backend pure, migration technique de tokens sans composition d’écran, rédaction éditoriale isolée, ou contrôle de chargement de police pure.
- **Complémentarité zéro-doublon :**
  - `design-system-token-contract.md` reste souverain pour les tokens, `@shadcn/lint`, `shipglows_design_lints` et l’interdiction des valeurs littérales.
  - `web-typography-contract.md`, `product-color-system-contract.md` et `product-iconography-contract.md` restent souverains pour les polices, espaces colorimétriques/contraste et familles d’icônes (Phosphor).
  - `landing-page-experience-coherence.md` reste souverain pour les pages marketing/vente ; **ce playbook en est le pendant opérationnel pour les applications et tableaux de bord**.

---

## 1. Hiérarchie visuelle, séparation de surfaces & typographie appliquée

### 1.1 Échelle de séparation des surfaces (Anti-« Box Soup »)

Séparer les zones en suivant cet ordre de légèreté croissante — **ne jamais passer directement à l’échelon 4 ou 5** si l’échelon précédent suffit :

1. **Proximité & espace blanc** (regrouper par le sens avant d’ajouter du chrome).
2. **Décalage subtil de surface** (token sémantique `canvas` vs `surface-subtle` / `surface-raised`).
3. **Filet fin (1 px)** ou séparateur horizontal simple (privilégier les lignes horizontales aux grilles complètes).
4. **Bordure explicite** (réservée aux contrôles interactifs, champs de saisie et cartes sélectionnables).
5. **Ombre / élévation** (réservée aux éléments flottants : modales, popovers, menus, barres collantes).

- **Interdiction :** empiler **bordure lourde + ombre portée marquée + fond teinté saturé** sur une carte statique ordinaire, ou imbriquer plus de 2 niveaux de cadres visibles (« boîtes dans des boîtes »).

### 1.2 Loi de proximité Gestalt chiffrée

Sur l’échelle canonique `4px` / `8px` du design system, vérifier systématiquement la hiérarchie relationnelle :

```text
gap intra-élément (ex. icône ↔ label)
  < gap intra-groupe (ex. label ↔ champ, titre ↔ valeur KPI)
    < gap inter-groupe (ex. champ A ↔ champ B, carte ↔ carte)
      < gap inter-section (ex. strip KPI ↔ tableau principal)
```

Un espacement identique partout efface la structure cognitive : l’utilisateur doit identifier les groupes **avant de lire les mots**.

### 1.3 Hiérarchie Label vs Valeur & Data-Ink Restraint

- **Désaccentuer les libellés statiques** au profit des valeurs dynamiques : combinaison de **taille plus petite + graisse normale + token de texte secondaire/muté** (en préservant un contraste WCAG 2.2 AA `≥ 4,5:1` pour tout texte lisible).
- **Chiffres alignés & comparables :** appliquer `font-variant-numeric: tabular-nums` sur tous les KPIs, prix TTC, compteurs, dates tabulaires et colonnes numériques.
- **Unités & métadonnées subordonnées :** placer `€ TTC`, `/mois`, `ms`, `j` dans un poids/ton plus discret que la valeur chiffrée principale (sans sacrifier la clarté tarifaire légale).

### 1.4 Artisanat typographique au-delà du chargement

- **Combiner graisse + couleur sémantique** plutôt que multiplier des sauts de taille excessifs (ex. titre section `16 px semi-bold` + texte primaire vs sous-titre `14 px regular` + texte secondaire).
- **Tracking contextuel :** légèrement resserré sur les grands titres d’affichage (`display`), légèrement aéré sur les micro-labels majuscules (à utiliser avec parcimonie).
- **Casse mixte par défaut** (+5 à +10 % de vitesse de lecture vs tout-majuscules — Medina). Éviter les longs paragraphes justifiés et les graisses *hairline/thin* sur de petits textes UI.
- **Mesure & densité lisibles :** texte long `≤ 78 car./ligne` (idéal courant ~55–75), blocs de cartes/bannières **≤ 30 mots / 6–8 lignes** avant résumé ou divulgation progressive.

### 1.5 Vision sémantique & Effet Cathédrale

- **Vision-first utilitaire (Medina Loi 9) :** un visuel congruent (aperçu réel, schéma, état structuré) remplace avantageusement un mur de texte — la recherche rappelle qu’un visuel *pertinent* double ou multiplie la rétention comparé au texte nu. **Bannir** cliparts stock, illustrations décoratives vides et bannières AI génériques sans responsabilité fonctionnelle.
- **Effet Cathédrale (Meyers-Levy & Zhu 2007, via Forte) :**
  - Écrans **d’exploration, de réflexion, de création ou d’accueil** → espace blanc généreux, respiration verticale, faible densité.
  - Écrans **d’exécution, de triage, de configuration ou de checkout** → structure plus compacte, séquencée, focalisée sur la tâche unique.

---

## 2. Actions, tableaux, badges, icônes & Dark Mode

### 2.1 Hiérarchie d’actions & séparation destructive

- **Budget d’emphase :** **1 seul bouton primaire plein** par vue, panneau ou modale active.
- **Échelle stricte :**
  - **Primaire** (plein, accent du design system) : l’action décisive attendue.
  - **Secondaire** (contour ou tonal neutre) : alternative valide et sûre (`Enregistrer en brouillon`, `Exporter`, `Voir un aperçu`).
  - **Tertiaire / utilitaire** (ghost ou lien texte) : actions contextuelles fréquentes (`Annuler`, `Réinitialiser`).
- **Séparation destructive :** ne jamais coller un bouton `Supprimer` / `Révoquer` plein rouge juste à côté du bouton primaire `Enregistrer` / `Confirmer`. Utiliser une séparation spatiale (opposé de la barre ou menu contextuel), une emphase atténuée tant qu’il n’est pas dans un dialogue de confirmation dédié, et un libellé explicite décrivant l’objet et la réversibilité.

### 2.2 Grammaire des tableaux & vues de données

- **Alignement sémantique :** texte aligné au **début** (*start*, compatible RTL) ; nombres, montants et pourcentages alignés à la **fin** (*end*) avec **précision décimale identique** et `tabular-nums`.
- **Respiration :** privilégier les filets horizontaux subtils + espace vertical régulier ; **éviter** le cumul zébrage + quadrillage vertical lourd.
- **Responsive :** ne jamais comprimer un tableau de 8 colonnes sur 320–390 px ; basculer en cartes/listes libellées conservant la relation `attribut → valeur → action`, sans défilement horizontal global de la page.
- **Tri, filtres & absence de résultat :** indiquer la colonne triée et l’ordre (texte + icône + `aria-sort`), et ne jamais proposer un bouton `Créer` en action principale quand un filtre renvoie 0 résultat.

### 2.3 Retenue des badges, pastilles & icônes

- **Pastilles de statut discrètes :** fond teinté doux (token sémantique faible opacité) + texte foncé/contrasté + éventuelle icône/point fixe — **jamais** de badges saturés criards plus visibles que le CTA principal.
- **Pas de bruit iconographique :** réserver les icônes aux repères qui améliorent réellement l’*information scent* ou la navigation ; éviter de coller une icône décorative devant chaque ligne de formulaire ou chaque puce répétitive. Respecter le canon `Phosphor` + nom accessible (`product-iconography-contract.md`).

### 2.4 Élévation Dark Mode & confort sensoriel

- **Pas de copie des ombres claires en mode sombre :** les ombres noires disparaissent sur fond foncé. Exprimer la hiérarchie par des **paliers progressifs de luminosité de surface** (ex. `canvas` < `card` < `popover` < `modal`) accompagnés de **filets fins subtils** issus des tokens.
- **Confort sensoriel (Grandin & Assenheim) :** proscrire les fonds `#FFFFFF` aveuglants associés à des textes ultra-fins ou des blocs hyper-saturés adjacents ; **bannir** points pulsants, halos LED, *glows* décoratifs génériques et badges clignotants.

---

## 3. Cohérence des Dashboards & Workspaces (pendant opérationnel des landings)

| Zone / Règle | Standard ShipGlows | Défaut à signaler |
| --- | --- | --- |
| **Strip KPI supérieur** | **3 à 4 indicateurs décisifs max** reliés à une action ou décision réelle | Mur de 8–12 compteurs vanité sans hiérarchie ni contexte |
| **Hiérarchie décision / référence** | Zone primaire = « Qu’est-ce qui demande mon action maintenant ? » ; analytique secondaire repliée ou en dessous | Graphiques décoratifs géants poussant les actions utiles hors écran |
| **Navigation principale** | **≤ 4–5 groupes** organisés par **actionnabilité** (ex. Projets actifs / Domaines / Références / Archives) | Sidebar de 12+ entrées triées par type technique de fichier |
| **Barre de filtres & recherche** | Emplacement constant, état actif visible en puces effaçables + bouton `Réinitialiser` | Filtres cachés ou actifs sans indicateur (filtre fantôme à 0 résultat) |
| **Cohérence de densité** | Un même niveau de densité (compact / normal / confortable) entre cartes et tableaux d’un écran | Mélange arbitraire de cartes aérées XXL et de lignes compressées |
| **Garde-fou Design System** | Zéro valeur brute hors autorité de tokens ; primitives natives/headless maintenues ; aucune copie esthétique « Dribbble » sans fonction | Overrides locaux CSS/Tailwind arbitraires, forks de composants vendor |

---

## 4. Grille de Revue Critique d’Écrans (8 axes `Pass / Watch / Blocker`)

À utiliser en `006-sg-design audit ui`, `006-sg-design interface` ou `008-sg-customer critique` (noter chaque axe : **`Pass`**, **`Watch`**, **`Blocker`** ou **`N/A`**, avec surface exacte + preuve observée).

| # | Axe | Question diagnostique (test terrain) | Critère `Blocker` |
| --- | --- | --- | --- |
| 1 | **Squint test & 5 secondes** | En plissant les yeux, quel ordre 1 → 2 → 3 l’œil suit-il ? La promesse/tâche est-elle claire en ≤ 5 s ? | Aucun point focal net, ou élément accessoire plus loud que l’action principale |
| 2 | **Hiérarchie & anti-box-soup** | Lit-on les valeurs clés sans lire chaque libellé ? Séparation légère (espace/surface/filet) et `tabular-nums` ? | Cadres imbriqués lourds, nombres désalignés, texte micro illisible |
| 3 | **Budget attentionnel** | Y a-t-il ≤ 4 choix/groupes simultanés par zone, zéro PAM parasite (popup, badge pulsant, bannière concurrente) ? | Mur de choix indifférenciés, interruption en cours de tâche critique |
| 4 | **Actions & friction symétrique** | 1 seul bouton primaire plein ? Action destructive séparée ? Sortie/annulation aussi simple que l’entrée ? | 2+ CTA concurrents, suppression collée au commit, sortie enterrée |
| 5 | **Design System & tokens** | Consommation stricte des tokens (light/dark/états), densité homogène, icônes cohérentes (`Phosphor`) ? | Dérive littérale non justifiée, dark mode cassé ou inversé aveuglément |
| 6 | **Couverture des états** | Vide (4 types), chargement (> 150–300 ms), partiel, erreur, hors-ligne, permission, bloqué et succès couverts ? | Écran vide mort, erreur générique « Une erreur est survenue », saisie perdue |
| 7 | **Accessibilité WCAG 2.2 / COGA** | Focus visible non obstrué (sticky/banners/tours), cibles `≥ 24 px` (`44 px` mobile), contraste AA, `reduced-motion` ? | Blocage clavier, focus invisible/masqué, contraste `< 4,5:1` / `< 3:1`, flash > 3/s |
| 8 | **Honnêteté, FR/UE 2026 & texte commercial** | Zéro faux levier, zéro dark pattern, IA signalée (AI Act Art. 50), texte commercial **gelé sauf validation Diane** ? | Fausse urgence, bouton mort, frais cachés, modification commerciale sans accord Diane |

**Règle de notation :** la note globale reflète le **pire axe bloquant**, jamais une moyenne qui masque un `Blocker`. En mode `008-sg-customer critique`, accompagner le constat de 2–3 alternatives concrètes de composition (`Actuel` vs `Option 1 / 2 / 3`) sans modifier la source.

---

## 5. Exemples concrets Avant → Après

| Contexte | Avant (à corriger) | Après (cible ShipGlows) |
| --- | --- | --- |
| **1. Carte KPI** | Bordure `2px`, ombre épaisse, libellé `"REVENUS MENSUELS TOTAL"` en gras 14 px noir, valeur `14280€` non tabulaire, pastille rouge fluo `"LIVE"`. | Surface subtile sans ombre, libellé `"Revenus mensuels"` en 12 px secondaire, valeur **`14 280`** `tabular-nums` + `€ TTC` discret, indicateur de période daté réel (zéro faux badge LIVE). |
| **2. Barre d’actions** | `[Supprimer le projet]` (plein rouge) collé à `[Annuler]` et `[Publier]` (plein bleu) + `[Exporter]` (plein vert). | Gauche : `Supprimer le projet` (texte discret/menu avec dialogue dédié) · Droite : `Exporter` (contour), `Publier` (unique primaire plein). |
| **3. Tableau clients/factures** | Nombres centrés (`12 €`, `1450.5€`), zébrage foncé + bordures verticales partout, 9 colonnes tassées sur mobile. | Texte aligné début, montants alignés fin (`tabular-nums`, 2 décimales constantes), filets horizontaux fins, bascule cartes libellées sous breakpoint mobile. |
| **4. Mode sombre & statuts** | Ombres noires `box-shadow` invisibles sur fond `#0B0B0B` + pastilles vert/rouge fluo `#00FF00`/`#FF0000`. | Paliers de surface `#0F1115` → `#161A22` → `#1E2430` + filet 1 px discret ; pastilles teintées douces avec icône + texte clair contrasté `≥ 4,5:1`. |
| **5. Panneau d’audit dense** | 1 bloc de 60 lignes mêlant fautes d’orthographe et blocages critiques, 1 icône devant chaque puce. | Synthèse 3 lignes en haut (`Blocker : 2 · Watch : 3`), 2 bacs (*Indispensable* déployé / *Optionnel* replié), zéro icône décorative répétée, détail brut dans un tiroir. |

---

## 6. Filtres légaux FR/UE 2026 & protection des marques santé/addiction

- **Filtres préventifs d’interface (jamais claim public de conformité) :**
  - **DSA Art. 25 & EDPB 03/2022 :** aucune asymétrie visuelle trompeuse entre `Accepter` / `Refuser` (cookies, consentement, upsell) ; hiérarchie neutre des options légitimes.
  - **Code de la consommation L. 121-1/2 & Directive Omnibus :** prix TTC visible d’emblée, jamais caché en fin de parcours ni masqué en micro-texte gris pâle ; résiliation d’abonnement accessible en **3 clics max** (`L. 215-1-1` : bouton direct `"Résilier votre contrat"`).
  - **EU AI Act Art. 50 (applicable depuis le 2 août 2026) :** tout composant de chat IA ou texte synthétique dispose d’un marqueur visuel clair dès le premier écran/tour.
- **Protection stricte des marques santé / addiction (`Claiire`, `NoCocaine`, bien-être) :**
  - Palette douce et apaisante par défaut (zéro rouge alarme sur rechute ou absence, zéro halo néon, zéro confettis stimulants).
  - Aucune hiérarchie visuelle « FOMO » : pas de badge `"Le plus populaire"`, pas de compte à rebours, pas de cadenas paywall sur les outils de crise ou d’aide immédiate.
  - L’interface doit offrir un **point de sortie et d’arrêt visuel clair**, sans flux infini.

---

## 7. Stop Conditions & Pressure Scenarios

### Stop Conditions
- Interrompre et router vers `006-sg-design system` si aucune autorité de design tokens n’existe.
- Ne jamais modifier la couleur, la hiérarchie ou le texte d’un bouton/titre/prix commercial sans le prompt de validation `Avant/Après` approuvé par Diane.
- Ne pas déclarer une revue d’écran « vérifiée visuellement » sur simple lecture de code ou capture unique : requérir les rendus multi-largeurs et états (`108-sg-browser`).

### Pressure Scenarios
- **`VHD-001` (Box soup sur dashboard) :** Un écran empile 3 niveaux de cartes bordurées + ombres + 10 KPIs. Appliquer l’échelle de séparation (espace/surface/filet), réduire le strip primaire à 3–4 KPIs actionnables avec `tabular-nums` et reléguer le détail en vue secondaire.
- **`VHD-002` (Bouton destructeur trop proche du primaire) :** `Supprimer` est plein rouge collé à `Enregistrer`. Séparer spatialement, rétrograder en texte/menu secondaire et imposer confirmation claire dans un dialogue distinct.
- **`VHD-003` (Dark mode plat & criard) :** Ombres invisibles + badges néon. Remplacer par paliers de luminosité de surface + filets 1 px + pastilles teintées contrastées.
- **`VHD-004` (Polissage UI dérivant sur texte commercial) :** Lors d’un audit visuel, l’agent repère qu’un titre hero ou un CTA est trop long. Il propose le `Avant/Après` via prompt T3 Code à Diane et **ne modifie aucun mot** avant accord explicite.
- **`VHD-005` (Dashboard d’app santé/addiction) :** Un design inspiré d’une référence SaaS affiche un badge rouge clignotant `"Série brisée — 0 j !"` et un CTA `"Passer Pro"`. Rejeter immédiatement : appliquer le calme sensoriel, compteur cumulatif bienveillant et zéro upsell sur détresse.
