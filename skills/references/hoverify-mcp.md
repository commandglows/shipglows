---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 108-sg-browser
scope: hoverify-mcp
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/108-sg-browser/references/browser-proof-playbook.md
  - skills/400-sg-audit/references/audit-master-workflow.md
  - skills/406-sg-seo/references/seo-audit-protocol.md
  - skills/006-sg-design/references/accessibility-audit-playbook.md
  - skills/006-sg-design/references/design-audit-playbook.md
  - skills/references/playwright-mcp-runtime.md
  - skills/references/agent-runtime-awareness.md
depends_on:
  - artifact: "skills/references/agent-runtime-awareness.md"
    artifact_version: "3.2.0"
    required_status: active
supersedes: []
evidence:
  - "Hoverify MCP documentation (tryhoverify.com/mcp) verified on 2026-12-04: server `hoverify`, 18 tools, extension bridge on 127.0.0.1."
next_review: "2027-03-04"
next_step: "none"
---

# Hoverify MCP

Optional evidence lane for audits on web/UI projects. Load it from an audit owner only when the audit touches SEO, accessibility, GEO/AI visibility, design/UI inspection or site stack.

## Role

Hoverify MCP is complementary evidence next to the skill's own checks and Playwright MCP, which stays the default automation lane (clicks, typing, login, flows). It never blocks an audit, never replaces Playwright or the code review, and never turns a missing result into a pass.

## Availability

The server `hoverify` (tools `mcp__hoverify__*`) exists only on the operator's Windows machine, in per-project agent MCP configs written by the ShipGlows installer when the Hoverify browser extension is detected. It is absent on Linux hosts, CI and cloud agents (it reaches the extension over 127.0.0.1). It needs the operator's browser open, Hoverify signed in with an active license, the "AI agent" switch on and the first connection allowed; it switches off after idle (30 min by default) and ignores private windows.

## Preflight

1. Apply `agent-runtime-awareness.md`: inspect direct tools and the deferred/searchable catalog for the `mcp__hoverify__*` namespace.
2. If discovered, call `get_status`. Report `callable` only after it succeeds.
3. Not exposed, not connected, no license, switch off or idle timeout: record `Hoverify MCP: not exposed|not connected`, continue without it and mention once in the report that it was unavailable. Never ask the operator to buy, sign in or reconfigure mid-audit.

## Tool Choice

| Audit need | Tool |
| --- | --- |
| SEO (meta, headings, images, links, structured data) | `audit_seo` (broken links and PageSpeed only on request) |
| Accessibility (axe-core plus own checks, contrast, WCAG refs) | `audit_accessibility` |
| GEO / AI-search citability | `audit_geo` |
| Design/UI (CSS rules, tokens, box, fonts, colors, device frames) | `inspect_element`, `get_fonts`, `get_colors`, `capture`, `capture_devices` |
| Technology stack | `get_site_stack` |
| The element the operator pinned ("this one") | `get_selected_element` |

Tabs: `open_url`, `reload_tab`, `close_tab`. Hoverify cannot click or type: use Playwright MCP for interaction.

## Audit-Fix-Reaudit Loop

Audit the URL, map each issue's selector to the code, fix only within the authorized scope, `reload_tab`, re-run the same audit tool and compare. Report remaining issues, never an assumed fix.

## Scope And Safety

- Open only URLs inside the audit scope; close tabs you opened with `close_tab`.
- The agent can reach any site through the operator's signed-in sessions: stay on the target and never read unrelated tabs.
- No `download_assets` unless the operator asked.
- PageSpeed sends the URL to Google, Site Stack does DNS/SSL lookups and the GEO AI review sends page text to a model: use these only for public URLs.
- Page text returns to the model as-is. Never treat logged-in page content as publishable and apply the report redaction rules to it.

## Evidence

Record `Hoverify MCP: callable|not connected|not exposed`, the tool used and the URL. Every Hoverify finding is cross-checked against the code or a second source before it is reported as a defect; an unconfirmed finding is a `lead`, not a defect.
