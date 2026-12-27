---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.25.0"
project: ShipGlows
created: "2026-05-01"
updated: "2026-12-27"
status: reviewed
source_skill: sg-start
scope: technical-docs-index
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/technical/
  - shipglows_data/technical/code-docs-map.md
  - AGENT.md
  - shipglows_data/technical/context.md
depends_on:
  - artifact: "shipglows_data/workflow/specs/shipglows-technical-documentation-layer-for-ai-agents.md"
    artifact_version: "1.0.0"
    required_status: ready
supersedes: []
evidence:
  - "Spec defines shipglows_data/technical as the internal code-proximate documentation layer."
  - "Blacksmith technical note added for CI observability and APK build operations."
  - "External platform corpus added for global Freshness Gate source notes and project-local provider usage contracts."
  - "Firecrawl global platform note added with official docs, changelog, MCP, and GitHub release sources."
  - "Convex, Clerk, Firebase, and Google Cloud global platform notes added for common ShipGlows project stacks."
  - "Supabase, Sentry, and Astro global platform notes added for common auth/database, observability, and public-site stacks."
  - "Python, Bash, and Gum global platform notes added for ShipGlows tooling, shell runtime, and Gum TUI scripts."
  - "CrewAI global platform note added for agent orchestration, tools, memory, structured outputs, and dependency freshness."
  - "GitHub Actions technical note added for CI cost, cache, monorepo trigger, and workflow topology guardrails."
  - "Codex plugin packaging note added for the lightweight shipglows plugin and sparse source bootstrap."
  - "Design-system authority technical artifact added for declaring project canonical token/theme/component sources."
  - "Operator guides migrated from root docs into shipglows_data/technical/operator-guides/."
  - "Progressive resource discovery added a read-only resolver and shared authority-boundary reference for bounded reference/playbook search."
  - "Latest-build artifact access documentation updated for source-labelled local and CI cache lanes with no build shortcuts on the Desktop."
  - "Auth0 platform note added for SDK, native CLI, Deploy CLI, MCP, tenant, authentication, and hosted-proof boundaries."
  - "Doppler platform note added for native CLI, keychain, environment scope, process injection, service-token, MCP, and agent-safety boundaries."
  - "Google Search Console CLI guide aligned with the implemented source, operator commands, and current authorization/privacy limits."
  - "SerpApi Google SERP CLI guide added for the isolated one-query API client, environment-only key use, and distinction from GSC evidence."
  - "Hetzner project usage note updated to a single active `sg-runtime-01` role after retiring the former second server (`sg-workspaces-01`); operational inventory lives in the private operator repository."
  - "2026-12-05 Index completed for all 14 remaining shipglows_data/technical/*.md subsystem docs, AST graph schema 2.2 / zone memory, and 21 codebase-mcp tools."
  - "2026-12-06 Indexed cli-agent-contract.md, refreshed runtime-cli.md entry summary, and added all 18 external-platforms/*.md notes missing from the master technical table."
  - "2026-12-09 Added seo-aeo-audit-cli.md for deterministic free-plan-compatible technical SEO & AEO audits (tools/shipglows_seo_audit.py)."
  - "2026-12-27 Updated codebase-mcp tool count to 24 and indexed flutter-performance.md and external-platforms/tauri.md."
next_review: "2027-06-27"
next_step: "/sg-docs technical audit"
---

# Technical Documentation

## Purpose

`shipglows_data/technical/` is the internal code-proximate documentation layer for ShipGlows. It tells agents which durable subsystem doc to read, which files are owned by that subsystem, which invariants must survive edits, and which checks prove the change.

This layer complements the existing docs:

- `shipglows_data/technical/architecture.md` stays the global system view.
- `shipglows_data/technical/context.md` stays the compact operational map.
- `shipglows_data/technical/guidelines.md` stays the general engineering doctrine.
- `shipglows_data/technical/external-platforms/` stores global external provider notes used by the Freshness Gate.
- `shipglows_data/technical/platforms/` stores ShipGlows-specific provider usage, proof routes, and operational boundaries.
- `shipglows_data/workflow/specs/*.md` stay chantier contracts and run history.
- `shipglows_data/technical/*.md` documents durable subsystem behavior near the code.
- `shipglows_data/technical/operator-guides/` stores canonical operator-facing Markdown references.

It does not share canonical ownership with random root notes. When a root technical document overlaps this layer, the technical layer wins and the root note should be treated as migration debt or a compatibility facade until a preservation pass finishes.

## Read Order

1. Open `shipglows_data/technical/code-docs-map.md` and match the changed path.
2. Open the primary technical doc for that subsystem.
3. Open secondary docs only when the map says the change crosses a boundary.
4. After a code-changing wave, produce a `Documentation Update Plan` from the map.
5. Update impacted docs sequentially unless a ready spec assigns disjoint files to separate executors.

## Docs

| Doc | Open when the task touches |
| --- | --- |
| `code-docs-map.md` | Any code change, Reader pass, final integration, or docs gate |
| `agent-entry-reference.md` | Detail moved out of `AGENT.md`: per-task routes, context document catalog, and the web research environment; read one section with `doc_patch.py inspect --section` |
| `operator-guides/README.md` | Operator-facing Markdown guides, launch cheatsheets, focus tags, OpenCode, or KiloCode usage |
| `google-search-console-cli.md` | `tools/shipglows_gsc.py`, `cli/shipglows-gsc.sh`, OAuth setup, read-only GSC commands, and evidence limits |
| `seo-aeo-audit-cli.md` | `tools/shipglows_seo_audit.py`, `tools/shipglows_seo_audit_playwright.js`, `cli/shipglows-seo-audit.sh`, free-plan-compatible SEO/AEO checks, SSRF protections, and MCP operations `web.seo_audit_page` / `web.seo_audit_site` |
| `serpapi-google-serp-cli.md` | `tools/shipglows_serp.py`, `cli/shipglows-serp.sh`, environment-only API key handling, localized SERP queries, quota, and distinction from GSC metrics |
| `parallel-web-search-cli.md` | `tools/shipglows_parallel.py`, the Parallel Search and Extract provider library behind `shipglows-search` and `shipglows-fetch` (no command of its own); environment-only key handling and limits |
| `product-feedback-triage.md` | `tools/feedback_triage.py`, per-product `inbox`/`apply` triage of `@shipglows/feedback-convex` feedback, requests and votes through the declared Doppler scope; hidden roadmap items via the projection |
| `product-updates-projection.md` | `tools/product_updates.py`, `.shipglows.product-updates.json`, automatic projection of public context events into site updates and roadmap, `pending`/`publish` review gate |
| `readwise-cli.md` | `shipglows readwise`, official Reader/highlights commands, maintained dynamic-port OAuth, Doppler NONE, setup and authentication proof limits |
| `runtime-cli.md` | `cli/shipglows.sh`, `cli/lib.sh`, `cli/config.sh`, native Windows DevServer (`cli/windows/`), `s env`, PM2/Flox/Caddy/DuckDNS, and `schema\|run\|workflow\|mcp` dispatch |
| `cli-agent-contract.md` | `cli/contract/**`, opt-in 7-key envelope, 26-code error registry, centralized redaction, schema catalog, thin MCP stdio adapter, SQLite WAL workflows, and offline agent evals (`tools/cli_agent_evals.py`) |
| `cross-platform-cli-cobra-spec.md` | Future Cobra-based cross-platform CLI contract, Linux/Windows adapters, and deferred migration decisions |
| `terminal-tui.md` | `tui/`, read-only dashboard behavior, task/audit/spec readers, and operator visibility rules |
| `local-tunnels-and-mcp-login.md` | `local/`, SSH tunnels, remote helper scripts, MCP OAuth login |
| `skill-runtime-and-lifecycle.md` | `skills/`, lifecycle skills, references, templates, Reader/Executor rules, `tools/resource_resolver.py`, `tools/test_resource_resolver.py`, and resolver-related specs; stable resource IDs, bounded ranking, expansion, and authority boundaries |
| `language-agnostic-benchmark-harness.md` | Uniform command benchmark suites, JSONL sample and summary records, schema versioning, and cross-language aggregation |
| `agent-clarity-pass-playbook.md` | Future agent-clarity hardening passes across overlapping skills, batching rules, and first-screen boundary method |
| `artifact-metadata-and-linter.md` | `templates/`, `tools/shipglows_metadata_lint.py`, frontmatter contracts |
| `codebase-mcp.md` | `tools/codebase-mcp/` (24 local MCP tools including `memory_search`, `zone_memory_lookup`, `precommit_impact_check`, `shared_capabilities_search`, and `shared_capabilities_impact` backed by schema `2.2`) |
| `public-site-and-content-runtime.md` | `site/`, `shipglows_data/editorial/content-map.md`, public/private doc boundaries |
| `installer-and-user-scope.md` | `install.sh`, root/user setup, aliases, skill links, MCP config |
| `latest-build-artifact-access.md` | Latest successful local/CI Windows packages and Android APKs, private cache/state, command access, GitHub artifact synchronization, and platform limits |
| `codex-plugin-packaging.md` | `/home/claude/plugins/shipglows/`, personal marketplace, plugin manifest, sparse source bootstrap |
| `product-behavior-intelligence.md` | Cross-project product analytics framing for behavior graphs, activation, retention, feature impact, exploratory analytics, and GTM proof |
| `decisions.md` | ADR-style decisions, `decision_record` templates, durable decision routing |
| `github-actions.md` | GitHub Actions workflow cost, caches, monorepo triggers, job topology, deploy guards, and artifacts |
| `design-system-authority.md` | Project UI design-system authority: canonical token/theme source, component bridge, layout/motion authority, forbidden bypasses, and validation |
| `blacksmith.md` | Blacksmith CI runners, APK build observability, logs, SSH debugging, monitors, metrics, cache, Testboxes |
| `firebase-firestore-oidc-ci-playbook.md` | Firebase/Firestore CI setup with GitHub OIDC/WIF, step-by-step wiring and troubleshooting matrix |
| `native-code-context-graph.md` | `tools/code_context_graph.py` (schema `2.2`), `tools/context_capsule.py`, `tools/zone_memory.py` (`shipglows_data/memory/`), and `tools/code_antipattern_probe.py` (CRAP, structural signals, anti-patterns) |
| `bootstrap-matrix.md` | Host/OS bootstrap matrix across `install-shipglows.sh`, `install-shipglows.ps1`, and local installers |
| `context-function-tree.md` | Function index for core procedural shell scripts (`cli/shipglows.sh`, `cli/lib.sh`, `local/*.sh`) |
| `extension-lifecycle-lab.md` | `tools/extension_lab.mjs`, `tools/test_extension_lab.mjs`, Chromium extension lifecycle diagnostics and proof |
| `flutter-configured-launch.md` | `cli/windows/ShipGlows.FlutterConfiguration.ps1`, launch recipes, auth boundaries, and multi-target session reuse |
| `flutter-performance.md` | `tools/flutter_perf_loop.py`, `tools/measure_flutter_windows.ps1`, `tools/flutter_profile_probe.dart`, `tools/shipglows_flutter_audit.py`, managed Flutter profile sampling, portfolio radar, and startup markers |
| `metadata-migration-guide.md` | Frontmatter normalization and migration playbook for legacy project docs |
| `project-lifecycle-read-model.md` | Read-model specification for cross-project lifecycle visibility across CLI, TUI, and SaaS surfaces |
| `project-review-intake.md` | Private project review intake reference (inactive local implementation marker preserved) |
| `python-runtime-provisioning.md` | Shared Python runtime provisioning across Windows DevServer, WSL, and Linux hosts |
| `sops-secrets.md` | SOPS + age encrypted development secrets pilot (`cli/windows/ShipGlows.SecretRun.ps1`) |
| `async-feedback-visibility-adoption-checklist.md` | Cross-project adoption checklist for background job progress, retries, and user-visible feedback states |
| `conditional-skill-routing-linux-environment.md` | Offline native Linux subject, WSL/bwrap isolation, and evaluator harness for conditional skill routing |
| `progressive-loading-pilot-baseline.md` | Wave-by-wave token/character baselines for progressive `SKILL.md` and reference loading |
| `progressive-loading-common-paths-baseline.md` | Baseline checkpoints for common natural-language entrypoint loading paths |
| `external-platforms/README.md` | Global provider/source corpus, Freshness Gate source policy, project-local platform usage template |
| `external-platforms/vercel.md` | Vercel deployment, environment, CLI, logs, preview/production, and hosted proof assumptions |
| `external-platforms/firecrawl.md` | Firecrawl API, SDK, MCP, scraping, parsing, release, retention, and web-data freshness assumptions |
| `external-platforms/convex.md` | Convex deployments, generated APIs, auth, Clerk integration, indexes, actions, and scheduled functions |
| `external-platforms/crewai.md` | CrewAI agents, crews, tasks, flows, tools, memory, structured outputs, LiteLLM/OpenRouter, and dependency migrations |
| `external-platforms/clerk.md` | Clerk SDKs, middleware, hooks, webhooks, JWT templates, Convex integration, and hosted auth proof |
| `external-platforms/auth0.md` | Auth0 SDKs, native operator CLI, login/status boundaries, Deploy CLI separation, tenant safety, and hosted auth proof |
| `external-platforms/doppler.md` | Doppler native CLI, keychain, project/config scope, secret injection, service/identity tokens, MCP risk, and agent-safe use |
| `external-platforms/firebase.md` | Firebase Auth, Firestore Security Rules, Admin SDK boundaries, CLI deploys, and Hosting |
| `external-platforms/google-cloud.md` | Google Cloud IAM, ADC, service accounts, Workload Identity Federation, Cloud Run identity, and CI credentials |
| `external-platforms/supabase.md` | Supabase Auth, Postgres/RLS, Storage, SSR sessions, CLI, migrations, and database advisors |
| `external-platforms/sentry.md` | Sentry SDKs, environments, releases, source maps, Debug IDs, monitors, alerts, and PII-safe incident proof |
| `external-platforms/astro.md` | Astro content collections, schemas, env vars, static/on-demand rendering, deploys, and major upgrades |
| `external-platforms/python.md` | Python runtime, stdlib tooling, virtual environments, packaging, subprocess, parsing, and script validation |
| `external-platforms/bash.md` | Bash shell behavior, error handling, traps, pipelines, quoting, installers, and destructive-command safety |
| `external-platforms/gum.md` | Charmbracelet Gum commands, install sources, TUI output/exit behavior, prompt cancellation, and Bash menu validation |
| `external-platforms/appetize.md` | Appetize cloud iOS simulators and Android emulators exposed to coding agents for mobile UI/runtime verification |
| `external-platforms/cloudflare-workers.md` | Cloudflare Workers edge runtime, bindings, secrets, queues, storage, deployment, and runtime limits |
| `external-platforms/dart.md` | Dart SDK toolchain, analyzer, formatting, testing, package dependencies, and freshness checks |
| `external-platforms/drizzle-orm.md` | Drizzle ORM TypeScript SQL schemas, queries, migrations, generated artifacts, and database-driver assumptions |
| `external-platforms/e2b.md` | E2B Firecracker-isolated Linux sandboxes and Desktop sandbox execution lanes for agent testing |
| `external-platforms/flutter.md` | Flutter SDK toolchains, web/desktop/mobile targets, analyzer/test behavior, and freshness checks |
| `external-platforms/hono.md` | Hono JavaScript/TypeScript web framework patterns across edge and server runtimes |
| `external-platforms/javascript.md` | JavaScript language, module resolution, runtime semantics, and freshness checks |
| `external-platforms/langgraph.md` | LangGraph stateful graph-based agent workflows, persistence, checkpoints, interrupts, and durable execution |
| `external-platforms/lemonsqueezy.md` | Legacy Lemon Squeezy payment API/webhook/SDK reference (retained as superseded historical evidence beside Stripe Managed Payments) |
| `external-platforms/neovim.md` | Neovim configuration, Lua plugins, LSP, Treesitter, and headless validation |
| `external-platforms/pydanticai.md` | PydanticAI typed Python agent applications, structured outputs, tools, dependencies, and model-provider notes |
| `external-platforms/readwise-reader.md` | Readwise Reader MCP, CLI, API, newsletter ingestion, highlights, tags, and freshness checks |
| `external-platforms/stripe-managed-payments.md` | Stripe Managed Payments canonical direct-payment provider selection, APIs, webhooks, and proof boundaries |
| `external-platforms/tanstack-start.md` | TanStack Start full-stack React routing, server functions, rendering, and data loading |
| `external-platforms/tauri.md` | Tauri v2 rare desktop-exception guidance (IPC capabilities, permissions, scopes, WebView CSP/isolation, Rust/NDK baseline) |
| `external-platforms/turso.md` | Turso Cloud, embedded Turso/libSQL, CLI authentication, schema proof, replicas, and MCP access |
| `external-platforms/typescript.md` | TypeScript compiler, strictness settings, tsconfig behavior, and freshness checks |
| `external-platforms/vue.md` | Vue 3 runtime behavior, SFC reactivity, Astro Vue islands, and freshness checks |
| `platforms/hetzner.md` | Public-safe Hetzner role boundary for the active `sg-runtime-01` host (after retiring `sg-workspaces-01`) and private-inventory routing |

## Non-Coverage

The layer does not create one doc per file. Small legacy files such as menu frontend variants, compatibility wrappers, historical archives, and standalone test fixtures are covered through the closest subsystem doc or through an explicit Reader note when a change proves they need a dedicated doc.

## Validation

Run the checks listed in `code-docs-map.md` for the changed paths. At minimum, technical-doc changes should pass:

```bash
rg -n "Maintenance Rule|Validation|Owned Files|Entrypoints" shipglows_data/technical templates/technical_module_context.md
python3 tools/shipglows_metadata_lint.py shipglows_data/technical templates/technical_module_context.md
```

## Maintenance Rule

Update this index when a technical doc is added, renamed, removed, or when a major code area gains an explicit non-coverage reason. Keep this file as an index; put subsystem details in the subsystem docs.

## Cross-product analytics

The separate engine owns shared contracts and the agent CLI. Read
`../analytics-engine/shipglows_data/technical/code-docs-map.md` and
`../analytics-engine/shipglows_data/technical/agent-cli.md` relative to
this repository root. `runtime-cli.md` documents local command discovery and the
boundary with GSC, SERP and Parallel. Hosted analytics/MCP access is not yet proven.
