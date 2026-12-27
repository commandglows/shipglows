---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 107-sg-test
scope: testing-invariants-e2e-qa-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/001-sg-build/references/build-delivery-route.md
  - skills/107-sg-test/SKILL.md
  - skills/107-sg-test/references/qa-scenario-and-prompt.md
  - skills/107-sg-test/references/qa-records-and-routing.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/zombies-edge-case-heuristic.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/bug-validation-gate.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
depends_on:
  - artifact: skills/references/zombies-edge-case-heuristic.md
    artifact_version: "1.1.0"
    required_status: active
  - artifact: skills/references/executable-invariants-and-property-testing.md
    artifact_version: "1.2.0"
    required_status: active
  - artifact: skills/references/code-and-test-tidy-playbook.md
    artifact_version: "1.1.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-27: Distilled from WebdriverIO (13 SRTs, modernized to Playwright), Python Microservices Ch. 3, Complete Node.js Course Ch. 12–13, Clean Coding testability VTTs, Vue 3/Mastery manifests, plus 35 ShipGlows verification docs & 3 2026 explorations (Appetize/E2B remote devices, parallel-search-evals, Blacksmith Proof)."
next_review: "2027-06-27"
next_step: "Attach as skills/references/testing-strategy-and-e2e-playbook.md and merge compact addenda into ZOMBIES, PBT, Tidy & 107-sg-test per 99-integration-manifest.md."
---

# Testing Strategy, Playwright E2E, Formal ZOMBIES, Mutation/Contract Testing & Exploratory QA Playbook

Direct conditional leaf; it loads no sibling leaves.

## Purpose & Activation Gate

Load this leaf when:
- planning or auditing automated tests across any ShipGlows surface (`001-sg-build`, `010-sg-technical`, `103-sg-verify`);
- authoring Playwright E2E, contract tests, fault-injection tests, or mutation-testing checks;
- diagnosing intermittent flaky tests (`code-and-test-tidy-playbook.md`);
- running solo-founder **exploratory manual QA** (`107-sg-test --explore`).

**Zero-check rule:** NEVER add or run tests for pure content-only Markdown/copy edits (`astro-site-playbook.md` Rule 4). **Reject** obsolete WDIO v5 sync/Fibers, Selenium v3, Protractor, Enzyme, Karma, PhantomJS, Mocha+Chai `should`, Java Allure CLI, `browser.pause`, brittle XPath/`nth-child` selectors, 100% coverage vanity metrics, and testing private methods.

> [!IMPORTANT]
> **Règle impérative de Diane (zéro réécriture silencieuse) :** si un test QA ou un audit d'accessibilité suggère d'améliorer ne serait-ce **qu'un seul mot d'un texte commercial visible** (titres, accroches, CTA, pages tarifs, FAQ objections, emails de vente), présenter l'Avant / Après exact à Diane par prompt intégré avant toute modification (`skills/references/conversion-pages-and-copy-approval-doctrine.md`).

---

## 1. Risk-Based Test Trophy & Cross-Surface Proof Matrix (`001-sg-build`)

*Never install test dependencies unasked. Shape follows risk, not arbitrary quotas. CI remains strictly manual.*

| Surface | L0 Static & Schema | L1 Pure Unit + Laws/PBT | L2 Integration & Contract | L3 Narrow E2E / A11y / Visual | L4 Manual / Exploratory (`107-sg-test`) |
| --- | --- | --- | --- | --- | --- |
| **Flutter (`app/`)** | `flutter analyze`, `dart format`, sealed states, ARB `fr`/`en` parity | `package:test` pure domain, `package:clock`, seeded fuzz/laws | `NativeDatabase.memory()`, `ProviderContainer.test` with `implements` fakes, shared JSON contracts | Widget tests (`find.bySemanticsLabel`, `getRect`, contrast math, Ahem + pinned real-font goldens) | `s start` P1; exploratory charter; remote P3 (`Appetize` iOS/Android, `E2B` Linux) / physical device for audio/Doze |
| **Astro (`site/`)** | `astro check`, Zod `content.config.ts`, `stack scan` *(ZERO on content-only!)* | Vitest pure helpers (i18n/hreflang, pricing, canonicalizers) | Vitest `getViteConfig()` + `experimental_AstroContainer` + Astro Action Zod/422/auth | Playwright (semantic locators, `@axe-core/playwright` WCAG 2.2 AA, `client:interact`, no-JS fallback, `shipglows-ui-audit --live`) | `s start` P1 + hosted Preview (CSP, CWV median≥3, consent, forms) |
| **Convex (`backend/`)** | `convex typecheck`, `no-time-or-random-in-queries`, `security_pattern_probe.py` | Pure domain separated from `ctx.db` + laws | `convex-test` (atomicity, two-account isolation, Svix/Stripe signature + replay idempotence) | Dual-mode HTTP contract test (`TARGET_BASE_URL`) | `109-sg-auth-debug` + `405-sg-prod` read-only logs |
| **Python / FastAPI / Tools** | `ruff check`, `pyright`/`mypy`, `py_compile`, `requires-python`, `security_pattern_probe.py` | `unittest`/`pytest` + `random.Random(seed)` (or `hypothesis` if installed) | `ASGITransport` / `TestClient` (422, two-account isolation, path escape, `--` injection, dual-mode URL) | CLI smoke on disposable temp dir + OpenAPI parity | `107-sg-test` / `405-sg-prod` hosted jobs; clean temp outputs |
| **WXT MV3 (`ext/`)** | Strict TS, manifest least-privilege diff | Pure message-schema & origin/sender validators | SW wake/sleep persistence, storage quota/failure recovery, VTU v2 component tests | `s extension-inspect` + `s extension-lab -Browser <Chromium\|Edge\|Vivaldi\|Firefox> -Headless` | `107-sg-test` interactive window (real sites, grant/revoke, natural suspension) |
| **Obsidian Plugin** | Strict TS, lifecycle cleanup, mobile vs `isDesktopOnly` | Pure note/markdown parsers (untrusted XSS fuzz) | Fake Vault/App adapter + Vue 3.5 unmount cleanup | `s obsidian-lab` on disposable vault/profile | `107-sg-test` desktop/mobile host (never personal vault) |
| **AI / LLM / RAG** | Prompt-injection boundary & tool annotations | Deterministic schema/citation/refusal validators | Cross-tenant RAG isolation + injected-doc tool denial | Fixed-budget offline eval (`dev` vs `golden_heldout`, `pass^k`, cost cap) | `107-sg-test` human review of grounding, tone, safety |

---

## 2. Automated Playwright E2E Authoring & Determinism Standard

- [ ] **Semantic locator hierarchy:** `getByRole()` / `getByLabel()` / `getByText()` → `data-testid` fallback only when no semantic hook exists. **Ban** CSS structure selectors, XPath, and positional `nth-child`.
- [ ] **Web-first auto-wait only:** `await expect(el).toBeVisible()`; **zero** `waitForTimeout()` / `browser.pause()` / sleep waits.
- [ ] **Zero assertions inside reusable POM / helper actions:** action helpers navigate/act only; assertions stay in test bodies (prevents one copy tweak breaking 99 tests).
- [ ] **Clock & network determinism:** pin time via `page.clock.install(...)`; stub/fault external APIs via `page.route(...)`. Never depend on live third-party CDNs or fonts.
- [ ] **Auth shortcut & deep links:** reuse `.gitignore`d `storageState` (or sandbox API seeding) instead of clicking through login UI in every test; jump directly to target routes.
- [ ] **Automated WCAG 2.2 AA & web visual baselines:** run `@axe-core/playwright` (`['wcag2a','wcag2aa','wcag22aa']`) on key settled views; disable animations (`animations: 'disabled'`) for visual snapshots and rebaseline deliberately with before/after review.
- [ ] **Trace redaction:** keep Playwright traces/HTML reports as disposable artifacts; redact cookies, JWTs, headers, and PII before copying any artifact into `test-evidence/BUG-ID/`.

---

## 3. Formal Edge-Case Design Pack (Operationalizing ZOMBIES)

Complements `zombies-edge-case-heuristic.md` on non-trivial behaviors:

1. **3-Point Boundary Value Analysis (operationalizes `B`):** for every numeric, length, date, quota, or pagination limit `[min, max]`, test `min-1, min, min+1, max-1, max, max+1` (plus `0`, `-1`, `NaN`/`Infinity`).
   - *Temporal:* UTC midnight rollover, Europe/Paris DST (23h & 25h days), Feb 28/29 leap year, `Jan 31 + 1 month`.
   - *Text/Locale:* `""`, `"   "`, French accents/ligatures/apostrophes (`l'œuf`, `ça`, U+202F), multi-codepoint emoji (`👨‍👩‍👧‍👦`), RTL, French decimal comma (`12,50`), CSV/HTML/SQL prefixes (`=CMD()`, `<script>`).
2. **Equivalence Partitioning (EP):** split input domains into disjoint valid/invalid classes and run **one parameterized representative per partition** (extra cases strictly at boundaries).
3. **Pairwise / 2-Way Combinatorial Reduction (operationalizes `M`):** when `>= 3` orthogonal axes multiply (e.g., `Auth × Locale × Theme × Viewport` = 32 combos), cover every singleton in unit tests and run a **pairwise covering set** (~8–12 E2E cases) plus highest-risk combos (`expired trial + sensitive route + 390px + 200% zoom`).
4. **Explicit Invalid State-Transition Matrix (operationalizes `I` + `E`):** tabulate `(State × Event) -> Next State` and assert **forbidden transitions** fail cleanly (`CANCELLED + refund -> 409`, `PROCESSED_RETURN + return_again -> idempotent/400`, `EXPIRED_TRIAL + restart_#3 -> denied`).

---

## 4. Mutation-Testing Mindset, Contract Testing & Test-Double Hierarchy

### 4.1 Surviving-Mutant Audit (6 High-Yield Mutant Operators)
On critical files (auth/ownership, billing/entitlements, money/units, parsers, state machines, migrations), verify assertions kill these 6 mutations:
1. **Boundary flip:** `<` ↔ `<=`, `>` ↔ `>=`, `n` ↔ `n-1`.
2. **Logical flip:** `&&` ↔ `||`, removed `!`.
3. **Auth/guard deletion:** removing ownership, webhook signature, or `email_verified` guard MUST turn tests red.
4. **Arithmetic/rounding flip:** `+` ↔ `-`, `floor` ↔ `round`, currency exponent drift.
5. **Early empty fallback:** replacing computed output with `null`/`[]`/`0`/`true` (exposes vacuously-true tests).
6. **Async/transaction drop:** removing `await` or splitting atomic check-then-write.

*Proportional tooling (never install unasked):* `Stryker` (TS/JS), `mutmut` (Python), `cargo-mutants` (Rust), or manual 1-line sabotage verification during `103-sg-verify`.

### 4.2 Contract Testing, Dual-Mode Functional Tests & 5-Tier Test-Double Hierarchy
- **Anti-Mock-Drift Shared Fixtures:** store canonical JSON payloads (valid, edge, typed error envelopes) alongside `packages/contracts/` or Zod/Pydantic/OpenAPI 3.1 schemas. Run the **same fixtures** against BOTH producer (Convex/FastAPI/Astro Action) and consumer (Flutter/Astro/MV3).
- **Dual-Mode Functional Tests:** parameterize HTTP contract suites with optional `TARGET_BASE_URL` (local in-process `ASGITransport`/`convex-test` by default; exact same non-destructive checks against live Preview when set).
- **5-Tier Test-Double Hierarchy:** (1) Real pure code / in-memory DB (`NativeDatabase.memory()`, `convex-test`, SQLite `:memory:`) → (2) Explicit `implements`/`Protocol` Fake → (3) Stub (clock/RNG/HTTP fault) → (4) Spy (side-effect audit alongside state checks) → (5) Mock (`vi.mock`/`@patch`, last resort for external I/O or faults only). **Over-Mocking Trigger:** `>= 3` mocks or call-order assertions exceeding observable state ⇒ replace with a narrow integration/contract test.

### 4.3 Network Fault, Offline & Chaos Matrix
- **Transport:** offline drop mid-submit, `503`/`429` + `Retry-After`, socket timeout, malformed HTML `502`.
- **Replay/User:** rapid double-click, reload mid-flight, Back after mutation, duplicate Stripe/Clerk webhook (idempotency key).
- **Auth/Session:** expired JWT mid-edit (**user input preserved!**), revoked session across tabs, Android Keystore error (fail closed).
- **MV3/Offline:** SW kill-and-wake mid-task, offline queued write reconciled with newer server state.

---

## 5. Flaky-Test Root-Cause Taxonomy (`F1..F7`) & Quarantine Gate

Expands `code-and-test-tidy-playbook.md` Track B beyond sleep timers:

| Class | Root Cause | Deterministic Fix (`stabilize`) |
| --- | --- | --- |
| `F1_CLOCK_TZ_LOCALE` | Ambient `Date.now()` / DST / local locale | Inject `Clock` / `page.clock` / `useFakeTimers` / `fakeAsync` (UTC pinned) |
| `F2_SHARED_STATE_ORDER` | Shared DB/storage/globals or order coupling | Isolated per-test fixture + teardown; prove with `--shuffle` |
| `F3_ASYNC_RACE_WAIT` | Real sleep, `pumpAndSettle` on infinite spinner, hydration race | Web-first auto-wait, explicit readiness condition, fake scheduler |
| `F4_UNSEEDED_RANDOM_ORDER` | Unseeded RNG, SQL missing `ORDER BY`, hash-set order | Pinned PRNG `seed`, explicit `ORDER BY` / sort tiebreaker |
| `F5_ENV_PORT_HANDLE_LEAK` | Hardcoded port, unclosed handle/browser on Windows | Ephemeral port / `s` session hygiene, `afterEach`/`addTearDown` |
| `F6_LIVE_EXTERNAL_NET` | Test hits live API/CDN/Google Fonts/real email | Local stub/fake/recorded fixture; block unexpected outbound HTTP |
| `F7_ANIMATION_LAYOUT_SHIFT` | Snapshot/click races CSS transition, font swap, image load | `animations: 'disabled'`, `loadAppFonts()`, await stable layout |

**Quarantine & Burn-In Gate:** **never rerun-until-green** and never silence with untracked `.skip`. Reproduce with `--repeat-each=10` / `--shuffle`, classify `F1..F7`, stabilize immediately or track a `BUG-ID` with max 1-milestone quarantine.

---

## 6. Exploratory Manual QA Charter Protocol (`107-sg-test --explore`)

Add alongside Checklist-First mode in `skills/107-sg-test/references/qa-scenario-and-prompt.md` (10–15 min solo-founder time-box, French-first):

```text
## Session exploratoire QA : <parcours ou surface>
Environnement : <local | preview | prod (lecture seule) | appareil>
Durée cible : 10–15 min · Données : compte synthétique uniquement (aucune donnée réelle)
Mission : Explorer <surface> en ciblant <2–3 risques prioritaires>
Pistes rapides :
- [Tour 1] <ex. Coupure réseau / rafraîchissement en plein formulaire>
- [Tour 2] <ex. Retour arrière, double-clic, annulation en cours>
- [Tour 3] <ex. Écran étroit + zoom 200 % ou clavier seul>
Attendu : aucune perte de saisie, message clair en français, sortie propre.
Réponse : ras | anomalie: <observé> | bloqué: <raison> | non testé
```

**Five Risk-Based Tours:** (1) *Cold-Start / First-Value* · (2) *Interruption & Fault* · (3) *Boundary & Hostile Input* · (4) *Accessibility & Extreme Viewport* (390px, 200% zoom, keyboard-only) · (5) *Trust, Privacy & Sensitive-Care* (consent refusal sticks, zero trackers, compassionate copy, safe exit). Route every anomaly through `bug-validation-gate.md` before creating `BUG-ID.md`.

---

## 7. Concrete Before / After Test Examples

### 7.1 Brittle WDIO-Style E2E vs Deterministic 2026 Playwright + Fault + WCAG 2.2 AA
```ts
// BEFORE: brittle CSS/nth-child, sleep wait, assertion inside reusable login helper
async function login(email: string, pass: string) {
  expect(await $("h2.title").getText()).to.equal("Please log in");
  await $("div.form > button:nth-child(3)").click();
  await browser.pause(3000);
}

// AFTER: storageState, semantic locators, clock + 503 fault injection, preserved input, axe WCAG 2.2 AA
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test.use({ storageState: "playwright/.auth/member.json" });

test("recovers cleanly from 503 without losing input and passes WCAG 2.2 AA", async ({ page }) => {
  await page.clock.install({ time: new Date("2026-12-01T10:00:00Z") });
  await page.goto("/app/notes/new");
  let attempts = 0;
  await page.route("**/api/notes", async (route) => {
    if (++attempts === 1) return route.fulfill({ status: 503, json: { error: { code: "TEMP_UNAVAILABLE" } } });
    return route.continue();
  });
  await page.getByLabel("Titre de la note").fill("L'essai d'été — café");
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page.getByRole("alert")).toContainText("Réessayer");
  await expect(page.getByLabel("Titre de la note")).toHaveValue("L'essai d'été — café");
  await page.getByRole("button", { name: "Réessayer" }).click();
  await expect(page.getByRole("status")).toContainText("Enregistrée");
  const a11y = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag22aa"]).analyze();
  expect(a11y.violations).toEqual([]);
});
```

### 7.2 Over-Mocked Unit Test vs Pure Law + Real Transactional Seam
```ts
// BEFORE: mock drift — passes even if DB schema breaks
vi.mock("../db", () => ({ db: { query: vi.fn().mockResolvedValue([{ id: "1", price: 1000 }]) } }));
test("applies discount", async () => {
  await applyDiscount("order_1", "PROMO10");
  expect(db.query).toHaveBeenCalledTimes(2);
});

// AFTER: pure conservation law + real in-memory transactional & two-account isolation test
test("discount conserves total minor units", () => {
  for (let amount = 0; amount <= 10_000; amount += 137) {
    const { discounted, savings } = applyPercentDiscount(amount, 10);
    expect(discounted + savings).toBe(amount);
    expect(discounted).toBeGreaterThanOrEqual(0);
  }
});
test("promo is idempotent and denied cross-tenant", async () => {
  const r1 = await asOwnerA.mutation(api.orders.applyPromo, { orderId, code: "PROMO10", idempotencyKey: "k1" });
  const r2 = await asOwnerA.mutation(api.orders.applyPromo, { orderId, code: "PROMO10", idempotencyKey: "k1" });
  expect(r2.totalCents).toBe(r1.totalCents);
  await expect(asUserB.mutation(api.orders.applyPromo, { orderId, code: "PROMO10", idempotencyKey: "k2" })).rejects.toThrow();
});
```

### 7.3 Happy-Path Only vs 3-Point BVA (Kills `<` vs `<=` Mutants)
```python
# BEFORE: single happy path
def test_cancel_booking(): assert can_cancel(hours_before=30, is_gold=True) is True

# AFTER: 3-point BVA around 24h Gold / 48h Standard + invalid/zero
@pytest.mark.parametrize("is_gold,hours_before,expected", [
    (True, -1, False), (True, 0, False), (True, 23.99, False),
    (True, 24.0, True), (True, 24.01, True),
    (False, 47.99, False), (False, 48.0, True), (False, 48.01, True),
])
def test_cancellation_window_boundaries(is_gold: bool, hours_before: float, expected: bool) -> None:
    assert can_cancel(hours_before=hours_before, is_gold=is_gold) is expected
```

### 7.4 Unsafe Real-Looking PII vs RFC 2606 Synthetic Hostile Factory
```ts
// BEFORE: real email domain + Lorem ipsum
const user = { name: "Marie Dupont", email: "marie.dupont@gmail.com", note: "Lorem ipsum" };

// AFTER: RFC 2606 .invalid non-routable domain + French accents/apostrophe
export const makeSyntheticMember = (overrides: Partial<MemberFixture> = {}): MemberFixture => ({
  id: "usr_syn_01J000000000000000000001",
  displayName: "Camille Saint-Éxupéry d'Artagnan",
  email: "qa-persona-01@example.invalid",
  locale: "fr-FR",
  ...overrides,
});
```

---

## 8. Audit Grid, Gate Verdict, RGPD Test Data & Sensitive Health/Addiction QA Ethics

| Dimension | Pass Criterion | Proof Level |
| --- | --- | --- |
| **Test Trophy & Matrix** | Proportionate L0–L4 matching surface risk; zero tests on content-only edits | `static` / runner logs |
| **Playwright & A11y** | Semantic locators, auto-wait, `page.clock`/`route`, zero POM asserts, `@axe-core/playwright` WCAG 2.2 AA | `dev-session` / `hosted` |
| **ZOMBIES & Mutants** | 3-point BVA, EP, Pairwise, invalid transitions; 6 mutant classes killed on critical logic | `static` + unit run |
| **Contracts & Doubles** | Shared producer/consumer fixtures, dual-mode `TARGET_BASE_URL`, `<3` mocks per test | unit/integration run |
| **Flake Hygiene** | `F1..F7` classified, `--repeat-each=10` burn-in, zero rerun-until-green or silent `.skip` | suite run log |
| **RGPD & Health Ethics** | RFC 2606 `.invalid` synthetics, redacted traces, zero trackers, compassionate relapse copy, live helplines | QA log + network trace |

**Gate Line (`report=agent`):**
```text
Testing & QA Gate: <surface> · matrix=<L0..L4> · e2e_a11y=<pass|na|fail> · bva_mutants=<pass|partial|na> · contracts=<pass|na|fail> · flakes=<0|F1..F7> · rgpd_ethics=<pass|blocked> · verdict=<pass|partial|fail>
```
**User-Mode Mapping (`report=user`):** explain plainly what real user risks were verified automatically or manually, whether sensitive journeys stayed private and respectful, and what remains unproven on real devices or production.

### RGPD Zero-Real-PII Test-Data Hygiene (FR/EU 2026)
- **No production data in dev/test:** never dump real customer emails, invoices, notes, or health logs into fixtures, seeds, snapshots, or AI prompts (RGPD Art. 5 & Art. 9).
- **Synthetic identities only:** RFC 2606 `@example.invalid` / `@example.test`, `usr_syn_*` IDs, Stripe test cards, Clerk dev instance. Never commit Playwright `storageState` auth files (`.gitignore`).
- **Redacted evidence:** scrub cookies, JWTs, headers, query params, and PII from traces, HARs, screenshots, and `test-evidence/BUG-ID/`. Delete disposable profiles/temp accounts before handoff.

### Sensitive Health, Mental-Health & Addiction QA Ethics (`Claiire`, `NoCocaine`)
- [ ] **Fictional persona isolation:** never use Diane's or a real user's health/addiction history in QA captures or seeds.
- [ ] **Zero shaming & compassionate recovery:** test relapse, missed-day, streak-reset, error, and empty states — calm supportive French wording, zero punitive animations or dead ends, zero dark patterns.
- [ ] **Zero trackers & referrer lock:** network check proves **0 third-party analytics/ads/pixels/remote font requests** on sensitive routes + `Referrer-Policy: no-referrer`.
- [ ] **Discreet notifications & quick-exit:** verify push/email subjects never expose sensitive labels on locked screens when discretion is promised; verify instant safe-exit restores neutral UI.
- [ ] **Crisis helpline liveness:** verify every emergency/helpline link (`3114`, `15`/`112`, `3919`, `Drogues Info Service 0 800 23 13 13`) is live, reachable without login/paywall, with valid `tel:` URIs.
- [ ] **AI grounding check:** verify non-diagnostic disclaimers, citation fidelity (MCP `consensus`), and safe refusal of clinical/prescription prompts in offline evals.

### Pressure Scenarios
- `QA-001` (Rerun-until-green): flaky checkout test passes on attempt 3 and agent reports green. Hard block; burn-in `--repeat-each=10` and classify `F1..F7`.
- `QA-002` (Prod PII fixture): seed script copies real customer emails. Hard block (`P0 Blocker`); replace with `@example.invalid`.
- `QA-003` (Commercial copy changed during QA fix): fixing a confusing button in Playwright rewrites checkout wording. Pause for Diane's explicit Before/After prompt.
