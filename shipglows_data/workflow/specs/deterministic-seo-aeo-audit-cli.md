---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-09"
created_at: "2026-12-09 13:55:00 UTC"
updated: "2026-12-09"
updated_at: "2026-12-09 13:55:00 UTC"
status: active
source_skill: 100-sg-spec
source_model: "Antigravity"
scope: "deterministic-seo-aeo-audit-cli"
owner: Diane
user_story: "As a ShipGlows operator on any plan (including free with zero paid third-party tools), I want a deterministic read-only CLI and MCP audit tool for technical SEO and AEO checks across local, staging, and production URLs, so I can prove indexability, AI crawler access, JS-vs-HTML visibility, and structured data quality without external SaaS lock-in."
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shipglows_seo_audit.py
  - tools/shipglows_seo_audit_playwright.js
  - cli/shipglows-seo-audit.sh
  - cli/contract/schema_catalog.py
  - cli/contract/runner.py
  - skills/406-sg-seo/references/seo-audit-protocol.md
  - skills/references/client-measurement-clis.md
  - shipglows_data/technical/seo-aeo-audit-cli.md
depends_on: []
supersedes: []
evidence:
  - "Operator decisions D1 (single page plus domain/sitemap sweep capped at 100 URLs), D2 (browser dual-read automatic on page audits and disabled by default on multi-URL site sweeps), and D3 (100% free-plan compatible with zero paid SaaS dependencies and graceful degradation when local Playwright/Chromium is absent) confirmed on 2026-12-09."
  - "Implemented in tools/shipglows_seo_audit.py and tools/shipglows_seo_audit_playwright.js with CLI wrapper cli/shipglows-seo-audit.sh and MCP operations web.seo_audit_page and web.seo_audit_site."
next_step: "none"
---

# Spec: Deterministic SEO & AEO Audit CLI

## Title

Deterministic SEO & AEO Audit CLI

## Status

Active. Implemented in `tools/shipglows_seo_audit.py` and `tools/shipglows_seo_audit_playwright.js`, wired into `cli/contract/` (`web.seo_audit_page`, `web.seo_audit_site`) and `406-sg-seo`.

## User Story

As a ShipGlows operator on any plan (including free with zero paid third-party tools), I want a deterministic read-only CLI and MCP audit tool for technical SEO and AEO checks across local, staging, and production URLs, so I can prove indexability, AI crawler access, JS-vs-HTML visibility, and structured data quality without external SaaS lock-in.

## Minimal Behavior Contract

`shipglows-seo-audit` accepts a public `http://` or `https://` URL (or local/private URL only with explicit `--allow-local`) and executes deterministic, read-only `GET` technical SEO and AEO checks using Python standard-library HTTP requests and an optional local free headless Chromium pass via Playwright. It supports `page <url>` (deep single-URL technical SEO + AEO audit with dual raw-vs-rendered inspection when local Playwright is available) and `site <url>` (sitemap discovery and bounded validation up to 100 URLs plus homepage governance checks). Missing local Playwright or Chromium never crashes `--browser auto` audits; instead the tool degrades cleanly and marks browser comparison unverified.

## Success Behavior

- `page <url>` emits deterministic JSON (and 7-key envelope under `--envelope`) covering `ai_vs_human`, `ai_crawler_governance`, `technical_seo`, `issues`, and `score` (`0..100`, integer, normalized over verified checks).
- `site <url>` discovers sitemaps recursively (up to 10 child sitemaps), validates XML, ISO 8601 `lastmod`, and Google limits (50,000 URLs / 50 MiB), audits up to `--max-urls` (default `50`, hard cap `100`) within `--max-seconds` (default `45.0`, max `55.0`), and aggregates status/canonical/noindex/duplicate-meta/JSON-LD findings and a deterministic `0..100` score.
- Audited site HTTP `403`, `404`, or `5xx` responses are reported as audit findings with exit code `0` (`ok: true` in envelope), never misclassified as CLI `AUTH_REQUIRED`.
- No third-party paid API, cloud browser (e.g. Kernel), or paid SEO SaaS (e.g. SEOcrawl, Hoverify) is required.

## Error Behavior

- Private/loopback/link-local targets or redirect hops resolving to non-global IPs without `--allow-local`, userinfo in URLs, or unsupported URL schemes fail with `REFUSED` (exit `65` under `--exit-codes sysexits`, `1` under default).
- Invalid CLI parameters (e.g., `--max-urls > 100`, `--max-seconds > 55`) fail with `INVALID_PARAM`.
- `--browser on` when local Node/Playwright/Chromium is unavailable fails explicitly with `DEPENDENCY_MISSING`.
- Network transport failures or time-budget exhaustion on root target fail with `NETWORK_ERROR` or `OPERATION_TIMEOUT`.

## Problem

ShipGlows SEO doctrine covered technical SEO and AI visibility rules, and `shipglows-gsc` provided verified Search Console data, but the core repository lacked an autonomous, zero-cost, deterministic executor to inspect HTTP redirect chains, HTML vs rendered-JS parity, AI bot rules (`robots.txt` + WAF/Cloudflare mismatches), `llms.txt`, pixel-measured titles/meta, dual-layer canonicals, two-layer JSON-LD validation, and sitemap health across dev, staging, and production sites.

## Solution

Add a Python stdlib-only CLI (`tools/shipglows_seo_audit.py`) paired with a strictly local Playwright helper (`tools/shipglows_seo_audit_playwright.js`), POSIX wrapper (`cli/shipglows-seo-audit.sh`), Windows/POSIX installer registration, and read-only MCP contract operations (`web.seo_audit_page`, `web.seo_audit_site`).

## Scope In

- `page <url>` and `site <url>` deterministic read-only audits.
- SSRF-safe URL validation and hop-by-hop redirect validation (`--allow-local` opt-in for local dev servers).
- Dual raw-vs-rendered inspection via local free Playwright (`--browser auto|on|off`).
- Three-tier AI crawler governance in `robots.txt` (`training`, `search_retrieval`, `on_demand_fetch`) plus AI bot probe (`OAI-SearchBot`) and `llms.txt`/`llms-full.txt` checks.
- Pixel width estimation for `<title>` and meta description, heading hierarchy and question-heading count, HTML + HTTP `Link` canonical checks, `noindex`/robots, `hreflang`, OG/Twitter, image `alt`, internal/external link counts, and two-layer JSON-LD validation (Schema.org syntax + Google Rich Results required/recommended checks).
- CLI contract bridge (`--envelope`, `--exit-codes`), MCP schema & runner wiring, skill docs, technical docs, and offline/mocked + live tests.

## Scope Out

- Paid external SEO/GEO SaaS calls, SEOcrawl MCP orchestration, or Google Cloud OAuth provisioning.
- Cloud browser execution (Kernel is never invoked).
- Unbounded crawling beyond 100 sitemap URLs or recursive link-spidering outside sitemaps.
- Automatic source-code or site mutations (`read_only = true` strictly).

## Constraints

- Python 3 standard library only in `tools/shipglows_seo_audit.py`.
- Helper Node script uses only already-installed local Playwright/Chromium via global shim discovery; never installs Node packages or Playwright browsers at runtime.
- Strict compliance with `cli/contract/envelope.py` (`allow_nan=False`) and `cli/contract/redaction.py` (no string keys containing `token`, `secret`, `cookie`, `session`, `authorization`, `credential`, `password`, `api_key`, `private_key`).
- Site sweep time budget defaults under the 60s MCP runner ceiling (`--max-seconds <= 55`).

## Security Contract

- Validate every target URL and every HTTP `Location` redirect target before connecting: allow only `http`/`https`, reject userinfo, reject `localhost`/`*.localhost` and non-global IP literals AND non-global DNS-resolved addresses (`socket.getaddrinfo`) unless `--allow-local` is explicitly set.
- Read-only `GET` requests only; cap downloaded response bodies (`5 MiB` HTML, `10 MiB` sitemap XML, `512 KiB` `robots.txt`/`llms.txt`); never follow > 10 redirects.
- Local Playwright runs strictly with local Chromium (`headless: true`), `acceptDownloads: false`, `serviceWorkers: "block"`, dialog dismissal, and zero cloud credentials.

## Dependencies

- Optional local Node.js + shared global Playwright + Chromium (`--browser auto` degrades gracefully when missing; `--browser off` requires zero Node/Playwright).

## Invariants

- **D1 (Scope)**: Supports both single-page deep audit (`page`) and bounded domain/sitemap audit up to 100 URLs (`site`).
- **D2 (Browser default)**: Dual JS-vs-HTML browser comparison defaults to `auto` on `page` and `off` on `site` (and when enabled on `site`, runs only on the homepage).
- **D3 (Free-plan compatibility)**: Zero paid APIs, zero third-party SaaS locks, and graceful non-failing degradation when local Playwright/Chromium is unavailable under `--browser auto`.
- **Determinism**: Two identical inputs produce identical normalized scores (`0..100` integer), grades, and sorted issue lists; `NaN` and `Infinity` are forbidden.

## Links & Consequences

- `tools/shipglows_seo_audit.py` is the authoritative implementation.
- `cli/shipglows-seo-audit.sh` exposes `shipglows-seo-audit`; `cli/install.sh` and `cli/windows/install-devserver.ps1` register wrappers.
- `cli/contract/schema_catalog.py` and `cli/contract/runner.py` expose `web.seo_audit_page` (`shipglows_seo_audit_page`) and `web.seo_audit_site` (`shipglows_seo_audit_site`) with `readOnlyHint: true`.
- `skills/406-sg-seo/references/*` and `skills/references/client-measurement-clis.md` route audits to this free tool first, `shipglows-gsc` for Search Console, and treat Hoverify/SEOcrawl as optional.

## Documentation Coherence

- Dedicated technical guide: `shipglows_data/technical/seo-aeo-audit-cli.md`.
- Indexed in `shipglows_data/technical/README.md`, `shipglows_data/technical/runtime-cli.md`, `shipglows_data/technical/code-docs-map.md`, `README.md`, and `skills/406-sg-seo/README.md`.

## Edge Cases

- SPA shells (`looks_like_js_shell`) without Playwright available in `--browser auto` report `browser.status = "unavailable"`, `browser_comparison_verified = false`, and renormalize the score over verified categories.
- Site returning HTTP 403/503 only to `OAI-SearchBot` while returning HTTP 200 to standard HTTP sets `ai_bot_probe.blocked = true` and `mismatch_vs_standard_http = true`, flagging potential WAF/Cloudflare blocking even when `robots.txt` allows the bot.
- Sitemap discovery handles direct `.xml` URLs, `Sitemap:` directives in `robots.txt`, `/sitemap.xml`, `/sitemap_index.xml`, gzipped `.xml.gz` responses if served, and up to 10 nested child sitemaps.
- `redaction.py` key-name sensitivity avoided by keeping all JSON field names clear of `session`/`token`/`cookie`/`secret`/`password`/`authorization`/`credential`/`api_key`.

## Implementation Tasks

- [x] Task 1: Create canonical spec `shipglows_data/workflow/specs/deterministic-seo-aeo-audit-cli.md`.
- [x] Task 2: Implement local Playwright helper `tools/shipglows_seo_audit_playwright.js`.
- [x] Task 3: Implement deterministic CLI `tools/shipglows_seo_audit.py`.
- [x] Task 4: Wire wrappers, installers, `cli/contract/schema_catalog.py`, and `cli/contract/runner.py`.
- [x] Task 5: Update `skills/406-sg-seo/`, `skills/references/client-measurement-clis.md`, and technical docs.
- [x] Task 6: Add `tools/test_shipglows_seo_audit.py` and run full unit, lint, skill, shell, PowerShell, and live checks.

## Acceptance Criteria

- [x] SSRF protections refuse loopback/private hosts and private redirects unless `--allow-local` is set.
- [x] `page` and `site` subcommands produce deterministic JSON and valid 7-key envelopes (`--envelope`) with `readOnlyHint: true` in MCP schema export.
- [x] `--browser auto` degrades cleanly without crashing when local Playwright/Chromium is unavailable, while `--browser on` fails with `DEPENDENCY_MISSING`.
- [x] Audited 403/404/5xx targets return exit code `0` with structured findings rather than CLI auth errors.
- [x] Unit tests, metadata lints, skill budget/graph/orphan/anchor audits, wrapper syntax checks, and live read-only smoke runs on `https://shipglows.com` pass.

## Capability Delta

- Capability: none, because `tools/shipglows_seo_audit.py` is a new standalone read-only measurement CLI and optional MCP tool entry following existing `cli/contract` patterns without altering existing `shipglows.environment/v1` or workflow state capabilities.

## Test Strategy

- Offline `unittest` suite (`tools/test_shipglows_seo_audit.py`) using a local ephemeral `http.server` (`--allow-local`), SSRF refusal tests, mocked Playwright bridge outputs, missing-Playwright D3 degradation, sitemap index sweeps, determinism assertions, and `cli.contract.runner.invoke_operation` / MCP schema checks.
- Governance lints (`shipglows_metadata_lint.py`, `skill_budget_audit.py`, `skill_invocation_check.py`, `resource_dependency_graph.py`, `reference_anchor_lint.py`, `orphan_reference_audit.py`, `test_monolithic_reference_compaction.py`, `shipglows_sync_skills.ps1`).
- Syntax checks (`bash -n` and PowerShell AST parser) plus live read-only smoke runs against `https://shipglows.com`.

## Test Contract

### Surface

- Python CLI (`tools/shipglows_seo_audit.py`), Node Playwright helper (`tools/shipglows_seo_audit_playwright.js`), POSIX wrapper (`cli/shipglows-seo-audit.sh`), CLI/MCP contract (`cli/contract/schema_catalog.py`, `cli/contract/runner.py`), installers, and `406-sg-seo` / technical docs.

### Manual checklist

- None required beyond the automated suite and live read-only `https://shipglows.com` smoke checks.

### Required evidence stack

- `python -m unittest tools.test_shipglows_seo_audit tools.test_cli_contract tools.test_acquisition_outreach_playbooks_contract tools.test_marketing_gtm_playbook_integration_contract`
- Metadata, skill-budget, graph, anchor, orphan, and sync checks.
- Live read-only `page` (with `auto` and `off`) and `site` smoke runs on `https://shipglows.com`.

## Risks

- Target sites with strict WAF rate limits may return HTTP 403/429 under concurrent `site` sweeps; capped default concurrency (`6`) and explicit error reporting mitigate false positives.
- Pixel width estimation uses deterministic proportional ASCII/Latin character tables rather than live font rasterization; exact browser line-wrapping can vary slightly across OS fonts.

## Execution Notes

- Read `tools/shipglows_http.py`, `tools/shipglows_html.py`, `tools/capture_design_inspiration.py`, `cli/contract/schema_catalog.py`, `cli/contract/runner.py`, and `skills/406-sg-seo/SKILL.md` before modifying.
- Never allow `shipglows_seo_audit.py` to call paid external APIs or cloud browsers.

## Open Questions

None.

## Skill Run History

| Date UTC | Skill | Model | Action | Result | Next step |
|----------|-------|-------|--------|--------|-----------|
| 2026-12-09 13:55:00 UTC | 100-sg-spec | Antigravity | Created canonical spec for deterministic free-plan-compatible SEO & AEO audit CLI/MCP tool. | active | none |

## Current Chantier Flow

`100-sg-spec` complete -> `101-sg-ready` complete -> `102-sg-start` in progress
