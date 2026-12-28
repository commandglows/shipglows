---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-28"
status: active
source_skill: 010-sg-technical
scope: chrome-extensions-mv3-and-vue3-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/references/webextension-api-contract.md
  - skills/references/browser-extension-lab.md
  - skills/references/preferred-stacks.md
  - skills/010-sg-technical/references/performance-audit-playbook.md
  - skills/references/operator-roles/vue-specialist.md
  - skills/references/obsidian-plugin-workflow.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
depends_on:
  - artifact: skills/references/webextension-api-contract.md
    artifact_version: "1.3.0"
    required_status: draft
  - artifact: skills/references/preferred-stacks.md
    artifact_version: "1.7.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-27: Forensic audit of Extensions Chrome (all manifests, JS, locales, SRTs), 26 Vue & Nuxt directories (Lachlan Miller Vue 3, Gmail Clone Vue 3, FM Intro Vue 3, Vue Mastery, Advanced Vue.js, VueSchool Dynamic Forms), plus rejection/concept-only audit of 25 React dirs and 1 corrupt Svelte archive."
next_review: "2027-06-27"
next_step: "Merge conditionally into webextension-api-contract.md, performance-audit-playbook.md Phase 3.4, and vue-specialist.md per 99-integration-manifest.md."
---

# Browser Extensions (MV3 + WXT 0.21.x) & Vue 3.5 Reactive UI Playbook

Direct conditional leaf; it loads no sibling leaves.

## Purpose & Activation Gate

Load this leaf when building, auditing, or refactoring:
- browser extensions (`ext/` — **WXT 0.21.x + strict TypeScript + pnpm + Manifest V3**, distinct `dist/chrome` and `dist/firefox` targets, framework-free background worker);
- **Vue 3.5** reactive UIs (`<script setup lang="ts">`) inside Tauri desktop webviews, rich browser-extension UIs, Obsidian plugins, or authorized Astro islands.

**Hard portfolio ban:** ZERO Manifest V2, ZERO Vue 2 / Options-only / Mixins / Filters / Vuex / Nuxt 2, ZERO Chrome Web Store Payments, ZERO React / Redux / Gatsby / React Native / Svelte / RxJS / Firebase Auth.

> [!IMPORTANT]
> **Règle impérative de Diane (zéro réécriture silencieuse) :** tout texte commercial visible dans une fiche Chrome Web Store / Firefox AMO, une bannière d'offre in-extension ou une vue d'abonnement Vue/Tauri — **même un seul mot modifié** — exige la validation explicite de Diane par prompt intégré (Avant / Après exact) avant toute édition (`skills/references/conversion-pages-and-copy-approval-doctrine.md`).

---

## 1. MV2 → MV3 (+ WXT 0.21.x) Anti-Pattern Ban Table

| Area | ❌ Obsolete / Broken Pattern (BAN) | ✅ ShipGlows 2026 Standard (MV3 + WXT 0.21.x) |
| --- | --- | --- |
| **Manifest & Action** | `"manifest_version": 2`, `"browser_action"` / `"page_action"` | `"manifest_version": 3`, `"action"` (`browser.action`); WXT emits distinct `dist/chrome` & `dist/firefox`. |
| **Background Runtime** | Persistent page, global `let cache = {}`, `setTimeout`/`setInterval` for scheduled tasks | Ephemeral SW (Chromium) / event page (Firefox); register ALL listeners synchronously at top level; persist state in `storage.session`/`storage.local`; use `chrome.alarms` (≥30s floor). |
| **Background DOM** | `alert()`, `confirm()`, `window`, `document`, `DOMParser`, audio/clipboard in SW | `chrome.notifications`, `chrome.sidePanel` (Chromium) / `sidebar_action` (Firefox), or bounded `chrome.offscreen` (Chromium only, capability-checked + closed after use). |
| **Cross-Origin Network** | `XMLHttpRequest` (or sync XHR!) inside content scripts | `fetch()` + `AbortController` + timeout executed in background SW (via `host_permissions`), bridged by validated typed messages. |
| **Dynamic Injection** | `chrome.tabs.executeScript` / `insertCSS`, raw `<script>` injection | `chrome.scripting.executeScript` / `insertCSS` with explicit `target: { tabId, frameIds }` & `world: 'ISOLATED'` (`'MAIN'` only for bounded interop + validated `postMessage`). |
| **Network Rules** | `webRequestBlocking` | `chrome.declarativeNetRequest` static/dynamic/session rulesets (respect rule quotas). |
| **Permissions** | Host URLs inside `"permissions"`, `"<all_urls>"`, broad `"tabs"` just to message active tab | Separate `"host_permissions"` / `"optional_host_permissions"`; prefer `"activeTab"` on user gesture; degrade cleanly on denial/revocation. |
| **Message Passing** | Untyped `onMessage`, **`async` listener on raw Chrome API**, unvalidated `sender`, unguarded `tabs.sendMessage(tabs[0].id)` | Discriminated-union typed protocol + runtime schema validation + `sender.id === chrome.runtime.id` & origin/tab checks; WXT/Promise bridge or sync `return true` with `try/finally`; guard `"Extension context invalidated"`. |
| **Content-Script UI** | `window.onload = ...`, light-DOM `querySelector('#end').prepend(...)`, un-scoped CSS | WXT `createShadowRootUi` (Shadow DOM isolation + tokens), idempotent mount guard, `ctx.onInvalidated` teardown, SPA observer (`wxt:locationchange` / `MutationObserver`). |
| **Storage & Secrets** | Tokens in `storage.local`/`sync`, concurrent read-modify-write overwrites | Auth/session tokens strictly in `storage.session` (`TRUSTED_CONTEXTS` so content scripts cannot read them); serialized write queue in SW; versioned `onInstalled` migrations; respect quotas (`sync`: 100 KB / 8 KB/key / 120 writes/min; `local`: 10 MB). |
| **Remote Code & Payments** | Remote JS/WASM (`gtag.js`, CDN), `eval`/`new Function`, CWS Google Payments | Zero remote executable code (`script-src 'self'`); monetization strictly via **Stripe Managed Payments + Clerk + Convex server-verified entitlements**. |

---

## 2. MV3 + WXT 0.21.x Architecture Checklist

- [ ] **WXT config:** strict TypeScript, `webExt: { disabled: true }` (so `s extension-lab` owns disposable profiles), explicit `dist/chrome` and `dist/firefox` builds, framework-free background worker.
- [ ] **Ephemeral SW discipline:** every `onInstalled`, `onMessage`, `onAlarm`, `action.onClicked`, and `contextMenus.onClicked` listener registered synchronously at module evaluation; cold-start rehydration from storage is idempotent.
- [ ] **Storage area discipline:** `storage.session` (volatile trusted runtime/tokens, RAM-only) vs `storage.local` (persistent non-secret ≤10 MB, unencrypted on disk) vs `storage.sync` (tiny user preferences ≤100 KB / ≤8 KB/key, debounced writes). Serialize read-modify-write through one SW owner (or WXT `storage.defineItem` atomic updater). Migrate `schemaVersion` deterministically inside `onInstalled` (`reason === 'update'`).
- [ ] **Messaging trust boundary:** content script treated as **semi-trusted** (host page can tamper DOM & `window.postMessage`). Never mark a raw `chrome.runtime.onMessage` listener `async` (Promise return does not reliably hold `sendResponse` open). Guard closed tabs, restricted origins (`chrome://`, `edge://`, `about:`, `chromewebstore.google.com`, `addons.mozilla.org`), and `"Extension context invalidated"`.
- [ ] **Cross-browser parity:** Firefox MV3 declares `browser_specific_settings.gecko.id`, uses `sidebar_action` instead of Chromium `chrome.sidePanel`, and **lacks `chrome.offscreen`** (capability-check before use; never silently fall back to hidden tabs or cloud workarounds).
- [ ] **Localization:** `_locales/<locale>/messages.json` + `default_locale` for `__MSG_*__` and `i18n.getMessage()` with key parity across locales.
- [ ] **Host proof:** run `s extension-inspect` then `s extension-lab -Browser <Chromium|Edge|Vivaldi|Firefox> -Headless` with disposable profiles; Chromium evidence never proves Firefox parity.

---

## 3. Vue 3.5 Reactivity, Cleanup & Performance Checklist

Applies to **Tauri desktop webviews, rich WXT extension UIs, Obsidian plugins, and authorized Astro islands** (expands `performance-audit-playbook.md` Phase 3.4):

- [ ] **Reactivity integrity:** default to `ref()` over `reactive()`; never destructure `reactive()` without `toRefs()`/`storeToRefs()`. Always pass getter functions (`() => state.prop`, `() => prop`) to `watch()` (including Vue 3.5 reactive props destructure — remember `watch(reactiveObj)` returns identical `newVal === oldVal` references!). Normalize composable inputs with `toValue()`.
- [ ] **Shallow & non-reactive boundaries:** wrap large read-only datasets, dynamic SFC definitions (`<component :is>`), and Chart/Canvas/Editor/Obsidian instances in `shallowRef()` or `markRaw()` (avoids expensive recursive `Proxy` wrapping); use `triggerRef()` only for explicit batched mutations.
- [ ] **5-Tier State Ownership & Anti-Singleton Leak:** keep Server/Backend, Local UI, Session/Auth, Async-Flight (`idle|loading|success|error`), and URL/Navigation state separate. **NEVER hoist mutable `ref`/`reactive` to module top-level** in Astro SSR islands, multi-leaf Obsidian plugins, or multi-tab extension content scripts (scope per-instance, via `provide`/`inject`, or per-app Pinia/store).
- [ ] **Composable contract:** prefix `use<Feature>()`; return a **named object of refs** (`{ data, status, error, refresh }`), never positional tuples or raw `reactive()`; extract pure validation/formatting/state machines into framework-free `.ts` modules testable without DOM mount.
- [ ] **Deterministic teardown & async cancellation:** every `window`/`document` listener, `chrome.storage.onChanged`, Tauri `listen()`, `MutationObserver`, `ResizeObserver`, and timer MUST unregister in `onBeforeUnmount` / `onScopeDispose`. Group dynamically created watchers in `effectScope()` for single-call `.stop()` on Obsidian leaf close or Shadow DOM invalidation. Cancel stale async fetches/IPC inside watchers via Vue 3.5 **`onWatcherCleanup(() => controller.abort())`**.
- [ ] **4-Mode Native Async Concurrency (zero RxJS dependency):**
  - *Cancel-previous* (`AbortController` / `onWatcherCleanup`) for search, typeahead, filter, and route-param fetches.
  - *Sequential queue* for ordered storage/draft writes.
  - *Drop-while-busy* lock for form submit, payment, and mutating IPC buttons.
  - *Bounded parallel* (`Promise.all` with cap) for independent reads — plus explicit **debounce + distinct-value check** (inputs) vs **throttle / rAF** (scroll/resize/IPC events).
- [ ] **Render, `<KeepAlive>` & Cold-Open Perf:** use `computed()` instead of heavy methods in templates; never mix `v-if` + `v-for` on one node; use stable unique `:key` (never index key on mutable/filtered lists); apply `v-memo` on dense rows and `v-once` on static subtrees; virtualize lists > ~100 rows; lazy-load heavy views via `defineAsyncComponent`; bound `<KeepAlive :max="N">` and pause/resume polling & observers in `onDeactivated` / `onActivated`. Target extension popup/sidePanel cold open `<150 ms`; verify zero detached DOM/listener growth across mount/unmount cycles.
- [ ] **Zero Vue 3 / MV3 AI Code Slop:** reject `watch()`/`watchEffect()` mirroring derived state instead of `computed()`, reactive destructuring without `toRefs()`/`storeToRefs()`, empty `catch {}` or `log_and_swallow` hiding extension message/storage errors, `useless_catch_rethrow`, internal wildcard `export *` barrels, and elision/echo comment theater.

---

## 4. Concrete Before / After Examples

### 4.1 MV2 Extension Pattern vs Hardened MV3 + WXT 0.21.x
```ts
// BEFORE (MV2 anti-patterns: async onMessage bug, no sender check, light-DOM double inject, storage.local token)
chrome.runtime.onMessage.addListener(async (msg, sender, sendResponse) => {
  const { token } = await chrome.storage.local.get("token"); // unencrypted + readable if shared!
  const res = await fetch(msg.url, { headers: { Authorization: `Bearer ${token}` } }); // SSRF/open proxy!
  sendResponse(await res.json()); // breaks port timing in native Chrome API!
});

// AFTER (MV3 + WXT: discriminated union, sender check, allowlisted URL, session storage, sync true + try/finally)
type ExtRequest = { readonly type: "FETCH_SUMMARY"; readonly version: 1; readonly itemId: string };

function isAllowedSender(sender: chrome.runtime.MessageSender): boolean {
  return sender.id === chrome.runtime.id;
}

chrome.runtime.onMessage.addListener((raw: unknown, sender, sendResponse) => {
  if (!isAllowedSender(sender)) return false;
  const parsed = ExtRequestSchema.safeParse(raw);
  if (!parsed.success) {
    sendResponse({ ok: false, code: "INVALID_MESSAGE" });
    return false;
  }
  (async () => {
    try {
      const { sessionToken } = await chrome.storage.session.get("sessionToken"); // TRUSTED_CONTEXTS only
      if (typeof sessionToken !== "string") {
        sendResponse({ ok: false, code: "UNAUTHENTICATED" });
        return;
      }
      const res = await fetch(
        `https://api.example-trusted-host.com/v1/items/${encodeURIComponent(parsed.data.itemId)}`,
        { headers: { Authorization: `Bearer ${sessionToken}` }, signal: AbortSignal.timeout(8_000) },
      );
      if (!res.ok) { sendResponse({ ok: false, code: `HTTP_${res.status}` }); return; }
      sendResponse({ ok: true, data: await res.json() });
    } catch {
      sendResponse({ ok: false, code: "NETWORK_ERROR" });
    }
  })();
  return true; // synchronously keeps sendResponse port open
});
```

### 4.2 Leaky Vue 3 Composable vs Scoped, Cancellable, Teardown-Safe Vue 3.5
```ts
// BEFORE: module-level singleton leak across Obsidian leaves/tabs + stacked keydown leak + race + deep Proxy
const items = ref<BigItem[]>([]); // LEAK across instances & SSR!
export function useSearch(query: { value: string }) {
  window.addEventListener("keydown", onKey); // LEAK on every remount!
  watch(query, async (q) => {
    items.value = await api.search(q); // stale race overwrites newer result!
  });
  return [items]; // positional tuple
}

// AFTER: instance-scoped shallowRef, AbortController via onWatcherCleanup, guaranteed teardown, named return
import { shallowRef, ref, watch, toValue, onMounted, onBeforeUnmount, onWatcherCleanup, type MaybeRefOrGetter } from "vue";

export function useSearch(query: MaybeRefOrGetter<string>, onEscape: () => void) {
  const items = shallowRef<readonly BigItem[]>([]); // no deep Proxy on large read-only dataset
  const status = ref<"idle" | "loading" | "ready" | "error">("idle");
  const error = ref<string | null>(null);

  const handleKey = (e: KeyboardEvent) => { if (e.key === "Escape") onEscape(); };
  onMounted(() => window.addEventListener("keydown", handleKey));
  onBeforeUnmount(() => window.removeEventListener("keydown", handleKey));

  watch(() => toValue(query), async (q) => {
    const controller = new AbortController();
    onWatcherCleanup(() => controller.abort()); // Vue 3.5: cancels previous in-flight request!
    if (!q.trim()) { items.value = []; status.value = "idle"; error.value = null; return; }
    status.value = "loading"; error.value = null;
    try {
      items.value = await api.search(q, { signal: controller.signal });
      status.value = "ready";
    } catch (err) {
      if (controller.signal.aborted) return;
      error.value = err instanceof Error ? err.message : "Erreur de recherche";
      status.value = "error";
    }
  });

  return { items, status, error };
}
```

---

## 5. Audit Grid, Gate Verdict & CWS / AMO / EU RGPD / DSA 2026 Compliance

| Dimension | Pass Criterion | Proof Surface |
| --- | --- | --- |
| **MV3 & WXT 0.21.x** | Zero MV2 keys/APIs, `webExt.disabled: true`, distinct `dist/chrome` & `dist/firefox`, framework-free SW | `s extension-inspect` + static manifest diff |
| **Storage & Trust** | Tokens in `storage.session` (`TRUSTED_CONTEXTS`), serialized writes, `onInstalled` migration, sender+schema validation, no open-proxy fetch | Unit tests + `s extension-lab` |
| **Shadow DOM & Cross-Browser** | `createShadowRootUi` + `onInvalidated`, SPA observer, Firefox `gecko.id` & `sidebar_action`, `offscreen` capability check | `s extension-lab -Browser Chromium\|Firefox` |
| **Vue 3.5 Reactivity & Leaks** | `ref()` default, `shallowRef`/`markRaw`, zero module-level mutable refs, `onScopeDispose`/`onWatcherCleanup`, bounded `<KeepAlive :max>` | Unit tests + repeated mount/unmount memory check |
| **Store / EU Legal 2026** | Single Purpose, Limited Use, Privacy Policy URL, **EU DSA Trader Status**, Firefox `data_collection_permissions` + reproducible source zip, Stripe+Clerk+Convex billing | Store submission checklist |

**Gate Line (`report=agent`):**
```text
Extension & Vue 3 Gate: <surface> · mv3_wxt=<pass|na|fail> · storage_msg=<pass|na|fail> · vue3_lifecycle=<pass|na|fail> · store_eu_dsa=<pass|na|partial> · sensitive_domains=<excluded|blocked> · verdict=<pass|partial|fail>
```
**User-Mode Mapping (`report=user`):** explain plainly whether the extension respects browser privacy, works smoothly across Chrome and Firefox without leaking memory or personal data, and stays compliant with 2026 store and European rules.

### CWS, Firefox AMO, EU RGPD / DSA 2026 & Sensitive-Domain Guardrails
- **CWS Single Purpose & Limited Use:** one narrow product purpose; written justification per permission; accurate Privacy Practices tab; active HTTPS Privacy Policy URL matching actual behavior; zero data resale or hidden scraping. Plan days–weeks for review of broad hosts/`scripting`/`tabs`.
- **EU Digital Services Act (DSA, Trader Status):** verified trader contact/address disclosure for monetized/professional extensions distributed in the EU on CWS & AMO.
- **Firefox AMO 2026:** declare `browser_specific_settings.gecko.id`, complete **`data_collection_permissions`** manifest consent key, and package **unminified source code + exact reproducible `pnpm`/WXT build instructions**.
- **Sensitive-Domain Exclusion (`Claiire`, `NoCocaine`, banking, auth):** exclude banking/payment portals, healthcare/crisis domains, government/tax sites, password managers, and third-party SSO/2FA pages from automatic content-script injection; require explicit user gesture (`activeTab` / opt-in `optional_host_permissions`). Zero dark-pattern install prompts, zero affiliate hijack, zero hidden telemetry.
- **Commercial Copy Lock:** store listing descriptions, paywall copy, and offer banners require Diane's explicit Before/After validation prompt before changing even one word (`conversion-pages-and-copy-approval-doctrine.md`).

### Pressure Scenarios
- `EXT-001` (Token in `storage.local` + open fetch proxy): content script sends arbitrary URL to SW reading token from `storage.local`. Hard block; move token to `storage.session` (`TRUSTED_CONTEXTS`) and allowlist origin in SW.
- `EXT-002` (Firefox `chrome.offscreen` assumption): agent assumes Chromium `offscreen` works on Firefox MV3. Block; require capability check + explicit fallback/scope gap.
- `VUE-001` (Module-level `ref` in Obsidian / Astro SSR): state leaks across leaves/requests. Block; scope state inside composable or per-app Pinia.
- `VUE-002` (Missing `onWatcherCleanup` on search input): fast typing lets an older response overwrite newer results. Block; abort stale request via `onWatcherCleanup`.
- `EXT-003` (Default `<all_urls>` touching health/banking sites): violates CWS/AMO least privilege and sensitive-domain ethics. Hard block; switch to `activeTab` or opt-in `optional_host_permissions`.
