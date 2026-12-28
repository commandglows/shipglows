---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-28"
status: active
source_skill: 010-sg-technical
scope: web-craft-js-ts-css-performance-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/references/astro-site-playbook.md
  - skills/010-sg-technical/references/performance-audit-playbook.md
  - skills/references/operator-roles/typescript-specialist.md
  - skills/references/interactive-3d-experience-contract.md
  - skills/references/web-image-performance-contract.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
depends_on:
  - artifact: skills/references/astro-site-playbook.md
    artifact_version: "1.7.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-27: Distilled from FM JavaScript Performance, Understanding TypeScript / FM TS3 (incl. recovered lessons 36–51), Deep JS Foundations v3, Functional-Light JS v3, Hardcore Functional Architecture, Async JS, Web Components (zip source audit), Pluralsight Creating Forms in HTML, SVG Essentials & Animation v2, CSS Grids/Flexbox/Animations, and Three.js Journey — strictly modernized for Astro 7 + Vite 8 + Lightning CSS + Tailwind v4 + Baseline 2026 Web APIs."
next_review: "2027-06-27"
next_step: "Merge conditionally into ShipGlows references per 99-integration-manifest.md."
---

# Web Craft: JS Runtime/INP, Strict TS, Web Components, Modern CSS, Forms & SVG Playbook

Direct conditional leaf; it loads no sibling leaves.

## Purpose & Activation Gate

Load this leaf when creating, editing, or auditing **client-side web code** on ShipGlows Astro 7 sites (or shared TS/CSS layers in Tauri/Vue webviews): vanilla `<script>` modules, native Web Components, strict TypeScript domain models, CSS architecture, native HTML forms, inline/animated SVGs, or WebGL/Three.js scenes.

**Stack hard boundary:** Astro 7 on Vercel (0 KB JS default), vanilla TS/JS `<script>` modules, native Web Components, native CSS / Tailwind v4, Vue 3 only when a rich reactive island is justified. **Zero React, jQuery, Bootstrap 4, Materialize, LESS, Stencil boilerplate, Webpack 4, Babel, RxJS, Ramda, or Immutable.js.**

Do not load for content-only Markdown/article edits (zero builds/checks/lints rule applies) or pure backend work.

> [!IMPORTANT]
> **Règle impérative de Diane (zéro réécriture silencieuse) :** lors de la refonte d'un formulaire, d'un hero, d'un composant Web ou d'une mise en page CSS, **toute modification d'un seul mot d'un texte commercial ou de vente visible** (titres, accroches, CTA, libellés de formulaire commercial, FAQ objections, prix) exige une validation explicite de Diane par prompt intégré (Avant / Après exact) avant édition (`skills/references/conversion-pages-and-copy-approval-doctrine.md`).

---

## 1. JS Runtime, Render Pipeline, Layout Thrashing & INP Mechanics

Complements `performance-audit-playbook.md` (Phase 2.5 & Phase 5):

- [ ] **No Layout Thrashing (Read/Write Batching):** never interleave DOM geometry reads (`offsetHeight`, `getBoundingClientRect`, `scrollTop`, `getComputedStyle`) with DOM writes inside loops or across decoupled modules. Batch all reads first, then commit writes in **one single `requestAnimationFrame`** — or replace geometry polling with CSS (`subgrid`/`@container`) or `ResizeObserver`/`IntersectionObserver`.
- [ ] **INP Yielding (<50 ms Tasks):** keep event handlers short so input feedback paints immediately. Break heavy client work (indexing, filtering large sets) with `scheduler.yield()` (falling back to `setTimeout(0)`). Move heavy CPU tasks to Web Workers.
- [ ] **Passive Listeners & `AbortController`:** mark scroll/touch/wheel listeners `{ passive: true }`; cancel stale `fetch`/event listeners with **`AbortController` / `AbortSignal`** (`AbortSignal.timeout(ms)`, `AbortSignal.any([...])`) — never manual boolean race flags or RxJS bloat.
- [ ] **Compositor Layer & `will-change` VRAM Cap:** animate **only** `transform`, `opacity`, `clip-path`, or bounded `filter`. Never set `will-change` globally or permanently (mobile VRAM bloat/crash); apply transiently only where DevTools *Paint Flashing* / *Layers* proves benefit.
- [ ] **V8 Shape Hygiene on Measured Hot Paths:** on proven hot loops (parsers, canvas/3D ticks, large filters measured via `performance.mark`/`measure`), keep object shapes monomorphic (same property order, avoid `delete obj.prop`, avoid `Object.setPrototypeOf` / `__proto__` mutation). Optimize shipping *less JS* before micro-tuning V8.

---

## 2. Strict TypeScript 2026 Domain Modeling & Pure Core

- [ ] **Strict Compiler Contract (beyond `astro/tsconfigs/strict`):** enable and honor `noUncheckedIndexedAccess: true`, `exactOptionalPropertyTypes: true`, `noImplicitOverride: true`, `verbatimModuleSyntax: true` (prevents accidental runtime imports in Astro/Vite bundles), and `erasableSyntaxOnly: true` (TS 5.8+ / Node native TS / TS 7 Go readiness — prefer union literals / `as const` objects over legacy `enum` and parameter properties).
- [ ] **Discriminated Unions + `assertNever`:** replace boolean bags (`{ loading, error, data }`) with closed discriminated unions (`idle | loading | ready | error`) verified exhaustively with `default: return assertNever(state)`.
- [ ] **Branded / Opaque IDs:** reinforce ShipGlows' *Domain Identifier Gate* at compile time (`type ArticleId = Brand<string, "ArticleId">`) so raw strings or distinct entity IDs cannot be swapped silently.
- [ ] **Safe Boundaries & Narrowing:** accept `unknown` at every `fetch`/storage/DOM boundary and parse with Zod 4; use `satisfies` + `as const` to preserve literal keys on token/i18n/config maps; use `<T, K extends keyof T>` for safe property access; distinguish fail-fast `Result` (sequential I/O) from **error-accumulating `Validation`** (all form field errors returned together).
- [ ] **Pure Core / Imperative Shell & Native Immutability:** keep business/pricing/graph/validation logic pure (zero DOM/clock/network globals, `readonly`/`ReadonlyArray<T>` params, ES2023+ non-mutating `.toSorted()`, `.toReversed()`, `.toSpliced()`, `.with()`). Isolate DOM, `fetch`, `localStorage`, and clocks in thin adapters. Reject Ramda / Fantasy Land / Immutable.js / Effect-TS dogma; retain mutable local accumulators inside tight loops to avoid `quadratic_accumulators`.
- [ ] **Zero Web/TS AI Code Slop:** reject conditional empty-object spreads (`...(cond ? { k } : {})`), redundant boolean expressions (`cond ? true : false`, `Boolean(x === true)`), internal wildcard `export * from './...'` barrel files, `useless_catch_rethrow`, speculative backward-compatibility shims, echo comments / decorative ASCII walls, and unprompted AI visual clichés (purple-blue neon gradients, glassmorphism blobs, unbacked stat cards).

---

## 3. Native Web Components Contract for Astro 7 Islands

- [ ] **Light DOM Default vs Shadow DOM:** default to **Light DOM Custom Elements** wrapping Astro SSR markup (instant SSR paint, 0 CLS, SEO-indexable, inherits Tailwind v4 & `@shipglows/astro-ui/tokens.css`, degrades with `<noscript>`). Reserve **Shadow DOM** (or Declarative Shadow DOM `<template shadowrootmode="open">`) strictly for third-party embeds or widgets needing hard CSS encapsulation, sharing stylesheets via `adoptedStyleSheets` (`new CSSStyleSheet()`) — never cloning `<style>` strings per instance.
- [ ] **Leak-Proof Lifecycle:** create an instance `AbortController` in `connectedCallback()`, pass `{ signal }` to every listener, and call `.abort()` in `disconnectedCallback()`. **Strictly ban** `addEventListener('x', this.fn.bind(this))` paired with `removeEventListener('x', this.fn)`. Guard idempotent re-mount and safe registration (`if (!customElements.get(tag)) customElements.define(tag, Cls)`).
- [ ] **Platform & A11y Guardrails:** **ban Customized Built-in Elements** (`{ extends: 'a' }` / `is="..."` — never shipped in Safari/WebKit). Never rebuild `<dialog>`, `[popover]`, or `<details>` as `<div id="modal">` or clickable `<span>` icons; preserve native focus trap, `Escape` dismissal, and focus restoration.
- [ ] **Attributes, Properties & Events:** use `observedAttributes` + `attributeChangedCallback` (`oldValue === newValue` guard) for primitive config; use JS properties for rich objects; dispatch typed `CustomEvent('sg:...', { bubbles: true, composed: true, detail })` across Shadow boundaries.

---

## 4. Modern CSS 2026 Architecture & Composited Motion

- [ ] **Cascade Layers (`@layer`):** declare explicit order `@layer reset, tokens, base, layout, components, utilities;` to eliminate specificity wars and `!important` escalation alongside `@shipglows/astro-ui` (`:where()`) and Tailwind v4.
- [ ] **Intrinsic Layout & Container Queries (`@container`):** size reusable cards/callouts/widgets against their parent slot (`container-type: inline-size` + `@container`), not viewport `@media`. Use intrinsic Grid (`repeat(auto-fit, minmax(min(100%, 18rem), 1fr))`) and `subgrid` for cross-card baseline alignment. **WCAG 2.2 1.3.2 / 2.4.3 rule:** never use CSS `order` or `*-reverse` to visually scramble interactive controls relative to DOM/Tab order.
- [ ] **Zero-JS State & Rendering Containment:** prefer `:has()` for parent styling (checked controls, open `<details>`, invalid fields) over JS class toggles; apply `content-visibility: auto` + realistic `contain-intrinsic-size` to long below-the-fold editorial/archive sections (verify anchor scroll heights & in-page find).
- [ ] **Composited Transitions & Top Layer:** **strictly ban `transition: all`** and layout-property animations (`top`/`left`/`width`/`height`/`margin`/`perspective`). Use `@starting-style` + `transition-behavior: allow-discrete` for 0-KB-JS `<dialog>`/`[popover]` transitions, always wrapped with `@media (prefers-reduced-motion: reduce)`.

---

## 5. Accessible Native HTML Forms & Progressive Enhancement

- [ ] **Explicit Labeling & Grouping:** every `<input>`, `<select>`, and `<textarea>` has a programmatic `<label for="id">` (NEVER drop `<label>` inside `<fieldset><legend>`, and never use `placeholder` as a label). Group related radios/checkboxes in `<fieldset><legend>` with generous clickable label hit areas (`>=24×24px` min, `44×44px` touch).
- [ ] **Natural Tab Order:** **strictly ban positive `tabindex` (`tabindex="1"`, `2`, ...)**; allow only `tabindex="0"` or `-1`.
- [ ] **Mobile Keyboards & Autofill:** set semantic `type` (`email`/`tel`/`url`/`search`), `inputmode` (`numeric`/`decimal`/`email`), and WCAG 1.3.5 / RGAA 11.13 `autocomplete` tokens (`name`, `email`, `organization`, `one-time-code`, `current-password`, `new-password`). Never block paste on password/OTP fields (WCAG 3.3.8).
- [ ] **Non-Premature, Multi-Error Accessible Validation:** style CSS **`:user-invalid` / `:user-valid`** (NEVER `:invalid`, which screams red on load!). Never signal errors by color alone (WCAG 1.4.1): pair icon + clear correction text linked via `aria-describedby` + `aria-invalid="true"`. Return **all** field errors together (Zod `.safeParse()`), move focus to a `role="alert" tabindex="-1"` summary on failed submit, and preserve user input (WCAG 3.3.7).
- [ ] **Progressive Enhancement & RGPD Art. 13:** `<form method="POST">` works with Astro Actions (`accept: 'form'`) before JS hydrates; zero PII in `GET` query strings; explicit unchecked opt-in only for optional marketing (never bundled with contact/service form), plus concise purpose/retention/rights notice.

---

## 6. SVG Engineering & Three.js / WebGL Practical Caps

- [ ] **SVG Geometry & Optimization:** always preserve `viewBox`, set explicit `width`/`height` (anti-CLS) + intentional `preserveAspectRatio`. On animated SVG child shapes, declare `transform-box: fill-box; transform-origin: center;`. Never ship fullscreen `feTurbulence` or icon fonts.
- [ ] **Inline vs Sprite vs `<img>` Matrix:** repeating UI icons → inline Astro component or `<symbol>` sprite; complex static illustrations → `<img src="...svg">` (cacheable, sandboxed, lean DOM); animated/theme-reactive vectors → bounded inline `<svg>` (audit >100–200 nodes or heavy `<filter>`).
- [ ] **SVG Accessibility (RGAA 1.1/1.2):** decorative SVGs carry `aria-hidden="true" focusable="false"`; meaningful standalone inline SVGs carry `role="img"` + `<title id="...">` + `aria-labelledby="..."` (+ optional `<desc>` for charts).
- [ ] **Three.js / WebGL Practical Caps (complements `interactive-3d-experience-contract.md`):** clamp `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))` (prevents 9× fill-rate cost on 3× phones); explicitly dispose geometries/materials/textures/renderer + `cancelAnimationFrame`; pause loops via `IntersectionObserver` / `visibilitychange`; wire `webglcontextlost` (`event.preventDefault()`) & `webglcontextrestored`; self-host Draco/KTX2 WASM only when payload savings justify decoder cost.

---

## 7. Concrete Before / After Examples

### 7.1 Layout Thrashing & INP Yielding
```ts
// BEFORE: forced sync layout per card + blocking loop
for (const card of cards) {
  const h = card.getBoundingClientRect().height;
  card.style.minHeight = `${Math.max(h, maxHeight)}px`;
}

// AFTER: single read pass + single rAF write commit (better: CSS Grid + subgrid!)
const heights = cards.map((c) => c.getBoundingClientRect().height);
const target = Math.max(...heights);
requestAnimationFrame(() => {
  for (const card of cards) card.style.setProperty("--card-min-h", `${target}px`);
});

async function yieldToMain(): Promise<void> {
  const sched = (globalThis as { scheduler?: { yield?: () => Promise<void> } }).scheduler;
  if (sched?.yield) return sched.yield();
  return new Promise((resolve) => setTimeout(resolve, 0));
}
```

### 7.2 Strict TypeScript: Discriminated Union + Branded ID + `AbortSignal`
```ts
// BEFORE: boolean bag, raw string ID, race-prone fetch, in-place mutation
interface State { loading: boolean; error?: string; items?: Item[]; }
async function load(id: string, items: Item[]) {
  const res = await fetch(`/api/items/${id}`);
  const data = await res.json(); // implicit any
  return items.sort((a, b) => a.rank - b.rank); // mutates caller!
}

// AFTER: Branded ID + closed state + Zod 4 boundary + pure sort + AbortSignal.any
declare const BrandSym: unique symbol;
type Brand<T, Name extends string> = T & { readonly [BrandSym]: Name };
export type ArticleId = Brand<string, "ArticleId">;

type LoadState<T> =
  | { readonly status: "idle" }
  | { readonly status: "loading" }
  | { readonly status: "ready"; readonly data: readonly T[] }
  | { readonly status: "error"; readonly message: string };

export const assertNever = (x: never): never => {
  throw new Error(`Unhandled variant: ${JSON.stringify(x)}`);
};

export const sortByRank = <T extends { readonly rank: number }>(items: readonly T[]): readonly T[] =>
  items.toSorted((a, b) => a.rank - b.rank);

export async function fetchItems(id: ArticleId, signal: AbortSignal): Promise<readonly Item[]> {
  const combined = AbortSignal.any([signal, AbortSignal.timeout(8_000)]);
  const res = await fetch(`/api/items/${encodeURIComponent(id)}`, { signal: combined });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return ItemListSchema.parse(await res.json());
}
```

### 7.3 Astro 7 Light-DOM Web Component (Fixes Course Leak & Safari Breakage)
```ts
// BEFORE: `{ extends: 'a' }` (broken in Safari) + fake `<div id="modal">` + `.bind(this)` leak
// AFTER: Light-DOM Custom Element progressively enhancing native <dialog>
class SgConfirmDialog extends HTMLElement {
  #ac: AbortController | null = null;
  connectedCallback(): void {
    this.#ac?.abort();
    this.#ac = new AbortController();
    const { signal } = this.#ac;
    const trigger = this.querySelector<HTMLButtonElement>("[data-dialog-open]");
    const dialog = this.querySelector<HTMLDialogElement>("dialog");
    if (!trigger || !dialog) return;
    trigger.addEventListener("click", () => dialog.showModal(), { signal });
    dialog.addEventListener("close", () => {
      if (dialog.returnValue === "confirm") {
        this.dispatchEvent(new CustomEvent("sg:confirm", { bubbles: true }));
      }
      trigger.focus(); // WCAG 2.4.3 focus restoration
    }, { signal });
  }
  disconnectedCallback(): void {
    this.#ac?.abort();
    this.#ac = null;
  }
}
if (!customElements.get("sg-confirm-dialog")) customElements.define("sg-confirm-dialog", SgConfirmDialog);
```

### 7.4 Modern CSS 2026 (`@layer`, `@container`, `:has()`, `:user-invalid`, `@starting-style`)
```css
/* BEFORE: viewport-coupled card, premature red error, transition: all */
.card { width: 33%; transition: all 0.3s ease; }
@media (max-width: 768px) { .card { width: 100%; } }
input:invalid { border-color: red; }

/* AFTER: layered, container-aware, compositor-only, reduced-motion safe */
@layer reset, tokens, base, components, utilities;
@layer components {
  .card-slot { container-type: inline-size; }
  @container (min-width: 28rem) {
    .card { display: grid; grid-template-columns: 10rem 1fr; }
  }
  .field:has(:user-invalid) .field-error { display: flex; }
  .field input:user-invalid { border-color: var(--sg-color-danger); }
  .article-section-deferred { content-visibility: auto; contain-intrinsic-size: auto 600px; }
  dialog[open] {
    opacity: 1; transform: translateY(0);
    transition: opacity 180ms ease-out, transform 180ms ease-out,
                overlay 180ms allow-discrete, display 180ms allow-discrete;
  }
  @starting-style { dialog[open] { opacity: 0; transform: translateY(8px); } }
  @media (prefers-reduced-motion: reduce) { dialog[open] { transition: none; transform: none; } }
}
```

### 7.5 Accessible Native HTML Form (EAA / RGAA 4.1 / WCAG 2.2 AA / RGPD 2026)
```html
<!-- BEFORE: positive tabindex, dropped <label>, no autocomplete, color-only red border -->
<fieldset><legend>Feedback</legend><textarea tabindex="1" required></textarea></fieldset>

<!-- AFTER: explicit label, semantic autocomplete, multi-error summary, RGPD notice, works without JS -->
<form method="POST" action={actions.contact} class="sg-form">
  <div id="form-errors" role="alert" tabindex="-1" hidden={!errors.length}>
    <ul>{errors.map((e) => <li><a href={`#${e.field}`}>{e.message}</a></li>)}</ul>
  </div>
  <fieldset>
    <legend>Vos coordonnées</legend>
    <label for="contact-email">Adresse e-mail <span aria-hidden="true">*</span></label>
    <input id="contact-email" name="email" type="email" inputmode="email" autocomplete="email" required
      aria-invalid={fieldErrors.email ? "true" : undefined}
      aria-describedby="contact-email-hint contact-email-err" />
    <p id="contact-email-hint">Utilisée uniquement pour vous répondre (conservation 12 mois).</p>
    <p id="contact-email-err" class="field-error" role="status">
      <svg aria-hidden="true" focusable="false" width="16" height="16" viewBox="0 0 24 24">...</svg>
      <span>{fieldErrors.email}</span>
    </p>
  </fieldset>
  <button type="submit">Envoyer</button>
</form>
```

---

## 8. Audit Grid, Gate Verdict & FR/EU 2026 Compliance

| Dimension | Pass Criterion | Evidence Level |
| --- | --- | --- |
| **JS Render / INP** | Zero read/write loops; single rAF batch; `scheduler.yield()`; `{ passive: true }`; `AbortController` | `static` + DevTools trace |
| **TypeScript Rigor** | `noUncheckedIndexedAccess`, `verbatimModuleSyntax`, `erasableSyntaxOnly`, discriminated unions + Branded IDs, Zod 4 at boundaries | `static` (`astro check` / `tsc`) |
| **Web Components** | Light DOM default; `AbortController` cleanup; zero `is="..."` / fake `<div role="dialog">` | `static` + `s start` |
| **Modern CSS 2026** | `@layer`, `@container`, DOM-matching Grid/`subgrid`, `:has()`, `:user-invalid`, `content-visibility: auto`, zero `transition: all` | `static` + `shipglows-ui-audit --live` |
| **Native HTML Forms** | `<label for>` + `<fieldset><legend>`, zero `tabindex > 0`, `autocomplete`, multi-error summary, POST progressive enhancement | `static` + keyboard/browser check |
| **SVG & 3D** | `viewBox` + dimensions, RGAA `aria-hidden`/`role="img"`, `transform-box: fill-box`, `dpr <= 2` + `dispose()` + `webglcontextlost` | `static` + rendered check |

**Gate Line (`report=agent`):**
```text
Web Craft Gate: <surface> · js_inp=<clear|issue> · ts_strict=<pass|partial|fail> · wc=<ok|na|issue> · css_2026=<pass|issue> · forms_a11y=<pass|na|issue> · svg_3d=<pass|na|issue> · verdict=<pass|partial|fail>
```
**User-Mode Mapping (`report=user`):** concise French summary of perceived speed, mobile comfort, keyboard/screen-reader accessibility, and error-handling clarity — zero technical jargon.

### FR/EU 2026 Legal Filters, Zero Dark Patterns & Health Brand Protection
- **EAA (Dir. EU 2019/882, in force June 2025) / EN 301 549 / WCAG 2.2 AA:** enforce **2.4.11 Focus Not Obscured** (`scroll-margin-top` matching sticky header), **2.5.8 Target Size ≥24×24px** (44×44 touch), **3.3.7 Redundant Entry** (keep values on error), **3.3.8 Accessible Auth** (never block paste), **1.4.13 Hover/Focus** (Esc/hoverable via native `popover`), **2.5.7 Dragging Movements** (single-pointer alternative).
- **RGAA 4.1 (France):** Criteria `11.1/11.5/11.10/11.13` (explicit `<label>`, `<fieldset><legend>`, `autocomplete`, correction hints), `12.8` (zero positive `tabindex`), `1.1/1.2` (SVG `aria-hidden` vs `role="img"` + `<title>`).
- **RGPD / CNIL 2026:** Art. 5 minimization (no hidden optional fields posed as required), zero PII in URL query strings, Art. 6/7/13 explicit unchecked marketing opt-in + purpose/retention notice, zero dark patterns (no confirmshaming, no pre-checked boxes, no fake disabled close buttons).
- **Sensitive Health / Addiction Surfaces (`Claiire`, `NoCocaine`):** zero third-party analytics/pixels/remote Google Fonts on sensitive routes (`Referrer-Policy: no-referrer`), calm non-flashing transitions (`prefers-reduced-motion` honored strictly), crisp readable form errors with zero anxiety/guilt framing, immediate accessible emergency/help links without login or JS.
- **Commercial Copy Lock:** any single-word change to visible commercial copy requires Diane's explicit Before/After prompt (`conversion-pages-and-copy-approval-doctrine.md`).

### Pressure Scenarios
- `WEB-001` (Premature red form & missing label): form uses `:invalid` + `<legend>` without `<label>` + `tabindex="1"`. Block; replace with `:user-invalid`, explicit `<label for>`, natural tab order.
- `WEB-002` (Safari-breaking Web Component): custom element uses `{ extends: 'button' }` and `.bind(this)` listener. Block; switch to Light-DOM wrapper + `AbortController`.
- `WEB-003` (Layout thrashing loop): script reads `offsetHeight` and writes `style.height` inside a loop over cards. Block; replace with CSS `subgrid` or single-rAF read/write batching.
- `WEB-004` (Commercial CTA edited during a11y fix): developer changes button wording inside a pricing form to "make it clearer". Pause and ask Diane with exact Before/After wording first.
