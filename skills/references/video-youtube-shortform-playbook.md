---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 007-sg-content
scope: video-youtube-shortform-hooks-packaging-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/007-sg-content/SKILL.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/200-sg-redact/SKILL.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/201-sg-enrich/SKILL.md
  - skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md
  - skills/references/content-quality-rubric.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/creative-asset-provenance-contract.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse des formations Drive lues en lecture seule (Matt D'Avella Master YouTube, Graham Stephan Creator Academy, Andy Hafell Tube Takeoff 2.0, Jumpcut Academy, YouTube Ranking Master Class) et vérifications plateformes/droit FR/UE 2026."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/video-youtube-shortform-playbook.md selon 99-integration-manifest.md"
---

# Playbook Vidéo YouTube & Short-Form — Hooks, Rétention, Packaging & Scripting Anti-Slop

Direct conditional leaf; it chains to no skill-local sibling references.

## Activation Gate & Gouvernance Obligatoire

Charger ce playbook uniquement lors de la stratégie, l'idéation, le packaging (titres/miniatures), le scripting, la révision ou l'audit d'une **vidéo YouTube longue**, d'un **format court** (**Shorts / Reels / TikTok**) ou d'un **webinaire éducatif**. Ne pas le charger pour un article purement écrit sans volet vidéo, ni pour la documentation technique.

- **Validation commerciale impérative de Diane :** toute modification d'un texte commercial visible (titre ou accroche d'une vidéo de vente, description commerciale publiée, appel à l'action commercial ou lien affilié visible) exige la validation explicite de Diane par prompt intégré avant édition.
- **Protection stricte des marques santé, santé mentale et addiction (ex. Claiire, NoCocaine, tout contenu YMYL vulnérable) :** interdiction absolue de toute dramatisation anxiogène pour retenir l'attention, de faux experts ou voix robotiques sur des sujets médicaux/psychologiques, de promesses cliniques (*« guérir », « éradiquer l'anxiété », « stopper définitivement »*) et de pression commerciale en contexte de vulnérabilité. Privilégier un ton calme, factuel, sourcé et l'orientation vers une aide réelle en priorité sur les sujets de crise.
- **Frontières partagées :** la qualification d'opportunités vidéo par Google Search Console reste gérée par la passe d'audit éditorial ; l'urgence commerciale suit `skills/references/authentic-urgency-doctrine.md` ; les preuves/témoignages suivent `skills/references/proof-testimonials-and-voc-doctrine.md` ; les droits médias suivent `skills/references/creative-asset-provenance-contract.md`.

---

## 1. Positionnement & Stratégie de Chaîne Durable

### 1.1 Architecture en 5 phases (anti-dispersion)

1. **Piliers ciblés :** définir 1 à 2 grandes catégories, puis **3 à 5 piliers de contenu** visant un espace peu ou mal couvert (*white space*).
2. **Niche à 3 niveaux (`Spécialiste > Généraliste`) :** passer de `Thème large → Sous-niche → Problème précis`. YouTube compare le taux de clic (CTR) et le temps de visionnage aux concurrents directs de la niche ; une chaîne fourre-tout dilue ses abonnés et plombe ses premières impressions.
3. **Persona incarné unique :** écrire pour une personne réelle précise (ou soi-même 3 à 5 ans plus tôt : blocages vécus, désirs concrets, vocabulaire quotidien).
4. **Nom & promesse durables :** choisir un nom *approchable, appropriable et évolutif* (ne pas s'enfermer dans un micro-outil périssable). En France/UE, vérifier la disponibilité sur **Data INPI** et **EUIPO** avant de figer la marque.
5. **Énoncé de positionnement en 3 blocs (2 à 3 phrases max par bloc) :**
   - *Pour qui ?* (situation exacte du spectateur)
   - *Qu'apportez-vous ?* (résultat concret, format maîtrisé : démonstration, étude de cas, test honnête, tutoriel)
   - *En quoi est-ce différent ?* (regard, méthode ou preuve introuvable dans le bruit ambiant)

### 1.2 Triangle « Choose Two Strengths », règle 80/20 & durabilité

- **Règle du 2 sur 3** (*Matt D'Avella*) : une chaîne durable excelle sur **au moins 2 des 3 axes** : **Personnalité**, **Valeur du contenu**, **Qualité de réalisation**. Une faiblesse sur l'un peut être compensée par deux points forts assumés.
- **Règle 80/20** : consacrer **80 %** du temps à la qualité de la pièce (idée, packaging, script, tournage, montage) et **20 %** (~1 jour/semaine) à la distribution ciblée et aux réponses commentaires.
- **Cadence anti-burnout** : démarrer à 1 vidéo toutes les 2 semaines ou 1 par semaine (jusqu'à 2 par semaine espacées de 3 à 4 jours uniquement si l'équipe absorbe la charge sans sacrifier la qualité). Consulter ses propres statistiques pour éviter le jour le plus creux de sa chaîne, sans courir après une « heure magique ».
- **Bilan trimestriel (*Quarterly Check-In*)** : trois questions tous les 90 jours — *Croissance stagnante ? Engagement en baisse ? Ennui créatif ?* Si oui à l'une, lancer une expérimentation cadrée (1 seule variable modifiée à la fois).
- **Repères Programme Partenaire YouTube (YPP) 2026–2027 (à revérifier via Fresh Docs Gate avant publication d'un chiffre)** :
  - Niveau 1 (membres / Shopping) : **500 abonnés** + 3 vidéos/90 j + **3 000 h (365 j)** ou **3 M vues engagées Shorts (90 j)**.
  - Niveau 2 (revenus pub) : **1 000 abonnés** + **4 000 h** ou **10 M vues engagées Shorts** jusqu'au **31 janvier 2027** ; **doublement annoncé au 1er février 2027** pour les nouvelles demandes (**8 000 h / 365 j** ou **20 M vues Shorts / 90 j** ; pool Shorts à 10 M/90 j). Partage : **55 %** formats longs, **45 %** quote-part pool Shorts.
  - **Règle financière :** considérer la pub YouTube comme un bonus (la partie émergée) ; la durabilité repose sur le pont vers un actif propriétaire (site, newsletter, offre vérifiée ou affiliation transparente).

---

## 2. Idéation, Filtre Go/No-Go & Packaging AVANT Production

### 2.1 Trouver des idées à demande prouvée + angle singulier

- **Méthode *Outlier / Velocity* (`Next 30`)** : suivre 1 chaîne aspirationnelle et 5 chaînes voisines. Repérer les sujets générant de fortes **vues par heure actuelles (VPH)** plutôt que de vieilles vidéos à 2 M de vues éteintes. Modéliser la *question* validée avec un angle et des preuves propres — jamais copier le titre, le plan ou la voix.
- **3 lentilles d'idéation** (*Matt D'Avella*) pour renouveler tout pilier :
  - **L'Expert** : décryptage, démonstration, comparaison sourcée.
  - **L'Expérimentateur** : test vécu sur X jours ou X projets avec données réelles.
  - **L'Observateur** : constat contre-intuitif, erreur fréquente du secteur, analyse critique.

### 2.2 Filtre Go/No-Go en 7 questions (bloquant avant tournage)

1. Cette vidéo aide-t-elle concrètement le spectateur à comprendre, décider ou agir ?
2. Peut-on la rendre intéressante à regarder (preuve visible, tension, exemple vivant) ?
3. L'équipe / la personne incarnant la vidéo a-t-elle une conviction réelle sur le sujet ?
4. L'angle est-il inédit ou réellement approprié (zéro résumé générique) ?
5. Le concept tient-il en **≤ 70 caractères** (test de clarté titre) ?
6. Est-elle faisable dans le cycle de publication visé (ex. 1 semaine) ?
7. Le coût, le matériel et le temps de preuve sont-ils réalistes ?

### 2.3 Packaging : Titres + Miniatures + Cohérence de promesse

**Règle absolue : concevoir le titre et le concept de miniature AVANT d'écrire le script complet ou de tourner.**

- **Atelier de 10 titres alternatifs** avant de choisir : conserver **1 titre principal + 4 variantes** en tête du script.
- **Critères d'un titre solide (sans clickbait menteur)** :
  - **≤ 70 caractères** (évite la coupure sur mobile et colonne latérale).
  - **Point de vue clair** (bénéfice, écart de curiosité, défi daté ou erreur précise).
  - **Test de clarté « niveau CM2 »** (*5th-Grade Test*) : un enfant de 10–11 ans comprend-il immédiatement le sujet et l'enjeu ? Réduire le jargon qui étrangle le bassin d'impressions.
  - **Tentant, jamais mensonger (*Payoff Integrity*)** : la vidéo doit tenir 100 % de la promesse, voire la dépasser.
- **Règles de miniature performante** :
  - **Shooting photo dédié** (liste de plans + accessoires prévue en pré-production) ; bannir les arrêts sur image flous.
  - **Complémentarité titre + miniature** : la miniature raconte une micro-histoire visuelle lisible en < 1 seconde qui *complète* le titre au lieu de répéter les mêmes mots.
  - **Test obligatoire en taille réduite** (mobile/colonne) : évaluer le *couple* titre + miniature ensemble, puis exploiter **YouTube Studio Test & Compare** (jusqu'à 3 miniatures jugées sur la part de temps de visionnage).
- **Preuve empirique du piège « CTR sans rétention »** (données Studio issues du corpus analysé) :
  - Promesse exagérée (*« 233 $/jour gratuits sans compétence »*) → **8,6 % CTR** mais **3:21 AVD** → plafonne à **3,7 K vues**.
  - Promesse calibrée et tenue → **5,3 % CTR** mais **4:12 AVD** → **10,4 K vues** sur un bassin élargi.
  - **Règle d'audit :** ne jamais juger ni optimiser le CTR isolément ; seul le produit **`CTR × Temps moyen regardé (AVD/APV)`** valide un packaging.

---

## 3. Hooks & Rétention (0–3 s, 0–60 s, Milieu, Fin)

### 3.1 Ouverture Short-Form (Shorts / Reels / TikTok — 0 à 3 secondes)

- **Loi de décrochage initial :** jusqu'à **20 %** des spectateurs quittent dans les **9 premières secondes** en format long, et dans les **1 à 3 premières secondes** en format court.
- **Zéro *throat-clearing* :** bannir *« Salut à tous, bienvenue… aujourd'hui je vais vous parler de… »*.
- **3 ouvertures courtes validées** :
  1. **Cold open par le moment fort** (plan résultat, erreur flagrante ou chiffre surprenant dès la seconde 0).
  2. **Tension concrète / boucle ouverte honnête** (problème reconnu immédiatement par la cible).
  3. **Rupture d'attente vérifiable** (idée reçue retournée puis démontrée).
- **Autonomie audience froide :** ne jamais supposer que le spectateur connaît déjà la chaîne, le produit ou une blague interne.
- **Lisibilité sans le son obligatoire :** sous-titres propres, mots-clés courts à l'écran et preuve visuelle dès la frame 1.

### 3.2 Ouverture YouTube Long-Form (0 à 60 secondes)

- **3 clés d'un bon Opener** : **Originalité, Brièveté, Hook** — *ne jamais enterrer l'enjeu principal* (*Don't bury the lead*).
- **Formule de la 1re minute en 4 temps** :
  1. **Problème miroir** (confirme instantanément la promesse du titre et de la miniature).
  2. **Pourquoi écouter** (légitimité factuelle ou enjeu concret en 1 phrase, zéro auto-flatterie).
  3. **Comment on le résout** (feuille de route / *open loop* structurant).
  4. **Objectif final (*End Goal*)** (ce que le spectateur maîtrisera ou pourra décider à la fin).
- **Case obligatoire dans chaque plan de vidéo :** *« Pourquoi un inconnu devrait-il s'en soucier maintenant ? »*

### 3.3 Milieu & Fin de vidéo

- **Boucle narrative universelle en 3 temps** : **Setup** (situation reconnue en 1–2 phrases) → **Escalade** (enjeux/contraste/obstacle progressifs) → **Payoff / Résolution** (preuve concrète ou twist net, puis couper sans sur-expliquer).
- **Révélation par couches (*Peel back the onion*)** : chaque segment approfondit ou nuance le précédent au lieu d'aligner une liste plate.
- **8 déclencheurs émotionnels non manipulatoires (anti-« bof / meh »)** : viser au moins 1 trait — (1) vraie histoire, (2) bousculer une idée reçue, (3) inspirer une action concrète, (4) humour/sourire, (5) twist honnête, (6) récit d'obstacle surmonté, (7) angle neuf sur un sujet banal, (8) actualité pertinente.
- **Stratégie *Infotainment* & *Remix inter-secteurs*** : habiller l'expertise avec une couche narrative/humaine ; importer une mécanique narrative qui fonctionne *hors* de sa niche pour éviter l'effet clone.
- **2 règles de montage de rétention** :
  1. **Edit for Impact (zéro temps mort)** : couper hésitations, « euh » et silences creux.
  2. **Edit to Enhance (ruptures fonctionnelles)** : alterner `[A Roll]`, `[B Roll]`, captures annotées, *snap zooms* mesurés, changements de mise en page visuels et **son irréprochable** (la qualité audio prime sur la caméra). Jamais d'effets 3D gratuits pour masquer un propos faible.
- **Fin de vidéo & boucle de session** :
  - Orienter vers une **playlist thématique** précise (prochaine étape logique) pour prolonger la session.
  - **1 seul appel à l'action (CTA) principal** par vidéo, formulé face caméra (pas un barrage *like + abo + cloche + commentaire + lien*).
  - **Transition *Priming then Pitching*** : ancrer la valeur et les preuves avant toute proposition ; pour une capture hors YouTube, proposer un *quick-win* utile (checklist, grille courte), puis dans la boucle email viser un ratio minimum **2 contenus de valeur pour 1 offre**.

---

## 4. Scripting Anti-Slop & Workflow de Production

### 4.1 *Beat-Sheet* & balisage visuel (`Show, don't tell`)

- **Méthode hybride anti-robot :** éviter l'improvisation totale (digressions) comme la lecture rigide d'un téléprompteur (voix lisse/IA). Écrire une **trame de beats** (Hook → 2–4 points avec preuves/exemples concrets → Payoff → CTA unique), intérioriser les transitions, puis formuler à l'oral vivant.
- **Calibrage durée :** compter **~150 mots/minute** (~300 mots = 2 min ; ~1 500 mots = 10 min).
- **Balisage obligatoire dès le script** :
  - `[A Roll]` : face caméra (empathie, synthèse, conclusion).
  - `[B Roll]` : voix off couverte de plans réels, captures écran, démonstration manipulée (*plans ≥ 10 s* au tournage).
  - `[Proof]` : graphique maison, test chiffré, source primaire affichée.
  - *Règle anti-« talking head » creux :* si une idée peut être *montrée*, la basculer en `[B Roll]`/`[Proof]`.
- **6 règles de storytelling** (*Matt D'Avella*) : *Don't bury the lead* · *Peel back the onion* · *Show instead of tell* · *Own your weird* · *Control the pace* · *Kill your darlings*.
- **Audit actif du ton en 3 mots (antidote au slop)** : fixer 3 adjectifs de voix de marque et poser avant validation 3 questions — (1) *Se prend-on trop au sérieux ?* (2) *Dit-on franchement ce qui s'est passé, limites incluses ?* (3) *Parle-t-on **AVEC** le lecteur/spectateur (égal à égal) plutôt qu'**À** lui (donneur de leçons) ?*
- **Test anti-coût irrécupérable (*Resonance / Funny Test*)** : 4 h passées sur un script ne le rendent pas bon. Tester le hook et l'angle auprès d'un regard extérieur franc ; si la réaction réelle est plate, ré-angler ou abandonner.
- **Grille des 10 objections réelles** (pour scripts éducatifs/comparatifs honnêtes, jamais pour forcer) : *Temps, Effort, Argent, Capacité, Croyance, Confiance, Peur, Identité, Confusion, Timing*.

### 4.2 Workflow de production en 4 phases

1. **Pré-production :** idée validée (7 filtres) → 10 titres (top 5 gardés) → concept miniature → script/beat-sheet `[A Roll]`/`[B Roll]`/`[Proof]` → shot list regroupée par lieu + accessoires miniature.
2. **Production :** test cadre/son (règle des tiers, lumière face à soi, recul du mur, bon micro) → voix off → A-Roll → B-Roll abondant (≥ 10 s) → **photo dédiée miniature**.
3. **Post-production :** dérushage serré → montage narratif → B-Roll/habillage/sous-titres → verrouillage image → étalonnage léger → mixage son → export → finalisation miniature.
4. **Publication :** vérification privée complète → `Test & Compare` miniature → case promotion commerciale si contrepartie → mention transparente lignes 1–2 de description + oral/visuel → playlist + réponse active aux premiers commentaires.

### 4.3 Webinaire / Live éducatif transparent

- Distinguer explicitement **direct réel** (date, heure, vrai Q&A, replay) vs **session enregistrée à la demande** (canal de questions asynchrone réel). **Zéro faux direct, zéro faux chat, zéro horaire dynamique truqué.**
- Annoncer dès la minute 1 : le problème traité, **pour qui / pas pour qui**, et la part pédagogie vs présentation d'offre. Chaque participant repart avec une méthode ou grille autonome sans obligation d'achat.

---

## 5. Analytique 2026 & Boucle d'Amélioration Continue

1. **Audit #1 — 10 dernières vidéos (`CTR × AVD/APV`)** : distinguer vrais gagnants (CTR solide + rétention solide), sujets mal packagés (faible CTR mais forte rétention → retester titre/miniature) et faux positifs clickbait (fort CTR + chute 0–30 s → réaligner la promesse).
2. **Audit #2 — Top vues des 90 derniers jours** : identifier les sujets porteurs récents et produire une **suite approfondie / Version 2** (*Good Video Feedback Loop*).
3. **Audit #3 — *Tops & Bots* de rétention relative** : comparer à des vidéos de durée proche, noter chaque pic (*Top*) et chaque décrochage (*Bot*), et corriger dès le script suivant.
4. **Signaux Short-Form 2026** : taux de complétion / re-watch, temps de visionnage, partages en message privé (*Sends per reach*), tests sur non-abonnés (*Trial Reels*).
5. **Satisfaction & fidélisation** : *Returning Viewers*, qualité des commentaires, réponses humaines actives et conversions qualifiées hors plateforme.

---

## 6. Filtres Légaux FR/UE 2026 & Pratiques Rejetées

### 6.1 Obligations vérifiées (FR/UE 2026 — repères opérationnels, non avis juridique)

- **Droit d'auteur français (`CPI art. L.122-5`) ≠ *Fair Use* US :** il n'existe pas de *fair use* général en France, ni de « règle magique des 5/10/30 secondes ». Exceptions strictes : courte citation justifiée + auteur/source, parodie/pastiche, revue de presse. Utiliser des médias propres, licenciés ou dûment autorisés.
- **YouTube *Contenu inauthentique* (15 juillet 2025) & transparence IA :** démonétisation des productions de masse génériques/templates/voix synthétiques sans valeur ajoutée humaine substantielle. Cocher l'étiquette YouTube « contenu modifié ou synthétique » pour toute scène, voix ou visage réaliste généré/modifié par IA (et respecter l'**AI Act art. 50** applicable depuis le 2 août 2026, marquage machine au 2 décembre 2026).
- **Loi Influenceurs n° 2023-451 (art. 4 & 5) + Décret n° 2025-1137 (1er janv. 2026) + Décret CPF (mars 2026) :** si lien affilié, produit offert ou partenariat rémunéré : mention claire **« Collaboration commerciale »** ou **« Publicité »** (jamais `#ad` ou `#sp` seuls), **oral + bandeau visuel + 2 premières lignes visibles sans « Voir plus » + case promo YouTube**. Contrat écrit obligatoire dès **1 000 € HT/an** cumulés par annonceur. Secteurs interdits (nicotine, abstention thérapeutique, crypto/finance à risque non agréée). Mentions obligatoires « Images retouchées » / « Images virtuelles » le cas échéant.

### 6.2 Pratiques explicitement REJETÉES en 2026

| Pratique bannie | Motif de rejet |
| --- | --- |
| Fermes « 12 vidéos/24h », scripts *spinnés*, voix robotiques en série | Démonétisation *Contenu inauthentique* YouTube (juil. 2025), zéro confiance |
| Faux experts santé/YMYL, vidéos anxiété/addiction en voix anonyme low-cost | Danger public, pratique trompeuse, violation politique désinformation santé |
| Contournement Content ID (flip, grain, pitch audio) | Contrefaçon délibérée, suppression de chaîne |
| *Tag-stuffing*, bots de soumission recherche, PLR reselling | Obsolète / spam (les tags pèsent minimalement face au titre, transcription et signaux spectateurs) |
| Clickbait mensonger, faux drames, faux témoignages d'usage | Effondrement AVD 0–30 s, pratique commerciale trompeuse |
| Séquences *closedown* 15 emails/5 j, faux compte à rebours, faux direct | Manipulation commerciale interdite (`authentic-urgency-doctrine.md`) |
| Liens raccourcis opaques (Bitly) affiliés sans mention légale | Perte de confiance, filtres spam, non-conformité loi 2023-451 |

---

## 7. Checklists, Grille d'Audit (/20) & Exemples Avant / Après

### 7.1 Checklist pré-tournage & pré-publication (8 contrôles)

- [ ] Idée passée au filtre Go/No-Go en 7 questions (demande prouvée ou angle singulier clair).
- [ ] Atelier de 10 titres fait ; titre retenu ≤ 70 car., compréhensible dès 10–11 ans, sans sur-promesse.
- [ ] Concept miniature pensé *avant* tournage, complémentaire du titre et lisible en taille mobile.
- [ ] Ouverture 0–3 s (Short) / 0–60 s (long) sans *throat-clearing*, validant titre + miniature + *End Goal*.
- [ ] Script balisé `[A Roll]` / `[B Roll]` / `[Proof]` ; compréhension préservée **sans le son** en format court.
- [ ] Audit ton 3 mots validé (parler *avec* vs *à*) + zéro slop IA + zéro dramatisation santé/addiction.
- [ ] Droits médias vérifiés (`CPI L.122-5`), case IA cochée si applicable, mention commerciale visible *avant pli* + oral/visuel si lien affilié/sponsor.
- [ ] 1 seul CTA principal + validation explicite de Diane si modification d'un texte commercial visible.

### 7.2 Grille d'audit rapide vidéo (note /20 ; < 14 = révision obligatoire)

| Critère | Points | Seuil de validation |
| --- | ---: | --- |
| Packaging (titre ≤ 70 car. + miniature complémentaire lisible mobile) | /4 | ≥ 3 |
| Hook & promesse tenue (0–3 s / 0–60 s, zéro blabla, *Payoff Integrity*) | /4 | ≥ 3 |
| Preuve & rythme (*Show, don't tell*, audio propre, zéro temps mort) | /4 | ≥ 3 |
| Anti-slop & voix incarnée (angle neuf, ton *avec*, *Infotainment* sobre) | /4 | ≥ 3 |
| Conformité FR/UE 2026, éthique & CTA unique (droits, IA, disclosure, santé) | /4 | **4/4 bloquant** |

### 7.3 Exemples Avant / Après concrets

| Situation | Avant (faible / risqué) | Après (2026-ready, honnête, performant) |
| --- | --- | --- |
| **Titre + packaging** | *« Gagner 250 €/jour sans travailler grâce à YouTube ! »* (8,6 % CTR, chute à 3:21) ou *« Ma routine productive du matin »* (plat) | *« J'ai testé 3 routines de 30 min pendant 14 jours : voici ce qui tient »* (66 car., angle Expérimentateur, miniature = chrono + 3 coches/croix) |
| **Hook Short 0–3 s** | *« Salut tout le monde, bienvenue ! Aujourd'hui je vais vous donner 5 astuces sommeil… »* | *« Tu dors 8 heures et tu te réveilles vidé ? Regarde ce que tu fais dans les 20 premières minutes après ton réveil. »* |
| **Ouverture YouTube 0–60 s** | 45 s de générique + présentation perso + résumé vague du programme | *« Si vos vidéos plafonnent à 200 vues malgré de bons conseils, le blocage vient souvent du couple titre-miniature. En 8 minutes, on reprend 3 vidéos réelles avant/après pour repartir avec votre grille d'audit. »* |
| **Transition sponsor / affiliation** | Aucune mention orale, lien `bit.ly` caché ligne 18 sous « Voir plus » | *« Transparence : je touche une commission si vous passez par mon lien affilié en haut de description, sans surcoût pour vous — et je vous montre aussi une option gratuite juste après. »* |
