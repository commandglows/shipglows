---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: web-defense-xss-csrf-ssrf-csp-and-mv3-extensions
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/010-sg-technical/SKILL.md
  - skills/references/owasp-application-security-awareness.md
  - skills/references/owasp-stack-vulnerability-class-checklist.md
  - skills/references/webextension-api-contract.md
  - skills/references/astro-site-playbook.md
depends_on: []
supersedes: []
evidence:
  - "[SRC] Clavis Apostila (XSS/CSRF/canonicalisation/redirects/uploads), Hema Kumar XSS 01-05 (Blind XSS, MIME/extension swap, SVG actif), Banfield SSL Strip 57-59 (HSTS preload + cookies Secure), Heath Adams 03 (headers corrigés 2026)."
  - "[2026-BASELINE] CSP3 nonces & Trusted Types, HTTP Desync/Request Smuggling (Edge <-> FastAPI), API-Induced SSRF avec IP pinning, WXT Chrome MV3 security boundaries (Black Hat BH2019 vidéos corrompues sur Drive)."
next_review: "2027-06-27"
next_step: "Brancher en feuille conditionnelle selon 99-integration-manifest.md lors d'un lot autorisé."
---

# Playbook — Défense Web : XSS/SVG, CSP3, CSRF, HTTP Desync, SSRF & Extensions MV3 (2026)

> **Contrat de couche :** Feuille conditionnelle directe (`direct conditional leaf`) ; **ne charge aucune feuille sœur**.
> **Règle d'approbation Diane :** toute modification d'un **texte commercial visible** (bannière cookies/consentement commerciale, texte de page de vente, promesse sécurité publique, microcopie commerciale d'une modale/extension/formulaire) exige **sa validation explicite par prompt intégré avant édition**.

## When To Load / Activation Gate

Charger cette feuille lorsque la tâche conçoit, modifie ou audite :

- du rendu HTML/Markdown/CMS/back-office (Astro `set:html`, Flutter WebViews, Vue `v-html`, viewers support/e-mail), des **uploads d'images/SVG/PDF** ou des redirections (`next`/`return_to`) ;
- des en-têtes de sécurité (`CSP3`, `HSTS`, `Referrer-Policy`, `CORS`), la protection CSRF ou la chaîne Edge↔Origine (Vercel → FastAPI/Uvicorn) ;
- des requêtes HTTP sortantes déclenchées par une URL externe (SSRF, webhooks sortants, imports OpenAPI, previews, jeton serveur partagé) ;
- une extension navigateur **WXT Chrome Manifest V3** (`host_permissions`, `content_scripts`, Service Worker, messagerie inter-contextes).

---

## 1. XSS (Reflected / Stored / DOM / Blind), SVG actif & CSP3

### 1.1 Défense XSS par contexte (`[SRC]` Clavis + Hema Kumar `01–05`)

- **Échappement par défaut + encodage contextuel** (corps HTML ≠ attribut ≠ JS ≠ CSS ≠ URL). **Canonicaliser une seule fois** avant validation ; ne jamais double-décoder. Déclarer explicitement `Content-Type: ...; charset=utf-8`.
- **Sinks DOM interdits sur données non fiables :** `innerHTML`, `outerHTML`, `document.write`, `set:html` (Astro), `v-html` (Vue/WXT), `eval`, `new Function`, liens `javascript:`/`data:`. Auditer les sources DOM (`location.hash`, `location.search`, `document.referrer`, `postMessage` sans contrôle `event.origin`).
- **Sanitisation allowlist uniquement** (si HTML riche inévitable) : `DOMPurify` (TS/JS) ou `nh3` (Python). Jamais de regex maison.
- **Blind XSS back-office (`[SRC]` Hema Kumar) :** les formulaires de support, tickets, promotions admin, profils et logs s'exécutent dans un écran privilégié → **encoder/sanitiser aussi dans l'admin** et bloquer/proxifier le chargement automatique d'images distantes.
- **Open redirects :** accepter uniquement des chemins relatifs commençant par un seul `/` (rejeter `//evil.com`, `\`, schémas non-HTTP(S)) ou une allowlist exacte d'origines.

### 1.2 Sécurité des uploads & règle SVG (`[SRC]` Hema Kumar `04`, `05` + `Cloud Functions resizing-images`)

**Un fichier SVG est un document XML actif, pas une image passive.** Une simple falsification de `Content-Type` ou d'extension stocke du HTML/JS exécutable sur un CDN same-origin.

- **Pour avatars & images utilisateur :** refuser SVG ; n'accepter que PNG/JPEG/WebP vérifiés par **magic bytes + décodage et ré-encodage** serveur (supprime les payloads polyglottes).
- **Si SVG réellement indispensable :** parseur/sanitiseur XML strict (`defusedxml` côté Python pour bloquer XXE/entités, suppression de `<script>`, `<foreignObject>`, attributs `on*`, `href`/`xlink:href` `javascript:`/`data:`, DTD externes) OU rastérisation en sandbox isolée.
- **Stockage & distribution :** nom de fichier UUID généré serveur (zéro chemin/extension client), plafond strict octets + pixels (`MAX_IMAGE_PIXELS`), **domaine/bucket isolé sans cookies**, en-têtes `X-Content-Type-Options: nosniff` + `Content-Disposition: attachment` (ou CSP image stricte `default-src 'none'; sandbox` si prévisualisé).

### 1.3 Blueprint CSP3 & En-têtes de sécurité 2026 (harmonisé ShipGlows)

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<RAND>' https://challenges.cloudflare.com; connect-src 'self' https://api.contentglows.com https://www.commandglows.com https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; upgrade-insecure-requests
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

- **Routes sensibles / authentifiées / santé & addiction :** forcer **`Referrer-Policy: no-referrer`** et **zéro domaine analytics/pixel/retargeting tiers** dans `script-src`/`connect-src`/`img-src`.
- **En-tête obsolète à bannir (`[SRC]` correction Heath Adams `03`) :** ne **plus** émettre `X-XSS-Protection` (déprécié/potentiellement nuisible en 2026). Masquer `X-Powered-By` / bannières `Server` détaillées.
- **HSTS preload (`[SRC]` Banfield `57–59` SSL Strip) :** bloque l'interception de la toute première requête `http://` sur Wi-Fi/LAN hostile, couplé aux cookies `__Host-`/`Secure` et redirection HTTP→HTTPS `308`.

---

## 2. CSRF, CORS & HTTP Desync / Request Smuggling

### 2.1 CSRF & CORS

- **Zéro mutation d'état sur `GET`.**
- Combiner : cookies `SameSite=Lax|Strict; Secure; HttpOnly` + vérification **Fetch Metadata (`Sec-Fetch-Site`)** + contrôle **`Origin`** (+ jeton anti-CSRF pour endpoints cookie à fort impact + step-up ré-auth sur changement d'e-mail, mot de passe, facturation, clés API).
- **Angle mort Astro (`security.checkOrigin`) :** ne couvre **que** les routes rendues à la demande et les content-types formulaire standard — protéger manuellement les endpoints JSON/API, webhooks et mutations non couvertes ; les pages pré-rendues contournent le middleware.
- **CORS strict :** allowlist exacte d'origines ; **jamais** `Access-Control-Allow-Origin: *` ni réflexion arbitraire de `Origin` avec `allow_credentials=True` (FastAPI `CORSMiddleware`).

### 2.2 HTTP Desync / Request Smuggling `[2026-BASELINE — BH2019 corrupt sur Drive]`

Protège la frontière **CDN/Proxy Edge (Vercel / Cloudflare / Nginx) ↔ Origine (FastAPI / Uvicorn)** contre les désaccords de parsing `CL.TE`, `TE.CL`, `TE.TE`, `H2.CL`, `H2.TE` et l'empoisonnement de cache :

- Préférer **HTTP/2 ou HTTP/3 de bout en bout** lorsqu'il est supporté ; sinon HTTP/1.1 strict sans ambiguïté de framing.
- Rejeter (`400`) toute requête portant **à la fois** `Content-Length` et `Transfer-Encoding`, tout `Transfer-Encoding` obfusqué (espaces, casse mixte, doublons), tout `CR`/`LF` dans un nom/valeur d'en-tête, et toute incohérence entre pseudo-en-têtes HTTP/2 (`:authority`, `:path`) et `Host`.
- Maintenir reverse-proxy / `uvicorn` / `h11` / `httptools` à jour ; isoler la réutilisation de connexions backend entre contextes de confiance distincts ; valider les clés de cache CDN contre le *web cache poisoning* (ne jamais inclure d'en-têtes non normalisés contrôlés par le client dans le corps/redirection mis en cache).

---

## 3. SSRF, API-Induced SSRF & Server-Token Confused Deputy

`[2026-BASELINE — BH2019 corrupt sur Drive]` (en OWASP Top 10:2025, SSRF relève de **A01 Broken Access Control**).

Tout appel HTTP sortant influencé par l'utilisateur — previews de lien, imports OpenAPI/flux, URLs de webhook, discovery OIDC/JWKS, parseurs XML/SVG, outils MCP — est un puits SSRF critique :

1. **Allowlist schéma & hôte :** `https://` uniquement (bloquer `file://`, `gopher://`, `http://` interne, identifiants intégrés `user:pass@host`) + hôtes/ports autorisés si périmètre connu.
2. **Résolution DNS unique + blocage IP + IP pinning (anti DNS-rebinding) :**
   - Résoudre l'hôte **une seule fois** ; vérifier **toutes** les IPs retournées (IPv4, IPv6 et **IPv4-mappées** `::ffff:127.0.0.1` !) contre : loopback (`127.0.0.0/8`, `::1`), RFC1918 (`10/8`, `172.16/12`, `192.168/16`), link-local & cloud metadata (**`169.254.169.254`**, `fe80::/10`), CGNAT (`100.64.0.0/10`), multicast/réservé.
   - Se connecter **directement à l'IP validée** (sans seconde résolution DNS) en préservant le SNI/Host TLS.
3. **Redirections & limites :** désactiver les redirections automatiques (`follow_redirects=False`) ou re-valider chaque saut selon les règles 1–2 ; imposer timeout (`<= 10s`), plafond d'octets et validation MIME ; zéro transmission de cookies/jetons internes.
4. **IMDSv2 & egress :** bloquer l'accès aux métadonnées cloud depuis conteneurs/workers.
5. **Server-Token Confused Deputy :** lorsqu'un serveur détient un jeton partagé (GitHub, fournisseur SaaS), lier **chaque** dépôt/hôte/ressource cible à l'installation ou propriété vérifiée de l'appelant ; ne jamais attacher un jeton serveur sur une cible choisie librement par le client.

---

## 4. Sécurité des extensions Chrome WXT (Manifest V3)

1. **Permissions minimales & à la demande :** éviter `<all_urls>` ; déclarer des `host_permissions` exactes et préférer `optional_host_permissions` + `activeTab`. Revoir le diff de `manifest.json` à chaque release.
2. **Surface externe verrouillée :** limiter strictement `externally_connectable` et `web_accessible_resources` (exposer le minimum d'assets, jamais de fichiers internes/debug).
3. **CSP MV3 & zéro code distant :** `script-src 'self'; object-src 'self'` ; zéro `eval`, `new Function`, ou script téléchargé à distance.
4. **Frontière monde page (non fiable) ↔ Content Script ↔ Service Worker (privilégié) :**
   - traiter **tout** le DOM de la page hôte et tout `window.postMessage` comme hostile (vérifier `event.origin` exact + schéma strict, rendre uniquement via `textContent`/APIs DOM sûres — **zéro `innerHTML` / `v-html`** !) ;
   - dans le Service Worker, valider **chaque** message `chrome.runtime.onMessage` sur **`sender.id`**, **`sender.origin`**, **`sender.tab`** et un schéma typé (Zod / allowlist d'actions) avant toute action privilégiée (`tabs`, `cookies`, `fetch`).
5. **Stockage éphémère & cycle de vie :** tokens courts dans **`chrome.storage.session`** (en mémoire, jamais `chrome.storage.sync` qui synchronise vers Google Cloud, ni content script, ni `localStorage`) ; zéro secret/clé API statique dans le bundle extension ; reconstruire les listeners au chargement module (Service Worker éphémère).

---

## 5. Exemples Avant / Après

### 5.1 SSRF avec IP pinning (Python / FastAPI)

- **Avant (vulnérable) :** `resp = httpx.get(payload.url, follow_redirects=True)` (atteint `169.254.169.254`, `127.0.0.1`, `[::ffff:127.0.0.1]`, contourne via redirection `302` ou DNS rebinding).
- **Après (défensif 2026 — principe) :**
  ```python
  def validate_public_https_url(raw: str) -> tuple[str, str]:
      parsed = urlsplit(raw)
      if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
          raise ValueError("URL rejected")
      infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
      if not infos:
          raise ValueError("DNS resolution failed")
      for *_, sockaddr in infos:
          ip = ipaddress.ip_address(sockaddr[0])
          if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
              ip = ip.ipv4_mapped
          if not ip.is_global:  # bloque loopback, RFC1918, link-local/IMDS, CGNAT, réservées
              raise ValueError("Private or reserved IP blocked")
      return parsed.hostname, infos[0][4][0]  # épingler l'IP validée + SNI TLS, follow_redirects=False, timeout + max_bytes
  ```

### 5.2 Extension WXT MV3 — Handler Service Worker & Content Script

- **Avant (vulnérable) :**
  ```ts
  // Content script : container.innerHTML = pageSnippet;
  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.type === "FETCH_AUTH") fetch(msg.url, { headers: { Authorization: `Bearer ${token}` } });
  });
  ```
- **Après (défensif 2026) :**
  ```ts
  // Content script : container.textContent = pageSnippet; (aucun innerHTML / v-html)
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return false;
    const parsed = FetchAllowlistSchema.safeParse(msg); // action + origine allowlistée
    if (!parsed.success || !ALLOWED_ORIGINS.has(new URL(parsed.data.url).origin)) return false;
    void handleTrustedFetch(parsed.data, sender).then(sendResponse);
    return true;
  });
  ```

---

## 6. Grille d'audit Web & Extensions

| Surface | Contrôle vérifié | Preuve attendue | Statut |
|---|---|---|---|
| **XSS / DOM / Admin** | Zéro `set:html` / `v-html` / `innerHTML` non sanitisé (incluant back-office support/admin) | Tests `<script>`, `onerror`, `javascript:`, image distante bloquée | |
| **Uploads / SVG** | Magic bytes + ré-encodage raster, ou SVG sanitisé sur domaine isolé sans cookies + `nosniff` | Tests upload extension/MIME falsifiés + SVG actif | |
| **CSP3 / HSTS / Headers** | CSP strict + `upgrade-insecure-requests` + HSTS preload + `nosniff` + **0 `X-XSS-Protection`** + `no-referrer` sur routes sensibles | Capture en-têtes prod/preview | |
| **CSRF / CORS / Desync** | `SameSite` + `Sec-Fetch-Site`/Origin, zéro `*`+credentials, rejet `CL`+`TE` / CR-LF | Tests origine étrangère + requête ambiguë | |
| **SSRF / Token Deputy** | IP non globale bloquée (incl. `::ffff:127.0.0.1`), IP pinning, 0 redirect auto, binding tenant sur jeton partagé | Tests unitaires URL interne/redirect/cross-repo | |
| **WXT Chrome MV3** | Permissions minimales, validation `sender.id`/`origin` + schéma, `chrome.storage.session`, 0 `sync` pour secret, 0 code distant | Diff `manifest.json` + test message forgé rejeté | |

---

## 7. Filtres légaux FR/UE 2026, Éthique & Protection Santé / Addiction

- **CNIL Traceurs & Cookies (2026) :** zéro traceur non exempté avant consentement libre, préalable et spécifique (audit via `shipglows-analytics-audit`) ; bouton **« Tout refuser »** aussi visible et simple que **« Tout accepter »** (zéro dark pattern asymétrique).
- **DSA Art. 25 (Anti-dark-patterns) :** aucune interface trompeuse, aucun piège de clic ni dissimulation de paramètres de confidentialité ou d'opt-out dans les pages web ou extensions.
- **Protection stricte des marques santé / addiction :** **zéro script/pixel/analytics/retargeting tiers**, `Referrer-Policy: no-referrer` strict sur pages santé/crise/privées, CSP verrouillée empêchant toute fuite réseau vers des régies externes, et **zéro chargement automatique d'images distantes** dans les viewers support/messages (évite fuite d'IP / tracking d'ouverture).
- **Règle impérative de Diane :** toute modification d'un **texte commercial visible** (bannière de consentement ou bandeau d'offre, texte d'extension affiché au public/Chrome Web Store, texte marketing ou mentions commerciales) exige **sa validation explicite par prompt intégré avant toute édition**.
