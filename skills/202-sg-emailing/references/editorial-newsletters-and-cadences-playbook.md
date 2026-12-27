---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 202-sg-emailing
scope: editorial-newsletters-and-cadences
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/references/email-work-routing.md
  - skills/references/email-sequence-storage.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse opérationnelle 2026-12-27 : Marketing de contenu - Les newsletters (776247-776251), Tugan Bara - Email Underground (01/01, 01/04-06, 01/7), Richard Lindner (Leçons 1-3, fiches promo), Ryan Deiss (EmailSeriesAudit, Follow-Up Machine), Foundr AEM M2/M3 et HubSpot file-7367463."
next_review: "2027-06-27"
next_step: "Appliquer la grille d'audit 9 points lors de la prochaine revue newsletter d'un projet actif."
---

# Architecture des Newsletters Éditoriales et Cadences

Direct conditional leaf; it chains to no skill-local sibling references.

## Scope, Activation Gate et délimitation Lot 3

Charger cette feuille uniquement lors de la conception, la planification éditoriale, la définition des cadences, la gouvernance broadcast/déclenché ou l'audit structurel d'une newsletter récurrente (SaaS, média, e-commerce ou marque sensible).

- **Ne pas charger** pour un email transactionnel isolé, une configuration DNS ou un simple réglage d'API.
- **Délimitation stricte avec `Doctrines marketing` Lot 3 :** les arcs éditoriaux et scripts des séquences de conversion et de cycle de vie (bienvenue, accompagnement d'essai, relance douce, réactivation) relèvent du Lot 3. Ce playbook couvre le **média éditorial récurrent**, le **calendrier 90 jours / 12 mois**, les **cadences multi-modèles**, les **verrous anti-collision** et la **grille d'audit 9 points**.
- **Rappel de validation impérative de Diane :** toute modification d'un texte commercial ou vendeur visible (titre d'offre, encart promotionnel, bouton d'action, phrase de vente, mention de prix), même pour un seul mot, exige un prompt de validation explicite montrant le texte exact avant et après édition.

---

## 1. Philosophie Média en Propre et Règle des 3C

### Modèle POEM et indépendance vis-à-vis des plateformes

- Articuler chaque projet autour des trois trafics : **non maîtrisé** (SEO, presse, bouche-à-oreille), **contrôlé payant** (publicités, qui s'arrêtent dès que le budget coupe) et **propriétaire** (site et base email opt-in exportable).
- Les réseaux sociaux sont un terrain loué où la portée change sans préavis et où les concurrents reciblent l'audience. Boucle vertueuse : **réseaux/SEO → page dédiée → base email opt-in** (et la newsletter alimente en retour les sujets sociaux qui fonctionnent).
- **La relation prime sur la taille de liste :** une base modeste d'abonnés engagés qui cliquent et répondent bat une base massive passive. L'email amortit à coût marginal quasi nul les multiples points de contact nécessaires avant un achat ou une adoption durable.

### La Règle des 3C (socle relationnel)

| Pilier | Traduction concrète dans une newsletter | Risque évité |
| --- | --- | --- |
| **Contact régulier** | Rituel prévisible (jour et créneau stables). Ne jamais dépasser le **seuil d'oubli de 4 jours** après une inscription sans premier rendez-vous clair. | Ouvertures en chute libre et plaintes « Je ne me souviens pas de m'être inscrit ». |
| **Copain (lien humain)** | Voix incarnée et honnête (prénom + marque), anecdotes courtes et pertinentes, repères visuels cohérents, concepts propres au métier. | Ton froid d'automate administratif (ou familiarité déplacée en santé/addiction). |
| **Confiance** | Ratio valeur/offre élevé, précision des faits, aucune promesse miracle, **zéro arnaque ni gimmick**, intérêt du lecteur placé avant le chiffre d'affaires court terme. | Désabonnements massifs et méfiance durable envers la marque. |

---

## 2. Architecture d'une newsletter éditoriale durable

### Identité de publication

- Donner à la newsletter récurrente un **nom court et distinctif** reflétant les valeurs de la marque (ex. un mot clair plutôt que *« La lettre d'information mensuelle de [Société] »*, tronqué sur mobile).
- Définir dès l'inscription : le thème exact, le bénéfice concret, la fréquence réelle et un lien visible vers la gestion des préférences.

### Quatre formats / rubriques modulaires

Composer chaque édition à partir de blocs réutilisables (1 seule intention principale par numéro) :

1. **Digest scannable (structure TTSO — *Time to Sign Off*) :** hiérarchie nette, titres courts, 3 à 5 points essentiels résumés en 2 lignes chacun, lien descriptif vers la source ou le guide complet. Adapté aux médias et veilles SaaS.
2. **Essai / méthode pratique (*Cookie System*) :** une idée exploitable immédiatement sans achat (*« laisser un biscuit dans la main du lecteur »*), un exemple réel, un mini-plan d'action.
3. **Preuve / étude de cas vécue :** situation de départ, choix concret, résultat vérifié (sans embellissement ni donnée inventée), adossé à `proof-testimonials-and-voc-doctrine.md`.
4. **Mot fondateur / coulisses produit :** retour transparent sur une décision, un lancement, une limite assumée (*aveu honnête*) ou une nouveauté utile.

### Colonne vertébrale evergreen : « Séquence du Mercredi » et calendrier annuel

- **Filet de sécurité evergreen (6 à 12 mois) :** pré-rédiger une série de numéros intemporels à haute valeur pratique (ex. 1 conseil + 1 ressource contextuelle), déclenchable automatiquement les semaines où l'équipe est mobilisée. Empêche tout silence prolongé qui dégrade à la fois la mémoire lecteur et la réputation expéditeur.
- **Calendrier annuel itératif (12 mois) :** poser en début d'année les temps forts saisonniers, temps forts produit et piliers éducatifs récurrents. Chaque trimestre, améliorer ou remplacer les numéros les moins lus/cliqués au lieu de tout réécrire à partir de zéro.
- **Boîte d'inspiration hors niche :** suivre quelques newsletters d'excellence *en dehors* de son propre secteur pour renouveler les formats et éviter le mimétisme concurrentiel.

### Pont éditorial vers l'offre (sans hard-sell)

- **Structure *Excite → Educate → Edify* :** ouvrir sur un problème vécu, apporter une clé concrète, relier naturellement l'offre comme prolongement logique (jamais en rupture brutale).
- **Mention marque naturelle :** nommer le produit là où il résout réellement l'étape décrite (ex. modèle P.S. discret *« Si vous voulez appliquer cette méthode sans tout suivre à la main, [Produit] intègre [fonction précise] »*).
- **Transparence commerciale obligatoire (FR/UE) :** tout contenu sponsorisé, affiliation rémunérée ou mise en avant contre avantage en nature porte la mention explicite **« Publicité »** ou **« Collaboration commerciale »** (Loi n° 2023-451) et s'appuie sur un contrat écrit dès **1 000 € HT cumulés/an** par annonceur (Décret n° 2025-1137).

---

## 3. Gouvernance éditoriale et calendrier roulant 90 jours

### Séparation stricte Broadcast vs Déclenché

- **Broadcasts (envois planifiés à un segment engagé uniquement) :** limiter à **2 familles** : (1) Newsletters éditoriales, (2) Annonces / Promotions légitimes.
- **Déclenchés (automatisés sur événement réel) :** tout le reste (confirmation DOI, bienvenue/ressource promise, transactionnel, onboarding produit, relance panier consenti, anniversaire optionnel, réactivation/sunset).
- **Principe de sobriété :** *ce n'est pas parce qu'un événement peut déclencher un email qu'il doit le faire.*

### Les 4 types d'envois à alterner (calendrier 90 jours)

1. **Activation / Valeur :** ressource gratuite, checklist, guide, micro-action sans vente.
2. **Segmentation :** édition ou question 1 clic (*hand-raiser*) permettant à l'abonné de déclarer son intérêt (zero-party data).
3. **Monétisation :** présentation d'une offre, d'un essai, d'un lancement ou d'une mise à niveau (avec urgence uniquement authentique selon `authentic-urgency-doctrine.md`).
4. **Wildcard :** format spécial, coulisse, retour d'expérience, partenariat éditorial transparent ou événement live.

### Règles d'espacement anti-fatigue (par audience)

| Paramètre | Espacement minimal recommandé | Objectif |
| --- | --- | --- |
| **Même offre commerciale** | **60 à 90 jours** | Éviter la lassitude et l'attente systématique de remise. |
| **Même angle de campagne** | **90 jours** | Préserver la fraîcheur éditoriale. |
| **Même type de promotion** | **15 à 30 jours** | Interdire l'empilement de séquences vendeuses dos à dos. |
| **Séries empilées (non-acheteurs)** | **3 à 7 jours de pause** | Laisser respirer l'abonné entre deux arcs automatiques. |
| **Option « Mettre en pause ce lancement »** | **Lien 1 clic sur campagnes > 3 emails** | Permettre d'ignorer une promo sans se désinscrire de la newsletter ni cliquer « Spam ». |

### Fiches de préparation (obligatoires avant rédaction)

- **Fiche d'actif promotionnel (*Promotional Asset Sheet*) :** nom de l'offre, prix TTC vérifié, canal d'achat, déjà vendu par email (oui/non + bilan réel), dernière date d'envoi, nombre d'emails précédents, disponibilité actuelle et *« pourquoi maintenant »* vérifiable.
- **Plan mensuel avec *Promo Backup* :** objectif principal, segments cibles, date de départ, nombre d'emails, et **une édition/offre de secours pré-validée** en cas de report produit ou de faible réponse initiale.
- **Règle Omnibus (FR/UE, `art. L.112-1-1`) :** toute annonce de réduction de prix mentionne comme référence le **prix le plus bas pratiqué au cours des 30 derniers jours**.

---

## 4. Matrice de cadences 2026 et verrou anti-collision

### Verrou opérationnel global : `Is being nurtured`

1. À l'entrée dans toute séquence active (onboarding, lancement, accompagnement d'essai, réactivation), poser l'état `Is being nurtured = true` sur le contact.
2. Exclure systématiquement `Is being nurtured = true` des broadcasts marketing généraux (les emails transactionnels restent autorisés).
3. Remettre à `false` à la sortie ou dès la conversion, avec désinscription automatique immédiate de tout flux commercial concurrent.
4. **Plafond global par défaut :** max **1 email marketing / 24 h** (sauf événement live explicitement réservé par l'abonné, ex. rappel d'un webinaire auquel il s'est inscrit).

### Cadences recommandées par modèle produit

| Modèle | Newsletter éditoriale | Séquences déclenchées | Campagnes commerciales | Plafond / Règle critique |
| --- | --- | --- | --- | --- |
| **SaaS B2B** | 1× / 2 sem. ou hebdo (mardi–jeudi, heures ouvrées locales) | Immédiat à l'inscription + onboarding progressif | Max 1 lancement/mois ou trimestriel (arc 3–5 emails étalés sur 7–10 j) | Jours ouvrés uniquement pour relances B2B ; jamais de double envoi marketing le même jour. |
| **SaaS B2C** | 1× / sem. (jour fixe, format 2 min mobile) | Immédiat + jalons d'activation réelle produit | Calmes, espacées 60–90 j par offre | Désinscrire de l'arc promo dès passage en payant. |
| **Média / Publication** | 1× à 3× / sem. (ou quotidien *uniquement* si promis explicitement à l'inscription) | Welcome D0 + digest « meilleurs numéros » | Encart sponsorisé transparent ou édition dédiée occasionnelle | Ratio valeur ≥ 80 % ; séparation stricte publicité / rédaction. |
| **E-commerce** | 1× / sem. (conseils d'usage, nouveautés, coulisses) | Bienvenue post-achat utile (J0, livraison, J+7/14) ; panier consenti 1–2 rappels sobres | Temps forts calendaires réels + drops ; max 3 emails sur fenêtre 72 h | Pas de remise dès J+1 post-achat ; jamais de *6 emails panier* ni de *4 countdowns en 48 h*. |
| **Santé / Addiction (Claiire, NoCocaine)** | 1× / 2 sem. ou hebdo **très sobre** (lecture 2 min, sans pression) | Confirmation immédiate + repères d'usage calmes sur rythme choisi | **Zéro pression promo, zéro compte à rebours, zéro FOMO** | Droit de pause simple ; ton empathique et factuel ; jamais d'incitation coupable en cas d'inactivité ; rappel clair que l'outil ne remplace pas un suivi médical. |

*Note d'architecture durée :* la longueur d'une séquence déclenchée est proportionnelle à l'engagement demandé (*plus l'effort ou le prix est élevé, plus la séquence apporte de repères et de preuves*), en démarrant plus dense au pic d'intérêt initial puis en **espaçant progressivement** les envois vers la fin.

---

## 5. Grille d'audit 9 points (sur 36)

Noter chaque critère de **1 (Insuffisant)** à **4 (Exemplaire)**. Tout score `< 2` sur le critère #9 bloque le lancement.

| # | Critère | 4 — Exemplaire | 1 — Insuffisant | Repère 2026 |
| --- | --- | --- | --- | --- |
| 1 | **Objet & préheader** | Clairs, spécifiques, complémentaires, mobiles (5–10 mots), sans fuite technique. | Vagues, trompeurs, coupés ou *« Voir dans le navigateur »*. | Zéro clickbait ; testés aux clics/réponses, jamais aux ouvertures. |
| 2 | **Ton & posture** | Incarné, cohérent avec la marque, sobre et respectueux. | Robotique, arrogant, pressant ou culpabilisant. | Filtre empathie obligatoire en santé/addiction. |
| 3 | **Fil éditorial** | Continuité claire entre numéros, renvoi logique au contexte d'inscription. | Décousu, impression de mails isolés écrits au hasard. | Respect de la promesse initiale du formulaire. |
| 4 | **Lien & rôle de guide** | La marque sert de guide ; le lecteur et son problème sont au centre. | Auto-centré (*« on a sorti… »*), pourquoi être inscrit flou. | `Start with Why` + aveu d'une limite réelle si utile. |
| 5 | **Engagement actif** | Valeur concrète, récit court vérifié, invite sincère au clic/réponse/sondage. | Ennuyeux ou irritant ; aucune raison d'interagir. | Signaux post-MPP (clic, réponse, zero-party). |
| 6 | **Persuasion éthique** | Répond aux vrais freins sans hype ; offre reliée naturellement au sujet. | Aucune orientation utile OU pression de vendeur agressif. | Aucune urgence inventée ni remise réflexe. |
| 7 | **Rythme & durée** | Régulier, proportionné, verrou anti-collision actif, espacement 60–90 j respecté. | Sporadique puis rafale d'envois, collisions avec d'autres flux. | `Is being nurtured` + cap 1/24 h + option pause lancement. |
| 8 | **Appel à l'action** | **1 seul objectif principal**, clair, accessible (bouton HTML/CSS), répété proprement (2–3 endroits si long). | Absent, vague (*« Cliquez ici »*) ou 4 offres concurrentes. | Jamais de bouton image ni lien `bit.ly`. |
| 9 | **Conformité & délivrabilité** | Consentement prouvé, désinscription 1 clic RFC 8058, identité légale, mentions `Publicité`/Omnibus, accès mobile & mode sombre. | Opt-in flou, désinscription pénible, pixels cachés, liens cassés. | **Critère éliminatoire (`< 2` = STOP).** |

---

## 6. Exemples Avant / Après

### Exemple A — Newsletter SaaS B2B (transition vers une offre)

- **Avant (auto-centré, rythme erratique, sur-promo) :** envoi après 6 semaines de silence : *« GROSSE NOUVELLE ! Notre nouvelle version est là, -30 % jusqu'à dimanche, cliquez ici pour acheter ! »* (aucune valeur préalable, aucune raison de faire confiance, pic de plaintes spam).
- **Après (rituel régulier, valeur → pont naturel) :** chaque mardi, format 2 min : *1 obstacle concret + méthode en 3 étapes + exemple client vérifié* + P.S. discret *« Pour automatiser cette étape, découvrez [Nom du module] (essai sans carte). Si ce sujet ne vous concerne pas ce trimestre, mettez cette série en pause en un clic. »*

### Exemple B — Variante marque sensible santé / addiction (Claiire, NoCocaine)

- **Avant (inacceptable) :** arc lancement 6 jours avec relances quotidiennes *« Il ne vous reste que 24 h pour reprendre le contrôle — ne ratez pas votre chance »*.
- **Après (conforme et respectueux) :** newsletter bimensuelle calme : *1 repère pratique validé + 1 ressource gratuite + rappel sobre des limites non médicales* + lien discret vers le suivi si la personne se sent prête, sans délai artificiel ni culpabilisation, et option immédiate d'espacer à 1×/mois ou de se désinscrire.

---

## 7. Checklist opérationnelle avant publication d'une édition ou d'un calendrier

- [ ] Nom court de newsletter, expéditeur stable et promesse alignés sur le formulaire d'inscription.
- [ ] Type d'envoi classé (Activation / Segmentation / Monétisation / Wildcard) et espacement 60–90 j / 90 j / 15–30 j vérifié.
- [ ] Filet evergreen (*Séquence du Mercredi*) prêt pour garantir la continuité en cas d'imprévu.
- [ ] Verrou `Is being nurtured` actif (pas de collision avec onboarding ou séquence de conversion) et plafond 1 marketing / 24 h respecté.
- [ ] Lien 1 clic « Mettre en pause ce lancement » prévu pour toute campagne commerciale de plus de 3 emails.
- [ ] `Publicité` / `Collaboration commerciale` et référence prix Omnibus 30 jours vérifiées si applicable.
- [ ] Zéro pression promo, zéro urgence factice, zéro FOMO sur les marques santé/addiction.
- [ ] Score ≥ 27/36 à la grille 9 points (et ≥ 3/4 obligatoire sur le critère #9).
- [ ] **Validation explicite de Diane obtenue par prompt avant/après** pour toute modification d'un texte commercial visible (même 1 mot).
- [ ] Séquence durable enregistrée sous `shipglows_data/workflow/email/` (pas dans le cache privé).

## Validation

À lancer hors `#nolocal` après intégration dans `skills/202-sg-emailing/references/` :

```bash
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/editorial-newsletters-and-cadences-playbook.md
```
