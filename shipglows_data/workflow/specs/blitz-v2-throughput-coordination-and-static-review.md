---
artifact: spec
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-26"
status: completed
source_skill: 900-shipglows-core
scope: blitz-v2-throughput-coordination-and-static-review
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shipglows_blitz_claim.py
  - tools/test_shipglows_blitz_claim.py
  - skills/references/no-local-execution-policy.md
  - skills/references/mutation-blitz-authority.md
  - skills/references/master-delegation-semantics.md
  - skills/references/skill-invocation-registry.json
  - skills/708-sg-blitz/SKILL.md
  - skills/708-sg-blitz/references/blitz-credit-window-playbook.md
  - skills/708-sg-blitz/references/blitz-session-coordination.md
  - skills/708-sg-blitz/README.md
  - shipglows_data/technical/operator-guides/skill-launch-cheatsheet.md
  - skills/references/question-contract.md
  - skills/references/decision-quality-contract.md
  - skills/references/entrypoint-special-modes.md
  - tools/test_shipglows_blitz_nolocal_contract.py
depends_on: []
supersedes: []
evidence:
  - "2026-12-26 operator approval of Blitz v2 full pack inside shipglows main (local commit only, no push, no edits to other repositories)."
  - "Pre-change audit found 18/29 workspace repositories lacked .shipglows-blitz ignore rules, 1 stale active claim on claiire (2026-11-26), no claim list/release/prune/handoff subcommands, two internal contradictions (multi-root authority and decision log / static probes under #nolocal), and missing registry gates on 708-sg-blitz."
next_review: "2027-06-26"
next_step: "none"
---

# Blitz v2: Throughput, Coordination, and Static Review

## Goal

Upgrade `shipglows blitz` (`708-sg-blitz`) strictly within `C:\Users\Diane\ShipGlows\shipglows` on `main` so credit-window runs deliver higher useful output per wall-clock minute without weakening `#nolocal`, root confinement, or operator safety gates.

## Five Pillars

1. **Repo-local coordination & recovery (`tools/shipglows_blitz_claim.py`)**
   - Automatically append `/.shipglows-blitz/` to repo-local `.git/info/exclude` (symlink-checked, confined to git dir, never mutating tracked `.gitignore`) only during mutating claim/handoff operations when `git check-ignore` is false.
   - Add UTC `created_at` / `updated_at` timestamps to claim payloads while keeping `version: 1`.
   - Add strictly read-only `list` (with `--stale-hours`, default `12.0`), owner-scoped `release` (archives to `released/` and frees candidate for re-claim), explicit operator-approved `prune --operator-approved` (never silent), and ignored slice-by-slice handoff manifests at `.shipglows-blitz/handoffs/<run-id>.json` (`handoff-record` / `handoff-show`).
   - Enforce secret and control-character rejection (`SECRET_RE`) plus root confinement on all free-text fields and paths.

2. **Cross-surface contract alignment**
   - Align `skills/references/no-local-execution-policy.md` so ShipGlows control-plane helpers (`shipglows_blitz_claim.py`, `chantier_decision_log.py`) and read-only stdlib probes (`code_antipattern_probe.py`, `security_pattern_probe.py`, `zone_memory.py check`, `editorial_slop_probe.py`, `council_synthesis.py`, `shipglows capabilities search|impact`) are explicitly permitted static/control-plane operations.
   - Align `skills/references/mutation-blitz-authority.md` with declared multi-root chantiers (frozen current Git top-level plus operator-named or chantier-required roots, claims/handoffs per root) and claim-disjoint parallel write workers; update SHA-256 fixture `tools/fixtures/mutation_authority_extracted_sections.json`.
   - Align `skills/references/master-delegation-semantics.md` and register `authority`, `adversarial-code-review`, and `multi-model-council` gates on `708-sg-blitz` in `skills/references/skill-invocation-registry.json`.

3. **Claim-disjoint parallel write pipeline**
   - Allow 2–3 concurrent write subagents across independent candidates when file ownership is disjoint and atomically reserved via `shipglows_blitz_claim.py` before dispatch (or via ready spec `Execution Batches`).
   - Pair with read-only discovery fan-out and overlapping read-only static adversarial review of slice N while slice N+1 begins.

4. **Static adversarial review & slice handoff**
   - Require a bounded read-only static adversarial review on substantive authored-code slices (`code_antipattern_probe.py diff`, `zone_memory.py check`, conditional `security_pattern_probe.py diff`, fresh-context or cross-model challenger when exposed) before completing the claim.
   - Fix `P0`/`P1` statically or release the claim and quarantine partial notes in `.shipglows-blitz/handoffs/<run-id>.json`.

5. **Multi-facet static opportunity sweep & provider-quota discipline**
   - When ready specs run dry, run a multi-facet static sweep (architecture/DRY reuse, OWASP static hardening, UX/a11y/SEO static checks, ready spec drafting, unit/property test authoring for later `#local` proof, content/i18n quality via `editorial_slop_probe.py`).
   - Keep runtime/Fast guidance runtime-agnostic and enforce active-provider quota discipline (never silently spill onto an unasked paid relay such as Grok; use cross-model challengers only when exposed and value-justified).

6. **Interactive presence mode (`blitz live`) & product/UX/feel priority**
   - `shipglows blitz live` (`present`/`présent`/`interactif`) switches operator-owned product, UX, performance/feel, or scope choices from skip-only to live integrated prompts (`question-contract.md` + `strategic-choice-contract.md`, gate `live-questions`) while disjoint safe lanes continue and `#nolocal` holds.
   - Anchor concise, educational non-developer framing (1–2 plain sentences explaining customer impact, feel/performance, and trade-off before the recommendation) in `question-contract.md` and `C:\Users\Diane\.shipglows\AGENTS.md`.
   - Anchor product impact, customer experience, perceived performance, and software feel/delight at the top of `decision-quality-contract.md` and Blitz's priority ordering, ahead of purely internal refactoring once baseline correctness and safety hold.

## Non-Goals

- Never weaken `#nolocal` (no project builds, tests, project linters, typechecks, installs, servers, browsers, commits, pushes, or external writes).
- Never silently reclaim, expire, or delete an active claim.
- Never manufacture work, reasoning, or agents to consume credits.
- Never edit other workspace repositories (including `claiire` or its active claim).
- Never push or modify branches/worktrees.

## Pressure Scenarios

- `BLITZ-AUTO-EXCLUDE`: mutating claim on a repo without `.shipglows-blitz/` in `.gitignore` writes `.git/info/exclude`, leaves `git status --porcelain` empty, and succeeds.
- `BLITZ-LIST-STALE-READONLY`: `list` reports active claim age and `stale` flag without creating directories or modifying `.git/info/exclude`.
- `BLITZ-SKIP-RELEASE`: owner releases a mid-slice skipped claim with a secret-free reason; candidate becomes re-claimable; non-owner release fails.
- `BLITZ-PRUNE-GATED`: `prune` fails without `--operator-approved` and archives to `released/` with `--operator-approved`.
- `BLITZ-SLICE-HANDOFF`: `handoff-record` upserts slice entries atomically inside `.shipglows-blitz/handoffs/<run-id>.json`, rejects escaping paths and secrets; `handoff-show` stays read-only.
- `BLITZ-CLAIM-DISJOINT-PARALLEL`: independent non-overlapping candidates backed by atomic claims may run concurrently under parent integration.
- `BLITZ-STATIC-ADVERSARIAL`: substantive authored-code slices undergo static adversarial review before claim completion.
- `BLITZ-PROVIDER-QUOTA-DISCIPLINE`: Blitz stays on the active provider unless cross-model review is explicitly exposed and justified; never silently spills onto an unasked paid relay.
- `BLITZ-LIVE-PRODUCT-PROMPT`: in `blitz live`, high-value product/UX/scope choices trigger one concise educational non-developer prompt instead of skipping, while disjoint safe work continues and `#nolocal` holds.
- `BLITZ-PRODUCT-UX-PRIORITY`: once baseline correctness and safety hold, product impact, customer experience, perceived performance, and software feel/delight outrank purely internal refactoring.

## Verification Plan

- Unit & contract suites: `tools/test_shipglows_blitz_claim.py`, `tools/test_shipglows_blitz_nolocal_contract.py`, `tools/test_shared_authority_reporting_loading.py`, `tools/test_master_delegation_contract.py`, `tools/test_skill_activation_budget.py`, `tools/test_skill_activation_graph.py`, `tools/test_execution_posture_tags.py`, `tools/test_chantier_decision_log.py`, `tools/test_help_invocation_parity.py`.
- Graph & budget gates: `tools/skill_invocation_check.py --audit-graph`, `tools/skill_activation_budget.py --scenario authority-blitz-selection --format json`, `tools/reference_anchor_lint.py`, and `skills/708-sg-blitz/SKILL.md` <= 9,000 LF chars.
- Pre-commit adversarial probes: `code_antipattern_probe.py diff --base HEAD`, `security_pattern_probe.py diff --base HEAD --fail-on-incomplete`, and `zone_memory.py check --path tools/shipglows_blitz_claim.py --json`.

## Proof Summary

- 13 unit & contract suites passed: `Ran 109 tests in 97.790s — OK` (`test_shipglows_blitz_claim`, `test_shipglows_blitz_nolocal_contract`, `test_shared_authority_reporting_loading`, `test_master_delegation_contract`, `test_skill_activation_budget`, `test_skill_activation_graph`, `test_execution_posture_tags`, `test_chantier_decision_log`, `test_help_invocation_parity`, `test_progressive_question_loading`, `test_question_validation_git_autonomy_contract`, `test_decision_quality_progressive_contract`, `test_strategic_choice_contract`).
- Activation graph audit: `status: valid` (54/54 experts owned, 174 resource artifacts, 0 cycles, 0 errors).
- Budget scenarios: `authority-blitz-selection` (`7065` tokens, `26.9%` reduction, `within_budget`), `common-resume-missing` (`19092` tokens, `25.3%` reduction, `within_budget`), `planning-project-question` (`6761` tokens, `33.7%` reduction, `within_budget`).
- Entry/reference char caps: `skills/708-sg-blitz/SKILL.md` (`8847/9000`), `skills/references/question-contract.md` (`6023/6088`), `skills/references/decision-quality-contract.md` (`5413/5664`).
- Pre-commit probes (`--base HEAD`): `code_antipattern_probe.py` reported 0 structural regressions and 0 AI guardrail regressions; `security_pattern_probe.py --fail-on-incomplete` reported 0 findings (`Completeness: complete`).
- Global preference line updated in `C:\Users\Diane\.shipglows\AGENTS.md` (outside Git).
- Not run / deferred: `zone_memory.py check` timed out locally before cancellation; no push performed; `claiire` active claim untouched.
