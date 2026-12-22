---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "1.50.0"
project: ShipGlows
created: "2026-08-11"
updated: "2026-12-22"
status: reviewed
source_skill: 300-sg-docs
scope: windows-devserver-operator-guide
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - install-shipglows.ps1
  - cli/windows/
  - local/install_local.ps1
  - shipglows_data/technical/runtime-cli.md
  - shipglows_data/technical/installer-and-user-scope.md
depends_on: []
supersedes:
  - local/README_WINDOWS.md
evidence:
  - "Le 2026-12-22, le DevServer Windows attribue automatiquement des ports uniques persistants (`3210`–`3399`, disjoints des ports frontends) aux backends locaux déclarant `{BACKEND_PORT}` (et `{BACKEND_PORT_2}` pour une paire contiguë), les partage aux surfaces compagnes via `.shipglows.startup.json` et les propage via `SHIPGLOWS_BACKEND_PORT` / `SHIPGLOWS_BACKEND_PORT_2` / `SHIPGLOWS_BACKEND_ORIGIN` (y compris sous Doppler `--preserve-env`). Preuve : `tests/windows/devserver-backend-port-allocation.ps1`."
  - "Le 2026-12-18, la synchronisation des projets enregistrés restait la plus longue étape de `s update` (103 s) : la recherche des surfaces appliquait la détection complète (package.json, manifestes d'extension, plugin Obsidian, recette Node) à chacun des quelque 175 dossiers visités par racine. `Get-SgProjectKind` écarte désormais d'emblée un dossier sans aucun fichier ou dossier témoin (`Test-SgSurfaceMarkerPresent`) : 117 s → 23 s sur les 28 racines, avec des surfaces identiques ; preuve `tests/windows/devserver-monorepo-detection.ps1`. La même mesure a révélé que la réconciliation échouait sous Windows PowerShell 5.1, qui exécute l'installateur (`.Count` refusé en mode strict sur une session unique), corrigé."
  - "Le 2026-12-18, `s update` chronométré ligne par ligne (552 s) passait 179 s dans la synchronisation des projets enregistrés : `Register-SgProject` réconciliait le registre pour chacune des 28 racines, et une réconciliation énumère les processus du poste (5,5 à 8 s mesurées). `Sync-SgRegisteredProjectEnvironments` réconcilie désormais une seule fois avant la boucle : 44 s mesurées sur les mêmes 45 surfaces ; preuve `tests/windows/browser-extension-project.ps1`."
  - "Le 2026-12-18, `s update` a laissé la machine sans CLI Supabase : `mise install aqua:supabase/cli@3.6.0` échoue (« no checksum entry found for supabase_windows_amd64.tar.gz in checksum file », reproduit avec mise 2026.12.6 et 2026.12.11 ; le `checksums.txt` de la release ne liste que les archives nommées avec la version, 3.5.0 s'installe), ce qui faisait aussi échouer l'installation groupée de la boîte à outils. La boîte à outils retombe désormais sur la version installée la plus récente ; preuve `tests/windows/mobile-toolchain.ps1`."
  - "Le 2026-12-17, ShipGlows.BackendSupervisor.ps1 lance désormais la commande du backend avant d'importer ShipGlows.DevServer.psm1 afin de démarrer le backend en parallèle du chargement du module, sous garde try/catch/finally (arrêt du Job Windows vérifié via repli natif si l'import échoue, sinon arbre du processus enfant, et détection rapide d'une sortie précoce sous verrou). Mesuré sur 5 démarrages isolés : médiane lancement->enfant ramenée de 13 120,5 ms à 11 894,2 ms (-1,23 s) et médiane lancement->prêt de 16 660,5 ms à 14 462,5 ms (-2,20 s ; import isolé médian 9 859 ms avant / 6 434 ms après, min 823 ms) ; preuve tests/windows/devserver-backend-supervision.ps1."
  - "Le 2026-12-15, le contrat `tests/windows/devserver-contract.sh` échouait sur un poste saturé (démarrage nu de pwsh 1,8 à 4 s contre 153 à 261 ms sur les runners hébergés) dans cinq cas de budget de temps, sans défaut de comportement : `start-detach` restait `reserved` parce que `npm ci` dépassait à lui seul l'échéance unique de 90 s (PID vu à 38–86 s, arrêt 24–37 s), une sonde de port isolée prenait ~1,9 s, l'import du module dans un job dépassait 30 s, la première réconciliation compilait le module (~1,2 s à froid). Les tests attendent désormais une condition avec un garde-fou et `devserver-cli-performance.ps1` met ses budgets à l'échelle de la vitesse de démarrage mesurée."
  - "Le 2026-12-15 vers 04:18–04:30, `tests/windows/devserver-backend.ps1` a échoué sur « Backend readiness failed » sans préfixe de remplacement, poste très chargé. Mesure : la commande du backend local ne démarrait que 24 à 35 s après le lancement de son superviseur (32 processus saturant 16 cœurs ; environ 3 s au repos), la chaîne de lancement ShipGlows consommant les 15 s du délai déclaré ; ni faux port libre ni arrêt d'un backend sain par le superviseur observés. Le délai déclaré part désormais du démarrage de l'exécutable déclaré dans le Job, la chaîne de lancement ayant sa propre borne de 120 s ; preuve `tests/windows/devserver-backend.ps1`."
  - "Le 2026-12-15, la session windows de shipglows_app/app (lancée vers 01:49) gardait `backend.status=ready` alors que le superviseur du backend s'était terminé sans rien écrire : seuls restaient le lanceur du Job, `start-local-runner.mjs --in-doppler` et `src/main.ts` (port 3210), orphelins de leur premier runner et du `doppler run` intermédiaire. Le superviseur lisait la copie de surface d'une seule session (statut et pid) et concluait à l'absence de l'application sur un seul échantillon négatif, puis ne tuait que l'arbre de son enfant, qu'une branche dont l'intermédiaire est terminé quitte. Il juge maintenant l'application par sessions de cible, sur trois constats consécutifs, et s'arrête toujours avec tout son Job en l'enregistrant ; preuve `tests/windows/devserver-backend-supervision.ps1`."
  - "Le 2026-12-15 vers 01:40, `s restart` de shipglows_app/app a refusé de relancer son backend local (« Backend port is occupied by an unverified or different backend ») : `scripts/start-local-runner.mjs` avait changé depuis le lancement, donc l'empreinte aussi, et l'ancien backend tenait encore le port 3210. L'arbre de processus y était rompu (le `doppler run` intermédiaire terminé) : un restart relance désormais ce backend lui-même quand il est vérifié comme celui de la surface, l'appartenance du listener au Job enregistré faisant foi ; preuve `tests/windows/devserver-backend-recipe-restart.ps1`."
  - "Le 2026-12-05 (commit ef4a1879), le DevServer Windows gère les serveurs Node simples (Express, Fastify…) déclarés via un bloc `server` dans `.shipglows.node.json` (`script` + `readiness` HTTP, priorité du `PORT` attribué et couverture `tests/windows/devserver-node-server.ps1`)."
  - "Le 2026-11-07 sur claiire, `s start -FlutterDevice android` a échoué une fois (« Flutter could not enumerate Android devices ») alors que l'émulateur tournait, puis a réussi sans autre changement. La cause reste inconnue, car le message confondait dépassement de temps et code de sortie. `flutter devices --machine` a pris 17 s puis 8,7 s sur le poste chargé, contre 0,1 s pour `adb devices` ; le choix de l'appareil passe depuis par adb, et l'échec de Flutter dit ce qui s'est passé."
  - "Le 2026-11-06, un `s restart` de claiire/app a échoué après l'arrêt de la session (« Registry lock stayed busy for 15 s ») : un `s status` d'une autre session tenait le verrou depuis 34 s, pendant un `s update` qui chargeait le poste. L'app est restée arrêtée. La cause de cette tenue longue n'a pas été établie (0,5 à 4 s mesurées ensuite) ; le démarrage attend désormais 120 s."
  - "Le 2026-11-06 sur claiire/app (web-server, port 3013), `s restart` capturé dépassait 420 s sans fuite de pipe : fin du processus et EOF du pipe coïncident à moins de 0,2 s sur 9 lancements. Un restart dure de 188 à 421 s selon la charge du poste, dont 112 à 248 s de compilation Flutter, et la commande rend la main 1,4 à 7,6 s après app.started. La réconciliation lançait un scan des processus par session Flutter terminée : le correctif ramène `s status` de 25-38 s à 12-16 s, sans gain mesuré sur la durée totale d'un restart. Une sonde HTTP toutes les 0,5 s sur le port empêche le frontend_server de démarrer tant qu'elle dure (échec à 600 s) ; il repart dès son arrêt, et une requête isolée ne gêne pas."
  - "Les 2026-10-31 et 2026-11-02 sur l'extension CommunityGlows (CRXJS + Vite 8, port 3010), `s restart` échouait par intermittence (« Configured port 3010 is … unavailable ») alors que le port se libérait, et `s start` échouait en lisant `dist\\chrome\\manifest.json` pendant que Vite l'écrivait ; `s restart` attend la libération du port de la surface (10 s) et la lecture du manifeste réessaie sur verrou ou JSON incomplet (2 s)."
  - "Le 2026-10-24 sur CommandGlows avec un Galaxy S21 mis en veille, la session Flutter Android passait à stopped mais `s start` répondait « Already running with verified Flutter configuration » puis « unexpected status: stopped », et `s restart` voyait « Application finished » pendant le build ; `s start` relance depuis une session stopped/error dont le superviseur survit, et `s stop`/`s restart` attendent que l'app soit éteinte sur le téléphone (am force-stop + pidof) avant de relancer."
  - "Le 2026-10-24 sur CommandGlows, `s start -FlutterDevice android` lançait le build alors que la plateforme Android demandée par compileSdk n'était pas installée ; Gradle la téléchargeait pendant le build jusqu'au délai. `s start` vérifie depuis compileSdk et ndkVersion contre `platforms/` et `ndk/` du SDK et refuse le lancement avec la commande sdkmanager exacte."
  - "Le 2026-10-24 sur CommandGlows, Gradle 8.14 refusait le build Android (« Java 25.0.3 incompatible with Gradle 8.14 ») : Flutter prenait le JBR 25 d'Android Studio avant le JDK 17 de ShipGlows, car seul `flutter config --jdk-dir` passe devant ce JBR ; l'installeur épingle depuis ce réglage et `s start` vérifie la compatibilité Gradle/JDK avant le build."
  - "Le 2026-10-24 sur CommandGlows avec un Galaxy S21, `s start -FlutterDevice android` abandonnait après 10 minutes (« Flutter supervisor timed out before app.started ») alors que le premier build Gradle à froid progressait encore ; Android suit depuis la même fenêtre sensible à la progression que Windows (coupure après 10 min sans écriture Gradle, plafond 30 min) et annonce qu'un premier build Android peut être long."
  - "Le 2026-10-24 sur commandglows_app, une session profile Windows laissait vides le stdout.log et le stderr.log annoncés par `s status`, et cachait le VM service et DevTools dans flutter-launch ; `s status` affiche depuis ces URI et les journaux réellement écrits."
  - "Le 2026-10-23 sur CommunityGlows, un `tauri android dev` lancé par une autre session a remplacé sans message la session Tauri Windows et écrasé son stderr.log ; chaque cible a depuis sa propre session, ses logs par lancement, et un second Tauri exige un choix explicite."
  - "Le 2026-10-30, `s restart` arrête le binaire Windows Tauri exact déduit de Cargo.toml et ses descendants avant de relancer ; `s status` qualifie le frontend par sa réponse HTTP et garde une grâce de démarrage bornée après une sonde transitoire en erreur."
  - "Le replay du 2026-09-04 confirme que `shipglows update status` s'exécute dans le PowerShell géré et que `shipglows update runtime` reste accepté comme forme de compatibilité sans verrouiller `s.exe`."
  - "Le replay du 2026-09-01 confirme que la boîte à outils CLI machine génère un verrou mise limité à windows-x64 sans toucher aux lockfiles des projets."
  - "Le parcours Flutter Android du 2026-08-30 sélectionne un appareil explicite ou démarre l'AVD ShipGlows_API_36 avant une session live supervisée."
  - "Le parcours Flutter Windows du 2026-08-30 privilégie une session live supervisée et crée un raccourci Dev distinct des builds figés."
  - "Le replay ToolGlows du 2026-08-28 a corrigé la séparation des lignes du guide ENVIRONMENT.md et la comparaison des timestamps JSON PowerShell 7 qui transformait à tort un processus vivant en projet arrêté."
  - "Le parcours guidé du 2026-08-28 nomme clairement projet web, app Flutter et extension Chrome dans l'aide, le statut, le dashboard, l'enregistrement et les actions Start/Open."
  - "The 2026-08-27 installed ToolGlows replay removed a hidden 60-second clamp so extension readiness honors the caller's 90-second startup budget."
  - "The 2026-08-27 installed ToolGlows replay removed the npm-only option separator from pinned pnpm extension launches so Vite binds the requested IPv4 loopback host."
  - "The 2026-08-27 installed-runtime replay now re-registers existing projects before environment migration so registry and durable project kind remain coherent."
  - "The 2026-08-27 browser-extension adapter recognizes explicit Chrome development surfaces, honors pinned pnpm through Corepack, and records unpacked-extension guidance instead of claiming an ordinary web URL."
  - "Migrated without content loss from local/README_WINDOWS.md under the canonical documentation governance contract."
  - "PowerShell reserves gp for Get-ItemProperty; ShipGlows now installs a policy-gated add/commit/push gp profile function and a profile-independent raw gpush fallback."
  - "The Windows installer writes a static global development environment and the CLI writes one active server URL file per project."
  - "The 2026-08-14 runtime contract distinguishes direct and deferred Codex tool discovery before declaring configured Playwright unavailable."
  - "The 2026-08-15 Windows runtime registers monorepo surfaces independently and reserves their ports transactionally."
  - "The 2026-08-15 Windows project catalogue reuses one bounded scan across every menu and keeps live status authority in the registry."
  - "Native Windows full packages the reproducible-environment command so s env works from the installed runtime rather than only from a source checkout."
  - "The first live Tauri update led to explicit phase/input progress and final-state re-observation for mise, Firebase, Claude/Codex MCP, and localized Flutter diagnostics."
  - "The 2026-08-23 Windows maintainer surface clones or validates the owner repository and enforces one Codex ShipGlows entrypoint channel without accepting generic all/components as authority."
  - "The 2026-08-23 Flutter repair reconverges the managed SDK PATH on every validated rerun and separates Visual Studio C++ readiness from aggregate Flutter Windows build readiness."
  - "The 2026-08-23 stale-session repair lets the DevServer resolve a complete non-reparse ShipGlows-managed Flutter SDK even when its parent process predates the persistent PATH update."
  - "The 2026-08-24 Windows toolbox contract installs provider CLIs machine-wide while activating MCPs only in registered projects from project evidence, with generated agent files excluded locally from Git."
  - "The 2026-08-24 CommunityGlows retest made npm argv, failed-start diagnostics, durable registration ports and inferred Tauri environment status deterministic."
  - "Le 2026-12-06 (commits 4be85f94 et 1fabd0f6), le runtime PowerShell géré expose `-Envelope`, `-ExitCodes sysexits`, l'isolation `stderr` sous `-Json`/`-Envelope` et le routage `shipglows schema|run|workflow|mcp` empaqueté dans `ShipGlows.RuntimeFiles.json` (`cli/contract/*.py`)."
next_review: "2027-06-06"
next_step: "/103-sg-verify Windows operator guide"
---

# ShipGlows - Installation pour Windows

## Dépendances de démarrage entre surfaces

Une surface peut déclarer des surfaces DevServer à démarrer avant elle dans
`.shipglows.startup.json` :

```json
{
  "schemaVersion": "shipglows.startup.v1",
  "dependencies": ["my-project/api", "shared-services/identity-site"]
}
```

Les chemins sont relatifs à la racine du workspace ShipGlows, sans chemin absolu,
segment `.`/`..`, lien symbolique ni jonction, et doivent désigner une surface
Windows exécutable sans ambiguïté. Le lanceur valide d'abord le graphe complet,
les manifestes de démarrage et les déclarations de backend, puis démarre les
dépendances transitives dans l'ordre avant la surface demandée. Un cycle, une
dépendance absente ou invalide bloque le lancement de la surface. Les surfaces
dépendantes restent gérées séparément : arrêter la surface parente ne les arrête
pas, car elles peuvent être partagées.

## Backend obligatoire au lancement

Chaque surface exécutable déclare `.shipglows.backend.json` à sa racine. Le contrat
`shipglows.backend.v1` est fermé : les sept champs ci-dessous sont obligatoires ;
les champs inconnus ou dupliqués sont refusés. Aucun manifeste n'est créé ou hérité
automatiquement, même pour un site statique ou une extension. Les projets existants
sans déclaration sont bloqués au prochain lancement ou redémarrage ; leur session
active reste intacte en cas de refus du backend.

Les skills examinent d'abord la configuration et la documentation de la surface.
Si une information nécessaire au lancement, à la réutilisation ou à un test dépendant
du backend reste inconnue, ambiguë ou inaccessible, ils demandent uniquement les
faits manquants en expliquant leur utilité, sans demander de secrets. Ils poursuivent
les travaux indépendants et préservent la session existante. Cette règle concerne
les projets actuels et futurs ; elle ne bloque pas les checks statiques ou tests
unitaires isolés. Une réponse renseigne le contrat mais n'autorise pas à elle seule
une modification des projets ou une opération fournisseur.


Exemple de backend distant (remplacer l'URL par le contrôle de santé du projet) :

```json
{
  "schemaVersion": "shipglows.backend.v1",
  "provider": "http",
  "mode": "remote",
  "reason": null,
  "command": null,
  "dependencies": [],
  "readiness": {
    "url": "https://backend.example/health",
    "statusCode": 200,
    "timeoutSeconds": 15
  }
}
```

Les fournisseurs acceptés sont `custom`, `convex`, `supabase`, `firebase` et `http`.
Ils identifient le service ; ils ne déclenchent aucune configuration de compte ni
commande implicite. `remote` vérifie seulement l'URL déclarée et interdit `command`.
Le contrôle effectue un GET, exige le code 2xx exact déclaré, refuse les redirections,
les identifiants dans l'URL, les paramètres de requête et les fragments. Le délai
est compris entre 1 et 120 secondes ; chaque requête est bornée à trois secondes.
La vérification distante est ponctuelle au lancement et à la réutilisation.

Pour `local`, déclarer une URL loopback, `reason: null`, au moins un fichier dans
`dependencies`, et une commande de cette forme :

```json
"command": {
  "executable": "node.exe",
  "arguments": ["backend/dev-server.mjs"],
  "authorized": true
},
"dependencies": ["backend/dev-server.mjs", "package.json", "package-lock.json"]
```

La commande s'exécute depuis la surface. L'exécutable `.exe` est résolu sur le PATH ;
les arguments sont transmis séparément, sans interprétation automatique par un shell.
Une CLI distribuée en `.cmd` exige une recette explicite via un exécutable approprié ;
aucun adaptateur fournisseur n'est deviné. Déclarer tous les scripts, configurations et
lockfiles influant sur le backend. Les fichiers doivent rester dans la surface, sans
jonction ni lien symbolique. Leur contenu et l'exécutable résolu participent à
l'empreinte. Les dépendances sont vérifiées, jamais installées par ce contrat.
Ne placer aucun secret dans le manifeste, les arguments ou les URL : la recette est
publique et son payload de lancement est conservé dans le répertoire runtime.

Pour un backend local lancé par ShipGlows, `timeoutSeconds` part du démarrage de
l'exécutable déclaré dans son Job Windows, pas du lancement du superviseur : le
superviseur démarre maintenant le processus du backend avant d'importer
`ShipGlows.DevServer.psm1` (les deux progressent en parallèle), et la chaîne de
lancement préalable (lanceur détaché, démarrage du superviseur) garde une borne de
120 s (jusqu'à 76 s mesurées auparavant sous saturation quand l'import était
sérialisé), au-delà de laquelle le lancement échoue (« The backend supervisor did not
start the declared command »).

Le backend local démarre caché dans un Job Windows supervisé, devient prêt avant
le lancement de l'application et s'arrête avec elle. La perte de son processus ou
de sa disponibilité arrête l'application et enregistre une erreur. Un port déjà
occupé n'est jamais adopté sans identité de processus et empreinte correspondantes.
Pour éviter toute collision entre projets, un backend local peut remplacer son port
fixe par `{BACKEND_PORT}` dans `readiness.url` (et dans `command.arguments`, avec
`{BACKEND_PORT_2}` en option pour une paire contiguë) : la CLI réserve alors sous
verrou de registre un port unique persistant dans la plage `3210`–`3399` (exclue des
allocations frontends), puis transmet `SHIPGLOWS_BACKEND_PORT`,
`SHIPGLOWS_BACKEND_PORT_2` (si paire) et `SHIPGLOWS_BACKEND_ORIGIN` au backend et à
l'application (préservés sous Doppler). Une surface compagne `mode: remote` peut
également déclarer `http://127.0.0.1:{BACKEND_PORT}/...` lorsque sa dépendance
`.shipglows.startup.json` fournit le backend local. Un port fixe déjà occupé par
une autre surface enregistrée nomme désormais le projet détenteur et suggère
`{BACKEND_PORT}`.
Si le superviseur lui-même est tué, la prochaine réconciliation signale la session
en erreur ; l'arrêt explicite de l'application reste disponible.
Le superviseur juge l'application par ses sessions de cible (n'importe quelle cible
vivante garde le backend), jamais par la copie de surface, et ne libère le backend
qu'après trois constats négatifs consécutifs : une requête de processus qui échoue
sous charge ne l'arrête plus. Si le backend s'arrête avant la fin du chargement du
module pendant que le lancement tient le verrou, le superviseur le constate sur trois
itérations consécutives et termine le Job sans attendre le délai maximal. Quand il
s'arrête (application partie, backend remplacé, perte de disponibilité, échecs
répétés de supervision ou échec de l'import du module après lancement), il note la
cause dans le `stderr.log` du lancement (`backend-launch\<instanceId>\`), enregistre
`backend.status` (`stopped`, ou `error` avec l'erreur de session quand le module est
chargé) puis termine tout son Job Windows, dont les processus qu'un lanceur
intermédiaire terminé a rendus orphelins (y compris via un repli Win32 natif si
l'import du module a échoué). Il ne termine que le Job dont il prouve être membre ;
sinon il retombe sur l'arbre de son enfant.
Quand la recette, une dépendance déclarée ou l'exécutable change, l'empreinte change :
`s start` ou `s restart` relance alors le backend local lui-même, à condition que le
processus qui tient le port soit vérifié comme le backend de cette surface (identité
du processus enregistré, Job Windows `jobName` du registre, et chaque processus à
l'écoute sur le port membre de ce Job ou descendant du processus enregistré). L'appartenance
au Job reste valable quand un lanceur intermédiaire s'est terminé (`doppler run`, runner
qui se relance lui-même), cas où l'arbre de processus est rompu. L'ancien backend est arrêté, la
CLI attend la libération du port (15 s au plus), lance le nouveau avec la nouvelle
empreinte et annonce « Local backend relaunched because its recipe or dependencies
changed ». La cible, le mode et l'environnement de la session sont conservés. Si le
nouveau backend ne démarre pas, l'erreur précise que l'ancien a déjà été arrêté.
Un port tenu par un processus inconnu, par le backend d'une autre session ou par un
enregistrement non vérifiable (sans Job, identité différente) reste refusé
(« Backend port is occupied by an unverified or different backend ») et ce processus
n'est jamais arrêté. Quand d'autres cibles de la surface tournent encore sur l'ancien
backend, le changement est refusé avant tout arrêt : `s stop` puis relancer.

L'exception pour une surface réellement sans backend est explicite et justifiée :

```json
{
  "schemaVersion": "shipglows.backend.v1",
  "provider": "none",
  "mode": "none",
  "reason": "Site statique sans API, compte utilisateur ni données persistantes.",
  "command": null,
  "dependencies": [],
  "readiness": null
}
```

Le registre conserve le mode, le fournisseur, l'empreinte SHA-256, l'état, l'heure de
vérification et, pour un backend local, l'identité du processus et du Job. Une session
réutilisée repasse le contrôle ; une ancienne entrée sans empreinte n'est pas
considérée comme vérifiée. Les actions Redémarrer du menu et de la CLI passent par
le même contrôle avant tout arrêt. Le contrat d'authentification Flutter reste
obligatoire : disponibilité backend, connexion utilisateur et accès API protégé
sont trois preuves distinctes.

## Diagnostic de configuration après clonage

Après l'enregistrement, le clonage exécute `s env prepare` et affiche la classification. Pour `repairable`, examiner le plan JSON puis lancer la commande exacte `s env prepare-apply -ProjectPath <path> -PlanDigest <digest>` affichée par la CLI. ShipGlows n'applique jamais cette réparation automatiquement et ne fabrique pas les manifests du projet, lockfiles, `.env` ou secrets.

La boîte à outils CLI installée pour toute la machine est un projet `mise`
isolé de vos dépôts. Son `mise.lock` est régénéré pour `windows-x64` après
l'installation des versions exactes ; il ne remplace ni ne modifie le lockfile
d'une application et ne déclenche aucune authentification fournisseur.

Si la dernière version publiée d'une CLI ne s'installe pas, `s update` garde la
version la plus récente déjà installée, l'épingle dans `mise.toml` et l'annonce
(« supabase 3.6.0 could not be installed; the machine CLI stays on 3.5.0 ») ;
`environment.md` indique alors `ready (3.5.0; 3.6.0 could not be installed)`. La
version publiée est retentée à chaque mise à jour. Sans version antérieure
installée, la CLI reste `pending`.

Un service inutilisé se désactive pour la machine dans `~/.shipglows/services.json` :
`{"schemaVersion":1,"disabledServices":["supabase"]}` (valeurs admises : firebase,
supabase, convex, vercel, clerk, auth0). À la mise à jour suivante, sa CLI sort de
la boîte à outils et son lanceur `.cmd` est retiré. Les agents ne reçoivent plus son
MCP, même si un projet contient encore sa configuration, et le menu de connexion ne
le propose plus. `environment.md` affiche `disabled (~/.shipglows/services.json)`.
Retirer le nom du fichier puis relancer `s update` réactive le service. Un fichier
illisible est ignoré avec un avertissement.

Si le diagnostic est `blocked`, le clone reste sur disque mais la commande échoue avec une erreur contextuelle. Corriger manuellement la source invalide puis relancer `s env prepare`; toute configuration existante inconnue ou invalide est préservée plutôt que remplacée.

## Runtime PowerShell

Sans argument, `s` affiche le menu fzf pendant la préparation d'une session
PowerShell qui sera réutilisée pour les choix suivants. Un choix effectué très
vite peut encore attendre la fin de cette préparation. Les commandes comme `s d`
gardent leur lancement direct ; sans fzf, le menu PowerShell reste disponible.

Les sélecteurs de projets affichent les noms du catalogue préparé ; le projet
choisi est vérifié avant l'action. Le dashboard conserve les états des processus.
Le menu Authentification affiche les outils sans interroger tous les comptes :
l'état est vérifié à l'ouverture de l'outil choisi. Les confirmations de connexion
et déconnexion sont conservées.

Lancez le DevServer avec `s` ou `shipglows-dev`; n'invoquez pas `shipglows-devserver.ps1` directement. Les commandes ciblées `shipglows update`, `shipglows update status`, `shipglows rename rio <nom>` et le routage contrat agent (`shipglows schema`, `shipglows run`, `shipglows workflow`, `shipglows mcp`) passent eux aussi par le runtime PowerShell 7.6.5 géré par ShipGlows. L'option `-Envelope` (avec `-ExitCodes sysexits` en option) émet l'enveloppe JSON à 7 clés sans modifier la sortie humaine par défaut ni le snapshot fermé `shipglows.cli-capabilities.v1`, et dès que `-Json` ou `-Envelope` est actif, tous les diagnostics caviardés sont dirigés vers `stderr` afin de garder `stdout` strictement JSON. L'ancienne forme `shipglows update runtime` reste acceptée et est normalisée vers la mise à jour canonique. La première installation complète en ligne peut acquérir l'archive épinglée. Le mode hors ligne ne fonctionne qu'après validation locale du runtime ; sinon, reconnectez la machine et relancez l'installateur complet. Un échec de SHA, d'archive, de sonde, de verrou ou une corruption conserve le pointeur actif précédent. Une mise à jour aboutit même si une autre commande `shipglows-dev.exe` tourne : le launcher en cours d'exécution est renommé en `*.shipglows-old-*`, puis supprimé à l'installation suivante. Si la mise à jour échoue, le retour arrière restaure tous les fichiers qu'il peut et nomme les autres.

Le contenu du runtime Windows est déclaré une seule fois dans `cli/windows/ShipGlows.RuntimeFiles.json` (`windows`, `bin`, `environment`, `cli`, qui inclut `cli/contract/*.py`). `install-shipglows.ps1` lit ce manifeste dans l'archive avant d'extraire, puis en dérive l'extraction, la copie, les chemins gérés et la validation du paquet d'environnement. `install-devserver.ps1` en dérive les copies vers `runtime/bin`. Un fichier déclaré mais absent de l'archive fait échouer l'installation en le nommant. Pour ajouter ou retirer un fichier du runtime, modifiez uniquement ce manifeste.

## 🎯 Options d'installation

Windows offre un parcours PowerShell natif sans WSL pour les tunnels et le
développement local. WSL/Git Bash restent des alternatives facultatives, mais
ne sont pas requis par le parcours Shadow PC.

---

## ✅ Option 1: PowerShell natif (recommandé sur Shadow PC)

**Avantages:**
- ✅ Pas besoin de WSL ni de virtualisation imbriquée
- ✅ Tunnels SSH avec OpenSSH natif
- ✅ DevServer natif Astro, Vite, extensions navigateur, serveurs Node déclarés, Python/FastAPI et Flutter Web, plus chaîne Flutter Android, en mode full
- ✅ Clone et registre local des dépôts directement dans `%USERPROFILE%\ShipGlows`
- ✅ Git, GitHub CLI, Node/npm, pnpm et uv installés automatiquement en mode full
- ✅ Android Studio proposé pour Android/Firebase Device Streaming et Visual Studio Community C++ pour compiler Flutter Windows
- ✅ Proposition groupée des agents Codex, Claude, OpenCode, Kilo ou Gemini manquants
- ✅ Boîte à outils versionnée Firebase, FlutterFire, Convex, Vercel, Supabase, Clerk et Google Cloud installée globalement pour la machine
- ✅ MCP activés uniquement dans les projets enregistrés selon leurs manifests et preuves Git, via les formats locaux natifs de chaque agent
- ✅ WSL proposé séparément et facultativement ; Turso Cloud proposé uniquement après initialisation d’Ubuntu, sans authentification automatique

1. **Lancer le bootstrap unique ShipGlows:**

   Le script installe automatiquement OpenSSH Client si nécessaire. Windows
   affichera une demande UAC et Windows Update doit être accessible.

   Le même endpoint public fournit automatiquement la variante PowerShell :

   ```powershell
   $installer = Join-Path $env:TEMP 'shipglows-install.ps1'
   curl.exe -fsSL 'https://shipglows.com/shipglows-script?format=powershell' -o $installer
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer
   ```

   Sans `-InstallMode`, le script propose les tunnels SSH, le DevServer local
   complet, ou le poste mainteneur ShipGlows. Le troisième choix clone ou
   valide `%USERPROFILE%\ShipGlows\shipglows`, retire le plugin public Codex
   concurrent et relie les skills directement au clone éditable.

   Pour automatiser exactement le poste mainteneur :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer -InstallMode full -InstallSurface maintainer
   ```

   Les valeurs génériques `full`, `all`, `skills` et l’ancien alias `corpus`
   ne sélectionnent jamais ce canal propriétaire. Les utilisateurs Codex
   ordinaires conservent le plugin public.

   Pour forcer une version ou un tag précis :

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer -Version v1.2.3
   ```

   `-Branch`, `-Tag` et `-Ref` sont aussi acceptés comme alias.

   Le bootstrap résout la branche, le tag ou le SHA demandé vers le commit
   canonique GitHub, puis télécharge uniquement son archive publique immuable sans Git. Il installe
   automatiquement Gum dans le runtime ShipGlows pour le menu interactif,
   puis installe Git, GitHub CLI, Node LTS, pnpm, uv et un commit Flutter résolu.
   Les installations Flutter/Dart, JDK 17 et Android SDK externes valides sont
   réutilisées sans remplacer leurs variables ni le `PATH` ; dans tous les cas
   le JDK retenu est épinglé pour Flutter par `flutter config --jdk-dir`, car
   Flutter préfère sinon le JBR d'Android Studio. Sinon JDK 17 est
   installé dans le profil utilisateur avant la présentation des conditions
   Android; les archives ZIP sont vérifiées et les packages ciblent Android 36.
   La question émulateur n'est posée que si
   l'émulateur, l'image Android 36 ou `ShipGlows_API_36` manque. Un état partiel
   propose une réparation; un état complet supprime la question. Si l'accélération
   n'est pas prouvée, ShipGlows prévient
   du risque de lenteur ou d'échec mais laisse l'opérateur choisir; une réponse
   positive installe l'émulateur, l'image Android 36 et crée `ShipGlows_API_36`
   avec une progression visible. Un téléphone réel reste l'alternative. Les licences
   Android restent à confirmer dans leur flux officiel. En non-interactif,
   `sdkmanager --licenses` est signalé comme action en attente. L'émulateur
   accéléré requiert toujours une virtualisation prouvée; sans elle, l'AVD reste
   installé mais le mode logiciel n'est qu'un diagnostic qui peut être inutilisable
   ou ne jamais terminer son démarrage. Une proposition groupée distincte liste
   ensuite uniquement les gros outils IDE manquants. Android Studio apporte l'IDE
   Android et l'accès à Firebase Device Streaming; Visual Studio Community 2022
   avec « Desktop development with C++ » apporte le compilateur Flutter Windows.
   Une installation déjà complète supprime la question et un Visual Studio partiel
   reçoit uniquement le workload manquant. La progression reste visible et aucun
   redémarrage Windows n'est automatique. L'authentification Firebase, le choix du
   projet, la facturation et la réservation d'un appareil distant restent à faire
   personnellement dans Android Studio. ShipGlows propose aussi d'ouvrir les
   paramètres Developer Mode sans modifier le registre; ce réglage est distinct
   de l'accélération de l'émulateur. Codex, Claude, OpenCode, Kilo et Gemini manquants sont proposés dans une
   question groupée, sans authentification. La boîte à outils versionnée Firebase,
   FlutterFire, Convex, Vercel, Supabase, Clerk et Google Cloud est installée au
   niveau de la machine, indépendamment des projets détectés. Dans chaque projet
   enregistré, ShipGlows déduit ensuite l'inventaire MCP de ses manifests et de
   ses preuves Git, puis écrit uniquement les configurations locales natives des
   agents installés pour Dart/Flutter, Playwright, Firebase, Convex, Clerk,
   Supabase, Vercel et GitHub officiel en lecture seule lorsque ces outils sont
   pertinents. Ces fichiers propres à la machine sont ajoutés à
   `.git/info/exclude` et ne doivent pas être commités. Les configurations de
   projet divergentes sont préservées en parcours ordinaire; le parcours
   mainteneur peut reconverger les fichiers ShipGlows enregistrés et retirer les
   anciennes entrées globales connues. Le MCP Google Cloud reste au catalogue
   jusqu'à sa sélection explicite pour un projet.
   `clerk init`, le lien d'application, les SDK projet et toute authentification
   restent explicites.
   Aucune authentification n'est démarrée. Il ne demande ni
   `sudo`, ni WSL, ni `autossh`. Au premier accès aux dépôts privés, GitHub CLI
   ouvre son authentification officielle dans le navigateur; ShipGlows ne lit
   et ne stocke jamais le token.
   Après installation, `s a` ouvre le tableau **Authentication**. Il affiche
   uniquement `connected`, `disconnected`, `unknown`, `unavailable` ou
   `project-required`, puis lance le flux officiel du CLI choisi. Les déconnexions
   demandent confirmation; ShipGlows ne lit jamais les sorties de compte ni les
   jetons. Le rapport d'environnement distingue aussi `playwright`,
   `playwright-cli`, Playwright MCP, la révision Chromium et la disponibilité motion.

   Le bootstrap teste l'exécution réelle de WSL (`wsl.exe -e sh -lc "printf ok"`)
   au lieu de considérer la seule présence de `wsl.exe` comme une preuve de
   fonctionnement. Si WSL est bloqué par la virtualisation de la VM, le
   parcours PowerShell natif est utilisé.

3. **Lancer le DevServer:**
   ```powershell
   s
   ```
   `shipglows-dev` reste disponible comme commande explicite. Ces commandes
   n'utilisent pas le profil PowerShell, donc elles fonctionnent aussi quand
   l'execution des scripts de profil est interdite.
   Le même lanceur expose `s env inspect`, `s env plan`, `s env apply`,
   `s env verify` et `s env status`. Ces commandes lisent le contrat
   reproductible du projet et délèguent les versions de Node/pnpm à `mise`;
   elles ne lancent jamais `pnpm install` automatiquement. `inspect`, `plan`,
   `verify` et `status` ne demandent aucune initialisation du DevServer.
   Sans manifest ShipGlows explicite, Windows déduit aussi Node et pnpm depuis
   `package.json`, puis Cargo et la cible Tauri depuis `src-tauri/Cargo.toml` ou
   `@tauri-apps/cli`. Un manifest Flox limité à Linux est affiché comme
   incompatible sous Windows. Aucun de ces contrôles n'installe Rust : Cargo et
   Tauri restent bloqués avec l'action requise, et `verify`/`status` terminent
   avec le code `4` tant qu'un projet détecté n'est pas prêt. Un dossier sans
   source ni capacité gérée reste valide.
   Le menu interactif principal propose `n  Navigate to a project` : il permet
   de choisir un projet puis ouvre un PowerShell enfant dans son dossier
   (`exit` revient au shell initial).
   Les raccourcis imbriques compatibles Windows sont aussi interprétés par le
   lanceur `.cmd`, sans alias ni profil PowerShell. Par exemple, `s d` affiche
   le dashboard et `s m n` permet de choisir un projet puis ouvre un PowerShell
   enfant dans son dossier (`exit` revient au shell initial). `s h` affiche la
   liste des raccourcis disponibles. Les actions Linux liées à Flox, PM2 ou
   Caddy ne sont volontairement pas annoncées sous Windows.
   Git, GitHub CLI, Node/npm, pnpm et uv sont préparés par ShipGlows. Le dossier
   global de pnpm v11 est ajouté automatiquement au `PATH` utilisateur et la
   commande est réellement vérifiée avant d'afficher `[ok]`. Des wrappers
   `.cmd` prioritaires permettent aussi d'utiliser `npm`, `pnpm` et les agents
   lorsque Windows interdit les shims PowerShell `.ps1`. Flutter
   Web est disponible si vous avez accepté son téléchargement dans le prompt.
   Quand leurs noms ne sont pas déjà occupés, ShipGlows installe également les
   raccourcis d'agents habituels sans profil PowerShell : `c` pour Claude,
   `co` pour Codex, `cor` pour `codex resume`, `oc` pour OpenCode et `kc` pour
   KiloCode. `gpush` exécute toujours `git push`. Lorsque la politique
   PowerShell autorise les profils utilisateur, ShipGlows remplace explicitement
   l'alias natif `gp` (`Get-ItemProperty`) par une fonction `gp` qui exécute
   `git add -A`, crée un commit, puis pousse. `gp "message"` choisit le message
   du commit ; `gp` seul génère un message daté. Si une étape échoue, les
   suivantes ne sont pas lancées. Sinon `gpush` reste le raccourci compatible
   pour un push brut. Une commande
   préexistante n'est jamais remplacée silencieusement.
   Flox, PM2, Caddy et autossh sont remplacés par les commandes natives et le
   registre ShipGlows. Le backend Windows ignore entièrement `.flox` : il ne
   lit ni ses paquets, ni ses variables, ni ses hooks. Il découvre les apps à
   partir de leurs manifests natifs (`package.json`, `pubspec.yaml`, etc.).

### Choisir le bon parcours : site, app ou extension Chrome

ShipGlows détecte la surface exécutable à partir de ses manifests, puis affiche
un libellé compréhensible dans `s help`, `s status`, le dashboard et les
sélecteurs. Après un clone ou un enregistrement manuel, la CLI donne directement
la prochaine commande à lancer.

| Votre projet | Ce que ShipGlows affiche | Parcours |
| --- | --- | --- |
| Site Astro/Vite ou API Python/FastAPI | `Web project` et `URL :<port>` | Start prépare le serveur, Open ouvre l'URL locale. |
| Serveur Node déclaré (recette `server`) | `Node server` et `URL :<port>` | Start lance le script déclaré et attend son chemin de disponibilité ; Open ouvre l'URL locale. |
| Application Flutter Web | `Flutter app` et `App :<port>` | Start prépare la session gérée, Open ouvre la session Chrome visible avec le cycle Flutter. |
| Extension Chrome CRXJS | `Chrome extension`, `HMR :<port>` et `dist\chrome` | Start construit Manifest V3 et lance HMR, Open ouvre le gestionnaire Chrome et le dossier à charger. |

Le parcours complet et copiable est :

```powershell
s start -ProjectPath "C:\chemin\du\projet"
s status -ProjectPath "C:\chemin\du\projet"
s open -ProjectPath "C:\chemin\du\projet"
s stop -ProjectPath "C:\chemin\du\projet"
```

Sans console interactive (outil d'agent, CI, entrée redirigée), aucun sélecteur
ni aucune question ne s'ouvre. `s stop` sans `-ProjectPath` arrête le projet
enregistré qui contient le dossier courant, sinon l'unique projet en marche
sous ce dossier ; sinon il échoue aussitôt (code 1) en donnant
`s stop -ProjectPath <chemin>` pour chaque projet en marche. Les autres
commandes qui devraient choisir un projet ou demander une valeur échouent de
même en demandant `-ProjectPath` (ou `-RepositoryUrl`).

Le menu interactif propose les mêmes actions, avec `Open / load project`. Si
Open reçoit un projet arrêté, ShipGlows explique son type et redonne la commande
Start exacte au lieu de laisser croire qu'une URL manque.

Pour une extension Chrome, le port affiché sert au HMR : ce n'est pas l'adresse
d'un site. Après Open, activez **Developer mode** dans `chrome://extensions`,
choisissez **Load unpacked**, puis sélectionnez le dossier qui contient le
`manifest.json` produit : `dist\chrome` pour CRXJS, `dist` quand le build écrit
le manifeste directement dans `dist\`, `.output\chrome-mv3-dev` pour WXT.
ShipGlows lit ce dossier depuis le build réel et l'annonce dans `s status` et
`ENVIRONMENT.md`. Une extension simple (ni WXT ni CRXJS) sans aucune dépendance
npm n'a pas besoin de `node_modules` : son script `dev:chrome` suffit. ShipGlows ouvre les deux emplacements utiles, mais n'installe jamais silencieusement l'extension
dans votre profil personnel. La détection automatique actuelle couvre les
projets qui déclarent `@crxjs/vite-plugin` et un script `dev:chrome`; les autres
stacks d'extension ne sont pas annoncées comme prises en charge sans preuve.

Deux tolérances bornées évitent de faux échecs pendant que le bundler travaille :

- `manifest.json` est lu avec partage en écriture. Un fichier verrouillé, vide ou
  tronqué par une écriture en cours est relu toutes les 200 ms pendant 2 s au plus
  avant d'être déclaré invalide ; les contrôles reparse point, taille (1 Mo) et
  `manifest_version`/`name`/`version` restent inchangés.
- `s restart` sur un port configuré attend, pendant 10 s au plus (sonde toutes les
  250 ms), que l'ancien processus de la même surface libère son propre port avant
  de le réserver. Un port tenu par une autre surface ou un autre processus n'est
  jamais repris : au-delà du délai, l'erreur « Configured port N is unavailable »
  indique le processus qui le détient (nom et pid) quand il est connu.

#### Variables publiques Doppler pour une surface Node

Un fichier optionnel `.shipglows.node.json` (schéma `shipglows.node-recipe.v1`)
à la racine d'un site, d'une app Vite ou d'une extension déclare le scope Doppler
et la liste `publicEnvironment` des clés publiques à injecter. `s start` lance
alors la commande dans `doppler run --project … --config … --only-secrets <clés>
--no-fallback` : seules ces clés entrent dans le processus, jamais tout
l'environnement. Sans Doppler, le lancement est refusé ; `"doppler": "NONE"`
déclare une surface sans Doppler.

```json
{
  "schemaVersion": "shipglows.node-recipe.v1",
  "doppler": { "project": "replayglows", "config": "dev" },
  "publicEnvironment": ["CONVEX_URL"]
}
```

Le scope accepté par défaut est `dev`, `stg` ou `staging` (avec suffixe
`_…` facultatif). Une config de production (`prd`, `prod`, `production`) n'est
acceptée qu'avec `"productionPublicOnly": true` dans l'objet `doppler` : à
utiliser uniquement quand la surface doit parler au backend de production (par
exemple une extension qui réutilise la session de l'app hébergée) et que les
clés listées sont publiques. Les clés au nom de secret (`SECRET`, `PASSWORD`,
`TOKEN`, `PRIVATE_KEY`) restent refusées dans `publicEnvironment`.

Un site SSR qui a besoin de ses clés serveur (Clerk, Convex, Stripe…) déclare
`"inject": "all"` avec un `publicEnvironment` vide : `s start` lance alors
`doppler run --project … --config … --no-fallback` sans `--only-secrets`, et
toute la config entre dans le processus du serveur de dev. Ce mode n'est accepté
qu'avec une config `dev`, `stg` ou `staging`, jamais en production ni avec
`"doppler": "NONE"`. Les valeurs restent hors de la commande, du registre et des
logs ; `--no-fallback` n'écrit aucun cache local. `"inject": "public"` (défaut)
garde le filtrage par `publicEnvironment`. Une session déjà lancée est réutilisée
telle quelle : après un changement de recette, utiliser `s restart`.

```json
{
  "schemaVersion": "shipglows.node-recipe.v1",
  "doppler": { "project": "commandglows", "config": "dev" },
  "inject": "all",
  "publicEnvironment": []
}
```

Pilote SOPS (depuis le 2026-11-24) : une recette Node peut déclarer
`"sops": { "file": "secrets/dev.sops.env" }` à la place de `doppler`. `s start`
déchiffre alors ce fichier du dépôt en mémoire via `ShipGlows.SecretRun.ps1`,
avec les mêmes règles `inject` / `publicEnvironment`. Modèle, clés et commandes :
`shipglows_data/technical/sops-secrets.md`.

#### Serveur Node déclaré (Express, Fastify…)

Un serveur Node simple (sans Astro ni Vite) n'est jamais deviné depuis
`package.json` : il devient une surface gérée seulement quand sa recette
`.shipglows.node.json` porte un bloc `server`. Ce bloc nomme le script
`package.json` à lancer (`script`) et, en option, un chemin local de
disponibilité (`readiness`). La détection passe avant les autres signaux Node,
mais une recette sans bloc `server` ne change rien au classement des sites
Astro, Vite ou des extensions.

```json
{
  "schemaVersion": "shipglows.node-recipe.v1",
  "doppler": { "project": "contentglows_app", "config": "dev" },
  "inject": "all",
  "publicEnvironment": [],
  "server": { "script": "start", "readiness": "/health" }
}
```

`s start` installe les dépendances avec le gestionnaire du lockfile du projet
(`pnpm install --frozen-lockfile` via Corepack quand `packageManager` épingle
pnpm), puis lance `<gestionnaire> run <script>` dans `doppler run` (ou le
déchiffrement SOPS) avec les mêmes règles `inject` / `publicEnvironment`. Le
port attribué arrive dans `PORT` et l'emporte toujours sur une valeur Doppler ou
SOPS du même nom (`--preserve-env=PORT`, `-PreserveKeys PORT`). Avec
`readiness`, la session n'est prête que lorsque
`GET http://127.0.0.1:<port><readiness>` répond 2xx : un port ouvert ne suffit
pas. Le premier démarrage d'un serveur qui prépare un navigateur ou un bundle
peut être long ; le délai par défaut est de 300 s (`SHIPGLOWS_READY_TIMEOUT_SECONDS`
dans `.shipglows.env` pour l'ajuster). `ENVIRONMENT.md` indique le script et la
vérification de disponibilité.

#### Recette Doppler pour une API Python/FastAPI

Sans recette, `s start` cherche `app/main.py` puis `main.py` et lance uvicorn sans
secrets. Un fichier optionnel `.shipglows.python.json` (schéma
`shipglows.python-recipe.v1`) à la racine de la surface déclare la cible uvicorn
`app` (module `a.b:objet`, dont le fichier doit exister dans le projet) et le
scope Doppler. `s start` lance alors `doppler run --project … --config …
--no-fallback -- <python ou uv> -m uvicorn <app> --host 127.0.0.1 --port <port>` :
toute la config de dev entre dans le processus de l'API. Seules les configs
`dev`, `stg` ou `staging` (suffixe `_…` facultatif) sont acceptées, jamais une
config de production ; `"doppler": "NONE"` déclare une API sans Doppler. Sans
Doppler installé, le lancement est refusé. Après un changement de recette,
utiliser `s restart`.

```json
{
  "schemaVersion": "shipglows.python-recipe.v1",
  "doppler": { "project": "contentglows_app", "config": "dev" },
  "app": "api.main:app"
}
```

### Monorepos, registre et Flutter Web

Le DevServer détecte Astro, Vite, les extensions navigateur, les serveurs Node déclarés par une recette `server`, Python/FastAPI et Flutter Web à partir des
manifests et signaux de framework, jamais à partir d'un nom de dossier imposé.
Une racine de dépôt ou un monorepo enregistré explicitement peut donc produire
plusieurs surfaces. Chacune possède sa propre entrée de registre, son nom
qualifié, son port persistant, ses journaux et son `ENVIRONMENT.md`.

La recherche est volontairement bornée à trois niveaux sous la racine du
workspace (racine = niveau zéro), et trois niveaux sous une racine de projet
explicitement sélectionnée. Elle ignore les dossiers cachés, les dépendances,
les caches et les sorties de build. Une surface plus profonde ou sans manifest
reconnaissable doit être enregistrée directement ; ShipGlows ne prétend pas
reconnaître toutes les conventions de monorepo.

Le dashboard et tous les sélecteurs réutilisent le même catalogue. Un scan
linéaire alimente un index non autoritaire en mémoire et dans
`%LOCALAPPDATA%\ShipGlows\DevServer\project-index.json`. Le dernier index valide
s'affiche immédiatement, même après cinq minutes ; le menu le rafraîchit alors
et réconcilie les processus live en arrière-plan, puis adopte le résultat au
prochain affichage. Le premier rendu n'attend donc pas WMI/CIM ; chaque action
de cycle de vie revalide toujours son processus avant mutation. `Refresh` force un
scan synchrone. Clone, register et unregister conservent l'index utilisable mais
le marquent à rafraîchir. Les dates sont écrites au format invariant round-trip,
compatible PowerShell 5.1/Core et indépendant de la locale. Un index corrompu,
incompatible ou lié à un autre workspace est refusé et reconstruit atomiquement
avant usage. Le registre reste la seule
autorité pour le statut live, le port, les journaux et l'identité du processus.

`s project-catalog` publie en plus la liste des dépôts Git du workspace (un
dossier de premier niveau contenant `.git`) au format partagé avec Linux
`shipglows.cli-project-catalog.v1`, dans
`%LOCALAPPDATA%\ShipGlows\DevServer\cli-project-catalog.v1.json`, puis affiche
ce chemin (`-Json` affiche le contenu). Le serveur local de l'app ShipGlows lit
ce fichier au lieu de parcourir lui-même le workspace : la CLI est la seule
source de la liste des projets locaux.

Les commandes d'aide et de sortie évitent le chargement complet du DevServer.
Les modules d'authentification et les outils GitHub/update sont chargés seulement
quand leur action est ouverte.

Les noms affichés sont les chemins de lancement relatifs au workspace, avec `/`
comme séparateur. La navigation n'affiche que ce nom ; les autres actions peuvent
ajouter statut, type et port. La ligne choisie est toujours résolue vers le
`launchPath` canonique exact, puis le manifest est revérifié avant l'action.
Un `package.json` sans `scripts.dev` n'est pas une surface lançable.

La sélection et la réservation d'un port utilisent le même verrou interprocessus
que l'écriture du registre. Deux démarrages concurrents ne peuvent donc pas
réserver le même port pour deux surfaces. La migration d'une ancienne entrée
racine vers sa surface se fait par chemin exécutable et préserve les métadonnées
d'un processus dont l'identité est encore vérifiée.

Pendant l'installation des dépendances, aucun PID serveur n'est encore enregistré.
La réservation conserve donc l'identité de la CLI propriétaire (PID et heure de
démarrage) : tant que ce processus est vérifié, `s status` et les réservations
d'autres cibles préservent le bail, même au-delà de cinq minutes. Une CLI disparue
ou un PID réutilisé ne prolonge pas ce bail ; le délai historique de cinq minutes
depuis la réservation reste le repli, notamment pour les anciens registres sans
propriétaire. Le propriétaire est effacé avec le jeton après succès, échec ou arrêt.
La fixture `tests/windows/devserver-install-reservation.ps1` reproduit cette
concurrence entre processus avec un bail antidaté, sans installation npm réelle.

Un démarrage peut donc rester longtemps `reserved` sans PID : c'est l'installation
des dépendances qui tourne, et elle n'a pas de budget propre (seul le verrou
partagé d'installation est borné à 900 s). Sur un poste chargé, un `npm ci` trivial
de 3 s au repos a dépassé 70 s ; le budget de readiness web (300 s par défaut) ne
commence qu'après le lancement.

Le contrat `tests/windows/devserver-contract.sh` doit rester vert sur un poste de
travail chargé. Un test y prouve une propriété par une condition observée, avec un
garde-fou contre le blocage (pipes de capture fermés après la sortie de la CLI,
aucune sonde de port après celle qui a constaté l'échéance, extinction après
`stop`), ou met un budget calibré à l'échelle de la vitesse mesurée de l'hôte :
`devserver-cli-performance.ps1` multiplie ses budgets par
max(1, médiane du démarrage nu de pwsh / 260 ms), les runners hébergés gardant
exactement les budgets calibrés. Une échéance murale seule n'y prouve rien.

Lors de l'enregistrement, un port valide déjà présent dans `ENVIRONMENT.md` est
hydraté directement dans le registre s'il n'appartient à aucune autre surface ;
une collision reste à `0` et le fichier durable est réconcilié. Pour npm, un
`package-lock.json` ou `npm-shrinkwrap.json` sélectionne exactement `npm ci` et l'absence de lock
`npm install`. L'installation ne s'exécute que si le digest des manifests/locks
a changé, si le manager/les arguments diffèrent ou si les artefacts du framework
et du gestionnaire manquent ; un état versionné par projet, verrouillé
et remplacé atomiquement après succès seulement si les entrées sont restées
stables pendant l'installation, est conservé sous le runtime DevServer.
Le serveur est créé via WMI hors de l'arbre de handles du CLI :
un appelant qui capture stdout/stderr reçoit donc EOF après la readiness, tandis
que le serveur continue d'écrire dans ses logs durables. Avant de lancer l'enfant,
le wrapper s'assigne à un Job Object Windows nommé avec `KILL_ON_JOB_CLOSE` ; un
échec de création ou d'assignation bloque le lancement. Il reste vivant tant qu'un
descendant du job existe, même si un parent Node court a utilisé detached/unref puis
a quitté. Dans ce wrapper, un `Start-Process`
attendant le serveur redirige nativement stdout/stderr : les logs restent lisibles
sans encodage UTF-16/NUL et le wrapper reste propriétaire jusqu'au stop. Le token Flutter reste dans son
fichier owner-only et n'est pas encodé dans la commande. Le wrapper et le lancement
Flutter réutilisent exclusivement le PowerShell Core portable validé par ShipGlows,
sans recherche dans `PATH`. Si un processus Astro
ou Vite meurt avant d'être prêt, ShipGlows
arrête l'attente immédiatement, conserve une fin de stderr bornée et expurgée,
enregistre l'état `error` et renvoie un échec à la commande appelante. Stop termine
le Job Object exact et ne publie `stopped` qu'après disparition prouvée de l'identité
et du service ; sinon le registre reste inchangé et l'erreur est visible. Un stop
déjà accompli reste idempotent et efface toute erreur live obsolète.

`s start` et `s restart` rendent la main dès que la cible est prête ou en échec : sur Flutter web, la durée vient de la compilation (2 à 4 min sur claiire/app), pas d'un pipe resté ouvert. Ne pas sonder le port d'une cible `web-server` pendant son démarrage : des requêtes HTTP répétées (script, moniteur) retiennent la compilation jusqu'à l'échec à 600 s, alors qu'une requête isolée ne gêne pas. Attendre le retour de la commande, puis contrôler le port. Une fois lancés, `s start` et `s restart` attendent le verrou du registre jusqu'à 120 s, contre 15 s pour les lectures comme `s status` : un registre occupé retarde le relancement au lieu de laisser l'app arrêtée. `s status` ne prend pas de verrou de démarrage : il répond pendant un restart (12 à 28 s mesurés sur un poste chargé) et une passe de réconciliation n'énumère les processus qu'une fois.

Pour les projets web (dont Astro), l'attente de readiness suit le budget demandé par l'appelant, plafonné à 300 secondes. Un démarrage à froid d'un gros site Astro peut dépasser 60 secondes : ce plafond n'est plus de 60 secondes. Si le serveur ne répond toujours pas après 300 secondes, l'état passe à `error` avec la fin du log.

Flutter Web démarre silencieusement dans un Chrome headless dédié et contrôlé
par Flutter. Le registre ne passe à `running` qu'après les événements machine
`app.start` puis `app.started` ; une réponse HTTP ou TCP seule ne prouve pas que
l'application a exécuté `main()`. Pendant un build Flutter Windows actif, le
démarrage n'est interrompu qu'après 5 minutes sans écriture dans `build/windows`
ou `.dart_tool/flutter_build` (build bloqué) ou au plafond de 30 minutes ; un
premier build à froid qui progresse n'est donc plus coupé. Un build Flutter
Android actif suit la même règle avec une fenêtre de 10 minutes sans écriture
Gradle (sortie `build/`, `android/.gradle`, journaux du superviseur, et dans le
Gradle user home `caches/modules-2`, `daemon` et `wrapper/dists` parcouru en
surface), car le téléchargement de la distribution Gradle est un seul gros
fichier. L'action Open remplace cette session headless
par un Chrome visible toujours contrôlé par Flutter, afin de conserver le hot
reload. Start et Restart restent silencieux et recréent une session headless
gérée ; aucun navigateur ne s'ouvre avant l'action explicite Open.

L'onglet ouvert par Open est volontairement une session de développement
spéciale, avec son profil ShipGlows isolé. Ouvrir manuellement la même URL dans
Vivaldi ou dans un autre navigateur crée un client secondaire : le premier
chargement peut fonctionner, mais Flutter ne garantit pas son cycle DDC après
un rechargement. Pour tester et recharger l'application avec le hot reload,
utilisez donc Open et conservez l'URL exacte `http://127.0.0.1:<port>` ; ShipGlows
n'ouvre ni ne recommande l'alias `localhost` pour cette session.

Un petit superviseur persistant conserve le canal machine Flutter après la fin
de la commande CLI. Les modifications `*.dart` sous `lib/` sont regroupées sur
une fenêtre calme de 500 ms puis déclenchent `app.restart` en mode hot reload.
`s reload -ProjectPath <chemin> -Full` envoie à la place un hot restart
(`fullRestart: true`, quelques secondes) : l'état repart de `main()`, ce qui prend
en compte une table de routes ou un initialiseur modifié sans relancer la session.
Un reload refusé par Flutter (`result.code` non nul : erreurs de compilation,
`DevFS synchronization failed`, expiration du service de debug) fait échouer
`s reload` avec le code, la première ligne du message de Flutter et le chemin du
`flutter.stderr.log` de la session, au lieu d'annoncer un succès.
Un reload du watcher n'affiche rien : `flutter.reload.log` (copié en `reload.log`
avec les journaux durables) donne l'heure, l'id, la source (`watcher` ou `cli`) et
le résultat de chaque requête. L'attente d'une réponse est de 30 s.
Le canal local n'accepte que reload, restart, stop et open, avec l'identité secrète du
lancement, une taille et des délais bornés ; il n'exécute aucune commande libre.
Une session lancée avant une mise à jour garde l'ancien superviseur : relancez-la
une fois avec `s restart` pour obtenir `-Full`.

Chaque lancement Chrome reçoit un profil ShipGlows unique. Stop et Restart ne
recherchent un éventuel navigateur orphelin qu'avec le chemin exact de ce profil
et ne terminent jamais Chrome par son seul nom. Si le superviseur ne répond pas
à l'ordre stop, Stop et Restart terminent tous les processus dont la ligne de
commande cite le dossier de lancement privé de la session (superviseur, outil
Flutter, profil Chrome) ; la session n'est marquée `stopped` qu'une fois tous ces
processus disparus. Si le job de processus de la session a déjà disparu (le
superviseur qui a accepté l'arrêt ferme son job pendant que le port se libère,
ou la session date d'un runtime antérieur), Stop et Restart ne refusent plus
(« refusing an unverified stop ») : ils terminent seulement les processus vérifiés
de la session et exigent toujours la preuve d'extinction. Un port désormais servi
par une autre cible vivante du même projet (par exemple `web-server` après une
session `chrome` morte) n'est ni attendu ni fouillé à l'arrêt. Sans `-FlutterDevice`,
`s start` reprend la session vivante, sinon la dernière cible utilisée (si
`.shipglows.env` ne fixe pas `SHIPGLOWS_FLUTTER_DEVICE`), plutôt que la cible par
défaut. Le `pubspec.lock` du projet que `flutter pub get` réécrit après une
modification d'un paquet `path:` est enregistré comme résultat de l'installation,
et non plus signalé « Dependency inputs changed during setup ». Une erreur
inattendue de `s` affiche son message et sa pile d'appels. Pour Windows desktop, le registre
exige aussi l'état `running` du superviseur ; Stop et les échecs de démarrage ne
terminent que le runner Debug exact déclaré par le projet. Une défaillance
transitoire du lecteur de journaux ou de la connexion Debug reçoit au plus un
nouvel essai, après extinction prouvée de tous les processus attribués. Le mode historique `web-server`,
qui exige une connexion manuelle compatible avec Dart Debug, reste disponible
uniquement avec `SHIPGLOWS_FLUTTER_DEVICE=web-server` dans `.shipglows.env`.

### Flutter Web avec routes API locales

Une surface Flutter lancée en `-FlutterDevice web-server` qui contient un dossier `api/` (ou un `vercel.json` déclarant `functions`) sert `/api/*` sur le même port que l'application, par exemple `http://127.0.0.1:3031/api/auth/youtube`. Le web-server Flutter passe sur un port libre interne ; le reste (`/`, hot reload, WebSocket de débogage) continue de passer par lui.

- Méthode : `cli/windows/ShipGlows.ApiProxy.cjs`, un proxy Node sans dépendance. Les handlers Vercel `module.exports = async function handler(req, res)` reçoivent les helpers Vercel (`req.query`, `req.cookies`, `req.body`, `res.status`, `res.json`, `res.send`, `res.redirect`) ; le routage suit les fichiers Vercel (`[id].js`, `[...slug].js`, `index.js`).
- Env : le scope Doppler déclaré dans `.shipglows.flutter.json` est injecté au proxy, sans jamais afficher de valeur. Les defines publics de l'origine web locale (par exemple `REPLAYGLOWS_APP_URL`) sont appliqués après injection.
- Rechargement : les handlers CommonJS sont relus à chaque requête ; un changement de dépendance hors `api/` demande `s restart`.
- Journal : chaque requête `/api` est tracée dans `api.log` du dossier de lancement de la session (`[api] METHOD path status durée`), sans valeur d'environnement.
- Registre : la session porte `apiProxy: active` et `flutterWebPort` (port du web-server Flutter interne). Ce port est réservé comme un port de session : aucune autre surface ne le reçoit tant que la session vit.
- Limites : `vercel.json` (rewrites, routes, runtimes) n'est pas interprété ; seuls les fichiers `.js`, `.cjs` et `.mjs` sous `api/` sont routés ; `chrome` n'est pas routé par l'API.

Preuve attendue : `curl -i http://127.0.0.1:<port>/api/<route>` renvoie le handler (JSON ou redirection), et `curl -i http://127.0.0.1:<port>/` renvoie toujours l'application Flutter.

### Flutter Windows en développement

Sur Windows, une application Flutter qui contient une cible `windows/` utilise par défaut une session supervisée `flutter run -d windows`. Cette session est la boucle normale de développement : elle conserve les logs, recharge les changements Dart et empêche les lancements concurrents. Au premier démarrage réussi, ShipGlows crée le raccourci Bureau `<dépôt>-<surface> - Dev` (par exemple `dreamglows-windows_app - Dev`), qui démarre la session ou réutilise celle déjà active. La même règle vaut pour les serveurs de dev Tauri, Astro, Vite et Flutter web ; pour le web, le raccourci ajoute `-Open` et ouvre le navigateur une fois le serveur prêt. Un worktree Git ne reçoit jamais de raccourci. Au démarrage, les raccourcis ShipGlows du même projet sous un ancien nom, et ceux qui pointent vers un worktree ou un dossier disparu, sont retirés. Un raccourci non créé par ShipGlows n’est jamais écrasé, et un échec de raccourci n’empêche jamais le démarrage. Seul `shipglows-dev start` crée ces raccourcis : aucun raccourci fait à la main.

Le fichier `.shipglows.env` peut forcer `SHIPGLOWS_FLUTTER_DEVICE=windows`, `android`, `chrome` ou `web-server`.

`s start -ProjectPath <app> -FlutterDevice windows -FlutterMode profile` lance la même session supervisée en mode profile (`flutter run --machine --profile -d windows`), avec le wrapper Doppler et la projection de configuration publique du projet, pour mesurer les performances avec Flutter attaché. `-FlutterMode debug` est la valeur par défaut ; `.shipglows.env` peut déclarer `SHIPGLOWS_FLUTTER_MODE=debug|profile` durablement. Le mode fait partie de l’empreinte de session : passer de debug à profile redémarre la session gérée. Le registre mémorise `flutterMode` et `s status` l’affiche (`Live session | profile`). En profile, Flutter ne sait faire ni hot reload ni hot restart (« Restart is not supported in profile mode ») : la surveillance des sources est désactivée et `s reload` refuse en renvoyant vers `s restart … -FlutterMode profile`, qui reconstruit la session profile ; `s stop` ne change pas. Aucune session gérée n’utilise `--release` : les builds release passent par la publication d’artefacts.

`s start -ProjectPath <app> -FlutterDevice windows|android -FlutterEnvironment prd` lance la session debug (ou profile) contre le backend de production que la recette du projet déclare : le script `configurationScript` de `.shipglows.flutter.json` reçoit `--environment prd` et doit renvoyer des valeurs publiques uniquement (issuer, client id, URL). Doppler n’est jamais lancé pour `prd`, aucune portée secrète de production n’atteint une session de dev, et un projet sans recette refuse. `dev` reste la valeur par défaut ; l’environnement fait partie de l’empreinte de session, le registre mémorise `flutterEnvironment`, `s status` affiche `prd backend`, `s restart` sans option garde l’environnement de la session, et aucune session `prd` ne crée de raccourci Bureau. Usage : preuve de connexion en production sans build (migration Clerk, lot 7).

`s start -ProjectPath <tauri-app> -TauriEnvironment prd` lance la session Tauri desktop (jamais Android) contre le backend de production que le projet déclare dans `.shipglows.tauri.json` : `{"schemaVersion":1,"prd":{"beforeDevCommand":"<commande frontend sans Doppler>","publicEnv":{"VITE_...":"<valeur publique>"}}}`. La CLI remplace `beforeDevCommand` par cette commande dans la configuration de session, injecte les `publicEnv` (noms `VITE_*`, valeurs simples) et n'appelle jamais Doppler. Aucun raccourci Bureau, le registre affiche `prd backend`, `tauriEnvironment` est mémorisé pour `s restart` et la réutilisation de session. Le frontend prd ne se partage jamais (`-Frontend shared`) avec une autre cible. Si la session tourne déjà dans l'autre environnement, `s start -TauriEnvironment <env>` échoue au lieu de la réutiliser : `s restart -ProjectPath <tauri-app> -TauriEnvironment <env>` la bascule.

Les fichiers de build restent dans le cache ShipGlows et sont consultables par la commande d’accès aux artefacts ; ils ne créent pas de raccourci sur le Bureau. Le Bureau est réservé aux raccourcis des projets Dev. Une fois le build enregistré testé, la sortie brute du checkout (`build\windows\x64\runner\Release`, `build\app\outputs`) est supprimée : le cache conserve déjà les deux dernières générations validées.

### Plusieurs cibles d'un même projet

Chaque cible d'une surface est une session distincte du registre : Tauri
`windows` et `android`, Flutter `windows`, `android`, `chrome` et `web-server`,
et une cible unique (`web`, `chrome`, `obsidian`) pour Astro, Vite, Python, les
extensions et les plugins Obsidian. Démarrer une cible ne remplace jamais une
autre cible : `s start -ProjectPath <app> -FlutterDevice chrome` démarre à côté
d'une session `windows` déjà active, avec son propre port si le port de la
surface est déjà pris. Sans cible explicite, `s start` et le raccourci Dev
réutilisent la cible déjà active au lieu d'en lancer une autre.

Deux cibles Tauri se disputent le port `devUrl` du frontend. La seconde refuse
donc de démarrer tant que l'opératrice n'a pas choisi :

- `-Frontend shared` : la cible se branche sur le serveur Vite déjà lancé par
  l'autre (Tauri reçoit une configuration de session sans `beforeDevCommand`) ;
  les deux apps rechargent à chaud. Arrêter la cible qui sert le frontend arrête
  aussi celles qui y sont branchées, avec un message et un `lastEvent`.
- `-Frontend own` : la cible lance son propre frontend sur un port libre
  (`devUrl` surchargé, variable `PORT`) ; le frontend du projet doit lire `PORT`.
  Ce port secondaire n'écrase jamais l'URL durable d'`ENVIRONMENT.md`.
- `-Replace` : l'autre cible est arrêtée explicitement, et la raison reste
  visible dans son `lastEvent`.

`s status -ProjectPath <app>` liste chaque cible avec son état, son port (propre
ou partagé), son heure de démarrage, son PID, son appareil et son dossier de
logs ; `-Json` donne la même vue aux agents. Une cible Flutter en cours
d'exécution (debug ou profile) affiche aussi ses lignes `VM service` (`wsUri`
de `app.debugPort`) et `DevTools` (`app.devTools`) ; `-Json` expose
`vmServiceUri`, `devToolsUri` et `dtdUri` (`app.dtd`). Le superviseur les lit
dans le flux `flutter run --machine`, les écrit dans son `state.json`, et la
réconciliation du statut les recopie dans la session du registre ; l'arrêt les
efface. Ces URI contiennent le code d'authentification du VM service : ne les
copiez jamais dans un commit, une doc ou une fixture. `stop`, `restart`, `reload`, `logs`
et `open` acceptent `-TauriDevice` ou `-FlutterDevice` pour viser une cible, et
agissent sur toutes les cibles sinon. Les cibles d'une surface partagent son
backend, arrêté avec la dernière cible active, et leur installation de
dépendances, qui s'exécute une seule fois à la fois.

### Flutter Android en développement

`SHIPGLOWS_FLUTTER_DEVICE=android` active la même session live supervisée pour Android. `SHIPGLOWS_FLUTTER_DEVICE_ID=<id>` sélectionne explicitement un téléphone ou un émulateur connecté. Sans identifiant explicite, ShipGlows réutilise un appareil Android disponible, l'émulateur d'abord, puis par numéro de série ; si aucun n’est prêt, il démarre `ShipGlows_API_36`, attend que Flutter expose son identifiant, puis lance `flutter run -d <device-id>`. Le raccourci Dev réutilise ensuite cette session et conserve les logs ainsi que le hot reload.

Le choix de l'appareil se lit dans `adb devices`, qui répond en une fraction de seconde : ses numéros de série sont les identifiants de `flutter run -d`, et Flutter écarte les mêmes appareils non autorisés ou hors ligne. `flutter devices --machine` ne sert que si adb manque ou ne répond pas, et pour attendre l'émulateur qui démarre ; pendant cette attente, un inventaire raté n'y met pas fin. Son échec dit s'il s'agit d'un dépassement de temps ou d'un code de sortie.

Sur l'appareil, `localhost` désigne l'appareil lui-même. Avant le build, `s start` relie donc à l'ordinateur, avec `adb reverse tcp:<port>`, chaque port local que l'app appelle : URL locales des variables publiques (par exemple `API_BASE_URL`) et URL de disponibilité de `.shipglows.backend.json` quand elle est locale. La liaison est confirmée, sinon le démarrage échoue ; une session réutilisée la refait aussi. Pendant la session, le superviseur Flutter la vérifie toutes les 5 s et la refait si elle a sauté (câble rebranché, redémarrage d'adb) ; un appareil absent est réessayé au passage suivant, et `state.json` garde l'heure de la dernière réparation (`AdbReverseRestoredAtUtc`) ou l'erreur (`AdbReverseError`). `s open` la force sans attendre, et `s stop` la retire.

Si le build ou l'installation Android échoue, `s start` s'arrête dès que les journaux du lancement (`flutter.stderr.log`, `flutter.stdout.log`, y compris les lignes JSON du mode machine) contiennent un message terminal de Flutter (`Gradle task … failed with exit code`, `Error launching application on`) et affiche un extrait masqué avec le chemin du journal, au lieu d'attendre les 30 minutes. Les lignes brutes d'adb ou de Gradle (`INSTALL_FAILED_*`, `BUILD FAILED`) ne comptent pas : Flutter réessaie (désinstallation puis réinstallation, nouvelle tentative Gradle).

Flutter choisit le JDK du build Gradle dans cet ordre : `flutter config
--jdk-dir`, puis le JBR embarqué d'Android Studio, puis `JAVA_HOME`. Le JBR
d'Android Studio dépasse régulièrement ce que le Gradle du projet accepte (JBR 25
contre Gradle 8.14, qui s'arrête à Java 24) ; `JAVA_HOME` seul ne protège donc
jamais le build. L'installeur épingle le JDK 17 de ShipGlows via `flutter config
--jdk-dir` juste après l'avoir validé (idempotent, message « Flutter Android
builds now use JDK 17 … »). Avant chaque build Android, `s start` lit sans
sous-processus le `distributionUrl` de `android/gradle/wrapper/gradle-wrapper.properties`,
la table de compatibilité Gradle → Java (8.5→21, 8.8→22, 8.10→23, 8.14→24,
9.1→25 ; Gradle 9 exige Java 17) et le JDK effectif de Flutter (`jdk-dir` du
fichier `.flutter_settings`, sinon JBR d'Android Studio, sinon `JAVA_HOME`, version
lue dans son fichier `release`). En cas d'incompatibilité, avec
`SHIPGLOWS_AUTO_REPAIR` (défaut `true`) il épingle lui-même le JDK ShipGlows ou
un `JAVA_HOME` compatible et le dit ; sinon il refuse le lancement avec la
commande exacte `flutter config --jdk-dir "<jdk>"`. Un projet sans wrapper
Gradle n'est pas jugé.

Quand le téléphone s'endort ou que le câble USB est débranché, Flutter signale
`app.stop` : la session passe à `stopped` (ou `error`) alors que le processus
superviseur peut survivre quelques instants ou rester vivant. `s start` ne
confond plus cette session avec une session active : si l'état Flutter dit
`stopped` ou `error`, il l'arrête (« Previous android session … ended as
'stopped' while its supervisor was still alive … stopping it before relaunch »)
puis relance normalement, au lieu de répondre « Already running » et d'échouer
sur « unexpected status: stopped ». `s stop` d'une session Flutter Android éteint
aussi l'app sur le téléphone (`adb shell am force-stop <applicationId>`, lu dans
`android/app/build.gradle(.kts)`) et attend que `pidof` ne la trouve plus.
`s start` et `s stop` sur un téléphone physique retirent la clause
`immersive.navigation` de `settings global policy_control` (puis suppriment la
clé s'il ne reste rien) : une session adb qui a masqué la barre de navigation
est réparée au prochain démarrage ou arrêt géré. Les autres clauses
(`immersive.status`, `immersive.full`) restent. Un émulateur n'est pas modifié,
et un téléphone absent ne bloque pas.
`s restart` et un changement de configuration refusent de relancer tant que
l'app précédente tourne encore sur l'appareil, car le nouveau build la verrait
sinon se terminer (« Application finished ») en pleine installation. Un téléphone
absent ne bloque pas l'arrêt : il est seulement signalé.

Un projet Flutter sans dossier `android/` est refusé dès le départ, avant tout
contrôle d'outillage ou démarrage d'émulateur, avec la commande pour le créer
(`flutter create --platforms=android .`), au lieu d'attendre « Flutter supervisor
timed out ». À l'arrêt, un Job Windows déjà disparu après un arrêt accepté par le
superviseur est la fin normale de la session : l'avertissement « Managed process
job is unavailable » et l'arrêt forcé vérifié ne surviennent que si un processus
vérifié survit encore 3 s plus tard.

Quand un démarrage Flutter Android échoue ou dépasse son délai alors que le lien
adb a sauté au moins deux fois pendant le build (comptées par la surveillance
`adb reverse`, donc seulement si le projet relie des ports locaux), l'erreur le
dit : « The adb link to <serial> dropped N times during the build … check the
cable or USB port ». Une seule coupure n'est pas mise en cause.

Toujours avant le build, `s start` vérifie que le SDK Android installé contient
déjà ce que le build Gradle va demander : la plateforme `platforms/android-<compileSdk>`
(ou `platforms/android-<compileSdk>.0`) et le NDK `ndk/<ndkVersion>`. Depuis l'API 37,
sdkmanager nomme la plateforme de base `platforms;android-37.0` (et non
`android-37`) ; `android-36.1`, `android-37.1`… sont des plateformes mineures
distinctes qui ne satisfont pas `compileSdk = 37`. Le paquet proposé suit cette
convention : `platforms;android-<N>` jusqu'à 36, `platforms;android-<N>.0` ensuite. `compileSdk` et `ndkVersion` sont lus dans
`android/app/build.gradle.kts` (ou `build.gradle`) ; les valeurs
`flutter.compileSdkVersion` et `flutter.ndkVersion` sont résolues dans le
`FlutterExtension.kt` du SDK Flutter du projet (`flutter.sdk` de
`android/local.properties`, sinon le `flutter` de la commande). Le SDK Android est
celui de `sdk.dir` dans `android/local.properties`, sinon `ANDROID_HOME`,
`ANDROID_SDK_ROOT`, puis `%LOCALAPPDATA%\Android\Sdk`. S'il manque un paquet,
le lancement est refusé avec son origine et la commande exacte, par exemple
`"<sdk>\cmdline-tools\latest\bin\sdkmanager.bat" "platforms;android-36" "ndk;28.2.13676358"`,
car Gradle le téléchargerait sinon pendant le build (un NDK pèse plus d'un Go)
et le démarrage paraîtrait bloqué. Rien n'est installé automatiquement : les
paquets SDK exigent l'acceptation de leurs licences.

Le premier build Android d'un projet est long : Gradle télécharge sa
distribution (`gradle-8.x-all.zip`), les dépendances et parfois des composants
du SDK Android, souvent bien plus de 10 minutes. `s start` l'annonce avant
d'attendre quand `build/app` manque ou que la distribution nommée par
`android/gradle/wrapper/gradle-wrapper.properties` n'est pas encore dans le
Gradle user home, puis attend tant que Gradle écrit : la session ne passe à
`error` qu'après 10 minutes sans aucune écriture (« Flutter Android build
stalled ») ou au plafond de 30 minutes (« Flutter Android build timed out after
1800 seconds »), chaque message rappelant la cause probable et `s status` pour
les journaux. Le 2026-10-24, un Galaxy S21 sur CommandGlows était coupé après
10 minutes alors que « Running Gradle task 'assembleDebug' » progressait encore.

Les APK et AAB restent des sorties de release ou de validation autonome ciblée : installation, permissions, notifications, services, plugins natifs et comportement sans Flutter attaché. Ils ne remplacent pas la boucle de développement live.

### Tauri Windows en développement

Pour une surface Tauri imbriquée dans un workspace Node, `s start` résout le
gestionnaire de paquets depuis le même workspace que la préparation des
dépendances. La déclaration `packageManager` et le lockfile de la racine
déterminent ainsi la commande Tauri, y compris dans un sous-dossier comme `desktop`.

`s stop` et `s restart` arrêtent le Job Windows de la session et vérifient aussi
le binaire Tauri de ce projet dans `src-tauri\target\debug`, d'après le nom du
package Cargo dans `src-tauri\Cargo.toml`. Le processus et son arbre,
dont les enfants WebView2 encore attachés, sont arrêtés avant que l'état soit
enregistré comme stoppé ou qu'un redémarrage soit relancé. La comparaison porte
sur le chemin complet : un `app.exe` d'un autre projet n'est pas ciblé.

Pour `s status`, une réponse HTTP du port local configuré suffit à confirmer le
frontend prêt ; l'inventaire TCP système ne peut pas invalider cette réponse. Une
sonde initiale indisponible garde la session en `starting` pendant la grâce
bornée depuis son lancement, même si une première réconciliation l'avait marquée
`error`. La session reste en erreur après expiration si le frontend ne répond pas.

### Tauri Android en développement

`s start -ProjectPath <app> -TauriDevice android` (ou `SHIPGLOWS_TAURI_DEVICE=android` dans `.shipglows.env`) lance `tauri android dev --host 127.0.0.1` sur un téléphone branché en USB ; jamais de build release. `-TauriDeviceId <serial adb>` (ou `SHIPGLOWS_TAURI_DEVICE_ID`) choisit l'appareil. Sans lui, un seul appareil connecté est pris ; avec plusieurs, ShipGlows refuse et liste les serials (un téléphone en ADB sans fil se reconnecte seul et passait avant l'émulateur). Aucun émulateur n'est démarré. Un émulateur repris d'un instantané (quick boot) est refusé : Tauri y attend `init.svc.bootanim=stopped` sans délai et n'installerait jamais l'app ; démarrer l'AVD à froid (`-no-snapshot-load` ou « Cold Boot Now »). La session n'est prête que si l'app tourne et que sa date d'installation a changé (une copie précédente ou un lancement manuel ne suffit pas). Pour arrêter une seule cible : `s stop -ProjectPath <app> -TauriDevice android` ; les paramètres propres aux labos (`-TargetUrl`, `-Screenshot`…) sont refusés ailleurs, car PowerShell complète `-Target` en `-TargetUrl`. Avec plusieurs appareils, ShipGlows transmet à Tauri le nom qu'il reconnaît (nom Bluetooth d'un téléphone, nom d'AVD d'un émulateur) et refuse deux appareils de même nom.

Le téléphone joint le serveur Vite local par `adb reverse tcp:<port>`. Au démarrage, l'app est arrêtée sur le téléphone, puis la session devient `running` quand la nouvelle version y tourne (délai de compilation jusqu'à 30 min). Si l'app est installée mais ne tourne toujours pas 90 s plus tard, le démarrage échoue tout de suite, avec un renvoi vers `adb logcat` : elle plante probablement au lancement. Ce délai ne part que d'une date d'installation lisible et changée : un adb qui ne répond pas n'est plus pris pour une installation. Si Gradle ou adb annonce un échec (`BUILD FAILED`, `INSTALL_FAILED_…`) dans les journaux du lancement, le démarrage échoue aussitôt avec l'extrait, sans attendre le délai de compilation. `s open` rétablit `adb reverse` après un rebranchement du câble et le confirme ; si le téléphone est absent, il échoue avec un message clair. `s stop` retire `adb reverse`, arrête l'app sur le téléphone et restaure la barre de navigation d'un téléphone physique comme une session Flutter. Une session Android ne reçoit pas de raccourci Bureau.

Particularités du lancement Android :

- La surcouche `src-tauri/tauri.dev.conf.json` du desktop n'est pas appliquée : elle renomme l'identifiant, auquel le projet Android généré est lié.
- Le build Gradle rappelle `pnpm tauri android android-studio-script`. Sous un parent Corepack, ce `pnpm` imbriqué refuse de passer à la version épinglée (`ERR_PNPM_BAD_PM_VERSION`) : ShipGlows lance donc `pnpm` directement, qui choisit lui-même la version de `packageManager`.
- Une session `-Frontend shared` n'a pas de port de service propre, mais `s stop` retire quand même `adb reverse` sur le port du frontend partagé.
- Pour inspecter l'app sur le téléphone : `adb forward tcp:9333 localabstract:webview_devtools_remote_<pid>` (pid donné par `adb shell pidof <identifier>`), puis DevTools/CDP sur la page dont l'URL contient `tauri.localhost` ; chaque WebView native de réseau apparaît aussi comme une page distincte.

### Vérifier l'environnement et l'URL utilisés par un agent

Le parcours `full` écrit `%USERPROFILE%\.shipglows\environment.md`. Ce fichier
global statique indique Windows, PowerShell, Codex CLI, Python, Flutter/Dart,
l'état de la toolchain/licences/device Android, du package émulateur, de l'AVD
et de son accélération,
ainsi que la prochaine action Android,
Android Studio, le compilateur Flutter Windows, l'état Firebase Device Streaming,
Playwright et le DevServer natif. Chaque surface enregistrée reçoit aussi un fichier visible et
versionné `<racine-surface>\ENVIRONMENT.md`. Son bloc ShipGlows conserve le port
attribué et l'URL canonique sans écraser le reste du document. Le registre
Windows reste l'autorité pour l'état live, donc start/stop ne réécrivent pas la
documentation du projet.
Pour une extension, le bloc remplace l'URL de page par le port HMR et
`dist\chrome`, puis rappelle le parcours Start, Open, Developer mode, Load
unpacked et Stop. Un agent ou une opératrice reprenant le dépôt retrouve ainsi
la même prochaine action que dans la CLI.

Une réconciliation ou réinstallation qui lit temporairement le port `0` dans
le registre conserve un port valide déjà inscrit dans `ENVIRONMENT.md`. Au
prochain démarrage, ce port durable est réutilisé avec la même réservation
transactionnelle qu'un port demandé explicitement; il n'est remplacé par
`pending first ShipGlows start` que lorsqu'aucune affectation n'existe encore.

Un SDK Flutter géré et déjà valide reconverge son répertoire `bin` dans le
`PATH` utilisateur et dans le processus d'installation à chaque relance. Le
DevServer résout aussi directement ce SDK géré lorsque le terminal ou l'agent
parent a été ouvert avant la mise à jour du `PATH`; il exige alors les binaires
Flutter et Dart complets et refuse les chemins de réanalyse. Le superviseur
relit de même le `CHROME_EXECUTABLE` persistant lorsque la variable du processus
parent est absente, puis réapplique sa contrainte au cache Playwright géré. Le
rapport distingue le workload Visual Studio Desktop C++ de la disponibilité
Flutter Windows complète, qui exige aussi Flutter/Dart et Developer Mode. Si
Flutter remplace temporairement son cache Dart, attendre la fin de l'opération
bornée puis revalider les commandes ; l'absence instantanée de `dart.exe` ne
prouve pas à elle seule une corruption durable.

Le bloc géré porte le schéma explicite
`shipglows-project-environment/v2`. Un ancien bloc ShipGlows sans version est
considéré comme `legacy/v0` puis migré automatiquement lors d'un enregistrement,
d'un démarrage ou de la réconciliation de l'installateur. Le contenu placé hors
des marqueurs ShipGlows est conservé. Un schéma futur inconnu, des marqueurs
incomplets ou plusieurs blocs provoquent un refus sans réécriture du fichier.

Sous Windows, la priorité de port est : port demandé explicitement, variable
`SHIPGLOWS_ENV_PORT` du processus, `.shipglows.env` du projet, port durable de
`ENVIRONMENT.md`, registre persistant, puis premier port libre de `3000` à
`3100`. Quand le registre ne porte aucun port, `ENVIRONMENT.md` est consulté
avant l'allocation libre. Le numéro obtenu est
propre à la surface. Si ShipGlows lance la surface sur `3002` alors que le dépôt
déclare `3014`, `ENVIRONMENT.md` contient `http://127.0.0.1:3002`; `3014` reste
un fallback de lancement direct. `s open` refuse un statut inactif ou un port
non attribué dans le registre.

Le délai de disponibilité au démarrage vaut 300 s pour un projet web et 90 s
pour une extension ou un plugin Obsidian. Un projet plus lent au premier
démarrage (par exemple Astro 7 avec synchronisation du contenu) le déclare dans
son `.shipglows.env` avec `SHIPGLOWS_READY_TIMEOUT_SECONDS=<30-1800>` ; une
valeur hors de cette plage est refusée. Les sessions Flutter gardent leur propre
supervision.

Les journaux de chaque lancement vont dans
`%LOCALAPPDATA%\ShipGlows\DevServer\logs\<nom>-<empreinte>\<cible>\<date-heure>-<id>\`,
l'empreinte étant dérivée du chemin du projet : deux surfaces nommées `site`,
deux cibles d'une même surface ou deux lancements successifs ne partagent plus
leurs fichiers `stdout.log`, `stderr.log` et `setup.log`. Les cinq derniers
lancements de chaque cible sont conservés. Chaque session du registre garde le
chemin exact de ses journaux (`logPath`, `errorLogPath`, `setupLogPath`).

Une session Flutter a une seule source de vérité pour ses journaux en direct :
les fichiers `flutter.stdout.log` et `flutter.stderr.log` que le superviseur
écrit dans `%LOCALAPPDATA%\ShipGlows\DevServer\flutter-launch\<runId>\`, au fil
du flux `--machine`. Tant que ce dossier existe, `s status`, `s logs` et
`-Json` (`logPath`, `errorLogPath`, `logDirectory`) pointent vers lui. Le
dossier de lancement étant supprimé à l'arrêt, sa fin de journal (256 Kio
au plus, secrets masqués) et le résumé de `state.json` sont copiés une seule
fois dans le `stdout.log` / `stderr.log` durables : ce sont des journaux
post-mortem, jamais dupliqués pendant l'exécution.

Le schéma v1 existant est accepté puis migré par le même mécanisme d'écriture borné.

Une extension CRXJS n'est reconnue que si elle déclare `@crxjs/vite-plugin` et
expose explicitement `dev:chrome`. ShipGlows conserve son lockfile, honore une version exacte de pnpm
via Corepack, transmet le port HMR réservé, puis attend un Manifest V3 frais dans
un dossier Chrome pris en charge. `s open` ouvre le gestionnaire d'extensions et
le dossier non empaqueté; le chargement dans un profil personnel reste une action
explicite de l'opératrice.
Avec pnpm, les options `--host` et `--port` sont transmises directement au script;
le séparateur supplémentaire reste réservé au chemin npm.
La disponibilité d'une extension respecte le budget de démarrage de 90 secondes
demandé par le lanceur; elle ne le tronque plus silencieusement à 60 secondes.

La réinstallation du runtime repasse aussi les projets déjà enregistrés dans le
détecteur courant avant de migrer leur bloc d'environnement. Le registre et
`ENVIRONMENT.md` ne peuvent ainsi pas conserver deux types de projet différents
après l'ajout d'un adaptateur plus précis.

Pour Flutter, `.shipglows.env` accepte aussi
`SHIPGLOWS_DART_DEFINE_FILE=<chemin-relatif>` afin de transmettre durablement un
fichier JSON ou `.env` existant avec `--dart-define-from-file`, sans inscrire son
contenu dans les journaux. Le chemin doit rester dans le projet. Ce fichier de
valeurs peut être ignoré par Git lorsqu'il contient des secrets ; seule sa
référence appartient à la politique ShipGlows.

L'installateur maintient un bloc borné dans le fichier global natif de chaque
agent détecté : `%USERPROFILE%\.codex\AGENTS.md`,
`%USERPROFILE%\.claude\CLAUDE.md`, `%USERPROFILE%\.config\opencode\AGENTS.md`
et `%USERPROFILE%\.config\kilo\AGENTS.md`. Il ne remplace pas vos autres
instructions et n'enveloppe aucune commande. Ce bloc renvoie vers le fichier
d'environnement dynamique, demande de préférer un outil spécialisé réellement
appelable et rappelle d'inspecter l'inventaire direct puis différé ou recherchable.
Les apps et connecteurs ChatGPT ne sont pas automatiquement des outils CLI.

Pour recadrer un agent en cas de doute, utilisez :

```text
$shipglows context
```

Ce mode lit `%USERPROFILE%\.shipglows\environment.md`, le fichier
`ENVIRONMENT.md` du projet et son état live dans le registre. Il ne lance aucun
serveur. Avant de classer Playwright, il recherche aussi le namespace
`mcp__playwright__*` dans `ALL_TOOLS`, `tool_search` ou la surface équivalente,
puis utilise une sonde read-only minimale. S'il est configuré mais reste
introuvable après cette découverte, le mode le signale comme configuré mais non
exposé au lieu de dire qu'il est absent.

4. **Ou exécuter le script d'installation depuis une copie existante:**
   ```powershell
   cd local
   .\install_local.ps1
   ```

   En mode `full`, seul le DevServer natif est installé : aucun tunnel n'est
   nécessaire pour les projets lancés directement sur le Shadow. Le mode
   `local` reste disponible séparément si vous devez ouvrir un tunnel SSH.

   Le script vous demande aussi de choisir le mode SSH:
   - **Clé SSH / fichier de clé** si vous utilisez `authorized_keys`
   - **Mot de passe SSH** si le serveur autorise encore l'authentification par mot de passe

4. **Créer des tunnels SSH:**

   **Méthode simple:**
   ```powershell
   .\start-tunnel.ps1 -Port 3001
   ```

   **Avec alias (après rechargement du profil):**
   ```powershell
   tunnel 3001
   ```

   **Tunnel manuel:**
   ```powershell
   ssh -N -L 3001:localhost:3001 shipglows
   ```

### Espace disque et ménage automatique

Les caches de paquets, les distributions Gradle, les sessions de dev oubliées et les
builds de projets inactifs ne se nettoient jamais seuls. ShipGlows les borne :

```powershell
s disk          # lecture seule : espace libre, taille des caches, disques virtuels, plan de ménage
s disk -Json    # même rapport en JSON
s disk clean    # applique le plan après confirmation
s disk schedule # tâche planifiée quotidienne (04:00, rattrapée à l'ouverture de session)
```

Le plan contient uniquement :

- l'arrêt (via `s stop`, avec preuve d'identité) des sessions de dev lancées depuis plus de 24 h ;
- la suppression des sorties de build (`build`, `dist`, `.astro`, `.next`, `target`, `android\app\build`…)
  des projets arrêtés depuis plus de 14 jours, seulement si Git les déclare ignorées et non suivies ;
- la suppression des versions Gradle (distribution, `caches\<version>`, `daemon\<version>`) qu'aucun
  projet enregistré n'épingle dans son wrapper, jamais pendant qu'un démon Gradle tourne ;
- `npm cache clean`, `uv cache prune` et `pnpm store prune` quand le cache dépasse son budget
  (5 Go, 15 Go pour pnpm) ou quand le disque est sous pression ; `docker builder prune` (plus de 7 jours).

Le cache pub, les navigateurs Playwright et les disques virtuels Docker/WSL sont seulement mesurés :
un `.vhdx` grossit mais ne rétrécit jamais seul, son compactage reste manuel.
Seuils (`s d` affiche une alerte) : moins de 20 Go libres, ou 75 % utilisés quand il reste moins de 50 Go.
Réglages : `SHIPGLOWS_SESSION_MAX_AGE_HOURS`, `SHIPGLOWS_BUILD_STALE_DAYS`, `SHIPGLOWS_CACHE_BUDGET_GB`,
`SHIPGLOWS_PNPM_STORE_BUDGET_GB`. Dernier résultat : `%LOCALAPPDATA%\ShipGlows\DevServer\disk-hygiene.json`.

---

## 🔧 Option 2: Git Bash (facultatif)

**Avantages:**
- ✅ Environnement bash familier
- ✅ Git inclus

**Limitations:**
- ❌ Pas de autossh
- ❌ Compatibilité limitée avec certains scripts

**Installation:**

1. **Git Bash est optionnel:**
   Le parcours PowerShell ci-dessus n'utilise pas Git. Cette section ne sert
   que si vous souhaitez utiliser Git Bash manuellement.

2. **Lancer Git Bash et créer des tunnels manuels:**
   ```bash
   ssh -N -L 3001:localhost:3001 shipglows
   ```

---

## 🔑 Configuration SSH (Toutes les options)

### Générer une clé SSH

**PowerShell ou Git Bash:**
```bash
ssh-keygen -t ed25519 -C "votre_email@example.com"
```

**Emplacement par défaut:**
- Windows: `C:\Users\VotreNom\.ssh\id_ed25519`
- WSL: `~/.ssh/id_ed25519` (dans le système WSL)

### Ajouter la clé au serveur

Le parcours automatisé `Installer une clé SSH sur ce serveur` est disponible avec le menu Bash sous WSL. La version PowerShell native conserve pour l'instant le parcours manuel ci-dessous.

**PowerShell:**
```powershell
# Copier la clé publique dans le presse-papiers
Get-Content $env:USERPROFILE\.ssh\id_ed25519.pub | clip

# Se connecter au serveur
ssh root@SERVER_IP

# Sur le serveur, ajouter la clé
echo "COLLEZ_VOTRE_CLE_ICI" >> ~/.ssh/authorized_keys
```

**WSL / Git Bash:**
```bash
# Copier manuellement la clé
cat ~/.ssh/id_ed25519.pub

# Se connecter et ajouter
ssh root@SERVER_IP
echo "COLLEZ_VOTRE_CLE_ICI" >> ~/.ssh/authorized_keys
```

Créez une paire différente sur chaque appareil et ne copiez jamais le fichier privé entre Windows, WSL ou un autre poste. Seul le contenu du fichier `.pub` doit être ajouté au serveur.

---

## 📊 Comparaison des options

| Fonctionnalité | WSL | PowerShell | Git Bash |
|----------------|-----|------------|----------|
| Tunnels automatiques (autossh) | ✅ | ❌ | ❌ |
| Menu interactif | ✅ | ✅ Gum natif | ❌ |
| Simplicité | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ |
| Compatibilité scripts | ✅ 100% | ⭐ 70% | ⭐ 80% |
| Performance | ✅ Excellent | ✅ Excellent | ✅ Bon |

---

## 🚀 Utilisation

### WSL (avec menu)
```bash
urls                  # Ouvre le menu interactif
```

### PowerShell
```powershell
# Démarrer un tunnel
.\start-tunnel.ps1 -Port 3001

# Ou avec alias (après rechargement)
tunnel 3001

# Arrêter: Ctrl+C dans la fenêtre du tunnel
```

### Tunnel SSH manuel (toutes options)
```bash
# Tunnel simple
ssh -N -L 3001:localhost:3001 shipglows

# Tunnel en arrière-plan (PowerShell)
Start-Job -ScriptBlock { ssh -N -L 3001:localhost:3001 shipglows }
```

---

## 🆘 Dépannage

### "Permission denied (publickey)"

**Solution:** Votre clé SSH n'est pas configurée sur le serveur.
Si vous avez choisi le mode mot de passe dans `install_local.ps1`, ce message indique plutôt que le serveur n'autorise pas le mot de passe ou que le compte SSH n'est pas correct.

1. Vérifiez que vous avez une clé SSH:
   ```powershell
   dir $env:USERPROFILE\.ssh\id_ed25519.pub
   ```

2. Si elle n'existe pas, créez-la:
   ```powershell
   ssh-keygen -t ed25519
   ```

3. Ajoutez-la au serveur (voir section Configuration SSH)

### "ssh: command not found" (PowerShell)

**Solution:** relancez le bootstrap PowerShell : il installe automatiquement
OpenSSH Client avec élévation UAC. Si Windows Update est bloqué par la VM,
l'installation de la fonctionnalité devra être autorisée par l'administrateur.

La commande manuelle `Add-WindowsCapability` reste un dépannage réservé aux
machines où l'élévation automatique ou Windows Update est bloqué.

### Le tunnel se ferme automatiquement

**Solution:** Utilisez des paramètres de keep-alive.

Ajoutez dans `~/.ssh/config` (ou `C:\Users\VotreNom\.ssh\config`):
```
Host shipglows
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

### WSL: "autossh: command not found"

**Solution:**
```bash
sudo apt update
sudo apt install autossh
```

---

## 💡 Conseils

1. **Pour les développeurs:** WSL offre la meilleure expérience
2. **Pour un usage occasionnel:** PowerShell est plus simple
3. **Gardez vos tunnels actifs:** Les tunnels SSH peuvent s'interrompre. Utilisez autossh (WSL) ou relancez manuellement (PowerShell)
4. **Sécurité:** Ne partagez jamais votre clé privée (`id_ed25519`), seulement la clé publique (`id_ed25519.pub`)

---

## 🔗 Ressources

- **WSL Documentation:** https://aka.ms/wsl
- **OpenSSH pour Windows:** https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse
- **Git for Windows:** https://git-scm.com/download/win
## Tauri Android on Windows

When a Tauri Android project is detected, the full installer separately offers
the reusable ShipGlows baseline: exact Rust and Android targets through an
isolated `mise` environment, plus the exact NDK through `sdkmanager`. Older or
incomplete projects remain untouched and become `migration_required`; an optional
Codex handoff opens only after explicit confirmation.

The installed `cargo`, `rustc`, and `rustup` wrappers reproduce ShipGlows's safe
isolated `mise` environment; they neither require nor modify global `mise trust`.

The generated Gradle project may omit `buildToolsVersion` and `ndkVersion`; in
that case the validated host packages remain authoritative and no migration is
invented. An explicit incompatible project value still produces a migration
difference. During `s u`, the active phase and elapsed operation stay visible,
`[input]` identifies every point where the installer is waiting for you, and
`[continue] Answer received` marks the restart. Phase duration excludes that wait.
Current trusted Windows `mise` output starts with its calendar version
(`2026.8.2 windows-x64 (...)`); warnings on separate lines do not invalidate it.

PowerShell resolves `shipglows.ps1` before `shipglows.cmd`. The focused script now routes runtime update and tool commands through the secure PowerShell bootstrap when called outside the managed host. Bare `shipglows update status` and `shipglows update runtime` therefore do not require a `.cmd` suffix; linked skills keep their separate native route.
