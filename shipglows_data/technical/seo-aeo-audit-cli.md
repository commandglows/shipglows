---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-09"
updated: "2026-12-09"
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
  - tools/test_shipglows_seo_audit.py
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
next_review: "2027-06-09"
next_step: "none"
---

# Deterministic SEO & AEO Audit CLI

## Purpose

`shipglows-seo-audit` is ShipGlows' canonical, read-only, 100% free-plan-compatible technical SEO and Answer Engine Optimization (AEO) auditing CLI. It inspects local dev servers (`--allow-local`), staging URLs, and production sites without any paid SaaS dependency or cloud browser.

For verified Google Search Console impressions, clicks, and indexation history, use the separate [Google Search Console CLI](google-search-console-cli.md).

## Where It Lives

- Canonical implementation: `tools/shipglows_seo_audit.py` (Python 3 stdlib only).
- Optional local browser helper: `tools/shipglows_seo_audit_playwright.js` (uses existing shared global Playwright + Chromium when installed; never invokes cloud browsers or installs packages).
- Repository launcher: `cli/shipglows-seo-audit.sh`; POSIX `cli/install.sh` exposes `shipglows-seo-audit`, and Windows `install-devserver.ps1` generates `shipglows-seo-audit.cmd`.
- MCP operations: `web.seo_audit_page` (`shipglows_seo_audit_page`) and `web.seo_audit_site` (`shipglows_seo_audit_site`) in `cli/contract/schema_catalog.py` with `readOnlyHint: true`.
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
```

## Security Contract

- **SSRF protection**: Enforces `http`/`https`, rejects URL userinfo, and rejects `localhost`, `*.localhost`, `*.local`, non-global literal IPs, and DNS-resolved non-global IPs unless `--allow-local` is explicitly passed. Every HTTP `Location` redirect hop (up to 10 hops) is re-validated before connecting.
- **Read-only & bounded**: Sends only `GET` requests, caps response payloads (`5 MiB` HTML, `10 MiB` sitemaps, `512 KiB` site files), enforces `<= 100` URLs and `<= 55s` sweep budgets for MCP runner safety, and blocks cloud browser credentials inside the local Playwright subprocess environment.
- **Audit vs CLI failure boundary**: HTTP `403`, `404`, or `5xx` responses on audited targets are reported as audit findings with exit `0` (never misclassified as CLI `AUTH_REQUIRED`).

## Validation

```bash
python -m unittest tools.test_shipglows_seo_audit tools.test_cli_contract
bash -n cli/shipglows-seo-audit.sh cli/install.sh
```

## Maintenance Rule

Update this guide, `skills/references/client-measurement-clis.md`, `shipglows_data/technical/runtime-cli.md`, and `shipglows_data/technical/code-docs-map.md` whenever CLI flags, SSRF rules, MCP schemas, scoring categories, or installer wiring change.
