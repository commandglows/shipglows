---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 008-sg-customer
scope: ethical-cro-forms-activation-empty-states-and-microinteractions
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/008-sg-customer/SKILL.md
  - skills/006-sg-design/references/design-reference-index.md
  - skills/references/user-profiling-and-intake-contract.md
  - skills/references/in-app-guidance-contract.md
  - skills/references/interactive-state-transition-contract.md
  - skills/references/async-feedback-visibility-contract.md
  - skills/references/interface-voice-and-care.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/landing-page-copywriting-framework.md
depends_on: []
supersedes: []
evidence:
  - "Blitz ux-design-parcours (2026-12-27) : l’archive locale Jonathan Dane - Landing Page-CROMastery.rar étant chiffrée par mot de passe (83/83 Encrypted = +), zéro contenu interne n’est inventé. Toutes les règles reposent sur des benchmarks et standards publics vérifiés 2024-2026 : Baymard Institute, KlientBoost public (identifié étude de cas auto-déclarée), Reforge, Chameleon 2024-2025, Ghibellini & Meier (2025, DOI 10.1057/s41599-025-05000-w), Nunes & Drèze (2006), Dan Saffer, Nielsen (0,1/1/10 s & 5 utilisateurs), CXL PXL, Kohavi OEC, Evan Miller, W3C WCAG 2.2 / COGA, CNIL Délib. 2020-091/092 et 2026-114 (8 oct. / JO 5 nov. 2026), DSA Art. 25, EDPB 03/2022, UCPD/Omnibus/L. 215-1-1, EU AI Act Art. 50."
next_review: "2027-06-27"
next_step: "Revoir et brancher via 99-integration-manifest.md ; compléter éventuellement si Diane fournit le mot de passe de l’archive Jonathan Dane."
---

# CRO Éthique, Formulaires, Activation « First Value », Empty States & Micro-Interactions

Feuille conditionnelle directe (aucun chaînage vers d’autres feuilles locales selon `skill-instruction-layering.md`).

> **Rappel impératif — Texte commercial visible (verrou 1 mot de Diane) :** Toute modification d’un texte commercial visible par l’utilisateur (landing, page offre, page tarifs, hero, titre/sous-titre commercial, slogan, CTA y compris encart d’offre dans un article, bloc d’objection, FAQ décisionnelle, garantie, email commercial) — **même d’un seul mot** — exige la validation explicite de Diane via prompt intégré T3 Code présentant : (1) la surface cible, (2) le texte exact `Avant`, (3) le texte exact `Après`, (4) la justification en 1 ligne. **Zéro réécriture silencieuse.**
>
> **Garde-fou `claim-register.md` :** Les filtres légaux FR/UE 2026 ci-dessous sont des **garde-fous préventifs internes**, jamais des claims publics « conforme » ou « certifié ».

---

## Activation Gate & Délimitation Zéro-Doublon (`Doctrines marketing`)

- **Charger quand :** conception, audit ou amélioration d’un **formulaire, tunnel multi-étapes, inscription/checkout, onboarding d’activation (« first value »), empty state, micro-interaction/chargement, ou test/priorisation CRO** (`008-sg-customer audit | critique | flow | onboarding | recovery`, `006-sg-design interface | audit ui`).
- **Ne pas charger quand :** stratégie éditoriale pure, choix d’offre/prix ou séquence de persuasion d’une page de vente.
- **Frontière zéro-doublon stricte (ne jamais recopier ces doctrines ici) :**
  - Structure hero 4 questions, FAQ 6 objections, pricing 1–3 tiers TTC & verrou 1 mot → `conversion-pages-and-copy-approval-doctrine.md`.
  - Ordre des sections, ledgers `Section Role / Claim / Proof / Repetition` → `landing-page-copywriting-framework.md`.
  - Hiérarchie des preuves, témoignages éthiques, VoC sans PII → `proof-testimonials-and-voc-doctrine.md`.
  - 3 leviers d’urgence légitime & interdiction santé/addiction → `authentic-urgency-doctrine.md`.
  - 7 composantes d’offre & expérimentation GTM WIP-3 → `offer-and-gtm-growth-doctrine.md`.
  - **Ce playbook possède exclusivement l’ergonomie d’interaction de conversion** (formulaires, activation, empty states, micro-interactions, rigueur UX faible trafic et filtres légaux d’interface).

---

## 1. Formulaires haute utilisabilité & *Breadcrumb Technique* éthique 2026

### 1.1 Benchmarks vérifiés Baymard Institute & règles d’ergonomie
- **Réalité d’abandon :** **70,22 %** d’abandon moyen (50 études Baymard), dont **17 %** pour cause de parcours jugé trop long/complexe. Le plafond de gain modélisé sur les grands e-commerces atteint **35,26 %** en corrigeant les frictions UX *(estimation modélisée e-commerce, non garantie pour tout SaaS)*.
- **Le nombre de champs prime sur le nombre d’étapes :** moyenne observée **11,3 champs** (~20–23 éléments) vs optimum **7–8 champs** en guest checkout (~12–14 éléments). **Supprimer les champs superflus** (nom complet unique, adresse société/ligne 2 repliées en optionnel) vaut bien mieux que découper 18 champs en 6 écrans.
- **Colonne unique verticale :** ~16 % des sites utilisent encore des formulaires multi-colonnes coûteux en erreurs. **1 seule colonne principale** ; ne regrouper sur une ligne que 2–3 champs courts et indivisibles (`CP + Ville`, `Expiration + CVV`).
- **Labels permanents au-dessus du champ :** cible de référence (1 seule fixation oculaire, mobile-safe). **Interdit :** utiliser un `placeholder` comme seul label (disparaît à la saisie, surcharge mémoire, contraste faible). Les *floating labels* restent un pis-aller mobile inférieur.
- **Marquage explicite `(facultatif)` :** seuls **14 %** des sites marquent explicitement les deux catégories. Bannir la légende générique *« tout est obligatoire sauf `*` »* ; écrire **`(facultatif)`** directement sur chaque champ optionnel.
- **Mots de passe & authentification (WCAG 3.3.8 AA) :** **82 %** des sites imposent des règles inutilement complexes. Fournir un bouton **afficher/masquer** (`aria-label`), les attributs HTML `autocomplete` standards (`username`, `email`, `current-password`, `new-password`, `one-time-code`), **ne jamais bloquer le collage (`onPaste`)**, et privilégier **passkeys / OAuth / liens magiques**.
- **Zéro ressaisie (WCAG 3.3.7 A) :** case « Facturation identique », auto-remplissage depuis le profiling (`vf_*` / `QuizHandoffContext`) et **conservation absolue de la saisie** après erreur ou retour navigateur.

### 1.2 Validation inline — « *Reward Early, Punish Late* »
1. **Jamais d’erreur rouge pendant la frappe initiale** (ex. ne pas crier « Email invalide » dès `"j@"` ; exception : jauge de force mot de passe ou disponibilité d’identifiant).
2. **Valider tard (au `blur` ou à la soumission)** avec un **message adaptatif précis** (**98 %** des sites échouent sur ce point : expliquer *ce qui bloque* et *comment corriger*, jamais `"Format invalide"`).
3. **Effacer immédiatement / récompenser tôt :** dès qu’un champ en erreur redevient valide en cours d’édition, retirer l’erreur instantanément (confirmation sobre sur champs complexes).
4. **Au submit en échec :** 1 erreur → scroll + focus direct sur le champ ; plusieurs erreurs → encadré **Résumé d’erreurs** en haut (`role="alert"` / `aria-live`), scroll + focus dessus, et marqueurs inline conservés. **Ne jamais vider le formulaire.**

### 1.3 *Breadcrumb Technique* éthique 2026 (progressivité sans piège)
Issu des publications publiques KlientBoost *(note d’honnêteté : les hausses publiques « 1 % → ~20 % » sont des études de cas d’agence auto-déclarées, **non** un benchmark indépendant ; le volume de leads ≠ rétention)* :
- **Étape 1 (friction minimale) :** 1–3 choix anonymes orientés objectif/problème, **skippables**, avec aperçu en direct aligné sur `user-profiling-and-intake-contract.md`.
- **Étapes intermédiaires :** **uniquement** des questions qui personnalisent réellement la recommandation (RGPD Art. 5(1)(c) minimisation).
- **Étape finale (friction haute) :** email/contact/compte — seulement une fois la valeur concrète démontrée.
- **Interdictions absolues :** zéro *drip pricing* / révélation cachée du prix ou de frais obligatoires à la dernière étape (UCPD/Omnibus/TTC visible d’emblée), zéro case pré-cochée, zéro *Fake Test Offer* / fausse porte sans transparence, zéro texte libre PII dans les URL `vf_*`.

---

## 2. Activation « *First Value* » (`Setup → Aha → Habit`)

### 2.1 Définir à rebours depuis la rétention (Reforge)
1. **Habit Moment (destination) :** usage récurrent durable (ex. *X actions clés/semaine pendant Y semaines*).
2. **Aha Moment (vraie *First Value* / cible TTFV) :** premier geste observable corrélé à la rétention (*« Cet outil résout vraiment mon problème »*).
3. **Setup Moment (prérequis seul) :** configuration minimale pour atteindre le *Aha*. **Piège classique :** confondre fin de setup et activation.
- En cas de décrochage, diagnostiquer les **4 Activation Fits** : *Audience Fit*, *Value Fit*, *Urgency Fit*, *Effort Fit*.

### 2.2 Raccourcir le TTFV avec preuves 2024–2025
- **Zéro page blanche (*Archipelago of Ideas*, Forte) :** pré-charger 1–3 templates ou exemples éditables ; privilégier le passage immédiat **du déclaratif au procédural** (1 micro-action réelle `< 60 s` — Oakley ; *CCC Minimission* — Lachaux). Éviter la sur-explication exhaustive qui éteint la curiosité (Bonawitz et al. 2011).
- **Falaise de longueur des tours (benchmarks Chameleon 2024–2025) :** taux de complétion moyen ~61 % (ne prouve jamais l’activation !) ; **`≤ 3 étapes ≈ 72 %`**, **`4 étapes ≈ 74 %`**, **`7+ étapes` s’effondrent à `16 %`**. Les tours **déclenchés par l’utilisateur** obtiennent **`2×–3×`** plus d’engagement que l’autoplay forcé. Toujours respecter `in-app-guidance-contract.md` (`IG-1`..`IG-4`, sortie `Passer / Esc` évidente).
- **Checklists éthiques — MISE À JOUR 2025 obligatoire :**
  - **Retirer définitivement l’ancien mythe « effet Zeigarnik mémoire »** : la méta-analyse **Ghibellini & Meier (2025)** sur **38 études** (*DOI: 10.1057/s41599-025-05000-w*) conclut à **0 avantage de rappel mnésique** (ratio **0,99**).
  - Ce qui survit est **l’effet Ovsiankina (~67 % de reprise d’une tâche commencée)** et **l’Endowed Progress honnête** (Nunes & Drèze 2006 : **34 % vs 19 %**).
  - **Règle ShipGlows :** ne pré-cocher **que** des étapes **réellement accomplies** (ex. `1/4 Compte créé`) — **jamais** de fausses barres à 80 % ni de pastilles rouges anxiogènes conçues pour ruminer.
- **Friction émotionnelle (Sirois & Pychyl 2013/2023) :** la procrastination est un évitement émotionnel, pas de la paresse. Offrir un micro-départ sans pression (*« Essayer sur 1 exemple — 2 min »*), des *Implementation Intentions* (`Si… alors…`, Gollwitzer 1999) et un feedback constructif non punitif (Hattie *d*=0,73, Palminteri 2016).

---

## 3. Taxonomie normative des 4 *Empty States*

Alignée sur `interface-voice-and-care.md` (ton chaleureux, phrase simple, *sentence case*, zéro cul-de-sac) :

| Type | Déclencheur | Ressenti utilisateur | Ton & visuel | Contrat CTA principal |
| --- | --- | --- | --- | --- |
| **1. Première utilisation** | Nouveau compte / espace vierge | *« Par où commencer ? »* | Accueillant, calme ; 1–3 modèles concrets (*Archipelago of Ideas*) | **1 CTA création / starter clair** (ex. `Créer mon premier projet` ou `Partir d’un modèle`) |
| **2. Vidé par l’utilisateur** | Toutes les tâches/alertes traitées ou archivées | *« Ai-je tout cassé ou fini ? »* | Léger, rassurant (*« Tout est à jour »*), point d’arrêt calme | **Pas de CTA agressif de création** ; lien discret vers Archives/Historique |
| **3. Aucun résultat recherche / filtre** | Requête ou filtre actif → 0 résultat | *« Ai-je fait une faute ? Où est mon travail ? »* | Neutre, requête conservée visible, suggestion d’élargissement | **`Réinitialiser les filtres`** (ou modifier la requête). **INTERDIT** de mettre `Créer` en action principale ! |
| **4. Erreur / hors-ligne / permission** | Coupure réseau, timeout, serveur, accès refusé | *« L’app est-elle cassée ? »* | Calme, cause réelle sans jargon technique, icône neutre/avertissement | **`Réessayer`** (ou action de reprise de permission / mode hors-ligne) |

---

## 4. Micro-interactions & performance ressentie

### 4.1 Anatomie en 4 pièces (Dan Saffer)
Définir explicitement pour toute interaction clé : **(1) Trigger** (manuel ou système), **(2) Rules** (états valides, limites, erreurs), **(3) Feedback** (visuel, texte, haptique discret, ARIA), **(4) Loops & Modes** (durée, répétition, mode hors-ligne/sombre/mouvement réduit).

### 4.2 Matrice de latence perçue (Nielsen `0,1/1/10 s` + fenêtre ShipGlows `150–300 ms`)

| Temps écoulé | Perception humaine | Feedback UI requis | `prefers-reduced-motion` / ARIA |
| --- | --- | --- | --- |
| **0–100 ms** | Instantané | Réponse directe / état pressé ; **aucun loader** | — |
| **100–300 ms** *(grâce `150–300 ms`)* | Léger délai fluide | **Ne pas flasher de spinner** (évite le clignotement sur API rapides) | — |
| **300 ms – 1,0 s** | Délai remarqué | **Spinner localisé** (indéterminé), zéro blocage plein écran | Icône statique ou opacité douce + label |
| **1,0 s – 10 s** | Attente consciente | **Skeleton** fidèle au layout (anti-CLS) ou spinner localisé | **Zéro shimmer balayant** ; bloc fixe + `aria-busy="true"` |
| **> 10 s** | **Limite attentionnelle** | **Barre déterminée** (`%`/étape en français clair) + option annuler/arrière-plan | Progression sans flash ; jalons `role="status"` |

### 4.3 Frontières strictes *Optimistic UI* & parité cross-modale
- **Autorisé (0 ms + rollback sûr) :** actions **réversibles à faible risque** (favori, épingle, toggle UI, brouillon local).
- **STRICTEMENT INTERDIT (exiger attente explicite + vérité serveur) :** **(1) paiements, abonnements, remboursements** ; **(2) actions destructrices irréversibles** (suppression définitive, révocation, clôture de compte) ; **(3) états calculés serveur ou critiques** (auth, permissions/droits, taxes, stock/sièges).
- **Rollback sûr (concurrence) :** annuler les requêtes en vol avant écriture optimiste ; **inverser uniquement la mutation échouée** (ne jamais restaurer un snapshot global écrasant d’autres saisies récentes) ; **expliquer calmement l’échec** sans effacer le texte saisi.
- **Parité cross-modale :** visuel + haptique discret (Apple HIG) + WAI-ARIA (`aria-busy="true"`, `role="status"` poli pour confirmations, `role="alert"` réservé aux erreurs bloquantes) ; `coyote time` / `hitstop` réservés aux moments utiles (`animation-playbook.md`).

---

## 5. Expérimentation & priorisation UX éthique (SaaS indie / faible trafic)

- **Test 5 secondes (protocole & 4 limites) :** afficher l’écran 5 s, masquer, demander **rappel** puis **compréhension**. *Limites impératives :* **(1)** pas un test d’utilisabilité (zéro clic/tâche), **(2)** rappel ≠ compréhension (biais saillance), **(3)** stress artificiel éloigné du scan réel, **(4)** pénalise les vitesses de traitement neurodivergentes.
- **Priorisation PXL binaire (9 critères CXL) + Verrou éthique & OEC (Kohavi) :** noter `1/0` (*au-dessus de la ligne de flottaison, visible < 5 s, ajoute/supprime un élément, page fort trafic, issu de tests utilisateurs, issu de retours qualitatifs, étayé par heatmap/eye-tracking, lié à un décrochage analytics, facilité d’implémentation*).
  - **Hard block :** tout test violant autonomie / RGPD / DSA / santé = **Score 0 / Rejeté**.
  - **Contre-métriques OEC obligatoires :** ne jamais valider un gain de clics qui dégrade **activation (*Aha*), rétention J30, remboursements/churn, tickets support ou confiance**.
- **Garde-fou statistique faible trafic (ban du *peeking*) :** l’A/B testing classique échoue sous **~350–1 000 conversions/variante** (sur 2–4 cycles hebdomadaires complets ; dépend en réalité de baseline, MDE, α = 0,05, puissance = 0,80). Consulter le tableau de bord et stopper tôt (**peeking**) gonfle les faux positifs à **~30 %+** (Evan Miller). Toujours contrôler le *Sample Ratio Mismatch (SRM)*.
- **Pile de preuve recommandée en indie SaaS :**
  1. **Tests qualitatifs itératifs à 5 utilisateurs** (Nielsen : ~85 % des défauts qualitatifs sur cohorte homogène ; *tester 5 → corriger → tester 5 nouveaux* ; **jamais** annoncer un lift statistique à partir de 5 utilisateurs !).
  2. **Observation / session replay UNIQUEMENT sous consentement CNIL 2026-114** (voir §6).
  3. **Cohortes anonymes `Setup → Aha → Habit`** (agrégation `≥ 10` visiteurs, `user-profiling-and-intake-contract.md`).

---

## 6. Tableau des filtres légaux FR/UE 2026 (préventifs internes — jamais claim public)

| Texte / Statut fin 2026 | Pratique UX/CRO interdite | Pattern conforme à concevoir | Portée |
| --- | --- | --- | --- |
| **DSA (UE) 2022/2065 Art. 25** (en vigueur) | Asymétrie visuelle, *nagging*, sortie plus dure que l’entrée | Choix neutres et symétriques, zéro relance après refus | Web & App |
| **EDPB Guidelines 03/2022** (actif) | 6 patterns trompeurs : surcharge, pré-cochage, culpabilisation, obstruction, nav confuse, double négation | Cases optionnelles décochées, texte clair, retrait simple | Web & App |
| **UCPD 2005/29/CE + Code conso L. 121-1/2/4 & L. 132-2** (actif) | Frais cachés (*drip pricing*), faux compte à rebours, fausse rareté, option payante pré-cochée (sanction jusqu’à 5 ans / 750 k€ ou 10 % CA) | Prix TTC complet d’emblée, zéro fausse urgence (`authentic-urgency-doctrine.md`) | B2C Web & App |
| **Directive Omnibus + L. 112-1-1 / L. 111-7-2 / D. 111-17** (actif) | Faux prix barré, avis IA/faux, *review-gating* | Réduction = **prix le plus bas des 30 derniers jours** ; statut vérification + date sur avis | E-com / SaaS / Avis |
| **Résiliation 3 clics — L. 215-1-1 + Décret 2023-417** (actif ; jusqu’à 75 k€ PM) | Parcours caché, téléphone/courrier forcé pour résilier | Bouton permanent **`"Résilier votre contrat"`** (1) → récap/préavis (2) → **`"Notification de la résiliation"`** (3) + accusé durable | Abonnements B2C |
| **CNIL Délib. 2020-091 & 2020-092** (actif) | `Tout accepter` mis en avant vs `Tout refuser` enterré, relance incessante | Parité niveau 1 (`Tout accepter` / `Tout refuser` / `Personnaliser`), réouverture facile, cadence ~6 mois ; mesure d’audience exemptée uniquement si interne/anonyme/non croisée | Web & Mobile |
| **CNIL Délib. n° 2026-114** *(adoptée 8 oct. 2026, JO 5 nov. 2026)* | Charger **session replay / heatmaps** sans consentement ou sous « analytics » générique ; enregistrer champs/MDP/cartes/santé/chatbot | **ZÉRO exemption** (web & mobile) : opt-in préalable, **nommé au niveau 1**, 3 finalités max (bugs, UX, support), **masquage par défaut** PII/saisies/chatbots, arrêt + suppression au retrait | Web & Mobile (critique Santé) |
| **RGPD Art. 5(1)(c) & Art. 9** (actif) | Champs superflus, texte libre PII dans URL `vf_*`, données addiction sans base Art. 9 | Minimisation stricte, consentement explicite séparé santé, zéro texte libre en analytics/URL | Critique Santé/Addiction |
| **EU AI Act Art. 50** *(applicable 2 août 2026 ; grâce marquage échue 2 déc. 2026)* | Chatbot support IA non divulgué, contenu synthétique non marqué | Mention IA explicite dès le 1er échange, marquage machine, notice détection émotionnelle | Web & App avec IA |
| **Watchlist — Digital Fairness Act `COM(2026) 1100 final`** *(proposition 11 nov. 2026, NON encore en vigueur)* | Horizon 2027+ : design addictif (scroll infini, autoplay, pression séries), résiliation > 1 clic, frais cachés | **Design-ahead** : interrupteurs autoplay/scroll/séries, sortie ultra-courte, protection mineurs & addiction | Veille 2027+ |

---

## 7. Exemples Avant → Après, Garde-fou Santé & Pressure Scenarios

### 7.1 Exemples concrets Avant → Après (FR)
| Surface | Avant | Après |
| --- | --- | --- |
| **Champ email (validation)** | Rouge vif `"Email invalide !"` dès la saisie de `"d@"`, efface le champ au submit. | Neutre pendant la frappe ; au `blur` si erreur : `"Ajoutez le nom de domaine après @ (ex. nom@exemple.fr)"` ; disparaît dès correction, saisie préservée. |
| **Formulaire prospect** | 12 champs obligatoires d’emblée sur 2 colonnes sans mention optionnelle. | **Breadcrumb éthique** : étape 1 = 1 choix d’objectif skippable (+ aperçu live) → 1 colonne, 5–7 champs max, `(facultatif)` explicite, prix TTC connu avant contact. |
| **Empty state filtre** | `"Aucun élément. [+ Créer un projet]"` (efface le mot-clé tapé). | `"Aucun résultat pour « factures 2025 ». Vérifiez l’orthographe ou réinitialisez les filtres."` + bouton principal `Réinitialiser les filtres`. |
| **Onboarding produit** | Tour modal auto de 9 bulles obligatoires + fausse barre « 80 % prêt ! ». | Espace pré-rempli éditable + 1 action réelle `< 60 s` ; 3 étapes max déclenchées à la demande, barre `1/4` **réelle**, sortie `Passer` nette. |
| **Action paiement / toggle** | Paiement marqué `"Payé ✓"` en optimiste avant réponse Stripe. | Toggle favori = optimiste 0 ms ; **paiement = attente explicite** (spinner après 200 ms, texte `"Vérification du paiement…"`, résultat serveur confirmé). |
| **Session replay** | Script heatmap injecté dès chargement sans mention bannière. | Script bloqué tant que l’utilisateur n’a pas consenti à la finalité nommée **« Enregistrements de session UX »** au niveau 1, avec masquage PII actif. |

### 7.2 Protection spécifique Santé / Addiction (`Claiire`, `NoCocaine`)
- Jamais de *Breadcrumb* piégeux vers un paywall après un quiz émotionnel.
- Jamais de barre de progression culpabilisante, de *session replay* sur journaux de consommation/crise, ni de fausse urgence sur page d’aide.
- Les outils d’ancrage/urgence passent **avant** toute création de compte ou question de profiling.

### 7.3 Stop Conditions & Pressure Scenarios
- **Stop Conditions :** bloquer tout tunnel cachant le prix final, tout replay sans consentement `CNIL 2026-114`, tout optimisme sur paiement/suppression, toute conclusion statistique sur 5 utilisateurs ou test arrêté par *peeking*, et **toute modification même d’un mot d’un texte commercial sans accord Diane**.
- **`CRO-001` (Fake Test Offer proposé) :** Rejeter comme risque `L. 121-2` / `DSA Art. 25` ; remplacer par un pilote transparent clairement étiqueté.
- **`CRO-002` (Formulaire à 16 champs découpé en 4 étapes) :** Supprimer d’abord les champs non nécessaires (viser 7–8) avant d’organiser la progressivité.
- **`CRO-003` (Tour 10 étapes en autoplay) :** Réduire à ≤ 3 étapes contextuelles (`IG-1`..`IG-4`), déclenchées à la demande, sortie visible + 1 micro-action réelle.
- **`CRO-004` (Optimistic delete / paiement) :** Refuser l’optimisme ; basculer en confirmation/attente serveur explicite avec état `role="status"` / `role="alert"`.
- **`CRO-005` (Test A/B indie à 60 inscrits/mois) :** Interdire le verdict statistique et le *peeking* ; basculer sur 5 tests qualitatifs Nielsen + cohortes `Setup → Aha → Habit`.
- **`CRO-006` (Changement d’un mot sur bouton CTA)** : Geler l’édition et envoyer un prompt intégré T3 Code à Diane (`surface`, `Avant`, `Après`, `motif`).
