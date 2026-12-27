---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 006-sg-design
scope: responsive-audit
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems:
  - skills/006-sg-design/SKILL.md
  - skills/006-sg-design/references/design-lifecycle-routing.md
  - skills/references/responsive-layout-composition-playbook.md
  - tools/shipglows_ui_audit.py
depends_on:
  - artifact: skills/references/responsive-layout-composition-playbook.md
    artifact_version: "1.0.0"
    required_status: active
  - artifact: skills/references/decision-quality-contract.md
    artifact_version: "2.1.0"
    required_status: active
supersedes: []
evidence:
  - "Operator request 2026-12-27: add dedicated sg-design audit responsive [scope] mode focused strictly on multi-viewport responsive layout and composition without unrelated visual-audit domains."
next_review: "2027-06-27"
next_step: "/103-sg-verify responsive audit mode"
---

# Responsive Layout & Composition Audit Playbook

## Activation And Scope

Use strictly for `sg-design audit responsive [scope]` (`006-sg-design audit responsive [scope]`).

- no scope: full project responsive audit
- page/route/component scope: focused audit of the named surface, its layout wrapper, and its styles
- `global`: explicitly selected projects followed by a cross-project synthesis

This audit is read-only on product source. Load `$SHIPGLOWS_ROOT/skills/references/responsive-layout-composition-playbook.md` as the single rule authority (do not duplicate its doctrine here). Do not expand into brand identity, color/token palettes, or full accessibility audits; when a responsive finding directly breaks contrast, target size, or focus order, name the defect and route the deeper follow-up explicitly.

## Evidence Collection (Mechanical + Rendered)

- **Web / Astro:** run `shipglows-ui-audit site <path> --live` (or `shipglows-ui-audit portfolio --live` in `global` mode) first as the free local 5-width mechanical sweep (`320`, `390`, `768`, `1024`, `1366px`, horizontal overflow, masked viewport-edge clipping, `>= 1024px` desktop header wrapping, and mobile touch targets). Pair with rendered visual inspection in `108-sg-browser` across the same five widths (plus `1920px+` spot check on wide surfaces and `200%` zoom), and optional `mcp__hoverify__*` (`capture_devices` / `inspect_element`) when discoverable.
- **Flutter:** inspect managed-session renders (`P1`) across compact (`<600`), medium (`600–839`), expanded (`840–1199`), and large (`>=1200`) widths alongside widget overflow/layout tests (`P2`), verifying `Wrap`, `LayoutBuilder`, `SliverGridDelegateWithMaxCrossAxisExtent`, a single `ConstrainedBox` width cap, and `SafeArea`.
- **Static code inspection only (`P0`):** caps confidence and must disclose missing rendered viewport proof explicitly.

## Six Focused Responsive Domains

Score only these six domains (`A`, `B`, `C`, `D`; overall grade equals the worst material domain, never an average that hides a breakage):

1. **Overflow & Reflow (`320/390/768/1024/1366px`):** zero 2D horizontal scroll (except intentional scroll-snap Reels or data tables), zero masked `overflow-x: hidden` clipping on page wrappers, zero `100vw`/`100vh` traps.
2. **Wrapping & Clusters:** toolbars, filter bars, button groups, badges, and metadata wrap cleanly with `flex-wrap: wrap` + `gap` (Flutter `Wrap`), no `space-between` wrap holes, `min-width: 0` / `minmax(0, 1fr)` protected.
3. **Composition, Alignment & Orphan Grids:** intentional layout grammar per band (hero, split, sidebar, cards, tables, forms, modals), sibling cards aligned (`subgrid` / `auto 1fr auto`), zero `3+1` or `2+1` orphan columns, bounded container and prose measure on large/ultrawide screens.
4. **Navigation & Header Stability:** single-row desktop/laptop header (`>= 1024px`) with real French labels and zero logo/CTA collision; clean accessible `<dialog>` or drawer below the collapse threshold; sticky headers un-fixed or slimmed on short viewports.
5. **French & Real-Copy Resilience:** +25–30% longer French labels, real long names, and empty/dense states without unintended `ellipsis` loss, icon squishing, or broken baseline alignment.
6. **Touch, Input & Safe-Area Ergonomics:** `44x44px` primary targets (`24x24px` WCAG floor), `>= 16px` mobile inputs, `env(safe-area-inset-*)`, hover guarded under `(hover: hover) and (pointer: fine)`, and preserved DOM-to-visual Tab focus order (no interactive `order` / `*-reverse` / `dense`).

## Reporting And Repair Routing

- **User mode:** concise findings-first summary (5–10 lines) grouped by impact across screen sizes, overall grade, top 3–5 concrete defects, and proof gaps.
- **Agent/handoff mode:** full six-domain grades, `file:line` or exact surface, observed viewport, and mechanical vs rendered evidence status.
- **Repair routes (never mutate in audit mode):**
  - narrow single-component or page responsive fix -> `006-sg-design interface` or `106-sg-fix`
  - broad multi-page responsive overhaul -> `100-sg-spec -> 001-sg-build`
  - information-architecture or layout-grammar rethink -> `008-sg-customer critique`

## Stop Conditions

Stop when no auditable UI exists, a required reference is missing, or `global` project selection is unbounded. Never edit product code from audit mode.
