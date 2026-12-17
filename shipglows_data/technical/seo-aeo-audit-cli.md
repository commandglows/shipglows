---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-09"
updated: "2026-12-17"
status: active
source_skill: 102-sg-start
scope: seo-aeo-audit-cli
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shipglows_seo_audit.py
  - tools/shipglows_seo_audit_playwright.js
  - tools/shipglows_openpagerank.py
  - tools/test_shipglows_seo_audit.py
  - tools/test_shipglows_openpagerank.py
  - cli/shipglows-seo-audit.sh
  - cli/contract/schema_catalog.py
  - cli/contract/runner.py
  - cli/install.sh
  - cli/windows/install-devserver.ps1
  - skills/406-sg-seo/references/seo-audit-protocol.md
  - skills/references/client-measurement-clis.md
depends_on: []
supersedes: []
evidence:
  - "Implemented deterministic read-only technical SEO & AEO audit CLI (page and bounded site modes up to 100 URLs) with SSRF redirect validation, 3-tier AI crawler robots/WAF checks, dual raw-vs-rendered local Playwright pass, pixel title/meta estimation, HTML+HTTP Link canonical checks, and 2-layer JSON-LD validation on 2026-12-09."
  - "Added optional `authority` subcommand (`tools/shipglows_openpagerank.py`, MCP `web.seo_audit_authority`) on 2026-12-16 for Common Crawl domain authority (0-10) & 2018+ monthly history qualification with monthly-release caching and IPv4-lock error hints, preserving zero-key `page` and `site` defaults."
  - "Added `perf` and `portfolio` subcommands (`web.seo_audit_perf`, `web.seo_audit_portfolio`) on 2026-12-17 using free local Playwright Chromium CDP mobile throttling (390x844, 4x CPU, Fast 4G, cache disabled, median CWV + wire transfer bytes + sequential worst-first ranking)."
next_review: "2027-06-09"
next_step: "none"
---

# Deterministic SEO & AEO Audit CLI

## Purpose

`shipglows-seo-audit` is ShipGlows' canonical, read-only, 100% free-plan-compatible technical SEO and Answer Engine Optimization (AEO) auditing CLI. It inspects local dev servers (`--allow-local`), staging URLs, and production sites without any paid SaaS dependency or cloud browser.

For verified Google Search Console impressions, clicks, and indexation history, use the separate [Google Search Console CLI](google-search-console-cli.md).

## Where It Lives

- Canonical implementation: `tools/shipglows_seo_audit.py` (Python 3 stdlib only), with optional Open Page Rank helper `tools/shipglows_openpagerank.py` used solely by the `authority` subcommand (`page` and `site` remain 100% zero-account/zero-key).
- Optional local browser helper: `tools/shipglows_seo_audit_playwright.js` (uses existing shared global Playwright + Chromium when installed; never invokes cloud browsers or installs packages).
- Repository launcher: `cli/shipglows-seo-audit.sh`; POSIX `cli/install.sh` exposes `shipglows-seo-audit`, and Windows `install-devserver.ps1` generates `shipglows-seo-audit.cmd`.
- MCP operations: `web.seo_audit_page` (`shipglows_seo_audit_page`), `web.seo_audit_site` (`shipglows_seo_audit_site`), `web.seo_audit_authority` (`shipglows_seo_audit_authority`), `web.seo_audit_perf` (`shipglows_seo_audit_perf`), and `web.seo_audit_portfolio` (`shipglows_seo_audit_portfolio`) in `cli/contract/schema_catalog.py` with `readOnlyHint: true`.
- SEO skill routing: `skills/406-sg-seo/references/seo-audit-protocol.md` and `skills/references/client-measurement-clis.md`.

On Windows, run directly via Python or the installed `.cmd` wrapper:

```powershell
python "$env:SHIPGLOWS_ROOT\tools\shipglows_seo_audit.py" page https://example.com --envelope
python "$env:SHIPGLOWS_ROOT\tools\shipglows_seo_audit.py" page http://127.0.0.1:4321 --allow-local
python "$env:SHIPGLOWS_ROOT\tools\shipglows_seo_audit.py" site https://example.com --max-urls 50 --envelope
```

## SEO Skill Integration

`406-sg-seo` (`sg-seo`) runs `shipglows-seo-audit` first during technical and AI-visibility audits. Under `--browser auto` (default for `page`), missing local Node/Playwright/Chromium degrades cleanly (`browser_status: "unavailable"`, exit `0`) and normalizes the deterministic `0..100` score across verified checks (`browser_comparison_verified: false`). Under `site`, browser rendering defaults to `off` and runs only on the homepage when explicitly set to `auto` or `on`.

## Commands

```bash
shipglows-seo-audit page https://example.com --browser auto --envelope
shipglows-seo-audit page https://example.com --browser off
shipglows-seo-audit page http://127.0.0.1:4321 --allow-local --skip-site-files
shipglows-seo-audit site https://example.com --max-urls 100 --concurrency 6 --max-seconds 45 --envelope
shipglows-seo-audit authority example.com competitor.fr --envelope
shipglows-seo-audit authority --cache-only example.com --envelope
shipglows-seo-audit authority --health --envelope
shipglows-seo-audit authority --usage --envelope
shipglows-seo-audit perf https://example.com --runs 3 --envelope
shipglows-seo-audit portfolio https://site1.com https://site2.com --runs 1 --envelope
```

## Real Mobile Perf (`perf`) & Cross-Site Radar (`portfolio`)

- `perf <url>` runs 1–5 isolated headless Chromium contexts (default: 3 mobile runs at 390×844 with CDP 4× CPU + Fast 4G throttling and cache disabled) and aggregates median `ttfb_ms`, `fcp_ms`, `lcp_ms`, `cls`, `tbt_ms`, and wire byte budgets (`js_kb`, `css_kb`, `image_kb`, `font_kb`, third-party hosts, failed subresources). Uses existing local Playwright/Chromium at zero cost; misses cleanly degrade with `DEPENDENCY_MISSING`.
- `portfolio <urls...>` (or `--urls-file`) sweeps up to 30 sites **sequentially** (never parallel throttled browsers) and ranks worst-first by perf grade, LCP, and HTTP SEO hygiene.

## Optional Domain Authority (`authority`)

`shipglows-seo-audit authority` queries the Keywords Everywhere **Open Page Rank** API (`POST /v1/domains/bulk`, `GET /v1/usage`, unauthenticated `GET /v1/health`) to qualify competitor, listicle, directory, or reactive-PR domains without leaving the existing SEO CLI ecosystem:

- **Credential & free tier**: reads `OPENPAGERANK_API_KEY` from the invoking environment (Doppler `dotfiles/dev`). The free tier allows **30,000 unique domains/month** (100/request, up to 500/run) with spam-filtered `0–10` scores, monthly history since 2018, and free subdomain host scores (`blog.example.com`). `--health` and pure cache hits require no key.
- **IPv4 lock (`403 address_error`)**: since 2026-11-01, free keys accept calls from one registered IPv4 address only (editable once/week in the Open Page Rank account dashboard; paid plans lift the lock). Off-IP calls fail fast with `PERMISSION_DENIED` and actionable operator hints.
- **Monthly local cache**: stores domain payloads (never API keys) in `%LOCALAPPDATA%\ShipGlows\cache\openpagerank-v1.json` on Windows (`${XDG_CACHE_HOME:-~/.cache}/shipglows/openpagerank-v1.json` on POSIX, overridable via `SHIPGLOWS_OPR_CACHE_PATH`), automatically invalidated when `GET /v1/health` reports a new monthly Common Crawl `as_of` release. Use `--cache-only` for offline or off-IP reads and `--no-cache` to force a refresh.
- **Boundary**: Common Crawl link authority estimates link structure, not traffic, conversion quality, or editorial merit; `page` and `site` audits never require or invoke Open Page Rank.

## Security Contract

- **SSRF protection**: Enforces `http`/`https`, rejects URL userinfo, and rejects `localhost`, `*.localhost`, `*.local`, non-global literal IPs, and DNS-resolved non-global IPs unless `--allow-local` is explicitly passed. Every HTTP `Location` redirect hop (up to 10 hops) is re-validated before connecting.
- **Read-only & bounded**: Sends only `GET` requests, caps response payloads (`5 MiB` HTML, `10 MiB` sitemaps, `512 KiB` site files), enforces `<= 100` URLs and `<= 55s` sweep budgets for MCP runner safety, and blocks cloud browser credentials inside the local Playwright subprocess environment.
- **Audit vs CLI failure boundary**: HTTP `403`, `404`, or `5xx` responses on audited targets are reported as audit findings with exit `0` (never misclassified as CLI `AUTH_REQUIRED`).

## Validation

```bash
python -m unittest tools.test_shipglows_openpagerank tools.test_shipglows_seo_audit tools.test_cli_contract
bash -n cli/shipglows-seo-audit.sh cli/install.sh
```

## Maintenance Rule

Update this guide, `skills/references/client-measurement-clis.md`, `shipglows_data/technical/runtime-cli.md`, and `shipglows_data/technical/code-docs-map.md` whenever CLI flags, SSRF rules, MCP schemas, scoring categories, or installer wiring change.
