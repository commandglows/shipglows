---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: responsive-layout-composition-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: no
docs_impact: yes
linked_systems:
  - skills/references/implementation-excellence-preflight.md
  - skills/references/design-system-token-contract.md
  - skills/006-sg-design/SKILL.md
  - skills/006-sg-design/references/design-reference-index.md
  - skills/006-sg-design/references/design-lifecycle-routing.md
  - skills/006-sg-design/references/design-audit-playbook.md
  - skills/006-sg-design/references/reference-driven-frontend-playbook.md
  - skills/001-sg-build/references/build-readiness-route.md
  - skills/008-sg-customer/SKILL.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/103-sg-verify/references/verification-security-ui-runtime.md
  - skills/108-sg-browser/references/browser-proof-playbook.md
  - skills/references/astro-site-playbook.md
  - skills/references/flutter-quality-playbook.md
  - skills/references/landing-page-experience-coherence.md
  - tools/shipglows_ui_audit.py
  - tools/shipglows_ui_audit_playwright.js
  - tools/test_responsive_layout_composition_contract.py
depends_on:
  - artifact: skills/references/design-system-token-contract.md
    artifact_version: "1.7.0"
    required_status: active
  - artifact: skills/references/web-typography-contract.md
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "Operator directive 2026-12-27: eliminate mediocre responsive layouts, missing composition, non-wrapping rows, misalignment, and intermediate-screen breakage by enforcing intrinsic responsive design across web and Flutter."
  - "Primary standards verified 2026-12-27: Chrome Modern Web Guidance, W3C WCAG 2.2, MDN overflow, Every Layout, Defensive CSS, web.dev, Material Design 3, and Flutter Adaptive docs."
next_review: "2027-06-27"
next_step: "/103-sg-verify responsive layout composition playbook"
---

# Responsive Layout & Composition Playbook

## Purpose And Owner Boundary

Canonical playbook for responsive geometry, composition, wrapping, alignment, and multi-viewport proof on ShipGlows web (Astro, Vue/Tauri, HTML/CSS, Tailwind v4) and Flutter (Web, Desktop, Android, iOS) surfaces. Load whenever UI is designed, built, refactored, fixed, audited, or signed off — so layouts adapt cleanly without micro-prompting.

Sibling contracts stay distinct: tokens (`design-system-token-contract.md`), fonts/fluid type (`web-typography-contract.md`), responsive images (`web-image-performance-contract.md`), landing section harmony (`landing-page-experience-coherence.md`), IA/UX critique (`ux-critique-playbook.md`).

## Intrinsic-First Architecture (Container Second, Viewport Last)

1. **Intrinsic layout algorithms first:** let the engine compute wrapping, tracks, and proportions before adding breakpoints.
   - Web: Flexbox (`flex-wrap: wrap` + `gap`), Grid (`repeat(auto-fit|auto-fill, minmax(min(100%, var(--card-min)), 1fr))`), `clamp()`, `aspect-ratio`, `min-content`/`max-content`/`fit-content()`.
   - Flutter: `Wrap`, `SliverGridDelegateWithMaxCrossAxisExtent`, `Flexible`/`Expanded`, `ConstrainedBox`, `AspectRatio`.
2. **Container queries for reusable components:** components adapt to their parent slot, not the window (card works in sidebar, modal, or main grid).
   - Web: `container: card / inline-size;` (or `container-type: inline-size;`); Tailwind v4 native `@container`, `@container/name`, `@sm:`, `@md:`, `@max-sm:`. Use logical `cqi`/`cqb` over `cqw`/`cqh`. Never set `container-type: size` without definite block size.
   - Flutter: `LayoutBuilder` for local `BoxConstraints` (never inside `IntrinsicHeight`/`IntrinsicWidth`).
3. **Viewport queries / window classes for macro shell only:** global navigation chrome, 1->2->3 pane switches, outer gutters, and preferences (`prefers-reduced-motion`, `pointer: coarse`, `hover: hover`). Flutter uses `MediaQuery.sizeOf(context)` + Material 3 five-class enum — never `Platform.isX`, `kIsWeb`, or root `OrientationBuilder`.

Build **mobile-first** with **content-driven breakpoints** (break where content cramps, never device-model names). Design touch-first (`44x44px`/`48dp` primary targets; WCAG 2.2 SC 2.5.8 `24x24px` floor). Guard hover inside `@media (hover: hover) and (pointer: fine)`. Never lock orientation (WCAG 1.3.4). Expect dynamic resize, split-screen, and foldables.

## Canonical Five-Band Screen Matrix

| Band | Width (px/dp) | Anchor(s) | Panes & Grid | Navigation | Guardrails |
| --- | --- | --- | --- | --- | --- |
| Reflow / Micro | `320` (1280 @ 400%) | `320px` | 1 col | Stacked / drawer | WCAG 1.4.10 Reflow: zero 2D scroll (except maps/tables/canvases), full wrap, zero clip |
| Compact / Mobile | `360–599` | `390px` | 1 pane | Bottom nav or `<dialog>` | CTA visible early; `100svh`/`100dvh`; `env(safe-area-inset-*)` + `viewport-fit=cover`; inputs `>= 16px` (no iOS zoom) |
| Medium / Tablet Portrait | `600–839` | `768px` | 1–2 panes, 2-col | Rail or drawer/bar | Avoid squished 3-col grids; short form pairs 2-col; check split hero balance |
| Expanded / Landscape & Laptop | `840–1199` | `1024px` | 2 panes, 2–3 col | Single-row header / rail | French desktop nav stays **one row** with zero collision; raise collapse threshold if it wraps |
| Large & Ultrawide | `1200–1599` / `>=1600` | `1366`, `1440`, `1920+` | 2–3 panes, 3–4 col | Header / expanded rail | Cap outer container (`72–80rem` content / `1440–1600px` workspace) & prose (`60–72ch` / `~720dp`) |

## Composable Layout Primitives

| Primitive | Intent | Web CSS | Flutter |
| --- | --- | --- | --- |
| **Stack** | Vertical rhythm | `flex-direction: column; gap` | `Column` / `ListView` (`spacing:`) |
| **Cluster** | Tags, filters, badges, CTA groups | `flex-wrap: wrap; flex-wrap: balance; gap` | `Wrap(spacing:, runSpacing:)` |
| **Switcher** | All-or-nothing row <-> stack | `@container` direction/track flip | `LayoutBuilder` (`Row` vs `Column`) |
| **Sidebar** | Bounded aside + flexible main (`>=55%`) | `minmax(240px, 28%) minmax(0, 1fr)` -> `1fr` | Bounded pane + `Expanded` / 1-pane |
| **RAM Auto-Grid** | Equal-weight card grid | `repeat(auto-fit, minmax(min(100%, var(--card-min)), 1fr))` (`auto-fill` when sparse) | `SliverGridDelegateWithMaxCrossAxisExtent` |
| **Subgrid Alignment** | Sibling cards aligned across rows | Parent `auto 1fr auto`; child `grid-row: span 3; grid-template-rows: auto 1fr auto; grid-template-rows: subgrid;` | `Spacer()` / `spaceBetween` in bounded card |
| **Center** | Bounded width + fluid gutters | `inline-size: min(100% - 2*clamp(1rem,4vw,2.5rem), var(--container-max)); margin-inline: auto;` | `Center` + `ConstrainedBox(maxWidth:)` once |
| **Frame** | Stable media box | `aspect-ratio: 16/9; inline-size: 100%; display: block; object-fit: cover;` | `AspectRatio` + `BoxFit.cover` |
| **Reel** | Intentional horizontal strip | `display: flex; overflow-x: auto; scroll-snap-type: x mandatory; gap;` + `tabindex="0"` | Horizontal `ListView` + scroll cue |
| **App Shell** | Sticky footer stack | `min-block-size: 100svh; min-block-size: 100dvh; display: grid; grid-template-rows: auto 1fr auto;` | `Scaffold` / `CustomScrollView` |

## Composition Recipes By UI Block

- **Navigation & Header:** single horizontal row on `>= 1024px` with real French labels; `flex-shrink: 0` on logo and primary CTA. Swap to native `<dialog>` drawer or popover below the content-driven threshold (often `1024px` for 5+ French items). Slim or un-fix sticky headers on short viewports (WCAG C34).
- **Hero & Split Sections:** mobile shows headline, value, and CTA above the fold. Wide ratio `1.15fr 0.85fr` or `1fr 1fr`, `align-items: center`, measure `<= 60ch`, fluid `clamp()` vertical padding. Never lock heroes to `height: 100vh` (clips on `1366x768`).
- **Action, Filter & Toolbars:** wrapping Cluster (`flex-wrap: wrap; gap`). Search input `flex: 1 1 220px; min-inline-size: 0`. Push primary CTA right via `margin-inline-start: auto` — never `space-between` on multi-item wrapping rows.
- **Card Grids, Pricing & Bento:** eliminate orphans (`4 -> 1 -> 2x2 -> 4`, never `3+1`; `3 -> 1 -> 1+2 or 3`, never `2+1`; `6 -> 1 -> 2 -> 3`). Align titles/bodies/CTAs via `subgrid` or `align-items: stretch` + `margin-block-start: auto` on footers. Use `auto-fill` when filters can yield 1–2 cards.
- **Data Tables:** choose one: (1) `overflow-x: auto; max-inline-size: 100%; tabindex="0"` + sticky lead column + scroll cue, (2) `@container` stacked cards on narrow widths, or (3) progressive secondary-column disclosure (never drop required data — WCAG F102). Apply `tabular-nums`.
- **Forms & Settings:** 1 col `< 600px`, short pairs `repeat(2, minmax(0, 1fr))` `>= 600px`, capped `38–45rem` (`640–720px`). Labels stacked above inputs (French-safe). Wrapping footer actions.
- **Modals & Drawers:** native `<dialog>` or `popover`; `inline-size: min(92dvw, 36rem)` (bottom sheet/fullscreen on mobile), `max-block-size: 90dvh`, internal scroll (`overflow-y: auto; overscroll-behavior: contain; scrollbar-gutter: stable`) keeping actions reachable with mobile IME open.

## Defensive Rules: Wrapping, Alignment, Viewport & French Resilience

- **Wrap by default:** `flex-wrap: wrap` (progressive `flex-wrap: balance` after `wrap` on compact pill/nav rows) or Flutter `Wrap` on all dynamic rows except explicit Reels.
- **`min-width: 0` / `minmax(0, 1fr)`:** flex/grid children default to `min-width: auto`. Put `min-inline-size: 0` (`min-width: 0`) on flex children and `minmax(0, 1fr)` on grid tracks holding text, inputs, code, URLs, or inner scrollers (`min-block-size: 0` in column flex).
- **Safe RAM floor:** always `minmax(min(100%, <min>), 1fr)` — bare `minmax(300px, 1fr)` overflows `< 300px`.
- **Alignment & squish guards:** `flex-shrink: 0` on icons/avatars/badges; `align-items: safe center` (or `start`/`first baseline` beside multi-line text); `gap` + `margin-inline-start: auto` instead of `space-between` on wrapping rows.
- **French & long copy (+25–30% expansion buffer):** `text-wrap: balance` only on short headings (`<= 4–6` lines in bounded width, never `*` or body); `text-wrap: pretty` optionally on short prose; `overflow-wrap: break-word` on text boxes (never blanket `anywhere` on `body`); wrap real labels instead of `ellipsis`; `font-variant-numeric: tabular-nums` on KPIs/prices/tables.
- **Viewport, sticky & overflow:**
  - Ban `width: 100vw` (scrollbar overflow) -> `100%`, `100dvw`, or `100svw`.
  - Ban bare `min-height: 100vh` on mobile -> `100svh` (stable) or `100dvh` (dynamic).
  - Ban `overflow-x: hidden` on `html`/`body`/page wrappers: masks broken controls and creates a scroll container that **breaks `position: sticky`**. Fix the source; use `overflow-x: clip` locally for decorative bleed (MDN: `clip` is **not** a scroll container and **preserves `position: sticky`**).
  - Sticky flex/grid children need `align-self: start`. Use `scrollbar-gutter: stable` to prevent horizontal shift on scroll lock.
  - Ban `order`, `flex-direction: *-reverse`, and `grid-auto-flow: dense` on interactive items (breaks Tab order).
  - Use logical CSS (`inline-size`, `block-size`, `margin-inline`, `padding-block`, `inset-inline-start`) and Flutter `EdgeInsetsDirectional`/`AlignmentDirectional`.
  - Fluid `clamp()` type uses `rem` endpoints with `max <= 2.5 * min` (WCAG 1.4.4 zoom).

## Flutter Multi-Target Addendum

Complements `flutter-quality-playbook.md` §6: `MediaQuery.sizeOf` for app shell, `LayoutBuilder` for reusable panes (never inside `IntrinsicHeight`/`IntrinsicWidth`); `Wrap` for dynamic controls; wrap every variable `Text` in a `Row` with `Flexible`/`Expanded`; `SliverGridDelegateWithMaxCrossAxisExtent` for grids; one `Center` + `ConstrainedBox`; ban proportional `flutter_screenutil`-style scaling; preserve scroll via `PageStorageKey`.

## Multi-Viewport Verification Gate

Run `shipglows-ui-audit site <path> --live` (free local `320/390/768/1024/1366px` baseline) on web/Astro, then confirm visually in `108-sg-browser` across `320 / 390 / 768 / 1024 / 1366px` (spot `1920px+` & `200%` zoom; Flutter compact/medium/expanded resize):

1. Zero horizontal overflow (except intentional Reels / tables).
2. Zero masked or viewport-edge-clipped controls.
3. Single-row `>= 1024px` header with French labels, zero collision.
4. Aligned sibling cards, zero orphan columns.
5. Cleanly wrapped toolbars, filters, tags, and CTA clusters.
6. Tested with real French/long names and realistic counts.
7. Targets `>= 44x44px` (`24x24px` floor); prose `<= 72ch` / `~720dp`.

## Anti-Patterns

- Unwrapping `flex` or Flutter `Row` for dynamic controls; bare `minmax(300px, 1fr)`; missing `min-width: 0`/`minmax(0, 1fr)`.
- `space-between` on multi-item wrapping rows; `overflow-x: hidden` on page wrappers; `100vw` or bare `100vh`.
- Skipping `320/768/1024px` QA; `3+1`/`2+1` orphan grids; stretched `2560px` prose.
- Global `text-wrap: balance`; `ellipsis` on real labels; `order`/`*-reverse`/`dense` on interactive elements; `screenutil` scaling.

## Pressure Scenarios

- **`RLC-WRAP-DEFAULT`:** 4 French buttons/filters wrap cleanly via `flex-wrap: wrap` + `gap` (`Wrap`), `margin-inline-start: auto` on primary CTA.
- **`RLC-INTERMEDIATE-VIEWPORTS`:** `768px` and `1024px` catch squished 3-col cards and two-line colliding French headers.
- **`RLC-CARD-SUBGRID-AND-ORPHANS`:** 4 uneven pricing cards render `1 -> 2x2 -> 4` with `subgrid` or `auto 1fr auto` alignment.
- **`RLC-NO-HIDDEN-OVERFLOW-MASK`:** broken sticky/clipped CTA fixed at source; `overflow-x: clip` only for local bleed; `align-self: start`.
- **`RLC-FRENCH-LONG-COPY`:** +30% longer French labels wrap cleanly without `ellipsis`, icon squish, or iOS zoom.
- **`RLC-FLUTTER-WRAP-AND-CONSTRAINTS`:** split-pane Flutter widget uses `LayoutBuilder`, `Wrap`, `Flexible` text, single `ConstrainedBox`.
- **`RLC-MULTI-VIEWPORT-PROOF`:** backed by 5-width sweep (`320/390/768/1024/1366px`) + rendered visual check.

## Sources And Adoption Limits

Consulted 2026-12-27; recheck Baseline support at adoption.

| Source | Role |
| --- | --- |
| [Chrome Modern Web Guidance: CSS Layouts](https://developer.chrome.com/docs/modern-web-guidance/guides/css/css-layout) | Decision tree, Flex/Grid/Subgrid, `@container`, `clip`, `scrollbar-gutter`, `dvh`. |
| [Chrome Modern Web Guidance: Responsive Design](https://developer.chrome.com/docs/modern-web-guidance/guides/css/responsive-design) | Container-first model, WCAG `clamp()` ratio. |
| [Chrome Modern Web Guidance: Size Aware Styling](https://developer.chrome.com/docs/modern-web-guidance/guides/css/size-aware-styling) | `@container` patterns and fallbacks. |
| [W3C WCAG 2.2 SC 1.4.10 Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) | `320 CSS px` / 400% zoom reflow, C34, F102. |
| [MDN: `overflow`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/overflow) | `hidden` (scroll container) vs `clip` (sticky-safe). |
| [Every Layout](https://every-layout.dev/) | Intrinsic primitives (Stack, Cluster, Switcher, Sidebar, Grid, Reel, Frame, Center). |
| [Defensive CSS](https://defensivecss.dev/tips/) | Wrapping, `min-width: 0`, `auto-fit`/`auto-fill`, iOS zoom, hover guards. |
| [web.dev: One-Line Layouts](https://web.dev/articles/one-line-layouts) | RAM grid, Pancake Stack, `clamp()`, `aspect-ratio`. |
| [Material Design 3: Breakpoints](https://m3.material.io/foundations/layout/applying-layout/window-size-classes) | Five-class window-size matrix. |
| [Flutter Adaptive Docs](https://docs.flutter.dev/ui/adaptive-responsive/best-practices) & [General](https://docs.flutter.dev/ui/adaptive-responsive/general) | `MediaQuery.sizeOf` vs `LayoutBuilder`, no device-type branching, `PageStorageKey`. |
