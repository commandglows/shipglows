---
artifact: brand_assets_index
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: "<project>"
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
status: draft
source_skill: 006-sg-design
scope: branding
owner: "Diane"
confidence: high
risk_level: low
security_impact: none
docs_impact: yes
linked_systems:
  - shipglows_data/branding/branding.md
  - shipglows_data/branding/visual-identity.md
  - shipglows_data/technical/design-system-authority.md
  - shipglows_data/marketing/assets/README.md
evidence:
  - "Initialized from templates/brand_assets_index.md under skills/006-sg-design/references/brand-identity-playbook.md."
depends_on: []
supersedes: []
next_review: "YYYY-MM-DD"
next_step: "/sg-design identity"
---

# Brand Assets Index — <Project>

## Authority And Layer Separation

- **Evergreen brand foundations (`shipglows_data/branding/assets/`):** master logos, wordmarks, icons (canonical master favicon at `logo/favicon.svg`, or `logo/app-icon.png` `512x512` if raster), local fonts, contrast proofs, and the standalone Brand Sheet. Owned by `sg-design identity`.
- **Campaign and social assets (`shipglows_data/marketing/assets/`):** time-bound campaigns, social kits, store graphics, and videos (tracked via `marketing_assets_index`).
- **Runtime delivery copies (`site/public/...`, `app/assets/...`):** derived production assets served by applications or sites.

## Visual Brand Sheet

- **File:** `brand-sheet.html` (or project locale filename such as `planche-marque.html`).
- **Token & font binding:** consumes `<canonical token authority>` and local font binaries in `fonts/` (no hand-copied parallel values).
- **Print-to-PDF readiness:** formatted with `@media print` for clean offline PDF export.
- **Public site Brand Kit route (opt-in only):** `none` by default; keeps clear separation from the interactive `/design-system` technical token playground.

## Master Logos And Marks

| Variant | Formats (SVG/PNG) | Surface | Clearspace / Min Size | External Brand Kit? |
| --- | --- | --- | --- | --- |
| Primary mark (light) | `<svg, png>` | Light canvas | `<clearspace / min size>` | `yes | no` |
| Primary mark (dark) | `<svg, png>` | Dark canvas | `<clearspace / min size>` | `yes | no` |
| Monochrome mark | `<svg>` | Single-color / print | `<clearspace / min size>` | `yes | no` |
| App icon / Favicon | `logo/favicon.svg` (preferred), `logo/app-icon.png` (`512x512`) | OS / browser tab / surface copies | `<min size>` | `yes | no` |

## Canonical Favicon Delivery Map

Governed by `skills/references/project-favicon-contract.md`. Derive every surface copy from the master icon and never leave stock Flutter or Vite template icons in place.

| Surface | Path(s) |
| --- | --- |
| Master (all projects) | `shipglows_data/branding/assets/logo/favicon.svg` (or `app-icon.png` `512x512`; legacy read alias `icone-app.png`) |
| Astro / web | `site/public/{favicon.svg,apple-touch-icon.png,favicon.ico}` (or `public/` in single-surface) |
| Flutter | `app/web/favicon.png`, `app/web/icons/Icon-{192,512}.png`, `Icon-maskable-{192,512}.png`, native `ic_launcher.png` / `app_icon.ico` |
| Desktop Tauri | `desktop/src-tauri/icons/{icon.png,128x128.png,icon.ico,icon.icns}` |
| Browser extension | `ext/public/icons/icon-{16,32,48,128}.png` |
| No public surface | Master source only (no fake `public/` folder) |

## Local Fonts And Licenses

| Family | Formats (WOFF2/TTF) | License File | Open-Source Equivalent | Non-Web Fallback |
| --- | --- | --- | --- | --- |
| `<family>` | `<woff2, ttf>` | `<OFL.txt / license>` | `<Google Fonts / Fontsource equivalent>` | `<video / slides / email / PDF fallback>` |

## Contrast Proof And Regeneration

- Measured contrast proof artifact (when applicable): `<path, e.g. contrastes-mesures.md>`.
- Deterministic regeneration command(s) from repository root: `<commands>`.

## Shareable External Brand Kit Boundary

Confirm before sharing this directory or exporting an external Brand Kit / press kit:

- [ ] Contains only approved logos/marks, verified palette/contrast specs, typography & fallback guidance, Do/Don't usage rules, and print-ready Brand Sheet HTML/PDF.
- [ ] Excludes internal business/GTM strategy, pricing hypotheses, `claim-register` governance, competitor/audience notes, private inspiration references, unpublished specs, credentials, and local machine paths.
