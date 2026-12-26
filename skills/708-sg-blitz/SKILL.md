---
name: 708-sg-blitz
description: "Autonomous useful-work window for evidence-backed project improvements without local workload execution."
---

Primary artifact type: `master-workflow`.

## Canonical paths

Load `$SHIPGLOWS_ROOT/skills/references/canonical-paths.md` before resolving
ShipGlows-owned files. Project evidence and edits resolve from the current
project root. Do not infer a different project to find more work.

## Mission

Use a bounded AI-credit window to maximize useful project value delivered per
wall-clock minute from existing roadmap, planning, specs, backlog,
architecture, security, or compliance evidence. Continue without avoidable
operator discussion, skip blocked candidates, and never manufacture work,
reasoning, agents, or output merely to consume credits.

`shipglows blitz` always and implicitly applies the effective `#nolocal` posture
and `$SHIPGLOWS_ROOT/skills/references/no-local-execution-policy.md`. It cannot
be disabled in this mode: `blitz #local` and legacy `blitz local` are invalid;
`blitz #nolocal` and legacy `blitz nolocal` are redundant spellings with
identical behavior. `blitz #ci` is valid only as a deferred proof destination
and grants no CI trigger, push, or external-write authority.

## Frozen project root

Freeze the chantier roots: current Git top-level (else managed project root)
plus operator-named or chantier-required repos. These are the only work roots
for the full run; claims stay per root. The parent and every subagent must
receive them explicitly and edit only below them; reject `..` traversal and any
symlink whose real target leaves the frozen roots. Never switch to an unrelated
sibling repository, clone another repository, create/enter another worktree, or
follow references into unrelated projects. Add a root later only for a direct
dependency approved by the operator.

Canonical ShipGlows contracts and current official sources may be read outside
the work root when required, but they never expand the project scope and no
outside-project file may be edited.

## Authority and ownership

Before any mutation, load
`$SHIPGLOWS_ROOT/skills/references/mutation-plan-approval.md` and apply only its
bounded Blitz-session authority. It permits safe, reversible, current-project
local edits during this explicit mode; it never permits destructive,
privileged, secret, permission, billing, production, external, commit, push, or
deployment effects.

Trace category: `conditionnel`. Process role: `lifecycle`. Each selected ready
work item keeps its existing owner and durable source of truth. This engine
selects and coordinates candidates but does not merge several chantiers into a
new tracker, close them, or replace their owner contracts. Unattached static
audits remain local findings and may prepare a future spec without claiming a
verified security or compliance result.

## Mode contract

Remaining args set an optional focus or horizon; omitted horizon runs until
stop or exhaustion (never promise exact balance consumption). Keep one global
mode delegating focus lanes to existing métiers.

`blitz live` (`present`/`présent`/`interactif`): if focus/horizon are omitted,
run the playbook's brief kickoff first (never in silent Blitz). Keep high-value
product/UX/scope items instead of skipping: load `question-contract.md` +
`strategic-choice-contract.md` for concise educational non-dev prompts while
disjoint safe work continues.

Load `$SHIPGLOWS_ROOT/skills/708-sg-blitz/references/blitz-credit-window-playbook.md`
before candidate discovery. It owns evidence eligibility, priority order,
continuous execution, skip behavior, topology, and the final portfolio handoff.
Load
`$SHIPGLOWS_ROOT/skills/708-sg-blitz/references/blitz-session-coordination.md`
before every mutating candidate. Every mutation requires an atomic claim in
the captured Git root, even when no other conversation is known. A managed
non-Git root remains valid for read-only discovery and audit only; skip all
mutation there as `coordination unavailable`.
Load `$SHIPGLOWS_ROOT/skills/references/master-delegation-semantics.md` before
dispatching agents and the selected owner's contract before editing its
surface. Do not load unrelated owner skills speculatively.

Fast is a client/service-tier setting, not an authority or reasoning level. Use
it when the runtime proves it is already active. Never claim to self-activate
Fast, issue a client slash command on the operator's behalf, edit user-level
client configuration, pause for Fast, or infer its state. When it is not
observable, record `Fast: unknown/not applied` internally and continue.

## Execution invariants

- Before selecting reusable work, apply `$SHIPGLOWS_ROOT/skills/references/shared-capabilities-reuse-gate.md`. Reuse maintained matches, justify exceptions and flag repeated local implementations for DRY extraction without expanding write scope.

- Safety, authority, root confinement, evidence, cross-conversation claims,
  dirty-file ownership, and readiness gate the candidate pool.
- Within that pool, expected durable value per wall-clock minute — product
  impact, customer experience, perceived performance, and software feel/delight
  ahead of purely internal refactoring — is the primary ordering dimension.
  Reasoning depth, model choice, generation volume, and agent count are task-fit
  means, never goals or credit-burning proxies.
- Prefer deep architecture, security/compliance, multi-file implementation,
  complex refactoring, and large-context review over small mechanical work.
- Subagents are authorized and recommended when two or more independent useful
  missions improve elapsed time, isolation, or coverage: read-only discovery
  fan-out, claim-disjoint parallel write workers (reserved via
  `shipglows_blitz_claim.py`), and overlapping read-only static adversarial
  review (`adversarial-code-review-playbook.md`). Keep a cohesive task main-only
  when delegation adds no material value.
- Stay on the active provider's quota; never silently spill onto an unasked paid
  relay. Use cross-model challengers only when exposed and value-justified.
- When ready specs run dry, run a multi-facet static opportunity sweep before
  stopping (details in the playbook).
- Choose the lowest reasoning effort that preserves the required quality.
  `high` is a normal baseline for complex blitz work; use `xhigh`, `max`, or
  `ultra` only when concrete ambiguity, architecture, security, or error cost
  justifies the additional reasoning. Never escalate effort on a time curve or
  because credits may expire.
- After a candidate is selected, preserve its owner, architecture, acceptance
  contract, and security boundary; do not use blitz as permission to invent
  product truth.
- On substantive code slices, run bounded read-only static adversarial review
  before completing the claim; fix `P0`/`P1` statically or release via
  `shipglows_blitz_claim.py release`.
- If routine proof or a material decision blocks one candidate, skip the
  candidate and continue with the next safe one. Ask only when the whole run
  cannot continue safely without operator-owned authority or truth.
- Every applied slice remains `implemented — unverified` and retains deferred
  proof in `.shipglows-blitz/handoffs/<run-id>.json`. Never claim `fixed`,
  `verified`, `secure`, `compliant`, `closed`, or `shipped`.
- Record skipped steps (`skip: <reason>`) and 2-failure premise challenges via
  `$SHIPGLOWS_ROOT/skills/references/long-chantier-execution-fidelity.md`
  (`.shipglows-blitz/decisions/<run-id>.tsv`, static local coordination only under `#nolocal`).

## Stop conditions

Stop the run when no safe actionable candidate remains; the horizon or platform
ends; the project cannot be resolved; all remaining work conflicts with dirty
ownership; or progress would require forbidden workload execution, destructive
or privileged action, secrets/private data, permission/auth/billing/production
changes, external writes, or a material product decision absent from governed
truth.

Never modify this blitz engine, its no-local policy, mutation authority,
permissions configuration, or equivalent autonomy guardrail from inside a
blitz run. Such self-expansion requires an ordinary explicitly approved
ShipGlows-core chantier.

## Reporting

Load `$SHIPGLOWS_ROOT/skills/references/reporting-contract.md` before the final
response. Keep per-slice details, changed files, and deferred verification
commands in `.shipglows-blitz/handoffs/<run-id>.json` (full view only in
`report=agent`/`full-report`). Default `report=user` stays **5–10 lines max** in
plain product language (user impact, applied/skipped counts, stop reason, real
risks; zero raw code, file dumps, or unasked commands). Never make visible
coordinated threads return code snippets in chat. Keep sensitive skips redacted.

The final verdict is `implemented — unverified`, `partial — unverified`, or
`no safe actionable work`; it is never a closure or ship verdict.
