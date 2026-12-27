---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 202-sg-emailing
scope: subjects-preheaders-and-ethical-copy
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/202-sg-emailing/references/accessible-email-writing-playbook.md
  - skills/references/email-work-routing.md
  - skills/references/editorial-anti-slop-contract.md
  - skills/references/authentic-urgency-doctrine.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse 2026-12-27 : Marketing de contenu 776251 (triade mobile et préheader), Écrire des e-mails professionnels (11 objet, 13 balisage, 24 phrases courtes), Tugan Bara (01/05, 02/8, 02/9, 09/01), Foundr AEM M2, Lindner Leçons 3-4, Williamson (audit anti-patterns) et Lot 05."
next_review: "2027-06-27"
next_step: "Appliquer la checklist section 7 et le test A/B post-MPP sur la prochaine campagne opt-in."
---

# Objets, Préheaders sans Clickbait et Rédaction Éthique

Direct conditional leaf; it chains to no skill-local sibling references.

## Scope, Activation Gate et frontières

Charger cette feuille lors de la rédaction, la réécriture, l'optimisation ou l'audit des **noms d'expéditeur, objets, préheaders, accroches, structure scannable, micro-copy FR, boutons d'action ou tests A/B** d'un email ou d'une newsletter opt-in.

- **Complète sans dupliquer :** `accessible-email-writing-playbook.md` (exigences d'accessibilité `alt`, contraste, ordre de lecture, localisation), `editorial-anti-slop-contract.md` (zéro prose IA générique), `authentic-urgency-doctrine.md` (3 leviers d'urgence légitimes) et `proof-testimonials-and-voc-doctrine.md` (preuves et VoC anonymisée).
- **Ne duplique pas `Doctrines marketing` Lot 3 :** ne définit pas les scripts de séquences de bienvenue, d'essai, de relance douce ou de réactivation.
- **Rappel impératif de Diane (obligatoire) :** toute modification d'un texte commercial ou vendeur visible par l'utilisateur (objet, préheader, corps, bouton d'action, offre, P.S. promotionnel), **même pour un seul mot**, exige un prompt de validation explicite montrant le texte exact avant et après édition. Aucune réécriture silencieuse.

---

## 1. La triade boîte de réception mobile-first (`From` + `Objet` + `Préheader`)

Sur mobile (majorité des lectures), le destinataire décide en **3 à 4 secondes** d'ouvrir, d'ignorer ou de signaler. Ces trois champs forment **un seul message cohérent** (~140 caractères utiles combinés — *règle des 33 %*).

### Expéditeur (`From`)

- **Standard par défaut :** forme **Hybride** `Prénom — Marque` (ex. `Claire — [Marque]`) pour les newsletters et échanges relationnels ; forme **Marque seule** pour le transactionnel pur et les alertes de sécurité.
- **Interdit :** prénom nu inconnu (hausse des signalements spam faute de repère) ou adresse générique muette (`noreply@`, `webmaster@`).
- **Stabilité :** conserver la même identité expéditeur dans le temps pour ancrer la reconnaissance humaine et la réputation domaine.
- **Avatar officiel 2026 (remplace Google+ / Inbox obsolètes) :** **BIMI** (logo certifié VMC/CMC, nécessitant DMARC `p=quarantine` ou `p=reject`), Apple Business Connect / Branded Mail et indicateurs Yahoo.

### Objet (5 à 10 mots, ~25 à 45 caractères)

- **Mots-clés en tête (*front-loading*) :** placer le sujet concret ou le bénéfice dès les premiers mots pour survivre à la troncature mobile.
- **WIIFM immédiat (*What's in it for me?*) :** formuler ce que le lecteur gagne ou apprend, jamais l'actualité interne ego-centrée (*« Grande nouvelle chez nous ! »*).
- **Chiffres précis et vérifiables :** un chiffre réel non arrondi inspire plus confiance qu'un superlatif vague (jamais inventé).
- **Taxonomie journalistique en 3 types :**

| Type d'objet | Principe | Usage recommandé |
| --- | --- | --- |
| **Titre plein** *(défaut)* | Livre le fait essentiel immédiatement. | **Transactionnel, produit, utilitaire** (`[Action] + [Date] + [Réf]`, ex. `Facture #1234 disponible — juin 2026`). |
| **Titre creux** *(à éviter)* | Cache l'information sous un thème flou (*« À propos de votre compte »*). | À proscrire pour l'action et le transactionnel ; frustration garantie. |
| **Titre évaluatif** *(éditorial)* | Porte un angle ou une question honnête tenue par le corps. | **Newsletters éditoriales** uniquement, jamais en transactionnel ni en santé sensible. |

- **Sobriété des symboles/emojis :** le mythe *« 1 emoji = spam garanti »* est dépassé, mais limiter à **0 ou 1 emoji sobre** (compatible lecteur d'écran ; **0** en transactionnel B2B et en santé/addiction).

### Préheader (« 2e objet », 40 à 140 caractères)

- **Rôle :** prolonger, préciser ou prouver la promesse de l'objet **sans la répéter mot pour mot**.
- **Interdiction QA absolue des fuites techniques :** vérifier qu'aucune phrase boilerplate n'apparaît dans l'aperçu boîte de réception (*« Si vous ne pouvez pas lire cet email… »*, *« View this email in your browser »*, *« Se désabonner »*, nom de fichier ou date de brouillon). Prévoir si nécessaire un remplissage propre côté gabarit central.

---

## 2. Mécaniques rédactionnelles éthiques et crédibilité

### Le Cadran de la Crédibilité (4 appuis durables)

1. **Preuve d'autorité vérifiée :** faits sourcés, cas réels consentis, chiffres observables (sans gonfler un résultat modeste).
2. **Aveu de faiblesse honnête (*damaging admission*) :** reconnaître une limite mineure réelle (ex. *« Ce guide ne traite pas de X »*) désarme le scepticisme plus vite qu'une promesse parfaite.
3. **Disqualification explicite (« Pour qui ce n'est PAS ») :** clarifier qui n'a pas besoin de l'offre ou rappeler les frontières de sécurité (indispensable en santé/addiction : *« ne remplace pas un suivi médical »*).
4. **`Start with Why` :** rappeler simplement l'intention utile derrière le message ou le produit.

### Les 7 accroches éthiques validées (sans clickbait)

1. **Micro-faveur / question sincère (effet Benjamin Franklin) :** *« Puis-je vous demander 10 secondes d'avis ? »* — valorise le lecteur et déclenche de vraies **réponses email** (signal de délivrabilité majeur en 2026), à condition qu'un humain lise les réponses.
2. **Frustration empathique réelle :** nommer un obstacle quotidien précis sans dramatiser ni culpabiliser.
3. **Bénéfice concret / utilité immédiate :** promesse vérifiable livrée dès les premières lignes (*« 3 repères à garder avant de… »*).
4. **Preuve sociale consentie et précise :** retour d'expérience contextualisé ou donnée d'usage vérifiée.
5. **Nouveauté réelle :** mise à jour produit utile, nouvelle ressource ou étude récente vérifiée.
6. **Exclusivité légitime :** accès anticipé ou avantage réel réservé aux abonnés.
7. **Fait vérifié / chiffre contre-intuitif :** statistique primaire sourcée ou observation métier documentée.

*Complément utile — le **P.S.** :* résume la seule action attendue, ouvre une transition naturelle vers une ressource/offre ou propose un rappel discret de recherche boîte de réception pour les séries sérialisées (*« Si vous avez manqué le numéro 1, cherchez "[objet exact]" dans votre boîte »*).

### Liste noire anti-clickbait et dark patterns (`[REJECT]`)

- **Usurpation / phishing-like :** faux `Re:` / `RE:` / `Fwd:`, fausses factures ou commandes (*« Votre commande Amazon »*), faux crédits (*« +1 500 € ajoutés »*), fausses alertes légales ou de sécurité, objet vide `"(no subject)"`.
- **Manipulation émotionnelle & culpabilisation :** faux deuil ou crise (*« Je suis désolé de devoir vous annoncer… »*), anxiété artificielle (*« Il faut qu'on parle »*, *« Bye »*), culpabilisation (*« Don't stand me up! »*, *« Was it something we said? »*, *« On s'inquiète pour vous »*).
- **Urgence factice & cri typographique :** `URGENT`, `IMPORTANT`, `ATTENTION`, MAJUSCULES, `!!!`, *« DERNIER AVERTISSEMENT »* sans échéance réelle et vérifiable.
- **Décalage objet / contenu (*bait-and-switch*) :** sur-promettre dans l'objet pour un contenu banal détruit durablement les ouvertures et provoque des plaintes spam.
- **Clickbait choc, outrage-farming & promesses miracles :** recettes santé/minceur impossibles, promesses de revenus passifs, déformation de citations pour provoquer la colère, accroches sexistes ou sensationnalistes.

---

## 3. Clarté micro-copy FR, scannabilité et boutons

### Règles de lecture mobile (issues du balisage rédactionnel FR)

- **3 paragraphes courts max par bloc visuel**, séparés par des blancs généreux ; **1 paragraphe = 1 seule idée**.
- **Moins de 12 mots par phrase en moyenne** : réduit l'effort cognitif et améliore la compréhension sur petit écran.
- **Mots-clés placés en tête** de phrase, de puce et de titre (pas au milieu de ligne : le retour à la ligne mobile est imprévisible).
- **Ancres visuelles concrètes :** chiffres, pourcentages, dates chiffrées et exemples précis plutôt que généralités abstraites.
- **Le Test du gras seul :** mettre en gras uniquement les mots décisifs. **En lisant seulement les passages en gras, un lecteur pressé doit comprendre le message entier et l'action attendue.**
- **Discipline typographique :** ne jamais empiler gras + souligné + surligné. En HTML, **ne jamais souligner un texte qui n'est pas un lien cliquable**.

### Table d'allègement du français courant (exemples opérationnels)

| Formulation lourde (à remplacer) | Formulation nette (cible) |
| --- | --- |
| `être en train de regarder` / `procéder à l'examen de` | `regarder` / `examiner` |
| `il a été constaté que` / `il s'avère que` | `nous avons constaté que` / supprimer |
| `faire part de` / `transmission` / `acquisition` | `informer de` / `envoi` / `achat` |
| `un grand nombre de` / `suffisamment de` / `excessivement` | `beaucoup de` / `assez de` / `trop` |
| `à l'instar de` / `nonobstant` / `par un concours de circonstances imprévus` | `comme` / `malgré` / `par hasard` |
| `une évolution positive` / `celui qui lit` | `une hausse` / `le lecteur` |
| *« Mon équipe et moi-même aimerions savoir s'il serait possible d'obtenir 20 %. »* (14–30 mots) | *« Pouvez-vous nous accorder 20 % ? »* (6 mots) |

### Boutons et liens

- **1 seul objectif d'action principal** (éventuellement répété 2 à 3 fois sur un email long : haut/milieu/P.S., vers la **même** destination).
- **Bouton HTML/CSS bulletproof obligatoire** (jamais une image de bouton) : reste lisible images désactivées, compatible mode sombre et lecteurs d'écran.
- Libellé descriptif orienté résultat (*« Lire le guide des 5 étapes »*, pas *« Cliquez ici »*).
- **Zéro raccourcisseur générique** (`bit.ly`, `tinyurl`, `goo.gl`) dans le corps ou la signature : toujours une URL propre de votre domaine.
- **Vidéo :** miniature statique légère avec icône Lecture pointant vers la page vidéo hébergée (jamais `<video>` brut embarqué ; préciser clairement qu'elle ouvre une page web).

---

## 4. Règle impérative Lock-Screen / Office-Safe (Santé & Addiction)

Pour toute marque sensible (Claiire, NoCocaine, santé mentale, sevrage, publics vulnérables) :

- **Confidentialité d'écran verrouillé et de bureau :** l'expéditeur, l'objet et le préheader doivent rester **neutres, dignes et non stigmatisants** s'ils sont lus par un proche ou un collègue sur un téléphone verrouillé ou un moniteur partagé.
- **Pas de prénom associé à un sujet intime :** éviter `[Prénom], ta rechute / ton sevrage / ton anxiété…` dans l'objet.
- **Ton calme, non dramatique, zéro pression :** bannir tout emoji ludique ou alarmiste, toute urgence promo, toute formule culpabilisante et toute promesse thérapeutique.
- **Transparence médicale :** rappeler sobrement quand pertinent que le contenu informe ou accompagne mais ne remplace pas un professionnel de santé ni un service d'urgence.

---

## 5. Protocole A/B Testing honnête Post-Apple MPP

- **Une seule variable isolée** par test (objet, préheader, accroche, formulation CTA ou horaire — jamais 3 changements simultanés).
- **Métrique de décision obligatoire :** **CTR humain** (clics uniques filtrés bots), **taux de réponse**, **conversion / activation produit** et **contrôle non-dégradation** (plaintes spam `< 0,10 %`, désabonnements stables). **Interdiction de déclarer un gagnant sur le taux d'ouverture** (gonflé artificiellement par Apple MPP).
- **Discipline d'échantillon :** taille suffisante pour une significativité réelle et **cycle complet minimum de 7 jours** (rejet des micro-tests sur 100–200 visites qui ne mesurent que du hasard).
- **Contrôle anti-biais :** vérifier après coup la cohérence objet → clic → conversion (un objet aguicheur qui double les clics mais fait chuter la conversion ou grimper les désabonnements est **perdant**).

---

## 6. Galerie Avant / Après

| Contexte | Avant (à rejeter) | Après (cible 2026) |
| --- | --- | --- |
| **Transactionnel** | Objet : `Votre document` / Préheader : `Si vous ne pouvez pas lire…` | Objet : `Facture #2026-118 disponible — juin` / Préheader : `Montant TTC et détail téléchargeables en un clic.` |
| **SaaS B2B** | Objet : `URGENT : -30 % ce soir !!!` / From : `noreply@` | Objet : `3 étapes pour réduire vos exports manuels` / From : `Marc — [Marque]` / Préheader : `Méthode testable en 10 min + modèle inclus.` |
| **Newsletter média** | Objet : `Newsletter n°14` / Préheader : `Voir dans le navigateur` | Objet : `[Nom] : pourquoi les popups à 0 s font fuir` / Préheader : `2 alternatives mesurées + notre checklist mobile.` |
| **E-commerce** | Objet : `Re: votre panier va être SUPPRIMÉ` | Objet : `Besoin d'aide avec votre commande ?` / Préheader : `Nos réponses livraison et retours, sans frais cachés.` |
| **Réactivation douce** | Objet : `C'est fini entre nous ? Tu nous manques…` | Objet : `Souhaitez-vous garder notre lettre mensuelle ?` / Préheader : `Restez en 1 clic ou arrêtez sans formulaire.` |
| **Santé / Addiction** | Objet : `[Prénom], tiens bon avant ta prochaine rechute !` | Objet : `Vos repères pratiques de la semaine — [Marque]` / Préheader : `Un outil simple à lire à votre rythme, sans pression.` |

---

## 7. Checklist d'audit objet, préheader et rédaction

- [ ] `From` stable et reconnaissable (Hybride `Prénom — Marque` ou Marque pure).
- [ ] Objet de 5–10 mots, mots-clés en tête, promesse exactement tenue par le corps.
- [ ] Préheader de 40–140 car. complémentaire, **zéro fuite boilerplate**.
- [ ] Zéro clickbait, faux `Re:`/`Fwd:`, fausse facture, urgence inventée ou culpabilisation.
- [ ] Micro-copy FR fluide : `< 12 mots/phrase`, 3 paragraphes courts max, **Test du gras seul** réussi, zéro soulignement non cliquable.
- [ ] 1 seul CTA principal en bouton HTML/CSS bulletproof, zéro lien `bit.ly`.
- [ ] Règle **Lock-Screen / Office-Safe** validée si marque santé/addiction (discrétion absolue).
- [ ] Test A/B éventuel jugé sur CTR/réponse/conversion sur `>= 7 jours` (jamais sur l'ouverture).
- [ ] **Validation explicite de Diane obtenue par prompt avant/après** pour toute modification d'un texte commercial visible (même 1 mot).

## Validation

À lancer hors `#nolocal` après intégration dans `skills/202-sg-emailing/references/` :

```bash
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/subjects-preheaders-and-ethical-copy-playbook.md
```
