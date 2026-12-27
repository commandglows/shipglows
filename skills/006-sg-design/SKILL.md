---
name: 006-sg-design
description: "Design systems, brand identity, accessibility, animation, and audits."
argument-hint: <identity [scope] | interface [scope] | system [scope] | playground [route-path] | audit <ui|tokens|components|a11y|responsive> [scope] | animation <audit|design|implement|tune> [scope] | redesign [scope] | migration [scope] | library <add|retry|approve|list|status> ... | assets <social-kit|campaign|stores|video|audit|list> [scope]>
---

Primary artifact type: `master-workflow`.

## Canonical Paths

Before resolving any ShipGlows-owned file, load `$SHIPGLOWS_ROOT/skills/references/canonical-paths.md` (`$SHIPGLOWS_ROOT` defaults to `$HOME/.shipglows/runtime`). ShipGlows tools, shared references, skill-local `references/*`, templates, workflow docs, and internal scripts must resolve from `$SHIPGLOWS_ROOT`, not from the project repo where the skill is running. Project artifacts and source files still resolve from the current project root unless explicitly stated otherwise.

## Public Métier Ownership

Public label: `sg-design`. Load `$SHIPGLOWS_ROOT/skills/references/intent-to-outcome-autonomy.md` before clarification or mode selection. Ownership detail: `references/design-reference-index.md#ownership`.

## Chantier Tracking

Trace category: `obligatoire`.
Process role: `lifecycle`.

Before reporting any audit, including standalone UI and accessibility, apply `$SHIPGLOWS_ROOT/skills/references/reporting-contract.md`.

Before executing from a spec-first chantier, load `$SHIPGLOWS_ROOT/skills/references/chantier-tracking.md`, read the spec's `Skill Run History` and `Current Chantier Flow`, append a current `006-sg-design` row with the correct result, update `Current Chantier Flow`, and open with the chantier header from `$SHIPGLOWS_ROOT/skills/references/reporting-contract.md`.

If no unique spec exists, do not write to a spec. For narrow read-only diagnosis, answer or route directly. For non-trivial design implementation, design-system migration, multi-page visual work, public/product-critical UI changes, or proof-sensitive redesigns, route to `/100-sg-spec <title>` and do not edit source files before readiness is `ready`.

## Required References

Load a gate's reference when it applies; full list: `references/design-reference-index.md#required-references`. Shared: `$SHIPGLOWS_ROOT/skills/references/` unless shown:

- `master-delegation-semantics.md` (topology); `design-system-token-contract.md` (UI, tokens); `interactive-state-transition-contract.md` (stateful UI).
- `references/reference-driven-frontend-playbook.md` (visual target); `human-centered-interaction-heuristics.md` (audits); `interactive-3d-experience-contract.md` (3D); `interactive-animation-runtime-contract.md` (animation).
- `product-color-system-contract.md`, `product-iconography-contract.md`, `creative-asset-provenance-contract.md`.
- `$SHIPGLOWS_ROOT/skills/references/product-decision-chain.md`.
- `$SHIPGLOWS_ROOT/skills/references/product-access-and-license-ui-contract.md` when UI displays plans, licenses, features.
- `$SHIPGLOWS_ROOT/skills/references/authenticated-experience-ui-contract.md` when authentication state changes global navigation.
- `$SHIPGLOWS_ROOT/skills/references/blog-and-cms-experience-contract.md` when designing, implementing, auditing, or proving blog; `$SHIPGLOWS_ROOT/skills/references/public-author-and-social-identity-contract.md` for author cards, bylines, contact identity, or official social links.
- `$SHIPGLOWS_ROOT/skills/600-sg-local-cloud-sync/references/sync-guidance-overlay-ui.md` for sync UI.
- `$SHIPGLOWS_ROOT/skills/references/web-image-performance-contract.md` when creating, selecting, transforming, or auditing raster or SVG delivery assets.
- `$SHIPGLOWS_ROOT/skills/references/web-typography-contract.md` when selecting, implementing, migrating, or auditing typography and font delivery.
- `$SHIPGLOWS_ROOT/skills/references/responsive-layout-composition-playbook.md` when designing, composing, refactoring, or auditing responsive layouts across screen sizes.
- `$SHIPGLOWS_ROOT/skills/references/ux-reference-intelligence.md` when a material journey, navigation model, common interaction, or visual direction needs cross-source convention evidence; load the shared `$SHIPGLOWS_ROOT/skills/references/ux-reference-connectors.md` only before selecting or using an external connector.
- `$SHIPGLOWS_ROOT/skills/references/cinematic-product-demos.md` (`cinematic-product-demo/v1`) when a direct request or selected `assets video` outcome is a cinematic demonstration of a real product or feature; do not load it for generic video or brand-film work.

## Explicit Invocation Preflight

Before parsing an explicit invocation, load `$SHIPGLOWS_ROOT/skills/references/skill-invocation-preflight.md`; invalid or ambiguous preflight never activates this skill.

## Mission

`006-sg-design` is the runtime engine selected by public `sg-design`. It owns lifecycle routing and proof posture for brand identity, design-system, UI/UX, animation, accessibility, visual-proof, and token migration work, but it does not replace marketing positioning, content expression, implementation, browser verification, or ship/deploy skills.

## Scope Gate

- For reusable UI, use `$SHIPGLOWS_ROOT/skills/references/shared-capabilities-reuse-gate.md` to search before creating a component and inspect consumer impact before changing shared tokens or components.

Use direct routing for read-only design questions, one focused specialist action, one narrow page/component fix, or playground scaffolding when the token layer and route are clear. Detail: `references/design-reference-index.md#scope-detail`.

Require spec-first for broad redesigns, whole-page or multi-section animation implementation, multi-page or cross-component token migration, new visual direction, palette, typography, brand shifts, public/product-critical UI surfaces, accessibility remediation across flows, no-regression claims across many pages, or changes affecting screenshots, public claims, onboarding, pricing, docs, or trust signals.

## Route Summary

Use the exact mode grammar and playbook mapping from `design-lifecycle-routing.md`.

- `identity [scope]`, `interface [scope]`, `system [scope]`, `playground [route-path]`, `redesign [scope]`, `migration [scope]`.
- `audit <ui|tokens|components|a11y|responsive> [scope]`. `animation <audit|design|implement|tune> [scope]`. `library <add|retry|approve|list|status>`.
- `assets <social-kit|campaign|stores|video|audit|list> [scope]`.
Details: `references/design-reference-index.md#route-detail`.

## Validation

Use project scripts and specialist checks instead of inventing proof.

- `npm run lint`
- `npm run build`
- `npm test`
- `python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/design_system_drift_check.py" --changed --format markdown`

Proof detail: `references/design-reference-index.md#validation-detail`.

## Stop Conditions

Stop and report `blocked` when:

- the design intent is too ambiguous for one targeted routing question and needs `700-sg-explore`
- positioning, audience promise, public claim, or identity acceptance criteria change materially and the user has not decided
- broad implementation lacks a ready spec
- validation or specialist proof required by the design claim is missing
- visual non-regression is claimed but browser proof was not collected
- design-system drift scan finds unexplained new visual literals outside the canonical token/theme/component source
- accessibility, focus, contrast, or reduced-motion safety is uncertain after changes
- animation dependency/plugin/licensing fit, content access on initialization failure, framework cleanup, or required motion proof is unknown
- cross-surface design parity is claimed from parallel local design-token files without a canonical mapping and resolved-value proof
- component-library replacement weakens mature keyboard/focus behavior or copies vendor internals without equivalent regression proof
- ship scope includes unrelated dirty files without explicit approval

Every blocked report must include the exact next recovery route.

## Rules

- Treat UX-reference providers as replaceable evidence adapters: current user evidence, accessibility, platform guidance, product/brand truth, and the project design system outrank pattern prevalence; preserve a complete fallback when no external connector is callable.
- Always surface the token implementation handoff when centralization exists but site consumption is incomplete.
- Verify visual claims with visible proof and specialist evidence, not only code scans.
- Detail: `references/design-reference-index.md#rules-detail`.
