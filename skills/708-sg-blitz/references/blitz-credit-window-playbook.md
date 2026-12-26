---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.5.0"
project: ShipGlows
created: "2026-08-20"
updated: "2026-12-26"
status: active
source_skill: 708-sg-blitz
scope: autonomous-credit-window
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/708-sg-blitz/SKILL.md
  - skills/708-sg-blitz/references/blitz-session-coordination.md
  - skills/references/no-local-execution-policy.md
  - skills/references/long-chantier-execution-fidelity.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/multi-model-council-and-arena.md
  - skills/references/question-contract.md
  - skills/references/strategic-choice-contract.md
  - tools/shipglows_blitz_claim.py
  - tools/chantier_decision_log.py
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-08-20: useful reasoning-intensive work has absolute priority inside auto after safety and evidence eligibility."
  - "Operator correction 2026-08-20: optimize useful work rather than token consumption; do not force reasoning effort merely to consume expiring credits."
  - "Operator decision 2026-08-20: subagents are authorized and recommended for independent useful missions, while auto remains confined to its launch root and always implies nolocal."
next_review: "2026-09-20"
next_step: "/103-sg-verify shipglows blitz and nolocal modes"
---

# Blitz Credit Window Playbook

## Candidate evidence

Inspect the smallest useful combination of current roadmap, planning/backlog,
ready specs, active task records, architecture documentation, code risk, and
authorized security/compliance scope. A candidate is eligible only when its
desired outcome and owned files are grounded in durable evidence, its next
slice is implementable without workload execution, and its safety/authority
boundary is already resolved.

Prefer implementation from ready specs. When no ready implementation is safe,
use the window for evidence-backed architecture, security/compliance analysis,
spec hardening, or static remediation that creates durable future value. Never
invent work or produce artificial output to consume credits.

When ready specs run dry, run a bounded **multi-facet static opportunity sweep**
before stopping:

- **Architecture & DRY reuse:** inspect cross-file coupling, duplication, and
  shared capabilities (`shipglows capabilities search|impact`, read-only).
- **OWASP static security hardening:** scan authorized surfaces with
  `tools/security_pattern_probe.py` and remediate safe static issues without
  touching secrets, auth policy, billing, or production.
- **UX, accessibility & SEO static checks:** review templates, routes, metadata,
  focus/keyboard flows, and schema parity from source files only.
- **Ready spec drafting:** turn verified findings or roadmap items into ready
  specs for later `#local` execution.
- **Unit/property test authoring:** write high-signal unit or property tests for
  critical logic without running them (queued as deferred proof).
- **Content & i18n quality:** check locale parity and screen prose filler with
  `tools/editorial_slop_probe.py` (read-only).

Exclude candidates that are speculative, already complete, dependent on a
missing runtime observation, blocked by an operator-owned product decision,
overlapping unrelated dirty work, or likely to require forbidden effects.

## Priority order

Apply these gates and scores in order:

1. **Eligibility gate:** safety, authority, and evidence eligibility, resolved
   ownership, and compatibility with the no-local policy.
2. **Primary ordering dimension:** expected durable project value delivered per
   remaining wall-clock minute — placing **product impact, customer experience,
   perceived performance, and software feel/delight** ahead of purely internal
   refactoring once baseline correctness and safety hold.
3. **Quality floor:** durable product value, roadmap relevance, architecture
   coherence, and non-negotiable security remain sufficient.
4. **Tie-breakers:** independence, amount of useful code or contract output,
   low operator-decision risk, and the likelihood that deferred proof can be
   run cleanly later.

High-priority work leads with customer-facing product improvements, UX flow and
feel/delight refinements, perceived performance gains, and security/safety
hardening, alongside deep architecture analysis, security and compliance
audits or hardening, multi-file implementation, complex refactoring,
large-context review, cross-surface consistency work, and substantial spec/code
generation. Small copy edits, formatting, trivial renames, mechanical cleanup,
or machine-bound tasks rank last unless they unblock a higher-intensity slice.

Do not optimize for visible line count, verbosity, duplicate implementations,
unnecessary abstractions, agent count, reasoning-token volume, or artificial
token use. Never prefer a more expensive model or effort merely because credits
expire. Model, effort, and topology must improve the selected outcome enough to
justify their coordination and latency cost.

### High-yield focus lanes (mapped to existing métiers)

Blitz stays **one global mode** (no separate per-focus sub-modes). It guides
large credit windows toward four high-yield, high-value lanes mapped directly to
existing ShipGlows métier owners:

- **Content, SEO & Localization** (`contenu` / `seo`): long-form articles,
  pillar/sales/comparison copy, email sequences, FAQ, full FR/EN passes
  (`tools/editorial_slop_probe.py`) -> `sg-content`, `sg-seo`, `sg-marketing`.
- **Product, UX, Feel & Market** (`produit` / `ux`): end-to-end customer journey
  audits, 2–3 screen/flow critiques, perceived-performance and delight
  refinements, competitor/market synthesis -> `sg-experience`, `sg-design`,
  `sg-planning`.
- **Product Features & Test Suites** (`code` / `tests`): multi-file feature
  slices, ergonomics/fluidity polish, unit and property test suites queued for
  later `#local` proof -> `sg-development`, `sg-bug`.
- **Specs, Security & Deep Reviews** (`specs` / `securite`): ready specs from
  backlog/ideas, OWASP static security hardening
  (`tools/security_pattern_probe.py`), architecture/DRY reuse audits,
  cross-model adversarial reviews (on shared engines, filter to
  `package_kind=critical_code` via `shipglows capabilities audit --kind critical_code`
  and skip static `data_bank` and pure `ui_interface` packages) ->
  `sg-engineering`, `sg-maintenance`, `sg-planning`.

When no focus is given (global default), rotate across all four lanes by
expected product/UX value per wall-clock minute; passing a focus narrows to that
lane without creating a new mode.

## Reasoning and speed

Choose reasoning from mission difficulty rather than a consumption schedule.
Use `high` as a common baseline for complex implementation and analysis, and
promote to `xhigh`, `max`, or `ultra` only for a concrete quality need such as
cross-system ambiguity, security risk, architecture arbitration, or high error
cost. Do not ramp effort according to elapsed time or try to estimate an account
quota the runtime cannot observe.

Fast may increase useful throughput when the client already applies it. Treat
its state as `active`, `inactive`, or `unknown` only from runtime evidence. Each
subagent records its own runtime-observed state and never inherits the parent's
state. The agent does not self-assign Fast, edit global configuration, or
interrupt the run to request it.

### Multi-provider & active-quota discipline

In multi-provider runtimes (including T3 Code), prefer native/same-provider
subagents for the operator's expiring quota window. Never silently spill onto
an unasked paid relay (such as Grok) merely to parallelize or continue Blitz.
Use cross-model challengers (`skills/references/multi-model-council-and-arena.md`)
only when a distinct provider family is explicitly exposed and value-justified
(e.g., high-risk diff review); otherwise run a fresh-context same-provider
challenger and report `single_provider_fallback` honestly.

## Interactive presence mode (`blitz live`)

When invoked with `shipglows blitz live` (also `present`, `présent`,
`interactif`, or explicit operator presence), switch candidate handling for
operator-owned product truth from skip-only to interactive partnership:

- Instead of excluding or skipping high-value product, customer-experience,
  perceived-performance, software-feel, or scope candidates that require
  operator direction, prepare a decision-ready brief and prompt the operator
  via `skills/references/question-contract.md` and
  `skills/references/strategic-choice-contract.md`.
- **No false choices or obvious defects:** fix clear UX/product defects directly without asking (0-result dead filters, disabled/cluttered controls contradicting user selection, unguarded destructive actions, intrusive tabs/popups, reversible micro-variants). Never offer keeping a broken/cluttered state or duplicating native browser/OS controls, and never bundle two unrelated topics into one prompt; prompt only when 2+ genuinely defensible product, offer, journey, or priority directions exist.
- Ask **one** integrated T3 Code prompt at a time (never duplicate options in
  chat). Keep it **clear, concise, and briefly educational** for a
  non-developer founder: in 1–2 plain sentences explain customer impact,
  feel/performance, and trade-off before stating the recommendation.
- Keep independent safe, claim-disjoint parallel work moving while awaiting an
  answer whenever possible; never interrupt for internal code mechanics, file
  locations, or low-risk reversible implementation details.
- Live answers steer product/UX/scope direction inside the frozen root(s) only.
  `#nolocal` and every excluded authority boundary remain strictly unchanged.

### Live kickoff framing (focus & horizon)

Only in `blitz live`, when the operator did not already state a focus and/or
horizon, ask a brief kickoff one integrated T3 Code prompt at a time (skipping
anything already supplied):

1. **Focus:** global mix across all four high-yield lanes (recommended), or one
   lane in plain language (`contenu`/SEO, `produit`/UX/agréabilité,
   `code`/tests, `specs`/sécurité).
2. **Horizon / stopping point:** e.g., short ~30 min sprint, ~1–2 h session, or
   until quota/safe backlog limit (never promising exact balance exhaustion).

Silent default `shipglows blitz` NEVER asks kickoff questions so unattended runs
start immediately.

## Continuous loop

For each selected candidate:

1. Bind one existing owner and work item or one bounded static audit slice.
2. Confirm the frozen project root, load `blitz-session-coordination.md`, and
   reserve the candidate and its smallest owned paths before every mutation,
   even when no concurrent conversation is known. Skip fresh overlapping
   claims. Without a Git root and a successful claim, continue only read-only
   analysis or select another candidate.
3. Record owned and forbidden files, assumptions, and deferred proof before
   editing, logging steps, explicit `skip: <reason>`, and any 2-failure premise
   challenges via `skills/references/long-chantier-execution-fidelity.md` (`tools/chantier_decision_log.py --mode blitz --run-id <run-id>`, `.shipglows-blitz/decisions/<run-id>.tsv` as static local bookkeeping only — preserving `#nolocal` with zero builds, tests, lint, or Git commits).
4. Choose topology (parallel pipeline):
   - Use **read-only discovery fan-out** to map independent facets or specs.
   - Use **claim-disjoint parallel write workers** (typically 2–3 concurrent
     workers max) across distinct independent candidates whose non-overlapping
     file ownership is mechanically reserved via `shipglows_blitz_claim.py`
     before dispatch, or inside ready spec `Execution Batches`. Parent owns
     integration. Keep cohesive or overlapping edits sequential.
   - Overlap **read-only static adversarial review** of finished slice N with
     implementation of independent slice N+1 when throughput improves.
   - Every delegated mission inherits the frozen root and nolocal.
5. Load the selected owner contract plus the no-local policy and implement the
   largest coherent slice that fits the remaining horizon without forbidden
   execution.
6. Run the **bounded static adversarial review gate** on substantive
   authored-code slices (`skills/references/adversarial-code-review-playbook.md`,
   read-only): `tools/code_antipattern_probe.py diff --base HEAD`,
   `tools/zone_memory.py check`, conditional `tools/security_pattern_probe.py
   diff --base HEAD --fail-on-incomplete`, and a fresh-context (or exposed
   cross-model) challenger. Skip for pure copy/doc `IEP-MICRO-EDIT` slices. Fix
   `P0`/`P1` findings statically before completing the claim; if a finding cannot
   be resolved safely under `#nolocal`, release the claim via `release` and
   quarantine partial notes in the handoff manifest. Inspect the diff statically,
   record `implemented — unverified`, and collect deferred verification commands
   without running them.
7. If a candidate becomes blocked or skipped mid-edit, preserve partial truth,
   release the active claim via `shipglows_blitz_claim.py release --reason ...`,
   record the entry in `.shipglows-blitz/handoffs/<run-id>.json` (`handoff-record
   --status skipped`), and immediately select the next safe candidate.
8. Move any completed owned claim to `completed`, record the slice in
   `.shipglows-blitz/handoffs/<run-id>.json` (`handoff-record --status
   applied_unverified` or `audit_only`), then continue until a terminal stop
   condition applies. Do not return to the operator merely to choose the next
   ordinary candidate.

Never edit overlapping files concurrently. Preserve unrelated changes and stop
or skip before any overwrite, deletion, checkout, reset, stash, branch/worktree
mutation, or other Git state change.

## Security and compliance lane

Static security/compliance work may inspect authorized code and governance,
write redacted findings, and apply safe local hardening that requires no secret,
runtime, provider, auth, permission, production, or destructive action. Treat
framework claims as unverified until the mapped audit and proof run later.

Do not expose exploit payloads, private data, secrets, or sensitive logs in the
portfolio report. A severe finding that cannot be remediated statically is
recorded minimally and skipped to preserve the rest of the credit window.

## Handoff

### Audit pass

After writing the handoff, the coordinator records one partial audit for each
actually reviewed theme and surface. Use the existing coordination tool
`tools/shipglows_blitz_claim.py audit-pass --root <captured-root> --run-id <run-id> --domain <cadence-id> --surface <stable-slug> --scope "<examined journeys>" --remaining "<missing coverage and tests>" --slice <reviewed-slice>`.
Repeat --slice for supporting work and reuse the same run/surface/domain when
updating. Use skills/references/audit-cadence-matrix.json (product UX maps to
experience). Never infer themes from changed filenames. Exclude incidental
fixes, skips, read-only sessions and projects without write authority. Keep
scope and remaining concise, public-safe, in the operator language. Reread
shipglows_data/workflow/AUDIT_LOG.md. Report conflicts without overwriting.
This records coverage only. Only a subsequent complete audit renews cadence.

Record the full structured portfolio in `.shipglows-blitz/handoffs/<run-id>.json`
(so post-Blitz `$shipglows verify` can verify and commit slice-by-slice, and expose
it in full only in explicit `report=agent` / `full-report` mode) grouped as:

- applied candidates and changed surfaces;
- skipped candidates and non-sensitive reasons;
- static adversarial review status per substantive code slice;
- deferred verification commands in dependency order;
- remaining lifecycle owner for every `implemented — unverified` slice;
- agent receipt and terminal stop reason.

In default `report=user` for a non-developer founder, summarize only the
user-visible portfolio outcome in **5–10 lines max** in plain product language
(what improved, applied/skipped counts, terminal stop reason, and next choice if
needed) — keep file lists, code snippets, machine gate lines, and deferred
verification commands in the handoff manifest instead of dumping them into chat
or visible coordinated threads.

Do not run deferred verification commands. Do not close selected specs, bugs,
audit findings, releases, or security/compliance claims.

## Pressure scenarios

- `BLITZ-CREDIT-PRIMARY`: after eligibility gates, a deep multi-file/security candidate outranks a trivial edit even when the trivial edit is faster.
- `BLITZ-USEFUL-NOT-BURN`: no agent, reasoning level, or output is selected solely because it consumes more credits; task difficulty and useful value own the choice.
- `BLITZ-AGENTS-USEFUL`: independent valuable missions recommend subagents, while one cohesive task remains main-only when delegation would add only overhead.
- `BLITZ-ROOT-FROZEN`: the parent and every subagent keep the launch root; sibling repositories, clones, and worktrees are never candidate sources.
- `BLITZ-FAST-TRUTH`: Fast is used only when runtime evidence says it is active; the agent never claims to self-activate it or edits user configuration.
- `BLITZ-NO-BUSYWORK`: no eligible work produces `no safe actionable work`, not invented features or verbose filler.
- `BLITZ-SKIP-CONTINUE`: one candidate needs runtime proof; preserve it as skipped and continue another independent candidate without asking.
- `BLITZ-NOLOCAL-REDUNDANT`: `shipglows blitz #nolocal` and legacy `shipglows blitz nolocal` behave exactly as `shipglows blitz`; `#local` and legacy `local` are unsupported.
- `BLITZ-CI-DEFERRED`: `shipglows blitz #ci` retains nolocal and records existing CI only as a deferred proof destination; it never triggers remote execution.
- `BLITZ-UNVERIFIED`: static edits yield `implemented — unverified` plus deferred verification commands, never a fixed/secure/compliant/closed claim.
- `BLITZ-SELF-GUARD`: a blitz run never expands its own authority, no-local policy, agent permissions, or safety guardrails.
- `BLITZ-CLAIM-DISJOINT-PARALLEL`: independent candidates reserved with non-overlapping atomic claims may run as 2–3 concurrent write workers under parent integration.
- `BLITZ-STATIC-ADVERSARIAL`: substantive authored-code slices run static adversarial review (probes + zone memory + fresh-context/cross-model challenger) before claim completion; unresolved `P0`/`P1` releases the claim and records partial notes.
- `BLITZ-SKIP-RELEASE`: a candidate skipped mid-edit releases its active claim with a secret-free reason so a later run can reclaim it.
- `BLITZ-SLICE-HANDOFF`: every applied, skipped, or audit-only slice is recorded in `.shipglows-blitz/handoffs/<run-id>.json` for slice-by-slice post-Blitz verification and commits.
- `BLITZ-PROVIDER-QUOTA-DISCIPLINE`: Blitz stays on the active provider quota and never silently spills onto an unasked paid relay.
- `BLITZ-LIVE-PRODUCT-PROMPT`: in `blitz live`, high-value product/UX/scope choices trigger one concise educational non-developer prompt (impact, trade-off, recommendation) instead of silently skipping, while disjoint safe work continues and `#nolocal` holds.
- `BLITZ-PRODUCT-UX-PRIORITY`: once baseline correctness and safety hold, product impact, customer experience, perceived performance, and software feel/delight outrank purely internal refactoring.
- `BLITZ-HIGH-YIELD-LANES`: Blitz routes content, product/UX, features/tests, and specs/security focus work through existing métier owners without creating duplicate per-focus modes.
- `BLITZ-LIVE-KICKOFF-ONLY`: `blitz live` asks brief focus/horizon kickoff prompts only when omitted; silent `blitz` starts immediately without kickoff prompts.
- `BLITZ-LIVE-NO-FALSE-CHOICE`: in `blitz live`, obvious UX/product defects, reversible micro-variants, and single-answer fixes execute directly without prompting; prompts cover one topic with 2+ genuinely defensible product directions and never offer keeping a broken state or duplicating native browser/OS controls.
- `BLITZ-USER-CONCISE-HANDOFF`: detailed per-slice diffs, file lists, code snippets, and deferred verification commands live in `.shipglows-blitz/handoffs/<run-id>.json` and `report=agent`, never dumped as developer walls of text into default `report=user` chat or visible coordinated threads.
