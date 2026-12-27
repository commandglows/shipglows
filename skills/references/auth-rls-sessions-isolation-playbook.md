---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 109-sg-auth-debug
scope: auth-rls-sessions-and-multi-tenant-isolation
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/109-sg-auth-debug/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/references/supabase-auth.md
  - skills/references/supabase-db.md
  - skills/references/supabase-storage.md
  - skills/references/identity-consent-access-contract.md
  - skills/references/product-entitlement-ledger-and-authorization.md
  - skills/references/owasp-stack-vulnerability-class-checklist.md
depends_on: []
supersedes: []
evidence:
  - "[SRC] Clavis Apostila (sessions/authZ/CSRF), Heath Adams (02.2/03 lockout DoS & session fixation), Udemy Bug Bounty (14 AuthZ, 53 parité export), Complete SQL Mastery (15/01+03, PDFs Vidly/Flight, .sql/.vtt), Firestore Queries (8 MP4s ACL/RBAC/duplication/cardinality/indexes/aggregation), Intro MongoDB (11 .srt index/pagination/operator injection), OpenShift (4/02, 6/01-05)."
  - "[2026-BASELINE] NIST SP 800-63B-4, WebAuthn L3 / Passkeys (signCount=0), RSA-3072 transition Clerk (4 Ko cookie), Postgres 15+ security_invoker & initPlan RLS, Convex Serializable OCC."
next_review: "2027-06-27"
next_step: "Brancher en feuille conditionnelle selon 99-integration-manifest.md lors d'un lot autorisé."
---

# Playbook — Authentification, Sessions, RLS & Isolation Multi-Locataires (2026)

> **Contrat de couche :** Feuille conditionnelle directe (`direct conditional leaf`) ; **ne charge aucune feuille sœur**.
> **Règle d'approbation Diane :** toute modification d'un **texte commercial visible** (parcours de vente/upgrade, écran de choix de formule, texte commercial sur page d'inscription/connexion/paywall, CGV ou promesses de confidentialité publiques) exige **sa validation explicite par prompt intégré avant édition**.

## When To Load / Activation Gate

Charger cette feuille lorsque le travail conçoit, dépanne ou audite :

- l'authentification Clerk (`@clerk/astro`, `shipglows_clerk_auth` Flutter, JWT vers Convex/FastAPI), OAuth/OIDC+PKCE, WebAuthn/Passkeys, cookies ou réinitialisation de mot de passe ;
- le contrôle d'accès multi-locataires (`orgId`/`tenantId`), les fonctions publiques Convex (`v.id(...)`), les politiques RLS/vues/`SECURITY DEFINER` Postgres (exception Supabase), ou la parité d'autorisation sur exports (CSV/PDF/JSON) ;
- les courses critiques (quotas, coupons, crédits, sièges, doubles achats) ou le cycle de vie de suppression/révocation de compte.

Ne pas charger pour un audit purement CSS/SEO/éditorial ou un outil CLI sans identité ni données multi-utilisateurs.

---

## 1. Identité, Sessions, WebAuthn & Mots de passe (2026)

### 1.1 Invariants Auth ShipGlows (Clerk, OIDC/PKCE, FastAPI, Flutter)

- **Identité canonique :** mapper l'utilisateur sur `issuer + subject` (`identity.tokenIdentifier` dans Convex), **jamais** sur un e-mail mutable ni un `userId` fourni par le client (`identity-consent-access-contract.md`).
- **OIDC Authorization Code + PKCE (`S256`) :** `state` cryptographique vérifié (+ `nonce` si applicable), liste blanche stricte d'URL de redirection (zéro wildcard en prod), retour post-login limité aux chemins relatifs.
- **Vérification JWT stricte côté serveur :** algorithme épinglé (rejeter `none` et confusion `RS256↔HS256`), `iss`, `aud`, `exp`, `nbf`, via JWKS officiel. **Alerte transition RSA-3072 (Déc. 2026, `clerk.md`) :** tokens rallongés de ~170 caractères → surveiller le **plafond cookie 4 Ko** si claims custom volumineux ; pré-déployer la double clé si `jwtKey` épinglé.
- **Cycle de vie de session (`[SRC]` Clavis + Heath Adams `03`) :**
  - identifiants opaques >= 128 bits CSPRNG ; **rotation d'ID de session à la connexion et à tout changement de rôle** (anti session fixation) ;
  - cookies **`__Host-` + `Secure; HttpOnly; SameSite=Lax|Strict`** (RFC 6265bis, jamais dans l'URL ni les logs) ;
  - déconnexion **immédiate sans boîte de confirmation** (`[SRC]` empêche de fermer l'onglet en laissant la session ouverte) + révocation serveur ;
  - jetons API / agent / MCP longue durée : **hachés en base uniquement**, comparés en temps constant, vérifiés contre **compte actif + abonnement actif** à chaque requête, révoqués immédiatement sur annulation/remboursement/suppression.
- **Récupération, anti-énumération & anti-Lockout DoS (`[SRC]` Heath Adams `03` + `[2026-BASELINE]`) :**
  - erreurs, statuts HTTP et temps de réponse **uniformes** entre compte inexistant et mauvais mot de passe (login, signup, reset) ;
  - **interdit de combiner énumération + verrouillage permanent manuel** (= DoS permettant de bloquer tous les comptes). Utiliser **rate-limiting progressif + backoff exponentiel + MFA/Turnstile** ;
  - prévenir **l'ancienne adresse e-mail** lors d'une demande de changement d'e-mail ; jetons reset à usage unique, TTL court, hachés au repos.

### 1.2 WebAuthn / Passkeys & Mots de passe (NIST SP 800-63B-4)

- **Priorité aux Passkeys / WebAuthn L3** pour comptes admin/fondatrice et MFA résistante au phishing (`[2026-BASELINE]`) :
  - vérifier côté serveur : `challenge` (CSPRNG, usage unique, TTL court), `origin` et `rpIdHash` exacts, `UP` (User Present), `UV` (User Verified pour MFA/action sensible) ;
  - **piège critique 2026 :** ne **pas** rejeter les passkeys synchronisées (iCloud/Google/1Password) qui conservent `signCount = 0` ; s'appuyer sur le drapeau de backup state et la politique fournisseur ;
  - ne jamais rétrograder silencieusement la récupération de compte vers SMS ou e-mail seul sans vérification renforcée.
- **Mots de passe (si gérés hors Clerk/Supabase, ex. outil interne) :** **Argon2id** (RFC 9106, `m >= 19 MiB`, `t >= 2`, `p = 1`) ou `scrypt`, sel CSPRNG >= 128 bits unique + pepper serveur optionnel ; longueur >= 15 car. (mono-facteur) ou >= 8 avec MFA ; **phrases secrètes & espaces autorisés** ; **zéro rotation périodique forcée** ; **zéro règle de composition arbitraire** ; contrôle contre fuites connues (HIBP k-anonymity). **Conserver `autocomplete="current-password"` / `"new-password"`** (corrige le conseil dépassé `autocomplete="off"`).
- **Normalisation URL & contournement middleware :** bloquer `X-HTTP-Method-Override`, normaliser trailing slash, `%2f`, `..` et casse avant contrôle d'accès ; ne jamais dépendre uniquement d'un middleware contourné par des pages pré-rendues.

---

## 2. Convex — Isolation Multi-Locataires, ACL/RBAC & OCC

Patterns issus de `[SRC]` *Firestore Queries* (traduits sans verrouillage Firebase) + *Intro MongoDB* + invariants ShipGlows Convex :

1. **Séparation stricte des tables (zéro lecture partielle en DB document) :**
   - `publicProfiles` (handle, avatar public) · `usersPrivate` (e-mail, téléphone, préférences) · `accountsInternal` (flags internes, IDs facturation, tokens) — accessibles uniquement via `internalQuery`/`internalMutation`.
   - **Jamais `return doc`** depuis une query publique : toujours projeter explicitement les champs autorisés (DTO).
2. **Contrôle ACL / RBAC en direct à chaque fonction publique :**
   - Débuter chaque `query`/`mutation`/`action` non publique par `const identity = await ctx.auth.getUserIdentity(); if (!identity) throw new ConvexError("UNAUTHENTICATED");`.
   - Vérifier l'appartenance **en base** via table indexée `memberships` (`by_org_and_user`), pas via un claim JWT potentiellement périmé ni un argument `args.orgId`/`args.userId` non vérifié.
   - ACL embarqué dans le doc : acceptable uniquement si cardinalité **strictement bornée (< ~20 collaborateurs)** et mutée par un owner vérifié ; au-delà → table de jonction (`resourceAccess`) avec index composés `(resourceId, userId)` et `(userId, resourceId)`.
3. **Zéro miroir mutable d'autorisation (`[SRC]` `duplication.mp4`) :**
   - Ne dupliquer que des **instantanés immuables** (`unitPriceCentsAtOrder`, `displayNameAtPost`).
   - **Interdit** de dénormaliser `isAdmin`, `orgRole`, `planTier`, `suspended` ou `memberIds` sur des documents enfants : en cas de révocation ou d'échec partiel, l'utilisateur révoqué garde l'accès ! (Les miroirs d'accès requis pour DB côté client doivent avoir un TTL strict et échouer *fermé* si périmés.)
4. **Concurrence OCC en une seule mutation :**
   - Vérifier auth + quota/solde/unicité **ET** écrire/décrémenter **dans la même `mutation`** (OCC sérialisable Convex). Ne **jamais** lire dans une `query`/`action` puis écrire dans une `mutation` séparée (race condition de double-dépense).
   - Pas de compteurs asynchrones (`scheduler`) pour bloquer un quota financier ou une limite de sécurité.
5. **Cardinalité, indexation, Cost-DoS & suppressions en cascade :**
   - Table enfant dédiée dès que 1-vers-N peut dépasser ~20–50 éléments (évite limite doc 1 MiB et conflits OCC).
   - Index composés déclarés en amont dans `schema.ts` avec `orgId`/`tenantId` en première clé ; **bannir `.filter()`** sur grosses collections et **bannir `.collect()` sans borne** côté utilisateur (utiliser `.withIndex(...).take(MAX)` ou `.paginate()` avec `numItems` plafonné serveur).
   - Validateurs `v.*` stricts (zéro `v.any()`), zéro mass-assignment (`ctx.db.patch(id, args)`), zéro JSON d'opérateurs arbitraires transmis par le client.
   - **Pas de `ON DELETE CASCADE` automatique en DB document :** supprimer ou bloquer explicitement les enfants/orphelins dans la mutation.

---

## 3. Supabase / Postgres — RLS, SQL défensif & ACID (Stack d'exception uniquement)

> **Rappel :** Convex reste le backend par défaut ShipGlows. Cette section couvre uniquement les exceptions documentées Supabase/Postgres.

1. **RLS obligatoire + `initPlan` + `WITH CHECK` :**
   - `ALTER TABLE ... ENABLE ROW LEVEL SECURITY;` (et `FORCE ROW LEVEL SECURITY` si le rôle applicatif possède la table) sur **chaque** table de tout schéma exposé (`public`).
   - Politiques explicites par opération (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) — jamais un `FOR ALL` flou sans `WITH CHECK`.
   - Envelopper `auth.uid()` dans une sous-requête scalaire **`(select auth.uid())`** pour mise en cache `initPlan` par requête (gain sécurité + perf) et vérifier explicitement `is not null`.
   - Autorisation basée sur `raw_app_meta_data` ou table `memberships` indexée — **jamais** sur `raw_user_meta_data` (modifiable par l'utilisateur !).
2. **Vues, `SECURITY DEFINER`, moindre privilège & colonnes sensibles :**
   - `REVOKE ALL` de `PUBLIC` ; moindre privilège explicite (aucun rôle app superuser, zéro exposition `0.0.0.0/0` comme vu dans `[SRC]` `Complete SQL 15/03`).
   - Toutes les vues en schéma exposé : **`WITH (security_invoker = true)`** (Postgres 15+) afin que la RLS s'exécute avec les droits de l'appelant, jamais du propriétaire.
   - Fonctions `SECURITY DEFINER` : hors schéma exposé si possible, **`SET search_path = ''`** obligatoire, noms qualifiés (`public.table`), contrôle `auth.uid()` interne, `REVOKE EXECUTE ... FROM PUBLIC, anon`.
   - **Column-level grants** pour masquer `email`, `billing_id`, `role`, `internal_flags` aux requêtes publiques.
3. **Intégrité ACID, types exacts & journal d'audit immuable (`[SRC]` Vidly / Flight / `payments_audit`) :**
   - **Argent :** `BIGINT` en centimes ou `NUMERIC(12,2)` — **jamais `FLOAT`/`REAL`**.
   - **Dates/heures :** `TIMESTAMPTZ` (UTC) — **jamais `DATETIME`/`DATE` naïf** pour événements multi-fuseaux.
   - **Contraintes :** `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `CHECK` (`amount_cents >= 0`, `stock >= 0`, `action_type IN (...)`), `UNIQUE (tenant_id, slug)`, `UNIQUE (idempotency_key)`.
   - **Historique de prix & audit append-only :** figer `unit_price_cents` sur les lignes de commande ; `REVOKE UPDATE, DELETE` sur tables d'audit (dotées de `id`, `actor_user_id`, `tenant_id`, `occurred_at TIMESTAMPTZ`, `CHECK`).
4. **Concurrence, SQL paramétré & pagination :**
   - Débit stock/coupon/quota : `UPDATE ... SET stock = stock - $1 WHERE id = $2 AND tenant_id = $3 AND stock >= $1 RETURNING ...` (ou `SELECT ... FOR UPDATE` en transaction + clé d'idempotence `UNIQUE`).
   - **SQL 100 % paramétré** (`$1`, `$2`), échappement des jokers `LIKE` (`%`, `_`, `\`), pas de `REGEXP` brut sur entrée utilisateur (ReDoS), **interdiction de `NATURAL JOIN`** (associe des colonnes en silence lors d'évolutions de schéma).
   - **Pagination keyset/curseur** sur `(created_at DESC, id DESC)` avec `LIMIT` dur + index composé démarrant par `tenant_id` (indexer aussi toutes les FKs). Éviter d'exposer des `AUTO_INCREMENT` séquentiels sans UUIDv4/v7 et RLS stricte.
5. **Parité d'autorisation sur les exports (`[SRC]` Udemy `53`) :**
   - Les routes CSV, PDF, JSON, recherche, cache CDN et Storage signé doivent passer par **le même contrôle d'accès par ligne ET le même sérialiseur de rédaction de champs** que la vue UI principale. Aucun commentaire interne ou champ masqué ne doit fuiter via un export.

---

## 4. Exemples Avant / Après

### 4.1 Postgres RLS & `SECURITY DEFINER`

- **Avant (vulnérable) :**
  ```sql
  CREATE POLICY docs_all ON public.docs FOR ALL TO authenticated
    USING (tenant_id = (auth.jwt()->>'tenant_id')::uuid); -- sans WITH CHECK ni auth.uid() initPlan, claim JWT périmable
  CREATE VIEW public.profiles_v AS SELECT * FROM public.users; -- contourne RLS (owner privileges) + fuit email/role
  ```
- **Après (défensif 2026) :**
  ```sql
  ALTER TABLE public.docs ENABLE ROW LEVEL SECURITY;
  ALTER TABLE public.docs FORCE ROW LEVEL SECURITY;
  CREATE POLICY docs_select ON public.docs FOR SELECT TO authenticated
    USING ((select auth.uid()) IS NOT NULL AND EXISTS (
      SELECT 1 FROM public.memberships m
      WHERE m.tenant_id = docs.tenant_id AND m.user_id = (select auth.uid())
    ));
  CREATE POLICY docs_insert ON public.docs FOR INSERT TO authenticated
    WITH CHECK ((select auth.uid()) IS NOT NULL AND EXISTS (
      SELECT 1 FROM public.memberships m
      WHERE m.tenant_id = docs.tenant_id AND m.user_id = (select auth.uid())
        AND m.role IN ('owner', 'editor')
    ));
  CREATE VIEW public.public_profiles WITH (security_invoker = true) AS
    SELECT id, handle, avatar_url FROM public.users;
  ```

### 4.2 Race condition stock / coupon & mass-assignment

- **Avant (vulnérable) :** `SELECT stock` → si `> 0` → `UPDATE stock = stock - 1` (double dépense sous charge) ; Convex `ctx.db.patch(id, args.updates)` (escalade `{ isAdmin: true }`).
- **Après (défensif 2026) :** SQL atomique `UPDATE movies SET stock = stock - 1 WHERE id = $1 AND tenant_id = $2 AND stock >= 1 RETURNING id, unit_price_cents;` avec `CHECK (stock >= 0)` et `UNIQUE (idempotency_key)`. Convex : liste blanche explicite `{ displayName: args.displayName }` après vérification d'appartenance.

### 4.3 Parité d'export & déni par défaut (Python / FastAPI)

- **Avant (vulnérable) :** `if user.role == "member": ... else: return admin_view()` (fallback inversé fail-open) et `/reports/{id}/export` retournant `db.get_raw_report(id)` (IDOR + fuite commentaires internes).
- **Après (défensif 2026) :** `report = db.get_report_for_actor(report_id, actor_id=user.id, role=user.role)` qui renvoie `None` → `404` (pas de fuite d'existence), puis `ExportReportDTO.from_policy(report, actor=user)` partageant la même règle de rédaction que l'API principale.

---

## 5. Grille d'audit d'isolation 2 comptes & multi-locataires

Complète `templates/two_account_isolation_test_playbook.md` — un contrôle sans preuve runtime reste un **écart résiduel**, jamais un `pass`.

| Scénario testé | Compte A (owner) | Compte B (autre tenant) | Anonyme / Expiré | Critère de réussite |
|---|---|---|---|---|
| Lecture par ID (`v.id` / UUID) | `200` | `403`/`404`/0 ligne | `401`/refus | Aucune donnée ni existence divulguée |
| Écriture / patch cross-tenant (`tenant_id`/`role`) | `200` (champs sûrs) | Refus | Refus | `WITH CHECK` / allowlist bloque spoofing |
| Export CSV / PDF / JSON / Storage signé | Champs autorisés uniquement | Refus | Refus | Parité stricte de rédaction (0 champ caché) |
| Ancien membre / jeton agent après révocation/remboursement | N/A | **Refus immédiat** | Refus | Zéro miroir auth périmé / révocation live |
| 10 requêtes parallèles sur quota=1 ou coupon unique | **1 succès, 9 refus** | Refus | Refus | Atomicité SQL / OCC Convex prouvée |
| Échec `Keystore` / DPAPI simulé | Verrouillé / ré-auth | N/A | N/A | Zéro fallback plaintext ni déverrouillage |

**Contrôles complémentaires rapides :**
- Vérifier `pg_tables.rowsecurity`, lister toutes vues sans `security_invoker = true`, lister `SECURITY DEFINER` sans `SET search_path = ''`.
- Lister 100 % des fonctions publiques Convex (hors `internal*`) et confirmer auth + propriété + projection DTO + borne `.take()`/`.paginate()`.
- Vérifier les réglages Clerk/Supabase : MFA admin, inscriptions publiques fermées sur instances opérateur, blocage e-mails jetables + Turnstile + confirmation e-mail, zéro claim d'abonnement par e-mail non vérifié.

---

## 6. Filtres légaux FR/UE 2026, Éthique & Protection Santé / Addiction

- **RGPD (Art. 5, 9, 15–17, 25, 32) :** minimisation des colonnes PII (`usersPrivate` séparée), droit d'accès/export (via sérialiseur strict ne leakant pas d'autres utilisateurs), droit à l'effacement réel en base **et** révocation immédiate des jetons/sessions/accès agents, sans effacer les tombes d'opposition marketing minimales justifiées.
- **Zéro dark pattern (DSA Art. 25 & `progressive-clarity-and-agency-contract.md`) :** parcours de **suppression de compte / résiliation** aussi clair et direct que l'inscription (aucune confirmation labyrinthique ni culpabilisation), déconnexion immédiate sans popup d'obstacles, messages d'état d'auth distincts (`non connecté` ≠ `session expirée` ≠ `non autorisé`).
- **Protection stricte des marques santé / addiction :** isolement multi-locataires et par utilisateur vérifié à 100 % par test 2 comptes avant toute mise en ligne (Art. 9 RGPD), zéro tracker/pixel sur les pages d'auth/compte/crise + `Referrer-Policy: no-referrer`, pas de stockage local en clair ni de préchargement d'identité dans les caches partagés, aucune pression commerciale dans l'écran de reconnexion ou d'accès.
- **Règle impérative de Diane :** toute modification d'un **texte commercial visible** (bannière, écran d'inscription/upgrade, promesse de sécurité/confidentialité affichée au public, texte commercial d'une page de compte ou paywall) exige **sa validation explicite par prompt intégré avant toute édition**.
