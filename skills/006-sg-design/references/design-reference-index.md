---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 006-sg-design
scope: design-reference-index
owner: Diane
confidence: high
risk_level: low
security_impact: no
docs_impact: yes
linked_systems: [skills/006-sg-design/SKILL.md]
depends_on: []
supersedes: []
evidence: ["Required-reference and rules detail moved verbatim from the compacted design activation body."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Design Reference Index

This index holds the detailed reference gates and rule detail that moved out of the `006-sg-design` activation body. Read the section named by the pointer in `SKILL.md`; each gate applies only when its condition is met.

## Required References

- `$SHIPGLOWS_ROOT/skills/references/interface-voice-and-care.md` before designing or reviewing user-facing interface copy and interactions; do not load for visual-token-only work.
Load `$SHIPGLOWS_ROOT/skills/references/interface-voice-examples.md` directly only when drafting or revising interface wording.
- `$SHIPGLOWS_ROOT/skills/references/consent-experience.md` when creating or changing cookie-consent banners, preference panels, or their copy and interactions.
Load these before the matching work:

- `$SHIPGLOWS_ROOT/skills/references/decision-quality-contract.md` for route and implementation decisions.
- `$SHIPGLOWS_ROOT/skills/references/master-delegation-semantics.md` before choosing topology; parallelize independent read-only design evidence by default and require ready write batches for concurrent edits.
- `$SHIPGLOWS_ROOT/skills/references/design-system-token-contract.md` before any UI, layout, token, theme, or visual-proof work.
- `$SHIPGLOWS_ROOT/skills/references/interactive-state-transition-contract.md` before designing or changing a stateful, temporal, session-based, continuously interactive, Rive-driven, or 3D-driven interface.
- `$SHIPGLOWS_ROOT/skills/references/async-feedback-visibility-contract.md` before designing, implementing, or reviewing any noticeable delay: rendering, export, preview, generation, upload, save, or any action that can stay pending.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/design-lifecycle-routing.md` for mode grammar, scope gates, and sequencing.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/brand-identity-playbook.md` for `identity [scope]` after positioning, audience, and existing brand truth are resolved.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/marketing-assets-playbook.md` and `$SHIPGLOWS_ROOT/skills/references/marketing-assets-contract.md` for `assets <social-kit|campaign|stores|video|audit|list> [scope]`.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/animation-playbook.md` for `animation <audit|design|implement|tune> [scope]` after valid animation selection.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/design-token-migration-playbook.md` for token centralization and migration handoff.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/design-system-creation-playbook.md` for `system [scope]`.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/design-playground-playbook.md` for `playground [route-path]`.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/design-proof-and-reporting.md` for design completion and handoff evidence.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/reference-driven-frontend-playbook.md` when screenshots, mockups, appshots, or visual references define the frontend target.
- `$SHIPGLOWS_ROOT/skills/references/design-inspiration-library.md` when visual direction changes or an explicit inspiration request exists.
- `$SHIPGLOWS_ROOT/skills/references/design-inspiration-motion-evidence-contract.md` when a private inspiration capture requests motion evidence.
- `$SHIPGLOWS_ROOT/skills/references/interactive-3d-experience-contract.md` for 3D, WebGL, product scenes, or immersive experiences.
- `$SHIPGLOWS_ROOT/skills/references/interactive-animation-runtime-contract.md` when selecting, integrating, migrating, or auditing an animation runtime or export format.
- `$SHIPGLOWS_ROOT/skills/references/human-centered-interaction-heuristics.md` when an audit uses cognitive laws, usability heuristics, checklists, design principles, or pattern-library examples.
- `$SHIPGLOWS_ROOT/skills/references/in-app-guidance-contract.md` before designing, implementing, reviewing, or proving onboarding tours, coach marks, tips, or their replay.
- `$SHIPGLOWS_ROOT/skills/references/flutter-quality-playbook.md` when designing, implementing, or reviewing Flutter UI (accessibility, adaptive layout, states, motion, design-system structure).
- `$SHIPGLOWS_ROOT/skills/references/astro-site-playbook.md` when implementing or reviewing an Astro site design (islands, styling, images, i18n).
- `$SHIPGLOWS_ROOT/skills/references/web-image-performance-contract.md` when creating, selecting, transforming, or auditing raster or SVG delivery assets.
- `$SHIPGLOWS_ROOT/skills/references/web-typography-contract.md` when selecting, implementing, migrating, or auditing typography and font delivery.
- `$SHIPGLOWS_ROOT/skills/references/product-iconography-contract.md` when selecting, creating, replacing, or mapping product icons.
- `$SHIPGLOWS_ROOT/skills/references/product-color-system-contract.md` when creating or changing semantic colors, themes, contrast, or platform mappings.
- `$SHIPGLOWS_ROOT/skills/references/creative-asset-provenance-contract.md` when adopting, creating, transforming, licensing, redistributing, migrating, or retiring creative assets.
- `$SHIPGLOWS_ROOT/skills/references/authenticated-experience-ui-contract.md` when authentication state changes global navigation, account menus, or signed-in surfaces.
- `$SHIPGLOWS_ROOT/skills/references/product-access-and-license-ui-contract.md` when UI displays plans, licenses, features, quotas, or activation state.
- `$SHIPGLOWS_ROOT/skills/references/blog-and-cms-experience-contract.md` when designing, implementing, auditing, or proving blog or CMS publishing experiences.
- `$SHIPGLOWS_ROOT/skills/references/public-author-and-social-identity-contract.md` for author cards, bylines, contact identity, or official social links.
- `$SHIPGLOWS_ROOT/skills/references/ux-reference-intelligence.md` when a material journey, navigation model, common interaction, or visual direction needs cross-source convention evidence; load the shared `$SHIPGLOWS_ROOT/skills/references/ux-reference-connectors.md` only before selecting or using an external connector.
- `$SHIPGLOWS_ROOT/skills/references/product-decision-chain.md` when defining experience principles, critical moments, desired/avoided emotion, or a design direction that changes product intent.
- `$SHIPGLOWS_ROOT/skills/006-sg-design/references/design-inspiration-library-operations.md` before `library ...` operations.
- `$SHIPGLOWS_ROOT/skills/600-sg-local-cloud-sync/references/sync-guidance-overlay-ui.md` before sync-related UI work; hand off data/merge authority to `600-sg-local-cloud-sync`.
- `$SHIPGLOWS_ROOT/skills/references/skill-refactor-verifier.md` for any skill compaction, extraction, or process-migration check.
- `$SHIPGLOWS_ROOT/skills/references/email-work-routing.md` for email template design, email accessibility, images-off behavior, contrast, responsive rendering, or client-safe visual systems.

## Route Detail

- `identity` for visual identity creation or evolution from governed business, audience, positioning, and brand truth
- `interface` for UI composition or evolution within established product, brand, and design-system direction
- `system` for design-system creation
- `playground` for token and route exploration
- `audit ui|tokens|components|a11y` for bounded audits
- `animation <audit|design|implement|tune> [scope]` for provider-neutral motion work; GSAP is optional after its project-fit and freshness gates
- `redesign` for lifecycle routing with proof
- `migration` for token centralization and site consumption
- `library ...` for private inspiration curation operations
- `assets <social-kit|campaign|stores|video|audit|list> [scope]` for theme-faithful bilingual marketing, social-kit, store, and video assets under `shipglows_data/marketing/assets/`

## Validation Detail

Run `006-sg-design audit tokens`, `006-sg-design audit a11y`, `108-sg-browser`, `109-sg-auth-debug`, or `405-sg-prod` when the proof path requires specialist evidence. Animation implementation and tuning require the animation playbook's browser, reduced-motion, responsive, cleanup, and performance proof.

## Scope Detail

When the request is ambiguous enough that one routing question cannot settle scope, route to `700-sg-explore` before implementation.

## Ownership

Resolve `project -> business/brand/product -> outcome -> surface -> work item` and retain ownership from identity or design intent through implementation, accessibility/performance proof, documentation coherence, and closure.

## Rules Detail

- Keep the detailed procedure in references, not in the activation body.
- Use spec-first for broad design implementation and token migration.
- For reference-driven frontend work, inventory representative widths and states, translate through project-native components and design tokens, and iterate from rendered browser comparison before claiming fidelity.
- For stateful or temporal interfaces, model reachable states, transitions, evolving and frozen values, persistence, allowed actions, and transition proof before treating the visual design as complete.
- Treat GSAP as an optional adapter, never as a public alias or implicit dependency installation.
- Treat UX-reference providers as replaceable evidence adapters: current user evidence, accessibility, platform guidance, product/brand truth, and the project design system outrank pattern prevalence; preserve a complete fallback when no external connector is callable.

