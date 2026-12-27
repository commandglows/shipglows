---
artifact: documentation
metadata_schema_version: "1.0"
artifact_version: "0.38.0"
project: "ShipGlows"
created: "2026-04-25"
updated: "2026-12-27"
status: draft
source_skill: 300-sg-docs
scope: readme
owner: "unknown"
confidence: medium
security_impact: unknown
risk_level: low
docs_impact: yes
linked_systems:
  - cli/shipglows.sh
  - cli/lib.sh
  - cli/config.sh
  - cli/install.sh
  - cli/windows
  - install-shipglows.ps1
  - skills
  - skills/004-sg-deploy/SKILL.md
  - skills/002-sg-maintain/SKILL.md
  - skills/007-sg-content/SKILL.md
  - skills/006-sg-design/SKILL.md
  - skills/008-sg-customer/SKILL.md
  - skills/600-sg-local-cloud-sync/SKILL.md
  - skills/108-sg-browser/SKILL.md
  - skills/003-sg-bug/SKILL.md
  - skills/000-shipglows/SKILL.md
  - skills/references/decision-quality-contract.md
  - skills/references/question-contract.md
  - skills/references/execution-posture-tags.md
  - skills/references/app-blueprints.md
  - skills/references/design-inspiration-library.md
  - shipglows_data/technical
  - shipglows_data/editorial
  - shipglows_data/technical/codex-plugin-packaging.md
  - /home/claude/plugins/shipglows/
depends_on: []
supersedes: []
evidence:
  - "2026-08-30 Flutter live-development update: native Windows and Android use supervised registry-selected targets and reserve standalone builds for release or package-sensitive checks."
  - "2026-08-27 DX ownership decision: 900-shipglows-core maintains skills/doctrine, CLI/DevServer/TUI runtime, installers, coherence, and packaging inside shipglows; shipglows_app separately owns the public site and SaaS."
  - "2026-08-27 approval-boundary correction: clear bounded requests execute directly with focused proof when actions and targets are few and enumerable and no material direction must be chosen; local/remote location and reasoning effort do not change classification."
  - "2026-07-17 atomic routing update: deterministic micro-edits execute directly with focused validation instead of loading a lifecycle skill."
  - "Added 108-sg-browser as the generic non-auth browser verification path."
  - "Added 004-sg-deploy as the release confidence orchestrator."
  - "Added 002-sg-maintain as the recurring project maintenance orchestrator."
  - "Clarified 001-sg-build business-context decision questions."
  - "Added a public and repo-level skill launch cheatsheet for master skill modes."
  - "Added shipglows_data/technical/operator-guides/skill-launch-cheatsheet.md as the standalone Markdown reference."
  - "Clarified that 900-shipglows-core build routes fuzzy skill-maintenance ideas through 700-sg-explore before 100-sg-spec."
  - "Added 007-sg-content as the master content lifecycle entrypoint."
  - "Clarified 001-sg-build delegated sequential subagent consent and separated subagents from parallelism."
  - "Added skills/references/master-delegation-semantics.md as the shared master/orchestrator delegation doctrine."
  - "Added skills/references/master-workflow-lifecycle.md as the shared lifecycle skeleton and clarified bug files as source of truth."
  - "Documented 000-shipglows <instruction> as the recommended non-technical router before direct sg-* expert entrypoints."
  - "Documented the shared question/default contract for numbered questions and context-safe defaults."
  - "Added 006-sg-design as the master design lifecycle entrypoint."
  - "Renamed 008-sg-customer as the customer activation lifecycle for first-success paths, setup guidance, recoverable states, and proof routing."
  - "Added 600-sg-local-cloud-sync as the local-first data promotion, merge, sync UX, and security contract skill."
  - "Clarified 003-sg-bug as a bug lifecycle executor that continues through owner skills and bounded subagents when safe."
  - "Added project competitors/inspirations and affiliate program registries to the business documentation frame."
  - "Added Codex plugin packaging and sparse source bootstrap documentation."
  - "Updated README to reflect the live public site and lightweight plugin distribution path."
  - "Added App Blueprints system: blueprint gate in 001-sg-build, blueprint consumption in 100-sg-spec and 306-sg-scaffold, flutter-crud-content blueprint from ContentGlowz."
  - "Clarified public/docs runtime handoffs: help explains, 000-shipglows routes, owner skills execute, and OpenCode/KiloCode internal calls are not manual operator commands."
  - "Added dedicated repo-visible runtime pages for OpenCode and KiloCode and linked them from the core docs section."
  - "Added Tariq as an invokable named profile for acquisition-channel arbitration and traffic measurement discipline."
  - "Added a private rights-aware design/copy inspiration corpus contract, capture tool, and bounded Inspiration Gate."
  - "Added provider-neutral 006-sg-design animation modes with GSAP optional after fit, lifecycle, and proof gates."
  - "Added an exact sg-help mode catalog with one line per skill and canonical modes."
  - "Adopted the métier-first public hierarchy: 14 public owners in six domains, with human-facing ShipGlows display names, stable `$sg-*` invocation IDs, direct public skill folders, and numeric engines retained for expert compatibility only."
  - "Documented the native Windows full DevServer, optional coding agents, execution-policy-safe wrappers, nested s shortcuts, and collision-safe agent aliases."
  - "Operator confirmed positioning decision SG-BIZ-2026-08-13-01: ShipGlows leads as a business-aware delivery partner; environment operations support execution and proof."
  - "Operator decision 2026-08-20: document #local, #nolocal, and #ci as composable agent execution tags distinct from workflow modes."
  - "Operator decision 2026-08-20: normal installers offer the official Codex plugin, while source contributors use shipglows skills link for live clone-backed skills without a release loop."
  - "Operator decision 2026-08-22: ShipGlows is a business framework shared by humans and AI agents; identity and impact are ambitions, partnership is behavior, and technical execution remains a core strength."
  - "2026-12-05 Aligned repository layout (`memory/`, `marketing/`), CLI/tool summary (`doc`, `resource`, `review`), AST graph `2.2`, zone memory, and 21 codebase-mcp tools."
  - "2026-12-27 Docs alignment: fixed `shipglows_sync_skills.ps1 -Catalog public` example (`public` and `expert` are mutually exclusive), updated `codebase-mcp` to 24 tools, clarified `shipglows_app/site/` boundary, aligned resolution hierarchy, and added `shared_capabilities.py`, `audit_pass.py`, `check_pins.py`, `house_rules.py`, and `mutation_check.py` summaries."
next_step: "Test whether the business-framework category is understood without implying a code library, AI-only tool, or human service"
---

# ShipGlows

> Public-site ownership: the canonical Astro site moved to `/home/claude/shipglows_app/site` on 2026-08-02. The former `shipglows-site/` path in this repository is retired and must not be recreated; remaining references to it are migration debt, not source authority.

Repository boundary: this `shipglows` repository is the internal DX system (skills, CLI/DevServer, TUI, local tooling, installers, packaging, tests, and governance). The separate `shipglows_app` repository owns the public website and SaaS product.

ShipGlows is a business framework for humans and AI agents. It aligns them around shared truth across vision, identity, brand, content, product, technology, growth, delivery, and proof.

Its ambition is clear: create distinctive identities, build businesses that make an impact, and give every ambition a solid technical execution. These are directions for the work, not guaranteed outcomes.
It also includes a dedicated OpenCode skill shim under `.opencode/skills/shipglows/`. The generic repository-level `.agents/skills/shipglows/` shim is intentionally absent because Codex already discovers user skills and plugins there, and exposing both creates duplicate public entrypoints.

Its operating model has four ordered layers:

1. governed business, product, market, brand, portfolio, and evidence context
2. public métier agents that advise, expose consequential choices, and retain outcome ownership
3. structured chantiers that continue through execution, verification, and closure
4. environment, runtime, release, and observability capabilities that make delivery operable and provable

These layers are delivered through a skill system, a server/local CLI, an optional read-only terminal TUI, and a lightweight Codex plugin with public onboarding surfaces.

It is built for solo founders and autonomous builders who want agents to understand the business consequence, carry work through delivery, and prove the intended result without fragile handoffs.

ShipGlows also carries product and claim governance for declared products. The framework does not only route code and docs work; it keeps product inventories, public surfaces, and evidence-backed claims coherent across the package.

## What ShipGlows Does

ShipGlows is designed to solve one problem first: AI-assisted work that loses the business objective between intent, implementation, delivery, and proof.

It connects governed project truth to one business-aware métier owner, then carries the outcome through bounded execution and verification. Server and environment operations are differentiated delivery capabilities inside that partnership, not an equal competing promise. ShipGlows should therefore be read as neither a PM2-oriented server script nor a prompt bundle.

### Business framework, partner behavior

- load only the business and product truth that can change the current decision
- recommend useful strategic directions instead of reducing every choice to technical variants
- question the ordering authority when consequential intent cannot be discovered safely
- refresh canonical governing documents after explicit approval when a material gap would distort the work
- keep one public métier accountable from the accepted outcome through proportional proof

### Server environment management

- deploy and run projects under isolated Flox environments
- manage long-running processes with PM2
- assign and persist project ports
- expose apps through Caddy and DuckDNS
- support local access through SSH tunnel tooling, including password-first pairing promoted safely to a per-device SSH key; this flow is verified on a physical Android Termux device
- run Flutter Web preview sessions in `tmux` with ShipGlows-triggered hot reload

### Structured AI workflows

- clear bounded requests execute directly with focused proof when their few actions and targets are enumerable and no material direction must be chosen; unknown, unbounded, or directional work becomes a supervised chantier
- task tracking and session lifecycle
- fast current-thread recap when a session becomes hard to follow
- spec-driven implementation flow
- verification and remediation loops
- proof-first testing with durable manual checklist artifacts under `shipglows_data/workflow/test-checklists/`
- professional bug management with compact `shipglows_data/workflow/TEST_LOG.md`, one durable Markdown bug file per bug under `shipglows_data/workflow/bugs/`, optional/generated `shipglows_data/workflow/BUGS.md` triage views, and redacted `test-evidence/BUG-ID/` evidence
- audits across code, design, copy, SEO, GTM, deps, perf, and translation
- documentation and research workflows
- product registry and claim-coherence checks for declared products, sales surfaces, and proof-backed public copy

### Your work is backed up. You can always see what changed.

ShipGlows treats Git backup as part of the work, not as cleanup left for the
end. For approved technical chantiers, it saves each completed block in a
commit containing only that work, then pushes it to the project's Git repository. It also
checks for work that still exists only on the current machine when work starts
or resumes, before sensitive changes, and before completion. When everything
is safe, that check stays silent.

The evidence remains explicit:

- `local`: changes still depend on the current machine;
- `backed up`: the relevant work is available from the project's remote Git repository;
- `deployed`: the hosting platform confirms that the intended version is live
  on preview, staging, or production.

A push proves remote backup, not deployment. ShipGlows does not guarantee
GitHub availability, zero data loss, repository protection settings, or
unattended production shipping.

## Core Docs

- Note: the canonical governance corpus lives under `shipglows_data/`. Root-level docs outside `AGENT.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `CHANGELOG.md`, the ShipGlows-managed project runtime summary `ENVIRONMENT.md`, compatibility shell wrappers, and bootstrap entrypoints should be treated as migration debt or explicit compatibility facades, not as the durable source of truth.

- [AGENT.md](./AGENT.md) — agent entrypoint: where to look first depending on the task
- [shipglows_data/technical/context.md](./shipglows_data/technical/context.md) — compact operational map of the project, hotspots, invariants, and edit routing
- [shipglows_data/technical/context-function-tree.md](./shipglows_data/technical/context-function-tree.md) — grouped function tree for the main shell scripts
- [shipglows_data/editorial/content-map.md](./shipglows_data/editorial/content-map.md) — editorial map for blog, docs, landing pages, semantic clusters, and repurposing destinations
- [shipglows_data/editorial/README.md](./shipglows_data/editorial/README.md) — content governance layer for public content, claims, page intent, and Astro content schema boundaries
- [shipglows_data/technical/README.md](./shipglows_data/technical/README.md) — internal technical documentation layer for code-proximate subsystem docs
- [shipglows_data/technical/code-docs-map.md](./shipglows_data/technical/code-docs-map.md) — map from code paths to primary docs, validations, and documentation update triggers
- [shipglows_data/technical/codex-plugin-packaging.md](./shipglows_data/technical/codex-plugin-packaging.md) — internal contract for the lightweight Codex plugin, sparse bootstrap, marketplace entry, and docs links
- [.opencode/skills/shipglows/SKILL.md](./.opencode/skills/shipglows/SKILL.md) — OpenCode-compatible repository skill shim
- [shipglows_data/technical/operator-guides/opencode-shipglows.md](./shipglows_data/technical/operator-guides/opencode-shipglows.md) — repo-visible OpenCode usage, discovery, and configuration page
- [shipglows_data/technical/operator-guides/kilocode-shipglows.md](./shipglows_data/technical/operator-guides/kilocode-shipglows.md) — repo-visible KiloCode usage and compatibility-boundary page
- [shipglows_data/technical/public-site-and-content-runtime.md](./shipglows_data/technical/public-site-and-content-runtime.md) — internal contract for the Astro public site and public/private documentation boundary
- [shipglows_data/technical/operator-guides/skill-launch-cheatsheet.md](./shipglows_data/technical/operator-guides/skill-launch-cheatsheet.md) — Markdown cheatsheet for public modes, expert routes, and composable execution tags
- [shipglows_data/technical/operator-guides/focus-tags-cheatsheet.md](./shipglows_data/technical/operator-guides/focus-tags-cheatsheet.md) — public cheatsheet for lightweight recentering and execution-posture tags, including `#local`, `#nolocal`, and `#ci`
- [skills/references/execution-posture-tags.md](./skills/references/execution-posture-tags.md) — canonical semantics, conflicts, authority boundaries, CI deferral, and legacy normalization for execution tags
- [skills/references/decision-quality-contract.md](./skills/references/decision-quality-contract.md) — shared doctrine for high-quality decisions, code, model routing, and fallback choices
- [skills/references/shipglows-terms.md](./skills/references/shipglows-terms.md) — shared terminology and lightweight focus tags such as `#partner`, `#offer`, `#quality`, `#vfbf`, `#growth`, `#clarity`, `#pitch`, `#portfolio`, `#rules`, `#docs`, `#canon`, `#shipglow`, `#routing`, and `#proof`
- [skills/references/operator-partnership-contract.md](./skills/references/operator-partnership-contract.md) — shared doctrine for agent autonomy, business-partner behavior, and business-aware initiative
  - [skills/references/master-delegation-semantics.md](./skills/references/master-delegation-semantics.md) — shared execution-topology doctrine for master/orchestrator skills
- [skills/references/master-workflow-lifecycle.md](./skills/references/master-workflow-lifecycle.md) — shared lifecycle skeleton and work item model for master/orchestrator skills
- [skills/references/operator-roles/](./skills/references/operator-roles/) — shared operator-role contracts such as `growth-operations-lead`, `product-architecture-planner`, `risk-and-coherence-guardian`, `end-user-adhesion-reviewer`, and `seo-specialist`
- [shipglows_data/business/business.md](./shipglows_data/business/business.md) — target audience, value proposition, business assumptions, and market framing
- [shipglows_data/business/product.md](./shipglows_data/business/product.md) — product scope, workflows, outcomes, and non-goals
- [shipglows_data/branding/branding.md](./shipglows_data/branding/branding.md) — tone, trust posture, vocabulary, and claims boundaries
- [shipglows_data/business/gtm.md](./shipglows_data/business/gtm.md) — public promise, acquisition path, proof points, objections, and funnel assumptions
- [shipglows_data/technical/architecture.md](./shipglows_data/technical/architecture.md) — system structure, boundaries, flows, and technical invariants
- [shipglows_data/technical/guidelines.md](./shipglows_data/technical/guidelines.md) — technical rules, preferred patterns, anti-patterns, and validation expectations
- [shipglows_data/technical/terminal-tui.md](./shipglows_data/technical/terminal-tui.md) — internal contract for the optional read-only terminal dashboard
- [CLAUDE.md](./CLAUDE.md) — repository constraints and coding guidance
- [Workflow doctrine](./shipglows_data/workflow/playbooks/spec-driven-workflow.md) — ShipGlows V3 workflow for `700-sg-explore`, `100-sg-spec`, `101-sg-ready`, `102-sg-start`, `103-sg-verify`, and `104-sg-end`
- [Metadata migration guide](./shipglows_data/technical/metadata-migration-guide.md) — how to adopt ShipGlows metadata and versioning in an existing project
- [skills/references/canonical-paths.md](./skills/references/canonical-paths.md) — path resolution rules for ShipGlows-owned tools, references, templates, and project-local artifacts
- [skills/references/private-data-repo-contract.md](./skills/references/private-data-repo-contract.md) — contract for the separate private data repository used for durable operator-managed data under `~/.shipglows/data/`
- [skills/references/design-inspiration-library.md](./skills/references/design-inspiration-library.md) — private rights-aware sales-page/design reference corpus, capture bundle, and bounded operator-selection gate
- Runtime port and PM2 behavior is documented in [shipglows_data/technical/runtime-cli.md](./shipglows_data/technical/runtime-cli.md); the former root note remains in Git history.
- [local/README.md](./local/README.md) — local tunnel setup
- [tools/codebase-mcp/README.md](./tools/codebase-mcp/README.md) — local MCP server for codebase context management

## Private Data Repo

ShipGlows separates public code from durable private operator data.

- Public code, skills, tools, and governance stay in the ShipGlows repository.
- Durable private operational data lives in `~/.shipglows/data/`.
- That path is intended to be a separate Git repository so operators can version and back up private data without mixing it into public repos.
- The repository remote must be resolved from configuration such as `SHIPGLOWS_PRIVATE_DATA_REPO`; it must not be hardcoded in shared doctrine.

This private repository is for durable operator-managed data such as project fiches and declarative mail-management registries. It may also hold short-retention operational state when versioning improves recovery.

It is not for secrets, OAuth tokens, cookies, SSH keys, or raw email bodies.

Use `~/.shipglows/data/mail-intake/` for a short-retention private mail review queue when versioning improves recovery.

The separate design/copy inspiration corpus defaults to `${SHIPGLOWS_INSPIRATION_LIBRARY_DIR:-${SHIPGLOWS_PRIVATE_DIR:-$HOME/.shipglows}/design-inspiration-library}` because durable cross-project marketing examples do not belong in `~/.shipglows/data/`. Capture one synthetic fixture with `python3 tools/capture_design_inspiration.py --fixture tools/fixtures/design-inspiration/sample-sales-page.html --output "$TMPDIR/shipglows-inspiration-test" --id sample-sales-page --no-network`. Source-derived text and images remain private; public files contain only contracts, code, schemas, and synthetic fixtures.

## Distribution and Installation

The current public website is deployed at:

```text
https://shipglows.com
```

It is the public explanation, docs, pricing hypothesis, FAQ, and skill-discovery surface. The GitHub repository remains the source of truth for the full ShipGlows skill and reference corpus.

### Local or server install

```bash
# Detect Termux/root automatically, otherwise ask local or full
curl -fsSL https://shipglows.com/shipglows-script | sh
```

The Linux `full` server mode supports Ubuntu, Debian, and derivatives whose
`/etc/os-release` explicitly declares Ubuntu or Debian compatibility. Other
Linux distributions are rejected before package installation; `local` mode
remains available where its own dependencies are already supported.

On native Windows without WSL, the same public endpoint exposes the
PowerShell local installer. It downloads the public repository as a ZIP and
installs the Windows OpenSSH Client automatically when needed. Windows may
show a UAC administrator confirmation:

```powershell
$installer = Join-Path $env:TEMP 'shipglows-install.ps1'
curl.exe -fsSL 'https://shipglows.com/shipglows-script?format=powershell' -o $installer
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer
```

Pour forcer une version ou un tag GitHub précis, ajoutez par exemple
`-Version v1.2.3` à la dernière commande. `-Branch` reste accepté pour une
branche donnée. Le bootstrap résout d'abord cette référence vers le SHA canonique
retourné par GitHub, puis télécharge uniquement l'archive immuable de ce commit.

In an interactive Windows console, the bootstrap asks for SSH tunnels or the
recommended local DevServer. The DevServer installs only the native PowerShell
runtime for Astro, Vite, Python/FastAPI, and Flutter applications targeting Web,
Windows desktop, or Android, prepares Git, GitHub CLI,
Node LTS/npm, pnpm, uv and a resolved Flutter commit automatically. Valid external
WSL remains optional and independent from ShipGlows. In the interactive full
installer, a separate consent can install Ubuntu through the official Windows
flow; restart and first-user initialization remain user-owned. Once Ubuntu is
ready, another independent consent can install the pinned Turso Cloud CLI v1.0.32
in `~/.local/bin` after SHA-256 verification. ShipGlows never starts Turso login,
database creation, token creation, a shell, or a migration.

Valid external
Flutter/Dart, JDK 17 and Android SDK installations are reused without replacing
their environment variables or `PATH`; a validated ShipGlows-managed Flutter SDK
always reconverges its own `bin` directory into the user and active installer
`PATH`. Every full rerun converges that managed SDK to the exact
ShipGlows-validated Flutter baseline (Flutter 3.50.3, Dart 3.14.3, commit
`493b58a7f990b9f69491a0116208c713946ece77`) and checks out a local branch named
`stable` tracking the pinned `origin/shipglows-stable` ref. This baseline moves
only through an intentional ShipGlows maintenance change, so rerunning the
installer cannot silently change a project's SDK. ShipGlows refuses a
non-official origin or tracked local changes and restores the previously
validated revision if the baseline cannot start. External Flutter installations
are never updated by this convergence.
Otherwise JDK 17 is installed user-scope,
then the official Android terms are presented before Android command-line tools
are downloaded. Their repository coordinate must match the Windows archive and
SHA-256 published in the official Android Studio download table; refusal,
metadata disagreement or non-interactive execution remains `pending`.
The archive download announces its resolved version and size, shows curl progress,
and uses bounded retries with partial-transfer resume before checksum validation.
On rerun, already accepted SDK licenses are recognized by a bounded non-accepting
probe, so non-interactive convergence can continue without replaying consent.
On an interactive x64 install, the emulator question asks whether to install
the Android emulator and create the `ShipGlows_API_36` virtual device. A rerun
skips that question when the emulator, Android 36 image, and named AVD are all
present; a partial state offers repair instead. If hardware acceleration is
uncertain, the installer warns before asking but never silently chooses the phone
path; accepted downloads keep progress visible.
Android licenses and Windows confirmations remain explicit, and non-interactive
runs report them as pending instead of accepting or blocking.
Interactive updates show the current high-level phase immediately, retain elapsed
time on captured long-running commands, and print an explicit `[input]` state
before every question so an active installer is not mistaken for a frozen window.
The phase duration counts installer work only: time spent waiting for a human
answer is suspended, then a clear `[continue] Answer received` line restarts it.
When the workspace contains a Tauri Android project, the same full installer
offers one reusable host setup: the ShipGlows-validated Rust toolchain and four
Android targets through an isolated `mise` environment, plus the exact NDK through
`sdkmanager`. PATH-backed `cargo`, `rustc`, and `rustup` wrappers reproduce that
isolated safe environment without a PowerShell profile or a global `mise trust` change.
ShipGlows never rewrites an older project automatically; it offers
an optional Codex migration handoff after a separate confirmation. Build Tools
and NDK versions omitted from generated Gradle files remain host-owned defaults;
only explicit incompatible project declarations create migration differences.
The trusted WinGet `mise.exe` probe accepts its native calendar-version output
(`YYYY.M.P windows-x64 (...)`) as well as the labeled compatibility form.
The installer then makes one grouped proposal for whichever large IDE toolchains
are still missing: current Android Studio for Android development and the Firebase
Device Streaming entry point, plus Visual Studio Community 2022 with Desktop
development with C++ for Flutter Windows builds. Existing valid installations
skip the proposal, partial Visual Studio installations receive only the missing
workload, progress remains visible, and Windows is never restarted automatically.
Refusal or non-interactive execution leaves an actionable pending state. ShipGlows
does not sign in to Firebase, choose a project, accept billing, or reserve a remote
device; those account-owned actions remain inside Android Studio.
Codex permissions remain unchanged unless automation explicitly sets
`SHIPGLOWS_CODEX_PERMISSION_MODE=workspace|full|keep`. In an interactive run,
one grouped proposal installs only missing Codex, Claude, OpenCode, Kilo and Gemini CLIs
at exact resolved versions; non-interactive runs infer no consent and
authentication always remains user-owned.
The runtime menu exposes `s a` / **Authentication** to inspect redacted local
status and launch each installed CLI's official interactive connect, reconnect,
or confirmed logout flow. ShipGlows never reads or stores credentials; Gemini
uses its own interactive CLI, while Convex remains explicitly project-scoped.
The full installer permanently acquires the trusted WinGet `mise` package and
uses an isolated machine toolbox for exact Firebase, Supabase, Convex, Vercel,
Clerk and Auth0 CLI versions. Its machine-owned `mise.toml` enables lockfiles
only for `windows-x64`; every convergence refreshes `mise.lock`, while exact
configuration pins remain the safe fallback if lock resolution fails.
FlutterFire remains an exact Dart Pub installation,
Google Cloud CLI comes from `Google.CloudSDK`, and Playwright keeps its dedicated
managed runtime. These machine CLI installations do not depend on the current
workspace and do not trust project `mise.toml` files, enable global shims, or
start authentication. Project detection controls MCP activation instead. For every
project registered with the ShipGlows DevServer, Windows writes agent-native local
configuration for Codex, Claude, Gemini, OpenCode and Kilo. Those machine-specific
files are excluded through the repository's local Git exclude file rather than
committed. Dart, Playwright, Firebase/FlutterFire, Convex, Clerk, read-only Supabase
and Vercel are activated only when the project manifests require them. Google Cloud
and GitHub MCPs are catalogued but require an explicit project choice; GitHub's
remote MCP offers agents no startable sign-in, and the authenticated `gh` CLI covers
GitHub work. A divergent local config remains byte-for-byte unchanged and is
reported pending unless it still matches ShipGlows' recorded hash or the owner runs
the explicit maintainer surface. Playwright is never
registered until an exact package version and a runnable local Chromium executable
are proven. Android packages are centralized on API/platform/build-tools 36.
Final observation is authoritative after an installer command: an exact runnable
CLI or a natively re-readable MCP configuration is ready even when the provider
returned an ambiguous installation exit code, and exact existing CLIs are skipped
on rerun.
Playwright MCP for Codex uses an
absolute native `npx.cmd`, and installs headless Chromium into the user cache
only after both exact-version resolution and executable discovery succeed.
When configuration succeeds, the capability is available after Codex restarts;
ShipGlows does not add Playwright files or packages to application repositories.
Windows full installs one exact managed `playwright` package, exposes its normal
command and bundled `playwright cli` entrypoint through ShipGlows PATH-priority
wrappers, installs the Chromium revision declared by that runtime, and records
stable, agent-CLI, MCP, browser-revision, and motion readiness separately.
The managed Chromium path is wired before Flutter's install-time doctor runs,
so that diagnostic reflects the final browser configuration instead of a
temporary missing-Chrome state.
ShipGlows agents inspect both the directly visible tool list and the host's
deferred/searchable catalog before reporting the configured MCP unavailable;
a small read-only probe confirms current-session callability.
For each detected agent, Windows full also maintains one bounded instruction
block in its native global file: Codex `.codex\AGENTS.md`, Claude
`.claude\CLAUDE.md`, OpenCode `.config\opencode\AGENTS.md`, Kilo
`.config\kilo\AGENTS.md`, or Gemini `.gemini\GEMINI.md`. Existing instructions outside the block are preserved;
the block points to `%USERPROFILE%\.shipglows\environment.md` and to
`$shipglows context` instead of copying a machine-specific tool inventory.

On a new computer, phone, tablet or VM, use the agent skill `$shipglows init`
(or `/shipglows init` where slash invocations are supported).
An equivalent natural request such as `$shipglows je viens d'arriver sur un nouvel ordi`
selects the same journey. Questions, quoted examples and concrete project tasks
that merely mention a new device keep their own route. It distinguishes
your device from the agent's execution host and selects local development,
remote access, consultation or a test-target journey. Optional choices include
`role=remote` and `lifetime=ephemeral`; a VM is not assumed disposable.
With a verified corpus and filesystem, it persists root/context pointers and
workflow checkpoints, reuses the existing native agent-instruction updater and
environment diagnostics, and uses the host's permitted memory mechanism.
`$shipglows init resume` re-observes sources before continuing unfinished steps.
Optional `context` is read-only; `agents` and `memory` narrow persistence.
The lightweight plugin provides bounded guidance without a runtime; browser-only
consultation needs no local SDK. No new native iOS runtime is implied. Existing
installation, connection, account and restoration workflows retain their gates.
This is an agent workflow, not a new shell command. See
[workstation initialization](skills/references/workstation-initialization.md).

The global environment report records CLI and MCP readiness separately for every
agent, including partial or preserved configurations. Developer Mode remains an
explicit Windows choice: ShipGlows can open the official settings page but never
changes the registry. Developer Mode is distinct from emulator acceleration.
Clerk SDK installation and `clerk init` remain project-owned actions; ShipGlows
never links a Clerk application, pulls environment variables or starts GitHub/Clerk authentication.
It clones or registers repositories directly under `%USERPROFILE%\ShipGlows`,
starts them on localhost ports, and keeps a recoverable registry under
`%LOCALAPPDATA%`. No tunnel is needed for projects running on the Shadow.
The internal Windows runtime is installed under the hidden
`%USERPROFILE%\.shipglows\runtime` directory; user projects remain separated under
`%USERPROFILE%\ShipGlows`.
For automation, pass `-InstallMode local` or `-InstallMode full`; add
`-InstallSurface maintainer` only for the ShipGlows owner workstation. That explicit surface clones or
validates `%USERPROFILE%\ShipGlows\shipglows`, removes the conflicting public
Codex plugin, and links the public Codex skills directly to the complete,
editable multi-branch clone. On this explicit owner-only surface, ShipGlows also
removes the former ShipGlows MCP entries from agent-global configuration and
authoritatively converges the generated project-local files; unrelated global agent
settings remain preserved. Ordinary runtime installs preserve divergent project
files and report unresolved differences as pending. A successful switch also persists
`SHIPGLOWS_ROOT` for the current Windows user and activates it in the installer
process, so new agent sessions resolve the same editable source without relying
on their working directory.
Generic `all`, `full`, `skills`, and legacy `corpus` requests never select the
maintainer channel. Native Windows keeps the public Codex plugin for ordinary
users; the Unix bootstrap retains a separate sparse `skills` surface. A
non-interactive call without a mode preserves the local-tunnel fallback. This
is a local development runtime, not public hosting; Flox, PM2, Caddy, autossh,
and the Linux `urls` menu are intentionally not part of this path.

The Windows DevServer discovers runnable surfaces from native manifests rather
than folder names. A repository or explicitly registered monorepo can expose
separate Astro, Vite, Python/FastAPI, and Flutter surfaces; each surface is
registered with its own stable display name, persistent localhost port, logs,
and `ENVIRONMENT.md`. Discovery scans at most three directories below the
workspace root and three below an explicitly selected project root. The workspace
root is depth zero; hidden, dependency, build, and cache directories are skipped.
Deeper surfaces can be registered directly. Discovery does not claim to recognize
every possible monorepo layout.
Installer migration never replaces an existing valid assigned port with
`pending` merely because the live registry currently records zero; a later
start recovers that durable port before allocating a new one.
One linear scan feeds every dashboard and project picker. Its non-authoritative
project index is cached in memory and atomically on disk. The last structurally
valid index is displayed immediately; after five minutes the interactive menu
refreshes it and reconciles live process state in the background, while
explicit refresh remains synchronous. Project actions still revalidate their
target before mutation; the first dashboard render never waits on process
inspection.
Clone/register/unregister retain the usable index and mark it stale. The live
registry remains authoritative for status, ports, and process metadata. Project
names are explicit workspace-relative launch paths, and navigation selects by
canonical launch identity rather than by a potentially ambiguous label.

Port selection and reservation share one inter-process registry lock, preventing
concurrent starts from assigning the same port to different surfaces. `s doctor`
lists managed processes and the lock holder and stops orphans after confirmation;
`s unlock` releases a stuck lock the same way. Existing
single-surface registry entries are migrated by runnable path while preserving
verified live process metadata. Flutter runs through a small persistent
machine-protocol supervisor with managed logs. Iterative development uses the
registry-selected live target instead of rebuilding the application: Windows
desktop defaults to `flutter run -d windows`; Android honors an explicitly
selected connected device, reuses a ready Android target, or starts the provisioned
`ShipGlows_API_36` emulator and waits for its resolved device id. A managed Desktop
Dev shortcut starts or reuses that supervised session. Standalone Windows builds,
APKs, and AABs remain release or package-sensitive validation checkpoints.

Flutter Web keeps headless Chrome as its default managed target.
The full installer exposes its validated Playwright Chromium through the standard
`CHROME_EXECUTABLE` user environment variable, and the supervisor passes only
that existing ShipGlows-managed executable to Flutter's `chrome` device.
Matching `app.start`/`app.started` events establish readiness, Dart changes under
`lib/` trigger debounced hot reload, Open promotes the session to managed visible
Chrome, and Restart remains a complete controlled restart. Reconciliation also
requires the supervisor state instead of trusting a live wrapper alone. Orphan
listeners, browsers, and Windows Debug runners are stopped only with exact
ShipGlows launch evidence; transient Windows debug-connection failures receive
one retry only after verified extinction.

The native Windows tunnel remains available through `tunnel -Port <port>`.
After a full install, use `s` (or `shipglows-dev`) for the project dashboard.
Use `shipglows rename rio "Session name"` to set the current Rio tab title;
the command does not rename the corresponding Codex conversation.
The main interactive menu includes `n  Navigate to a project`; it opens a child
PowerShell in the selected project directory, and `exit` returns to the initial shell.
The PATH-backed `.cmd` launchers do not depend on the PowerShell profile, so
they also work on managed hosts that block profile scripts. Supported nested
menu paths include `s d`, `s e`, `s m r`, `s m t`, `s m o`, `s m l`, and
`s m n`; run `s h` for the Windows list. Use `s u` (or `s update`) to download,
syntax-check, and run the current official Windows bootstrap instead of
re-running a potentially stale local installer. When their short names are unclaimed,
the installer also provides `c` (Claude), `co` (Codex), `cor` (`codex resume`),
`oc` (OpenCode), `kc` (KiloCode), `re` (open a freshly reloaded PowerShell),
and `ch` (clear PowerShell history and open a clean session). `gpush` always
provides `git push`; when persistent profile execution is allowed, ShipGlows
also replaces PowerShell's built-in `gp -> Get-ItemProperty` alias with one
complete shortcut: `git add -A`, commit, then push. Run `gp "message"` to set
the commit message; bare `gp` generates a dated synchronization message.
npm-family and agent commands receive
managed `.cmd` wrappers so blocked npm-generated `.ps1` shims do not require a
machine-wide execution-policy change.

`shipglows update` is the canonical ShipGlows update command. Use
`shipglows update status` first when you want to inspect the selected channel.
On Windows, both commands run through ShipGlows-managed PowerShell; the legacy
`shipglows update runtime` spelling remains supported and normalizes to the
canonical update action. Prefer this focused `shipglows` command for runtime
self-update instead of keeping an interactive `s.exe` process open while its
binary is being replaced.
`shipglows check` runs the lint and test scripts declared by `package.json` or `pubspec.yaml` in the current directory. It fails on a missing or placeholder lint script, a failing command, or a Bun lockfile, and prints a summary to paste in the pull request.
The Windows DevServer header shows the installed ShipGlows version immediately
and checks for a newer release in the background through a local cache; green
is current, orange is an available patch/source update, and red is a missed
minor or major version. Use `s update` when the header reports an update.
On a linked developer checkout, skills already follow the checkout and only a
new Codex or Claude session is needed after skill edits; the update command
refreshes the managed runtime from that checkout's upstream branch. On Unix,
`s u` remains the separate system-package update menu action.

Native Windows keeps global developer-tool maintenance separate from both
ShipGlows self-update and project dependency maintenance. Use
`shipglows tools status` (or `s tools status`) for a read-only WinGet plus
npm/pnpm version preview, then `shipglows tools update` (or the dedicated
**Update developer tools** menu entry) to review the ShipGlows-owned allowlist
and confirm the update. The updater targets only exact WinGet package IDs and
exact npm-registry versions for Node/npm/pnpm and the global tools already
owned by the full installer; it never runs `winget upgrade --all`, edits a
project manifest or lockfile, updates `node_modules`, accepts an SDK licence,
changes credentials, restarts Windows, or changes the active ShipGlows channel.

The code repository is public, so Git or GitHub credentials are not required
for this bootstrap. Termux and macOS select `local` without `sudo`; a root shell
selects `full` only on Debian or Ubuntu. Git Bash, MSYS and Cygwin are refused:
use `install-shipglows.ps1` on native Windows. Each refusal prints the next
command. The per-environment matrix lives in
[`shipglows_data/technical/bootstrap-matrix.md`](./shipglows_data/technical/bootstrap-matrix.md).
In a non-interactive environment, put the mode on the consuming shell:

```bash
curl -fsSL https://shipglows.com/shipglows-script | SHIPGLOWS_INSTALL_MODE=local sh
curl -fsSL https://shipglows.com/shipglows-script | sudo env SHIPGLOWS_INSTALL_MODE=full sh
```

Manual equivalents:

```bash
cd ~/.shipglows/runtime
./local/install.sh
sudo ./cli/install.sh
```

### Runtime, skills, and Codex distribution

The Unix bootstrap defaults to the lightweight `runtime` surface: it uses Git sparse checkout for the CLI, local installer, TUI, and runtime settings only. It does not download the public skill corpus by default. When `SHIPGLOWS_INSTALL_COMPONENTS=all`, `skills`, or legacy `corpus` requests skills without an explicit surface, the Unix bootstrap automatically selects the canonical sparse `skills` surface. Native Windows does not reinterpret these component values as maintainer authority.

To make the public skill corpus and the OpenCode/KiloCode-compatible repository shims available locally, request it explicitly:

```bash
curl -fsSL https://shipglows.com/shipglows-script | SHIPGLOWS_INSTALL_MODE=local SHIPGLOWS_INSTALL_SURFACE=skills sh
```

For a normal installation, ShipGlows detects Codex and offers to install the
official public plugin. Interactive installs ask before changing Codex plugin
state; non-interactive installs use
`SHIPGLOWS_INSTALL_CODEX_PLUGIN=yes|no|ask` and default to no when no terminal
can confirm. The public plugin does not require the full skill corpus.

For a server installation, the interactive installer also asks separately whether to synchronize the public skill corpus into Claude and the Codex user skill directory. Select that option only for a source-tree development workflow. The public plugin and the live corpus are mutually exclusive for `$shipglows`; an explicit attempt to install both is rejected.

Maintainers explicitly clone the complete repository and select the live
development channel from that clone. This is distinct from the sparse public
skills surface:

```bash
shipglows skills status
shipglows skills link
shipglows skills link --catalog expert
```

`link` verifies the Git checkout, refuses links owned by another clone, asks
before removing an enabled ShipGlows plugin, links exactly one catalogue into
Codex and Claude, configures that clone as `SHIPGLOWS_ROOT` in existing Bash or
Zsh startup files, points managed user-local `shipglows` launchers at the clone,
and verifies the result. `public` is the default and exposes only the stable
`sg-*` owners; `expert` exposes only internal engines. Switching catalogue
removes the previous ShipGlows links while preserving personal and third-party
skills. A combined catalogue is intentionally unsupported. Source edits become visible without a push, plugin
release, or reinstall after Codex or Claude is restarted from a new shell. To
return to the public channel:

```bash
shipglows skills unlink --install-plugin
```

`unlink` removes only symlinks proven to be managed by a ShipGlows
checkout. It preserves the clone, personal skills, regular files, and unrelated
links.

If an older root-run installer owns `~/.agents/skills`, `link` and `unlink`
stop before changing either catalogue. Correct the owner of that exact directory
for the daily user, then rerun the command; the tool never escalates privileges
or broadens ownership on its own.

### Codex plugin alpha

ShipGlows's Codex plugin path is intentionally lightweight. Users should not need to install many separate ShipGlows plugins to start. The main plugin exposes one `shipglows` entrypoint and can route to bundled or optional packs.

The repository now carries a repo-backed marketplace source at [`.agents/plugins/marketplace.json`](./.agents/plugins/marketplace.json) and the public plugin source at [`plugins/shipglows`](./plugins/shipglows). Its behavior is documented in [`shipglows_data/technical/codex-plugin-packaging.md`](./shipglows_data/technical/codex-plugin-packaging.md).

Public install path:

```bash
codex plugin marketplace add commandglows/shipglows --ref main --sparse .agents/plugins --sparse plugins/shipglows
codex plugin add shipglows@shipglows
```

Then restart Codex and start with:

```text
$shipglows help me choose the right workflow
```

In the current development workspace, the same plugin is also maintained locally at `/home/claude/plugins/shipglows/` for packaging and validation work.

When the complete local ShipGlows corpus is needed, the plugin uses an explicit sparse Git checkout instead of packaging the whole repository:

```bash
/home/claude/plugins/shipglows/scripts/bootstrap_shipglows_repo.sh
```

The bootstrap target defaults to `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}`. The legacy `SHIPGLOWS_ROOT` fallback is still accepted. It includes `skills/`, `templates/`, `tools/`, `shipglows_data/`, and `local/`, and excludes public-site assets, terminal UI assets, generated builds, and dependency directories. It must not run silently; cloning or updating source requires explicit operator approval.

### Install Privilege Model

ShipGlows's complete server installer is intentionally root-level. The public
bootstrap itself starts without `sudo` so it can route Termux, macOS and
non-root workstations to the user-local installer. Full mode delegates to `sudo ./cli/install.sh`
because it manages machine-wide dependencies and service configuration:

- system packages and tools such as Node.js, PM2, Flox, Caddy, GitHub CLI, `jq`, `fuser`, and `ss`
- global CLI binaries under `/usr/local`
- PM2 binary installation only; ShipGlows does not configure PM2 boot autostart by default
- Caddy binary installation only; ShipGlows disables the default system service
  and starts a user-mode Caddy proxy only while PM2 apps are online
- `/etc/dokploy/compose`
- ShipGlows user configuration for root and detected regular users
- ShipGlows Terminal TUI dependencies and commands: `tui`, `shipglows-tui`, `sg-tui`, plus legacy aliases `sftui`, `sg-tui`, and `shipglows-tui`

If `./cli/install.sh` is launched without root, it stops before making partial system changes. The log explains that the root-only scope was skipped and tells the operator to rerun with `sudo`.

The privileged installer downloads repository keys and standalone packages into
temporary files before changing system paths. NodeSource is configured without
executing a remote setup script; its signing-key fingerprint is checked first.
The GitHub CLI keyring and the pinned Supabase CLI and Flox artifacts are
SHA256-verified. Caddy's
official stable key and exact apt source are validated before apt verifies the
signed repository. A missing, empty, malformed, or unverifiable input stops the
installer, as does a required `apt` or `dpkg` failure; the component is never
reported as successfully installed after such a failure.

When the install runs interactively, ShipGlows asks once whether to enable the permissive AI defaults. Non-interactive runs can set `SHIPGLOWS_AUTONOMY_MODE=permissive` or `SHIPGLOWS_AUTONOMY_MODE=standard`. Root permissive mode still requires `SHIPGLOWS_AI_ALLOW_ROOT_AUTONOMOUS=1` or an explicit confirmation at the prompt.

The recommended server shape is:

- use `root` or `sudo` for first-time system setup
- use a regular non-root operational account for daily work
- keep user-level config, credentials, project files, Claude/Codex settings, and ShipGlows data scoped to the operational user
- start ShipGlows environments explicitly when needed instead of relying on PM2 resurrection at boot
- let ShipGlows manage the local Caddy proxy with the environment lifecycle
  instead of keeping a global root Caddy service running

`dotfiles` may prepare generic user tooling in `~/.local/bin`, `~/.local/share/pnpm`, and `~/.config`. ShipGlows owns the AI/code workflow layer: skills, Claude/Codex settings, MCP registrations, ShipGlows aliases, optional user-space AI CLIs, and each project's local `shipglows_data`. `pnpm` is the default package manager for ShipGlows-managed projects; `npm` remains only a compatibility fallback when a third-party tool still hard-requires it.

`cli/install.sh` now keeps the machine-level scope automatic but lets the operator choose the user-space agent/runtime layer interactively. The install can enable any combination of:

- `claude`
- `codex`
- `opencode`
- `kilocode`
- ShipGlows runtime config for Claude/Codex (`~/.claude`, `~/.codex`, MCP registration, skills, aliases)
- ShipGlows TUI

The current agent installs use `pnpm add -g` at install time, so ShipGlows pulls the then-current npm package release rather than shipping pinned local binaries. For non-interactive runs, `SHIPGLOWS_INSTALL_COMPONENTS` accepts values such as `claude,ai-runtime`, `claude,kilocode,tui`, `codex`, `ai-agents`, `all`, or `none`.

Before the first install on a machine, restore project-local tracking data from your
existing project repositories or workspace artifacts. Legacy `~/shipglows_data`
(historical control-plane content) should be treated as an archive only and migrated
project by project.

The same install also provisions the optional terminal cockpit in
`~/.shipglows/runtime/tui` / `$SHIPGLOWS_ROOT/tui`. After opening a fresh shell, launch it
with:

```bash
tui
```

The TUI is intentionally read-only in V1. It gives a compact terminal view of
projects, specs, tasks, audits, and diagnostics while keeping skills and
Markdown files as the source of truth. See
[tui/README.md](./tui/README.md) for keys and
[shipglows_data/technical/terminal-tui.md](./shipglows_data/technical/terminal-tui.md)
for the internal architecture contract.

## Repository Shape

The current repository is split by ownership, not only by technology:

- `cli/` is the canonical server/runtime CLI layer, including the thin Google Search Console launcher. The repository root keeps only the stable public bootstrap scripts for Unix and Windows.
- `tui/` is the optional terminal cockpit. It is a visibility layer, not a second workflow engine.
- `skills/` contains the ShipGlows execution system and shared references.
- `shipglows_data/` is the canonical internal governance corpus for technical, editorial, business, and workflow artifacts.
- the public Astro site runtime lives separately in `shipglows_app/site/` (not in this repository).
- `shipglows_data/technical/operator-guides/` holds repo-visible public or operator-facing Markdown references.

If a root document duplicates a `shipglows_data/` artifact, the `shipglows_data/` artifact wins and the root file should be reduced to a compatibility facade or removed after preservation.

## Codex TUI Defaults

`cli/install.sh` configures Codex for selected eligible users (plus root baseline setup) by writing `~/.codex/config.toml` with either the permissive or standard mode selected during install, when the ShipGlows runtime layer is selected:

```toml
tui.status_line = ["model-with-reasoning", "current-dir", "context-remaining", "five-hour-limit", "weekly-limit"]
tui.terminal_title = ["activity", "thread-title", "project-name"]
```

It also sets `[beta] rmcp = true` in `~/.codex/config.toml`.

In permissive mode, the installer writes `approval_policy = "never"` and `default_permissions = ":danger-full-access"`. In standard mode, it writes `approval_policy = "on-request"` and `default_permissions = ":workspace"`.

The install is idempotent, preserves existing user custom settings, and keeps
ShipGlows-managed config wrapped in its own markers so user edits outside those
blocks remain unchanged.

It also registers the default Codex MCP set in `~/.codex/config.toml`:
`context7`, `vercel`, `convex`, `clerk`, `supabase` and `dataforseo` are written
with `enabled = false` so a plain `codex` launch stays lightweight, while
`playwright` stays enabled as the browser-proof lane.

The Unix installer registers no global Claude Code MCP: Claude Code reads MCP
servers only from `~/.claude.json` and a project's root `.mcp.json`, never from
`settings.json`. Re-running the installer removes the inert ShipGlows entries
earlier versions wrote to `~/.claude/settings.json`. The installed CLIs
(`vercel`, `supabase`, `clerk`, `convex`, `gh`) remain the default agent path;
add a stack MCP to a project's `.mcp.json` only on explicit request.

Use the ShipGlows Codex launcher when a session needs MCPs:

```bash
sg codex
```

Or open the interactive menu and choose
`MCP / Codex - Auth and launcher` -> `Launch Codex with selected MCPs`.
ShipGlows asks for the workspace and MCP preset, then launches Codex directly in
the current terminal with session-only overrides such as
`mcp_servers.supabase.enabled=true`. It does not persistently enable MCPs and
does not close existing Codex conversations.

For remote Codex usage, ShipGlows local tooling also supports OAuth login flows for hosted MCP providers through an ephemeral local SSH callback tunnel:

```bash
shipglows-mcp-login vercel
shipglows-mcp-login supabase
shipglows-mcp-login all
shipglows-clerk-login
shipglows-blacksmith-login
shipglows-turso-login
shipglows-turso-ssh contentflow-prod2
```

The reason is specific to remote agent work: Codex or the provider CLI runs on
the server, but the OAuth provider redirects the browser to
`127.0.0.1:<port>/callback` on the local machine. ShipGlows opens a temporary
SSH `-L` tunnel for the fresh callback port so the local browser can reach the
remote login process. This applies to hosted MCP provider logins, Clerk CLI
auth, and Blacksmith CLI auth.

The local menu stores the remote host, SSH user, and SSH auth mode used by
`urls`, `tunnel`, `shipglows-mcp-login`, `shipglows-clerk-login`, and
`shipglows-blacksmith-login`. Legacy `shipglows-*` aliases remain available for
compatibility. You can leave the key path blank to use the normal
SSH config or agent, or switch to password mode for servers that do not use a
key. These SSH tunnel helpers do not store OAuth tokens; Codex, Clerk, Blacksmith, and the
provider own the token exchange. See
[local/README.md](./local/README.md) for the guided setup and troubleshooting
flow.

For Turso Cloud CLI auth on a remote ShipGlows server, use
`shipglows-turso-login` or the local `urls` menu's Turso entry. The remote
ShipGlows `Agents` menu also includes a guided Turso screen with status,
login instructions, ContentFlow checks, and security notes. The local helper
uses Turso's headless login flow by default because Turso does not always match
the localhost callback behavior used by Blacksmith or hosted MCP OAuth. If the
Turso browser page displays a JWT/token, paste it back into the ShipGlows prompt;
ShipGlows sends it to the remote official CLI with `turso config set token` and
then verifies `turso auth whoami`.
`shipglows-turso-ssh` remains the canonical fallback, and the legacy
`shipglows-turso-ssh` alias remains available, copying the
local official Turso CLI config directory to the configured server over
SSH/SCP, verifies `turso auth whoami`, and can run the ContentFlow table/column
checks when a database name is provided. ShipGlows does not read or print Turso
tokens.

The server-side `sg` menu also includes `Blacksmith - CI runners and Testbox
setup`. This is a guided official-first helper for Blacksmith: it checks whether
the `blacksmith` CLI is installed, detects a local credentials file without
reading its contents, shows `T'inquiète, c'est bon, t'es connecté.` when the
local setup is ready, and prints the exact official command to run only when an
interactive install or Testbox init step is still required. It also has an SSH
Access guide for debugging live Blacksmith runners after a failed build. For
auth on a remote server, it routes the operator to the local `urls` menu's
Blacksmith login tunnel instead of suggesting `blacksmith auth login` directly
over SSH. ShipGlows does not install the unofficial Blacksmith MCP by default and
does not patch project workflows automatically from this menu.

Notes:
- `shipglows-seo-audit` is the ShipGlows-owned, read-only technical SEO and AEO audit CLI (`tools/shipglows_seo_audit.py`, launcher `cli/shipglows-seo-audit.sh`, MCP operations `web.seo_audit_page` and `web.seo_audit_site`). It runs with zero paid APIs across `page` and bounded `site` (up to 100 sitemap URLs) modes, enforces SSRF redirect validation (`--allow-local` for local dev targets), inspects 3-tier AI crawler rules and `/llms.txt`, validates two-layer JSON-LD and HTML/HTTP canonicals, and degrades cleanly when optional local Playwright/Chromium is unavailable. See `shipglows_data/technical/seo-aeo-audit-cli.md`.
- `shipglows-gsc` is the ShipGlows-owned, read-only Google Search Console CLI. Its source is `tools/shipglows_gsc.py`; `cli/shipglows-gsc.sh` is the repository launcher. It uses an operator-supplied Google OAuth desktop-client JSON and keeps authorization files in the user's local configuration directory, outside the repository. POSIX mode bits are requested; on Windows verify the effective ACL because `chmod` alone does not secure files. It does not enable a third-party GSC MCP or ChatGPT app, or submit sitemaps. See `shipglows_data/technical/google-search-console-cli.md` for setup, commands, and limits.
- `shipglows-serp` is a separate one-query Google SERP lookup through SerpApi. It uses `SERPAPI_API_KEY` only from the current process environment, returns localized organic result snapshots, and does not collect GSC impressions or persist credentials. See `shipglows_data/technical/serpapi-google-serp-cli.md` for setup, quota, and limitations.
- `shipglows-search` is the default web search: it tries the local SearXNG of `local/scraping/` (free, `SHIPGLOWS_SEARXNG_URL`, `off` disables it; restarted in the background when unreachable, `SHIPGLOWS_SCRAPING_AUTOSTART=off` disables that), then DeepSeek (`DEEPSEEK_API_KEY`, $0.75 per 1,000 requests), then Firecrawl (`FIRECRAWL_API_KEY`), then Parallel (`PARALLEL_API_KEY`), lists the Firecrawl Alexandria data providers matching the queries (`alexandria_tools`, free; `SHIPGLOWS_SEARCH_ALEXANDRIA=off` disables it), and exits 3 when every provider fails so the agent falls back to its native web search. `shipglows-fetch <url>` reads pages, RSS/Atom feeds, and YouTube videos as Markdown with free tiers first: plain HTTP (RSS 2.0, Atom 1.0, and RDF feeds are parsed natively with stdlib; a YouTube video yields embedded player metadata plus zero-cookie `yt-dlp` subtitles and optional Groq/OpenAI Whisper audio transcription fallback via `--transcribe` / `--lang`), then the agent-browser Chrome or Kernel cloud browser (no Docker, skipped when the CLI is missing or `kernel` lacks `KERNEL_API_KEY`; `SHIPGLOWS_FETCH_BROWSER=off` disables it), then the local Crawl4AI browser only for JavaScript pages, HTTP errors or non-HTML/non-feed answers, and only then paid fallbacks when free tiers fail: a Firecrawl Alexandria record for routed URLs (27 shapes: package registries, papers, clinical trials, EUR-Lex and US law, company registries, CVEs, Reddit/X/LinkedIn posts...; compact JSON, usually 1–5 credits capped by `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS`, `SHIPGLOWS_FETCH_ALEXANDRIA=off` disables it, `--provider alexandria` forces it directly; other pages get the site's Alexandria tools as `alexandria_tools`), then DeepSeek, Firecrawl and Parallel (`--no-paid` or `SHIPGLOWS_FETCH_PAID=off` skips Alexandria, Kernel cloud browser, DeepSeek, Firecrawl and Parallel and stops at the free tiers). `shipglows-scraping up|status|down` manages the local stack; `shipglows-alexandria routes|find|run|papers|paper|gov` lists the routes, discovers Alexandria tools for free, queries the free Firecrawl research-paper and US-government indexes first, and runs a paid tool within the credit cap only when free sources do not suffice. See `skills/references/web-research-fallback.md` and `local/scraping/README.md`.
- Parallel has no command of its own: it is the last provider of `shipglows-search` and `shipglows-fetch` (`tools/shipglows_parallel.py`, `PARALLEL_API_KEY` from the process environment). The former `shipglows-parallel` command was retired on 2026-12-13 because calling one provider directly skipped the fallback. See `shipglows_data/technical/parallel-web-search-cli.md`.
- `dataforseo` is configured but disabled by default in Codex unless
  `SHIPGLOWS_ENABLE_DATAFORSEO_MCP=1` and credentials are available.
- `playwright` MCP points to the local Playwright Chromium/Headless Shell
  executable when available, especially on Linux ARM64 where Google Chrome
  stable is not a valid fallback.

ShipGlows also installs the terminal tooling commonly needed to operate those integrations:
- `node` / Node.js 24 LTS from NodeSource when needed
- `pm2`
- `vercel`
- `convex`
- `clerk`
- `agent-browser` (best-effort managed install on Linux without downloading local Chromium, ready for Kernel cloud mode)
- `supabase` via a pinned and SHA256-verified standalone CLI archive, because Supabase does not support a supported global package-manager install path
- `gh` (GitHub CLI)
- `flox`
- `caddy`
- Playwright Chromium runtime libraries for the default browser MCP
- `python3` and `PyYAML` from the system `python3-yaml` package
- core tools: `git`, `curl`, `jq`, `fuser`, `ss` (`iproute2`)

Run the complete Python contract suite portably on Windows, macOS, or Linux
without installing test packages globally:

```bash
uv run --no-project --python 3.14 --with-requirements tools/test-requirements.txt python -m unittest discover -s tools -p 'test_*.py' -q
```

For Dart/Flutter projects, ShipGlows provisions runtime packages inside each
project Flox environment (not as a required global SDK). Defaults are
`SHIPGLOWS_FLOX_DART_PACKAGES=dart` and
`SHIPGLOWS_FLOX_FLUTTER_PACKAGES=flutter@3.41.5-sdk-links`, with strict token
validation on overrides. The `Tools & Web > Install SDK` menu stays available as
an optional global convenience.

Flutter Web can also be launched from `sg` through `Flutter Web - tmux hot
reload`. This starts `flutter run -d web-server` in a server-side `tmux`
session, records the port in `SHIPGLOWS_FLUTTER_WEB_SESSIONS_FILE`, and lets
ShipGlows send Flutter's `r` or `R` controls for hot reload or hot restart. This
is a web preview path for browser testing through SSH tunnels, not native
Android/iOS rendering.

Per-user configuration includes:
- optional `~/.claude/skills/*`, `~/.agents/skills/*`, and `~/.gemini/config/skills/*` links for the default public ShipGlows skills when the public skill corpus is explicitly selected; the expert engine catalogue is opt-in
- aliases in `~/.bashrc` for `000-shipglows`, `sg`, mode-selected `c`/`co`, safe escape hatches `cask`/`coask`, shell reload (`re`/`reload`), and tmux pane cleanup (`ch` = `clear; tmux clear-history`)
- `shipglows_data/workflow/TASKS.md`, `shipglows_data/workflow/AUDIT_LOG.md`

The native developer commands cover the explicit ShipGlows maintainer workflow:

```bash
shipglows skills status
shipglows skills link
shipglows skills unlink
```

The lower-level skill runtime helper remains available for targeted diagnostics or expert catalogue repair without rerunning the full installer:

```bash
tools/shipglows_sync_skills.sh --check --all
tools/shipglows_sync_skills.sh --repair --skill sg-example
tools/shipglows_sync_skills.sh --repair --all --runtime codex --catalog expert
```

The helper links current-user `~/.claude/skills/<name>`, [Codex's official user scope](https://developers.openai.com/codex/skills/) at `~/.agents/skills/<name>`, and Antigravity/T3 Gemini skills at `~/.gemini/config/skills/<name>` to the real skill folders under `$SHIPGLOWS_ROOT/skills/<name>`. Gemini CLI also discovers the Codex user path. It is for an explicitly installed source corpus, not the default Codex plugin route. `--codex-entrypoint linked` keeps the live developer `$shipglows` and fails when the plugin is simultaneously enabled; `--codex-entrypoint plugin` removes only the managed Codex router link and leaves the plugin as owner. `--catalog public` and `--catalog expert` are mutually exclusive; every complete repair removes the other ShipGlows catalogue automatically while preserving unrelated skills. The helper reports missing, stale, or excluded links, blocks non-link collisions by default, and notes that an already-running Claude, Codex, Gemini, or Antigravity session may need a reload before repaired skills appear in the runtime list.

On Windows, `-Mode repair -All -Catalog public|expert` automatically removes only
the ShipGlows junctions excluded by the selected catalogue. The helper never
removes source skills or unrelated/non-link entries. It also accepts
`-CodexEntrypoint linked|plugin` and refuses an enabled plugin together with a
linked developer router.

On native Windows, use the PowerShell helper. It creates directory junctions, which do not require Windows symbolic-link privileges (`public` and `expert` are mutually exclusive):

```powershell
.\tools\shipglows_sync_skills.ps1 -Mode repair -All -Runtime codex -Catalog public
.\tools\shipglows_sync_skills.ps1 -Mode check -All -Runtime codex -Catalog public
```

The native Windows public installer keeps the runtime-only path by default.
ShipGlows maintainers select option 3 interactively or pass
`-InstallMode full -InstallSurface maintainer`; other Codex users keep the plugin
route.

If your Codex version does not expose one of these items (for example `thread`), adjust interactively in Codex:

```text
/statusline
/title
```

Unlike Claude Code, Codex does not expose a custom shell-command status line renderer.

## Usage

```bash
sg
shipglows
sg t   # open Tools
sg codex   # open the Codex MCP launcher
```

Passing a visible root menu key as the only argument runs that menu action once.
Group keys open their submenu. Action-level confirmations still apply,
including before package upgrades. Inside menus, `x`, `Esc`, and `Backspace`
go back when a Back option exists.

Typical CLI actions:
- dashboard and PM2 status
- deploy, restart, stop, remove environments
- Flutter Web tmux sessions with hot reload/hot restart
- launch Codex with selected MCPs for this session only
- inspect local MCP process groups and stop a selected group after confirmation
- publish apps with public HTTPS URLs
- guided Blacksmith runner/Testbox setup for project CI
- health checks and crash loop detection

## Skill Workflow

Recommended non-technical entrypoint in a skill-aware agent session:

```text
000-shipglows <instruction>
```

Use `shipglows <instruction>` when you want ShipGlows to choose the métier.
The public surface has fourteen métier skills, grouped into six domains, plus
this router. Numeric skills remain internal engines rather than a vocabulary the
operator must memorize.

For a single URL, these short intents are also supported: `veille <URL>`
analyses the source, while `concurrent <URL>` and `inspiration <URL>` add a
checked, non-duplicate entry to the project's internal reference register.
`veille concurrent <URL>` and `veille inspiration <URL>` stay in analysis mode;
add `prix`, `comparatif`, `positionnement`, `recommandation`, or `roadmap` when
you need a deeper study.

For deliberate expert control in Codex, the router also accepts short modes:
`shipglows core`, `shipglows explore`, `shipglows spec`, `shipglows build`,
`shipglows fix`, `shipglows verify`, `shipglows test`, `shipglows status`,
`shipglows resume`, `shipglows ship`, `shipglows deploy`, `shipglows browser`,
and `shipglows prod`. These are Codex skill-routing modes only; they are not
arguments accepted by the shell `shipglows`/`sg` menu. Each shortcut resolves
through a canonical public métier mode before its numeric engine; it does not
form a second workflow taxonomy. `verify` preserves an explicit specialist
owner, while `core` is the sole hard ShipGlows-system context switch. The
complete mapping is in [the expert mode reference](./skills/references/expert-mode-aliases.md).

Execution posture composes with those routes and every public métier command:

```text
sg-development feature checkout #local
sg-bug fix payment callback #nolocal
sg-engineering verify checkout #ci
sg-development fix login #notest
shipglows auto seo
shipglows blitz #ci until=18:00
```

Granular tags `#build`/`#nobuild`, `#test`/`#notest`, `#server`/`#noserver`,
`#commit`/`#nocommit`, and `#noci` control one workload each; without a tag the
saved default execution profile applies (`shipglows profile`). `shipglows auto`
keeps improving the whole business autonomously with local proof and milestone
commits, never pushing. `#ci` implies `#nolocal` and only identifies deferred proof; it does not
authorize push or workflow dispatch. `shipglows blitz` always implies
`#nolocal` and rejects `#local`. The older `shipglows nolocal <objective>` form
remains accepted as a compatibility alias. These are agent-invocation tags,
not native shell arguments; an unquoted `#` starts a comment in Bash.

ShipGlows resolves work in this order:

```text
project -> business/brand/product -> outcome -> surface -> work item
```

This matters in multi-product projects: it does not assume the repository has
only one product or that a request concerns every surface.

The router inspects available evidence first. It asks one numbered question
only when a missing business, scope, safety, or external-effect decision would
materially change the work. Once the intent is clear enough for a fresh agent
to execute safely, the chosen métier owns the outcome from A to Z: planning or
specification, implementation, appropriate proof, documentation reflection,
and closure. It does not hand the operator a list of internal commands.

You can also activate a named operator profile through the same router. Example:

```text
%Victoire #SEO Faut-il faire le playbook, la checklist, ou l'audit SEO d'abord ?
```

Compatibility form:

```text
000-shipglows profile=victoire Faut-il faire le playbook, la checklist, ou l'audit SEO d'abord ?
```

Here, `Victoire` is not a separate skill. She is a named growth-operations profile that biases the answer toward prioritization, leverage, and explicit `not now`.

Other named profiles can coexist when they carry a distinct decision posture, for example `Prudence` for risk/coherence challenge, `Ariane` for structuring a fuzzy initiative into an executable plan, `Adhesion` for simulated end-user reaction, trust, and friction review, and `Tariq` for acquisition-channel arbitration and traffic measurement discipline.

`SEO Specialist` is another example profile when the question is about search intent, discoverability, and page/surface coherence.

Canonical syntax split:

- `%<Profile>` for named operator profiles
- `#<Tag>` for focus or execution-posture tags; execution uses exactly `#local`, `#nolocal`, or `#ci`

## Public Skill Domains

| Domain | Public métiers |
| --- | --- |
| Créer | `sg-development`, `sg-design`, `sg-experience` |
| Qualité | `sg-bug`, `sg-engineering`, `sg-maintenance` |
| Publier | `sg-release` |
| Développer l’audience | `sg-content`, `sg-marketing`, `sg-seo` |
| Gouverner | `sg-docs` |
| Organiser | `sg-planning`, `sg-private`, `sg-help` |

Design animation remains available through `sg-design animation <audit|design|implement|tune> [scope]`; GSAP is optional and selected only when project fit and proof gates support it. Theme-faithful bilingual marketing, social-kit, store, and video assets live under `shipglows_data/marketing/assets/` via `sg-design assets <social-kit|campaign|stores|video|audit|list> [scope]`.

`sg-content` owns audience-facing documentation and content. `sg-docs` owns
internal architecture, governance, agent context, and metadata. `sg-engineering`
contains technical architecture and quality plus the internal sync, access, and
platform-parity engines. `sg-private memory` remembers or retrieves explicit
machine-local paths, URLs, aliases, and Vivaldi bookmarks while its code stays
public and all operator values remain outside Git.

Use `sg-help` for orientation or `sg-help expert` for the exact internal engine
catalog. In Codex or Claude-style runtimes, invoke the visible public name; in
OpenCode or KiloCode, use natural language or the picker. Runtime-internal calls
are never operator instructions.

Decision quality remains correctness, safety, maintainability, and proof before
speed or convenience. A ready spec must be executable by a fresh agent without
chat history; "prompt and correct" is only a bounded-drift fallback.

## Internal Engine Notes

The following numeric paths are retained for expert operation and are selected
by the public owner when needed. They are not a required public taxonomy.

Direct build entrypoint for non-trivial feature/code/docs work:

```text
001-sg-build -> existing chantier check -> 100-sg-spec/101-sg-ready loop -> 102-sg-start -> 103-sg-verify -> 104-sg-end -> 005-sg-ship
```

`001-sg-build` has a **Blueprint Gate** between `existing chantier check` and the `spec/readiness loop`: it matches the user request against available app blueprints in `skills/app-blueprints/` to pre-fill architecture, stack, models, and routes before spec writing. Blueprints are global spec skeletons for recurring app archetypes (Flutter CRUD, etc.). When a blueprint is loaded, it flows through `100-sg-spec` (pre-filled sections) and `306-sg-scaffold` (conventions). When no blueprint matches, the normal spec-first workflow runs unchanged.

`001-sg-build` follows the shared master delegation doctrine in `skills/references/master-delegation-semantics.md`: invoking a master skill authorizes bounded delegated sequential execution for the current chantier, and `001-sg-build agents <story>` makes that a strict validation gate for file work, validation, closure preparation, and ship preparation. `spark`, `codex`, `sous-agent`/`subagent`/`agents`, and `mini` request model-specific subagent delegation; they never mean parallel execution. If a strict subagent request is made but no bounded subagent runs, `001-sg-build` must stop or report degraded execution with the reason. Short natural-language confirmations continue the bounded sequential path after diagnosis by intent rather than exact keyword. Parallel agent execution is not an argument mode; it requires ready non-overlapping `Execution Batches` in the spec. `001-sg-build` keeps user interaction focused on decisions and progress; material questions are framed as business decision briefs with the root problem, business stakes, options, and a recommended best-practice answer. It skips the question only when the best default is safe, reversible, compatible with the current project context, aligned with best practices, and verifiable. After user-facing feature work, `001-sg-build` also evaluates whether a `/008-sg-customer` pass should be handled or suggested so beginner adoption, setup, and first-success guidance are not forgotten after the code works.

Recommended release entrypoint after implementation:

```text
004-sg-deploy -> 105-sg-check -> 005-sg-ship -> 405-sg-prod -> 108-sg-browser/109-sg-auth-debug/107-sg-test -> 103-sg-verify -> 304-sg-changelog
```

`004-sg-deploy` is for release confidence, not just pushing code. It keeps technical checks, bounded shipping, deployment truth, post-deploy evidence, final verification, and optional release notes in one visible flow.

For hosting advice, ShipGlows keeps the canonical rule in `skills/references/deploy-target-matrix.md`. Websites and Vercel-compatible web applications default to `Vercel`. Only projects that genuinely require a dedicated server runtime enter the server matrix: `Railway` by default, `Render` for preview-heavy server workflows, `Fly.io` for deeper infra/topology control. When a surface must stay sovereign (European jurisdiction, no Cloud Act), a sovereignty overlay applies: `Clever Cloud` for web and servers, `Scaleway` for workers, `Codesphere` for self-hosted or on-premise cases. A split architecture is evaluated per surface: Vercel for the compatible web frontend, and the matrix only for the dedicated backend. This is advice only; final choices remain project-contextual.

Recommended maintenance entrypoint for existing projects:

```text
002-sg-maintain -> triage -> 100-sg-spec/101-sg-ready when needed -> delegated maintenance lanes -> 103-sg-verify -> 004-sg-deploy/005-sg-ship
```

`002-sg-maintain` is the master maintenance lifecycle. It reviews bug risk, dependency posture, docs/governance drift, check coverage, audit freshness, migration candidates, and security posture, then carries needed work through spec/readiness, bounded delegated execution, verification, and ship/deploy routing. Use `/002-sg-maintain quick` for the old read-only triage behavior.

For ShipGlows DX system maintenance, use the dedicated internal entrypoint:

```text
900-shipglows-core build <target> -> skill | DX runtime | system coherence playbook -> 100-sg-spec when non-trivial -> focused proof -> docs/help alignment -> 103-sg-verify -> 005-sg-ship
```

`900-shipglows-core build` owns maintenance of the `shipglows` DX system across skills/doctrine, CLI/DevServer/TUI runtime, local helpers, installers, packaging, and cross-surface coherence. It selects one direct playbook and the mapped proof for the target. `shipglows_app` site/SaaS work stays outside Core and follows the product repository's normal lifecycle.

For content management, use the dedicated lifecycle entrypoint:

```text
007-sg-content -> CONTENT_MAP + editorial corpus -> owner content skills -> audits/docs -> validation -> 103-sg-verify -> 005-sg-ship
```

`sg-content capture` exports a complete raw tmux conversation. `sg-content tmux`, `shipglows capture`, and `shipglows tmux` are aliases for the same mode; legacy `007-sg-content capture-full-conversation` remains accepted. `007-sg-content clean-transcript <path>` cleans an existing transcript. These are separate from `007-sg-content repurpose <source> verbatim`, which preserves the requested source exactly without cleaning or analysis. The underlying capture and cleanup implementations remain internal. The `repurpose` mode creates the reusable source-faithful pack, its versioned storage under `shipglows_data/workflow/repurpose-packs/`, and repurposing handoffs. The same lifecycle routes long-form drafting to `200-sg-redact`, existing-content upgrades to `201-sg-enrich`, marketing review or studies to `009-sg-marketing copy|copywriting|gtm|market`, search review to `406-sg-seo`, and docs/editorial governance to `300-sg-docs`. It uses the declared Astro blog surface (`site/src/content/articles/`, `/blog`, `/fr/blog`) for indexed articles and still blocks undeclared parallel article systems with `surface missing: blog`.

When a workflow or spec asks whether content is good enough for a specific project, content owner skills use the shared `skills/references/content-quality-rubric.md` contract. The rubric loads project rules from `shipglows_data/business/*` and `shipglows_data/editorial/*`, then returns a global score, criterion scores, evidence, recommendations, confidence, and one of `ready`, `needs revision`, `blocked`, or `publishable with caveats`. Blocking claims, missing project context, stale score signatures, and undeclared surfaces override the numeric score.

For end-user experience, feature activation, and onboarding, use the dedicated end-user entrypoint:

```text
008-sg-customer -> first-success path -> setup order -> states/recovery -> docs impact -> proof or 001-sg-build
```

`008-sg-customer` helps turn shipped features into usable customer journeys. Use it after or alongside feature work when users need UX/UI clarity, trust, friction reduction, setup guidance, permission or integration sequencing, skipped/blocked/recoverable states, and a proof path that shows they can reach value.

For local-first data promotion and cloud sync trust, use the dedicated sync entrypoint:

```text
600-sg-local-cloud-sync -> data inventory -> account association -> promotion/hydration -> merge/conflict/tombstones -> sync UX/security -> proof or 001-sg-build
```

`600-sg-local-cloud-sync` helps prevent data loss when local app usage becomes account-backed cloud usage. Use it before promising backup, reinstall recovery, multi-device sync, or account creation preserving local data.

For product access, paid plans, premium gates, provider events, activation codes, refunds, revokes, support access flows, and entitlement-backed backend authorization, use the dedicated entitlement entrypoint:

```text
601-sg-product-entitlements -> identity/provider/access separation -> ledger ownership -> backend gates/support -> sync/auth handoff or 001-sg-build
```

`601-sg-product-entitlements` keeps identity, provider events, durable entitlements, product-local mirrors, and data sync responsibilities separate. Use it before adding product gates or entitlement-backed data access, especially in suite products where duplicate local ledgers and stale mirrors can create security or support risk.

If the bug is local and clear, `106-sg-fix` fixes it directly, then verifies.
That fast path should still attach the bug to durable project memory with a `shipglows_data/workflow/bugs/BUG-ID.md` bug file, unless the issue is an explicitly justified minor exception such as a copy-only or purely cosmetic fix. `shipglows_data/workflow/BUGS.md`, when present, is only a compact optional/generated triage view.
If the bug is ambiguous or non-trivial, `106-sg-fix` routes to `100-sg-spec -> 101-sg-ready -> 102-sg-start`.

ShipGlows keeps bug records split on purpose:

- `shipglows_data/workflow/TEST_LOG.md` stays compact and records what was tested and how it went.
- `shipglows_data/workflow/test-checklists/<scope>.md` stores operator-fillable manual scenarios when proof cannot be fully automated.
- `shipglows_data/workflow/bugs/BUG-ID.md` holds the detailed source of truth for one bug work item.
- `shipglows_data/workflow/BUGS.md`, when present, stays compact as an optional/generated triage index that points to bug files.
- `test-evidence/BUG-ID/` holds redacted evidence when screenshots, logs, or traces are too large or sensitive to inline.

Technical documentation layer:

```text
shipglows_data/technical/code-docs-map.md -> primary subsystem doc -> Documentation Update Plan
```

Use this layer for code-changing work. It keeps technical details close to the code without bloating `AGENT.md`, `shipglows_data/technical/context.md`, or public docs. `shipglows_data/technical/` is internal-only in v1.

Governance corpus lifecycle:

```text
305-sg-init -> 300-sg-docs -> 001-sg-build
```

`305-sg-init` bootstraps `shipglows_data/technical/`, `shipglows_data/technical/code-docs-map.md`, `shipglows_data/editorial/content-map.md`, and applicable `shipglows_data/editorial/` files, or reports why a layer is skipped or blocked. `300-sg-docs` owns first-run bootstrap, adoption, update, and audit through `/300-sg-docs technical`, `/300-sg-docs editorial`, and `/300-sg-docs update`. `001-sg-build` consumes those project-local corpora as gates before implementation, closure, and ship; missing governance routes back to `300-sg-docs` instead of requiring the operator to rerun ShipGlows's shipped governance specs per project.

For expert manual control, the default non-trivial workflow is:

```text
700-sg-explore -> exploration_report -> 100-sg-spec -> 101-sg-ready -> 102-sg-start -> 103-sg-verify -> 104-sg-end
```

For spec-first work, the spec is also the chantier registry. It keeps a
`Skill Run History` and a `Current Chantier Flow`, so you can open the spec and
see which lifecycle skills have run, which model was used, what result they
recorded, and what the next ShipGlows command is. `shipglows_data/workflow/TASKS.md`
and `shipglows_data/workflow/AUDIT_LOG.md` stay
operational trackers; they do not become the per-chantier history. `PROJECTS.md`
is not an active doctrine location in this phase (legacy/migration-only context).

Fast path for a small, explicit fix:

```text
102-sg-start -> 103-sg-verify -> 104-sg-end
```

Bug fast path (recommended mental model):

```text
106-sg-fix -> 103-sg-verify -> 104-sg-end
```

The key rule is simple:
- reduce ambiguity before coding
- verify against the contract before closing

## Context Layer

ShipGlows now uses a dedicated context layer for fast agent onboarding.

- `AGENT.md` is the routing file: it tells an agent where to look first.
- `shipglows_data/technical/context.md` is the operational map: entry points, core flows, hotspots, invariants, and where to edit what.
- `shipglows_data/technical/context-function-tree.md` is a specialized companion for large procedural files such as `lib.sh`.
- `shipglows_data/editorial/content-map.md` is the editorial map: content surfaces, page roles, semantic clusters, pillar pages, and cross-surface update rules.
- `shipglows_data/editorial/` is the editorial coherence layer: public content surfaces, claims, page intent, update gates, and Astro content schema policy.

This split is intentional. `CLAUDE.md` should hold constraints and critical rules, not the full project map. The context files exist to reduce repetitive discovery work at the start of a fresh thread without pretending to replace the code.

For material work, ShipGlows can also refresh a local incremental code graph and prepare a bounded task capsule whose selections carry explicit reasons. The graph and capsule are derived, replaceable aids: Git, code, specifications and governed registers remain authoritative, while unsupported relationships, fallbacks and truncation stay visible. The public explanation is available in [AI agents do not need more context. They need the right context](https://shipglows.com/blog/ai-agents-do-not-need-more-context-they-need-the-right-context).

ShipGlows also separates decision contracts by role:

- `shipglows_data/business/business.md` for who the product is for and why it matters
- `shipglows_data/business/product.md` for what the product should do and not do
- `shipglows_data/branding/branding.md` for how the product should sound
- `shipglows_data/business/gtm.md` for how the product should be presented and distributed
- `shipglows_data/business/project-competitors-and-inspirations.md` for competitors, alternatives, inspirations, anti-patterns, and differentiation notes by project
- `shipglows_data/business/affiliate-programs.md` for affiliate, referral, partner, sponsorship, disclosure, and non-secret credential pointers by project
- `shipglows_data/editorial/content-map.md` for where content lives and how ideas should move between blog, docs, landing pages, FAQ, and semantic clusters
- `shipglows_data/editorial/` for content governance: public content impact, public claims, page intent, and runtime content schema boundaries
- `shipglows_data/technical/architecture.md` for how the system is organized
- `shipglows_data/technical/guidelines.md` for how contributors should work inside it

Legacy root files such as `BUSINESS.md`, `PRODUCT.md`, `BRANDING.md`, `GTM.md`, `ARCHITECTURE.md`, `CONTENT_MAP.md`, `CONTEXT.md`, `CONTEXT-FUNCTION-TREE.md`, `GUIDELINES.md`, `TASKS.md`, and `AUDIT_LOG.md` are migration sources only. They are not compliant final locations once a project adopts ShipGlows.

## Documentation Frame

The current documentation structure is already solid on four axes:

- technical: `CLAUDE.md`, `shipglows_data/technical/context.md`, `shipglows_data/technical/context-function-tree.md`, `shipglows_data/editorial/content-map.md`, `shipglows_data/technical/guidelines.md`, and `shipglows_data/workflow/specs/`
- workflow: `100-sg-spec`, `101-sg-ready`, `102-sg-start`, `103-sg-verify`, `300-sg-docs`, and versioned metadata
- product/business: `shipglows_data/business/business.md`, `shipglows_data/branding/branding.md`, versioned docs, and `depends_on` relationships
- editorial coherence: `shipglows_data/editorial/content-map.md`, `shipglows_data/editorial/`, public content, claims, page intent, and Astro content schema boundaries

The recent step forward is structural clarity:

- a dedicated context layer with `shipglows_data/technical/context.md` and specialized context companions
- a stronger metadata and lint doctrine with artifact versioning plus `tools/shipglows_metadata_lint.py`
- a public-content governance layer that keeps README, docs overview, FAQ, public skill pages, pricing copy, and claims aligned with product truth
- a cleaner separation between active docs, trackers, and runtime content

This means the framework is no longer just documented. It is organized so a fresh agent can enter, locate the right contract, and distinguish decision artifacts from operational tracking or app-rendered content.

## ShipGlows as a Professional Work Framework

ShipGlows is not just a collection of prompts or isolated skills. It is a work framework built around explicit decision contracts.

The core idea is that serious product work depends on more than code. A feature is shaped by user stories, business positioning, brand promises, security assumptions, documentation, pricing, onboarding, support, and operational constraints. ShipGlows treats these as first-class project artifacts rather than informal chat context.

### Decision contracts

ShipGlows artifacts are contracts that later skills can verify against:

- A spec is an implementation contract and chantier registry: it defines scope, invariants, linked systems, risks, acceptance criteria, documentation impact, and the skill-run history for that workstream.
- A business document is a product-decision contract: it defines the audience, value proposition, market, promise, pricing assumptions, and proof level.
- A brand document is a communication contract: it defines tone, trust posture, vocabulary, visual consistency, and claims that must not drift.
- An audit report is an evidence contract: it records what was checked, what remains uncertain, and what should happen next.
- A review or verification report is a closure contract: it distinguishes implemented, verified, assumed, partial, and unsafe-to-close work.

This is what makes ShipGlows different from ad hoc AI assistance: every stage produces or consumes structured artifacts that can be reviewed, updated, and challenged.

### Metadata and traceability

ShipGlows internal artifacts use YAML frontmatter metadata. The goal is not bureaucracy; the goal is traceability.

Common metadata fields include:

```yaml
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "0.1.0"
project: "[project name]"
created: "2026-04-25"
created_at: "2026-04-25 10:30:00 UTC"
updated: "2026-04-25"
updated_at: "2026-04-25 10:30:00 UTC"
status: draft
source_skill: 100-sg-spec
source_model: "GPT-5 Codex"
scope: feature
owner: "[user/team]"
user_story: "En tant que..., je veux..., afin de..."
confidence: medium
risk_level: medium
security_impact: unknown
docs_impact: yes
linked_systems: []
depends_on:
  - artifact: shipglows_data/business/business.md
    artifact_version: "1.0.0"
    required_status: reviewed
evidence: []
next_step: "/101-sg-ready [title]"
```

Specs also include a markdown `Skill Run History` table and a `Current Chantier Flow`.
Lifecycle skills (`100-sg-spec`, `101-sg-ready`, `102-sg-start`, `103-sg-verify`, `104-sg-end`,
`005-sg-ship`) write to that history when a unique spec-first chantier is in scope.
Cross-cutting skills write only when the run is attached to one clear chantier;
helper skills such as `302-sg-help`, `704-sg-model`, `308-sg-status`, and `303-sg-resume` do not
write spec history.

ShipGlows provides skill-aligned artifact templates in `templates/` and a dependency-free linter:

- `business_context.md`
- `brand_context.md`
- `product_context.md`
- `competitive_intelligence.md`
- `affiliate_program_registry.md`
- `architecture_context.md`
- `gtm_context.md`
- `content_map.md`
- `technical_guidelines.md`

```bash
SHIPGLOWS_ROOT="${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}"
"$SHIPGLOWS_ROOT/tools/shipglows_metadata_lint.py"
```

This layer is wired into the documentation workflow, agent routing, project context, migration guidance, and lint validation. It is not passive reference material; it is part of how ShipGlows frames, executes, verifies, and documents work.

ShipGlows-owned files are resolved from `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}` even when a skill is running inside another repository. Project artifacts and source files are the only paths resolved from the current project root.

For legacy projects, use the migration playbook in [`shipglows_data/technical/metadata-migration-guide.md`](./shipglows_data/technical/metadata-migration-guide.md) before normalizing old docs.

By default it checks canonical `shipglows_data/` artifact families, `AGENT.md`, and legacy-root guards. Legacy root artifacts and workflow surfaces such as `BUSINESS.md`, `TASKS.md`, `BUGS.md`, `TEST_LOG.md`, `docs/`, or `bugs/` fail layout compliance and must be moved to their canonical `shipglows_data/` location. Pass explicit files or folders to validate a narrower scope.

For internal ShipGlows files, this schema is mandatory for the active official artifact set. That set now includes `AGENT.md`, `shipglows_data/technical/context.md`, `shipglows_data/technical/context-function-tree.md`, `shipglows_data/editorial/content-map.md`, and the decision contracts under `shipglows_data/business/`, `shipglows_data/technical/architecture.md`, `shipglows_data/technical/guidelines.md`, and `shipglows_data/business/gtm.md`, including the project competitors/inspirations and affiliate program registries when present. `CLAUDE.md` is supported as an optional active artifact when a project explicitly adopts it as the canonical repository guidance for Claude or multi-agent contributors. In that case, add ShipGlows frontmatter and include it explicitly in metadata checks. For legacy project adoption, the default migration scope is intentionally narrower: active context docs when they exist, active decision contracts when they exist, and `shipglows_data/workflow/specs/*.md`. Historical ad hoc docs can stay out of scope until they are promoted into the active ShipGlows workflow.

Operational tracking files are intentionally excluded from the mandatory artifact schema: `shipglows_data/workflow/TASKS.md` and `shipglows_data/workflow/AUDIT_LOG.md` are trackers, not decision contracts. Keep them fast to edit. If a task entry contains a durable decision, spec, or business rule, extract that durable content into a dedicated artifact with metadata instead of adding frontmatter to the tracker itself.

Location rule:
- Project roots should keep only `README.md`, `AGENT.md`, `AGENTS.md` as a symlink to `AGENT.md`, optional `CLAUDE.md`, the visible ShipGlows-managed `ENVIRONMENT.md`, and project/tool-native docs that are not ShipGlows governance artifacts.
- Canonical ShipGlows artifacts are stored under project-local `shipglows_data/` in `technical/`, `business/`, `editorial/`, `workflow/`, `memory/`, `marketing/`, and `archives/`.
- Legacy references to `${SHIPGLOWS_DATA_DIR:-$HOME/shipglows_data}` should be treated as
  historical/read-only when encountered; it is no longer the active cross-project
  project-truth control plane.
- For adopted project repos, keep the same canonical shape by policy; root `BUSINESS.md`, `PRODUCT.md`, `BRANDING.md`, `GTM.md`, `ARCHITECTURE.md`, `CONTENT_MAP.md`, `CONTEXT.md`, `CONTEXT-FUNCTION-TREE.md`, `GUIDELINES.md`, `TASKS.md`, and `AUDIT_LOG.md` are migration sources, not compliant final locations.

Application runtime content keeps the schema required by the application. Blog posts, Astro content collections, MDX pages, and app-rendered docs must keep their framework-compatible frontmatter. ShipGlows can enrich compatible fields, but it must not break the app parser.

### Business documentation is technical documentation

ShipGlows treats `shipglows_data/business/business.md`, `shipglows_data/branding/branding.md`, `shipglows_data/technical/guidelines.md`, `shipglows_data/editorial/content-map.md`, personas, pricing notes, positioning, and GTM documents as technical artifacts because they drive technical, product, and content-routing decisions.

If `shipglows_data/business/business.md` says the product serves solo founders, then copy, onboarding, pricing, feature scope, support, and prioritization should be evaluated against that audience. If `shipglows_data/branding/branding.md` says trust and clarity are core values, then UI copy, error messages, claims, screenshots, and documentation must preserve that trust. If a pricing or positioning document is stale, a technically correct feature can still be strategically wrong.

Business documentation therefore needs the same discipline as code documentation:

- clear status: `draft`, `reviewed`, `stale`, `active`
- confidence level: `high`, `medium`, `low`
- evidence: interviews, user statements, analytics, market research, source URLs, or explicit assumptions
- review date and next review date
- linked artifacts: specs, audits, pages, onboarding, pricing, support docs
- artifact version and dependency references, so a spec can say which version of the business contract it was built against
- risk level when the document influences public promises, pricing, security, compliance, or user expectations

The practical rule is simple: if a document influences what the agent will build, audit, ship, or claim publicly, it must be traceable.

ShipGlows uses two version fields:

- `metadata_schema_version` tracks the shape of the ShipGlows metadata itself.
- `artifact_version` tracks the decision content of the document.

This matters when business or technical documentation changes. If a spec was written against `shipglows_data/business/business.md` version `1.0.0`, and the business document later moves to `1.1.0` because the target persona or pricing changed, the spec should be rechecked before implementation. Versioning makes drift visible instead of relying on memory.

### Proof over optimism

ShipGlows avoids treating green checks, commits, pushes, or polished copy as proof that work is done.

Skills should distinguish:

- `implemented`: code or content was changed
- `verified`: the intended outcome was checked
- `assumed`: the outcome is plausible but not proven
- `partial`: part of the promise is delivered
- `stale`: an artifact no longer matches the product

This matters for public and expensive products. Security, pricing, data handling, onboarding, docs, and support expectations can fail even when the code builds. ShipGlows makes those gaps visible before they become production risk.

### Documentation coherence

When a feature changes, ShipGlows treats documentation as part of the feature surface.

Relevant docs may include:

- README
- product docs
- API docs
- guides and examples
- FAQ
- onboarding
- pricing
- changelog
- support copy
- screenshots
- public marketing pages

Stale documentation is a product bug when it causes users or operators to misunderstand setup, security, pricing, permissions, API behavior, migration steps, destructive actions, or support expectations.

For medium and large changes, the contract is explicit:
- `100-sg-spec` defines scope, dependencies, invariants, links, consequences, and execution notes
- `101-sg-ready` rejects a spec that still depends on hidden assumptions
- `102-sg-start` executes from that contract instead of rediscovering intent
- `102-sg-start` now also selects a primary execution model and chooses execution topology before coding; master/orchestrator topology follows `skills/references/master-delegation-semantics.md`
- `103-sg-verify` checks the implementation and the linked systems that could regress around it

Success criterion:
- a fresh agent should be able to pick up the task in one pass

Operational rule:
- for non-trivial work, `101-sg-ready` and `102-sg-start` are the places where a fresh context may be enforced
- if multiple agents are used, write ownership and final integration responsibility must be explicit

## TASKS vs BACKLOG

Use both files on purpose:

- `shipglows_data/workflow/TASKS.md` = active, prioritized, executable work
- `BACKLOG.md` = deferred ideas, parking lot, non-committed items

Promotion rule:
- move an item from `BACKLOG.md` to `shipglows_data/workflow/TASKS.md` only when it is ready to be worked on now (clear enough, prioritized enough, and scoped enough)

## Repository Layout

```text
shipglows/
├── install-shipglows.sh        # Stable public bootstrap (Unix)
├── install-shipglows.ps1       # Stable public bootstrap (Windows)
├── README.md
├── CLAUDE.md
├── CHANGELOG.md
├── shipglows_data/workflow/playbooks/spec-driven-workflow.md
├── tui/
├── shipglows_data/
│   ├── business/
│   ├── editorial/
│   ├── marketing/
│   ├── memory/
│   ├── workflow/
│   └── technical/
├── skills/
├── local/
├── tools/
├── templates/
└── injectors/
```

## Main Components

- `cli/shipglows.sh` — interactive CLI entry point
- `cli/lib.sh` — shared shell library loader; the code lives in `cli/lib/NN-*.sh` (ports, PM2, Flox, Caddy, validation, and tracking)
- `cli/config.sh` — central configuration
- `cli/install.sh` — installation and machine setup
- `cli/shipglows-gsc.sh` — installed launcher for the read-only Google Search Console CLI
- `cli/shipglows-serp.sh` — installed launcher for the one-query SerpApi Google SERP CLI
- `cli/shipglows-search.sh` — installed launcher for the local SearXNG → DeepSeek → Firecrawl → Parallel search fallback (`tools/shipglows_search.py`)
- `cli/shipglows-fetch.sh` — installed launcher for the free-first HTTP → agent-browser → Crawl4AI → Alexandria → DeepSeek → Firecrawl → Parallel page reader (`tools/shipglows_fetch.py`)
- `cli/shipglows-browse.sh` — installed launcher for the agent-browser wrapper with safe defaults: throwaway session, content boundaries, output cap, personal-browser and persistent-cloud-profile guards, and Kernel cloud browser mode (`tools/shipglows_browse.py`)
- `cli/shipglows-alexandria.sh` — installed launcher for the free paper/government indexes, free catalogue discovery, capped paid execution, and `shipglows-fetch` fallback routes (`tools/shipglows_alexandria.py`), also feeding `alexandria_tools` in `shipglows-search`
- `cli/shipglows-scraping.sh` — installed launcher for the local SearXNG + Crawl4AI Docker stack (`tools/shipglows_scraping.py`, [`local/scraping/README.md`](local/scraping/README.md))
- `shipglows readwise` / `shipglows-readwise` — official Readwise/Reader commands with ShipGlows browser OAuth on a dynamic loopback port; [setup, commands and verification limits](shipglows_data/technical/readwise-cli.md)
- `install-shipglows.sh` — remote/bootstrap install helper
- `install-shipglows.ps1` — native Windows bootstrap helper (plus `cli/windows/` DevServer managing declared plain Node servers via `.shipglows.node.json` `server` recipes)
- `shipglows_app/site/` (separate repository) — Astro public website deployed to `https://shipglows.com`
- `shipglows_data/technical/operator-guides/` — public or semi-public Markdown references such as the skill launch cheatsheet
- `tui/` — optional read-only terminal dashboard for ShipGlows operators
- `skills/` — ShipGlows skill library
- `local/` — local machine tunnel scripts and setup docs
- `tools/codebase-mcp/` — optional MCP server (24 local tools including `memory_search`, zone memory, pre-commit impact checks, and shared capabilities search/impact) for token-efficient codebase work
- `tools/shared_capabilities.py`, `tools/audit_pass.py`, `tools/check_pins.py`, `tools/house_rules.py`, `tools/mutation_check.py` — shared capabilities registry (`shipglows capabilities search|impact|audit|sync`, `package_kind` classification), consolidated direct-audit indexing into `AUDIT_LOG.md`, shared-engine pin checks, cross-repo drift auditing, and targeted zero-dependency security mutation checks
- `shipglows doc` / `shipglows resource` — CLI helpers (`tools/doc_patch.py`, `tools/resource_resolver.py`) for precondition-checked section/frontmatter edits and progressive reference discovery
- `shipglows schema` / `shipglows workflow` / `shipglows run` / `shipglows mcp` — stdlib-only agent CLI contract layer (`cli/contract/`) providing opt-in 7-key JSON envelopes (`--envelope` / `-Envelope`), registered error/sysexit semantics, dual-audience hints, schema exports (`native`/`openai-tools`/`anthropic-tools`/`mcp-tools`), thin subprocess MCP stdio bridge, SQLite WAL resumable workflows with OS locks and stop-latch, and fixture-first agent evals (`tools/cli_agent_evals.py`)
- `tools/code_context_graph.py`, `tools/zone_memory.py`, `tools/code_antipattern_probe.py` — local AST/import graph (`schema 2.2`), zone-scoped memory & impact gate (including `reflect-candidates`), and CRAP/anti-pattern probes supporting `shipglows review`
- `tools/shipglows_app_verify.py`, `tools/chantier_decision_log.py`, `tools/council_synthesis.py`, `tools/editorial_slop_probe.py` — Atlas-linked app verification harnesses (`audit-diff` anti-cheat), long-chantier 8-column TSV decision logs, Council-Lite multi-model synthesis, and FR/EN editorial anti-slop scanning
- `templates/` — ShipGlows artifact templates
- `shipglows_data/workflow/research/` — research notes and evaluations

The current Codex plugin alpha is outside the repository at `/home/claude/plugins/shipglows/`. It should stay small and use the public GitHub repo plus sparse checkout when full local skill/reference access is needed.

## Key Features

- isolated per-project environments with Flox
- PM2-managed app lifecycle
- Flutter Web interactive `tmux` preview with hot reload
- persistent `ecosystem.config.cjs` generation
- automatic port allocation and collision avoidance
- user-mode Caddy proxy lifecycle tied to PM2 apps
- public HTTPS publishing through Caddy and DuckDNS
- local tunnel workflows
- spec-driven AI-assisted development workflows (including read-only adversarial `shipglows review` with transparent `Dismissed / Écarté` ledger and Council-Lite cross-model review / 1-round read-only arena)
- Atlas-linked per-surface executable verification harnesses (`audit-diff` anti-cheat), long-chantier execution fidelity (`skip: <reason>`, 2-failure premise challenge, TSV logs), and FR/EN editorial anti-slop scanning
- local AST/import context graph (`schema 2.2`), zone memory recall (`shipglows_data/memory/`) with zero-noise post-chantier reflection (`reflect-candidates`), and progressive doc/reference resolution
- Windows DevServer declared plain Node server lifecycle via `.shipglows.node.json` `server` recipes (`PORT` precedence and HTTP `readiness` healthchecks)
- lightweight Codex plugin distribution with optional sparse source bootstrap
- public Astro site for onboarding, docs, FAQ, pricing hypothesis, and skill discovery

## Tech Stack

- Flox
- PM2
- Caddy
- DuckDNS
- Bash
- SSH / autossh

## Status

The canonical internal governance corpus lives under `shipglows_data/`. The repository root keeps runtime/bootstrap entrypoints and explicitly documented compatibility files only.

Older plans, implementation summaries, and one-off reports are not kept as files: Git history is the archive. Durable decisions are distilled into canonical docs first; `git show <commit>^:<path>` restores a removed file.

## License

The skills in [`skills/`](./skills/) are open source under the [MIT License](./skills/LICENSE).

Everything else in this repository is not licensed for reuse: all rights reserved. The ShipGlows application, runner, and managed service are proprietary and live outside this repository.
