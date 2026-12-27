---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 008-sg-customer
scope: cognitive-ergonomics-mental-load-and-humane-ai
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/008-sg-customer/SKILL.md
  - skills/006-sg-design/references/design-reference-index.md
  - skills/references/human-centered-interaction-heuristics.md
  - skills/references/progressive-clarity-and-agency-contract.md
  - skills/references/interface-voice-and-care.md
  - skills/references/in-app-guidance-contract.md
depends_on: []
supersedes: []
evidence:
  - "Blitz ux-design-parcours (2026-12-27) : extraction vérifiée des lots drive-ia-productivite-lot-01..05.md + lecture directe en mémoire de Oakley & Schewe (2020), Forte (2023), 13 SRT Améliorer sa concentration, Moukheiber (2019), Medina (2019/2022), Loonis, Bohler (2022), Goulard, Grandin, Assenheim, Lemerle (2020/2021), Mottard (nettoyé) + EU AI Act Art. 50 (2 août 2026) et CNIL IA."
next_review: "2027-06-27"
next_step: "Revoir et brancher via 99-integration-manifest.md."
---

# Ergonomie Cognitive, Charge Mentale & Interfaces IA Humaines

Feuille conditionnelle directe (aucun chaînage vers d’autres feuilles locales selon `skill-instruction-layering.md`).

> **Rappel impératif — Texte commercial visible (verrou 1 mot de Diane) :** Toute modification d’un texte commercial visible (hero, titre, sous-titre, slogan, CTA y compris encart d’offre, bloc d’objection, FAQ décisionnelle, garantie, texte tarifaire, email commercial) — **même d’un seul mot** — exige la validation explicite de Diane via prompt intégré T3 Code (`surface`, `Avant`, `Après`, `motif`).
>
> **Garde-fou `claim-register.md` :** Les filtres RGPD/CNIL/AI Act/DSA ci-dessous sont des **règles internes préventives** ; interdiction d’afficher un claim public « conforme » ou « certifié ».

---

## Activation Gate & Frontière de propriété

- **Charger quand :** conception, audit ou critique d’un parcours à **forte charge mentale, flux interrompable, notification, prise de décision, éditeur/workspace complexe, fonctionnalité IA/chatbot, ou produit santé/addiction/bien-être** (`008-sg-customer audit | critique | flow | onboarding | recovery`, `006-sg-design interface | audit ui`).
- **Ne pas charger quand :** simple réglage visuel de tokens ou documentation technique interne sans interface humaine.
- **Complémentarité :** enrichit sans les dupliquer `human-centered-interaction-heuristics.md` (niveaux de preuve), `progressive-clarity-and-agency-contract.md` (enjeux croissants), `interface-voice-and-care.md` (chaleur & care) et `in-app-guidance-contract.md` (`IG-1`..`IG-4`).

---

## 1. Architecture anti-surcharge & mémoire de travail

| Mécanisme vérifié (provenance) | Règle produit / UI concrète |
| --- | --- |
| **Plafond 3–4 slots de mémoire de travail** (Cowan 2001/2017 ; Sweller ; Oakley & Schewe Ch. 4) | Limiter à **≤ 4** les choix non regroupés, piliers de navigation, étapes visibles ou actions concurrentes par écran/panneau. Regrouper au-delà en *chunks* nommés. |
| **Déchargement cognitif (*Cognitive Offloading*)** (Oakley Ch. 4 ; Forte Ch. 4) | Ne jamais obliger l’utilisateur à retenir un ID, un filtre, une saisie d’étape 1 ou une consigne complexe en changeant d’écran. Garder le contexte épinglé et sauvegarder les brouillons automatiquement. |
| **Séparation Capture vs Organisation** (mode divergent vs convergent — Oakley Ch. 2 ; Forte Ch. 4 p. 86) | Un écran de capture rapide accepte **1 seul champ** (`< 2 s`, **zéro** tag/dossier/date obligatoire). Le classement, la validation stricte et l’édition se font dans un temps séparé. |
| **IA par actionnabilité (*PARA* ≤ 3 niveaux)** (Forte Ch. 5 ; Barreau & Nardi 1995 ; Tversky) | Structurer la navigation par **« Sur quoi vais-je agir maintenant ? »** : **4 bacs max** (`Projets actifs`, `Domaines continus`, `Références`, `Archives`), ≤ 3 niveaux de profondeur. Privilégier prévisibilité spatiale + recherche avant taxonomie de tags. |
| **Triage en 2 bacs & *Un jour / Peut-être*** (Oakley Ch. 9 p. 136 ; Forte Ch. 8) | Au-delà de 4 éléments à traiter (backlog, audit, tâches), séparer **`Indispensable maintenant`** vs **`Plus tard / Optionnel`**. Offrir **`Plus tard / Archiver`** plutôt que forcer `Supprimer`, afin de neutraliser la paralysie perfectionniste. |
| **Contrôle du langage & *faux leviers*** (Oakley Ch. 4 ; Seligman & Hiroto via Moukheiber Ch. 7) | Bannir le jargon interne (libère immédiatement des slots). **Zéro faux levier** (bouton mort, filtre sans effet, lien de désabonnement circulaire, envoi sans accusé) : la perte perçue de contrôle provoque l’impuissance apprise et l’abandon. |

---

## 2. Protection de l’attention, coût d’interruption & logiciel calme

Les données empiriques réfutent le « multitâche expert » : **97,5 % des humains ne sont pas *supertaskers*** (Medeiros-Ward et al. 2015), le changement de tâche inflige **30–40 % de perte de performance** (Rubinstein et al. 2001), les utilisateurs vérifient un canal ouvert toutes les **~35 s** (Mark et al. 2016) et mettent **~23 min** à retrouver leur profondeur après interruption (Mark et al. 2008).

1. **Éliminer les PAM parasites (Lachaux, *Le cerveau funambule*) :** supprimer toute *Proposition d’Action iMmédiate* non sollicitée (popups promo, badges rouges pulsants, tickers live, widgets chat ouverts d’office) qui déclenche un *Changement Radical d’Intention (CRI)* et l’*OUbli de l’Intention INitiale (OUIIN)*.
2. **Calibrer par le faisceau attentionnel 3D (Lachaux) :** plus la **hauteur** (risque d’erreur : paiement, suppression, santé) est élevée, plus la **largeur** (distractions visuelles autorisées) est étroite et plus la **longueur** (durée continue sans pause ni sauvegarde) reste bornée.
3. **Mode *Zone Blanche* (Crenshaw `conc_04_04`) :** sur les tâches de rédaction, lecture longue ou suivi personnel, offrir un mode focus 1 clic masquant barres latérales et compteurs, respectant « Ne pas déranger » de l’OS.
4. **Notifications en *pull* / digest planifié (Crenshaw `conc_03_01`) :** désactiver par défaut les notifications non critiques ; regrouper en créneaux choisis par l’utilisateur (ex. 10 h / 14 h / 16 h) ; ne conserver l’interruption immédiate que pour les alertes critiques choisies ou calendriers explicites.
5. **Porte fermée / Agenda ouvert (Crenshaw `conc_07_02`) :** dans les interfaces support/collaboration, afficher explicitement les délais/fenêtres de réponse asynchrones plutôt que simuler une disponibilité permanente anxiogène.
6. **Filtre anti-bloat « 1 mois / 1 an » & *Pare-feu mental* (Crenshaw `conc_04_02` & `conc_05_02`) :** ne jamais pousser une nouvelle fonction/option dont le retour sur effort dépasse 1 mois ou dont l’utilité dure moins d’1 an. Offrir un choix tranché **`Oui / Non / Plus tard`** mémorisé (ne pas re-solliciter après un `Non`).
7. **Contrat de reprise (*Pont d’Hemingway* / *Ready-to-Resume*, Leroy & Glomb 2018 ; Forte Ch. 8) :** toute pause, fermeture d’onglet ou sauvegarde automatique mémorise **3 éléments** affichés calmement au retour :
   - **(1) Où vous en étiez** (dernier état vérifié),
   - **(2) La prochaine micro-action concrète** (ex. *« Choisir le libellé de la FAQ »*),
   - **(3) La question ouverte éventuelle** (pour soulager la mémoire de travail).
8. **Point d’arrêt naturel & rituel de clôture (Newport *shutdown* ; Crenshaw *ligne d’arrivée*) :** célébrer sobrement la fin utile d’une session (*« Tout est enregistré — vous pouvez fermer l’app »*) au lieu d’inventer une boucle d’engagement infinie. Prévoir des estimations temporelles réalistes (**marge +50 %**, +100 % si contexte interrompu).

---

## 3. Lisibilité, vitesse de lecture & divulgation progressive

- **Budget de mots calibré sur 100–300 mots/min** (Rayner et al. 2016 ; `< 1 %` dépassent 400 mpm avec compréhension intacte) :
  - Tooltip / microcopy d’aide : **≤ 15–25 mots** (~5–10 s).
  - Dialogue de confirmation / avertissement : **≤ 35–50 mots**.
  - Étape d’onboarding ou coach mark : **≤ 40 mots**.
  - Estimations de temps de lecture affichées : honnêtes à **200–250 mpm** (plus lent si contenu technique).
- **L’essentiel avant le détail (*Gist before details*, Medina Loi 6 : +40 % compréhension structurée) :** ouvrir chaque vue par un titre orienté résultat en 1 ligne + un résumé clair, jamais un mur de données brutes.
- **Résumé progressif en 3 couches (Forte Ch. 6, ratio 10–20 % par couche) :** Couche 1 = synthèse exécutive (3 lignes) → Couche 2 = points clés mis en gras au dépliage → Couche 3 = preuve/journal/source brute dans un tiroir secondaire.
- **Incertitude en *variateur de lumière* (Moukheiber Ch. 5 & 10) :** remplacer les faux scores binaires ou pseudo-précis (`"Confiance : 87,4 %"`) par des **fourchettes, sources, hypothèses et limites explicites** (*« Estimation indicative — dépend de… »*).
- **Copie littérale & anti-ambiguïté sous stress (Grandin ; Medina Loi 4 ; Moukheiber) :** sous cortisol/stress, la mémoire de travail chute et le cerveau bascule en biais négatif d’interprétation. Utiliser des phrases **Sujet–Verbe–Complément**, zéro ironie, zéro métaphore opaque, zéro blague d’erreur (*« Oups, nos lutins… »*).

---

## 4. Interfaces IA à agence humaine préservée (Dehaene 2025–2026 & EU AI Act Art. 50)

### 4.1 Prévenir la « dette cognitive / démission cognitive »
D’après les travaux présentés par Stanislas Dehaene (Collège de France oct. 2025 & CSEN 25 mars 2026), la délégation passive totale à l’IA générative atrophie la compréhension et l’esprit critique. Pour toute fonctionnalité IA produit (hors automatisation purement mécanique demandée) :
- **Hypothèse / intention d’abord :** proposer une micro-saisie guidée (structure type **Rôle → Tâche → Contexte → Contraintes → Format**) avant d’afficher une réponse toute faite quand l’apprentissage ou le jugement de l’utilisateur compte.
- **Sortie transparente en 3 blocs** (pattern `PromptCrafter AI` assaini) : **(1) résultat exploitable**, **(2) raisonnement en 2 phrases**, **(3) limites / vérifications recommandées**.
- **Calibration de confiance & vérification latérale** (Moukheiber ; Wineburg & McGrew 2017) : rendre sources et incertitudes inspectables ; ne jamais afficher une statistique synthétique ou un contrôle factice (`Math.random()`, faux bouton « Mode Pro »).
- **Contrôle humain final :** l’IA suggère en brouillon ; l’utilisateur valide avant envoi, suppression, publication ou modification commerciale.

### 4.2 Filtre légal préventif EU AI Act Art. 50 & CNIL IA (2026)
- **EU AI Act Règlement (UE) 2024/1689, Art. 50** (applicable depuis le **2 août 2026** ; période de grâce marquage hérité échue le **2 décembre 2026** ; non reporté par `Reg. (EU) 2026/1744`) :
  - **Art. 50(1) Chatbots & assistants IA :** divulgation **explicite dès le 1er échange/écran** que l’utilisateur interagit avec une IA. Les chatbots de support client **ne sont PAS exemptés** comme « évidents » ; enterrer la mention dans les CGU ou utiliser le mot vague « assistant » ne suffit pas.
  - **Art. 50(2) Contenus synthétiques :** marquage lisible machine/métadonnées conforme au code de bonnes pratiques UE sur la transparence des contenus IA.
  - **Art. 50(3) Détection émotionnelle / catégorisation biométrique :** information préalable claire (et éviter tout usage intrusif sur les audiences vulnérables).
  - **Art. 50(4) Deepfakes & textes d’intérêt public générés par IA :** mention visible sauf responsabilité éditoriale humaine démontrée.
- **CNIL / RGPD IA & vie privée :** minimiser les données envoyées aux modèles ; **interdiction stricte** d’envoyer sans consentement éclairé explicite des enregistrements vocaux sensibles, journaux de rechute, données médicales ou confidentielles à des API cloud tierces (cf. incident éthique transcription cloud relevé dans Forte Ch. 7) ; privilégier le **local-first** (stockage local/hors-ligne ou modèles locaux) dès que pertinent.

---

## 5. Design comportemental éthique vs dark patterns & protocole santé / addiction

### 5.1 Double critère éthique non négociable
1. **Alignement d’intérêt (Goulard §4.2) :** l’influence légitime aide l’utilisateur à accomplir *son propre objectif* ; la manipulation le pousse contre son autonomie, son budget, son attention ou sa santé.
2. **Transparence & résistibilité (Hansen & Jespersen 2013 via Moukheiber Ch. 9) :** un *nudge* n’est acceptable que si **(a) son intention est transparente**, **(b) le refus/retour arrière ne coûte aucun effort**, **(c) il renforce l’agence**.

| Mécanisme | ✅ Échafaudage cognitif légitime | ❌ Dark pattern / Piège interdit |
| --- | --- | --- |
| **Valeurs par défaut** | Confidentialité maximale, notifications calmes/off, réduction de mouvement respectée, explication 1 ligne + changement en 1 clic | Cases marketing/options payantes pré-cochées, renouvellement auto camouflé, labyrinthe d’opt-out |
| **Boucle d’habitude** (Lally 2010) | Déclencheur choisi par l’utilisateur, action simple, récompense **intrinsèque** (clarté, temps retrouvé). Horizon réaliste : **médiane 66 j (18–254 j)** | Pings aléatoires, promesse « en 21 jours ! », défilement infini, *autoplay* compulsif |
| **Dopamine : *wanting* vs *liking*** (Robinson & Berridge 1993 / Loonis) | Feedback prévisible, proportionné, servant la **satisfaction (*liking*) et la clôture** | Récompenses variables intermittentes (roues, badges mystères, *likes* aléatoires) entretenant le manque (*wanting*) |
| **Engagement & dissonance** (Moukheiber Ch. 6) | Rappel neutre d’un objectif *explicitement choisi* par l’utilisateur (*« Vous aviez choisi des soirées calmes — mettre les alertes en pause ? »*) | *Yes-set* coercitif, *confirmshaming* (*« Non merci, je préfère échouer »*), pénalités financières punitives (`stickK`/`Beeminder`) |
| **Friction Go/No-Go** (Bohler 2022) | **Friction protectrice** avant action irréversible (suppression, paiement) et **zéro friction pour quitter/exporter/résilier** (3 clics `L. 215-1-1`) | 1 clic pour dépenser/consommer, parcours labyrinthe pour annuler ou supprimer (*roach motel*) |
| **Cadrage & preuve** | Prix TTC total dès l’affichage, comparaison neutre incluant « rester sans l’outil », preuves vérifiées/datées | Faux prix barré, leurres tarifaires, urgence factice, jargon pseudo-scientifique (Frankfurt *bullshit*) |

### 5.2 Protocole strict Santé, Santé Mentale & Addiction (`Claiire`, `NoCocaine`, bien-être)

Justification neurobiologique : sous envie intense ou addiction aux stimulants, le circuit de *wanting* est hypersensibilisé et l’inhibition préfrontale peut être altérée (**jusqu’à −38 % de récepteurs dopaminergiques préfrontaux** documentés dans la littérature citée par Loonis) tandis que le cortisol dégrade la mémoire de travail (Medina Loi 4). **7 règles non négociables :**

1. **Zéro *streak-shaming* / zéro remise à zéro punitive :** bannir les compteurs cassés en rouge, mascottes tristes ou *« Vous avez perdu vos 47 jours ! »*. Préférer un **compteur cumulatif bienveillant** (*« 47 jours au total — une rechute n’efface pas votre chemin »*), avec mode pause et **masquage possible des chiffres**.
2. **Zéro récompense variable / machine à sous / feed infini :** l’incertitude du gain crée elle-même le crochet addictif (cas *Marc*, Loonis). Sessions **finies et prévisibles**.
3. **Zéro notification de culpabilité, de peur ou de « guerre » :** proscrire *« Vous nous manquez »*, *« Soyez fort ! »* ou l’idéologie de la volonté héroïque (Loonis démontre l’effet rebond). Rappels **100 % opt-in**, **retrait automatique** s’ils sont ignorés.
4. **Zéro paywall ou upsell en état de crise, envie (*craving*) ou rechute :** les outils d’ancrage, journaux de rechute et numéros/ressources d’urgence restent **libres, immédiats et sans aucun pitch commercial**.
5. ***Hygiène addictive* (Loonis) :** structurer l’outil autour de deux piliers : **(a) retour réflexif neutre** (observer déclencheur → geste → ressenti sans note morale) et **(b) équilibre pragmalogique** (encourager la vie hors écran — **jamais** transformer l’app en addiction de substitution).
6. **Zéro allégation médicale / substitution aux soins :** indiquer clairement ce qui relève de l’accompagnement autonome vs du soin médical/psychologique.
7. **Défauts sensoriels calmes :** palette douce, son coupé par défaut, zéro confettis stimulants, ton littéral bienveillant.

---

## 6. Registre des neuromythes et pseudo-sciences bannis

Ne jamais utiliser ces notions dans un écran, un argumentaire UX, une recommandation produit ou un texte généré par ShipGlows :

- **Cerveau reptilien / triunique** (réfuté par Lemerle 2020/2021 ; Cesario et al. 2020).
- **Cerveau gauche / droit** (réfuté par Nielsen et al. 2013 ; présent à tort chez Goulard & Assenheim).
- **Styles d’apprentissage VAK** (Pashler 2008 ; Newton & Salvi 2020), **10 % du cerveau**, **iceberg 5/95 %**.
- **Habitude en « 21 jours »** → utiliser **Lally 2010 : médiane 66 j (18–254 j)**.
- **« Réservoir de volonté / ego depletion »** (échec réplication Hagger 2016, Vohs 2021, Carter 2015).
- **Effet Zeigarnik mémoire** → réfuté (Ghibellini & Meier 2025 : **0,99**) ; seul **Ovsiankina (~67 % reprise)** tient.
- **Lecture rapide > 400 mpm / PhotoReading**, **PNL comme neuroscience**, **MBTI/effet Barnum**, **ondes Alpha au réveil**, **battements binauraux**, **tDCS maison**.
- **Chiffres corrompus :** Medina « 10 min », « `R = 0,61–0,68` », « `1,3 s` » (vrai : **13 ms**, Potter et al. 2014), « 7 min » (vrai : **~23 min**, Mark et al. 2008).

---

## 7. Exemples concrets Avant → Après (FR)

| Situation | Avant | Après |
| --- | --- | --- |
| **Capture d’idée** | Modale exigeant titre, dossier, 3 tags, priorité et échéance avant `Enregistrer`. | 1 seul champ texte + `Ajouter à la boîte de réception` (`< 2 s`) ; classement optionnel plus tard (`Indispensable` / `Plus tard`). |
| **Retour après interruption** | Arrivée sur dashboard générique à 12 widgets. | Bannière calme **Pont d’Hemingway** : *« Reprendre : Brouillon page tarifs — arrêté à l’étape 2. Prochaine action : valider les FAQ. »* |
| **Réponse chatbot IA** | Bulle `"Léa"` sans mention IA + réponse affirmative péremptoire. | En-tête explicite **« Assistant IA — vos réponses sont vérifiables »** dès le 1er échange (Art. 50) + résultat, 2 lignes de raisonnement et limites. |
| **Rechute app addiction** | Écran rouge `"Série perdue : 0 jour ! Reprenez le contrôle !"` + popup `-30 % annuel`. | Écran doux : *« Une étape difficile n’efface pas vos 47 jours cumulés. Voulez-vous noter le contexte ou accéder aux ressources d’aide ? »* (zéro upsell). |
| **Clôture de session** | `"Continuez ! Plus que 2 h pour garder votre rang !"` + fil infini. | *« Étape terminée. Tout est enregistré : vous pouvez faire une pause ou revenir quand vous le souhaitez. »* |
| **Délai support** | Pastille verte `"En ligne"` fictive poussant à l’attente immédiate. | *« Réponse habituelle du lundi au vendredi (9 h–17 h). Laissez les détails ci-dessous, nous revenons vers vous par email. »* |

---

## 8. Stop Conditions & Pressure Scenarios

### Stop Conditions
- Bloquer toute conception utilisant un neuromythe banni, un faux levier, un chatbot IA non identifié (Art. 50) ou un envoi cloud non consenti de données sensibles/santé.
- Bloquer toute édition silencieuse d’un texte commercial visible sans le prompt `Avant/Après` validé par Diane.

### Pressure Scenarios
- **`COG-001` (Surcharge & interruption) :** Un écran de travail cumule 9 onglets, un widget chat clignotant et une popup promo. Réduire à ≤ 4 pôles d’actionnabilité, couper les PAM et offrir un mode *Zone Blanche* + sauvegarde de reprise (*Ready-to-Resume*).
- **`COG-002` (IA passive créatrice de dette cognitive) :** Un outil d’apprentissage génère immédiatement la réponse finale. Insérer une invite d’hypothèse préalable légère + sortie 3 blocs (résultat, raisonnement court, limite/source) + mention IA explicite Art. 50.
- **`COG-003` (Gamification sur `NoCocaine` / `Claiire`) :** Une équipe propose des récompenses mystères quotidiennes et une remise à zéro rouge en cas de rechute. Rejeter catégoriquement : appliquer les 7 règles *hygiène addictive*.
- **`COG-004` (Requête cloud sur journal intime) :** Une fonction propose d’envoyer des notes vocales santé vers un LLM tiers sans opt-in dédié. Bloquer : exiger consentement explicite séparé RGPD Art. 9 ou traitement local-first.
- **`COG-005` (Citation « scientifiquement prouvé ») :** Un brouillon écrit *« Reprogrammez votre cerveau reptilien en 21 jours »*. Flag `claim mismatch` et réécrire en langage sobre vérifiable (avec accord Diane si surface commerciale).
