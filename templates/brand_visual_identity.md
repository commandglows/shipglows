---
artifact: brand_visual_identity
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: "<project>"
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
status: draft
source_skill: 006-sg-design
scope: branding
owner: "Diane"
confidence: medium
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/branding/branding.md
  - shipglows_data/branding/assets/README.md
  - shipglows_data/technical/design-system-authority.md
evidence:
  - "Initialized from templates/brand_visual_identity.md under skills/006-sg-design/references/brand-identity-playbook.md."
depends_on: []
supersedes: []
next_review: "YYYY-MM-DD"
next_step: "/sg-design identity"
---

# Visual Identity — <Project>

## Visual Direction And Principles

- Core creative direction, desired perception, and anti-references (distinct from competitor/market analysis).
- Surface applicability (site, app, documents, video, print, physical).

## Canonical Token Authority

- Production token source: `<path to canonical tokens/theme authority>` (see `shipglows_data/technical/design-system-authority.md`).
- Never maintain duplicate raw hex or spacing values here as a competing source of truth; values listed below must derive from or trace directly to the canonical token authority.

## Color System And Measured Contrast

| Semantic Role | Light | Dark | Measured Contrast / WCAG | Usage & Restrictions |
| --- | --- | --- | --- | --- |
| Primary canvas | `#FFFFFF` | `#000000` | `>= 4.5:1` with primary text | Default page background |
| Primary action | `<hex>` | `<hex>` | `<ratio>` | Primary CTA only |
| Danger / Alert | `<hex>` | `<hex>` | `<ratio>` | Reserved for error/critical states |

## Cross-Surface Typography Matrix

| Role | Chosen Family & Weights | License & Hosting | Open-Source / Free Equivalent (Google Fonts / Fontsource) | Non-Web Fallback (Video, Slides, Email, PDF) |
| --- | --- | --- | --- | --- |
| `display` | `<family> (600-700)` | `<SIL OFL / commercial / self-hosted WOFF2>` | `<free equivalent>` | `<video/slides/email/PDF fallback>` |
| `heading` | `<family> (600-700)` | `<license & hosting>` | `<free equivalent>` | `<video/slides/email/PDF fallback>` |
| `body` | `<family> (400-600)` | `<license & hosting>` | `<free equivalent>` | `<video/slides/email/PDF fallback>` |
| `label/ui` | `<family> (500-600)` | `<license & hosting>` | `<free equivalent>` | `<video/slides/email/PDF fallback>` |
| `mono/data` | `<family> (400-500)` | `<license & hosting>` | `<free equivalent>` | `<video/slides/email/PDF fallback>` |

## Logo, Marks And Misuse Rules (Do / Don't)

- **Variants:** primary light-background mark, primary dark-background mark, monochrome mark, app icon / favicon (canonical master at `shipglows_data/branding/assets/logo/favicon.svg`, or `app-icon.png` `512x512` if raster; see `skills/references/project-favicon-contract.md`).
- **Clearspace & minimum size:** `<clearspace rule, e.g. 1x mark height>`; minimum size `<e.g. 24px icon / 96px wordmark>`.
- **Do:** preserve aspect ratio, use approved light/dark/monochrome variants on matching contrast surfaces, derive all web/Flutter/Tauri/extension icons from the canonical master, switch to the simplified mark below minimum wordmark width.
- **Don't:** stretch, recolor outside the semantic palette, add unapproved drop shadows/outlines, leave stock Flutter/Vite template icons on any surface, or place low-contrast marks on busy imagery without a scrim.

## Imagery, Iconography And Motion

- Functional iconography family (Phosphor Regular default unless `design-system-authority.md` documents an exception) and third-party brand mark rules (Simple Icons).
- Illustration/photography art direction and reduced-motion principles.

## Identité vidéo

Apply the shared ShipGlows charter `skills/references/cinematic-product-demos.md` (`cinematic-product-demo/v1`). Record only project-specific choices below. Link to the existing sources and inherit unspecified choices.

- Reference the approved accent token, heading family, master logo and permitted variant. Keep logo proportions when preparing a local `logo.png`.
- Describe any project-specific motion or sound preference. Include a catalogue identifier only for an approved track.
- Link to verified feature examples and limits that should guide the gestures and result caption.

## Visual Brand Sheet And Shareable Kit

- Standalone print-ready HTML Brand Sheet: `shipglows_data/branding/assets/brand-sheet.html` (or locale filename such as `planche-marque.html`), distinct from the production-gated `sg-design playground` (`/design-system`) token inspector.
- Public site Brand Kit / Press Kit route (opt-in only): `none` by default (`<route>` only if explicitly approved by the operator).
- External sharing boundary: never include internal business/GTM strategy, pricing hypotheses, `claim-register` governance, private inspiration references, or internal repository paths in shareable external Brand Kits.
