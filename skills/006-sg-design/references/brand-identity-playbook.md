---
artifact: playbook
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-08-22"
updated: "2026-12-19"
status: active
source_skill: 006-sg-design
scope: brand-identity-creation-and-evolution
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - skills/006-sg-design/SKILL.md
  - skills/006-sg-design/references/design-lifecycle-routing.md
  - skills/006-sg-design/references/design-playground-playbook.md
  - skills/009-sg-marketing/SKILL.md
  - skills/007-sg-content/SKILL.md
  - skills/references/business-context-mesh.md
  - skills/references/marketing-assets-contract.md
  - templates/brand_context.md
  - templates/brand_visual_identity.md
  - templates/brand_assets_index.md
depends_on:
  - artifact: skills/references/design-system-token-contract.md
    artifact_version: "1.1.0"
    required_status: active
  - artifact: skills/references/operator-partnership-contract.md
    artifact_version: "1.7.0"
    required_status: active
supersedes: []
evidence:
  - "Operator decision 2026-08-22: ShipGlows creates distinctive identities and impactful businesses beyond software."
  - "Operator decision 2026-08-22: Git is the canonical memory for every representable artifact; provider-native sources keep links and proportionate exports."
  - "Operator decision 2026-12-09: standardize the canonical brand bundle templates, cross-surface typography open-font fallback matrix, standalone print-ready HTML Brand Sheet (distinct from the technical token playground), and shareable external Brand Kit boundary."
next_review: "2027-03-09"
next_step: none
---

# Brand Identity Playbook

## Purpose

Create or evolve a distinctive visual identity that expresses governed business, audience, positioning, promise, and brand truth across relevant surfaces. An identity is a business system, not decoration and not necessarily a software interface.

## Ownership Boundaries

- Marketing owns market, offer, positioning, message strategy, and verbal foundations.
- Design owns art direction, logo system, color, typography, imagery, composition, motion language, and the coherent visual identity system.
- Content owns editorial expression and publication across audience surfaces.
- Technical owners implement the accepted identity where code or infrastructure is required.

`sg-design identity` retains public outcome ownership and coordinates these contributions internally. Missing positioning or audience truth routes to the relevant owner; it does not authorize design to invent a business promise.

## Identity Contract

Before creation, establish the business or initiative, audience, desired and avoided perceptions, positioning, existing equity to preserve, target surfaces, constraints, acceptance criteria, and proof plan. Broad creation or a material identity shift is spec-first.

Produce the smallest coherent identity system that can work across the declared horizon. Depending on scope, this may include:

- identity rationale and governing principles;
- logo and mark rules, including minimum-size and misuse guidance;
- semantic color and typography roles;
- imagery, illustration, iconography, composition, and motion direction;
- representative applications across declared physical, editorial, service, or digital surfaces;
- accessible and production-ready exports appropriate to those surfaces.

Do not require a website, application, or software product for the identity work to be valid.

## Canonical Brand Bundle And Visual Templates

Standardize evergreen brand governance under `shipglows_data/branding/` using the official linted templates rather than ad-hoc per-project structures:

- `shipglows_data/branding/branding.md` (`artifact: brand_context`, initialized from `templates/brand_context.md`) — internal brand core, voice, trust posture, claims boundaries, and visual pointers;
- `shipglows_data/branding/visual-identity.md` (`artifact: brand_visual_identity`, initialized from `templates/brand_visual_identity.md`) — visual principles, canonical token-authority pointer, semantic color/contrast table, logo/misuse rules, and cross-surface typography;
- `shipglows_data/branding/assets/README.md` (`artifact: brand_assets_index`, initialized from `templates/brand_assets_index.md`) — inventory of master logos/marks, local fonts/licenses, contrast proof, standalone Brand Sheet, and shareable kit status;
- optional focused leaves when scope warrants them: `voice-and-tone.md`, `messaging-pillars.md`, and `brand-rules.md`.

`visual-identity.md` must bind visual values to the project's canonical token authority (never duplicating hex values as a competing source of truth) and include a **Cross-Surface Typography Matrix** mapping each role (`display`, `heading`, `body`, `label/ui`, `mono/data`) to:

- chosen family, required weights/axes, and license/hosting model;
- an open-source or free equivalent (such as Google Fonts or Fontsource) whenever a commercial, proprietary, or reference typeface is involved;
- an explicit non-web fallback stack for video, presentation slides, email, and PDF/print.

## Canonical Project Favicon

Every project keeps its single master favicon under `shipglows_data/branding/assets/logo/favicon.svg` (or `shipglows_data/branding/assets/logo/app-icon.png` at `512x512` for raster/illustrated marks; legacy `icone-app.png` remains tolerated read-only). Surface delivery copies for Astro, Flutter, Tauri, and browser extensions are derived from that master icon per `skills/references/project-favicon-contract.md`, and repositories without a public surface keep only the master file without creating a fake `public/` folder. Never ship stock Flutter or Vite template icons; verify compliance with `python tools/project_favicon_audit.py project <repo>`.

## Visual Brand Sheet (Distinct From Technical Playground)

When an identity system reaches visual sign-off or cross-surface reuse, produce a standalone visual **Brand Sheet** under `shipglows_data/branding/assets/` (such as `brand-sheet.html` or an established locale filename like `planche-marque.html`), driven by the project's canonical token authority and local repository font assets and formatted cleanly for print-to-PDF (`@media print`).

Minimum Brand Sheet contents:

- logo and mark variants (light, dark, monochrome, app icon/favicon) with clearspace and minimum-size rules;
- visual Do and Don't misuse examples;
- semantic palette swatches across light and dark surfaces with measured WCAG contrast pairs;
- live typography specimens rendered with the real project fonts alongside cross-surface open-font and non-web fallback notes;
- representative real-surface applications.

Prefer generating the baseline HTML sheet with `@shipglows/astro-ui/brand` (`renderBrandSheetHtml()` + `auditBrandContrast()`) or `shipglows-ui-audit brand-sheet <path> --out shipglows_data/branding/assets/planche-marque.html` — which provides `@media print` layout, computed WCAG 2.2 AA ratios, and safe HTML escaping — rather than hand-coding each sheet from scratch, then extend only with brand-specific examples.

**Boundary with `sg-design playground`:** `playground` (`/design-system`) owns the interactive, production-gated technical token inspector (CSS/DTCG/theme tokens, spacing, radius, motion, live preview, `Copy`/`Export`/`Save`). The Brand Sheet owns human-readable brand identity rules, logo usage, and visual specimens. Neither replaces or duplicates the other.

**Site integration posture:** the Brand Sheet remains repository-local under `shipglows_data/branding/assets/` by default. Integrating a public brand or press-kit page into a site (such as `/brand` or `/press-kit`) is opt-in on explicit operator request only and must strictly follow the Shareable External Brand Kit Boundary below.

## Shareable External Brand Kit Boundary

Keep internal brand governance strictly distinct from any **shareable external Brand Kit** handed to freelancers, partners, media, or external creators:

- **Allowed externally:** official logos and marks (SVG/PNG in light, dark, and monochrome), verified palette values (HEX/RGB, semantic roles, contrast rules), typeface names plus open-source/free equivalents and license/fallback guidance, clearspace/minimum-size and Do/Don't rules, the print-ready Brand Sheet HTML/PDF, and already-public verified boilerplate.
- **Strictly excluded externally:** internal business/GTM strategy, pricing hypotheses, internal `claim-register` boundaries, competitor/audience intelligence, private inspiration references, unpublished specs or roadmaps, internal repository or local machine paths, credentials, and unreviewed draft claims.

## Git Memory And External Sources

Persist every repository-representable artifact through the approved commit and push path: identity contract, decisions, tokens, textual specifications, manifests, export inventory, generated assets, and validation evidence. Commit/push proves durable memory and collaboration, not real-world application.

For provider-native sources such as Figma or Canva, record the canonical source link, tool and owner, export date or version, editable-source availability, and proportionate review exports. Never describe an export as the native editable source. External publication, account changes, or provider writes retain their own authorization gates.

## Human And Agent Usability

The identity contract must let a capable human understand the intent, choose the correct assets, apply the system, recognize misuse, and verify the result without agent mediation. Machine-readable tokens and manifests complement that explanation; they do not replace it.

## Proof

Verify distinctiveness against the governed direction, coherence across representative surfaces, legibility, contrast, scalability, accessible alternatives, export integrity, and the declared acceptance criteria. Code-only proof never establishes identity quality. When implemented digitally, add browser, responsive, accessibility, and performance proof; when applied elsewhere, use evidence appropriate to that destination.

## Stop Conditions

Stop when positioning, audience, promise, existing equity, material legal/licensing rights, target surfaces, or acceptance authority is unresolved; when the work would copy a reference rather than derive transferable principles; when provider-native truth cannot be linked or exported proportionately; or when requested application exceeds approved mutation or publication authority.

## Pressure Scenarios

- `IDENTITY-NONSOFTWARE-01`: a new media, service, physical, or community business receives a complete identity route without being converted into an application project.
- `IDENTITY-OWNERSHIP-02`: positioning stays with marketing, the visual system stays with design, editorial expression stays with content, and one public owner coordinates the outcome.
- `IDENTITY-GIT-03`: representable identity artifacts are committed and pushed; an external native source also records its canonical link and review exports.
- `IDENTITY-HUMAN-04`: a capable human can apply and verify the identity from the durable contract without an agent.
- `IDENTITY-TECH-05`: digital implementation retains token, browser, accessibility, performance, and regression proof rather than weakening technical standards.
- `IDENTITY-BRAND-SHEET-06`: standalone HTML Brand Sheet consumes canonical tokens/local fonts, supports print-to-PDF, and stays separate from the production-gated `sg-design playground` token inspector.
- `IDENTITY-TYPO-MATRIX-07`: visual identity specifies chosen font roles alongside an open-source/free equivalent (Google Fonts / Fontsource) and non-web fallbacks (video, slides, email, PDF) with license provenance.
- `IDENTITY-SHAREABLE-BOUNDARY-08`: external Brand Kit / press-kit export includes only approved visual assets and usage rules, excluding internal strategy, claim-register governance, private references, and repo paths.
