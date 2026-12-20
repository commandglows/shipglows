---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-19"
updated: "2026-12-19"
status: active
source_skill: 900-shipglows-core
scope: project-favicon-contract
owner: Diane
confidence: high
risk_level: medium
security_impact: low
docs_impact: yes
linked_systems:
  - tools/project_favicon_audit.py
  - tools/shipglows_ui_audit.py
  - cli/windows/shipglows.ps1
  - skills/references/project-tree-model.md
  - skills/references/astro-site-playbook.md
  - skills/references/flutter-engineering-playbook.md
  - skills/006-sg-design/references/brand-identity-playbook.md
  - skills/006-sg-design/references/design-audit-playbook.md
  - templates/brand_assets_index.md
  - templates/brand_visual_identity.md
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-12-19: canonical master favicon lives under shipglows_data/branding/assets/logo/favicon.svg (or app-icon.png 512x512); legacy icone-app.png remains tolerated in read-only audits."
  - "Stock placeholder SHA-256 registry mirrored from shipglows_app/runner/src/projects/projectFavicon.ts (9 Flutter/Vite digests)."
next_review: "2027-06-19"
next_step: "/103-sg-verify project-favicon-contract"
---

# Project Favicon Contract

Single authority for where every ShipGlows project stores its master favicon, how surface delivery copies are named, which stock template icons are forbidden, and how automated audits verify compliance.

## Canonical Master Source

Every project keeps one master icon under `shipglows_data/branding/assets/logo/`:

- **Vector master (preferred):** `shipglows_data/branding/assets/logo/favicon.svg`
- **Raster master (when bitmap/illustrated or required for raster derivation):** `shipglows_data/branding/assets/logo/app-icon.png` (`512x512` PNG)
- **Legacy compatibility alias (read-only migration tolerance):** `shipglows_data/branding/assets/logo/icone-app.png`

Never store unversioned copies in root `artifacts/`, temporary folders, or ad-hoc asset directories.

## Surface Delivery Copies

All surface icons are derived from the master source above. Never leave a framework's stock template icon in place.

| Surface | Folder (monorepo / single-surface) | Required / expected files |
| --- | --- | --- |
| Astro / web | `site/public/` or `public/` | `favicon.svg` (or `favicon.png` if raster-only), `apple-touch-icon.png` (`180x180`), `favicon.ico` (`32x32`/`48x48` fallback) |
| Flutter | `app/` or repo root | `web/favicon.png` (optional `web/favicon.svg`), `web/icons/Icon-192.png`, `web/icons/Icon-512.png`, `web/icons/Icon-maskable-192.png`, `web/icons/Icon-maskable-512.png`, plus native platform icons where those folders exist (`android/app/src/main/res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png`, `ios/Runner/Assets.xcassets/AppIcon.appiconset/`, `windows/runner/resources/app_icon.ico`, `macos/`/`linux/`) |
| Desktop Tauri | `desktop/src-tauri/icons/` or `src-tauri/icons/` | `icon.png` (`512x512`), `128x128.png`, `icon.ico`, `icon.icns` |
| Browser extension | `ext/public/icons/`, `public/icons/`, or `extensions/<name>/public/icons/` | `icon-16.png`, `icon-32.png`, `icon-48.png`, `icon-128.png` |
| Obsidian plugin | `obsidian/` | Inline or Lucide ribbon icon inside Obsidian UI; repository identity uses `shipglows_data/branding/assets/logo/favicon.svg` (or `app-icon.png`) |
| No public surface (CLI, engine, library, backend-only, internal docs) | none | Master source only (`shipglows_data/branding/assets/logo/favicon.svg` or `app-icon.png`); never create a fake `public/` folder |

## Format And Safety Rules

- **Raster formats:** valid `PNG`, `ICO`, `WebP`, `JPEG`, or `GIF` magic bytes, non-empty, `<= 512 KiB`.
- **SVG format:** valid `<svg` root, no NUL bytes, no `<script`, no `<foreignObject>`, no `javascript:` URI, `<= 256 KiB`.
- **Path confinement:** symlinks must resolve inside the repository root; escaping links fail validation.

## Forbidden Stock Placeholder Icons

Leaving a verbatim Flutter or Vite template icon is an `error`. Automated checks reject the 9 SHA-256 digests mirrored from `shipglows_app/runner/src/projects/projectFavicon.ts`:

| SHA-256 | Stock icon |
| --- | --- |
| `7ab2525f4b86b65d3e4c70358a17e5a1aaf6f437f99cbcc046dad73d59bb9015` | Flutter `web/favicon.png` |
| `3dce99077602f70421c1c6b2a240bc9b83d64d86681d45f2154143310c980be3` | Flutter `web/icons/Icon-192.png` |
| `baccb205ae45f0b421be1657259b4943ac40c95094ab877f3bcbe12cd544dcbe` | Flutter `web/icons/Icon-512.png` |
| `d2c842e22a9f4ec9d996b23373a905c88d9a203b220c5c151885ad621f974b5c` | Flutter `Icon-maskable-192.png` |
| `6aee06cdcab6b2aef74b1734c4778f4421d2da100b0ff9e52b21b55240202929` | Flutter `Icon-maskable-512.png` |
| `3c34e1f298d0c9ea3455d46db6b7759c8211a49e9ec6e44b635fc5c87dfb4180` | Flutter Android `xxxhdpi/ic_launcher.png` |
| `4d470bf22d5c17d84edc5f82516d1ba8a1c09559cd761cefb792f86d9f52b540` | Flutter Android `xxhdpi/ic_launcher.png` |
| `e14aa40904929bf313fded22cf7e7ffcbf1d1aac4263b5ef1be8bfce650397aa` | Flutter Android `xhdpi/ic_launcher.png` |
| `319d34f9202e5755eca5b5682e99f72ab79f7e119684a59e3c5f6513a1ca86b2` | Vite stock `logo.png` |

## Automated Audits And Severity

Run read-only verification via:

- `python tools/project_favicon_audit.py project <repo>` (or `portfolio --workspace <dir>`)
- `shipglows-ui-audit site <repo>` (embeds favicon status and stock placeholder penalty)
- `shipglows stack scan -ProjectPath <repo> -Checks` (checks all project surfaces and non-public repos natively on Windows)

Severity contract:

- **`error` (`fail`):** stock Flutter/Vite placeholder detected (`favicon-stock-placeholder`), invalid/unsafe/escaping icon (`favicon-invalid`), UI surface without a real icon (`favicon-surface-missing` / `favicon-missing`).
- **`warn` (`warn`):** existing UI project has a real surface icon but lacks the canonical master under `shipglows_data/branding/assets/logo/` (`favicon-master-missing`).
- **`info` (`pass`):** legacy `icone-app.png` alias used (`favicon-master-legacy-name`), non-public repo without optional master icon (`favicon-master-missing-non-public`), or Astro site missing companion `apple-touch-icon.png` / `favicon.ico` (`favicon-astro-incomplete`).
