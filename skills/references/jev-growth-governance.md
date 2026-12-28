---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-28"
status: active
source_skill: 900-shipglows-core
scope: jev-growth-governance
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/jev-growth-actions-catalog.v1.json
  - skills/references/jev-routing-catalog.v1.json
  - skills/references/schemas/jev-growth-actions-catalog-v1.schema.json
  - skills/references/schemas/jev-growth-profile-v1.schema.json
  - skills/references/schemas/jev-routing-catalog-v1.schema.json
  - skills/references/canonical-project-governance-placement.md
  - templates/jev_growth_profile.json
  - tools/validate_jev_growth_profile.py
  - tools/validate_jev_routing_catalog.py
depends_on:
  - artifact: "skills/references/canonical-project-governance-placement.md"
    artifact_version: "1.4.0"
    required_status: active
supersedes: []
evidence:
  - "Spec ready 2026-12-27: shipglows_data/workflow/specs/jev-growth-governance-and-project-focus-contract.md"
next_review: "2027-02-01"
next_step: "Consommer ce contrat dans le chantier applicatif shipglows_app et décliner les contrats détaillés des Blocs 2 et 3."
---

# Jev Growth Governance And Three-Block Architecture

Load this leaf only when creating, updating, reviewing, or consuming a project Jev growth profile or planning Jev-backed routing and agent tools.

## Three-Block Core Boundary

1. **Bloc 1 — Multi-source growth filtering & composite scoring (Levels 1–4, active in Core):**
   - Base catalog: `skills/references/jev-growth-actions-catalog.v1.json` (9 core growth mini-actions, 4 weighted scoring dimensions, 8 extensible source families).
   - Project profile: `shipglows_data/business/jev-growth-profile.json` (starter: `templates/jev_growth_profile.json`).
   - Every mini-action is a decision gateway into a canonical public skill or declared factory; never duplicate skill logic inside JSON criteria.
2. **Bloc 2 — Intent, skill, agent & model routing (Level 5, active in Core):**
   - Routing catalog: `skills/references/jev-routing-catalog.v1.json` (4 canonical profiles: `fast`, `browser`, `editorial`, `heavy`; 15 intent routes mapped to public `sg-*` skills or direct fast answers; 6 non-downgradeable safety floors preserving human gates).
   - Strict schema & fail-closed validator: `skills/references/schemas/jev-routing-catalog-v1.schema.json` and `tools/validate_jev_routing_catalog.py`.
   - Operator priority & safety invariant: explicit user model/effort/command overrides always win, sensitive domains never downgrade to lightweight, and Jev routing never bypasses human approvals.
3. **Bloc 3 — Internal agent Jev tools, task-boundary compaction & write gates (Levels 6–10, reserved Core boundary):**
   - Agent-callable Jev tools remain strictly read-only, redact secrets before calling Jev, stay inside daily budget caps, and act as filtering/pre-checks rather than final approval proof.

## Placement And Confidentiality

- **Governed Git repositories:** store the declarative profile at `shipglows_data/business/jev-growth-profile.json`.
- **Public repositories:** must set `"visibility": "public_safe"` and contain only neutral business/product criteria. Confidential themes, targets, or private criteria belong in the operator's private memory overlay (`<private-memory>/projects/<slug>.jev-growth.json`).
- **Projects without an active repository:** resolve directly from the operator's private memory overlay.
- **Missing profile fallback:** a project without a profile falls back safely to default-enabled core actions in suggestion-only mode.

## Strict Authority Separation (Fail-Closed)

A Git-versioned Jev profile declares **what matters right now** and **which mini-actions may be proposed**. It must **never** declare:
- Execution autonomy (`autonomy`, `regime`, `auto_launch`), permissions, approvals, or daily launch caps.
- Budgets, CEO taste weights, shell commands, or raw system prompt overrides.
- Secrets, tokens, private URLs, or raw email/signal content.

Any agent may propose an update to a project profile (for example after an audit or phase change), but human review and commit remain required, and autonomy always stays exclusively operator-owned outside Git.

## Hygiene And Freshness

- Keep **6 to 10 active actions** per project (hard ceiling: **12 total**, with at most **3 custom actions**).
- Refresh `reviewed_at` and `next_review` (typically every 30–60 days) as project maturity evolves; past-due profiles report `stale` rather than failing silently.
- Validate before commit when preparing a push or diagnosing an error with `python tools/validate_jev_growth_profile.py --profile <path> [--public-repo]`.
