---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 006-sg-design
scope: accessibility-wcag22-coga-and-eaa-2026
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/006-sg-design/SKILL.md
  - skills/006-sg-design/references/accessibility-audit-playbook.md
  - skills/006-sg-design/references/design-reference-index.md
  - skills/references/in-app-guidance-contract.md
  - skills/references/interface-voice-and-care.md
  - skills/references/user-profiling-and-intake-contract.md
depends_on: []
supersedes: []
evidence:
  - "Blitz ux-design-parcours (2026-12-27) : audit direct de accessibility-audit-playbook.md (v1.2.0, 2026-12-19) et vérification fin 2026 de W3C WCAG 2.2, W3C COGA (Making Content Usable), EAA Directive (UE) 2019/882 (28 juin 2025), Loi DDADUE 2023-171 / Décret 2023-931, EN 301 549 V4.1.1 (sept. 2026), RGAA 4.1.2 / RGAA 5 bêta (déc. 2026), EU AI Act Art. 50, ainsi que les sources neurodivergentes vérifiées Grandin (Ch. 4, 6-7) et Assenheim (Ch. 2-4)."
next_review: "2027-06-27"
next_step: "Appliquer les corrections normatives chirurgicales à accessibility-audit-playbook.md et brancher cette feuille via 99-integration-manifest.md."
---

# Accessibilité WCAG 2.2, Cognitive (W3C COGA) & Cadre EAA / RGAA 2026

Feuille conditionnelle directe de `006-sg-design` (aucun chaînage vers d’autres feuilles locales selon `skill-instruction-layering.md`).

> **Garde-fou `claim-register.md` (BLOQUANT) :** Ne **jamais** écrire publiquement qu’un produit ShipGlows est « conforme WCAG 2.2 », « conforme RGAA » ou « conforme EAA » sur la base d’un audit interne ou automatisé. Ces critères sont des **exigences internes de qualité et de prévention juridique** ; toute allégation publique exige un audit externe formel documenté.
>
> **Rappel impératif — Texte commercial visible (verrou 1 mot de Diane) :** Si une correction d’accessibilité (libellé de bouton, titre, texte de CTA, déclaration visible sur une page offre) change un mot commercial visible, soumettre au préalable le prompt intégré T3 Code `Avant / Après` à Diane.

---

## Activation Gate & Frontière de propriété

- **Charger quand :** audit ou implémentation d’accessibilité **approfondie WCAG 2.2 (les 9 nouveaux critères), accessibilité cognitive / neurodivergente (COGA), parcours guidés `shipglows_guide`, formulaires/auth, applications mobiles Flutter, ou revue de préparation EAA / RGAA 2026** (`006-sg-design audit a11y` ou `interface | redesign`).
- **Ne pas charger quand :** ajustement purement cosmétique sans impact d’interaction ni de lisibilité.
- **Complémentarité :** ne remplace pas `accessibility-audit-playbook.md` (qui conserve la matrice clavier/APG et l’intégration `shipglows-ui-audit`) — **en corrige les 2 défauts normatifs et comble les écarts 2.2 / COGA / EAA / RGAA 5**.

---

## 1. Corrections normatives immédiates (face à `accessibility-audit-playbook.md` v1.2.0)

1. **Séparer `2.4.13 Focus Appearance` (AAA) des critères AA :** la ligne 62 de `accessibility-audit-playbook.md` place le périmètre `2 px / contraste 3:1` dans le scan A/AA sans mentionner le niveau.
   - **AA requis :** `2.4.7 Focus Visible` + `1.4.11 Non-text Contrast` (`3:1` contre couleurs adjacentes).
   - **AAA cible recommandée (note explicite, jamais faux échec AA) :** `2.4.13 Focus Appearance` (`≥ 2 px` de périmètre équivalent + contraste `≥ 3:1` entre état focalisé et non focalisé).
2. **Marquer `4.1.1 Parsing` comme retiré / obsolète dans WCAG 2.2 :** ne plus lever de bruit de parsing HTML, sauf lorsqu’un `id` dupliqué casse réellement les références ARIA ou les labels (`4.1.2` / `1.3.1`).

---

## 2. Matrice opérationnelle des 9 nouveaux critères WCAG 2.2 (Web + Flutter + `shipglows_guide`)

| Critère (Niveau) | Ce qui doit être testé concrètement (Web) | Équivalent Flutter / `shipglows_guide` | Piège fréquent / Preuve |
| --- | --- | --- | --- |
| **2.4.11 Focus Not Obscured — Min (AA)** | Au scroll clavier (`Tab`/`Shift+Tab`), **au moins une partie** de l’élément focalisé reste visible face aux **headers sticky, CTAs/footers collants, bannières cookies, widgets chat, toasts** (`scroll-padding-top`, `scroll-margin-top`, `safe-area`). | Vérifier `Scrollable.ensureVisible`, clavier logiciel (IME) et overlays/sheets : le champ focalisé ne disparaît pas sous un bandeau bas. | Capture à 1280 px, 390 px, 320 px (reflow) et zoom 200 % |
| **2.4.12 Focus Not Obscured — Enh (AAA)** | **Aucune partie** de l’élément focalisé n’est masquée par un contenu auteur (objectif sur formulaires, checkout et auth). | Marge de dégagement complète autour du contrôle actif sous `shipglows_guide`. | Note AAA explicite |
| **2.4.13 Focus Appearance (AAA)** | Périmètre `≥ 2 px` équivalent + contraste `≥ 3:1` entre état non focalisé et focalisé (light, dark, high-contrast). | `Focus`/`ButtonStyle` distinct, épaisseur `≥ 2 dp`, contraste vérifié sur chaque thème. | Ne pas classer en échec AA |
| **2.5.7 Dragging Movements (AA)** | Toute action par glisser-déposer a une **alternative mono-pointeur sans glisser** (boutons/menu) + clavier : **carrousels/swipers, cartes, double sliders, bottom sheets glissables, Kanban**. | `Dismissible` et `ReorderableListView` doublés d’actions bouton/menu (`Monter`, `Descendre`, `Archiver`). | Preuve souris simple clic + clavier |
| **2.5.8 Target Size — Min (AA)** | Minimum **`24×24 CSS px`**, sauf exceptions exactes : **(a) cercle non chevauchant de 24 px** d’espacement, **(b) contrôle équivalent ≥ 24 px** sur la page, **(c) lien dans phrase inline**, **(d) essentiel / user-agent**. Recommandation mobile : **`44×44 px`**. | `48×48 dp` Material / `44×44 pt` HIG sur cibles tactiles primaires (`SizedBox`/padding, pas taille d’icône seule). | Mesurer hitbox réelle, pas le `<svg>` |
| **3.2.6 Consistent Help (A)** | Les **4 mécanismes W3C** présents (coordonnées humaines, contact humain, FAQ/self-help, contact automatisé/chatbot) gardent le **même ordre relatif** (DOM & visuel) sur toutes les pages et breakpoints. | Même emplacement relatif d’Aide/Support dans le shell mobile/desktop. | **Couplage AI Act Art. 50(1)** si le mécanisme est un chatbot IA |
| **3.3.7 Redundant Entry (A)** | Info déjà saisie dans le même parcours = **auto-remplie ou sélectionnable** (ex. onboarding → profiling `vf_*`/`QuizHandoffContext` → inscription/paiement, case « Facturation identique ») + **aucune perte après erreur/retour**. Exceptions : sécurité (confirmation MDP), donnée invalidée, essentiel. | Persister le brouillon entre étapes de `Stepper` / navigation arrière. | Tester aller-retour étape 2 → 1 → 2 et submit en erreur |
| **3.3.8 Accessible Auth — Min (AA)** | **Zéro test cognitif obligatoire** (mémorisation MDP, puzzle, recopie manuelle OTP) sans mécanisme d’assistance : autoriser gestionnaires MDP (`autocomplete="current-password"|"new-password"|"one-time-code"`), **interdiction absolue de bloquer `paste` (`onPaste`)**, passkeys/WebAuthn, OAuth, magic links. 2 exceptions étroites : reconnaissance d’objets / contenu personnel. | `AutofillGroup` + `autofillHints` + collage OTP autorisé + lien magique/biométrie OS. | Tester collage réel + gestionnaire MDP |
| **3.3.9 Accessible Auth — Enh (AAA)** | Supprime les 2 exceptions de `3.3.8` (parcours pur sans test cognitif, reconnaissance d’objets incluse). | Passkeys / WebAuthn / magic link natifs. | Note AAA explicite |

---

## 3. Contrôles AA critiques complémentaires & alignement `shipglows_guide`

### 3.1 Critères AA souvent oubliés en audit
- **`1.4.10 Reflow` (320 CSS px) :** un header/bandeau sticky ne doit pas confisquer `> 30 %` de la hauteur utile ni forcer de défilement horizontal global (tableaux basculés en cartes).
- **`1.4.12 Text Spacing` :** aucun texte ni bouton tronqué/superposé avec `line-height: 1.5`, `letter-spacing: 0.12em`, `word-spacing: 0.16em`, espace paragraphe `2em`.
- **`1.4.13 Content on Hover or Focus` :** tooltips et aperçus live (`ProfileIntakeCard`) doivent être **fermables (`Esc`)**, **survolables** (pointer vers l’infobulle ne la ferme pas) et **persistants** tant que le focus/survol reste actif.
- **`2.1.4 Character Key Shortcuts` :** tout raccourci mono-lettre peut être désactivé/remappé ou reste inactif hors focus explicite.
- **`2.5.1 Pointer Gestures` & `2.5.3 Label in Name` :** toute gesture multipoints a une alternative simple clic ; le nom accessible contient exactement le texte visible (contrôle vocal).
- **`3.3.4 Error Prevention (Legal, Financial, Data)` :** réversibilité, vérification ou confirmation explicite avant paiement, suppression définitive ou résiliation (`L. 215-1-1`).
- **`4.1.3 Status Messages` :** régions `role="status"` / `aria-live="polite"` présentes dans le DOM *avant* la mise à jour, sans double annonce.

### 3.2 Alignement `in-app-guidance-contract.md` (`IG-1`..`IG-4`)
- Piège de focus modal **uniquement** quand le scrim `IG-1` bloque le reste de l’écran.
- Quand la cible ouvre un panneau/menu (`IG-2`), le spotlight et la carte suivent sans recouvrir la cible (`2.4.11`/`2.4.12`), et le focus revient proprement à la fermeture.
- Boutons `≥ 44 px`, touche `Escape` met en pause, `prefers-reduced-motion` coupe animations d’entrée/scroll avec état final identique (`IG-4`).

---

## 4. Accessibilité cognitive & neurodiversité — les 8 objectifs W3C COGA opérationnalisés

Adossé à **W3C COGA (*Making Content Usable*)** et aux observations cliniques/ergonomiques vérifiées de **Temple Grandin** (hypersensibilité éblouissement/halos LED, délai de réorientation auditive, traitement concret littéral) et **Cathy Assenheim** (hypersensibilité visuelle/sonore, fatigabilité TDAH/fonctions exécutives — *en écartant strictement toute référence au mythe cerveau gauche/droit*).

| # | Objectif W3C COGA | Règle ShipGlows opérationnelle (Web & App) |
| --- | --- | --- |
| 1 | **Comprendre ce que c’est et comment s’en servir** | But de la page évident dès le 1er écran, conventions familières, **icône + libellé visible** (zéro icône mystère). |
| 2 | **Trouver ce dont on a besoin** | Hiérarchie nette, 1 action primaire évidente, sections découpées (`≤ 4` choix), recherche tolérante aux fautes. |
| 3 | **Contenu clair et compréhensible** | **Copie littérale et concrète** (Sujet–Verbe–Complément, voix active, phrases courtes, zéro double négation/sarcasme/idiome/blague d’erreur), dates/nombres non ambigus, résumés pour longs textes, acronymes expliqués une fois. |
| 4 | **Éviter les erreurs & savoir corriger** | Stabilité de layout (zéro bouton qui saute au clic), retour/undo facile, **prix/engagements annoncés d’avance**, aide préventive inline, messages de correction clairs sans reproche (`interface-voice-and-care.md`). |
| 5 | **Aider à rester concentré** | Zéro *autoplay*, zéro flash/clignotement (**≤ 3/s — `2.3.1`**), zéro parallaxe/suivi continu imposé (**`2.3.3`**, **`2.2.2`** pause/stop > 5 s), suppression du chrome superflu sur checkout/résiliation/aide crise. |
| 6 | **Ne pas dépendre de la mémoire** | Saisies précédentes visibles (`3.3.7`), indicateur d’étape/durée **avant** de commencer, pas de limite de temps stricte ou prolongation facile (`2.2.1`), auth assistée (`3.3.8`). |
| 7 | **Fournir aide et support** | Contact humain accessible (`3.2.6`), explication simple des conséquences/risques avant validation, **sauvegarde & reprise de contexte** après expiration/pause (*Ready-to-Resume*). |
| 8 | **Adaptation & personnalisation** | **Son coupé par défaut** (jamais d’audio auto ni d’alerte aiguë anxiogène — hyperacousie), respect `prefers-reduced-motion`, thèmes clair/sombre/haut contraste doux (**éviter éblouissement `#FFFFFF` pur + néon**), compatibilité zoom/extensions/TTS/gestionnaires MDP. |

**Protection spécifique santé/addiction (`Claiire`, `NoCocaine`) :** un utilisateur en détresse ou en envie subit une baisse aiguë des fonctions exécutives (cortisol) ; les **8 objectifs COGA** y sont **obligatoires en priorité P0**, notamment zéro surcharge sensorielle, zéro jargon, zéro délai de pression et accès 1 clic aux secours humains.

---

## 5. Cadre réglementaire FR/UE 2026 (EAA, EN 301 549, RGAA 4.1.2 & RGAA 5 bêta)

| Texte / Référentiel | Statut vérifié fin 2026 | Implications concrètes pour ShipGlows |
| --- | --- | --- |
| **EAA — Directive (UE) 2019/882** | **En vigueur depuis le 28 juin 2025** | Couvre e-commerce B2C, apps mobiles, banque, comms, e-books, transport, libre-service. **Seule exemption micro-entreprise de services :** `< 10` salariés **ET** `≤ 2 M€` CA/bilan. |
| **Loi DDADUE n° 2023-171 (`L. 412-13` Code conso) & Décret n° 2023-931** | **Actifs (DGCCRF + Arcom)** | Jurisprudence française 2026 : traitée comme **obligation de résultat**. Sanctions jusqu’à **7 500 € par manquement** (contravention 5e classe cumulable). |
| **EN 301 549 V4.1.1** | **Publiée sept. 2026** *(doa 30 nov. 2026 / dop 31 mai 2027 / dow 31 mai 2028)* | Intègre **WCAG 2.2 AA** + Annexe ZB. **V3.2.1** reste formellement la présomption de conformité JOUE jusqu’à citation officielle. |
| **RGAA 4.1.2 → RGAA 5 bêta** | **4.1.2 opposable aujourd’hui ; RGAA 5 bêta publié déc. 2026** (cible 2027) | RGAA 5 sépare **3 référentiels** : Web (126 critères), **Apps mobiles** et **Documents bureautiques (PDF/Office)**, avec règle tolérance zéro **« point bloquant »**. |

**Obligations opérationnelles à vérifier (au-delà du code UI) :**
1. **Déclaration d’accessibilité** publiée et datée + **canal de retour/signalement accessible** + schéma pluriannuel si applicable.
2. **Documents joints (PDF, devis, factures, e-books)** et **apps mobiles natives** : à auditer au même titre que le site web.
3. **Limite explicite de `shipglows-ui-audit` :** cet outil gratuit Playwright vérifie contraste light/dark, cibles `< 24/44 px`, overflow 390 px, `skip-link`, landmarks, `alt`, labels, Tab focus et `reduced-motion`. **Il ne prouve PAS** `3.3.7`, `3.3.8`, `2.4.11` au scroll/sticky, `2.5.7`, `3.2.6` cross-routes, les PDFs, les apps Flutter, les lecteurs d’écran (NVDA/VoiceOver/TalkBack) ni COGA.

---

## 6. Exemples Avant → Après & Checklist pré-release

### 6.1 Exemples concrets Avant → Après
| Critère | Avant (non conforme / bloquant) | Après (cible) |
| --- | --- | --- |
| **2.4.11 Focus sticky** | Le bouton `Valider` focalisé au clavier passe sous la bannière cookies / header sticky. | `scroll-padding-top/bottom` calé sur la hauteur réelle des barres sticky ; focus entièrement lisible. |
| **2.5.7 Dragging** | Liste réorganisable uniquement au glisser-déposer ; bottom sheet fermable uniquement par swipe. | Boutons `Monter / Descendre` (menu clavier) + bouton visible `Fermer` `≥ 44 px`. |
| **3.3.7 Redundant Entry** | Après choix de formule + email dans le quiz, le formulaire d’inscription redemande l’email et efface tout en cas d’erreur. | Email pré-rempli via handoff sécurisé (`vf_*` sans PII libre sensible), conservation intégrale sur erreur. |
| **3.3.8 Accessible Auth** | Champ code OTP bloquant `onPaste` + CAPTCHA énigme sans alternative. | Collage autorisé, `autocomplete="one-time-code"`, lien magique / passkey / gestionnaire MDP supportés. |
| **COGA copie & erreur** | `"Oups ! Les gremlins ont cassé la requête (ERR_422_SLG) !"` + clignotement rouge. | `"Ce lien n’a pas pu être enregistré : utilisez uniquement lettres minuscules, chiffres et tirets. Votre texte est conservé."` + 1 clic `Corriger`. |

### 6.2 Checklist rapide pré-release (10 points)
- [ ] `2.4.11` / `1.4.10` testés au `Tab` avec headers/footers sticky, bannières cookies, toasts et `shipglows_guide` actifs (320 / 390 / 1280 px, zoom 200 %).
- [ ] `2.4.13` distingué explicitement en note AAA (ne pas le mélanger à AA) et `4.1.1` retiré des rapports.
- [ ] `2.5.7` : aucune interaction ne dépend exclusivement d’un glisser-déposer.
- [ ] `2.5.8` : toute cible `≥ 24×24 px` (exceptions vérifiées) ; `44×44 px` web mobile / `48 dp` Android / `44 pt` iOS.
- [ ] `3.2.6` : aide cohérente entre pages/breakpoints (+ mention IA **Art. 50** si chatbot).
- [ ] `3.3.7` : zéro ressaisie inutile entre étapes/après erreur/retour.
- [ ] `3.3.8` : `paste` autorisé, `autocomplete` complet, gestionnaires MDP / passkey / magic link testés.
- [ ] **8 objectifs COGA** : copie littérale, son off par défaut, zéro flash > 3/s, zéro éblouissement `#FFFFFF`/néon, brouillons conservés.
- [ ] **EAA / RGAA** : déclaration d’accessibilité, canal de retour, PDFs & apps inclus dans la liste des écarts restants.
- [ ] **Claim-register** : aucun mot public « conforme RGAA/EAA/WCAG » sans audit externe formel ; **accord Diane** pour tout texte commercial retouché.

---

## 7. Stop Conditions & Pressure Scenarios

- **Stop Conditions :** ne jamais certifier une conformité WCAG/RGAA/EAA à partir de `shipglows-ui-audit` ou de captures seules ; documenter chaque preuve lecteur d’écran / clavier / appareil réel manquante comme `proof gap`.
- **`A11Y26-001` (Faux échec AA sur `2.4.13`) :** Un audit signale un focus 1,5 px comme blocage AA. Corriger la classification : évaluer AA sur `2.4.7` + `1.4.11` (`3:1`) et consigner `2.4.13` (`2 px`) comme recommandation AAA.
- **`A11Y26-002` (Header sticky + bannière cookies) :** Au `Tab` à 390 px, le champ email disparaît sous la bannière. Classer **bloquant `2.4.11` AA** et corriger le `scroll-padding` + hauteur sticky (`1.4.10`).
- **`A11Y26-003` (Champ OTP anti-collage) :** Un développeur bloque `onPaste` « pour la sécurité ». Rejeter : infraction directe **`3.3.8` AA** ; rétablir le collage et `one-time-code`.
- **`A11Y26-004` (Chatbot d’aide présent dans le pied de page) :** Vérifier `3.2.6` (ordre constant) **ET** `EU AI Act Art. 50(1)` (mention IA dès le 1er tour).
- **`A11Y26-005` (Produit santé hypersensibilité) :** Un utilisateur `Claiire` en crise arrive sur un fond blanc éblouissant avec confettis et erreur sarcastique. Classer **P0 COGA** et basculer en palette douce, mouvement réduit, son off, copie littérale bienveillante et accès aide immédiat.
