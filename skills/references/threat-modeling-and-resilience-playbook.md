---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: threat-modeling-and-serverless-resilience
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/010-sg-technical/SKILL.md
  - skills/400-sg-audit/SKILL.md
  - skills/references/owasp-application-security-awareness.md
  - skills/references/sla-slo-sli-quality-gates.md
  - skills/references/progressive-clarity-and-agency-contract.md
  - skills/references/adversarial-code-review-playbook.md
depends_on: []
supersedes: []
evidence:
  - "[SRC] Cybersécurité et gouvernance pour les leaders (Risques.xlsx + 9 MP4s), Conduisez un test d'intrusion (1c1/1c2/3c2/3c4), Optimisez microservices (p2c1), Cloud Functions Master Course (8 MP4s), Lynda Serverless (5 MP4s), Docker\La plateforme Docker (121/131/132), Splunk (2/01-02, 13/01-06), Banfield Slowloris (83-85)."
  - "[2026-BASELINE] NIST CSF 2.0 (Govern/C-SCRM), ISO/IEC 27001:2022, RGPD Art. 25/32/33-34, NIS2, EU Cyber Resilience Act (CRA), AI Act, resilience patterns (backoff+jitter, circuit breaker, bulkheads) where Drive videos were corrupt or timed out."
next_review: "2027-06-27"
next_step: "Brancher en feuille conditionnelle selon 99-integration-manifest.md lors d'un lot autorisé."
---

# Playbook — Threat Modeling Rapide, Résilience Serverless & Réponse à Incident (2026)

> **Contrat de couche :** Feuille conditionnelle directe (`direct conditional leaf`) ; **ne charge aucune feuille sœur**.
> **Règle d'approbation Diane :** toute modification d'un **texte commercial visible** (page de vente, bannière offre, CGV, promesse sécurité marketing, microcopie commerciale dans un paywall/écran d'auth) exige **sa validation explicite par prompt intégré avant édition**.

## When To Load / Activation Gate

Charger cette feuille uniquement lorsque la tâche conçoit, modifie ou audite :

- une nouvelle fonctionnalité touchant l'authentification, la facturation, les quotas payants, l'IA/LLM, les données personnelles ou les **données de santé / addiction** ;
- un endpoint serverless (Vercel Function, Convex Action/Mutation/HTTP Action, FastAPI worker), un webhook, un déclencheur asynchrone ou un appel API payant (LLM, SMS, e-mail, OCR, média) ;
- un changement d'architecture, une revue de résilience/SLA, un incident de sécurité ou une évaluation de conformité **RGPD / NIS2 / CRA / AI Act**.

Ne pas charger pour une retouche CSS/copie pure ou un correctif local sans surface de risque.

---

## 1. Threat Modeling rapide ShipGlows (Protocole 15 minutes)

Issu de `[SRC]` *Risques.xlsx* + *Cybersécurité et gouvernance* (`02`–`07`, `11`, `12`, `20`), recalibré `[2026-BASELINE]` **NIST CSF 2.0 (`Govern`) + OWASP Top 10:2025 / API 2023 / LLM 2025**.

### 1.1 Classification des actifs (4 niveaux CIA / sensibilité)

| Niveau | Exemples ShipGlows | Disponibilité (RTO cible) | Intégrité | Confidentialité |
|---|---|---|---|---|
| **T0 — Public** | Pages marketing Astro, articles publiés, documentation publique | 4–24h (Modérée) | Détection + correction | Publique |
| **T1 — Interne** | Configs CI, métriques anonymisées, schémas techniques non secrets | 4–24h (Modérée) | Détection + correction | Interne |
| **T2 — Confidentiel / PII** | Comptes utilisateurs, e-mails, facturation, exports, préférences | 2–4h (Élevée) | Détection + correction stricte (journal immuable) | Restreint (RLS / authZ + chiffrement) |
| **T3 — Critique / Art. 9 RGPD & Secrets** | **Marques santé / addiction** (données sensibles), clés API/BYOK, jetons OAuth/session, ledger d'entitlements, sauvegardes état | `< 2h` (Critique) | Zéro altération + preuve d'intégrité / signature | Strictement confidentiel (chiffrement applicatif/KMS, zéro tracker, `no-referrer`, rétention minimale) |

> **Nuance d'intégrité `[SRC]` :** distinguer les actifs exigeant *détection + correction* (facturation, solde de quotas, logique produit) de ceux exigeant *détection seule + rejet* (mises à jour signées, paquets, webhooks dont la signature échoue).

### 1.2 Déroulé en 5 étapes (15 minutes max)

1. **Actifs & enjeu dual (3 min) :** lister les actifs T2/T3 touchés et évaluer **à la fois** (a) le risque entreprise (panne, fraude, facture, réputation) et (b) le **risque pour les personnes concernées** (divulgation, profilage, préjudice santé/addiction — `[SRC]` RGPD).
2. **Frontières de confiance (3 min) :** tracer chaque franchissement (navigateur/Flutter/extension WXT → Vercel Edge → Convex / Supabase → FastAPI / worker → APIs tierces payantes / MCP local / stockage).
3. **Scénarios STRIDE-lite + Abus & Cost-DoS (5 min) :** passer rapidement : *Spoofing* (usurpation d'identité/webhook), *Tampering* (prix/rôle/état client), *Repudiation* (absence d'audit append-only), *Information Disclosure* (fuite cross-tenant, export, logs), *Denial of Service / Wallet* (Slowloris, boucle `onUpdate`, spam SMS/LLM), *Elevation of Privilege* (IDOR, `SECURITY DEFINER`, admin XSS, injection de prompt MCP/LLM). Ajouter deux vecteurs clés `[SRC]` : **deepfake voix/imposture dirigeant** (zéro contournement MFA "exception patron") et **chaîne email pro compromis → reset SaaS → suppression des mails**.
4. **Décision de traitement (2 min) :** pour chaque risque au-dessus du seuil d'appétence approuvé par Diane, choisir exactement **Atténuer** | **Transférer** (prestataire/assurance) | **Accepter** (trace écrite + échéance) | **Éviter** (supprimer la fonctionnalité risquée).
5. **Preuves attendues (2 min) :** rattacher chaque mitigation à une preuve vérifiable (test 2 comptes, test de charge/timeout, capture d'en-têtes, inventaire RLS/fonctions publiques, alerte Sentry).

### 1.3 Gouvernance légère alignée 2026 `[SRC → 2026-BASELINE]`

- **NIST CSF 2.0 :** toujours démarrer par **Govern (GV)** (qui décide d'accepter un risque ? quels fournisseurs/sous-traitants ?), puis *Protect / Detect / Respond / Recover*.
- **ISO/IEC 27001:2022 :** pas de SMSI "papier" ; vérifier le **périmètre exact** et la **validité annuelle** des certificats SOC 2 / ISO 27001:2022 des sous-traitants critiques (Vercel, Convex, Supabase, Stripe, Postmark, Clerk).
- **Loi / mandat avant test actif (`[SRC]` Code pénal Art. 323-1+) :** zéro scan ou test d'intrusion actif (même interne ou prestataire) sans **mandat écrit / RoE** précisant périmètre in/out, autorisation AUP hébergeur, fenêtre et contact d'arrêt d'urgence.

---

## 2. Résilience Serverless, API & Prévention du Cost-DoS (2026)

### 2.1 Garde-fous d'exécution & défense anti-Slowloris

- **Passerelle unique en bordure (`[SRC]` `p2c1`) :** ne jamais exposer directement `uvicorn`/FastAPI ou des services internes sur Internet ; passer par la bordure (Vercel Edge / Cloudflare / reverse proxy async) qui tamponne les en-têtes/corps complets avant d'atteindre les workers.
- **Timeouts stricts (`[SRC]` Banfield `83–85` + `[2026-BASELINE]`) :**
  - En-têtes HTTP : `5–10 s` ; corps HTTP : `10–15 s` ; keepalive : `15 s`.
  - Appels sortants (`fetch`/`httpx`) : `connect <= 3 s`, `read <= 10 s`, timeout global borné.
  - Plafonds de taille de corps (`Content-Length` max + streaming borné -> `413`), profondeur JSON bornée, limites de flux HTTP/2/HTTP/3 (protection *Rapid Reset*).
- **Retries bornés + Backoff exponentiel + Full Jitter `[2026-BASELINE]` :**
  - Réessayer **uniquement** les opérations **idempotentes** (avec `idempotency_key` ou GET/PUT sûrs) sur erreurs transitoires (`429`, `502`, `503`, `504`, reset réseau).
  - Jamais plus de 3 tentatives, respect de `Retry-After`, délai aléatoire (`random(0, min(cap, base * 2^attempt))`) pour éviter les *thundering herds*.
- **Circuit Breaker & Bulkheads `[2026-BASELINE]` :** isoler les dépendances lentes ou payantes (LLM, OCR, e-mail, paiement) via sémaphore/file bornée ; ouvrir le disjoncteur après seuil d'échec glissant et servir une dégradation honnête au lieu de saturer toute l'app.
- **Throttling glissant plutôt que ban IP permanent (`[SRC]` Banfield `83`) :** les utilisateurs légitimes partagent des IPs (NAT, CGNAT, mobile). Appliquer fenêtres glissantes par identité + IP + plafond global journalier et challenges anti-bot (Turnstile).

### 2.2 Pièges critiques Serverless (`[SRC]` `Cloud Functions` + `Lynda Serverless`)

1. **Mythe "serverless = capacité infinie" :** l'auto-scaling transforme un flood ou une boucle buguée en **Denial of Wallet (Cost-DoS)** ; toujours configurer des plafonds budgétaires, alertes de dépense et quotas serveur.
2. **Boucle infinie de déclenchement (`onUpdate` / même bucket) :**
   - Une mutation/trigger qui réécrit le document déclencheur ou envoie une image redimensionnée dans le **même bucket** crée une récursion facturée à l'infini.
   - **Règle :** séparer stockage `original` vs `thumbnail` (ou champ `kind` + `processingStatus: pending -> processing -> done`), comparer les champs précis avant planification (`if (prev.score === next.score) return`), ajouter un compteur `depth` et une clé d'idempotence en index unique.
3. **État mutable en portée module :** réutiliser uniquement les clients/pools *immuables* au niveau module ; **jamais** d'utilisateur courant, de token ou de cache non cloisonné par tenant (fuite cross-tenant sur instance chaude).
4. **Promesses non `await`ées :** sur Vercel/Convex/workers, toute écriture d'audit non attendue est figée ou perdue à la fin de l'exécution (`await` ou `waitUntil` avec capture d'erreur).
5. **Piège `/tmp` & images :** `/tmp` consomme de la RAM et persiste entre invocations chaudes. Toujours nettoyer dans `finally`, générer un nom UUID (jamais `file.filename`), utiliser une lib mémoire-sûre (`sharp`, Pillow avec `MAX_IMAGE_PIXELS`) plutôt qu'un shell `ImageMagick`.
6. **Tests contre la production interdits :** jamais de tests unitaires/d'intégration écrivant dans la base ou l'API SMS/e-mail de prod (`[SRC]` `testing background functions`). Pipeline obligatoire : tests unitaires isolés (mocks) → perf/sécurité → staging dédié → prod.
7. **Endpoints de santé protégés (`[SRC]` `p2c1`, `Docker 121`) :** `/healthz` public minimal (`200`/`503` seulement, timeout court, zéro version/env/stack) ; diagnostics/métriques/docs FastAPI (`/docs`, `/openapi.json`) fermés ou authentifiés en prod.
8. **Quorum & rollback immuable (`[SRC]` `Docker 121, 131`) :** nombres impairs de réplicas consensus (3/5), `FailureAction: pause` sur mise à jour en échec, rollback vers version/digest précédent épinglé.

### 2.3 Matrice Fail-Closed vs Fail-Soft

| Domaine / Décision | Comportement en erreur / timeout / absence de config | Justification |
|---|---|---|
| Auth, JWT, session, OAuth `state`, webhook HMAC | **Fail-Closed (Refuser `401`/`403`)** | Aucune faille de contournement en cas de panne fournisseur |
| App-lock / PIN / Biométrie / Keystore / DPAPI | **Fail-Closed (Rester verrouillé / ré-authentifier)** | Empêche le déverrouillage silencieux sur exception OS |
| Entitlements, quotas payants, API IA/SMS/email | **Fail-Closed (Refuser avant appel amont)** | Protège revenus & budget Cost-DoS |
| Confinement de chemin MCP / CLI / reparse-point | **Fail-Closed (Rejeter)** | Bloque toute traversée hors racine |
| Analytics facultatives, recommandations non critiques | **Fail-Soft (Dégradation propre sans blocage)** | Maintient l'expérience utilisateur principale |
| Affichage de statut / message d'erreur utilisateur | **Honnête & récupérable** (sans prétendre que la sauvegarde a réussi) | Respecte `progressive-clarity-and-agency-contract.md` |

---

## 3. Télémétrie d'anomalie & Réponse à Incident (RGPD 72h)

### 3.1 Les 6 primitives d'anomalie (Sentry / Logs structurés JSON)

Adaptées de `[SRC]` *Splunk 2/01–02, 13/01–06* sans verrouillage plateforme :

Enveloppe JSON standard (minimisée RGPD, **zéro secret/token/PII brute**) :
`{ ts, event, outcome, status_code, route, actor_id, tenant_id, ip_hash, bytes_out, cost_units, latency_ms, release, trace_id }`

1. **`count(event="auth.failed")`** par route/fenêtre → brute force / panne auth.
2. **`count(actor_id) / count(*)`** sur routes authentifiées → chute brutale = middleware cassé ou bypass !
3. **`dc(ip)` par `actor_id`** (credential stuffing), **`dc(actor_id)` par `ip`** (password spraying), **`dc(route)` par `ip`** (énumération), **`dc(tenant_id)` par issue Sentry** (rayon d'explosion multi-locataires).
4. **`sum` / `avg`** sur `bytes_out` et `cost_units` (types numériques vérifiés !) par `actor_id`/`tenant_id` → exfiltration, scraping ou Cost-DoS LLM/SMS.
5. **`values(route)`** vs `list(...)` → séquences d'actions anormales sans saturation de logs.
6. **Corrélation par `release` (`deploy_sha`)** → pic d'erreurs après déploiement = rollback rapide en < 5 min.

Toujours associer **règles d'alerte + déduplication** (`[SRC]` *"trop d'événements tuent l'événement"*), **agrégation TLS** (Syslog-TLS `6514` / drains HTTPS) et **ordre de volatilité forensique** (`[SRC]` Wireshark `05.2`) : mémoire/sockets actifs → logs proxy/edge → disque → empreinte **SHA-256** immédiate + stockage append-only/WORM.

### 3.2 Runbook Incident & Horloge RGPD Art. 33–34

| Fenêtre | Actions obligatoires | Propriétaire |
|---|---|---|
| **T+0 (Détection & Confinement)** | Activer kill-switch (révoquer clé/jeton, couper route ou quota payant, bloquer compte compromis), préserver le périmètre sans écraser les preuves volatiles. | Ingénierie / Ops |
| **T+1h (Preuves & Évaluation)** | Exporter journaux ciblés (rédigés / sans secrets bruts), calculer SHA-256 de l'archive de preuve, déterminer si des données personnelles (T2) ou **santé/addiction (T3 Art. 9)** sont exposées. | `010-sg-technical` / `405-sg-prod` |
| **T+24h (Éradication & Rotation)** | Corriger la cause racine, tourner tous secrets potentiellement exposés, invalider sessions concernées, préparer re-test négatif + communication sobre (zéro alarme dramatisée). | `106-sg-fix` + Diane |
| **T+72h (Conformité RGPD / CRA)** | **Art. 33 RGPD :** notifier la CNIL sous **72 heures** si risque pour les droits et libertés. **Art. 34 RGPD :** informer les personnes concernées sans délai si risque élevé (particulièrement critique pour données santé/addiction). Documenter le post-mortem et les **écarts de détection** (alertes absentes). | Diane (DPO / direction) |

---

## 4. Exemples Avant / Après

### 4.1 Boucle récursive & Cost-DoS (Convex / Vercel)

- **Avant (dangereux) :**
  ```ts
  // Mutation qui replanifie aveuglément une action modifiant le même doc, sans auth ni quota
  export const sendSmsAndLog = mutation({
    args: { userId: v.string(), phone: v.string(), message: v.string() },
    handler: async (ctx, args) => {
      await ctx.db.insert("smsLogs", args);
      await ctx.scheduler.runAfter(0, api.sms.deliver, args); // public + message libre = phishing & Cost-DoS!
    },
  });
  ```
- **Après (défensif 2026) :**
  ```ts
  export const requestOtpSms = mutation({
    args: { idempotencyKey: v.string() },
    handler: async (ctx, args) => {
      const identity = await ctx.auth.getUserIdentity();
      if (!identity) throw new ConvexError("UNAUTHENTICATED"); // fail-closed
      const dup = await ctx.db
        .query("smsOutbox")
        .withIndex("by_idempotency", (q) => q.eq("key", args.idempotencyKey))
        .unique();
      if (dup) return dup._id; // idempotent
      // Réservation atomique OCC du quota journalier + numéro vérifié côté serveur + gabarit fixe
      const quotaOk = await reserveDailySmsQuota(ctx, identity.tokenIdentifier);
      if (!quotaOk) throw new ConvexError("QUOTA_EXCEEDED");
      const jobId = await ctx.db.insert("smsOutbox", {
        ownerId: identity.tokenIdentifier, key: args.idempotencyKey, status: "pending", template: "otp_v1",
      });
      await ctx.scheduler.runAfter(0, internal.sms.deliverInternal, { jobId }); // internalAction uniquement
      return jobId;
    },
  });
  ```

### 4.2 Timeouts & Uploads `/tmp` (Python / FastAPI)

- **Avant :** `data = await file.read()` (illimité → OOM), `open(f"/tmp/{file.filename}", "wb")`, `subprocess.run(["convert", ...], shell=True)`, `httpx.get(url)` sans timeout.
- **Après :** lecture en streaming avec plafond d'octets (`413`), nom `uuid4()` dans `tempfile.TemporaryDirectory()` (nettoyage garanti), Pillow avec `Image.MAX_IMAGE_PIXELS` fixé, `httpx.Timeout(connect=3.0, read=10.0)` + `limits` / sémaphore de concurrence.

---

## 5. Grille d'audit rapide — Threat Modeling & Résilience

| Contrôle | Statut (`Pass / Gap / N/A`) | Preuve exigée | Priorité si Gap |
|---|---|---|---|
| Registre actifs T0–T3 + risque personne concernée (RGPD) | | Tableau daté, RTO défini, propriétaire nommé | P1 |
| Déclencheurs/schedulers protégés contre boucle infinie | | Inspection code + test idempotence doublon | P0/P1 |
| Quotas & réservations atomiques avant tout appel payant (LLM/SMS/e-mail) | | Test dépassement / identité non vérifiée bloquée avant appel | P0 |
| Timeouts bordure/sortants (`<=15s`) + plafonds taille/profondeur | | Config proxy/Vercel/FastAPI capturée | P1 |
| État module strictement immuable + `await`/`waitUntil` complets | | Revue code routes/workers | P1 |
| `/healthz` minimal + `/docs` & diagnostics protégés en prod | | Requête HTTP prod sans auth | P1 |
| Alertes Sentry actives (échecs auth, `actor_id` manquant, `dc`, `cost_units`, `release`) | | Capture règles d'alerte + test de rédaction PII | P1 |
| Runbook incident T+0→T+72h CNIL/Art. 33–34 testé à sec | | Fiche contacts + évaluation Art. 9 santé/addiction | P1 |

---

## 6. Filtres légaux FR/UE 2026, Éthique & Protection Santé / Addiction

- **RGPD (Art. 5, 9, 25, 32, 33–34) :** minimisation stricte des logs et payloads, *Privacy by Design* dès l'étape 1 du threat model, chiffrement + pseudonymisation, notification CNIL 72h et personnes concernées si risque élevé.
- **NIS2 & EU CRA (2026–2027) :** gestion continue des vulnérabilités, inventaire fournisseurs/actifs, continuité/rollback, signalement structuré des incidents de sécurité majeurs.
- **AI Act (2026) :** pour toute fonctionnalité IA, documenter le niveau de risque, limiter les actions autonomes destructrices, tracer les garde-fous et la transparence utilisateur.
- **Zéro dark pattern (`progressive-clarity-and-agency-contract.md`) :** un avertissement sécurité ou d'indisponibilité explique sobrement *état → conséquence → option valide → récupération*. Jamais de peur fabriquée, d'urgence commerciale déguisée en alerte technique ou de friction trompeuse pour supprimer/exporter ses données.
- **Protection stricte des marques santé / addiction :** tout actif de ces marques relève au minimum de **T3 (Art. 9 RGPD)** : isolement strict, **zéro tracker/pixel/retargeting tiers**, `Referrer-Policy: no-referrer`, aucune donnée sensible dans les messages d'erreur, notifications push discrètes (ne jamais afficher un motif intime sur écran verrouillé), et **zéro urgence commerciale ou pression émotionnelle**.
- **Règle impérative de Diane :** toute modification d'un **texte commercial visible** (bannière, page de vente, promesse sécurité/confidentialité marketing, texte d'offre/CGV ou microcopie commerciale liée à un incident/quota/paywall) exige **la validation explicite de Diane par prompt intégré avant toute édition**.
