---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: clean-architecture-refactoring-git-playbook
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/010-sg-technical/references/github-hygiene-playbook.md
  - skills/010-sg-technical/references/performance-audit-playbook.md
  - skills/references/clean-code-quality-contract.md
  - skills/references/code-antipattern-audit-playbook.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
depends_on:
  - artifact: skills/references/clean-code-quality-contract.md
    artifact_version: "1.5.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-27: Distilled from Clean Coding & Refactoring (12 code-smells VTTs + walkthrough), Design Patterns Parts 1–2 summary PDFs, DSA Parts 1–3 PDFs/manifests, EYROLLES UML2 (minimal sequence/state core only), and Egghead Productive Git For Developers, filtered strictly to durable 2026 portfolio engineering."
next_review: "2027-06-27"
next_step: "Merge conditionally into ShipGlows references per 99-integration-manifest.md."
---

# Clean Architecture, Safe Refactoring, DSA Complexity & Git Craft Playbook

Direct conditional leaf; it loads no sibling leaves.

## Purpose & Activation Gate

Load this leaf when:
- refactoring multi-branch logic, multi-caller signatures, or legacy modules (`001-sg-build`, `102-sg-start`, `106-sg-fix`);
- making architectural choices between sealed unions/ADTs, interfaces/strategies, or structural adapters (`010-sg-technical architecture`, `100-sg-spec`);
- auditing algorithmic or data-structure complexity beyond `quadratic_accumulators` (`010-sg-technical performance`, adversarial reviews);
- rescuing lost commits, diagnosing regressions with `git bisect`, or cleaning local unpushed history (`010-sg-technical github`, `106-sg-fix`).

Do not load for pure copy/editorial edits, trivial single-line bug fixes, or visual-only tweaks.

> [!IMPORTANT]
> **Règle impérative de Diane (zéro réécriture silencieuse) :** tout refactoring d'interface, renommage de composant ou nettoyage de code qui modifierait ne serait-ce **qu'un seul mot d'un texte commercial visible** (titres d'offre, boutons d'achat/CTA, pages tarifs, FAQ objections, emails commerciaux) exige une validation explicite de Diane par prompt intégré (Avant / Après exact) avant toute édition (`skills/references/conversion-pages-and-copy-approval-doctrine.md`).

---

## 1. Safe Refactoring Protocol & Code-Smell Mechanics

ShipGlows already bans arbitrary `<10 lines` dogma (`clean-code-quality-contract.md`). Apply these **step-by-step safety mechanics** whenever reshaping existing behavior:

### 1.1 Safety Sequence Checklist
- [ ] **Characterization Net First:** before flattening nested conditionals, moving methods, or replacing dispatch on complex code lacking branch coverage, pin characterization tests covering every current branch and re-run after **every micro-step**.
- [ ] **Expand → Migrate → Contract (Zero-Break Signature Changes):** never mutate a multi-caller signature in one big-bang edit. Add the clean API/Value Object → bridge or delegate → migrate callers → verify zero legacy refs → delete the old parameter/branch.
- [ ] **Never Mix Refactor & Behavior Change:** separate structural refactors from feature/bug edits (or isolate them cleanly inside one commit series) so regressions localize immediately.

### 1.2 Six High-Signal Smells Not Covered Mechanically
- [ ] **Boolean Flag Arguments:** split `getUser(id, true)` into distinct intent-revealing functions (`login()` vs `getUser()`) when a flag switches behavior.
- [ ] **Data Clumps / Long Parameter Lists:** group `>3` cohesive or repeating arguments (`from`, `to`, `siteId`, `status`) into an immutable Value Object / Query Object (`DateRange`, `BookingQuery`).
- [ ] **Positional Tuples & Mutated Output Params:** replace `[rows, total]` or `out totalCount` with named Domain Result Objects (`{ bookings, totalCount }`).
- [ ] **Feature Envy & Caller-Name Leakage:** move helpers onto their data owner or pure domain module, stripping caller-specific names (e.g., `Time.parse(raw)`, never `hotelAdmissionTime`).
- [ ] **Section-Comment Smell, Stepdown Ordering & Variable Proximity:** treat `// 1. Validate`, `// 2. Save`, `// 3. Notify` comments inside long functions as Extract-Method triggers; declare locals immediately before first use; order orchestrators above called helpers (Newspaper Stepdown Rule); delete no-op `try { ... } catch (e) { throw e; }` wrappers.
- [ ] **Intra-Module Vocabulary Drift:** eliminate synonym flips (`errors` vs `failure`, generic `entity` vs `article`) within the same module.

### 1.3 Conditional Algebra Checklist
- [ ] Apply early-return guard clauses; ban nested ternaries.
- [ ] Simplify `if (cond) return true; else return false;` to `return cond;`.
- [ ] Hoist invariant checks duplicated across sibling branches.
- [ ] Extract domain-named predicates (`isCancellationWindowClosed()`) before compound boolean guards exceed readability.

---

## 2. 2026 Architecture & Design Pattern Selection Matrix

Resolve the **Expression Problem** *before* writing abstractions (replacing blanket "replace every `switch` with inheritance" dogma):

| Design Situation | ✅ 2026 Portfolio Choice | ❌ Anti-Pattern to Reject |
| --- | --- | --- |
| **Closed variants + growing operations** (UI states, domain events, error envelopes, billing plans, AST nodes) | **Exhaustive Sealed Union / ADT** (`sealed class` in Dart, discriminated union + `never` check in TS, `enum` in Rust) + `switch`/`match` | Deep OOP class hierarchy or string-tag `if/else` chains scattered across modules |
| **Open/growing implementations + fixed operations** (payment providers, storage backends, export renderers, transports) | **Narrow Port / Strategy interface** or first-class function injection | Giant monolithic `switch` importing every provider SDK directly |
| **Volatile third-party SDKs** (Stripe, Clerk, analytics, external APIs) | **Thin Adapter / Facade (Anti-Corruption Layer)** isolating vendor types at boundary | Vendor payload types leaking into domain entities and UI widgets |
| **Orthogonal cross-cutting stacks** (retry, cache, timeout, redaction, auth) | **Composable Decorator / Pipeline** functions preventing `M × N` subclass blowup | Inheritance matrices (`RetryingCachedAuthClient`) |
| **Reactive state subscriptions** | **Narrow Pull selectors** (Flutter `ref.watch(p.select(...))`, computed getters) + typed Push events for discrete commands | Coarse whole-store broadcasts triggering full-tree rebuilds |
| **Shared mutable global state** | **Explicit dependency injection / scoped store** | Classic GoF **Singleton** holding mutable state |
| **Simple one-off action / 2-state flag** | **Plain function / boolean or sealed enum** | Heavy `Command` or `State` object hierarchies |

### Architecture Guardrails
- [ ] **Composition Over Inheritance:** cap inheritance depth at `<= 2`; never inherit solely to reuse helpers; apply Tell-Don't-Ask encapsulation.
- [ ] **Lightweight Spec-Time Modeling Trigger:** when a spec crosses **`>= 3` interacting actors/systems** (e.g., Client ↔ Convex ↔ Stripe/Clerk/Webhook) OR **`>= 3` stateful lifecycle transitions**, embed **one compact Mermaid `sequenceDiagram` or `stateDiagram-v2`** declaring preconditions, postconditions, and failure/timeout transitions. Zero CASE UML tools or Merise bureaucracy.
- [ ] **Pattern Payoff Rule:** introduce `Command` *only* for undo/redo, queueing, or replay; introduce `State` classes *only* for open multi-method divergent states; otherwise prefer pure reducers and sealed ADTs.

---

## 3. Algorithmic & Data-Structure Complexity Guardrails

Extends `code-antipattern-audit-playbook.md` (`quadratic_accumulators`) and `performance-audit-playbook.md`:

- [ ] **Hidden `O(N × M)` Lookup Inside Loop:** pre-index collections with a `Set` or `Map` before scanning (`O(N + M)`), never `.includes()`/`.find()`/`.indexOf()`/`.contains()` inside loops over growing data.
- [ ] **Array-as-Queue `O(N²)` Shift Churn:** ban `array.shift()` (JS/TS), `list.removeAt(0)` (Dart), and `list.pop(0)` (Python) inside loops; use a cursor index, ring buffer, `Queue`, `collections.deque`, or `VecDeque` (`O(1)` amortized).
- [ ] **Loop String Concatenation `O(N²)`:** use `StringBuffer` (Dart), `parts.join("")` (TS/Python), or `String::with_capacity` (Rust) when building large outputs iteratively.
- [ ] **Bounded Recursion & Space Hygiene:** cap recursion depth or switch to iterative stack/BFS on untrusted/deep trees; verify auxiliary memory stays bounded.
- [ ] **Graph Cycle Detection & Topological Sort:** store sparse graphs as adjacency lists (`O(V + E)`), never `O(V²)` matrices; run **3-color DFS cycle detection** (`unvisited / visiting / visited`) and **Topological Sort** before executing any user/config-defined dependency graph (workflows, folders, redirect chains, task DAGs).
- [ ] **Workload-Matched Structures & Cache Locality:** use a bounded min-heap for Top-K (`O(N log K)`) and `O(N)` frequency histograms instead of full sorts (`O(N log N)`); prefer contiguous arrays over linked lists/tries for small `< 5k` sets; never hand-roll stdlib sorts or hash tables in production.

---

## 4. Developer Git Craft, Forensics & Recovery

Complements repo/PR/worktree governance owned by `010-sg-technical github`:

- [ ] **Stash Visibility (Read-Only Check):** run `git -C [path] stash list` during hygiene/resting-state audits and flag lingering stashes as attention debt. *Agents never auto-stash and never drop stashes without explicit approval.*
- [ ] **Readable Ancestry Graph:** inspect divergence and merge topology with `git -C [path] log --graph --oneline --decorate -n 20`.
- [ ] **Local vs Shared-History Immutability Rule:**
  - *Already pushed / shared branch (`main`, `dev`, shared PR):* **NEVER** `reset`, `amend`, or `rebase`. Undo defects exclusively with additive `git revert <sha>`.
  - *Unpushed local branch only (clean tree, authorized):* stage atomic hunks (`git add -p`), split oversized local commit (`git reset --soft HEAD~1` + selective commit), polish with `git commit --fixup <sha>` + `git rebase -i --autosquash`.
  - *Rescue misplaced local commits:* create the destination branch (`git branch <target-branch>`) and verify its SHA **before** resetting the clean unpushed source branch.
  - *Authorized rebased private PR push:* strictly `git push --force-with-lease` — **never raw `--force`**, never on `main`/`dev`.
- [ ] **Non-Destructive `reflog` Rescue Runbook:** if a branch is deleted or local reset misfires (inside the protected reflog window — never run `git gc --prune=now` or `reflog expire --expire=now`), run `git reflog`, create a rescue branch (`git branch rescue/<topic> <sha>`), inspect diff, then integrate cleanly. Never run blind `git reset --hard`.
- [ ] **Regression Forensics (`git bisect`):** for multi-commit regressions with unclear root cause, run `git bisect start <bad> <good>` + `git bisect run <deterministic-test-cmd>` (`O(log₂ N)`). Upstream habit: keep every milestone commit atomic and buildable so history stays bisectable.

---

## 5. Concrete Before / After Examples

### 5.1 Signature Smells, Boolean Flag & Nested Conditionals (TypeScript)
```ts
// BEFORE: boolean flag + data clump + positional tuple + nested conditionals + hidden side effect
async function getBookings(
  from: Date, to: Date, userId: string, siteId: string,
  includeArchived: boolean, logAccess: boolean,
): Promise<[Booking[], number]> {
  let rows: Booking[] = [];
  if (from <= to) {
    if (logAccess) await auditRepo.recordRead(userId, siteId);
    if (includeArchived) rows = await repo.findAll(from, to, siteId);
    else rows = await repo.findActive(from, to, siteId);
  } else {
    throw new DomainError("INVALID_RANGE", "Start date must precede end date");
  }
  return [rows, rows.length];
}

// AFTER: validated Value Object + Query Object + guard clause + named Result Object
export type DateRange = Readonly<{ start: Date; end: Date }>;
export type BookingQuery = Readonly<{ range: DateRange; siteId: string; status: "active" | "all" }>;
export type BookingPageResult = Readonly<{ bookings: readonly Booking[]; totalCount: number }>;

export async function listBookings(query: BookingQuery): Promise<BookingPageResult> {
  const bookings = query.status === "all"
    ? await repo.findAll(query.range, query.siteId)
    : await repo.findActive(query.range, query.siteId);
  return { bookings, totalCount: bookings.length };
}
// Caller composes audit logging explicitly instead of hiding it behind a boolean flag.
```

### 5.2 Expression Problem: Closed Variants as Sealed ADT (Dart / Flutter)
```dart
// BEFORE: fragile OOP inheritance + string-tag switches scattered across UI and billing
abstract class BillingPlan { double compute(Usage u); }
// ...plus `if (plan.type == 'payg') ...` leaking across 4 files

// AFTER: exhaustive sealed union (adding a plan forces compile-time coverage everywhere)
sealed class BillingPlan { const BillingPlan(); }
final class PayAsYouGoPlan extends BillingPlan {
  final int centsPerMinute;
  final int centsPerSms;
  const PayAsYouGoPlan({required this.centsPerMinute, required this.centsPerSms});
}
final class FlatRatePlan extends BillingPlan {
  final int monthlyCents;
  const FlatRatePlan({required this.monthlyCents});
}

int computeMonthlyCents(BillingPlan plan, MonthlyUsage usage) => switch (plan) {
  PayAsYouGoPlan(:final centsPerMinute, :final centsPerSms) =>
    usage.callMinutes * centsPerMinute + usage.smsCount * centsPerSms,
  FlatRatePlan(:final monthlyCents) => monthlyCents,
};
```

### 5.3 Hidden `O(N × M)` Scan + `O(N²)` Array Queue Shift (TypeScript)
```ts
// BEFORE: O(N^2) shift() + O(N * M) linear includes() inside loop
function filterPending(tasks: Task[], doneIds: string[]): Task[] {
  const queue = [...tasks];
  const pending: Task[] = [];
  while (queue.length > 0) {
    const task = queue.shift()!;
    if (!doneIds.includes(task.id)) pending.push(task);
  }
  return pending;
}

// AFTER: O(N + M) hash set lookup + contiguous linear scan
function filterPending(tasks: readonly Task[], doneIds: readonly string[]): Task[] {
  const doneSet = new Set(doneIds);
  const pending: Task[] = [];
  for (const task of tasks) {
    if (!doneSet.has(task.id)) pending.push(task);
  }
  return pending;
}
```

### 5.4 Git Recovery & Regression Forensics
```text
# BEFORE: blind destructive reset / manual commit-by-commit guessing
git reset --hard HEAD~3           # risks wiping uncommitted work & losing branch history
git push --force origin feature   # risks overwriting collaborator commits

# AFTER: non-destructive rescue + safe history polish + binary-search bisect
git branch rescue/before-cleanup <sha-from-git-reflog>
git log --graph --oneline --decorate -n 20
git stash list                    # audit lingering WIP without auto-stashing
git revert <pushed-bad-sha>       # shared branch rollback (immutable history)
git bisect start HEAD <known-good-sha> && git bisect run <deterministic-test-cmd>
```

---

## 6. Audit Grid, Gate Format & Compliance Guardrails

| Audit Dimension | Pass Criterion | Failure Mode Prevented |
| --- | --- | --- |
| **Safe Refactoring** | Characterization tests green before edits; Expand→Migrate→Contract for multi-caller changes; zero behavior drift | Silent branch regressions during cleanup |
| **Smells & Cohesion** | No switching boolean flags, data clumps, positional tuples, section-comment walls, or synonym drift | Cognitive overload, caller bugs, hidden side effects |
| **Architecture & Patterns** | Sealed ADT for closed variants, Port/Strategy for open providers, inheritance `<=2`, ACL around volatile SDKs, no mutable Singletons | Over-engineering (`M×N` classes) & vendor lock-in |
| **DSA & Complexity** | No loop `.includes()`/`shift()`/`+=`, depth-bounded recursion, 3-color cycle detection on user DAGs, heap for Top-K | Silent CPU/memory blowups at scale |
| **Git Craft & Recovery** | `stash list` checked, `--graph` ancestry verified, `revert` on shared branches, non-destructive `reflog` rescue, bisectable commits | Lost work, force-push overwrites, slow regression triage |

**Gate Line (`report=agent`):**
```text
Architecture & Craft Gate: <scope> · refactor_net=<pinned|na> · patterns=<adt/port/acl|issue> · dsa=<clear|hotspots> · git_craft=<clean|stash/history_risk> · verdict=<pass|partial|fail>
```
**User-Mode Mapping (`report=user`):** explain in 2–4 plain French lines what real risk of bug, slowdown, or lost work was prevented or spotted — zero jargon, zero internal gate strings.

### FR/EU 2026 Legal, Ethics & Brand-Protection Filters
- **Zero Dark Patterns & Honest Architecture:** domain state machines and billing plans never encode hidden opt-ins, fake scarcity states, or hard-to-reverse cancellation transitions (French Consumer Code / DSA Art. 25 / RGPD Art. 5–7).
- **Strict Protection — Health, Mental Health & Addiction (`Claiire`, `NoCocaine`):** architectural refactors on sensitive domains MUST preserve existing access-control boundaries, fail-closed locks, zero-tracker routes, and calm recovery transitions; never introduce speculative telemetry Singletons or refactor away emergency/crisis safeguards.
- **Commercial Copy Lock:** never alter visible commercial wording during signature/module/UI refactors without Diane's explicit Before/After validation prompt (`conversion-pages-and-copy-approval-doctrine.md`).

### Pressure Scenarios
- `CRAFT-001` (Big-bang refactor without tests): agent proposes rewriting a 150-line billing switch directly. Block; require characterization tests first and step-by-step micro-refactors.
- `CRAFT-002` (Singleton / Factory dogma): agent creates `GlobalStateSingleton` and 6 subclasses for 2 closed variants. Reject; use an exhaustive sealed union + injected dependency seam.
- `CRAFT-003` (Hidden `O(N×M)` in PR): code calls `allowedIds.includes(row.id)` inside a loop over 10k rows. Flag `P1 High`; replace with `Set` lookup.
- `CRAFT-004` (Force push on shared branch): agent suggests `git reset --hard` + `git push --force` on `main`/`dev`. Hard block; use `git revert <sha>` on shared branches.
- `CRAFT-005` (Commercial label touched during rename refactor): refactoring a plan enum alters user-facing pricing copy. Pause and request Diane's explicit Before/After prompt before saving.
