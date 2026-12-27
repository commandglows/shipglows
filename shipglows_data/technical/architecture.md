---
artifact: architecture_context
metadata_schema_version: "1.0"
artifact_version: "1.25.0"
project: "shipglows"
created: "2026-04-26"
updated: "2026-12-27"
status: reviewed
source_skill: manual
scope: architecture
owner: "unknown"
confidence: high
risk_level: medium
linked_systems:
  - "cli/shipglows.sh"
  - "cli/lib.sh"
  - "cli/config.sh"
  - "cli/install.sh"
  - "cli/windows/"
  - "cli/contract/"
  - "cli/environment/"
  - "install-shipglows.ps1"
  - "local/local.sh"
  - "skills/"
  - "skills/900-shipglows-core/"
  - "templates/"
  - "tools/shipglows_metadata_lint.py"
  - "tests/"
  - "shipglows_data/technical/platforms/hetzner.md"
  - "skills/references/schemas/source-analysis-v1.schema.json"
  - "shipglows_data/technical/decisions/provider-agnostic-source-ingestion-with-readwise-reader-pilot.md"
  - "shipglows_data/technical/decisions/toolchain-and-agent-capability-policy.md"
external_dependencies:
  - "Flox"
  - "PM2"
  - "Caddy"
  - "DuckDNS"
  - "SSH"
  - "Hetzner Cloud"
  - "Node.js/pnpm"
  - "uv"
  - "Flutter"
  - "Readwise Reader (pilot)"
invariants:
  - "PM2 cache must be invalidated after state mutations"
  - "Project paths must be validated and absolute"
  - "ShipGlows artifact docs must use versioned metadata"
  - "Project governance artifacts must live under project-local shipglows_data/ subdirectories"
  - "UI projects must declare a design-system authority before visual implementation changes"
  - "Environment intent, planning, observation, and backend execution remain separate states; only an approved executable backend may mutate tools"
  - "Managed workspace presence never proves or implies that a project is publicly deployed"
  - "Source acquisition providers remain isolated behind a provider-neutral envelope; project analysis and derivatives never depend on provider-specific vocabulary"
security_impact: yes
docs_impact: yes
evidence:
  - "Operator decision 2026-11-01 retains native tool managers below ShipGlows capability policy and separates discovery, trusted resolution, installation, project activation, authentication and fresh observation."
  - "Core files and function tree extracted from the repo"
  - "CLAUDE.md documents PM2 caching, port allocation, idempotence, and validation rules"
  - "2026-05-11 decision record project-governance-layout formalizes root-vs-shipglows_data placement."
  - "2026-06-11 design-system authority contract separates brand direction from code-level token/theme authority."
  - "Operator clarification 2026-07-13 distinguishes canonical governance records from root QA/bug, public-reference, and inactive archive surfaces."
  - "Operator decision 2026-07-13 moves useful repository history into shipglows_data/workflow/archives and rejects a root archive surface."
  - "Operator decision 2026-07-13 rejects root docs and bug workflow exceptions in favor of one canonical shipglows_data corpus."
  - "Operator decision 2026-07-13 flattens the single-child templates/artifacts hierarchy into templates/."
  - "The 2026-08-16 environment foundation adds one strict cross-platform capability contract, deterministic plans, and redacted private observations without activating a package-manager backend."
  - "The 2026-08-16 source pilot activates only Windows mise plus project-local Node 24 and pnpm 10 behind approval-digest validation and an injectable structured runner; the Best Fried Chicken provider smoke proves that bounded cycle while every other backend/capability remains fail-closed."
  - "The 2026-08-27 public/private infrastructure boundary exposes only logical retained-runtime and managed-workspace roles here while routing operational machine details to the private operator inventory."
  - "Operator decision 2026-08-27 defines this repository as the ShipGlows DX system and keeps shipglows_app as the separate public-site and SaaS product repository."
  - "Operator decision 2026-08-26 preserves Mail Intelligence as an inactive fallback and selects Readwise Reader as the first adapter pilot behind a provider-neutral source boundary."
  - "2026-12-17 operator decision retires the former second Hetzner host (`sg-workspaces-01`), leaving `sg-runtime-01` as the single active ShipGlows-owned Hetzner compute role."
  - "2026-12-06 added unified agent CLI contract layer (`cli/contract/`), opt-in 7-key envelope, schema exports, thin subprocess MCP adapter, resumable SQLite WAL workflow engine, and offline evals."
  - "2026-12-27 Updated public-site repo boundary (`shipglows_app/site/`) and clarified Git history as the sole archive (no active `workflow/archives/` directory)."
depends_on:
  - artifact: "shipglows_data/technical/guidelines.md"
    artifact_version: "1.0.0"
    required_status: "reviewed"
supersedes: []
next_review: "2027-06-27"
next_step: "/sg-docs audit shipglows_data/technical/architecture.md"
---

# Architecture Context

## Canonical Windows PowerShell runtime

The Windows CLI has one execution engine: portable PowerShell 7.6.5 LTS win-x64 under `%USERPROFILE%\.shipglows\toolchains\powershell\7.6.5\win-x64`. Windows PowerShell 5.1 is a bootstrap boundary only. The bootstrap validates a pinned official archive by SHA-256, probes version/edition/architecture, records an atomic immutable-coordinate pointer, and launches the frontend with an absolute managed path. It never discovers `pwsh` through `PATH` and never changes the system PowerShell installation.

## System Shape

ShipGlows has two connected layers:

- a runtime control layer with a Linux server backend and a native Windows local-development backend
- a documentation and workflow layer for AI-assisted execution discipline

The repo is not split into small services. It is centered around shell-based orchestration plus Markdown artifact governance.

### Repository and product boundary

This `shipglows` repository is the ShipGlows DX system: skills and doctrine, CLI/DevServer, TUI, local helpers, environment control, installers, packaging, tests, and internal governance. Internal `900-shipglows-core` owns maintenance lifecycle and cross-surface coherence for that DX system.

`shipglows_app` is a separate product repository. It owns the public website and SaaS. Product goals from `shipglows_app` may motivate or test DX behavior, but Core context never grants authority to modify that repository or collapse product implementation into DX governance.

### Managed cloud workspace topology

ShipGlows now operates a single Hetzner compute role (`sg-runtime-01`) for lightweight public and API runtime continuity after the former `sg-workspaces-01` role was retired on 2026-12-17. Public product deployments remain provider-specific and are not implied by workspace presence. This repository records only public-safe role boundaries; machine identity, capacity, access, security posture, cost, and recovery details live in the private operator inventory.

### Reproducible environment control plane

The accepted [toolchain and agent capability policy](decisions/toolchain-and-agent-capability-policy.md) places native managers and MCP metadata sources beneath ShipGlows policy. Machine provisioning, project version selection, agent activation and authentication have separate ownership and evidence. The decision records the current pilot boundaries and future convergence without claiming a unified inventory or additional executable backends.

`cli/environment/` is a thin, Python-standard-library control plane above native environment engines. It owns the ShipGlows capability vocabulary and keeps three truths distinct:

- desired state comes from a strict `shipglows.environment.json`, the closed runtime-policy allowlist in `.shipglows.env`, and recognized native manifest references;
- resolved state is a deterministic, digest-bound plan whose operations expose ownership and effects;
- observed state is fresh process evidence stored atomically and redacted in the user-private ShipGlows state directory.

The first executable source pilot recognizes only an explicit Windows `mise.toml` containing the code-free `[tools] node = "24"` and `pnpm = "10"` shape plus exact `mise.lock` Windows artifact entries. Missing mise produces a distinct approval-gated `jdx.mise` WinGet acquisition operation; a fresh plan is required before tool installation. Existing mise installs are observed rather than adopted, each missing tool is installed by its own fixed `mise --locked install <tool>` operation, and ownership is proven with `mise --locked which <tool>` before every structured user/agent `mise --locked exec -- <tool> --version` probe. When `package.json#packageManager` exists it must equal the exact locked pnpm version. ShipGlows never runs `pnpm install` in this pilot, activates shims globally, edits a profile, rewrites persistent `PATH`, or takes ownership of global Node or pnpm.

The backend boundary reconstructs fixed argv after validating the complete semantic plan, approval digest, current source digests, safe config shape, exact lock entries, backend version, and official package identity. Repository command names and manifest strings never become executable input. The runner is injectable for fixture proof and uses `shell=False` in the OS implementation. It removes inherited `MISE_*` controls from the child only, supplies its own safe/config/offline controls, preserves `PATH`, rejects alternate project mise configuration and refuses a backend executable resolved inside the repository. Windows App Execution Alias and fresh WinGet package discovery are resolved through canonical package roots rather than arbitrary PATH entries. For operations owned by the mise adapter, `apply` outside that exact pilot retains the foundation's `no_active_backend` refusal. The approved Best Fried Chicken smoke acquired mise and converged locked Node 24.19.0 plus pnpm 10.34.5 without dependency installation, profile/PATH mutation, commit or push.

Native Windows packaging keeps the environment engine as a closed Python package under the runtime `cli/environment` tree. The DevServer launcher resolves that installed tree explicitly, while a source checkout resolves its sibling `cli/environment` tree. `s env` dispatch remains ahead of DevServer module import and workspace initialization, so inspection cannot acquire menu/bootstrap side effects. The bootstrap extracts only the required package files and schema from the immutable archive, and installer tests must prove the installed launcher from an isolated runtime rather than relying on source-relative imports.

The separate Windows Tauri adapter owns bounded `acquire_mise` and `install_rust` operations through the provider bridge; its fixed action set remains independent of the Node/pnpm pilot. Both Python backends and the Windows installer/toolchain module now read shared mise identity and Rust/Tauri CLI baseline metadata from `cli/windows/ShipGlows.ToolCatalog.json`. The Python loader resolves that catalog relative to its installed package; PowerShell resolves the copy beside its module. Catalogs supply metadata only, with no argv or backend activation authority. Missing or invalid catalog data refuses the affected operation; the CLI reports a structured contract error.

### Unified Agent CLI Contract Layer

`cli/contract/` adds an opt-in machine-readable layer (`--envelope`, `-Envelope`, `--exit-codes sysexits`) plus `schema`, `workflow`, `run`, and `mcp` subcommands across Windows and Unix entrypoints without modifying default interactive outputs or `shipglows.cli-capabilities.v1`. See [cli-agent-contract.md](cli-agent-contract.md).

## Entry Points

- `cli/shipglows.sh` for the main CLI.
- `local/local.sh` for local SSH tunnel operations.
- `cli/install.sh` for server bootstrap and user environment setup.
- `install-shipglows.sh` and `install-shipglows.ps1` as stable public bootstrap URLs.
- `cli/windows/shipglows-devserver.ps1` and `cli/windows/ShipGlows.DevServer.psm1` for native Windows local project control.
- `skills/*/SKILL.md` plus templates and linter for workflow execution.

## Runtime Boundaries

- Runtime control lives in shell/PowerShell orchestration and external tools rather than in a long-running application server.
- On Linux, process truth lives in PM2, environment isolation in Flox, and optional public exposure in Caddy/DuckDNS.
- A Linux Flox environment root and its application launch path are distinct runtime identities. Nested Flox roots own their subtrees; ambiguous sibling applications are never selected implicitly.
- On Windows, process truth lives in a user-local atomic JSON registry plus revalidated process identity; Node/pnpm, uv, and Flutter own project runtimes, and services bind only to localhost.
- Windows `.cmd` entrypoints own profile-independent command resolution; Linux-only server components are not emulated.
- Workflow governance lives in Markdown artifacts, skills, and metadata validation.

## Major Components

- `cli/lib.sh` and `cli/lib/NN-*.sh`: main orchestration library and the largest functional hotspot; `lib.sh` is a thin loader sourcing the numbered modules in the same shell.
- `cli/config.sh`: configuration source and validation layer.
- `local/`: local access and tunnel management.
- `cli/windows/`: native PowerShell DevServer (including declared plain Node servers via `.shipglows.node.json` `server` blocks), registry/process lifecycle, launcher, developer-tool setup, and collision-safe command wrappers.
- `skills/`: task-specific workflows and governance behavior.
- `templates/`: normalized artifact structures.
- `tools/shipglows_metadata_lint.py`: executable metadata contract validator.
- `tools/` governance & quality harnesses: context graph and zone memory (`code_context_graph.py`, `zone_memory.py`), shared capabilities registry and Build-vs-Reuse Gate (`shared_capabilities.py`), static security & supply-chain probe (`security_pattern_probe.py`, schema `1.1`, 19 classes), Atlas-linked verification and `audit-diff` (`shipglows_app_verify.py`), long-chantier decision logs (`chantier_decision_log.py`), Council-Lite synthesis (`council_synthesis.py`), FR/EN editorial anti-slop probing (`editorial_slop_probe.py`), and offline agent CLI contract evals (`cli_agent_evals.py`).
- `tests/`: executable regression suites grouped by owning subsystem (`cli`, `governance`, `runtime`, `skills`, and `workflow`).

## Data And Control Flows

- CLI flow: `cli/shipglows.sh` -> `cli/lib.sh` -> menu actions -> PM2/Flox/Caddy operations.
- Native Windows flow: `install-shipglows.ps1` -> `cli/windows/install-devserver.ps1` -> PATH-backed `.cmd` launcher -> PowerShell frontend/module -> localhost project process and atomic registry.
- Local tunnel flow: `local/local.sh` -> SSH connection selection -> remote state inspection -> tunnel lifecycle.
- Doc/workflow flow: skills -> templates -> markdown artifacts -> metadata lint -> verification.
- Source-intelligence flow: replaceable acquisition adapter -> bounded `SourceEnvelope` -> provider-neutral classification and `SourceAnalysis` -> explicit operator review -> project-owned derivative. Reader is the first pilot provider; Mail Intelligence remains inactive fallback evidence.

## Data And State

- PM2 state is cached locally for responsiveness and must be invalidated after mutations.
- The Linux environment registry records `environment_root` and `launch_path`; PM2 uses the latter as its working directory while Flox activates from the former.
- Secrets and connection state are stored separately from the main workflow docs.
- Decision state is carried in versioned Markdown artifacts, not in operational trackers.
- Per-zone architectural memory is stored under `shipglows_data/memory/*.md`, per-surface executable verification harnesses live under `shipglows_data/workflow/verification/<surface>.md`, and long-chantier decision logs use 8-column TSV records.

## External Dependencies

- On Linux, Flox isolates runtimes, PM2 owns running process state, and Caddy/DuckDNS expose optional public URLs.
- On Windows, Node/pnpm, uv, and Flutter own supported project runtimes; Gum owns the preferred interactive selector, while Git/GitHub CLI own repository operations and authentication.
- SSH supports remote access and local tunnel flows.
- Readwise Reader is a paid hosted pilot dependency for source capture, reading, organization, and retrieval. MCP supports interactive triage; CLI read-only or API reads are preferred for deterministic automation. Reader never owns canonical project derivatives.

## Invariants

- PM2 mutation without cache invalidation is a correctness bug.
- Unsafe project paths are rejected rather than normalized optimistically.
- Generated or runtime-managed config should not be hand-edited as source of truth.
- Workflow docs are treated as contracts; trackers are not.
- Provider identifiers, tags, locations, folders, authentication, and mutation semantics stop at the source adapter boundary.
- Raw source bodies remain outside public repositories, and source-provider mutations require explicit bounded authority.
- Zone memory `blocking` invariants halt conflicting pre-commit changes unless explicitly justified, while post-chantier reflection stays zero-noise and requires human confirmation before promoting a rule to `blocking`.
- Verification harnesses are protected by `audit-diff` against assertion weakening or removal, long chantiers challenge broken premises after 2 consecutive failures (with explicit `skip: <reason>` accounting), and Council-Lite stays read-only with at most 1 critique round.

## Documentation Architecture

- ShipGlows documentation is split into stable layers to keep runtime work and public/user-facing messaging independent:

  - `shipglows_data/technical/architecture.md`, `shipglows_data/technical/guidelines.md`, `shipglows_data/technical/context.md`, `AGENT.md`: global doctrine and topology contracts.
  - `shipglows_data/technical/design-system-authority.md`: project UI authority for canonical token/theme/component/layout/motion sources.
  - `shipglows_data/technical/` and `shipglows_data/workflow/specs/`: subsystem technical contracts and durable workflow contracts.
  - Editorial/public pages under `shipglows_data/editorial/` and `shipglows_app/site/` (separate repo): public messaging, onboarding surfaces, and operator guides.

- Project root Markdown is intentionally narrow. `README.md`, `AGENT.md`, `AGENTS.md` as a compatibility symlink, optional `CLAUDE.md`, and optional public `CHANGELOG.md` may stay at the root. Bug dossiers, bug triage, QA logs, specs, research, reviews, audits, verification reports, conversations, explorations, and operator guides belong under their canonical `shipglows_data/` families.

- Git history is the canonical archive for retired workflow documents (no active `shipglows_data/workflow/archives/` folder); distill durable decisions into canonical docs before removal. Root `archive/`, `bugs/`, `docs/`, `specs/`, and `research/` are migration sources.

- Legacy root files such as `BUSINESS.md`, `CONTENT_MAP.md`, `CONTEXT.md`, `GUIDELINES.md`, `TASKS.md`, or `AUDIT_LOG.md` are migration sources only. They are not compliant final locations once the project adopts the `shipglows_data/` corpus.

- Internal contracts remain in English by default (`SKILL.md`, metadata schema fields, stable headings, checks, and acceptance criteria). User-facing interaction (status updates, prompts, final responses, help copy) follows the operator’s active language.

- `Documentation Update Plan` applies to any behavior-changing wave that modifies behavior or documented contracts. The plan must:
  - identify impacted docs with owners from `shipglows_data/technical/code-docs-map.md`,
  - update the owning artifact before final verification,
  - keep doc roles exclusive (architecture, technical module, workflow, editorial).

- Non-compliance triggers are:
  - touching architecture/technical doctrine without updating owning doctrine files,
  - adding claims that affect trust/safety/legal/security/business outcomes without claim-register evidence,
  - mixing internal English contracts with user-facing French in the same artifact.

## Hotspots

- `lib.sh::env_start`
- `lib.sh::show_dashboard`
- `lib.sh::deploy_github_project`
- `lib.sh::action_publish`
- `local/local.sh::main`

## Known Constraints

- The centralization of logic in `lib.sh` speeds iteration but increases blast radius.
- The architecture depends on shell scripting, so structural clarity depends heavily on docs and function indexing.
- Context and decision artifacts are necessary because the codebase mixes runtime orchestration and workflow doctrine in one repo.
