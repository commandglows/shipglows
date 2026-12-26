---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.7.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-26"
status: active
source_skill: 400-sg-audit
scope: audit-scope-routing
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: [skills/400-sg-audit/SKILL.md]
depends_on: []
supersedes: []
evidence: ["Extracted from audit-master-workflow.md during Wave 16 compaction."]
next_review: "2026-09-12"
next_step: "/103-sg-verify audit scope routing"
---

# Audit Scope And Routing

## Modes

- `global`: discover projects from explicit roots and project governance markers, present the project and domain selections, then run only selected, applicable cells.
- empty arguments: audit the current project across applicable domains.
- file path: audit that file across relevant domains; do not inflate to a project audit without evidence.

Determine applicability from project structure, manifests, public surfaces, business metadata, and operator selection. Missing or stale `BUSINESS.md`, `BRANDING.md`, or `GUIDELINES.md` lowers confidence; it never silently removes a lane.

## Direct Domain Owners

- code/security/architecture/anti-patterns/change-risk/duplication/tests: `010-sg-technical audit` plus its protocol and one target branch
- dependencies/licenses/supply chain: `010-sg-technical deps`
- performance/CWV/bundles/rendering/data/database: `010-sg-technical performance`
- migration: `010-sg-technical migrate`
- design/UI/system authority: `006-sg-design audit ui`
- experience/UX practicality/comprehension/friction/recovery: `008-sg-customer audit <scope>` (on-demand layout/flow alternatives stay with `008-sg-customer critique <scope>`)
- copy clarity/microcopy/credibility: `009-sg-marketing audit copy <scope>` (shorthand: `009-sg-marketing copy <scope>`)
- copywriting/offer persuasion/landing sequence: `009-sg-marketing audit copywriting <scope>` (shorthand: `009-sg-marketing copywriting <scope>`)
- GTM/positioning/funnel/launch readiness: `009-sg-marketing audit gtm <scope>` (shorthand: `009-sg-marketing gtm <scope>`)
- SEO: `406-sg-seo audit` plus one target branch
- translation/i18n: `407-sg-translate audit`
- live deployment/runtime truth: `405-sg-prod`

## Health Dimensions

The ShipGlows app launches one owner per health dimension with the scope `<dimension>: <owner>` and records the run's `shipglows-verdict` block (`skills/references/audit-verdict-contract.md`). The app reads this table from `skills/references/health-dimensions.json`; change both together:

| Dimension | Owner launched by the app |
| --- | --- |
| `seo` | `406-sg-seo audit` |
| `performance` | `010-sg-technical performance` |
| `security` | `010-sg-technical audit` |
| `privacy` | `010-sg-technical audit privacy` |
| `tech` | `010-sg-technical deps` |
| `content` | `009-sg-marketing audit copy project` |
| `copywriting` | `009-sg-marketing audit copywriting project` |
| `gtm` | `009-sg-marketing audit gtm project` |
| `design` | `006-sg-design audit ui` |
| `accessibility` | `006-sg-design audit a11y` |
| `experience` | `008-sg-customer audit project` |
| `translation` | `407-sg-translate audit` |
| `documentation` | `300-sg-docs audit` |
| `production` | `405-sg-prod` |

`security` covers code, tests, and security; `tech` is the dependency audit. Workflow docs tidy (`300-sg-docs tidy`) deletes files and is never a health dimension. Portfolio-wide `shared-engines` (90-day / event-triggered cadence in `skills/references/audit-cadence-matrix.json`, audited via `shipglows capabilities audit` and `skills/references/shared-capabilities-reuse-gate.md`) stays outside per-project Cockpit dimensions so cross-repo engine health never distorts individual product scores.

On-demand composition/flow alternatives (`008-sg-customer critique`) never drive a periodic health verdict.

A verdict always names the dimension of its scope. A global audit reports one verdict per selected cell only when each cell runs as its own launched audit.

Read each selected owner's activation contract and exact playbook directly. Do not search for retired generic headings.

## Read-Only Cell Contract

Each project × domain cell receives the exact path, date, selected owner contract, evidence scope, and these requirements: inspect consumers and downstream consequences; report file/line evidence where possible; surface product-story drift, workflow bypass, documentation mismatch, unsupported public claims, and security proof gaps; state assumptions and confidence limits; do not edit any file or durable state. Independent cells may run concurrently only under the shared delegation contract.
