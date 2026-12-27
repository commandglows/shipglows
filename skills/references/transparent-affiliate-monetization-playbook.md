---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 007-sg-content
scope: transparent-affiliate-monetization-playbook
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
  - shipglows_data/business/affiliate-programs.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse des formations Drive lues en lecture seule (Authority Hacker Pro 16, Affiliate Secret 2.0, Lead Gen Affiliate, Commission Hero, SEO Affiliate Domination, High Ticket Cash Flow Secrets, Affluent Academy, Affiliation en or) et vérifications Loi 2023-451 / Ord. 2024-978 / Décret 2025-1137 / ARPP v5 / DGCCRF / CNIL SAN-2025-017 / DSA 2026."
next_review: "2027-06-27"
next_step: "Brancher dans skills/references/transparent-affiliate-monetization-playbook.md selon 99-integration-manifest.md"
---

# Playbook Affiliation 100 % Transparente & Conforme FR/UE 2026

Direct conditional leaf; it chains to no skill-local sibling references.

## Activation Gate & Gouvernance Obligatoire

Charger ce playbook lors de la **sélection d'un programme affilié**, de la rédaction ou l'enrichissement d'un **comparatif, avis/test produit, guide contenant des liens affiliés**, d'une **description YouTube affiliée**, d'un **post sponsorisé/affilié** ou d'une **revue de conformité commerciale**. Ne pas le charger pour un contenu purement informatif sans aucun lien rémunéré ni partenariat.

- **Validation commerciale impérative de Diane :** toute modification d'un texte commercial visible (comparatif affilié publié, appel à l'action affilié, page pont, offre bonus ou mention commerciale publique) exige sa validation explicite par prompt intégré avant édition.
- **Registre obligatoire :** chaque programme évalué, actif, suspendu ou retiré doit être journalisé dans `shipglows_data/business/affiliate-programs.md` (**jamais** de mot de passe, token privé, clé API, IBAN ou donnée fiscale dans le dépôt).
- **Frontières partagées :** l'urgence et les fenêtres promotionnelles suivent `skills/references/authentic-urgency-doctrine.md` ; les preuves/témoignages suivent `skills/references/proof-testimonials-and-voc-doctrine.md` ; la prospection directe de partenaires/micro-créateurs suit `skills/references/direct-acquisition-communities-and-paid-playbook.md`.

---

## 1. Philosophie & Due Diligence de Programmes (Go / No-Go)

### 1.1 Principes fondateurs

- **Qualité produit avant la commission :** règle absolue — ne jamais recommander un outil uniquement parce qu'il rémunère, ni écarter un meilleur outil gratuit/concurrent faute de programme d'affiliation.
- **Search vs Sell :** répondre à une intention active de recherche (comparer, apprendre, vérifier un coût ou une limite) plutôt que pousser un lien à froid.
- **Core Programs :** maîtriser en profondeur **4 à 5 outils piliers réellement utilisés** (tutoriels authentiques, captures réelles, retours d'usage) plutôt que saupoudrer 50 liens jamais testés.

### 1.2 Lexique rigoureux & signaux économiques

| Indicateur | Définition exacte / règle de lecture | Vigilance 2026 |
| --- | --- | --- |
| **RevShare récurrent** | % mensuel sur abonnement actif (aligne la réussite du lecteur et celle de l'éditeur) | Privilégier les SaaS utiles à faible *churn* (ex. modèles 10–60 % selon éditeur — **toujours revérifier les taux live avant publication**) |
| **CPA / CPS** | Prime fixe par client/lead ou % unique sur vente | Vérifier que le montant ne pousse pas à survendre un produit médiocre |
| **Alerte 75–95 %** | Commissions très élevées sur infoproduits | Signale souvent des tunnels à upsells agressifs et fort taux de remboursement |
| **ROI vs ROAS** | **ROI** = `(Revenu − Coût total) / Coût total` · **ROAS** = `Revenu / Dépense pub` | Ne jamais confondre les deux ; intégrer outils, frais, remboursements, charges et temps |
| **EPC** | *Earnings Per Click* moyen affiché | Souvent gonflé par le trafic email chaud du vendeur — croiser avec conversion, panier moyen (AOV) et rétention |
| **Cookie & attribution** | Durée de validité (24 h Amazon vs 30–90 j SaaS) et modèle (*last-click* vs *first-click*) | Attention au vol d'attribution par extensions de coupons |
| **Tracking S2S / `SubID`** | Suivi serveur à serveur (*Postback*) indispensable face à Safari ITP / bloqueurs + `SubID` par article | Zéro donnée personnelle (PII) transmise dans les paramètres de suivi |
| **`Clawback` & paiement** | Reprise sur commission en cas de remboursement/chargeback ; délai validation, seuil Net-30/45, SEPA/Wise | Refund sain < 5–8 % en SaaS ; alerte rouge > 15 % |
| **Clauses CGU / *Brand Bidding*** | Interdiction fréquente d'enchérir sur la marque en pub payante | Amazon Partenaires interdit en plus : *link cloaking*, liens en emails/PDF/ebooks et prix statiques non synchronisés via API |

### 1.3 Grille Go / No-Go en 5 verrous (bloquant avant tout ajout de lien)

1. **Test réel / preuve sur pièces** (aucune recommandation à l'aveugle).
2. **Valeur utilisateur démontrable** ≥ alternatives connues (y compris gratuites/non affiliées).
3. **Santé & éthique marchand** (taux de refund raisonnable, prix transparents, SAV joignable, zéro dark pattern, zéro plainte DGCCRF/FTC majeure).
4. **Compatibilité légale FR/UE 2026** (contrat écrit dès 1 000 € HT/an, aucune clause interdisant la transparence, aucun partage illégal de fichiers clients).
5. **Compatibilité ligne éditoriale** (filtre NO-GO immédiat sur santé miracle, minceur extrême, sevrage non médical, crypto/CFD non agréés, MLM).

### 1.4 Checklist de 12 questions avant de valider un programme / Affiliate Manager

1. Quelles offres convertissent le mieux aujourd'hui et sur quels profils d'utilisateurs ?
2. Quelles sources de trafic utilisent les meilleurs affiliés (SEO/newsletter vs pub payante) ?
3. La conversion est-elle meilleure sur mobile ou desktop ?
4. Fournissez-vous des visuels officiels et fiches techniques à jour (sans advertorial déguisé) ?
5. Quels sont la durée de cookie, le modèle d'attribution et la disponibilité du tracking **S2S / `SubID`** ?
6. Quel est le taux de remboursement réel et la politique de **`clawback`** / délai de validation ?
7. Quels sont le seuil, la fréquence et les moyens de paiement (virement SEPA/Wise) ?
8. Des paliers de hausse de commission (*pay bumps*) existent-ils sur volume, et sont-ils **transférables par écrit** ?
9. Quelles restrictions de marque s'appliquent (*brand bidding*, emails, PDF, pays couverts) ?
10. Quelles sont les objections récurrentes des clients et la saisonnalité ?
11. Un contrat écrit conforme à l'art. 8 de la loi 2023-451 est-il prévu au-delà de **1 000 € HT/an** ?
12. *Test éthique interne :* recommanderait-on ce produit **exactement de la même façon** s'il rapportait **0 €** ?

*(Repère source : privilégier les programmes directs SaaS sérieux et réseaux tier-1 comme Impact, PartnerStack, Awin, CJ, Rakuten, Effiliation ; éviter les places de marché à faible contrôle type ClickBank/JVZoo/WarriorPlus bas de gamme.)*

---

## 2. Templates Éditoriaux de Contenus Affiliés Honnêtes

### 2.1 Comparatif / Roundup (« Meilleur X pour Y »)

1. **Encart de transparence en tête** — **AVANT le premier lien affilié** (explicite, lisible, lien vers page *Transparence & méthodologie*).
2. **Méthodologie & critères de classement (`Code conso L.111-7`)** : nombre d'outils évalués, critères objectifs pondérés, confirmation que l'affiliation n'achète ni la présence ni le rang.
3. **Tableau comparatif lisible (4 à 5 colonnes)** : `Outil | Idéal pour | Point fort vérifié | Limite principale | Prix constaté + date`. **Inclure au moins 1 excellent concurrent gratuit ou non affilié.**
4. **Fiches par profil d'usage** (*débutant, meilleur rapport qualité/prix, choix libre/gratuit*) : **ce qui marche vraiment (preuves)**, **limites assumées**, **pour qui / pas pour qui**.
5. **Guide d'achat neutre, FAQ d'objections réelles & date de dernière vérification.**

### 2.2 Test produit individuel (*Avis / Review complet*)

1. **Encart transparence + fiche protocole de test** : mode d'acquisition (payé / compte essai / prêté sans droit de regard éditorial), durée réelle d'usage, version/plan testé, date.
2. **Verdict équilibré dès le haut de page** (pour qui oui / pour qui non + lien vers une alternative mieux adaptée).
3. **Preuves visuelles originales** : captures d'écran annotées issues du vrai compte, tests chiffrés reproductibles (jamais de visuels recyclés de la page de vente du fournisseur).
4. **Section frictions & défauts réels** (tarifs cachés, courbe d'apprentissage, support, limites techniques).
5. **Comparaison honnête avec 2 alternatives** (dont au moins une pertinente même sans commission).

### 2.3 Tutoriel / Guide *How-To*

- Le guide reste **100 % utile sans acheter** ; l'outil affilié intervient uniquement là où il résout naturellement une étape.
- Mention transparente avant le 1er lien, alternative gratuite citée si elle existe, **clic pré-cadré** (indiquer la destination exacte et si un compte/essai gratuit est requis).

### 2.4 Vidéo YouTube, Page pont (*Bridge*) & Bonus honnêtes

- **Vidéo :** problème recherché → transparence orale/visuelle rapide → démonstration réelle à l'écran → limites/alternatives → **CTA pré-cadré** (zéro surprise à l'arrivée).
- **Page pont transparente** : autorisée uniquement si elle apporte une vraie valeur (récapitulatif, tableau, guide d'installation), en identifiant clairement l'éditeur et la nature affiliée du bouton sortant.
- **Bonus honnêtes uniquement** : une vraie ressource conçue par l'équipe (checklist de démarrage, modèle prêt à l'emploi) est admise si et seulement si : (a) **zéro valeur fictive gonflée**, (b) **zéro compte à rebours ou rareté evergreen artificielle**, (c) collecte minimale sans données excessives, (d) autorisée par les CGU du programme.

---

## 3. Référentiel Légal FR/UE 2026 & Emplacements Obligatoires (AVANT le 1er Lien)

### 3.1 Socle réglementaire vérifié (repères opérationnels, non avis juridique)

| Texte / Autorité | Obligation clé en affiliation (2026) | Risque / Sanction |
| --- | --- | --- |
| **Loi n° 2023-451 du 9 juin 2023** (art. 4 & 5) + **Ord. n° 2024-978** (6 nov. 2024, art. 5-2) | **Art. 5 :** toute contrepartie (commission affiliée, % ventes, code promo, produit offert) exige une mention claire, lisible et immédiate (**« Publicité »** ou **« Collaboration commerciale »**). **Art. 4 :** interdictions sectorielles (nicotine, abstention thérapeutique, chirurgie esthétique risquée, finance/crypto non agréée). | Pratique commerciale trompeuse : jusqu'à **2 ans / 300 000 €** (quintuplée personne morale), injonctions DGCCRF, publication |
| **Décret n° 2025-1137 du 28 nov. 2025** (en vigueur **1er janv. 2026**) | **Contrat écrit obligatoire dès 1 000 € HT / an** cumulés (rémunération + avantages en nature) pour un même objectif promotionnel avec un même annonceur (mentions art. 8 sous peine de nullité). | Nullité du contrat / non-conformité réglementaire |
| **Code de la consommation** (`L.111-7`, `L.121-1 à L.121-4`, `L.132-2`) & **Directive Omnibus** | Transparence loyale sur les critères de classement et toute rémunération influençant l'ordre ; interdiction des faux avis, de la censure sélective d'avis négatifs, des faux compteurs et des fausses promos. | Jusqu'à **2 ans / 300 000 €** (aggravé en ligne jusqu'à **5 ans / 750 000 €** ou 10 % CA moyen selon qualification) |
| **ARPP (*Com. publicitaire numérique v5*) & DGCCRF** | Identification instantanée **en français** (libellés anglais `#ad`/`#sp` ambigus déconseillés). *Observatoire ARPP oct. 2026 :* 10 % d'anomalies certifiés vs 18 % non certifiés (DGCCRF : 46 % d'anomalies contrôlées). | Signalements, mises en demeure, sanctions administratives/pénales |
| **RGPD / CNIL** (art. 6 & 14, `art. 82 LIL`) & **DSA** (`art. 25 & 26`) | Consentement préalable pour traceurs non exemptés (refus aussi simple qu'acceptation) ; interdiction du partage de listes clients pour *Lookalikes* (**sanction CNIL `SAN-2025-017` de 3,5 M€**, janv. 2026) ; recommandation CNIL **pixels e-mail (14 avril 2026)** ; zéro dark pattern (DSA). | Amendes RGPD/CNIL massives, retrait de fonctionnalités |
| **Repères fiscaux FR 2026** *(à vérifier auprès d'un expert-comptable)* | Micro-entreprise : plafond **83 600 € HT** (TVA services franchise **37 500 € / 41 250 €**). **BIC** (comparateur/promo/influence) : abattement 50 %, URSSAF 21,2 %. **BNC** (éditorial indépendant) : abattement 34 %, URSSAF 25,6 %. | Requalification fiscale / sociale en cas d'erreur |

### 3.2 Tableau normatif d'emplacement obligatoire par canal

| Canal | Emplacement obligatoire | Formulation & balisage exigés | Strictement interdit |
| --- | --- | --- | --- |
| **Article web / comparatif / test** | **En haut de page, AVANT le 1er lien affilié** (au-dessus de la ligne de flottaison) | Encart clair en français + étiquette `[Lien affilié]` près de chaque lien/bouton + attribut HTML **`rel="sponsored noopener"`** systématique | Mention cachée en footer, dans les CGU, en gris pâle minuscule ou après le 1er CTA |
| **Newsletter / Email** | **En tête d'email, AVANT tout lien affilié** | Phrase explicite (*« Transparence : cet email contient des liens affiliés… »*) + respect CGU (ex. **zéro lien Amazon en email**) | Glisser un lien affilié non annoncé dans un email éditorial |
| **YouTube** | **(1) Lignes 1–2 de la description** (sans cliquer sur « Voir plus ») + **(2) oral & bandeau visuel** dans la vidéo + **(3) case promo YouTube** | `[Affilié]` devant chaque lien concerné + mention claire dès l'apparition de l'outil | Mention cachée après « Voir plus » ; omission orale/visuelle |
| **Réseaux sociaux (IG, TikTok, LinkedIn, X)** | **Tout début du texte (avant « voir plus »)** ET sur l'image/vidéo + outil natif partenariat | **« Collaboration commerciale »** ou **« Publicité »** (ou *Liens affiliés — Collaboration commerciale*) | `#ad`, `#sp`, `#aff` seuls ou noyés en fin de post dans les hashtags |

---

## 4. Ligne Rouge Absolue : Santé, Santé Mentale & Addiction (Claiire, NoCocaine, YMYL)

Séparation étanche obligatoire sur tout contenu lié à une **addiction** (**NoCocaine**), à la **santé mentale, détresse psychologique ou maladie** (**Claiire**) :

1. **Zéro lien affilié** sur les pages d'urgence, de crise, de sevrage, de symptômes, de diagnostic ou d'accompagnement d'une vulnérabilité (ni compléments, ni coachings non médicaux, ni applications à commission).
2. Respect strict de l'**art. 4 Loi n° 2023-451** : aucune promotion suggérant abstention ou substitution thérapeutique, aucun produit nicotinique.
3. Recommandations externes exclusivement fondées sur la **valeur scientifique/clinique**, privilégiant les ressources publiques et gratuites (ex. **Drogues Info Service**, **HAS**, littérature validée) sans monétisation opportuniste.

---

## 5. Catalogue des 10 Pratiques Affiliées Illégales / Bannies (sourcées Drive)

| # | Pratique affiliée bannie | Source Drive typique | Motif 2026 |
| --- | --- | --- | --- |
| 1 | Advertorials / *presell pages* / *offer walls* déguisés en contenu neutre | *Minchev* (`Top 34`, `Q8`), *Commission Hero*, *AH* (`Offer Wall`) | Illégal FR (Loi 2023-451, Ord. 2024-978, L.121-4 : 2 ans / 300 000 €) |
| 2 | *Cookie stuffing* (iframes 0×0 `suprCloakr`) & *back-button hijacking* | *Greg Jeffries* (`19 - suprCloakr.mp4`, `WP Zero Bounce`) | Fraude attribution + violation ePrivacy art. 82 LIL |
| 3 | Cloaking trompeur de destination & overlay sur articles tiers (*Speedleads*) | *Jeffries* (`19`), *Minchev*, *Mecham* (`08-01`) | Tromperie L.121-2, parasitisme, ban CGU |
| 4 | Upload/échange de fichiers CSV acheteurs pour *Lookalikes* Meta | *Minchev* (`Q9`), *Blanchard* (2 CSV PII), *Platten* | Illégal RGPD (CNIL `SAN-2025-017` **3,5 M€**, janv. 2026) |
| 5 | Censure sélective des avis/commentaires négatifs (`Blocked Keywords` 85 mots) | *Minchev* (`Week 5 CSV`), *Jeffries* (`disable-comments`) | Directive Omnibus, manipulation d'avis |
| 6 | Allégations santé miracles, faux récits médicaux, faux logos & scareware | *Minchev* (`Fat-Diminisher`, `LandingPageChecklist`), *Blanchard* | Règlement CE 1924/2006, Loi 2023-451 art. 4, contrefaçon |
| 7 | Fausse rareté, faux comptes à rebours evergreen & faux bonus gonflés | *Minchev*, *AH* (`05 - bonus scarcity`), *Mecham* | Code conso L.121-4 7°, DSA art. 25, `authentic-urgency-doctrine.md` |
| 8 | Faux sites d'avis sans test, *spinning*, *doorways*, PBNs (`Money Robot`, `SERP Shaker`) | *Greg Jeffries* (`14`, `Resources.txt`) | *Scaled Content Abuse*, avis factices Omnibus |
| 9 | Biais éditorial dicté par la commission & faux classements payés | *Mecham* (`06 - Core Programs.mp4`) | Illégal si présenté comme neutre (L.111-7 / L.121-2) |
| 10 | MLM, *Digital Altitude* (FTC 2018), *Solo Ads* Udimi, promesses cashflow opaques | *Josh Ryan* (`02`), *Mecham* (`08-01`), *Nolan Johnson* | Fraude / pyramide / bots sans consentement RGPD |

---

## 6. Checklists, Grille d'Audit (/20) & Exemples Avant / Après

### 6.1 Checklist pré-publication d'un contenu affilié (8 contrôles)

- [ ] Programme évalué et consigné dans `shipglows_data/business/affiliate-programs.md` (zéro secret).
- [ ] Grille Go/No-Go en 5 verrous passée (produit testé, valeur démontrée, zéro ligne rouge santé/addiction).
- [ ] **Mention commerciale claire placée AVANT le 1er lien affilié** (haut de page / 2 premières lignes YouTube + oral / début post social).
- [ ] Attribut HTML `rel="sponsored noopener"` présent sur chaque lien affilié ; zéro lien Amazon dans un email/PDF.
- [ ] Au moins 1 excellente alternative gratuite ou non affiliée incluse dans tout comparatif.
- [ ] Critères de classement expliqués (`L.111-7`), limites assumées, prix daté et preuves visuelles maison.
- [ ] Seuil **1 000 € HT/an** par annonceur suivi pour vérifier l'existence du contrat écrit (Décret 2025-1137).
- [ ] Validation explicite de Diane obtenue avant modification de tout texte commercial visible.

### 6.2 Grille d'audit affiliation transparente (note /20 ; < 15 = bloqué)

| Critère | Points | Seuil |
| --- | ---: | --- |
| Due diligence programme & adéquation réelle (Go/No-Go, zéro biais) | /4 | ≥ 3 |
| Emplacement & clarté mention avant 1er lien + `rel="sponsored noopener"` | /4 | **4/4 bloquant** |
| Preuves d'usage, limites assumées & alternatives non affiliées | /4 | ≥ 3 |
| Honnêteté CTA / bonus / page pont (zéro fausse urgence, clic pré-cadré) | /4 | **4/4 bloquant** |
| Conformité FR/UE 2026 & protection santé/addiction | /4 | **4/4 bloquant** |

### 6.3 Exemples Avant / Après concrets

| Élément | Avant (non conforme / biaisé) | Après (100 % transparent & conforme 2026) |
| --- | --- | --- |
| **Mention article web** | *(En tout petit gris en footer :)* « Certains liens soutiennent le site. #aff » | *(En haut d'article, avant le 1er lien :)* **Transparence & affiliation :** Cet article contient des liens affiliés signalés `[Lien affilié]`. Sans surcoût pour vous, une commission peut financer nos tests. La présence d'un programme n'influence jamais notre classement et nous incluons des alternatives non affiliées. |
| **Description YouTube** | *(Ligne 18 sous « Voir plus » :)* `Outil : https://bit.ly/3xYz #ad` | *(Lignes 1–2 visibles + oral/bandeau :)* `Transparence — Collaboration commerciale / liens affiliés : les liens [Affilié] me reversent une commission sans surcoût.` + lien direct `[Affilié]` + lien alternative gratuite non affiliée |
| **Test / comparatif** | *« Outil X est N°1 absolu sans aucun défaut ! Foncez les yeux fermés ! »* | *« Testé 6 semaines sur le plan Pro (29 €/mois payé par nos soins). Idéal pour équipes de 2 à 10 personnes. Limites : export PDF rigide et prix doublé dès 1 000 contacts. Alternative gratuite recommandée si budget serré : Outil Y (non affilié). »* |
| **CTA & bonus** | *« DERNIÈRE CHANCE : le compteur expire dans 04:12 ! 2 497 € de bonus secrets ! »* | *« Tester Outil X gratuitement 14 jours [Lien affilié — site officiel, sans CB]. Si vous démarrez via ce lien, nous envoyons notre checklist de mise en route en 15 min (PDF maison, sans fausse date limite). »* |
