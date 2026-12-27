---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: secrets-crypto-windows-supply-chain-and-adversarial-audit
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/010-sg-technical/SKILL.md
  - skills/400-sg-audit/SKILL.md
  - skills/references/owasp-application-security-awareness.md
  - skills/references/owasp-stack-vulnerability-class-checklist.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/ids-and-secrets-convention.md
  - skills/references/bug-validation-gate.md
depends_on: []
supersedes: []
evidence:
  - "[SRC] drive-windows-shell-lot-01..07.md (lus 100%), Devenir 2/03/02 ACL/ACE, Découvrir crypto (13 MP4), OpenSSL (6 MP4), Docker\La plateforme Docker (22 .txt), Heath Adams Ch. 24 (RoE & rapport), Hema Kumar Android 01-03, Clavis Lab Setup."
  - "[2026-BASELINE] Microsoft RedirectionGuard / FILE_FLAG_OPEN_REPARSE_POINT, PowerShell 7.6 LTS, flutter_secure_storage Windows DPAPI, CA/B Forum Ballot SC-081 (200j -> 47j), CRA/NIS2 SBOM CycloneDX/SPDX + VEX, PQ readiness (FIPS 203/204), CVSS v4.0 + CISA KEV/EPSS."
next_review: "2027-06-27"
next_step: "Brancher en feuille conditionnelle selon 99-integration-manifest.md lors d'un lot autorisé."
---

# Playbook — Secrets, Crypto 2026, Durcissement Windows/Shell/MCP/Docker & Checklists d'Audit Adversarial

> **Contrat de couche :** Feuille conditionnelle directe (`direct conditional leaf`) ; **ne charge aucune feuille sœur**.
> **Règle d'approbation Diane :** toute modification d'un **texte commercial visible** (page de vente, CGV, promesses de sécurité/chiffrement publiques, texte d'offre/paywall) exige **sa validation explicite par prompt intégré avant édition**.

## When To Load / Activation Gate

Charger cette feuille lorsque la tâche concerne :

- la gestion des secrets, le chiffrement BYOK, une fuite de clé/jeton, ou la rédaction structurée des diagnostics ;
- le choix ou l'audit de primitives cryptographiques, TLS/PKI, rotation de certificats, DNS/e-mail transport ;
- Windows 11, PowerShell 5.1/7, scripts POSIX/Bash, lanceurs OAuth/CLI locaux, confinement filesystem d'un serveur MCP, stockage sécurisé Flutter Windows/Android, Docker/Compose ou chaîne logistique CI/CD & SBOM ;
- l'exécution d'un audit de sécurité adversarial complet par stack (`010-sg-technical audit` / `400-sg-audit`) et le formatage du rapport d'audit en 7 sections.

---

## 1. Cycle de vie des secrets, BYOK & Réponse à fuite

### 1.1 Architecture ShipGlows (préserver sans dupliquer)

- **Séparation par environnement :** valeurs uniques par `local` / `staging` / `production` injectées via **Doppler** ; **zéro `.env`**, zéro `serviceAccount.json` (même en dépôt privé : l'historique Git persiste !), zéro secret en `PUBLIC_*`, `VITE_*`, `--dart-define`, bundle extension ou texte clair sur OneDrive/Drive (`[SRC]` Lot 01).
- **Préfixes scannables (`ids-and-secrets-convention.md`) :** `sg_live_`, `sg_test_`, `sg_hook_`, `sg_pat_`, `sg_sec_` (>= 16 car. haute entropie) couplés à `redaction.py`, `pre_commit_security_gate.py`, `pre_push_gate.py` et `security_pattern_probe.py bundle-scan --auto` (3 tiers mécaniques).
- **BYOK (clés API utilisateurs) strictement serveur :** chiffrement authentifié d'enveloppe **AES-256-GCM** (nonce 96 bits unique par opération) + **`AAD` lié au tenant/utilisateur** + **`keyVersion`** pour rotation. Jamais de `CryptoJS.AES` / clé symétrique dans le navigateur ou mobile.
- **Rédaction diagnostique structurée :** masquer en-têtes, paramètres d'URL, JWT/Bearer **ET** clés JSON imbriquées (`access_token`, `refresh_token`, `api_key`, `apiKey`, `secret`, `password`, `token`) dans logs, Sentry et sorties d'erreur.
- **Outils de capture & presse-papiers (`[SRC]` Lot 01, 05) :** configurer ShareX/outils capture en **local uniquement** (`UploadImageToHost = false`), désactiver la synchro cloud du presse-papiers **`Win+V`**, ne jamais passer de secret en argument CLI (visible dans historique `PSReadLine` et liste des processus).

### 1.2 Runbook fuite de secret (`T+0 → T+24h`)

1. **`T+0` — Révoquer & tourner immédiatement** côté fournisseur (ne pas seulement supprimer le commit ! Un secret poussé = compromis).
2. **`T+15 min` — Neutraliser l'usage** : invalider sessions/webhooks liés, remplacer la clé dans Doppler, redéployer les surfaces impactées.
3. **`T+1h` — Auditer les journaux d'accès** sur la fenêtre d'exposition (facturation anormale, IPs inhabituelles, appels API payants, export PII) et vérifier si la horloge RGPD 72h démarre.
4. **`T+24h` — Nettoyer & verrouiller** : ajouter test de non-régression, vérifier le passage des 3 gates mécaniques (`pre_commit`, `pre_push`, `bundle-scan`), archiver le post-mortem sans ré-afficher le secret.

---

## 2. Cryptographie & Hygiène Transport 2026

Synthèse `[SRC]` (*Découvrir crypto*, *OpenSSL*, *Banfield*, *Devenir*) recalibrée `[2026-BASELINE]`.

| Usage | Standard approuvé 2026 | Legacy banni / dangereux |
|---|---|---|
| Chiffrement symétrique | **AES-256-GCM** ou **ChaCha20-Poly1305** (XChaCha20 / GCM-SIV si nonce aléatoire stateless) | `ECB`, `CBC` sans MAC, `EVP_BytesToKey` MD5, `DES`, `3DES`, `Blowfish`, `RC4`, `Base64` pris pour du chiffrement |
| Asymétrique / Signature | **Ed25519** (signature), **X25519** (échange), **ECDSA P-256**, **RSA-3072+** (OAEP-SHA-256 / PSS) | `RSA-1024`/`2048` longue durée, `rsautl`, PKCS#1 v1.5 brut, crypto maison |
| Hachage & MAC | **SHA-256 / SHA-3 / BLAKE3** (intégrité), **HMAC-SHA256** (comparaison temps constant) | `MD5`, `SHA-1` (intégrité, certs, signatures) |
| Mots de passe | **Argon2id** (RFC 9106) ou `scrypt` + sel 128 bits CSPRNG | `md5sum`, SHA rapide sans sel, `bcrypt` sans conscience limite 72 octets |
| Transport TLS | **TLS 1.3** (RFC 8446) primaire, fallback TLS 1.2 **ECDHE+AEAD** uniquement ; **TLS implicite** (`443`, `465`, `993`, `6514`) ; **MTA-STS + TLS-RPT** | `SSLv2/v3`, `TLS 1.0/1.1`, compression TLS, `STARTTLS` opportuniste nu, `verify=False` / `badCertificateCallback => true` |
| PKI & Certificats | **SAN obligatoire**, serial CSPRNG >= 64 bits, **nouvelle paire de clés à la rotation**, **ACME auto** (CA/B Forum SC-081 : max **200j en 2026 → 100j en 2027 → 47j en 2029**), mTLS interne | CN seul, `-set_serial 01`, réutilisation de clé aveugle, rotation manuelle, noms internes dans CSR publics (logs CT !) |
| DNS & E-mail | **DNSSEC** = intégrité · **DoH/DoT** = confidentialité (`[SRC]` correction !) · `CAA`, `SPF -all`, `DKIM`, `DMARC p=reject`, null MX sur domaines inactifs, audit `CNAME` pendants, `AXFR` restreint | Confondre DNSSEC et chiffrement ; `NetBIOS`/`LLMNR`/`mDNS` actifs sur Windows 11 ; `AXFR any` |
| Agilité post-quantique | Inventaire crypto-agilité pour **TLS 1.3 hybride (`X25519MLKEM768`)** et **FIPS 203 (ML-KEM) / 204 (ML-DSA)** | Épinglage feuille unique rigide sans clé de secours (brique les apps à la rotation !) |

---

## 3. Windows 11, PowerShell, Shell, CLI/OAuth, MCP & Chaîne Logistique

### 3.1 Poste Windows 11 & Stockage Flutter Windows (`[SRC]` Lots 01, 04–07 + `[2026-BASELINE]`)

- **Cycle OS & matériel :** Windows 10 hors support standard depuis oct. 2025 (ESU coûteux) ; Win11 24H2 Home/Pro EOL oct. 2026 → cibler **25H2 / 26H2** avec **UEFI + Secure Boot + TPM 2.0** (jamais contourner ces prérequis).
- **Défenses actives permanentes :** UAC >= 3/4, **Defender + SmartScreen + PUA**, **Pare-feu Windows `MpsSvc` jamais désactivé** (règles entrantes scopées Private/Domain, jamais Public), **AutoPlay USB coupé**, **SMB signing actif (24H2+)**, **Nearby Sharing** = *Mes appareils uniquement*, **`Win+V` synchro cloud OFF**, **Voice Access hors-ligne** préféré à `Win+H` pour contenu sensible, **Recall** strict opt-in.
- **Accès distant & outils obsolètes :** jamais de RDP `3389` (ni port `65000` obscur) exposé sur Internet → **WireGuard / Tailscale / Bastion + NLA + MFA**. Remplacer `msra.exe` (**CVE-2026-20824**) par Quick Assist / RustDesk. Interdire `LocalAccountTokenFilterPolicy = 1`, `TrustedHosts *`, et l'export XML `key=clear` Wi-Fi.
- **Logiciels & sauvegardes :** gestion déclarative **`winget`** (élimine installateurs figés vulnérables type WinRAR < 7.13 / Obsidian < 1.14 / Transmission 3.x). **Zéro crack/patch** (`[SRC]` crack Camtasia = hijacking `winmm.dll` + coupure AV). **Synchro ≠ Backup** (OneDrive KFM propage suppressions et ransomwares via reparse-points) → règle **3-2-1** avec 1 copie **hors-ligne/immuable chiffrée** + clé de récupération **BitLocker 48 chiffres hors appareil**. Conserver MOTW actif.
- **Flutter Windows (`flutter_secure_storage` v8+ / DPAPI / Credential Manager) :** `useBackwardCompatibility: false` ; **zéro fallback en clair** vers `SharedPreferences`/JSON en cas de `PlatformException`. Limite honnête du modèle de menace : DPAPI protège contre un *autre utilisateur local* ou l'extraction disque hors ligne, **pas** contre un malware déjà exécuté dans la *même session utilisateur* → jetons courts + rotation + ACL NTFS strictes.

### 3.2 PowerShell 7.6 LTS, POSIX/Bash & Lanceurs OAuth

- **Runtime 2026 :** standardiser sur **Windows Terminal + PowerShell 7.6 LTS (`pwsh.exe`)** (PS 6.1, 7.4 et 7.5 EOL ; WinPS 5.1 maintenance uniquement — attention encodage `>` UTF-16 LE vs UTF-8 sans BOM). `ExecutionPolicy` = garde-fou anti-erreur, **pas** frontière de sécurité (vrai contrôle = App Control / WDAC, AppLocker, CLM).
- **Zéro évaluation dynamique / pipe-to-shell :** bannir `Invoke-Expression` (`iex`), `irm | iex`, `curl | sh`, `cmd.exe /c start`, `powershell -Command`, `subprocess(..., shell=True)`.
- **Argv strict & terminateur `--` :** utiliser tableaux d'arguments (`ProcessStartInfo.ArgumentList` / `subprocess.run([...], shell=False)`), placer **`--`** avant tout ref/chemin dynamique (`git`, `rg`, `rm`, `cp`, `mv`), `${var}:` en PowerShell 7.3+ (éviter `--%` avec variables).
- **Template POSIX/Bash durci (`[SRC]` Lot 02) :** `#!/usr/bin/env bash`, `set -euo pipefail`, `IFS=$'\n\t'`, `shellcheck` v0.12+, double-guillemets sur toute expansion, `IFS= read -r`, `printf`, heredocs `'EOF'`, `${var,,}` (UTF-8 FR !), `chmod 700`/`u+x` (pas `755`/`a+x`), **pas de `set -x`** (fuite tokens), préférer `systemd` timers à `crontab`, `robocopy /XJ` pour éviter boucles sur jonctions Windows.
- **Lanceur OAuth loopback Windows :** callback lié à **`127.0.0.1`** (jamais `0.0.0.0`) sur port éphémère (`0`), PKCE `S256` + `state` + fermeture immédiate après 1 usage ; valider URL **`https://`** (sans `CR`/`LF`/`\0`/userinfo) puis ouvrir directement via handler OS (`ShellExecuteW` / `UseShellExecute = true` sur URI vérifiée, **jamais `cmd.exe /c start`** !).

### 3.3 NTFS ACL & Défense Reparse-Point / Jonction / TOCTOU (MCP & Helpers Windows)

- **NTFS moindre privilège (`[SRC]` `02 - Différencier ACL et ACE.srt`) :** déni implicite par défaut, permissions granulaires plutôt que `Full Control`, casser l'héritage (`/inheritance:r`) et poser des ACE explicites par **SID** (pas `"Tout le monde"` dépendant de la langue) ; pas d'écriture `Users`/`Everyone`/`Authenticated Users` sur dossiers d'état, logs, configs ou racines MCP.
- **Anti-échappement MCP / Symlink / Jonction / TOCTOU (`[2026-BASELINE]` + Microsoft `RedirectionGuard`) :**
  - racine canonique résolue une fois (`realpath(strict=True)` / `GetFinalPathNameByHandleW`), comparaison par frontière (`is_relative_to` + `normcase` sous Windows — **jamais `startswith`** : `C:\repo` matche `C:\repo-secret` !) ;
  - **parcourir chaque segment sans suivre** les reparse points (`os.lstat` + bit `FILE_ATTRIBUTE_REPARSE_POINT = 0x0400` en Python ; `FILE_FLAG_OPEN_REPARSE_POINT` + vérification **sur le handle ouvert** pour binaires natifs privilégiés) ;
  - bloquer : `..`, flux ADS (`:` hors lettre lecteur), chemins UNC (`\\...`), préfixes étendus (`\\?\`, `\\.\`), points/espaces finaux (`file.txt.`), noms réservés (`CON`, `PRN`, `AUX`, `NUL`, `COM1–9`, `LPT1–9`), dotfiles/`.env`/trousseaux ;
  - pour services/helpers privilégiés Windows : activer **`RedirectionGuard`** (`PROCESS_MITIGATION_REDIRECTION_TRUST_POLICY.EnforceRedirectionTrust = 1`) + jamais d'opération `SYSTEM`/Admin dans un dossier modifiable par un non-admin sans impersonation.

### 3.4 Docker & Chaîne logistique / SBOM (CRA 2026)

- **Docker durci (`[SRC]` `La plateforme Docker` 22 fichiers) :** builds multi-stage (`scratch`/distroless/slim), images officielles épinglées par **tag + `@sha256`**, `ENTRYPOINT ["..."]` exec-form, `USER` non-root, `--read-only` (+ `tmpfs /tmp`), `--cap-drop=ALL`, `--security-opt=no-new-privileges:true`, limites **`--memory`, `--cpus`, `--pids-limit`** (illimités par défaut !), réseau interne isolé (`internal: true`, zéro port DB/Redis/ES/debug sur `0.0.0.0`), rotation logs (`max-size: "10m"`, `max-file: "3"`), configs `:ro`, secrets fichiers `0400` (jamais en clair dans Compose `environment:`). **INTERDIT :** montage `/var/run/docker.sock`, `--privileged`, `--network=host`, `dockerd tcp://0.0.0.0:2375`, `docker commit`, tags EOL (`postgres:9.4`, `node:6.x`, etc.). Chiffrer les sauvegardes d'état de cluster (`132`).
- **Supply Chain & CRA 2026 :** lockfiles gelés (`pnpm --frozen-lockfile`, `uv sync --frozen`, `pubspec.lock`), Actions GitHub épinglées par **SHA 40 car.**, secrets scopés par job (zéro SSH multi-repos global), cooldown d'âge des dépendances (`minimumReleaseAge` / `exclude-newer`), registres canoniques uniquement, runners MCP épinglés à version exacte (zéro `npx -y`/`uvx` flottant), **SBOM CycloneDX/SPDX + VEX** à chaque release, priorisation CVE par **CISA KEV + EPSS** (pas CVSS seul), signature d'artefacts (`Sigstore`/`SHA-256`).

---

## 4. Exemples Avant / Après (Windows, ACL, Flutter Windows, Docker)

```powershell
# AVANT : fragile, héritage large, langue FR, iex dangereux
irm https://exemple.tld/setup.ps1 | iex
Grant-SmbShareAccess -Name "State" -AccountName "Tout le monde" -AccessRight Full

# APRÈS : PS 7.6 LTS, SID neutre, héritage coupé, moindre privilège
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
icacls "C:\ProgramData\ShipGlows\state" /inheritance:r `
  /grant:r "*${sid}:(OI)(CI)(M)" `
  /grant:r "*S-1-5-18:(OI)(CI)(F)" `
  /grant:r "*S-1-5-32-544:(OI)(CI)(F)"
if ($LASTEXITCODE -ne 0) { throw "icacls failed ($LASTEXITCODE)" }
```

- **Flutter Windows / Android (`[SRC]` Hema Kumar + DPAPI) :**
  - *Avant :* `catch (_) { await prefs.setString('refresh', tok); }` · clé Maps sans restriction dans `strings.xml` · `cleartextTrafficPermitted="true"`.
  - *Après :* fail-closed (return `null` → ré-auth propre, zéro fallback clair) · clé client restreinte par **package + SHA-256 cert + APIs + quota** · `cleartextTrafficPermitted="false"`, `allowBackup="false"`, `debuggable="false"`, `sqflite` paramétré, MobSF/R8/scan secrets en CI.
- **Confinement chemin Python/MCP Windows :**
  - *Avant :* `if os.path.abspath(p).startswith(root): return open(p).read()` (échappement `root-evil`, jonction NTFS, ADS, `CON`, TOCTOU).
  - *Après :* bloquer `\\`, `:` ADS, `..`, points/espaces finaux, noms réservés ; inspecter **chaque segment** via `os.lstat` (`S_ISLNK` + `st_file_attributes & 0x0400`) ; vérifier `Path(os.path.normcase(final)).is_relative_to(Path(os.path.normcase(root_real)))`.

---

## 5. Checklists d'audit adversarial par stack & Gabarit de rapport (7 sections)

À exécuter en complément de `adversarial-code-review-playbook.md` et `tools/security_pattern_probe.py --fail-on-incomplete`. **Rappel :** statique ≠ preuve runtime ; toute classe sans preuve reste un écart résiduel ; toute alerte examinée et rejetée figure dans `Dismissed / Écarté` (`bug-validation-gate.md` interdit d'écarter une faille sécurité/authz/tenant/facturation/secret vérifiée).

- **Astro / TS / Vercel :** zéro secret `PUBLIC_*`, CSP3 + HSTS preload + `no-referrer` routes sensibles, `shipglows-analytics-audit` & `shipglows-email-audit` propres, Vercel Preview Protection active, `pnpm --frozen-lockfile`.
- **Flutter (Mobile + Desktop + Web) :** APK considéré public (0 secret embarqué, 0 XOR maison), `flutter_secure_storage` fail-closed sans `deleteAll()`/`resetOnError: true` partagé, `badCertificateCallback` interdit en prod, WebViews allowlistées, deep links validés, `cleartextTrafficPermitted="false"`, MobSF/scan secrets release.
- **Convex :** 100 % fonctions publiques (hors `internal*`) vérifient `ctx.auth` + propriété + DTO projeté + `.take()`/`.paginate()` borné, zéro miroir auth mutable, OCC mono-mutation pour quotas/coupons, webhooks HMAC sur raw body, `scheduler` anti-boucle.
- **Supabase / Postgres (exception) :** RLS + `FORCE` + `USING` + `WITH CHECK` + `(select auth.uid())`, vues `security_invoker = true`, `SECURITY DEFINER` `SET search_path = ''`, `NUMERIC`/centimes + `TIMESTAMPTZ`, SQL 100 % paramétré, buckets Storage privés namespacés, test 2 comptes vert.
- **Python / FastAPI :** `Depends()` fail-closed + parité DTO exports, Pydantic strict (`extra="forbid"`), `shell=False` + `--` Git/CLI, SSRF IP pinning, `defusedxml`, `/tmp` nettoyé + `MAX_IMAGE_PIXELS`, `/docs` fermé en prod, timeouts `<=15s`, conteneur non-root sans `docker.sock`.
- **WXT MV3 & Windows / MCP :** permissions minimales + diff manifest, validation `sender.id`/`origin` + schéma, `chrome.storage.session`, `pwsh` sans `iex`/`cmd /c start`, MCP confiné anti-jonction/ADS/TOCTOU et épinglé à version exacte, `icacls` propre, UAC/Defender/BitLocker/3-2-1.

**Gabarit de rapport d'audit formel (`[SRC]` Heath Adams `02.2` + `Conduisez... 3c2`, confidentiel/PDF filigrané hors e-mail clair) :**
1. Sommaire & classification · 2. Contexte, mandat/RoE écrit & périmètre in/out · 3. Conditions (boîte noire/grise/blanche) · 4. Méthodologie (OWASP Top 10:2025, ASVS v5.0.0, WSTG/MASTG v2, NIST SP 800-115) · 5. Échelles (CVSS v4.0 + probabilité × impact + effort) · 6. Tableau des constats (`ID · Gravité · Composant · CWE/OWASP · Preuve rédigée · Remédiation + test`) **+ Forces observées + Écarts de détection/alerting** · 7. Synthèse exécutive pour Diane (sans jargon).

---

## 6. Filtres légaux FR/UE 2026, Éthique & Protection Santé / Addiction

- **RGPD (Art. 5, 9, 25, 32) & CRA (2026–2027) :** chiffrement robuste au repos et en transit, gestion documentée des clés, SBOM + traitement diligent des vulnérabilités, effacement/rotation effectifs des sauvegardes et clés dans les fenêtres autorisées.
- **Code pénal FR Art. 323-1+ (STAD) :** zéro test intrusif actif sur tout système tiers (ou sans mandat écrit signé couvrant aussi les AUP hébergeurs).
- **Zéro dark pattern / éthique de preuve :** aucun scanner ou script non licencié/piraté (`[SRC]` rejet Burp cracké & Camtasia crack) ; ne jamais exagérer une gravité pour vendre ou forcer une décision produit.
- **Protection stricte des marques santé / addiction :** chiffrement serveur renforcé + zéro secret client, zéro fichier d'export/capture/presse-papiers (`Win+V` OFF, ShareX local) contenant des témoignages ou données sensibles synchronisé en clair sur un cloud non approuvé, discrétion totale des logs/notifications et preuve runtime 2 comptes obligatoire.
- **Règle impérative de Diane :** toute modification d'un **texte commercial visible** (mention sécurité/chiffrement marketing, CGV, page de vente, bannière ou microcopie commerciale liée aux garanties produit) exige **sa validation explicite par prompt intégré avant toute édition**.
