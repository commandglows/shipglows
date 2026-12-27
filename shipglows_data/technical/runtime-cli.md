---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.66.0"
project: ShipGlows
created: "2026-05-01"
updated: "2026-12-27"
status: reviewed
source_skill: sg-start
scope: runtime-cli
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - cli/shipglows.sh
  - cli/lib.sh
  - cli/shipglows_devserver_gum.sh
  - cli/shipglows_devserver_bash.sh
  - cli/config.sh
  - cli/windows/ShipGlows.DevServer.psm1
  - cli/windows/shipglows-devserver.ps1
  - cli/windows/ShipGlows.DevServerCli.ps1
  - cli/windows/install-devserver.ps1
  - cli/environment/core.py
  - cli/environment/mise_backend.py
  - cli/environment/tool_catalog.py
  - cli/environment/windows_tauri_backend.py
  - cli/environment/shipglows_environment.py
  - cli/environment/schemas/shipglows-environment-v1.schema.json
  - tools/shipglows_gsc.py
  - tools/shipglows_serp.py
  - tools/shipglows_seo_audit.py
  - tools/shipglows_openpagerank.py
  - shipglows_data/technical/google-search-console-cli.md
  - shipglows_data/technical/seo-aeo-audit-cli.md
  - shipglows_data/technical/serpapi-google-serp-cli.md
  - shipglows_data/technical/parallel-web-search-cli.md
  - skills/references/agent-runtime-awareness.md
  - shipglows_data/technical/context-function-tree.md
depends_on:
  - artifact: "shipglows_data/technical/architecture.md"
    artifact_version: "1.0.0"
    required_status: reviewed
  - artifact: "shipglows_data/technical/guidelines.md"
    artifact_version: "1.2.0"
    required_status: reviewed
supersedes: []
evidence:
  - "2026-12-26: Extended `shipglows stack scan -Checks` with late-2026 read-only guardrails for Astro `@astrojs/vercel` v12+ (`vercel-node-version-unsupported`, `vercel-node-engine-unpinned`, `vercel-edge-cache-isolation`), Flutter 3.47->3.50 (`flutter-material-ui-dependency-mismatch`, `flutter-localizations-ambiguous-import`, `flutter-semantics-header-deprecated`, `flutter-legacy-js-interop`), and Convex 1.52+ (`convex-version-below-1-52`, `convex-deprecated-ctx-auth-signjwt`, `convex-eslint-determinism-missing`); proof in `tests/windows/stack-scan-2026-guardrails.ps1`."
  - "2026-12-20: Added `check-pins`, `house-rules`, and `glows-mcp` (`shipglows mcp --gateway` / `shipglows glows-mcp [serve|apps ...]`) control-plane dispatchers with multi-candidate `connection_files` support for dual dev/prod desktop apps."
  - "2026-12-17: Added `perf` and `portfolio` subcommands to `shipglows-seo-audit` (MCP `web.seo_audit_perf` / `web.seo_audit_portfolio`) for real throttled mobile CWV medians and sequential cross-site ranking, plus `trailing-slash-unset`, `llms-txt-missing`, `seo-head-custom`, and `defineShipGlowsSite` awareness in `shipglows stack scan -Checks`."
  - "2026-12-17: ShipGlows.BackendSupervisor.ps1 now reads its JSON launch payload and starts the declared backend command before Import-Module ShipGlows.DevServer.psm1 so the backend boots in parallel with module loading, protected by strict-mode-safe try/catch/finally cleanup (whole-Job termination via native fallback if module import fails, or child tree kill if the Job is unproved) and fast early-exit handling while the backend mutex is held. Measured across 5 isolated Initialize-SgBackend launches on Windows: median launch_to_child dropped from 13,120.5 ms to 11,894.2 ms (-1.23 s) and median launch_to_ready from 16,660.5 ms to 14,462.5 ms (-2.20 s; isolated Import-Module median 9,859 ms before / 6,434 ms after, min 823 ms); proof in tests/windows/devserver-backend-supervision.ps1."
  - "2026-12-16: Extended shipglows-seo-audit with optional `authority` subcommand (tools/shipglows_openpagerank.py, MCP web.seo_audit_authority) for Common Crawl Open Page Rank domain qualification with monthly caching and IPv4-lock error handling, preserving zero-key `page`/`site` defaults."
  - "2026-12-15: tests/windows/devserver-backend.ps1 failed with an unprefixed \"Backend readiness failed\" on a loaded machine. Measured: the local backend command itself started 24-35 s after its supervisor launch with 32 CPU-bound processes on 16 cores (about 3 s idle), so the ShipGlows launch chain consumed the 15 s readiness timeout; no false supervisor kill and no false free port were observed. The declared timeout now starts when the declared executable runs inside the backend Job, the launch chain having its own 120 s bound; proof in tests/windows/devserver-backend.ps1 (supervisor delayed 8 s, timeout 6 s)."
  - "2026-12-15: the shipglows_app/app windows session kept backend.status=ready after its BackendSupervisor exited silently, leaving the runner --in-doppler and src/main.ts orphaned in the Job. The supervisor read the surface-level session copy, trusted one negative identity sample and killed only its child's tree; it now uses per-target live sessions with three consecutive confirmations, records its cause and status, and terminates its whole Job; proof tests/windows/devserver-backend-supervision.ps1."
  - "2026-12-15: s restart of shipglows_app/app refused its changed local backend (fingerprint drift, old backend still on port 3210). Initialize-SgBackend now replaces a verified own backend (identity, jobName, listener in that Job or in its tree; the real tree was broken by an exited doppler run) and still refuses any other port holder; proof tests/windows/devserver-backend-recipe-restart.ps1."
  - "2026-10-24: a commandglows_app profile session hid its VM service and DevTools URIs in flutter-launch while s status announced empty logs; the supervisor now records them and s status points to the live flutter.*.log files."
  - "2026-12-09: Added tools/shipglows_seo_audit.py (cli/shipglows-seo-audit.sh, MCP web.seo_audit_page & web.seo_audit_site) for deterministic read-only technical SEO & AEO audits compatible with free plans."
  - "Windows runtime transaction replay 2026-09-02: payload-backed files are staged before activation, native launchers are generated inside the protected action, and the manifest commits only after every declared generated output exists."
  - "Native Windows focused-launcher replay 2026-09-04: `shipglows.cmd` enters the managed PowerShell runtime directly or through an explicit secure bootstrap route, and the compatibility form `shipglows update runtime` normalizes to the canonical updater without locking `s.exe`."
  - "Native Windows toolbox replay 2026-09-01: machine-owned mise configuration emits a windows-x64 lock policy and the installer refreshes mise.lock after exact-version convergence."
  - "Native Windows capability snapshot 2026-08-30: the DevServer publishes the closed CLI contract for direct read-only conversational discovery and the runner."
  - "Windows managed-tool update contract 2026-08-30: ShipGlows separates runtime self-update from read-only global tool status and explicitly confirmed allowlisted developer-tool convergence."
  - "Unified update replay 2026-08-28: `shipglows update` selects the stable or linked channel, `s update status` reports the active Windows source, and a dirty linked worktree refuses bootstrap without stashing."
  - "Linked update 2026-10-31: `s update` no longer refuses a dirty linked checkout; the installer archives committed content only, so it warns that uncommitted changes are not included."
  - "Installed ToolGlows replay 2026-08-28: managed process identity compares UTC instants across Windows PowerShell string and PowerShell 7 DateTime JSON representations, so live projects no longer reconcile to stopped immediately after Start."
  - "Guided Windows project experience 2026-08-28: help, registration, status, dashboard, start and open describe websites, Flutter apps and CRXJS Chrome extensions with exact next actions instead of exposing internal project kinds."
  - "Installed-runtime replay 2026-08-27: registered projects are re-registered through the current detector before environment migration, preventing stale registry kinds after a new adapter is installed."
  - "Native Windows browser-extension adapter 2026-08-27: CRXJS projects with an explicit dev:chrome script use extension-specific package-manager, launch, readiness, environment and open contracts instead of generic Vite assumptions."
  - "Linux pressure rescue 2026-08-26: Health combines available RAM, swap use and optional Linux PSI, renders a critical recovery route, and can stop only revalidated confirmed Vercel CLI groups that are detached, heavy, old and free of protected processes."
  - "Native Windows Doppler boundary 2026-08-26: the installer provisions and reports the CLI for agents, while automatic DevServer secret injection remains disabled until a project-specific dev/staging contract is declared and proven."
  - "CommandGlows onboarding audit 2026-08-26: a cloned repository is preserved when registration fails, but the Windows clone command now exits with an explicit preparation failure instead of reporting command success."
  - "CLI/SaaS capability snapshot 2026-08-24: the CLI emits a bounded, closed, read-only JSON capability inventory for the runner without exposing commands, arguments, paths, ports, secrets, or credentials."
  - "Linux memory monitoring 2026-08-20: available-RAM severity now scales at 20% warning and 10% critical, preserves severity through the menu cache, and reports missing swap independently."
  - "Linux clone/start separation 2026-08-19: clone catalogues bounded surfaces as uninitialized without Flox, dependency, picker, or PM2 side effects; first explicit start initializes only the selected surface."
  - "Runtime layout migration 2026-08-11: mutable user-mode Caddy state now defaults to ~/.shipglows/state/caddy, leaving ~/.shipglows/runtime available for the canonical code checkout."
  - "Function inventory from cli/shipglows.sh, cli/lib.sh, cli/config.sh, and CONTEXT-FUNCTION-TREE.md."
  - "Blacksmith setup menu added for official CLI/Testbox guidance without token handling."
  - "Remote Blacksmith auth now routes to local SSH callback tunnel instead of direct server login."
  - "Blacksmith setup menu now includes SSH Access runner-debug guidance."
  - "Main menu shortened with grouped submenus."
  - "Root menu labels simplified to visible user actions without abstract section headers."
  - "Health Check system monitor now shows disk capacity alongside memory."
  - "Disk cleanup now includes protected agent-history and agent-cache cleanup choices."
  - "Disk cleanup menus now target heavier real-world dev caches and workspace build artifacts such as Gradle caches, Dart analysis cache, pub cache, node_modules, venvs, and common frontend build directories."
  - "Aggressive disk cleanup preserves PNPM homes, configured stores, and global PNPM binaries."
  - "Disk details and PM2 log cleanup/rotation added to explain and cap disk usage."
  - "Native Windows full installs a pinned checksum-verified Gum binary in the ShipGlows runtime and keeps the PowerShell menu as fallback."
  - "Native Windows clone flow installs Git and GitHub CLI, delegates browser authentication and credentials to gh, and exposes a searchable private/public repository chooser that excludes repositories already installed in the workspace."
  - "The private-data control plane reports only redacted availability, validates a declared namespace capability, and requires an explicit clean-repository sync action."
  - "Private-data compatibility replay 2026-08-28: legacy repositories are detected and explicitly migratable, future schemas fail closed, existing clean clones can be adopted, and tracked paths are checked for Windows portability."
  - "Native Windows full resolves and validates Flutter/Dart, JDK 17 and Android command-line tools in user scope; Android terms and SDK licenses remain explicitly user-confirmed, with non-interactive runs pending."
  - "Native Windows full detects Tauri Android projects, offers exact Rust/Android targets through an isolated mise environment and the validated NDK through sdkmanager, and records older projects as migration-required without mutating them; its cargo, rustc and rustup wrappers reproduce the same isolation without mutating global mise trust."
  - "The first live Tauri Windows update exposed ambiguous provider exits, mojibake Flutter diagnostics, serialized Codex MCP path comparison, and invisible prompt gaps; regression coverage now makes final observation authoritative and renders phases plus input waits explicitly."
  - "Native Windows full migrates away the obsolete managed PowerShell profile function because PATH-backed .cmd launchers work even when profile scripts are disabled."
  - "Native Windows full installs Dart/Flutter and exact-version Playwright at machine scope, then generates agent-native MCP activation only inside registered ShipGlows project surfaces; ordinary installs preserve divergent local files, while the owner-only maintainer surface may converge recorded files and remove former ShipGlows global entries."
  - "Native Windows full permanently installs trusted WinGet mise plus Google Cloud and Doppler CLIs, owns an isolated exact-version machine toolbox for Firebase, Supabase, Convex, Vercel, Clerk and Auth0, keeps FlutterFire under Dart Pub, and uses project detection for MCP activation plus presence-only provider reporting."
  - "The Windows MCP allowlist records official discovery authority separately from execution trust; Google Cloud stays catalog-only and Supabase defaults to its official read-only remote endpoint."
  - "Native Windows pnpm provisioning adds pnpm v11's global bin subdirectory to the user PATH and verifies the executable before reporting success."
  - "Native Windows installs priority .cmd wrappers for npm-family and coding-agent commands so restrictive PowerShell execution policies cannot select blocked .ps1 shims."
  - "Native Windows resolves supported nested menu shortcuts such as s m n inside the PATH-backed launcher, without requiring a PowerShell profile."
  - "Native Windows installs collision-safe .cmd shortcuts for c, co, cor, oc and kc after their managed agent command targets are available."
  - "Main menu session identity now renders inside the top status header."
  - "Subcommand screen headers now route through a shared modular header helper."
  - "Nested menus and search selectors now preserve the ShipGlows DevServer title treatment."
  - "GitHub CLI authentication screen added for deploy-from-GitHub readiness."
  - "Turso guided setup added under Agents with local tunnel login routing and schema-check commands."
  - "Completed disk cleanup now offers x as an explicit return to the root menu."
  - "Non-Expo PM2 launch commands activate the project Flox environment at runtime; Doppler remains the outer wrapper when enabled."
  - "Linux Flox discovery now records environment_root and launch_path separately, respects nested Flox boundaries, migrates the legacy registry idempotently, and rejects ambiguous launch targets."
  - "SHIPGLOWS_ENV_PORT can explicitly replace a persisted PM2 port and refuses collisions."
  - "The environment control-plane foundation exposes strict inspect/plan/verify/status commands in source checkouts and refuses apply until an executable backend exists."
  - "The Windows mise pilot executes only approval-digest-bound jdx.mise acquisition or locked project-local Node 24 and pnpm 10 operations through fixed structured argv; the separate Tauri adapter may additionally apply the closed `install_rust` action through the provider bridge. The Best Fried Chicken smoke proved the real provider cycle."
  - "Independent Task 5 verification binds canonical external mise/WinGet executable paths and SHA-256 identities into approved plans, revalidates them before runner use, and treats those hashes as approved identity evidence rather than official provenance."
  - "Project-local .shipglows.env settings pin runtime ports and can disable automatic restart recovery."
  - "The project runtime policy file now has a closed, data-only schema so unknown settings fail loudly instead of silently restoring defaults."
  - "Native Windows exposes one static global development-environment file and one CLI-managed server URL file per project."
  - "Native Windows installed agent instructions now expose two-tier mutation approval with a cumulative fast path and full-plan-only remote push."
  - "Native Windows installed agent instructions now require direct-plus-deferred tool discovery before declaring a configured capability unavailable."
  - "Native Windows project discovery now uses one cached linear catalogue shared by every dashboard and picker, while the registry remains authoritative for live state."
  - "CommunityGlows regression 2026-08-24: Windows infers Node, pnpm, Cargo and Tauri from native manifests, reports Linux-only Flox explicitly, and returns semantic non-ready exit codes."
  - "GSC CLI ownership and navigation now point to the canonical implementation and its focused usage/security guide."
  - "2026-12-05: hardened cli/lib.sh PM2 ecosystem inspection (static non-executing parser), JSON-serialized generation, and argv/stdin parameter passing across Python/Node/Bash helpers."
  - "2026-12-06: added unified agent CLI contract layer (`cli/contract/`), opt-in `--envelope` / `-Envelope` and `--exit-codes sysexits`, dual-audience hints, self-describing `schema` / `run` / thin `mcp` adapter, SQLite WAL resumable `workflow` engine with OS locks and operator stop-latch, Windows DevServer stderr purity under `-Json`/`-Envelope`, and `tools/cli_agent_evals.py`."
  - "2026-12-27: replaced legacy root `CONTEXT-FUNCTION-TREE.md` and `CONTEXT.md` references with canonical `shipglows_data/technical/` paths."
next_review: "2027-06-27"
next_step: "/sg-docs technical audit runtime-cli"
---

# Runtime CLI

## Windows backend launch prerequisite

`Start-SgProject` now gates application launch and reuse through the closed,
per-surface `.shipglows.backend.json` contract in `ShipGlows.Backend.ps1`.
`Start-SgProjectCore` remains the internal application/authentication implementation.
Backend validation and readiness precede registry reconciliation, registration,
port reservation and any replacement stop. Menu and CLI restart request the same
transaction rather than stopping first. A per-project named mutex orders backend
preparation, backend-supervisor checks and stops; it stays held for the whole
launch only when the backend is `local`, whose supervisor watches the application
state. Otherwise each target start holds its own per-target mutex, so the targets
of one surface start side by side. The surface backend is shared by its targets:
a changed backend fingerprint refuses while another target still runs on the
previous one, and the backend stops with the last live target. Existing manifests
are never inferred or generated; a justified `none` mode is the only no-backend exception.

## Windows target sessions

Port reservations record their CLI owner's PID and process start time. Before a
server PID exists, reconciliation and sibling-target reservation cleanup retain
the lease while that owner is verified, including dependency installation lasting
more than five minutes. A dead owner or reused PID falls back to the original
five-minute grace period; legacy records without an owner use the same grace.
Completion, failure and stop clear the owner together with the reservation token.
`tests/windows/devserver-install-reservation.ps1` exercises concurrent status,
launch continuation, abandoned ownership, PID reuse and legacy grace in isolation.

Each registry surface keeps one session per run target in `sessions`: Tauri
`windows`/`android`, Flutter `windows`/`android`/`chrome`/`web-server`, and one
target (`web`, `chrome`, `obsidian`) for the other kinds. A session owns its
status, port and `portRole` (`primary`, `secondary`, `shared`, `none`), process
identity, `startedAtUtc`, `stoppedAtUtc`, `lastEvent` and per-launch logs under
`logs\<surface>\<target>\<launch>\`. The surface-level fields mirror the primary
session for older readers; only a `primary` session moves the surface's durable
port. Starting a target never replaces another: without an explicit target, start
reuses the live one; a Flutter surface with no live session and no
`SHIPGLOWS_FLUTTER_DEVICE` in `.shipglows.env` restarts its most recently used
target (a `web-server` session that ended in error comes back as `web-server`, not
as the built-in `windows`/`chrome` default). Two Tauri targets compete for the `devUrl` frontend port, so
the second requires `-Frontend shared` (a generated session config drops
`beforeDevCommand`), `-Frontend own` (its own port through `PORT` and an
overridden `devUrl`) or `-Replace`. Stopping a frontend owner stops the targets
attached to it. A status read reconciles pre-target surfaces in place without
migrating them, adopts surface-level writes of an older CLI on migrated surfaces,
and skips the registry write when nothing changed; the first lifecycle mutation
migrates a surface. Focused proof: `tests/windows/devserver-multi-target.ps1`.

`ShipGlows.BackendSupervisor.ps1` reads its launch payload and starts the declared local
command **before** calling `Import-Module ShipGlows.DevServer.psm1`, so the backend boots
in parallel with module loading instead of waiting behind it. Everything from payload
parsing onward runs inside a strict-mode-safe `try`/`catch`/`finally` block: if module
import or initialization fails after starting the child, the supervisor records the cause
in `stderr.log` and terminates its verified Windows Job (via a lazy Win32 fallback when
the module did not load), or falls back to `$child.Kill($true)` if Job membership cannot
be proved. Once loaded, it checks readiness after the application is attached; if the
child exits before being recorded while `Start-SgProjectSingle` still holds the backend
mutex, three consecutive unrecorded-exit observations break out promptly rather than
waiting out the launch or readiness timeout. Loss of local
readiness stops the application and records an error. Application liveness comes
from the surface's per-target sessions (`Get-SgLiveSessions`), never from the
surface-level mirror, and the backend is released only after three consecutive
negative observations (no live target, instance no longer recorded, launcher gone
before registration). Every supervisor exit writes its cause to the launch
`stderr.log`, records `backend.status` (`stopped`, or `error` with the session
error after loss or 30 consecutive failed checks), then terminates the whole Job
whose name `Initialize-SgBackend` writes to `backend-launch\<instanceId>\job-name`,
after proving its own membership (`Test-SgProcessInManagedJob` or its module-free fallback);
without that proof it falls back to killing its child's tree. `Process.Kill($true)` alone misses
descendants whose intermediate (`doppler run`) exited. Proof:
`tests/windows/devserver-backend-supervision.ps1`. Remote checks never launch
or stop the external backend. The confirmation that follows a successful start
(`Wait-SgBackendReady`) probes again until the manifest `timeoutSeconds`, allowing
answers up to 8 s each, so a slow network or a short Wi-Fi reconnection at sign-in
does not stop a healthy application ("Backend lost readiness during application
startup"); polling probes stay capped at 3 s. For a launched local backend, the
manifest `timeoutSeconds` starts when the declared executable runs inside the backend
Job (`Test-SgBackendCommandStarted`), not when `Initialize-SgBackend` launches the
supervisor: the launch chain before the child (detached wrapper and supervisor startup,
with module import now running in parallel; up to 76 s measured previously under CPU
saturation when module import was serialized) keeps a 120 s bound, after which
the launch fails with "The backend supervisor did not start the declared command".
Proof:
`tests/windows/devserver-backend-readiness.ps1`. Registry `backend` stores `mode`, `provider`,
`fingerprint`, `status`, `checkedAtUtc`, `instanceId` and the optional process identity.
The fingerprint covers the manifest, declared dependency file contents and resolved
executable contents/path. PowerShell 7.5+ registry reads retain timestamp strings to
preserve reservation and process identity comparisons across host versions.

A changed fingerprint relaunches the local backend when its port is held by the
surface's own recorded backend (`Test-SgBackendReplaceable`: recorded process identity,
a valid `jobName`, and every port listener inside that Windows Job (`IsProcessInJob`) or
descending from the recorded process; Job membership survives an exited intermediate
launcher such as `doppler run`). The old
backend is stopped, the port must be released within 15 s, the new one starts with
the new fingerprint and the operator is told the backend was relaunched because its
recipe changed. Any other port holder keeps the refusal and is never stopped, and
the refusal for other live targets on the previous backend now runs before any stop.
Proof: `tests/windows/devserver-backend-recipe-restart.ps1`.

The installed payload lists include both backend files. This source change does not
migrate product manifests, install the runtime or modify provider accounts.
See [the Windows operator contract](operator-guides/windows-devserver.md#backend-obligatoire-au-lancement)
for the exact schema, examples, changed-recipe relaunch, occupied-port refusal and authentication proof boundary.
Focused proof: `tests/windows/devserver-backend.ps1` runs real isolated Windows
processes; application core, Flutter configuration, detached CLI, registry and
reservation regressions cover the integration boundaries.

## Windows host contract

`s.cmd` and `shipglows-dev.cmd` use the installed managed Core executable directly; Windows PowerShell 5.1 is used only for the `ShipGlows.PowerShellBootstrap.ps1` fallback when that executable is absent. Normal CLI logic then runs exclusively under ShipGlows-managed PowerShell 7.6.5 Core x64. Direct Desktop execution and an unmanaged PowerShell Core process are refused. `SHIPGLOWS_MANAGED_PWSH` contains the exact absolute executable reused by child PowerShell work; the `PATH` is not consulted for `pwsh`. The separate collision-safe `shipglows.cmd` also enters that exact managed runtime before routing focused commands through `shipglows.ps1`; when the managed runtime is missing, its bootstrap fallback uses the explicit focused-launcher route instead of bypassing command validation. This surface owns `shipglows rename rio <name>`, `shipglows check`, `shipglows update`, `shipglows update status`, and the compatibility spelling `shipglows update runtime`, which normalizes to the canonical update action. The Rio rename path validates the title and emits exactly one UTF-8 OSC title sequence for the current terminal tab without reading Codex state. `shipglows check` runs the lint and test scripts declared by `package.json` (`npm`, `pnpm` or `yarn` by lockfile) and by `pubspec.yaml` (`flutter analyze`, `flutter test`) in the current directory. It refuses Bun lockfiles, reports placeholder scripts (`echo`, `exit 0`, `true`, `:`) as `NOT CONFIGURED`, and exits non-zero on any missing or failing step; its summary is meant for the pull request.

`shipglows stack scan -ProjectPath <path> [-Write]` detects technologies from the surface roots of a project (the repository root, every first-level folder and every `packages/*` folder, skipping hidden, generated, `vendor`, `third_party` and `public` folders, per `skills/references/project-tree-model.md`) and prints the JSON; `-Write` merges it into `shipglows_data/stack.json`, keeping `declared` entries unchanged. Tauri is read from `src-tauri/Cargo.toml` or the `@tauri-apps` packages; a WXT or CRXJS package, or a `manifest.json` with `manifest_version`, adds `browser-extension`; the `obsidian` package adds `obsidian`.

`shipglows stack scan -ProjectPath <path> -Checks` is a separate read-only report (not combinable with `-Write`, always exit 0) for every surface whose `package.json` depends on `astro` (the `@shipglows/astro-*` packages themselves are skipped). It never runs a site's CLI. Output: `{ schema_version, astro_sites, errors, warns, infos, checks: [{ surface, severity, code, path, package, message }] }`. Codes: `duplicate-module` (warn; a site-owned `content-model/model.mjs` other than the one-line `export * from '@shipglows/astro-content/model'`, `ThemeToggle`, `ThemeScript`, `Breadcrumb(s)`, `breadcrumbs.ts`, `LanguageSelector`/`languageSwitch`, `LegalNotice`, `Icon.astro`, or `(satteri-)?youtube-facade`, unless the file already references an `@shipglows/astro-*` package; the message names the replacement), `obsolete-dependency` / `obsolete-import` (error; `@shipglows/astro-engine` in `package.json` or imported from source/config), `fragile-link` (info; a `link:`/`file:`/`portal:` dependency resolving outside the git root, kept as info until the engine `Publication` task is decided), the content-tree conformity of `skills/references/content-tree-model.md`: `content-not-migrated` (warn; Markdown present but no `.shipglows.content.json`), `content-manifest-invalid`, `content-manifest-schema`, `taxonomy-missing`, `articles-missing`, `article-outside-locale`, `unknown-locale-folder`, `article-subfolder`, `article-not-markdown`, `article-slug-invalid` and `forbidden-frontmatter-field` (one finding per field with the count and first three files; fields are `FORBIDDEN_FIELDS` of `@shipglows/astro-content`: `slug`, `locale`, `category`, `categories`, `section`, `permalink`, `url`, `parent`, `date`, `pubDate`), plus Astro 7 performance & technical SEO baseline checks executed across every Astro site regardless of content-tree adoption: `sentry-unoptimized` (warn; `sentry()` without `bundleSizeOptimizations` or `leanSentryOptions`), `sentry-namespace-import` (warn; `import * as Sentry from '@sentry/astro'` in client config), `clerk-eager-on-public-pages` (warn; `@clerk/astro` calling `clerk()` directly instead of `deferredClerk()`), `google-fonts-external` (warn; `fonts.googleapis.com` in source/HTML files), `youtube-raw-iframe` (warn; raw YouTube `<iframe>` without facade plugin), `vercel-cache-headers-missing` (warn; missing `Cache-Control` in `vercel.json`), `sitemap-missing` (warn; no `@astrojs/sitemap` integration or `src/pages/sitemap*` endpoint), `public-raster-images` (info; `>= 5` content raster files under `public/` bypassing `astro:assets`), `astro-fonts-api-unused` (info; manual CSS/`public/fonts` setup without Astro 7 native `fonts:` config), and `prefetch-unconfigured` (info; missing `prefetch` or `shipglowsPerfDefaults`), plus `trailing-slash-unset` (warn), `llms-txt-missing` (info), and `seo-head-custom` (info; custom head component without `@shipglows/astro-seo/head`). `defineShipGlowsSite()` satisfies config-level defaults automatically. Not yet checked: slug uniqueness, `topic`/wikilink resolution, locale labels, catch-all nodes, redirects. Astro engine paths are the supported mode: `engine-not-provided` warns when `vercel.json` does not run `tool/provide-engines.sh` (a holding `echo` install is accepted); `fragile-link` remains for other paths leaving the repository. Content sites also get `wikilinks-not-wired` and `content-integration-missing`, and a site-owned `remark-wikilinks` counts as a duplicate.

### Native Windows interactive menu

Bare `s` and `shipglows-dev` show the shared `shipglows-menu.txt` choices through
CMD/fzf while one managed PowerShell session initializes and starts background
catalogue/status refresh. The session handles the first selection and subsequent
menu choices without restarting PowerShell. A choice submitted before preparation
finishes can still wait; this is not a zero-latency guarantee. Commands with
arguments bypass the native selector, and missing fzf retains the backend fallback.

`ShipGlows.MenuSession.ps1` binds the warming worker to a dedicated CMD parent,
checks PID/start-time identity and uses a pipe restricted to the current user to
wait for completion without a second foreground host. The temporary request carries
one allowlisted menu key. An accepted marker prevents retry after an action starts.
Native Quit and parent termination before handoff stop the worker and clean its
channel. This is a session lifecycle, not a persistent service across CLI launches.

Project pickers display names from the prepared catalogue and resolve the selected
identity before dispatch; the dashboard retains reconciled process status.
Authentication lists provider names and queries status only for the selected
provider in its existing action menu. Login/logout confirmation remains unchanged.
See [the latency bug record](../workflow/bugs/BUG-2026-10-04-001.md) for local
Rio/Herdr measurements, focused test evidence and the broader reconciliation-test
failure. Human responsiveness acceptance remains open.

`-Offline` is a strict no-network mode: it reuses a valid managed runtime and fails actionably when the coordinate is absent or corrupt. The portable runtime is private to `.shipglows` and does not replace Windows PowerShell or add PowerShell 7 to the user/system `PATH`.

## Purpose

This doc covers both runtime backends: the Linux server CLI and the native
Windows local DevServer. It is the first technical doc to read when changing
environment lifecycle, dashboard, project shortcuts, publishing, health,
PM2/Flox/Caddy behavior, or native Windows process and installer behavior.

## Environment control-plane foundation

Post-clone preparation adds s env prepare for bounded, deterministic diagnosis and s env prepare-apply with an exact plan digest. Apply may exclusively create a missing shipglows.environment.json; it never replaces project manifests, lockfiles, .env, secrets, or an existing ShipGlows manifest.

The native Windows provider toolbox is a machine-owned mise project, separate
from registered repositories. Its exact Firebase, Supabase, Convex, Vercel,
Clerk and Auth0 coordinates are installed first, then `mise lock --platform
windows-x64` refreshes its own integrity lock. Failure to refresh the lock is
reported without weakening the exact pins or modifying any project lockfile.

Windows clone runs the read-only diagnosis after registration. It reports healthy, safely repairable, blocking, or manual state and prints the digest-gated apply command when repair is possible; clone never applies that plan automatically.

The source CLI exposes one dependency-light contract on Unix and Windows:

```text
sg env inspect [--project PATH]
sg env plan [--project PATH]
sg env verify [--project PATH]
sg env status [--project PATH]
sg env apply [--project PATH] [--plan-digest DIGEST]
```

The managed PowerShell frontend accepts the equivalent form `s env <command> -ProjectPath PATH -PlanDigest DIGEST`. On Windows it is reachable only through the installed bootstrap and managed Core runtime; source tests may exercise the Python control plane directly but that is not proof of the installed `s env` adapter. Live adapter proof is required after runtime installation. The frontend dispatches before DevServer initialization, so inspection does not create a workspace, registry, setup marker, or menu cache. The Unix entrypoint likewise dispatches before legacy prerequisite checks.

- `inspect` validates and normalizes sources, then resolves PATH presence only for the fixed trusted probe registry. It launches no tool process, performs no network or state write, and disables Python bytecode generation for the source CLI path. Unknown repository capability names remain `unknown` and are never resolved or executed.
- `plan` returns stable operation ordering and a SHA-256 digest over source, platform, architecture, ownership and declared effects. Outside the exact pilot it marks every operation non-executable. For an explicit Windows Node 24 plus pnpm 10/mise contract it performs bounded read-only backend/version observations through the structured runner, distinguishes the official `jdx.mise` acquisition from project-tool installation, and never combines acquisition with tool installation in one approval.
- `verify` may run five-second structured `--version` probes only for the fixed trusted tool registry. The mise pilot first requires `mise --locked which <tool>` ownership, then probes both the PowerShell consumer and a separate agent-child consumer through `mise --locked exec -- node --version` and `mise --locked exec -- pnpm --version`, with every current auto-install setting disabled. It records `mise_project` ownership and exact locked/observed versions without putting a full executable path in the Markdown attestation. Verify then atomically replaces the record under `%LOCALAPPDATA%\ShipGlows\Environment` on Windows or `${XDG_STATE_HOME:-~/.local/state}/shipglows/environment` on Unix. A successful generic probe with no version evidence is `degraded`; unsupported constraints remain `unknown`. Unix state directories/files are forced to `0700`/`0600`; abandoned locks become recoverable after the bounded stale interval. Tests may override the root with `SHIPGLOWS_ENVIRONMENT_STATE_ROOT`.
- `status` reads the last complete record and makes stale evidence `drifted` or `unknown`; corrupt or partial JSON is never trusted.
- `apply` requires an explicit `--plan-digest`; omission or any digest/source/config/lock/backend drift exits with code `3` before mutation. The exact Windows pilot reconstructs only `winget install --id jdx.mise --exact --source winget --disable-interactivity`, `mise --locked install node`, or `mise --locked install pnpm` from adapter semantics. Acquisition is a separate plan and conservatively declares network, download, consent and possible privilege effects. It sets process-local `MISE_SAFE=1`, removes inherited `MISE_*` controls from the child, disables hooks/config environments/all auto-install modes/system-dependency installation, selects only `mise.toml`, fences discovery at the project parent, isolates global/system config, preserves `PATH`, and never executes `pnpm install`, persisted argv, or repository task/hook/template strings. A zero-byte WinGet App Execution Alias is never hashed as executable proof: ShipGlows resolves and binds the registered Desktop App Installer package binary instead. All other capabilities/backends exit `no_active_backend`.

`shipglows.environment.json` is strict JSON using schema ID `shipglows.environment/v1`: duplicate keys, non-finite numbers, unknown fields, unsupported majors, control-character paths, escaping references and symlink escapes fail closed. JSON inputs are capped at 1 MiB, runtime-policy input at 64 KiB, referenced source hashing at 8 MiB and persisted state reads at 4 MiB. `.shipglows.env` remains separate. In addition to `SHIPGLOWS_ENV_PORT` and `SHIPGLOWS_AUTO_REPAIR`, native Windows Flutter accepts the bounded `SHIPGLOWS_FLUTTER_DEVICE=windows|android|chrome|web-server`, `SHIPGLOWS_FLUTTER_DEVICE_ID=<id>`, `SHIPGLOWS_FLUTTER_MODE=debug|profile` and `SHIPGLOWS_DART_DEFINE_FILE=<project-relative-path>` policies; `s start -FlutterMode debug|profile` overrides the mode for one launch and never runs `--release`. The native Windows DevServer also accepts `SHIPGLOWS_READY_TIMEOUT_SECONDS=<30-1800>` to extend startup readiness for slow first starts, and writes each surface's logs under `logs\<name>-<path-hash>` so same-named surfaces never share log files.

Without an explicit ShipGlows manifest, Windows also infers Node and pnpm constraints from `package.json#engines.node` and `package.json#packageManager`. A detected `src-tauri/Cargo.toml` or `@tauri-apps/cli` adds Cargo and Tauri requirements; they remain blocked with Rust setup guidance until their toolchain is observable, and no install is started by inspect, plan, verify, or status. A native `.flox/env/manifest.toml` is retained as source evidence but reported incompatible on Windows instead of becoming a capability owner. `verify` and `status` return code `4` for an inferred or explicit project whose observed state is not `ready`; a genuinely unmanaged project remains a valid zero-exit inspection target.

The Windows Tauri adapter (`windows_tauri_backend.py`) is separate from the mise pilot. It reads the Rust 1.97.1 and Tauri CLI 2.11.4 baselines from `ShipGlows.ToolCatalog.json`, observes `rustc`, `cargo`, `rustup`, the local `tauri-cli` and the MSVC, Windows SDK and WebView2 prerequisites through the injected provider bridge, and applies only the closed `acquire_mise` and `install_rust` actions. Missing provider, PowerShell or module identities block planning; a malformed catalog fails closed when the adapter is loaded.

The pilot requires root `mise.toml` to contain only `[tools] node = "24"` and `pnpm = "10"`, rejects alternate local/early mise configuration, and requires `mise.lock` to pin one exact `core:node` entry and one exact `aqua:pnpm/pnpm` entry. Each Windows artifact URL must match the exact version, architecture and official Node or pnpm release authority/path, with a checksum value in the supported format. If `package.json#packageManager` exists, it must equal `pnpm@<exact locked version>`; its absence remains valid because the ShipGlows manifest and mise lock already declare ownership. Injected fixtures remain synthetic; the approved Best Fried Chicken smoke additionally acquired mise 2026.8.2 and converged Node 24.19.0 plus pnpm 10.34.5 from their locked official release coordinates without installing application dependencies. `--offline` maps to `MISE_OFFLINE=1`: already installed exact mise-managed tools are ready, while any missing install blocks because mise documents downloaded archives as an unsupported offline cache and recommends retaining the installs directory. Existing global Node, pnpm and persistent `PATH` remain outside this owner. A `mise.exe` or `winget.exe` resolved from inside the repository or outside the adapter's canonical package-manager roots is never invoked; executable path and SHA-256 identity are approval-bound and revalidated before apply runner use.

Current official authorities checked for this pilot are mise's [Windows installation](https://mise.jdx.dev/installing-mise.html#windows-winget), [`mise exec`](https://mise.jdx.dev/cli/exec.html), [`mise.lock`](https://mise.jdx.dev/dev-tools/mise-lock.html), [direct Node plus pnpm project configuration](https://mise.jdx.dev/demo), [configuration cascade and overrides](https://mise.jdx.dev/configuration.html), [safe mode](https://mise.jdx.dev/continuous-integration.html#running-against-untrusted-config-safe-mode), and [offline/cache settings](https://mise.jdx.dev/configuration/settings.html#offline).

The native Windows full-install contract packages the closed `cli/environment` Python tree and schema under `%USERPROFILE%\.shipglows\runtime\cli\environment`. The installed launcher in `runtime\bin` resolves that path; the source launcher resolves its sibling source tree. Both dispatch `s env` before importing the DevServer module. Bootstrap extraction uses an exact file allowlist, rejects incomplete packages, and validates the installed Python sources/schema before claiming success. The isolated installer proof invokes the installed launcher with `inspect` from an unmanaged temporary project and requires no workspace, registry, menu cache, profile, Android/Flutter installation, authentication or network mutation.

The same full installer packages `ShipGlows.WslTurso.psm1` and the pinned Turso Cloud consumer. WSL and Turso use separate consent and readiness gates; Turso requires initialized Ubuntu, uses fixed argv and verified archives, and leaves authentication user-owned.

## Google Search Console CLI

The standalone GSC reader is a ShipGlows-owned tool rather than part of the general server/DevServer command tree. Its implementation is `tools/shipglows_gsc.py`, and `cli/shipglows-gsc.sh` is the repository wrapper. Read `shipglows_data/technical/google-search-console-cli.md` for authentication, invocation on Windows and supported shells, permissions, commands, and API-result interpretation. Keep its OAuth client configuration and profile files outside the repository; do not infer Windows file privacy from POSIX `chmod` mode bits.

The SerpApi SERP reader is another standalone command, `tools/shipglows_serp.py`, launched by `cli/shipglows-serp.sh` and optionally exposed through the installer as `shipglows-serp`. It reads `SERPAPI_API_KEY` from the invoking process and does not share GSC OAuth profiles or query traffic/performance metrics. See `shipglows_data/technical/serpapi-google-serp-cli.md` for setup, quota boundaries, and localized-query semantics.

Parallel's Search and Extract client is the library `tools/shipglows_parallel.py`. It has no command: `shipglows-search` and `shipglows-fetch` call it as their last provider, and the installers remove a leftover `shipglows-parallel` launcher. It reads `PARALLEL_API_KEY` from the invoking process. Search relevance is neither a Google SERP position nor Search Console performance data. See `shipglows_data/technical/parallel-web-search-cli.md` for the request contract and limits.

The deterministic technical SEO & AEO audit CLI is `tools/shipglows_seo_audit.py` (with optional local Playwright helper `tools/shipglows_seo_audit_playwright.js` and optional Open Page Rank helper `tools/shipglows_openpagerank.py`), launched by `cli/shipglows-seo-audit.sh` and exposed via MCP (`web.seo_audit_page`, `web.seo_audit_site`, `web.seo_audit_authority`, `web.seo_audit_perf`, `web.seo_audit_portfolio`). `page`, bounded `site` (<=100 sitemap URLs), `perf` (median throttled mobile CWV & wire weights), and sequential `portfolio` (<=30 URLs ranked worst-first) run read-only checks with SSRF redirect protection, zero paid dependencies, and graceful degradation when local Playwright/Chromium is unavailable; optional `authority` queries Common Crawl domain authority (0-10) & 2018+ monthly history with monthly caching (`OPENPAGERANK_API_KEY`, single-IPv4 free tier). See `shipglows_data/technical/seo-aeo-audit-cli.md` for commands, scoring, and limits.

## Shared analytics agent CLI

`shipglows-analytics` is owned by the separate local `analytics-engine`
repository, not by this runtime or the general ShipGlows installer. Its Windows
user-local wrapper points to that checkout; repository launchers exist for
Windows and POSIX. It reads the ContentGlows opportunities API and prepares
review-only briefs using explicit backend project/period/opportunity/snapshot IDs.
Apps and CLI share the API context; they do not share authentication sessions.

Read the canonical guide at
`../analytics-engine/shipglows_data/technical/agent-cli.md` (relative to
this repository root). Existing host bearer credentials come from the approved
local secret environment; no login/token provisioning is implemented. Six local
fake-transport tests and Windows help launchers passed; deployed routes and real
authenticated access remain unverified. This does not expose an installed MCP
connector. GSC/SERP/Parallel remain separate measurement/research tools; private
analytics must not be sent to public research providers.

## Owned Files

| Path | Role | Edit notes |
| --- | --- | --- |
| `cli/shipglows.sh` | Thin CLI entrypoint that sources runtime and menu files, then calls `main` | Keep thin; do not move business logic here |
| `cli/lib.sh`, `cli/lib/*.sh` | `lib.sh` is a thin loader; the orchestration library (UI, validation, PM2/Flox/Caddy operations, health, deploy, publish, actions) lives in the numbered modules `cli/lib/NN-*.sh`, sourced in order in the same shell (module map: `context-function-tree.md`) | High blast radius; prefer focused changes and syntax checks; keep the loader list and `tests/cli/lib-split-integrity.sh` in sync when adding a module |
| `cli/shipglows_devserver_gum.sh`, `cli/shipglows_devserver_bash.sh` | Menu frontends that render the root menu and grouped submenus | Keep frontend behavior equivalent; update both variants together |
| `cli/windows/install-devserver.ps1`, `cli/windows/shipglows-devserver.ps1`, `cli/windows/shipglows.ps1` | Native Windows dependency bootstrap, DevServer frontend, and focused ShipGlows commands | Install the pinned checksum-verified Gum binary into the user runtime, prefer it for interactive choices, preserve the plain PowerShell fallback, and keep `rename rio` isolated from Codex state |
| `cli/config.sh` | Central configuration defaults and validation | Keep defaults explicit and validation actionable |
| `cli/windows/ShipGlows.DevServer.psm1` | Native Windows project detection, registry with per-target sessions, process lifecycle, ports, and per-launch logs | Execute only in managed PowerShell 7 Core; never evaluate project input as code |
| `cli/windows/shipglows-devserver.ps1`, `cli/windows/ShipGlows.DevServerCli.ps1` | Native Windows dashboard/menu and one-shot actions: the thin entry answers `s h`/`s x` and the control-plane forwards, then loads the full CLI body in its own scope | Keep menu and one-shot actions aligned; keep the entry free of module-autoloading cmdlets before `s h` and ship both files together |
| `cli/windows/install-devserver.ps1`, `cli/windows/ShipGlows.McpCatalog.json`, `cli/windows/ShipGlows.ToolCatalog.json` | Installs the Windows launcher, machine CLI toolbox, and selectively activated MCP definitions; MCP package/endpoint identities and machine CLI npm packages for Firebase, Convex, Vercel and Clerk come from the MCP catalog, while the `jdx.mise` WinGet id and Rust/Tauri CLI baselines come from the tool catalog | Install Node LTS, pnpm, uv, Flutter, trusted mise, Google Cloud CLI, exact provider CLIs and the Android path idempotently; isolate machine/project/Tauri mise configs; preserve explicit Android license/UAC confirmations and user-owned authentication |
| `shipglows_data/technical/context-function-tree.md` | Navigation aid for large shell files | Update when major functions or flows move |

The Windows launcher also owns the profile-independent shortcut paths that
have a native equivalent: `s d`, `s e`, `s m r`, `s m t`, `s m o`, `s m l`,
and `s m n`. Navigation selects a registered project and opens a child
PowerShell in that directory; it does not attempt to mutate the parent shell.
Linux-only Flox, PM2 and Caddy paths remain unavailable rather than being
silently remapped.

The installer also creates profile-independent, collision-safe agent shortcuts:
`c -> claude`, `co -> codex`, `cor -> codex resume`, `oc -> opencode`, and
`kc -> kilocode`. Each shortcut calls the managed command in the same runtime
directory. If Windows already resolves that short name to another command,
ShipGlows preserves the existing owner and reports the conflict.

## Entrypoints

- `shipglows` / `sg`: installed wrappers that call `cli/shipglows.sh`.
- `cli/shipglows.sh::main`: checks prerequisites, then starts the menu or runs a
  one-shot visible menu-key path.
- `sg codex` / `sg co`: early Codex launcher shortcut that bypasses
  environment cleanup, asks for a workspace/MCP preset when needed, then
  replaces the ShipGlows process with `codex`.
- `cli/lib.sh::run_menu`: dispatches interactive menu choices to `action_*` handlers.
- `cli/lib.sh::run_menu_shortcut`: dispatches a single CLI menu-key argument such
  as `sg t` or a nested key path such as `sg m n` to the matching visible menu
  action. Path resolution starts in `MAIN_MENU_ITEMS`, then continues through
  grouped submenu item arrays when the selected action opens a nested menu.
- `cli/shipglows_devserver_gum.sh` / `cli/shipglows_devserver_bash.sh`: render the root menu from `MAIN_MENU_ITEMS`
  and grouped submenus from `ENVIRONMENT_MENU_ITEMS`, `TOOLS_WEB_MENU_ITEMS`,
  `SYSTEM_MENU_ITEMS`, and `AGENTS_CI_MENU_ITEMS`. Startup rendering should
  avoid per-item subprocesses; the Gum frontend should batch styling through
  one boxed render instead of one `gum style` call per item. The root menu uses
  a two-column layout on wide terminals and falls back to one column on narrow
  terminals. ShipGlows's own tracker overview is exposed as a dedicated root
  action instead of being nested under agents.
- `cli/shipglows_devserver_bash.sh` / `cli/shipglows_devserver_gum.sh`: render menus and use shared key input helpers
  so `x`, `Esc`, and `Backspace` act consistently for Back.
- Nested menus render their screen title through `cli/lib.sh::ui_screen_header` and
  dispatch actions in `screen` mode so child commands do not stack under the
  parent menu.
- `cli/lib.sh` UI helpers: `ui_read_choice`, `ui_run_menu_action`,
  `ui_return_back`, `ui_return_to_main_menu`, and the navigation signals define
  the reusable Back/cancel contract for nested menus, including selections made
  through `$(ui_choose ...)` command substitutions.
- `cli/lib.sh::ui_run_menu_action`: centralizes menu action dispatch. Top-level
  interactive actions run in `screen` mode so command output starts from a
  clean screen instead of below the root menu, while nested menus can keep
  `inline` behavior.
- `cli/lib.sh::ui_header`: prints the main menu status header and can embed the
  session identity block inside the same top frame.
- `cli/lib.sh::ui_screen_header`: prints consistent subcommand screen headers from
  one title plus an optional variant such as `danger` or `success`.

### Resource and document control planes

- `shipglows resource ...` (`s resource ...` on Windows) forwards its arguments to `tools/resource_resolver.py`; `shipglows doc inspect|apply ...` (`s doc ...`) forwards to `tools/doc_patch.py`. Like the private-data plane, both bypass the DevServer bootstrap and menu: no registry, lock, module import or session state. `resource` and `doc inspect` are read-only; `doc apply` (without `--check`) is the only write, and it proceeds only when `--base-sha256` matches the file's current bytes.
- Exit codes: `0` success; `1` refusal or lookup failure, reported as JSON on stderr with a `code` (`staleBase`, `sectionNotFound`, `sectionAmbiguous`, `invalidOperation`, `invalidResult`); `2` usage or I/O error, or no Python 3.
- Windows lookup: the tools come from the source checkout (`cli\windows\..\..\tools`) when the wrapper runs from a clone, otherwise from `<SHIPGLOWS_WINDOWS_WORKSPACE or %USERPROFILE%\ShipGlows>\shipglows\tools`. If neither exists, the command exits 2.
- Parity: `tests/windows/cli-resource-commands.ps1` checks the Windows and Unix wrappers (run with the managed pwsh; it needs Git Bash). Unit tests: `tools.test_markdown_sections`, `tools.test_resource_resolver`, `tools.test_doc_patch`.

### Supply-chain pins and house-rules control planes

- `shipglows check-pins check --repo <path>|--workspace <dir> [--engines-root <dir>] [--default-branch main] [--offline] [--format text|json]` (`s check-pins ...` on Windows) forwards to `tools/check_pins.py`, the single source of truth for sibling engine discovery (`engine-refs`) shared with `tools/pre_push_gate.py`. It validates all 6 shared engines against `origin/<default-branch>` (plus live read-only `git ls-remote` unless `--offline`, never running `git fetch`), malformed/duplicate/orphaned `engine-refs`, Node/Astro/TS lockfile and `packageManager` alignment, retired `@shipglows/astro-engine` references, `pubspec.lock` sibling engine pins, and `run-provide-engines.sh` wrapper hygiene. `check-pins update --repo <path>` refreshes `engine-refs` from local engine HEADs.
- `shipglows house-rules check --repo <path>|--workspace <dir> [--include-user-home] [--user-home <path>] [--format text|json]` (`s house-rules ...` on Windows) forwards to `tools/house_rules.py` to audit LF-normalized SHA-256 drift across `run-provide-engines.sh` (vs canonical `templates/ci/run-provide-engines.sh`), managed ShipGlows instruction blocks (vs `cli/windows/ShipGlows.AgentInstructions.psm1`), and generated `.github/workflows/shipglows-required-gate.yml` files. `house-rules sync --repo <path> [--rule provide_engines_wrapper|required_gate_workflow|all] [--apply]` is dry-run by default and refuses symlink escapes.
- Both tools support opt-in `--envelope` and `--exit-codes sysexits`, bypass the DevServer bootstrap and menu, and are exposed as read-only agent operations (`supply_chain.check_pins` / `shipglows_check_pins`, `supply_chain.house_rules` / `shipglows_house_rules`). Unit tests: `tools.test_check_pins`, `tools.test_house_rules`.
- `shipglows glows-mcp [serve|apps <list|enable|disable|register>]` (alias `shipglows mcp --gateway`, `s glows-mcp ...` on Windows) forwards to `cli/contract/mcp_gateway.py`, exposing the 4-meta-tool MCP stdio gateway (`list_apps`, `find_tools`, `describe_tool`, `call_tool`) over the zero-secret local `apps.json` master switch registry (`%LOCALAPPDATA%\ShipGlows\mcp\apps.json` on Windows, `${XDG_CONFIG_HOME:-~/.config}/shipglows/mcp/apps.json` on POSIX). Registered external desktop apps stay disabled by default, support repeatable `--connection-file` (`connection_files` with `%VAR%` expansion, newest-live selection, and symlink refusal), and talk to `GET /tools` + `POST /call` with `POST /v1/request` fallback. Contract: `skills/references/app-agent-control-contract.md`. Unit tests: `tools.test_mcp_gateway`.
- `shipglows capabilities <sync|search|impact|show|audit>` (routed via `shared-capabilities` internally on Windows so `s capabilities` stays the closed 31-record DevServer snapshot) forwards to `tools/shared_capabilities.py`, reusing `cli/private_data.py`, `tools/check_pins.py`, `tools/semantic_rank.py`, and `cli/contract/`. `sync [--workspace <dir>] [--output-dir <dir>] [--dry-run] [--check]` generates portable, secret-free `capabilities/registry.json` (`schema_version: 1`) and `capabilities/index.md` from real manifests and optional validated `shipglows.capabilities.json` sidecars after verifying `capabilities` namespace `write` permission. Read-only `search --query <text>`, `impact --capability <id>`, `show --capability <id>`, and `audit [--engine <slug|dir>] [--severity <error|warn|info>] [--category <deprecation|reliability|security|design|hygiene>]` expose FR/EN reuse lookup, cross-repo blast radius with pin drift, duplicate packages, orphan engines, contract mirror drift, archived engines, and additive mechanical quality health (`quality_alerts`, `package_health`, `engine_health`, max JSON depth `<= 6`, capped file samples). Exposed in `cli/contract/` as `capabilities.search`, `capabilities.impact`, and `capabilities.audit`. Contract: `skills/references/shared-capabilities-reuse-gate.md`. Unit tests: `tools.test_shared_capabilities`, `tools.test_shared_capabilities_contract`.

### Reading the architecture radar and aligning engine references

A match in `audit.reuse_candidates` identifies source paths to inspect. Compare behavior, exceptions and existing package exports before extracting code. Use the [portfolio decisions](../workflow/specs/shared-architecture-pilot.md#portfolio-decisions--2026-12-22) for the boundaries already reviewed. Regenerate the registry from its sources. Never edit generated counts or suppress matches to indicate completion.

1. Inspect `shipglows capabilities audit` and `python -B tools/pre_push_gate.py engine-refs status --repo <consumer>` from the Core root. Count each project, surface and engine combination separately. One file can contain several pins.
2. A `behind_head` finding can have `remote_tracking: current`. The pin then matches the locally tracked remote tip while the engine checkout has moved. Confirm the live main branch with `git -C <engine> ls-remote origin refs/heads/main` before publication. An offline match cannot establish remote availability.
3. Check dependencies between engines first. Publish only authorized commits in dependency order. If a required pin correction changes the approved publication scope, obtain approval for the additional commit. Updating a consumer does not authorize pushing it.
4. Review existing edits and confirm the local engine tips are published before running `python -B tools/pre_push_gate.py engine-refs update --repo <consumer>`. The updater writes local HEADs. Inspect the diff, repeat status and commit only the intended references.
5. With registry write authorization, run `shipglows capabilities sync`, wait for completion and then run `shipglows capabilities sync --check`. If files changed during the scan, compare the affected inputs before refreshing. A successful check confirms snapshot consistency. Check pin drift separately.

## Linux Flox environment boundaries

The Linux backend separates repository discovery from runtime initialization.
Cloned Git repositories are scanned from native `package.json`, `pubspec.yaml`,
`pyproject.toml`, `requirements.txt`, `Cargo.toml`, or `go.mod` manifests without
creating `.flox`, installing dependencies, opening a picker, or starting PM2.
Each discovered surface enters the registry as `uninitialized`.

An explicit start reuses an owning Flox environment when one exists. Otherwise
it initializes `.flox` in the selected launch surface only, changes that entry
to `stopped`, and continues through dependency setup and PM2 startup. A clone is
therefore never also an implicit start.

A nested directory containing its own `.flox` is an independent environment
boundary. Its subtree is excluded from its parent's launch-target search. Every
bounded monorepo surface is catalogued separately, while an ambiguous root path
is never resolved to one surface alphabetically.

## CLI/SaaS capability snapshot

After a successful Linux project-catalog refresh, the CLI also refreshes
`$SHIPGLOWS_STATE_DIR/cli-capabilities.v1.json`. This snapshot is a bounded,
versioned inventory for the SaaS runner; it is not a remote-command transport.
Its schema is `shipglows.cli-capabilities.v1`, its capability identifiers come
from a closed 30-entry set shared with the runner contract, and every entry has
one of four closed states: `available`, `unavailable`, `degraded`, or `disabled`.

Read-only capabilities derive availability only from already-defined CLI
functions. Authorized actions are advertised as disabled with
`approvalRequired`; operator-only functions are disabled with `operatorOnly`.
The document contains no command, argument, path, port, secret, or credential
payload. Generation rejects unknown or duplicate identifiers, invalid states,
invalid reason codes, and output beyond
`SHIPGLOWS_CLI_CAPABILITIES_MAX_BYTES` (64 KiB by default). It writes a private
candidate in the state directory, atomically replaces the published snapshot,
and preserves the previous valid snapshot if generation fails.

The native Windows CLI publishes the same schema at
`%LOCALAPPDATA%\ShipGlows\DevServer\cli-capabilities.v1.json`, or at the
absolute `SHIPGLOWS_CLI_CAPABILITIES_FILE` override. Every bounded CLI launch
refreshes it atomically before dispatch, and `s capabilities` prints the
validated snapshot. Agent conversations read the file directly through the
runtime-awareness contract; they do not start the CLI. The Windows inventory
uses the same 30 identifiers and marks unsupported Windows behaviors with the
stable `unsupportedWindows` reason code.

The native Windows CLI also publishes the Linux project catalogue schema
`shipglows.cli-project-catalog.v1`, which backs its `project.catalog.read`
capability. `s project-catalog` writes
`%LOCALAPPDATA%\ShipGlows\DevServer\cli-project-catalog.v1.json` (or the
absolute `SHIPGLOWS_CLI_PROJECT_CATALOG_FILE` override) atomically and prints
its path; `-Json` prints the catalogue. A Windows project is a top-level Git
checkout of the workspace, published as `stopped` / `github` without port or
tmux session. The app runner launcher calls this command instead of scanning
the workspace (`tests/windows/devserver-cli-project-catalog.ps1`).

Linux exposes the same command: `shipglows project-catalog` refreshes
`$SHIPGLOWS_STATE_DIR/cli-project-catalog.v1.json` and prints its path, and
`--json` prints the catalogue (`tests/cli/project-catalog-command.sh`). Both
platforms share the schema, the file override, and the stability rule: a path
already published keeps its identifier and preview slug, so a project added
later never renames an existing one. Two differences are deliberate:

- **What is listed.** Linux lists running PM2 and Flutter sessions plus
  registered projects, with their status, port, and tmux session. Windows lists
  the top-level Git checkouts of the workspace, always `stopped`.
- **Identifier of a new path.** Linux uses `prj_` plus the first 32 hex
  characters of SHA-256 over the canonical path (registered projects carry a
  random `prj_` identifier). Windows hashes
  `shipglows-local-dev:<lowercased folder name>`, which continues the
  identifiers the ShipGlows app runner issued before the CLI owned this file.
  Identifiers are therefore local to one machine and are never compared across
  platforms; neither formula changes, because conversations are attached to
  the published identifiers.

The Linux registry stores five fields:

`name|status|port|environment_root|launch_path`

Four-field legacy entries remain readable long enough to preserve a
last-known-good snapshot. The next registry synchronization migrates them
atomically and idempotently. PM2 runs with `cwd=launch_path`; dependency and
application commands run from that directory; `flox activate --dir` always
receives `environment_root`. Destructive environment operations continue to
target the environment root, never only the nested application directory.

## Native Windows DevServer

### Browser Extension Lab

`s extension-inspect` performs bounded, read-only detection of a root `manifest.json`, common built outputs, or the reviewed CRXJS `dev:chrome` contract. A generic project `manifest.json` without the browser-extension field `manifest_version` is ignored instead of being misclassified; a declared but invalid extension manifest still fails closed. Detection does not install dependencies or execute repository scripts, and multiple artifacts fail closed instead of selecting a potentially stale build.

`s extension-lab` accepts one valid Manifest V3 artifact and delegates structured arguments to the pinned ShipGlows Playwright runtime. `-Browser Chromium|Edge|Vivaldi|Firefox` selects a browser-specific artifact and backend while retaining managed Chromium as the default. Chromium-family browsers load through isolated flags plus the capability-checked CDP Extensions fallback; Firefox uses the managed Firefox binary and temporary WebDriver BiDi installation. JSON `browser` evidence includes requested product, engine, exact executable, file version, observed runtime version and `isolatedProfile`. `-ClickSelector` clicks exactly one element, `-VisualSelector` returns bounded DOM, bounds and a fixed computed-style allowlist, and `-Screenshot` retains a `1280 × 800` PNG outside the disposable profile. `-Headless` closes after proof; interactive mode remains open until the isolated browser closes. Personal browser profiles are never targets.

`s obsidian-lab -ProjectPath <plugin>` accepts an already-built specialized Obsidian plugin and never runs repository scripts. It hashes and checks the local BRAT artifact set, creates a disposable profile and vault under the ShipGlows runtime, binds CDP to loopback, launches Obsidian 1.12.7+ with that exact profile, and distinguishes artifact, host-load, interaction, visual, and diagnostic states. `-InteractionCommand <id>` runs one registered command; `-ClickSelector <css>` clicks only one exact match; `-VisualSelector <css>` returns bounded text, geometry, visibility, and computed CSS; `-Screenshot` retains visual evidence outside the disposable run. JSON groups screenshot status/path/viewport and DOM evidence under `visual`. The exact Lab process tree is stopped and the temporary profile/vault are removed. This separates local Obsidian data but does not sandbox hostile plugin code from the Windows account.

The full Windows bootstrap must package `ShipGlows.ExtensionLab.js` and `ShipGlows.ObsidianLab.js` in both `cli/windows` and `runtime/bin` through the managed-file transaction; both are declared in the `windows` and `bin` lists of `cli/windows/ShipGlows.RuntimeFiles.json`.

See `skills/references/browser-extension-lab.md` for agent semantics and `shipglows_data/technical/operator-guides/browser-extension-lab.md` for the beginner journey.

The Windows `full` bootstrap is a separate runtime backend for machines such
as Shadow PC where WSL cannot be used. It owns only local development for
Astro, Vite, browser extensions, Node servers declared by a `.shipglows.node.json`
`server` block, Python/FastAPI, and Flutter Web. Repositories are constrained to the
configured workspace, ports are allocated from `3000..3100`, and process
identity is checked with PID, start time, executable path, and a command
signature before stopping a process. The JSON registry is written through a
validated temporary file and atomic replacement.

### Guided project experience

The Windows CLI presents supported repositories as user-facing experiences,
not as internal detector kinds:

| Detected surface | Status shown to the user | Start/Open outcome |
| --- | --- | --- |
| Astro, Vite, or Python/FastAPI | `Web project` and `URL :<port>` | Start prepares the local server; Open launches its loopback URL. |
| Declared Node server (`server` recipe block) | `Node server` and `URL :<port>` | Start runs the declared package.json script with `PORT` and waits for its readiness path to answer 2xx; Open launches its loopback URL. |
| Flutter Web | `Flutter app` and `App :<port>` | Start prepares the managed headless session; Open switches to the visible managed Chrome session. |
| CRXJS Chrome extension | `Chrome extension`, `HMR :<port>`, and `dist\chrome` | Start prepares Manifest V3 plus HMR; Open launches `chrome://extensions` and the unpacked output folder. |

`s help`, `s status`, the dashboard, the picker and post-registration output
share those terms. Clone and manual registration end with the exact next
command. The complete non-interactive lifecycle is
`s start -ProjectPath <path>`, `s status -ProjectPath <path>`,
`s open -ProjectPath <path>`, then `s stop -ProjectPath <path>`.
Without an interactive console (`[Environment]::UserInteractive` false or stdin
redirected, as in agent tools and CI), no picker or prompt is ever opened:
`s stop` without `-ProjectPath` stops the deepest registered project containing
the working directory, else the single running project below it, and otherwise
exits 1 listing `s stop -ProjectPath <path>` for each running project; every
other command that would pick a project or ask a value exits 1 asking for
`-ProjectPath` (or `-RepositoryUrl`).
The interactive menu exposes the same actions, including `Open / load project`.
If Open targets a stopped project, it identifies the selected experience and
returns the exact Start command instead of reporting an ambiguous missing URL.

An extension's reserved port belongs to the Vite/CRXJS hot-module-reload
channel; it is not a website URL. After Open, the operator still enables
Developer mode, chooses Load unpacked, and selects `dist\chrome`. ShipGlows
opens the relevant tools but never silently installs an extension into a
personal Chrome profile. Current automatic detection is deliberately bounded
to a declared `@crxjs/vite-plugin` dependency plus an explicit `dev:chrome`
script; unsupported extension stacks are not presented as automatically
managed.

The native Windows backend does not activate, parse, or derive project
boundaries from Flox. It discovers supported applications from native manifests
such as `package.json`, `pubspec.yaml`, `pyproject.toml`, and
`requirements.txt`, including nested monorepo launch paths. `.flox` has no
effect on Windows dependencies, variables, launch commands, ports, or project
identity.

Dependency setup passes native package-manager arguments as explicit string arrays: `package-lock.json` and `npm-shrinkwrap.json` select the single `ci` token, while projects without an npm lock use `install`. A pnpm lockfile keeps pnpm, and an exact `packageManager: pnpm@x.y.z` declaration is executed through Corepack so ShipGlows does not substitute its machine-wide pnpm version. For a nested Node surface, a parent `pnpm-workspace.yaml` with a pnpm lock, or a parent `package.json` `workspaces` list (npm or yarn, with `!` exclusions), is inherited only when it explicitly includes the surface, searching up to five parent levels and stopping at a repository boundary. Its install location, manager and lockfile then govern setup, and a pnpm declaration beside an npm lock without a pnpm lock is refused as a conflict. A versioned per-project state below the DevServer runtime records an invariant digest of relevant manifests, lockfiles, exact manager, arguments and artifact strategy only after the package manager succeeds, the expected framework package plus manager/Python/Dart artifacts exist, and the inputs still match their pre-install digest. A bounded interprocess lock serializes setup; the previous state is invalidated before a required attempt, so an unsupported schema, changed execution plan, moving inputs, missing artifacts, or a failed/partial attempt cannot be reused.

Tauri development resolves its Node package manager against the same discovered
workspace root as dependency setup. A nested Tauri surface therefore honors the
workspace lockfile and exact pinned package manager instead of falling back to
the package-manager default for its subdirectory.

A Node surface is classified as `browser-extension` before generic Vite only
when it declares `@crxjs/vite-plugin` and an explicit `dev:chrome` script.
Start runs that script with ShipGlows' reserved loopback HMR port. Readiness
requires the managed process, its listener, and a fresh valid Manifest V3 under
`dist/chrome`; an old package
or an HTTP response alone cannot mark the extension running. Open launches the
browser extension manager beside the generated unpacked directory and never
silently installs into a personal browser profile.

Extension lifecycle diagnostics use the separate source tool
`tools/extension_lab.mjs` and its [usage and proof contract](extension-lifecycle-lab.md).
It collects isolated-world/worker exceptions and the active isolated Chromium
Errors journal while exercising acknowledged pending synchronization. Personal
Chrome journal reading remains a separately authorized UI observation. This tool
is separate from the installed `s extension-inspect`, `s extension-lab` and `s obsidian-lab` commands documented in the Native Windows DevServer section above.

During a full Windows runtime installation, every still-present registered
project is re-registered through the current detector before its managed
environment block is rewritten. This keeps registry kind, launch metadata and
`ENVIRONMENT.md` aligned when a newly installed ShipGlows version introduces a
more specific project kind such as `browser-extension`.

Managed Windows servers are created through `Win32_Process.Create`, outside the one-shot CLI process handle tree, so a caller capturing stdout/stderr receives EOF after readiness. Before launching a child, the WMI wrapper creates a named Windows Job Object with `KILL_ON_JOB_CLOSE`, assigns itself, and fails closed if either operation fails; Node, Astro, Python, Flutter and their descendants therefore share a durable termination boundary. After its direct command exits, the wrapper remains alive while another job member exists, including a Node child created with detached spawn and `unref`. Detached and Flutter wrappers use only the exact absolute `SHIPGLOWS_MANAGED_PWSH` executable already validated by the bootstrap; they never accept `powershell.exe`, discover `pwsh.exe` through `PATH`, or fall back to System32. The registry stores the wrapper PID, command-line fragment and Job Object identity. Readiness requires both verified wrapper identity and the service probe. Stop terminates the exact job (or the verified legacy tree), then marks `stopped` only after both process identity and the assigned listener have disappeared; unproved extinction preserves the live registry state and returns an error. The Flutter supervisor token is read by that wrapper from its existing owner-only token file and is never embedded in the encoded command.

All Windows menus consume the same catalogue produced by one linear workspace
scan. The discovery index is cached in memory and atomically at
`%LOCALAPPDATA%\ShipGlows\DevServer\project-index.json` with its schema,
workspace, scanner version, and generation time. A structurally valid older
index is displayed immediately; in the interactive menu, an index older than
five minutes is rebuilt by a background job that also reconciles live process
state, then adopted on the next dashboard render. The first render therefore
uses the last registry snapshot without waiting on WMI/CIM; lifecycle actions
still revalidate the selected process before mutation. Explicit refresh remains
synchronous. Clone/register/unregister retain
the last usable index and mark it stale instead of forcing a blocking rescan.
Generation timestamps are invariant round-trip `DateTimeOffset` values under
Windows PowerShell 5.1 and managed PowerShell Core, regardless of active locale.
Invalid schema, scanner, workspace, timestamp, or JSON fails closed and triggers
an atomic synchronous rebuild because its identities cannot be trusted. Registry
entries win when discovery and runtime state overlap, so the registry remains
the authority for status, ports, logs, and process identity.

The Windows GitHub clone chooser maintains a separate local index at
`%LOCALAPPDATA%\ShipGlows\DevServer\github-repository-index.json`. It stores only
normalized `owner/repo` identities, never full remote URLs or credentials. Cache
reuse requires the same workspace and an index younger than five minutes. A
successful clone or project catalog invalidation marks this index stale. External
changes to repository remotes may therefore take up to five minutes to appear in
the installed-repository filter. This avoids scanning every `.git` directory or
starting one Git process per installed repository on a cache hit while keeping
GitHub's remote list complete and searchable.

Registry reconciliation reads process start times and executable paths through
the native process snapshot. It batches CIM only for PIDs with a recorded
command signature or an unreadable native executable path, requesting only
ProcessId, ExecutablePath and CommandLine. Callers without the optional PID
selector retain full snapshots. A required executable or command signature that
cannot be observed does not validate identity. The 800 ms cold reconciliation
fixture keeps its existing threshold; signed-process queries still incur CIM
cost and are not covered by that unsigned fixture's performance claim.

The entrypoint dispatches `help`, `exit`, and environment-control commands
before normal DevServer initialization. Authentication and GitHub/update tools
are resolved only when their actions are entered; the Windows menu does not
load the mobile installer module.

The catalogue identity is the canonical runnable `launchPath`. Display names
are the launch path relative to the workspace with `/` separators, or the full
canonical path outside the workspace. Navigation shows only that name; lifecycle
pickers may project status, kind, and port. Every picker maps its displayed row
back to the exact identity and revalidates the current manifest before acting.
A `package.json` without `scripts.dev` is ignored as a non-runnable surface.

Linux-only Flox, PM2, Caddy, autossh, and the interactive `urls` menu are not
emulated on Windows. The full installer prepares Git, GitHub CLI, Node LTS
(including npm), pnpm, uv and Flutter, then enables web and Android support.
An interactive x64 install asks the emulator product question about installing the
Android emulator and creating `ShipGlows_API_36` only when that provisioned state
is incomplete. A complete emulator, Android 36 image, and named AVD skip the
question; a partial state offers repair. Nested-virtualization evidence changes
the warning, not the operator's ability to choose. Accepted emulator and Android
36 image downloads run with visible progress; the AVD is created before
acceleration is checked. Without hardware acceleration it remains
installed, but ShipGlows records that it is not device-ready; the documented
`-accel off -gpu software` path is diagnostic-only and may be unusably slow or
fail to boot. Non-interactive installs never prompt or infer consent.
Validated existing Flutter/Dart, JDK 17 and Android SDK paths are reused without
rewriting their environment ownership. Otherwise JDK 17 is installed first; the
Android terms are then shown before hardened ZIP extraction of command-line tools.
The Windows archive coordinate from Google's SDK repository must match the exact
filename and SHA-256 in the official Android Studio download table; SHA-1-only
repository metadata is never treated as sufficient integrity evidence.
The installer prints the resolved version and size, uses curl's visible progress
bar, bounded retries and partial-transfer resume, then announces checksum and
extraction milestones.
An idempotent rerun probes accepted-license state with only a negative fallback
input; it never turns pending consent into acceptance, while an already accepted
host can continue in non-interactive mode.
API/platform/build-tools and the emulator image use centralized Android 36
coordinates. `sdkmanager --licenses` remains explicit. Non-interactive runs
report pending and never pre-answer them. pnpm's configured global bin directory (the `bin` subdirectory of
`PNPM_HOME` on pnpm v11) is created, added to the user `PATH`, and checked with
`pnpm --version` before the installer reports success. Missing Codex, Claude
Code, OpenCode, Kilo and Gemini CLIs are offered once as a grouped interactive
exact-version installation; authentication is never started. Installed agents receive bounded MCP preparation. OpenCode v2 uses
`mcp.servers`; Kilo prefers `kilo` and detects legacy `kilocode`. Existing
JSON/JSONC remains byte-identical and pending if no proven native edit is safe.
The installer stores no credentials or initiates authentication. Every full
install prepares exact Firebase, Convex, Vercel, Supabase and Clerk CLIs in an
isolated machine `mise` toolbox, FlutterFire through Dart Pub, and Google Cloud
CLI through WinGet. Bounded project detection writes agent-native project
configuration and activates only matching Dart, Playwright, official Firebase,
Convex, Clerk, read-only Supabase and Vercel MCP entrypoints. Web or UI projects
also receive the Hoverify MCP when its browser extension is detected locally.
The generated machine-specific files are kept outside commits through each
repository's local Git exclude file. GitHub's MCP is catalog-only (no startable
agent sign-in; `gh` covers GitHub work). Google Cloud MCPs remain catalog-only until
explicitly selected. `gh` remains the sole GitHub credential owner. Neither Clerk nor GitHub authentication,
project linking, SDK injection or secret retrieval is started. The environment
report records installed and ready/pending MCP state separately for each agent.
Developer Mode remains read-only; the installer can only offer to open the
official Windows settings surface.
The interactive Windows runtime adds `s a` and a root **Authentication** entry.
It reports only redacted states and delegates connect/reconnect/logout to each
official CLI; logout is confirmed, Gemini owns its interactive flow, and Convex
is labelled project-scoped. Credentials and provider output are never copied to
ShipGlows state. Full installation owns one exact user-scope `playwright`
package outside projects, verifies its declared Chromium revision, and exposes
both `playwright` and its bundled `playwright cli` entrypoint through runtime
PATH wrappers.
After the Android CLI preparation, one grouped Windows IDE proposal lists only
missing outcomes. `Google.AndroidStudio` provides the current Android IDE and the
Firebase Device Streaming entry point. `Microsoft.VisualStudio.2022.Community`
is installed with `Microsoft.VisualStudio.Workload.NativeDesktop` and recommended
components so Flutter can compile Windows desktop apps. Detection uses the real
`studio64.exe` and `vswhere` workload evidence; a complete rerun skips the prompt,
while a partial Visual Studio installation is repaired through the official
installer. The flow is bounded, keeps installer progress visible, passes
`--norestart`, and never infers consent in non-interactive execution. It never
starts Firebase authentication, selects a Firebase project, changes billing, or
reserves a remote device; `%USERPROFILE%\.shipglows\environment.md` records that
Device Streaming remains pending until the operator completes those steps inside
Android Studio.
The installer exposes npm, npx, Corepack, pnpm and selected coding agents
through `.cmd` wrappers in the ShipGlows runtime and moves that runtime to the
front of the active process `PATH`. User-scoped blocked `.ps1` shims beside a
verified `.cmd` launcher are preserved under a `shipglows-disabled` backup
name, so pnpm and agent command names remain usable without weakening the
execution policy.
The GitHub repository picker lists repositories accessible to the authenticated
account, normalizes local HTTPS/SSH origins to case-insensitive `owner/repository`
identities, and removes already installed repositories before rendering. Multiple
runnable surfaces in one monorepo therefore hide one repository exactly once, and
a successful clone disappears from the next picker immediately. The picker explicitly
clones the selected repository's HTTPS URL. It therefore
does not inherit a separate GitHub CLI preference for SSH or depend on a local
SSH configuration; GitHub CLI still owns authentication and credential storage,
and configures Git's HTTPS credential helper before each picker clone.
If a repository is outside the Windows DevServer's supported Astro, Vite,
browser-extension, Python, and Flutter Web project kinds, cloning still succeeds and is kept in the workspace;
the CLI keeps the clone, reports the preparation failure, and exits non-zero
rather than removing the clone or presenting the combined clone-and-register
operation as successful.
The Windows launcher resolves only shortcut paths with a native equivalent:
dashboard (`s d`), interactive start (`s e`), restart/stop/stop-all/logs under
`s m ...`, and project navigation (`s m n`). Navigation opens a child
PowerShell in the selected discovered or registered project because a subprocess cannot
change the parent shell's working directory; `exit` returns to the original
shell. Unsupported Linux server paths fail with guidance instead of being
silently remapped.

## Explicit private-data control plane

`shipglows private-data status` and `doctor` (or the Windows `s private-data`
equivalent) expose only whether the durable private repository is configured,
available, clean, and manifest-valid. They never print its path, remote, Git
identity, filenames, or content. `capability <namespace> <read|write>` verifies
that an explicit request matches a declared namespace in the private repository's
data-only manifest; it does not read the namespace itself. `connect --repo` and
`open` are dry plans until `--apply`: connection accepts only an explicit
credential-free HTTPS or SSH URL, can adopt a matching clean existing clone,
and persists configuration only after validation, while opening invokes the
local file manager without printing the path. A repository without a manifest
is diagnosed as legacy and requires an explicit `migrate --manifest ...
--apply`; malformed or unknown future schemas fail closed. Doctor also rejects
tracked paths that are not portable to Windows. `sync <pull|push>` is a dry plan unless `--apply` is present, then refuses
a dirty repository or missing upstream and uses only fast-forward pull or
ordinary push. None of these commands is run by installation, startup, generic
context discovery, or a skill without an explicit private-data request.
The explicit Windows DevServer `s u` / `s update` path downloads the public
bootstrap over HTTPS for the stable channel, or installs the committed
branch of a linked developer checkout. `shipglows update` is the
cross-platform canonical entrypoint and `shipglows update status` is read-only;
on Unix `s u` remains the system-package update action. On Windows, a linked
update installs committed content only (`git archive` of the branch), so a dirty
checkout proceeds with a warning that uncommitted changes are not included, and
an interactive update attempt exits the menu instead of redrawing the project
catalog after success or failure. The Windows path resolves
an immutable source commit, stages and validates the full
managed payload, then classifies the target as `install`, `update`, `repair`, or
`no-op`. Activation is serialized per runtime and transactionally replaces only
the paths recorded in the mode-scoped `.shipglows-runtime-files.<mode>.json`.
Payload-backed managed files must exist before mutation; declared action-generated
managed files, including the native launchers, remain inside the same backup and
rollback set but are verified after the child installer runs. The managed manifest
is committed only after that verification succeeds. A child-installer failure
restores the previous managed files and directory tree byte-for-byte. The
rollback does not reverse third-party package-manager side effects that completed
before a later failure. Existing valid external SDKs and tools remain owned by
the user. Interactive full mode makes one grouped proposal for missing or
version-drifted coding-agent CLIs, installs only accepted exact versions, and
never infers upgrade consent in non-interactive mode. This is the supported
refresh path; the already-installed `cli/windows/install-devserver.ps1` only
copies its current local source and must not be treated as a network updater.

For the native Windows linked development channel, `shipglows skills status`
checks Codex and Claude skill junctions against the root recorded in
`~/.shipglows/development-channel.json`. `shipglows update skills` invokes the
existing native link repair helper for that same root and catalog. These focused
routes do not bootstrap the runtime or require a clean Git checkout; uncommitted
skill edits are already visible through valid junctions. Invalid state and local
directory collisions fail closed. Neither command reloads an existing agent's
context. The launcher must itself be deployed before these routes are available
through an older installed command.

`registry.lock` serializes registry read/merge/write only; slow reconciliation
probes run before it is taken. The holder records its pid, operation and command
in `registry.lock.owner.json`, and a waiter that times out after 15 s names it.
`s doctor [-Json]` classifies every managed PowerShell process against the
registry: each running session owns a job supervisor (plus a Flutter supervisor
for Flutter) and a detached WMI-created exit watcher that records an unrequested
exit; when that exited target owned a shared frontend, the watcher also stops
its dependent targets through `s stop` semantics. Only a supervisor no running session owns, or a watcher whose process has
already exited, is an orphan; it is stopped with its tree only after an interactive
confirmation. A process still recorded by an ended session is `stale`: doctor
names the `s stop -ProjectPath` command instead of killing it. `s unlock` names the lock holder and stops it only after
confirmation. Both list without stopping anything in a non-interactive console.

Windows reserves TCP port ranges (Hyper-V, WSL, Docker, WinNAT; see
`netsh int ipv4 show excludedportrange protocol=tcp`) that change across
reboots and cannot be bound even when nothing listens. `Get-SgExcludedPortRanges`
reads them live (5 s cache); `Test-SgPortAllocatable` rejects any port inside a
range, and `Reserve-SgProjectPort` reassigns a free port outside the ranges, with
a warning, when a configured or persisted port falls inside one instead of failing.
The new port rewrites the surface `ENVIRONMENT.md` through the usual primary-port
write. A port that is truly in use, held by another surface, or otherwise not
bindable still fails with an explicit reason; a listening holder is named with its
PID, start time and redacted command line, or reported as no longer running. A start
refused because the target lock is busy names the holder recorded in the runtime
directory's `target-*.lock.owner.json`. `s doctor [-Json]` also lists the
excluded ranges and the registered ports inside them.

Windows also hands out ephemeral ports (any bind to port 0) from its dynamic TCP
range, `netsh int ipv4 show dynamicport tcp`, by default 49152-65535. Some
software lowers it; on 2026-11-23 the operator host had 1024-15000 for IPv4 and
IPv6, so the Dart DDS (`dds_aot.dart.snapshot --bind-port=0`) and `flutter run` of a
Flutter web-server session took 3024, 3032 and 3034 inside the managed 3000-3100
range and blocked other projects on their configured port. Pinning one Flutter
port does not help: DDS, DWDS and other tools open several port-0 sockets each.
`Get-SgDynamicPortRange` reads the range live (5 s cache, locale-independent);
`s doctor [-Json]` reports `DynamicOverlap` with the elevated fix
`netsh int ipv4 set dynamicport tcp start=49152 num=16384; netsh int ipv6 set dynamicport tcp start=49152 num=16384`,
and a configured port refused as busy inside that range names the same cause and
command. ShipGlows never changes the host range itself: it is a machine-wide,
administrator setting.

Windows exposes a separate global developer-tool surface through
`shipglows tools status|update` and `s tools status|update`. Status is read-only:
it shows the declared ShipGlows-owned scope, asks WinGet for its available
upgrade preview, and compares installed npm/pnpm versions with exact stable
registry coordinates. Update requires an interactive confirmation and invokes
the already-installed full convergence engine without downloading or switching
the ShipGlows source channel. WinGet mutations are restricted to the exact
allowlist for Git, GitHub CLI, Node LTS, mise, uv, Google Cloud CLI, and Doppler;
npm and pnpm targets are resolved and installed as exact registry versions.
Normal convergence then repairs and verifies managed wrappers, coding agents,
service CLIs, Playwright, MCP configuration, and the environment report. The
route never uses `winget upgrade --all` and never changes project manifests,
lockfiles, dependencies, `node_modules`, credentials, SDK licences, IDEs,
Windows Update, or restart policy.

On Windows, the DevServer header immediately renders the cached ShipGlows
runtime status and refreshes it asynchronously at most once per six hours.
`shipglows-version.json` is the canonical SemVer release coordinate; the
installer records it with the immutable source commit. Green means current,
orange means a patch or linked-source update is available, and red means a
minor or major release was missed. A failed network check preserves the last
valid cache and never blocks the menu; an available update points to `s update`.

The native full installer composes a UI-free operation engine with a console
adapter. The engine emits stable started/progress/completed/failed/timed-out
events and never reads input, writes host output, chooses colors, or invokes an
interactive selector. It also emits phase and awaiting-input transitions. The
console adapter owns consent prompts, renders the current phase immediately,
prints an explicit input-wait state, and renders a time-aware spinner for captured long-running work; redirected/non-interactive
output receives deterministic start and terminal lines without animation.
Phase timing is suspended across the input boundary and resumes only after the
console reports that an answer was received, so elapsed time never includes a
human consent pause.
Quick probes remain silent, while agent/service CLI installs, captured MCP
configuration, Flutter/Android preparation, Playwright packages and browser
preparation use the visible operation boundary.
Captured Flutter readiness diagnostics are summarized to the validated
toolchain, licence, and device states when they succeed. On failure, the
console prints only a cleaned, actionable excerpt bounded to three lines and
480 characters; it still reports the failed operation and never silently
converts diagnostic failure into success. Full `flutter doctor -v` and
`flutter devices` output remains captured for evaluation rather than dumped to
the normal installer console.
Provider command exit codes are provisional until bounded final observation:
trusted `mise`, an exact runnable service CLI, native Claude re-read, and decoded
Codex MCP JSON may establish convergence after an ambiguous provider exit.
Trusted mise observation accepts the native autonomous calendar version emitted
by current Windows builds, including output accompanied by separate warnings.

### Development environment and project URL

The Windows full installer writes `%USERPROFILE%\.shipglows\environment.md`.
It records the stable host facts: Windows, PowerShell, Codex CLI installation,
Python, Flutter/Dart, Android toolchain/license/device readiness, emulator package,
named-AVD and acceleration readiness, the next Android action when setup is pending, Playwright
configuration, Android Studio, Flutter Windows C++ readiness, Firebase Device
Streaming state and the native ShipGlows DevServer. The installer also
maintains bounded native instruction blocks for detected agents: Codex
`~/.codex/AGENTS.md`, Claude `~/.claude/CLAUDE.md`, OpenCode
`~/.config/opencode/AGENTS.md`, Kilo `~/.config/kilo/AGENTS.md`, and Gemini
`~/.gemini/GEMINI.md`. Existing
instructions outside the block remain unchanged. The shared block points to this
file, prefers a purpose-built callable tool, checks direct and deferred discovery,
and redirects uncertain capability state to `$shipglows context` instead of
embedding a stale machine-specific tool list. It does not wrap agent commands.
That block treats a clear bounded request as authority for its few coherent
enumerable actions and targets when the agent need not choose a material
direction, never for a chantier. Targeted file modifications, exact-scope
commits, ordinary resolved pushes, and small explicit sequences execute without
another prompt. Local versus remote and model reasoning effort never change the
classification. Bounded agent-proposed actions or almost-clear intent use fast
validation; unknown, unbounded, or materially directional work uses the full
plan. Force push and destructive or irreversible actions retain stricter gates.

For each registered project, the Windows CLI maintains a bounded ShipGlows block
inside the visible, versioned `<project-root>\ENVIRONMENT.md`. It preserves any
existing project content and records the manager, project kind, durable assigned port and
canonical loopback URL. Browser extensions instead record that a normal page URL is not applicable and name their unpacked Chrome directory. The Windows registry remains authoritative for live
status, so start and stop do not create tracked-document churn. `s open` uses
the active registry entry instead of guessing from repository scripts.
For an extension, that managed block also records the complete operator route:
Start, Open, enable Chrome Developer mode, choose Load unpacked, select
`dist\chrome`, then Stop. It repeats that personal-profile installation always
requires an explicit user action.

The managed block carries the explicit schema
`shipglows-project-environment/v2`. An unversioned legacy ShipGlows block is
treated as `legacy/v0` and upgraded automatically on registration, start, or
installer reconciliation; v1 is accepted and upgraded by the same bounded writer. Rewriting v2 is byte-idempotent and preserves all
content outside the managed markers. Unknown future schemas, incomplete
markers, and duplicated blocks fail closed without changing the file.

The installer reconciles every registered project. It removes only the former
ShipGlows-managed `.shipglows/server.env` file and its exact `.git/info/exclude`
entry; unrelated hidden files and Git exclusions remain untouched.

For a Windows managed start, port precedence is exactly:

`requested port > process SHIPGLOWS_ENV_PORT > project .shipglows.env > persistent registry > first free 3000..3100`

The precedence method is shared; the resulting number is project-specific. A
port declared in `package.json`, Astro, or Vite is a direct-launch fallback, not
the URL of the ShipGlows-managed server. `.shipglows.env` remains the separate
optional committed runtime policy file. ChatGPT apps/connectors and Codex CLI
tools remain separate surfaces. Current-turn authority includes both directly
exposed tools and host-provided deferred/searchable catalogs; a configured tool
is not declared unavailable from the first visible list alone. `$shipglows context` reads the global document, project document and
registry in read-only mode and never launches a fallback server.
Native Windows Flutter Web starts through `flutter run --machine -d chrome` in
a ShipGlows-owned headless Chrome profile. Readiness requires matching
`app.start` and `app.started` JSON events; HTTP or TCP availability alone never
marks it running. During an active Flutter Windows build, startup is cut only
after 300 seconds without any file write under `build/windows` (reported as a
stalled build) or after a 1800-second hard cap; other devices keep the
600-second build window. `s reload -ProjectPath <path>` dispatches an authenticated
hot reload only to a running managed Flutter session whose registered process,
supervisor state, daemon and app identity still match; it never substitutes stop/start
or a native rebuild. `s reload -Full` sends a hot restart (`fullRestart: true`)
through the same checks, rebuilding app state from `main()` when routes or
initializers change. A reload Flutter rejects (`app.restart` answering
`result.code != 0`, e.g. compile errors, `DevFS synchronization failed` or a debug
service timeout) fails the command with the code, the first line of Flutter's
message (bounded and redacted) and the session's `flutter.stderr.log` path instead of
reporting success. The supervisor waits 30 s for a reload or hot restart response,
because Flutter's debug service alone waits 10 s for connected browsers on top of
the recompile, and the CLI 40 s; meanwhile its loop handles no other command, so a
`s stop` arriving then can use the verified forced stop. Each reload, from `s reload`
or from the source watcher, is recorded in `flutter.reload.log` (time, id, source,
kind, outcome, duration, reason), copied to `reload.log` beside the durable session
logs: watcher failures print nothing, and `flutter.stdout.log` has no timestamps. An
accepted reload clears the previous reload failure from the supervisor state. The source
watcher subscribes to Windows file-change events on `lib/` through `Register-ObjectEvent`
(Dart files, plus folder creations, deletions and renames, which may carry Dart files) and
the supervisor loop reads that queue synchronously every 100 ms: an idle session never walks
the tree, and an event-buffer overflow counts as one change. `s open` restarts that managed Flutter session with visible
Chrome while preserving debug/hot-reload support. The advanced
`SHIPGLOWS_FLUTTER_DEVICE=web-server` policy retains the manual Dart Debug
browser workflow. A bounded per-launch supervisor retains Flutter machine stdin
and stdout after the CLI exits. It records the last protocol event, Flutter exit
code and exit reason, and registry reconciliation requires its `running` state
instead of trusting a live wrapper alone. It also records the loopback-only
VM service (`app.debugPort` `wsUri`), DevTools (`app.devTools`) and DTD
(`app.dtd`) URIs of its own app, cleared on `app.stop` or exit; reconciliation
mirrors them into the session's `vmServiceUri`, `devToolsUri` and `dtdUri`, and
`s status` prints `VM service` / `DevTools` lines for a running target. Its
`flutter.stdout.log` / `flutter.stderr.log` are the single live log source:
`s status`, `s logs` and `-Json` point to them while the launch directory
exists, and the durable session logs receive one post-mortem copy at stop. State readers allow delete sharing,
while atomic publication retries only transient Windows sharing violations for
a bounded interval and propagates persistent or unrelated I/O failures. On Windows desktop, cleanup recognizes
only the exact current-project Debug runner declared by `BINARY_NAME`; transient
debug-connection failures receive one retry only after verified extinction.
When the supervisor does not acknowledge the authenticated stop, the stop kills
the tree of every process whose command line names the session's private launch
directory (supervisor, Flutter tool, Chrome profile) before the Job; extinction,
and therefore the `stopped` registry write, requires those processes and the
browser profile to be gone, with one forced pass before the registry is left
untouched. `ShipGlows.MobileToolchain.psm1` keeps its start-time-checked
`Stop-SgProcessTree` module-private so it cannot shadow DevServer's helper.
The ordinary attachment deadline remains bounded, while an explicit active
Flutter build receives a separate ten-minute ceiling so a healthy cold Windows
compile is not terminated at the ninety-second attachment boundary. Supervisor
death still fails immediately during that extended build window. When the build
finishes, the ordinary attachment deadline starts fresh so a long compile does
not consume the VM Service connection window. Cleanup requires a stable quiet
period and reaps any strictly attributed Windows runner that appears late before
a retry or registry release. It debounces relevant `lib/**/*.dart` changes
for 500 ms and issues the allowlisted `app.restart` request; authenticated local
IPC owns only reload, stop, and open operations. Command resolution prefers the
active process `PATH`, then accepts only the complete non-reparse Flutter/Dart
pair under `%LOCALAPPDATA%\ShipGlows\flutter`; this keeps an already-open agent
usable immediately after the installer persistently updates the user `PATH`.
The Flutter supervisor applies the same stale-process recovery to the persisted
user `CHROME_EXECUTABLE`, then still requires a non-reparse executable below
the managed `%LOCALAPPDATA%\ms-playwright` root.
- `cli/lib.sh::ui_box_header` (deprecated: use `ui_screen_header` or `ui_text_center`): prints fixed-width boxed CLI headers so left and
  right borders stay aligned across dashboard, logs, health, and success blocks.
- `cli/lib.sh::env_start`, `env_stop`, `env_restart`, `env_remove`: core environment lifecycle.
- A project may commit a data-only runtime policy file named `.shipglows.env`.
  Its closed schema accepts blank lines, comments, and only
  `SHIPGLOWS_ENV_PORT=<1024-65535>` and `SHIPGLOWS_AUTO_REPAIR=true|false`.
  Native Windows Flutter additionally accepts
  `SHIPGLOWS_FLUTTER_DEVICE=chrome|web-server` and a project-contained existing
  `SHIPGLOWS_DART_DEFINE_FILE=<relative-path>`. ShipGlows passes only that path
  to `--dart-define-from-file`; it does not copy referenced values to logs.
  The file is never sourced as shell code and must contain neither secrets nor
  general dotenv configuration. Unknown or malformed entries fail the launch
  loudly, so a typo cannot silently restore a safety-sensitive default. When
  the file is absent, ShipGlows dynamically allocates the port and enables
  automatic recovery. A port setting pins the generated PM2 port; a value of
  `SHIPGLOWS_AUTO_REPAIR=false` makes `env_restart` show the relevant PM2 logs,
  offer Codex repair, return failure, and never regenerate the runtime through
  `env_start` after a failed restart or PM2 crash loop. A one-shot process
  environment value for `SHIPGLOWS_ENV_PORT` takes precedence.
- `env_start` detects Astro projects and sets `ASTRO_DEV_BACKGROUND=0` in their
  generated PM2 environment. Astro 7 automatically detaches `astro dev` when
  it detects an AI coding agent; PM2 is already the supervisor, so Astro must
  remain in the foreground to avoid supervising a short-lived launcher.
- `cli/lib.sh::env_remove` also stops project-scoped Flutter Web tmux sessions,
  unregisters the local Flox environment, synchronizes Caddy and the durable
  environment registry, and rejects absolute directories that are not Flox
  projects before deletion. It also terminates TCP listeners whose process cwd
  is the project directory or one of its descendants. Non-listening shells and
  tools are deliberately preserved; failure to stop a matched listener aborts
  before deleting the project tree. Listener discovery is rescanned until a
  bounded stable quiescence window is reached, so supervisors cannot hide a
  respawn behind one snapshot. Before every TERM or KILL, ShipGlows revalidates
  the PID start time and cwd from `/proc` to avoid signalling a reused PID or a
  process that moved outside the project scope.
- `cli/lib.sh::list_pm2_app_names`, `list_all_stop_targets`, and
  `pm2_stop_app_by_name`: PM2 stop safety helpers used to stop both
  disk-discovered environments and PM2-only orphan entries.
- `cli/lib.sh::action_flutter_web`: interactive Flutter Web preview through `tmux`
  with hot reload/hot restart control.
- `cli/lib.sh::action_blacksmith_setup`: guided official-first Blacksmith setup
  screen for CLI presence, local auth status, GitHub App guidance, runner tags,
  SSH Access debugging guidance, and Testbox init commands. It prints required
  terminal commands instead of running interactive install/auth/project mutation
  steps automatically, and routes remote Blacksmith auth through the local
  tunnel menu.
- `cli/lib.sh::action_turso_setup`: guided Turso setup screen under Agents. It
  reports CLI/auth status through `turso auth whoami`, routes browser login to
  the local `urls` Turso helper, and prints ContentFlow schema-check commands
  without reading or storing Turso tokens.
- `cli/lib.sh::action_codex_launcher`: interactive Codex launcher for choosing a
  workspace and enabling selected MCP providers for the new Codex session only.
- `cli/lib.sh::action_mcp_menu`: grouped MCP/Codex menu that routes to the Codex
  launcher or the local OAuth tunnel instructions.
- `cli/lib.sh::action_github_auth`: official GitHub CLI login/status screen for
  repository listing and deploy-from-GitHub readiness. It delegates token
  handling to `gh` and must not read or store GitHub tokens.
- `cli/lib.sh::deploy_github_project`: clones and synchronizes every bounded
  runnable surface into the Linux registry as `uninitialized`, then returns.
  It creates no Flox state, installs no dependencies, opens no launch picker,
  and starts no PM2 process, matching the native Windows clone contract. An
  existing destination is refused and left unchanged.
- `cli/lib.sh::action_reboot_vm`: explicit confirmed VM reboot action from the
  system menu. It supports `SHIPGLOWS_REBOOT_DRY_RUN=1` for smoke checks.
- `cli/lib.sh::mcp_cleanup_menu`: health-menu cleanup for local MCP process
  groups. It lists provider/RAM/uptime/parent Codex evidence and stops only a
  confirmed process group.
- `cli/lib.sh::action_health`: renders the system monitor with RAM, disk, swap,
  process, and PM2 health first, then uses explicit one-key actions for cleanup
  commands. It must not route destructive cleanup options through
  searchable/default-select menus. Available RAM is healthy at or above 20%,
  warning below 20%, and critical below 10%; those levels remain distinct in
  the menu cache and header. The combined system level also warns at 80% swap
  use or sustained PSI memory `some` pressure, and becomes critical when PSI
  `full` reaches 10% or when swap reaches 90% while available RAM is already
  below 20%. Swap use alone never becomes a critical incident because Linux
  may retain inactive pages there after pressure has cleared. PSI is optional:
  kernels without `/proc/pressure/memory` retain the RAM/swap classification.
  `SHIPGLOWS_MEM_*`, `SHIPGLOWS_SWAP_*`, and `SHIPGLOWS_MEM_PSI_*` configure
  validated thresholds. The legacy `SHIPGLOWS_MEM_WARN_GB` applies only when
  explicitly set. Missing swap remains a separate capacity-risk warning.
- `cli/lib.sh::emergency_process_rescue_menu`: the `e` Health action lists only
  same-user Vercel CLI groups whose candidate process has PPID 1, no TTY, at
  least 100 MB RSS, and at least two minutes of age. Every member of the group
  is re-read before signaling; an unknown signature, another user, any TTY, or
  a shell, Codex, SSH, tmux, systemd, PM2, Caddy, or application process makes
  the whole group ineligible. Display output contains provider, IDs, RSS and
  age but never full arguments. The operator selects one group and confirms
  `SIGTERM`; a surviving group requires a separate confirmation for `SIGKILL`.
- `cli/lib.sh::disk_cleanup_menu`: one-key disk cleanup flow for old Codex/Claude
  history files, agent caches/logs, safe dev caches, and heavier regenerated
  dev state. The light tier targets low-risk package/tool caches; the
  aggressive tier also removes large regenerated state such as Gradle caches,
  Dart analysis cache, pub cache, selected local editor/agent state, and
  common workspace artifacts (`node_modules`, `venv`, `.dart_tool`, build
  directories). It shows estimated recoverable space and protects auth,
  config, skills, memories, source trees, recent agent histories, PNPM homes,
  configured PNPM stores, and PNPM global binaries. After a completed cleanup,
  `x` returns directly to the root menu instead of leaving the operator at a
  generic submenu pause.
- `cli/lib.sh::disk_usage_details_menu`: read-only disk usage detail view for the
  largest PM2 log files, `$HOME` entries, project/work directories, and root
  filesystem entries.
- `cli/lib.sh::cleanup_pm2_logs_with_rotation`: truncates PM2 daemon/app logs and
  configures `pm2-logrotate` (`max_size=50M`, `retain=5` by default) so PM2
  logs cannot refill the disk unchecked.
- Command submenus that can start, stop, restart, launch, or clean up runtime
  state should use explicit one-key choices or confirmations; `ui_filter_choose`
  is reserved for longer data-selection lists and flushes pending input before
  opening the filter. The shared input flush now waits for a short quiet window
  on `/dev/tty` instead of a single immediate drain so fast `key + Enter`
  sequences from one-key menus do not leak into the next searchable selector.
- `cli/lib.sh::refresh_user_caddy_from_pm2` and
  `sync_caddy_after_pm2_change`: user-mode Caddy lifecycle helpers. They write
  mutable service state under the operator's `~/.shipglows/state/caddy`, refresh
  routes from online PM2 apps, and stop Caddy when no PM2 app is online.
- `cli/lib.sh::action_publish`: public exposure through Caddy and DuckDNS.

## Control Flow

```text
cli/shipglows.sh
  -> source cli/lib.sh
  -> main
  -> check_prerequisites
  -> run_menu OR run_menu_shortcut
  -> action_* handler
  -> PM2 / Flox / user Caddy / optional DuckDNS side effect
```

For projects detected from `pubspec.yaml`, runtime provisioning is explicit:
- `dart` projects must ensure Dart packages in project Flox before launch.
- `flutter` projects must ensure Flutter packages in project Flox before launch.
- existing `.flox` environments are repaired idempotently for Dart/Flutter
  runtime packages before startup continues.
- runtime override variables are treated as untrusted input and validated as
  simple Flox package tokens before any `flox install` call.

Flutter Web has two runtime paths:
- PM2-managed launch remains available through the normal environment lifecycle.
- A `package.json` without a supported JS framework or exact runnable `dev` /
  `start` script must not block `pubspec.yaml` detection; mixed Flutter +
  Convex projects still use the Flutter Web command.
- Interactive preview uses `tmux` from `action_flutter_web`, starts
  `flutter run -d web-server --web-hostname 0.0.0.0 --web-port <port>` inside
  the project Flox environment, records the session in
  `SHIPGLOWS_FLUTTER_WEB_SESSIONS_FILE`, and sends `r`/`R` to that session for
  hot reload or hot restart.
- Environment removal stops any registered Flutter Web session for the target
  project before deleting its working tree.

Node framework launch detection reads declared package dependencies rather than
matching arbitrary `package.json` text. With a local `pnpm-lock.yaml`, known
framework binaries use `pnpm exec`; Vue CLI projects are detected through
`@vue/cli-service` and run with an explicit port and `0.0.0.0` host. Generic
project scripts continue to use `pnpm dev` because they are npm scripts, not
package binaries.

## Invariants

- PM2 is the execution state source.
- `invalidate_pm2_cache` must run after PM2 mutations.
- User-mode Caddy follows PM2 online state: environment start refreshes routes,
  environment stop refreshes or stops it, and Stop All stops it when no PM2 app
  remains online.
- The system Caddy service is a legacy/public HTTPS path and should not be left
  running when no PM2 app is online.
- Stop flows must cover PM2 entries even when their project directories are no
  longer resolvable from disk, then persist the stopped state with PM2.
- Remove flows must stop project-scoped interactive sessions, synchronize Caddy
  after PM2 changes, and rebuild the durable environment registry before
  reporting success.
- Generated PM2 ecosystem configs for dev servers must bound automatic restart
  loops so broken commands cannot fill logs indefinitely.
- Generated PM2 ecosystem configs for non-Expo projects must export the
  ShipGlows-assigned port and run the detected command through `flox activate`
  at runtime. When Doppler is enabled, it remains the outer wrapper so secrets
  are injected before the runtime command and ShipGlows's port export still
  wins over a Doppler-provided `PORT`.
- Native Windows reports Doppler CLI readiness and presence-only project
  declaration, but does not automatically wrap DevServer commands with
  `doppler run`. Agents may use that boundary only for an explicit project-owned
  command and an unambiguous development or staging scope; production and
  implicit project/config selection remain separately authorized.
- `env_restart` must confirm that PM2 remains `online` during its stability
  window before reporting success or advertising the application's localhost
  URL.
- Project paths must be validated and absolute before runtime use.
- Port allocation must avoid active socket collisions and PM2 hidden collisions.
- User-visible success and failure should be observable.
- Project tracking initialization must keep ShipGlows-owned `TASKS.md` under
  `SHIPGLOWS_DATA_DIR` and must not create project-local `TASKS.md` symlinks.
  Legacy symlinks from older ShipGlows versions should be removed when they
  point into `shipglows_data`.
- Root interactive menu actions should be dispatched through
  `ui_run_menu_action` in `screen` mode; grouped submenus may use `inline` when
  they already own their screen lifecycle.
- Back/cancel paths should signal parent redraw through the shared UI helpers
  instead of returning like completed actions.
- Subcommand screen headers should use `ui_screen_header` rather than
  hand-counted rules or direct `ui_box_header` calls.
- Generated ecosystem/runtime config is not the hand-edited source of truth; `cli/lib.sh` reads `ecosystem.config.cjs` through a static non-executing literal parser (`parse_ecosystem_config_static`, never `require()`), writes it via JSON serialization (`write_ecosystem_config`), and passes dynamic paths/names to Python/Node/Bash helpers via `argv`/stdin rather than string interpolation.
- PM2 identities for generic monorepo surfaces are derived as
  `<parent-project>_<role>` for `app`, `site`, `lab`, and `worker`; already
  specific directory names remain unchanged. Every lifecycle operation must
  use the same centralized derivation.
- Codex MCP providers are off by default; the runtime launcher enables selected
  providers with session-only config overrides and must not persistently flip
  `~/.codex/config.toml`.
- Dart/Flutter runtime provisioning failures must stop startup before PM2 launch.
- Flutter Web `tmux` preview sessions are interactive developer sessions, not
  PM2-managed production-like processes.

## Failure Modes

- Missing prerequisites should produce an actionable error before secondary failures.
- Unknown shortcut arguments should fail visibly with the available visible root menu keys.
- Invalid shortcut paths should fail visibly with the offending argument
  position instead of silently falling through to the interactive menu.
- Back actions should redraw the parent menu directly instead of requiring an
  extra pause keypress.
- Back/cancel state can be lost when a selector runs inside Bash command
  substitution unless the shared skip-next-pause signal is used.
- PM2 cache drift can make dashboard, health, and port decisions wrong.
- Disk-only environment discovery can miss stale PM2 entries; stop flows should
  union project-discovered environments with PM2 app names.
- Unbounded PM2 autorestart can turn a missing directory, missing dependency, or
  failing dev command into a restart storm and log growth incident.
- A successful `pm2 restart` command alone is not runtime proof: a process can
  enter `waiting restart` immediately afterwards, so the menu must report the
  failed stabilization and point to its PM2 logs.
- User-mode Caddy startup failures must not block PM2 app startup, but they must
  be visible with the runtime log path.
- Caddy/DuckDNS publishing failures must not be reported as successful public exposure.
- Broad shell parsing can misread structured state; use `jq`, Node, or existing structured helpers where available.
- Invalid Dart/Flutter package overrides (paths, shell fragments, option-like tokens) must be rejected before invoking `flox install`.
- Missing `tmux` should block only the interactive Flutter Web preview path and
  produce an actionable operator message.
- Missing Blacksmith CLI or auth should be shown as a setup status, not as a
  runtime failure; the menu must print the official next command when an
  interactive Blacksmith step is required.
- Missing Turso CLI or auth should be shown as setup status; the server menu
  should route login to local tunnel tooling instead of asking the remote shell
  to open a browser callback directly.
- Blacksmith SSH Access is an organization/GitHub user capability, not a
  ShipGlows server install step. The runtime menu should explain where to find
  the `Setup runner` SSH command and should not attempt to write local
  workstation SSH config from the server.
- The Codex launcher should fail before `exec` when Codex is absent, a selected
  workspace is invalid, or an MCP name is malformed; it must not kill existing
  Codex conversations or MCP processes.
- MCP cleanup should target only local MCP server process groups, ask for
  confirmation, and refuse any process group that contains a `codex` process.
- Emergency process rescue must fail closed when a PID/PGID disappears,
  changes identity, gains a TTY, contains an unrecognized process, or no longer
  satisfies its same-user orphan signature. It must never generalize PPID 1
  into permission to stop arbitrary daemons or application services.
- Disk cleanup must not delete agent auth/config/skills/memories; history
  cleanup is retention-based. Aggressive cleanup may remove regenerated build
  artifacts inside project trees, but not source files, git data, or primary
  repository structure.
- Package-manager caches are disk cleanup targets, not RAM/process cleanup
  targets; PNPM homes and stores are explicitly protected so aggressive cleanup
  does not invalidate PNPM global binaries or downloaded packages.
- PM2 logs can dominate disk usage; disk cleanup should expose their size, offer
  a confirmed flush, and configure rotation rather than relying on manual
  operator cleanup.

## Security Notes

- Do not log tokens, DuckDNS secrets, private paths containing credentials, or raw environment values.
- Public URL publishing is externally visible and needs explicit validation.
- Destructive actions must stay idempotent and confirmation-gated where the UX expects it.
- Process arguments may be inspected only for a closed rescue signature; they
  must not be displayed, cached, logged, or persisted because they can contain
  private targets or credentials.
- Blacksmith credentials are detected only by local credentials-file presence;
  the runtime must not read, print, store, or transform token contents.
- Blacksmith runner SSH diagnostics must not copy raw environment values,
  tokens, cookies, signing keys, or private headers into reports.
- Turso auth status may be checked through `turso auth whoami`; token files
  under `~/.config/turso` must not be read or printed by the runtime menu.
- 3-tier mechanical Git and release gates (`tools/pre_commit_security_gate.py` on staged additions, `tools/pre_push_gate.py` on pushed files, and `tools/security_pattern_probe.py bundle-scan --auto` on existing built client artifacts) fail closed without exposing raw secrets and keep `SHIPGLOWS_PRECOMMIT_BYPASS_REASON` / `SHIPGLOWS_PREPUSH_BYPASS_REASON` explicit.

## Readwise / Reader

`shipglows readwise` et `shipglows-readwise` donnent accès au CLI officiel
Readwise/Reader, indépendamment du démarrage DevServer sous Windows et Linux.
`--help`, `setup`, `status` et la connexion navigateur à port loopback dynamique
sont gérés par ShipGlows ; les opérations de bibliothèque et le renouvellement
de session restent délégués au fournisseur. Voir [installation, authentification
locale et limites du mode readonly](readwise-cli.md). Ce projet utilise le choix
**Doppler : NONE**, enregistré dans `AGENT.md` ; ses commandes se lancent directement.

## Validation

```bash
bash -n cli/shipglows.sh cli/lib.sh cli/lib/*.sh cli/config.sh
bash tests/cli/lib-split-integrity.sh
bash tests/cli/ecosystem-security.sh
tests/cli/environment-remove.sh
tests/runtime/flox-provisioning.sh
rg -n "invalidate_pm2_cache" cli/lib.sh cli/lib
printf 'x\n' | env SHIPGLOWS_PROJECTS_DIR=/tmp/shipglows-empty ./cli/shipglows.sh u
SHIPGLOWS_CODEX_DRY_RUN=1 ./cli/shipglows.sh codex --dir "$PWD" supabase playwright
printf 'x' | bash -lc 'source ./cli/lib.sh; action_health'
printf 'x\n' | bash -lc 'source ./cli/lib.sh; disk_cleanup_menu'
printf 'x\n' | bash -lc 'source ./cli/lib.sh; action_turso_setup'
SHIPGLOWS_PM2_LOG_CLEANUP_DRY_RUN=1 bash -lc 'source ./cli/lib.sh; cleanup_pm2_logs_with_rotation'
bash -lc 'source ./cli/lib.sh; disk_usage_details_menu'
SHIPGLOWS_MCP_CLEANUP_DRY_RUN=1 bash -lc 'source ./cli/lib.sh; mcp_cleanup_menu'
SHIPGLOWS_USER_CADDY_DRY_RUN=1 bash -lc 'source ./cli/lib.sh; refresh_user_caddy_from_pm2'
printf 'o\n' | SHIPGLOWS_REBOOT_DRY_RUN=1 bash -lc 'source ./cli/lib.sh; action_reboot_vm'
```

Run a focused runtime smoke for the touched behavior when practical, for example dashboard/status for read-only changes or a non-production test project for lifecycle changes.

## Reader Checklist

- `cli/shipglows.sh`, `cli/lib.sh`, or `cli/config.sh` changed -> review this doc and `code-docs-map.md`.
- Function structure moved -> update `shipglows_data/technical/context-function-tree.md`.
- User-facing CLI behavior changed -> check `README.md` and `shipglows_data/technical/context.md`.
- Publish or secret handling changed -> check security notes and public docs.

## Maintenance Rule

Update this doc when runtime entrypoints, lifecycle flows, PM2/Flox/Caddy/DuckDNS behavior, validations, or security constraints change.

PowerShell resolves `shipglows.ps1` before `shipglows.cmd`. The focused script now routes runtime update and tool commands through the secure PowerShell bootstrap when called outside the managed host. Bare `shipglows update status` and `shipglows update runtime` therefore do not require a `.cmd` suffix; linked skills keep their separate native route.

## Unified Agent CLI Contract (`cli/contract/`)

`shipglows schema`, `shipglows workflow`, `shipglows run`, and `shipglows mcp` (plus `s schema`, `s workflow`, `s run`, `s mcp` on Windows) provide a stdlib-only agent-first layer over ShipGlows core CLIs while keeping default human output and `shipglows.cli-capabilities.v1` unchanged:

- **Opt-in 7-key envelope**: Python core CLIs (`--envelope`, `--exit-codes default|sysexits`) and Windows DevServer (`-Envelope`, `-ExitCodes default|sysexits`) emit `{ok, schema_version, command, data, pagination, error, hints}` on `stdout`, keeping diagnostics strictly on `stderr` (including when `-Json` is active on Windows DevServer).
- **Authoritative error & hint contract**: `cli/contract/error_codes.py` maps errors to `recoverable`, `replay_safe`, `outcome_unknown`, and semantic sysexits; `hints` separates `next_actions` from human-only `operator_actions`.
- **Schema & thin MCP bridge**: `shipglows schema --format native|openai-tools|anthropic-tools|mcp-tools` derives from `cli/contract/schema_catalog.py` (sharing `static_read_only` with `cli/contract/mcp_server.py`, which runs every tool as an isolated subprocess).
- **Resumable workflows**: `cli/contract/workflow.py` checkpoints steps in user-private SQLite WAL with OS-level advisory `run_id` locks, step/retry/time budgets, human-handoff `waiting_input` pauses, and an operator stop-latch (`--confirm-resume`).

Full contract details: [Unified Agent CLI Contract](cli-agent-contract.md).
