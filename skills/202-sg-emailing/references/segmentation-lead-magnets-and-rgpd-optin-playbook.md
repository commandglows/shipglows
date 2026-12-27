---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 202-sg-emailing
scope: segmentation-lead-magnets-and-rgpd-optin
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/references/email-work-routing.md
  - skills/references/consent-experience.md
  - skills/references/identity-consent-access-contract.md
  - skills/references/direct-acquisition-communities-and-paid-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse 2026-12-27 : Foundr List Building Bundle (Workbook 39 p., 50 Creative Opt-In Forms, Confirmation Emails Swipes, CCD 7 principes), HubSpot file-7367463, AEM M3, Lindner L3-L4, Williamson (audit conformité), Nick Kenens (audit rejets illégaux) et Marketing de contenu 776248-776249."
  - "Cadre FR/UE 2026 : art. L.34-5 CPCE, RGPD art. 5/6/9/14/21, art. 82 LIL, Délibération CNIL n° 2026-042 (12 mars 2026, JO 14 avril 2026), Décision n° 2026-1210 QPC (25 juin 2026), conservation 3 ans actif, Omnibus art. L.112-1-1, Loi 2023-451 et Décret 2025-1137."
next_review: "2027-06-27"
next_step: "Contrôler chaque nouveau formulaire de capture, lead magnet ou segment actif contre la checklist de la section 6."
---

# Segmentation Comportementale, Lead Magnets et Opt-in Strict RGPD/CNIL 2026

Direct conditional leaf; it chains to no skill-local sibling references.

## Scope, Activation Gate et frontières

Charger cette feuille lors de la conception ou de l'audit d'un mécanisme de capture d'abonnés (lead magnet, content upgrade, formulaire, popup, parrainage, concours), d'une logique de segmentation, d'un branchement conditionnel ou d'une vérification légale FR/UE de consentement emailing.

- **Complète sans dupliquer :** `newsletter-components-playbook.md` (contrat technique Astro/Turnstile/jetons DOI), `identity-consent-access-contract.md` (séparation identité/droits/consentement) et `consent-experience.md` (ton chaleureux des bandeaux cookies, distincts de l'opt-in email).
- **Frontière cold-outreach :** la prospection B2B 1-to-1 humaine et manuelle est routée vers `009-sg-marketing gtm` (`direct-acquisition-communities-and-paid-playbook.md`). Tout cold-emailing automatisé, scrapé ou non conforme est **interdit**.
- **Rappel de validation impérative de Diane :** toute modification d'un texte commercial ou vendeur visible (promesse de formulaire, titre de lead magnet, bouton d'inscription, texte de parrainage ou d'email incitatif), même pour un seul mot, exige un prompt de validation explicite montrant l'exact avant/après avant édition.

---

## 1. Segmentation comportementale et Zero-Party Data (Post-Apple MPP)

### Interdiction de segmenter sur les ouvertures email

Sous Apple Mail Privacy Protection (iOS 15+) et la Délibération CNIL n° 2026-042, **il est interdit de déclencher un branchement, un scoring ou un nettoyage uniquement sur `Email ouvert = Oui/Non`**, et interdit de segmenter par appareil/heure/géolocalisation inférés depuis un pixel d'ouverture. Utiliser exclusivement des **signaux humains vérifiés** : clics liens (hors robots de sécurité), réponses directes, choix déclarés (*zero-party*), événements produit/app, achats ou mises à jour de préférences.

### Les 5 axes de segmentation pérennes

| Axe | Exemples d'usage opérationnel | Garde-fou 2026 |
| --- | --- | --- |
| **1. Sujet / intention** | Thème d'article ou ressource téléchargée, lien thématique cliqué. | En santé/addiction, utiliser des **libellés opaques neutres** (jamais de terme médical/addiction en clair dans les URLs analytiques). |
| **2. Stade de cycle de vie** | `Abonné` → `Lead` → `Essai` → `Client` → `Champion` / `Inactif`. | Sortir automatiquement d'un flux d'acquisition dès passage `Client`. |
| **3. Source d'acquisition** | Organique/SEO, blog, YouTube, parrainage, **concours/incentive**. | **Séparer impérativement les cohortes concours/remise des inscrits organiques** pour mesurer la vraie qualité et isoler le risque délivrabilité. |
| **4. Propriétés produit / RFM** | Rôle/besoin déclaré, plan actif, ancienneté, **percentiles RFM calibrés** (ex. top 10–15 % LTV ou `>= 3` achats plutôt que des seuils arbitraires figés). | Minimisation RGPD art. 5.1.c : ne pas exiger de genre/date de naissance complète sans utilité réelle (mois/jour seul si offre anniversaire optionnelle). |
| **5. Fournisseur de messagerie (FAI)** | Tags techniques `Gmail`, `Outlook/Hotmail`, `Yahoo`, `Apple iCloud`, `Orange/Free/SFR/LaPoste`. | Indispensable pour diagnostiquer la délivrabilité et mener un warm-up progressif par FAI. |

### Zero-party data sans friction : le sondage inline 1 clic

- Intégrer dans la page de remerciement ou le premier email une **question unique à 2–3 choix cliquables** (ex. *« Quel est votre objectif prioritaire ce mois-ci ? [A] [B] [C] »*).
- Chaque lien renvoie vers une page réellement adaptée au choix exprimé (**jamais** vers une page de vente générique identique) et enregistre un tag d'intérêt.
- En santé/addiction : **strictement facultatif**, pas de stockage dans un outil publicitaire tiers, pas de qualification diagnostique (RGPD art. 9).

### Orchestration d'automations et taxonomie d'engagement

- **Routeur d'entrée `NEW` vs `OLD` :** un abonné déjà connu qui télécharge une nouvelle ressource saute l'accueil initial et reçoit uniquement la ressource + la piste thématique (évite les doubles bienvenues).
- **Verrou `Is being nurtured` + désinscription croisée :** désinscrire automatiquement des séquences commerciales dès conversion tout en laissant actifs les flux transactionnels/service.
- **États d'engagement mutuellement exclusifs (double automation propre) :** maintenir un seul tag d'état à la fois (`Engaged_0_30d`, `Cooling_31_60d`, `AtRisk_61_90d`, `Sunset_Suppressed`). Tout signal humain vérifié retire les tags d'inactivité et réinitialise le compteur.

---

## 2. Lead Magnets, Content Upgrades et UX Opt-in sans dark pattern

### Cinq motivations légitimes et formats à haute conversion

Les cinq seules raisons saines de laisser son email : (1) affinité éditoriale/communauté, (2) contenu utile, (3) avantage clair (cadeau/échantillon ou remise maîtrisée sans dépendance promo), (4) accès anticipé réel (liste d'attente/bêta), (5) suivi transactionnel (strictement séparé du marketing).

- **Content upgrade contextuel 1:1 (convertit beaucoup mieux qu'un formulaire générique) :** prolonger l'intention exacte de la page lue. Exemple valide : article sur un bilan → checklist imprimable correspondante. Anti-exemple rejeté : modale « recettes grillades » sur un article de conservation du lait d'amande.
- **Formats éprouvés :** checklist, fiche mémo, calculateur/outil gratuit interactif, guide PDF léger, **mini-cours email transparent jour par jour** (programme exact affiché avant inscription), audio mobile (discret pour le bien-être/santé), courte vidéo hébergée, étude/benchmark sourcé.
- **Emplacements sobres recommandés :** bloc intégré dans l'article (inline), barre latérale, **modale 2 étapes déclenchée par clic volontaire**, barre discrète en haut, signature email/bios pointant vers une **URL courte first-party** (`marque.com/guide`, **jamais** `bit.ly` ou `tinyurl` dans un email).
- **Les 7 principes de Conversion-Centered Design :** (1) *Attention* (1 page = 1 objectif), (2) *Context* (promesse identique entre source et formulaire), (3) *Clarity* (bénéfice simple en 3 secondes), (4) *Congruence* (chaque élément soutient l'action), (5) *Credibility* (preuve réelle vérifiée), (6) *Closing* (bouton nommé d'après ce qu'on reçoit, pas *« Envoyer »*), (7) *Continuance* (page de remerciement utile immédiatement).

### Double Opt-In (DOI) fluide et page de remerciement

- **Position ShipGlows :** le **Double Opt-In** est le standard par défaut sur toutes les newsletters et ressources gratuites (preuve RGPD horodatée, blocage bots/fautes de frappe/pièges à spam).
- **Combiner confirmation et livraison (modèle 1 clic sans friction) :** l'email de confirmation reste **strictement transactionnel** (zéro offre commerciale ni upsell dedans), court (3 lignes), bouton contrasté unique *« Confirmer mon adresse et recevoir [Ressource] »*, **URL brute de secours** dessous, et mention rassurante : *« Si vous n'êtes pas à l'origine de cette demande, ignorez simplement cet email. »*
- **Page de remerciement utile :** indiquer le nom exact de l'expéditeur, l'objet à chercher, un éventuel dossier Promotions/Indésirables, et offrir un premier repère utile sans masquer l'étape de confirmation.
- **Champs minimaux :** 1 champ (`Email`) ou max 2 (`Prénom optionnel + Email`), poids visuels `< 80–100 Ko` en WebP/AVIF.

### Les 7 règles d'affichage respectueuses (anti-agacement & SEO)

| Règle | Paramètre sûr 2026 | Interdit |
| --- | --- | --- |
| Contexte URL | Offre adaptée à la catégorie/article exact. | Popup promo générique hors sujet. |
| Temporisation / scroll | Après **40–80 % de scroll**, **30–60 s** de lecture, ou **2e page vue**. | Modale immédiate à **0 seconde** au chargement. |
| Mobile & SEO | Bannière compacte ou inline non bloquant (zéro pénalité interstitiel Google). | Plein écran / *Welcome Mat* bloquant le contenu mobile. |
| Non-collision UI | Un seul widget visible à la fois ; jamais au-dessus du bandeau cookies CMP ni du bouton de support. | Empiler modale + slide-in + barre + chat qui se chevauchent. |
| Fermeture neutre | Croix `×` très lisible et lien neutre *« Non merci »* / *« Plus tard »*. | Confirmshaming (*« Non, je préfère perdre de l'argent »*), croix invisible. |
| Cooldown mémoire | Ne plus réafficher pendant **14 à 30 jours** après fermeture ; masquer aux inscrits connus. | Réafficher à chaque page vue. |
| Rythme/transparence | Afficher sous le bouton : **fréquence exacte + désinscription 1 clic + lien politique de confidentialité**. | Abonnement silencieux, case pré-cochée. |

### Parrainage éthique, concours et co-marketing

- **Parrainage Give-Get sain :** fournir à l'abonné/client un **lien personnel traqué** qu'il partage *lui-même* (ex. *« Offrez X, recevez Y après activation vérifiée »*). **Strictement interdit** de demander des emails d'amis pour leur envoyer une invitation automatique.
- **Jeux-concours (usage prudent) :** lot 100 % spécifique au produit (jamais iPad ni carte cadeau générique qui attire des chasseurs de lots), règlement français conforme, **case marketing séparée et non pré-cochée** (participer ≠ s'abonner), suppression post-tirage des non-opt-in, et **isolement en cohorte `giveaway_AAAAMM` avec sunset rapide à 30 jours** pour les non-cliqueurs.
- **Co-marketing (max 2–4 marques complémentaires) :** privilégier les codes promo croisés ou invitations vers la page d'opt-in propre à chaque partenaire. **Interdit de mutualiser/partager les fichiers emails** sans consentement nommé, séparé et non pré-coché pour chaque marque.

---

## 3. Filtre légal FR/UE 2026 et rejet absolu du cold-emailing non conforme

*Repère opérationnel interne (ne remplace pas un avis juridique formel sur un cas litigieux).*

| Texte / Décision 2026 | Règle opérationnelle obligatoire | Ce qui est bloqué (`[REJECT]`) |
| --- | --- | --- |
| **B2C — `art. L.34-5 CPCE` & RGPD** | Consentement préalable libre, spécifique, éclairé et univoque (case **non pré-cochée**) + journal de preuve (notice/version, source, date, locale, DOI). Exception *soft opt-in* uniquement si : **(1) vente réelle finalisée**, (2) produits/services **analogues** de la même entité, (3) opposition simple et gratuite dès l'achat et à chaque email. | Création de compte, téléchargement gratuit, visite produit ou panier abandonné sans achat traités comme « client ». **CGU/CGV valant opt-in = illégal.** |
| **Bundling ressource gratuite** | Si un lead magnet inclut une inscription newsletter, l'annoncer **en clair avant le clic** (objet, fréquence, désinscription) OU proposer une case newsletter séparée non pré-cochée. | Bouton *« Télécharger le guide »* inscrivant secrètement à des offres commerciales. |
| **Tracking d'ouverture — Délibération CNIL n° 2026-042 (12 mars 2026, JO 14 avril 2026)** | Les pixels d'ouverture sont des traceurs **`art. 82 LIL`** distincts du consentement email. Un **consentement distinct préalable** est requis pour mesurer les ouvertures marketing, stats ou profilage (**y compris B2B et soft opt-in**). Seule exemption étroite : transactionnel demandé ou hygiène technique limitée à la journée sans horodatage fin ni profilage. | Suivi d'ouverture caché par défaut. *Cohérence ShipGlows : le service central CommandGlows / Postmark désactive le tracking d'ouverture et de clic par défaut.* |
| **Décision n° 2026-1210 QPC (25 juin 2026)** | Supprime le *cumul* de sanctions administratives (CNIL/DGCCRF/ARCEP) pour des faits identiques sur `L.34-5` (abrogation différée au 31 oct. 2027). **L'interdiction de la prospection sans consentement reste 100 % en vigueur.** | Ne jamais interpréter cette décision comme un assouplissement. |
| **Conservation — règle CNIL des 3 ans** | Supprimer ou anonymiser les prospects inactifs au plus tard **3 ans après le dernier contact actif émanant d'eux** (clic, réponse, action produit). Une simple ouverture ne réinitialise pas de manière robuste ce délai. | Conserver indéfiniment d'anciens inscrits sans interaction. |
| **Promotions — Omnibus (`art. L.112-1-1`) & `L.121-2`** | Toute réduction annoncée affiche en référence le **prix le plus bas des 30 derniers jours**. Prix/stocks/délais vérifiés uniquement. | Faux prix barrés, faux comptes à rebours, *« stock presque épuisé »* inventé. |
| **Sponsoring & affiliation — Loi 2023-451 & Décret 2025-1137 (1er janv. 2026)** | Mention **« Publicité »** ou **« Collaboration commerciale »** ; contrat écrit dès **1 000 € HT/an** cumulés par annonceur ; mention images retouchées/virtuelles si applicable ; **interdictions sectorielles strictes** (tabac/nicotine, médicaments sur ordonnance, abstention thérapeutique, crypto/finance non agréée, paris hors ANJ, etc.). | Liens affiliés dissimulés, promesses thérapeutiques ou financières non autorisées. |
| **Pixels publicitaires sur LP opt-in (`art. 82 LIL`)** | Consentement symétrique « Tout refuser / Tout accepter » (`consent-experience.md`) avant tout pixel tiers. | Pixel Meta/Google codé en dur tirant avant choix utilisateur. |

### Rejet absolu du cold-emailing non conforme

**Tout ce qui suit est banni de `202-sg-emailing` et des projets ShipGlows :**
- Scraping automatisé d'annuaires ou sites (ex. Resto.be, Goudengids, Tripadvisor, YellowPages via extensions type WebScraper/Scrapebox) : données publiques ≠ libres de prospection (CNIL).
- Séquences cold automatisées de masse (type Mixmax/rotation de 4–5 boîtes pour dépasser les quotas quotidiens).
- Emails sans identité légale claire, sans source de collecte (`RGPD art. 14`) ni lien de désinscription gratuit immédiat.
- Faux parrainages, fausses découvertes personnalisées (`{{Channel}}`), prétexte étudiant ou faux `Re:`/`Fwd:`.
- Upload d'adresses froides ou clients sans consentement explicite vers Meta Custom Audiences ou Google Customer Match.
- **Unique exception encadrée (hors `202-sg-emailing`, routée à `009-sg-marketing gtm`) :** prise de contact B2B **1-to-1 manuelle et humaine**, lien direct avec la fonction professionnelle, adresse pro (jamais `@gmail.com` personnel traité comme B2B), source `art. 14` transparent, opt-out immédiat et 1 relance polie max.

---

## 4. Protection stricte des marques santé et addiction (Claiire, NoCocaine)

- **Données sensibles (`RGPD art. 9`) :** aucune donnée de diagnostic, symptôme, consommation, rechute ou suivi psychologique ne doit transiter par des tags marketing en clair, des paramètres URL analytiques, des pixels publicitaires ou un prestataire non vérifié hors UE sans encadrement strict.
- **Interdiction absolue du *browse abandonment* et du retargeting comportemental santé** (ne jamais écrire *« Nous avons vu que vous consultiez nos pages sur… »*).
- **Zéro gamification / viralité publique :** pas de roue casino, pas de concours « partagez avec 5 amis », pas de classement public. Si recommandation : uniquement un lien privé discret partagé volontairement en 1-to-1.
- **Opt-in minimal et rassurant :** 1 seul champ email, DOI discret et neutre, fréquence modérée annoncée clairement, rappel qu'il ne s'agit pas d'un suivi médical d'urgence, zéro pression commerciale.

---

## 5. Exemples Avant / Après

### Exemple A — Formulaire de capture (lead magnet)

- **Avant (illégal + dark pattern) :** modale à `0 s` couvrant le mobile : *« [✓] Recevoir aussi nos offres partenaires »* + champs Prénom, Nom, Genre, Date de naissance, Code postal + bouton *« Envoyer »* + lien *« Non merci, je préfère rester bloqué »*.
- **Après (conforme et respectueux) :** encart intégré sous le H2 ou modale déclenchée au clic volontaire : *« Recevez la checklist en PDF (et notre lettre du mardi, 1×/sem., désinscription en 1 clic) »* + champ `Email` unique + case facultative **non pré-cochée** si newsletter séparée + bouton *« Recevoir la checklist »* + lien politique de confidentialité + fermeture neutre *« Non merci »*.

### Exemple B — Sondage zero-party (post-MPP)

- **Avant (intrusif / cassé) :** brancher automatiquement vers une séquence commerciale selon que l'utilisateur a *« ouvert 2 emails »* ou visité une page tarifaire sans consentement cookie.
- **Après (fiable et respectueux) :** question unique dans l'email de bienvenue : *« Quel sujet vous est le plus utile maintenant ? (1 clic) : [Démarrer] [Optimiser] [Comparer] »* → redirige vers un guide réel correspondant et pose un tag d'intérêt transparent.

---

## 6. Checklist d'audit capture, segmentation et conformité

- [ ] Base légale vérifiée : opt-in exprès non pré-coché (B2C) OU vente réelle finalisée + produit analogue + opt-out (soft opt-in).
- [ ] Preuve horodatée enregistrée (notice/version, source, date, locale, confirmation DOI).
- [ ] Email DOI strictement transactionnel (zéro offre), URL brute de secours, mention « ignorer si non demandé ».
- [ ] Zéro confirmshaming, zéro roue casino / faux timer, zéro popup à `0 s`, zéro collision avec CMP cookies / chat.
- [ ] Aucun segment, branchement ni nettoyage basé sur les ouvertures email (Apple MPP + CNIL 2026-042).
- [ ] Cohortes concours/incentive isolées des inscrits organiques (sunset 30 j pour non-cliqueurs).
- [ ] Zéro cold-emailing scrapé/automatisé, zéro partage de base co-marketing sans consentement nommé, zéro upload Custom Audience non consenti.
- [ ] Règle `art. 9` santé/addiction vérifiée (zéro browse abandonment, zéro tag sensible en clair, zéro viralité publique).
- [ ] Conservation `<= 3 ans` sur dernier contact **actif** intégrée à la politique de rétention.
- [ ] **Validation explicite de Diane obtenue par prompt avant/après** pour toute modification d'un texte commercial visible (même 1 mot).

## Validation

À lancer hors `#nolocal` après intégration dans `skills/202-sg-emailing/references/` :

```bash
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/segmentation-lead-magnets-and-rgpd-optin-playbook.md
```
