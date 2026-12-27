---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 202-sg-emailing
scope: deliverability-operations-and-hygiene-2026
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/emailing/SKILL.md
  - skills/202-sg-emailing/references/email-deliverability-and-authentication-playbook.md
  - skills/202-sg-emailing/references/postmark-first-platform-standard.md
  - skills/references/email-work-routing.md
depends_on: []
supersedes: []
evidence:
  - "Synthèse 2026-12-27 : Foundr AEM M1/M4 et Return Path (corrigés 2026), Richard Lindner module 07 (07-1 à 07-7), Tugan Bara 10/10-0 et 10-1 (corrigés post-MPP), Lot 05 (exigences Gmail/Yahoo 2024, Microsoft Outlook.com 5 mai 2025, iOS 18.2+ Mail Categories, comparatif ESP FR/UE 2026)."
  - "Vérifications externes 2026 : seuils bulk Gmail/Yahoo/Microsoft (>= 5 000/j, rejet 550 5.7.515, plaintes < 0,10 % / < 0,30 %, RFC 8058 One-Click <= 48 h, SNDS/JMRP, Google Postmaster Tools v2) et CNIL n° 2026-042 / 3 ans actif."
next_review: "2027-06-27"
next_step: "Contrôler les métriques Postmaster/SNDS/bounces et le plan de sunsetting lors de la prochaine revue de délivrabilité."
---

# Opérations de Délivrabilité et Hygiène de Liste (2026)

Direct conditional leaf; it chains to no skill-local sibling references.

## Scope, Activation Gate et délimitation stricte

Charger cette feuille lors d'un **warm-up de domaine/flux, d'un plan d'hygiène ou sunsetting, d'un diagnostic de mise en spam/rebonds/liste noire, d'un contrôle des règles bulk Gmail/Yahoo/Microsoft ou d'une revue KPI délivrabilité post-Apple MPP**.

- **Autorité inchangée (zéro duplication) :** `email-deliverability-and-authentication-playbook.md` conserve la propriété des enregistrements DNS (SPF/DKIM/DMARC RFC 9989–9991) et de l'inventaire des identités. `postmark-first-platform-standard.md` conserve la propriété du routage central CommandGlows / Postmark (tracking désactivé par défaut).
- **Rappel d'autorisation :** aucune mutation DNS, suppression de masse, changement de prestataire ou envoi réel sans autorisation explicite bornée.
- **Rappel impératif de Diane :** toute modification d'un texte visible commercial ou de rétention (email sunset, centre de préférences, message d'adieu ou d'offre de réactivation), **même pour un seul mot**, exige un prompt de validation explicite montrant l'exact avant/après avant édition.

---

## 1. Contrat Bulk Senders 2024–2026 (Gmail, Yahoo, Microsoft)

### Périmètre et socle obligatoire

Appliquer ces règles comme **hygiène standard ShipGlows sur tous les domaines**, même sous le seuil officiel :
- **Seuil expéditeur de masse :** `>= 5 000 messages/jour` vers des comptes personnels (**Gmail** depuis fév. 2024 et **Microsoft Outlook.com / Hotmail / Live / MSN** depuis le **5 mai 2025** — classement permanent chez Gmail/Microsoft ; tout volume commercial significatif chez **Yahoo**).
- **Authentification même sur IP partagée :** SPF valide + DKIM signé (**2048 bits** recommandé) + DMARC publié et aligné avec le domaine visible `From:` (`p=none` minimum, évolution contrôlée vers `p=quarantine` / `p=reject`). *L'ancien conseil « sur IP partagée ça importe peu » est obsolète et dangereux.*
- **Infrastructure transport :** PTR (DNS direct et inverse) cohérent, chiffrement **TLS** actif.
- **Rejet dur Microsoft :** les expéditeurs de masse non conformes subissent un refus SMTP **`550 5.7.515`** (et filtrage/throttling chez Gmail/Yahoo).
- **Désinscription en 1 clic (`RFC 8058`) :** en-têtes `List-Unsubscribe` (HTTPS) + `List-Unsubscribe-Post: List-Unsubscribe=One-Click`, traitement `POST` **<= 48 h** (idéalement immédiat), **sans connexion ni ressaisie d'email ni quiz bloquant**.
- **Taux de plaintes spam :** **cible `< 0,10 %`**, **plafond dur `< 0,30 %`** mesuré *par fournisseur* (pas en moyenne lissée !).
- **Télémétrie officielle obligatoire :** **Google Postmaster Tools v2** (`Feedback-ID`, car Gmail ne fournit pas de FBL par adresse), **Microsoft SNDS / JMRP**, **Yahoo Sender Hub (CFL)** et rapports agrégés DMARC (`rua`).

---

## 2. Protocole de warm-up et discipline d'infrastructure

### Modèle de responsabilité 50/50 et règle IP partagée vs dédiée

- **50 % plateforme / 50 % expéditeur :** aucun outil ne peut compenser une mauvaise hygiène de liste, des plaintes élevées ou des promesses trompeuses.
- **IP partagée vs dédiée (`< 100 000 emails/mois`) :** en dessous de ~100k–200k envois mensuels réguliers, **conserver une IP partagée réputée** (standard Postmark-first) couplée à un **sous-domaine d'envoi authentifié dédié**. Une IP dédiée sous-alimentée échoue son warm-up et pénalise l'arrivée en boîte.
- **Isolation des flux :** séparer **transactionnel** (reçus, accès, confirmations DOI) et **broadcast** (newsletters, annonces) sur des flux/sous-domaines distincts, et isoler les marques indépendantes. La réputation **domaine** prime désormais sur la réputation IP.
- **Permanence stricte :** ne jamais fuir une mauvaise réputation vers un nouveau domaine sans corriger la cause racine. **Interdiction absolue du *snowshoeing*** (rotation d'IP ou de multiples boîtes mail).

### Plan de warm-up progressif (6 paliers sur 4 semaines)

Valable pour un nouveau sous-domaine ou une reprise après pause longue. Démarrer **exclusivement** sur les abonnés les plus engagés (`Engaged_0_30d` : cliqueurs, répondeurs, acheteurs ou utilisateurs actifs récents).

| Palier | Période | Audience ciblée | Condition impérative pour passer au palier suivant |
| --- | --- | --- | --- |
| 1 | Jours 1–3 | Noyau ultra-actif (répondeurs, équipe, utilisateurs récents) — petit volume régulier | Auth 100 % PASS (`SPF/DKIM/DMARC`), bounces `< 1 %`, `0` plainte. |
| 2 | Jours 4–7 | `Engaged_0_30d` (×2 du volume précédent max) | Bounces `< 2 %` (hard `< 0,5 %`), plaintes `< 0,10 %`, `0` blocage `4xx` prolongé. |
| 3 | Semaine 2 | `Engaged_0_30d` complet (×1,5 à ×2 tous les 2–3 envois) | Réputation domaine *High/Medium* stable, CTR cohérent. |
| 4 | Semaine 3 | Extension progressive à `Cooling_31_60d` | Plaintes toujours `< 0,10 %`, aucune dégradation sur Gmail/Outlook/Orange. |
| 5 | Semaine 4 | Extension prudente à `AtRisk_61_90d` (petits lots fractionnés) | Désinscriptions `< 0,5 %`, taux de spam Postmaster `< 0,10 %`. |
| 6 | Régime stable | Cadence régulière lissée (pré-monter progressivement avant un lancement ou pic saisonnier) | Ne jamais doubler brutalement un volume après plusieurs semaines de silence. |

*Stop immédiat :* si plaintes `>= 0,15 %`, hard bounces `>= 1 %` ou rejets `4xx`/`5xx` massifs sur un FAI → **geler le palier**, diagnostiquer ce FAI isolément, ne pas élargir.

---

## 3. Hygiène de liste et sunsetting post-Apple MPP

### Règles de base (prévention à l'entrée et en continu)

- **Double opt-in + Turnstile/honeypot** à la capture : bloque robots, fautes de frappe (`gmal.com`, `test@test.com`) et *list-bombing*.
- **Mise en quarantaine du 1er envoi :** supprimer immédiatement tout `5xx` invalide dès le premier email de confirmation/bienvenue.
- **Éviter les silences de plusieurs mois :** les adresses réelles abandonnées deviennent des **pièges à spam recyclés**. Un contact inactif génère beaucoup plus de plaintes spam qu'un lecteur régulier.

### Fenêtres de sunsetting calibrées sur la cadence (zéro ouverture Apple MPP)

Définir l'inactivité **uniquement par absence de signal humain vérifié** : **0 clic lien (hors bots), 0 réponse, 0 session produit/app, 0 achat, 0 mise à jour de préférence**.

| Cadence de la liste | Alerte / début réengagement | Suppression marketing (*sunset*) |
| --- | --- | --- |
| Quotidienne / très fréquente | 45–60 jours sans signal actif | **60–75 jours** |
| Hebdomadaire (SaaS, e-com, média) | 60–90 jours sans signal actif | **90–120 jours** |
| Bimensuelle / mensuelle | 120–150 jours sans signal actif | **180 jours** |
| Cohorte jeu-concours / incentive isolée | 14–21 jours sans signal actif | **30 jours** |
| **Plafond légal RGPD/CNIL (tous cas)** | Alerte avant échéance | **3 ans max** depuis le dernier contact *actif* |

### Protocole de sunset respectueux (2–3 emails max)

1. **Rappel utile (J0) :** valeur concise + question claire *« Souhaitez-vous continuer à recevoir [Nom] ? »* avec option de **baisser la fréquence** (ex. 1×/mois).
2. **Préavis digne (J+7 à J+10) :** informer simplement que sans clic de confirmation, les envois marketing s'arrêteront automatiquement pour respecter leur boîte de réception (zéro culpabilisation, zéro faux compte à rebours).
3. **Suppression marketing stricte (`Sunset_Suppressed`) :** retirer des broadcasts. **Règle d'or produit : ne jamais couper les emails transactionnels/sécurité d'un client ou titulaire de compte actif.**
4. **Variante santé / addiction (Claiire, NoCocaine) :** privilégier **1 seul email très doux** ou un **sunset silencieux** sans relance ni pression si l'utilisateur s'est éloigné volontairement.

---

## 4. Bounces, pièges à spam, listes noires et placement en boîte

### Triage SMTP : rebond invalide vs *Policy Block*

| Type de réponse | Signification | Action obligatoire |
| --- | --- | --- |
| **`5xx` destinataire invalide** (`550 User unknown`, boîte inexistante) | Adresse morte définitive. | **Suppression permanente dès le 1er échec** (jamais renvoyer). |
| **`5xx`/`4xx` Policy Block / réputation** (throttling, plainte, `550 5.7.515`) | Adresse probablement **valide**, mais expéditeur bloqué/freiné par le FAI. | **Mettre en pause les envois vers ce FAI**, corriger la cause racine (auth/volume/hygiène). **Ne jamais supprimer les abonnés valides.** |
| **`4xx` temporaire** (boîte pleine, erreur passagère) | Échec transitoire. | Réessais bornés ; supprimer uniquement après échecs consécutifs répétés. |

### Pièges à spam et surveillance DNSBL

- **Pièges recyclés** (anciennes vraies adresses) → symptôme d'hygiène/cadence dégradée. **Honeypots vierges** (adresses jamais humaines, scrapées) → symptôme d'acquisition illicite ou sans DOI ; blocage sévère.
- **Outils de contrôle 2026** (remplacent *Email Reach* obsolète) : **MXToolbox**, **Spamhaus Reputation Checker** (`SBL/XBL/CBL/DBL`), **SpamCop** (délistage auto ~24 h après arrêt des plaintes), **URIBL / SURBL**, **Cisco Talos**. Vérifier **domaines ET URLs de redirection**.
- **Règle d'or de délistage :** **corriger intégralement la cause racine AVANT toute demande** (une récidive entraîne un refus permanent).

### Bannières Gmail, hygiène HTML et réalité iOS 18.2+ Mail Categories

- **Triage des bannières Gmail :** *« Similaire à des messages spam »* → contenu / empreinte HTML ; *« Beaucoup de messages de [domaine] sont du spam »* → réputation domaine/IP ; *« Soyez prudent… vol d'informations »* → auth cassée, lien douteux ou mise en forme type phishing.
- **Onglet Promotions & iOS 18.2+ Mail Categories** (*Primary, Transactions, Updates, Promotions*) : le tri automatique sur appareil est normal pour les newsletters commerciales. **Refuser les hacks pour tromper le filtre** ; gagner la confiance via réponses réelles, utilité régulière et séparation transactionnel/marketing.
- **Hygiène contenu minimale :** HTML valide et léger **`< 102 Ko`** (sinon coupure Gmail), bon ratio texte/image (lisible images coupées, jamais un email tout-image), zéro pièce jointe PDF/Word en masse, zéro lien `bit.ly`/`tinyurl`, zéro template tiers recyclé tel quel (empreinte hash partagée).

---

## 5. Tableau de bord KPI délivrabilité post-MPP

### Règle de lecture : ne jamais lire uniquement la moyenne globale

Ventiler systématiquement par **flux** (transactionnel vs broadcast) et par **FAI** : **Gmail, Outlook/Hotmail, Yahoo, Apple iCloud**, et pour les audiences francophones : **Orange, Free, SFR, LaPoste**.

| Métrique | Rôle 2026 | Seuil cible / alerte |
| --- | --- | --- |
| **Accepted Delivery Rate** *(différent de IPR !)* | Fiabilité d'acceptation SMTP | **`>= 98 %`** (bounces totaux `< 2 %`, hard `< 0,5 %`). |
| **Inbox Placement Rate (IPR)** | Arrivée réelle en boîte vs spam | **`>= 90–95 %`** (Postmaster + tests seed réguliers). |
| **Spam Complaint Rate** | Seuil vital Gmail/Yahoo/Microsoft | **`< 0,10 %` cible**, **`0,30 %` plafond dur** (par FAI). |
| **Unsubscribe Rate** | Santé des attentes / cadence | **`< 0,5 %`** par broadcast régulier. |
| **Human CTR** (hors bots sécurité) | Engagement actif post-MPP | Tendance stable ou haussière par segment. |
| **Reply Rate** | Signal positif ISP #1 | Suivre sur bienvenue / questions sincères. |
| **RPR / Conversion / Activation** | Impact produit et business réel | Comparer par cohorte source (organique vs incentive). |
| *Open Rate & CTOR* | **Rétrogradés (diagnostic uniquement)** | Jamais décisionnels (biais Apple MPP + CNIL 2026-042). |

### Ratios diagnostiques critiques

- **Mythe #4 (plaintes cachées) :** un taux de plainte bas peut *masquer* un placement en dossier Spam (les destinataires ne voient pas le message donc ne cliquent pas « Spam ») ; de plus, les FAI pondèrent les plaintes sur leurs seuls utilisateurs actifs. Toujours croiser avec Postmaster + IPR + CTR.
- **`Plaintes > Désinscriptions` :** signal immédiat de désinscription cassée, trop cachée ou pénible → corriger `RFC 8058` et lien visible **immédiatement**.
- ***Disaffection Index*** = `Bounces + Désinscriptions + Plaintes` : suivre son évolution d'envoi en envoi.
- **Taux de clics positifs vs négatifs :** exclure les clics CGV/confidentialité/désinscription du calcul du CTR d'engagement.

### Repère ESP FR/UE 2026 (exception documentée uniquement)

*Rappel : par défaut, tout produit ShipGlows passe par le service central **CommandGlows + Postmark** (`postmark-first-platform-standard.md`). Les repères ci-dessous servent uniquement à évaluer une exception opérateur dûment documentée :*
- **Options FR/UE natives (minimisation transferts hors UE) :** **Brevo** (FR/UE, tarification au volume), **Mailjet / Sinch** (origine FR, serveurs UE, SMTP/API + marketing simple), **MailerLite** (UE Lituanie, UX newsletter sobre), **Systeme.io** (FR, tout-en-un funnels), **Positive User** *(ex-Sarbacane, fusion mai 2026, FR/UE, équipes multicanales)*.
- **Option US à encadrer (`SCCs` + DPA) :** **Klaviyo** (puissant pour e-commerce Shopify important uniquement si le coût au profil actif et le cadre RGPD US sont justifiés).

---

## 6. Exemples Avant / Après

### Exemple A — Chute d'engagement et réputation

- **Avant (mauvaise réaction) :** acheter une IP dédiée, renvoyer à tous les « non-ouvreurs » après 1 h et supprimer les `5xx` de *policy block* Orange → aggrave le blocage et perd des abonnés réels.
- **Après (remédiation saine) :** geler l'élargissement, garder l'IP partagée + sous-domaine authentifié, isoler les `5xx` *policy block* sans supprimer les contacts, vérifier `SPF/DKIM/DMARC/RFC 8058` et liens, reprendre uniquement sur `Engaged_0_30d` (clics/réponses/achats) en invitant une réponse simple avant d'élargir.

### Exemple B — Nettoyage de liste

- **Avant (cassé 2026) :** supprimer après 4 semaines sans *ouverture* (coupe des clients fidèles Apple Mail qui bloquent les pixels et détruit l'historique).
- **Après (conforme 2026) :** maintenir les tags d'engagement sur clics/réponses/sessions produit/achats, appliquer le délai `90 j` (hebdo), envoyer 1–2 emails clairs avec choix `1×/mois`, supprimer uniquement du **marketing** (`Sunset_Suppressed`), tout en conservant le transactionnel client et le plafond légal CNIL de 3 ans.

---

## 7. Checklist opérationnelle délivrabilité 2026

- [ ] SPF + DKIM (2048 bits) + DMARC aligné + PTR + TLS vérifiés sur messages **reçus**.
- [ ] `List-Unsubscribe` + `List-Unsubscribe-Post: List-Unsubscribe=One-Click` (`RFC 8058`) actifs et traités `<= 48 h`.
- [ ] Supervision active : Google Postmaster Tools v2, Microsoft SNDS/JMRP, Yahoo Sender Hub, rapports `rua` et FAI FR (Orange/Free/SFR/LaPoste).
- [ ] Plaintes `< 0,10 %` cible (`< 0,30 %` dur), bounces `< 2 %` (hard `< 0,5 %`), HTML `< 102 Ko`, zéro `bit.ly`.
- [ ] IP partagée + sous-domaine isolé si `< 100k/mois` ; flux transactionnel et broadcast strictement séparés.
- [ ] Plan de warm-up 6 paliers prêt pour tout nouveau sous-domaine ou reprise après pause.
- [ ] Sunsetting basé **uniquement sur signaux actifs humains** (jamais ouvertures Apple MPP), avec préservation du transactionnel et respect du plafond CNIL 3 ans.
- [ ] Aucun email sunset/préférences commercial modifié sans **validation explicite avant/après de Diane**.

## Validation

À lancer hors `#nolocal` après intégration dans `skills/202-sg-emailing/references/` :

```bash
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/deliverability-operations-and-hygiene-2026-playbook.md
```
