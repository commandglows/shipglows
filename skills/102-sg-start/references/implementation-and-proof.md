---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.9.0"
project: shipglows
created: "2026-08-12"
updated: "2026-12-28"
status: active
source_skill: 102-sg-start
scope: 102-sg-start-implementation-proof
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/102-sg-start/SKILL.md
  - skills/references/responsive-layout-composition-playbook.md
  - skills/references/code-antipattern-audit-playbook.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/sla-slo-sli-quality-gates.md
  - skills/references/zone-memory-and-impact-gate.md
  - skills/references/shared-capabilities-reuse-gate.md
  - skills/references/app-verification-harness.md
  - skills/references/long-chantier-execution-fidelity.md
  - tools/code_antipattern_probe.py
  - tools/security_pattern_probe.py
  - tools/zone_memory.py
  - tools/shared_capabilities.py
  - tools/shipglows_app_verify.py
  - tools/chantier_decision_log.py
depends_on: []
supersedes: []
evidence:
  - "START-AUTO-VERIFY-ELIGIBLE and START-AUTO-VERIFY-SKIPPED preserve proof ownership."
next_step: none
---

# Implementation And Proof

Immediately before writing, apply the implementation-excellence classification and start receipt selected by `SKILL.md`, then load only its directly applicable shared contracts and the execution contract. Run any Atlas protection preflight and check matching active zone memory (`python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" list --path "<target>" --json` or `zone_memory_lookup` MCP per `skills/references/zone-memory-and-impact-gate.md`) against every intended path before mutation so `blocking` invariants and `Ruled Out` decisions hold upfront. Before creating a reusable brick or editing a shared engine package, check `shared_capabilities_search` / `shared_capabilities_impact` per `skills/references/shared-capabilities-reuse-gate.md`.

Implement one bounded slice at a time. Preserve user changes, the promised outcome, dependency versions, security boundaries, observable success/failure, diagnostics, documentation coherence, and project conventions. Note any spotted out-of-scope adjacent defect without fixing it unprompted. Keep protected law/invariant tests separated and intact (never weaken law assertions or use `.only`/unjustified `.skip` to pass; explain why before editing a genuinely wrong test); apply `skills/references/executable-invariants-and-property-testing.md` proportionally to critical parsers, ledgers, state machines, and concurrency (pinning any shrunk counterexample plus deterministic seed as a regression case and declaring checked vs unchecked proof boundaries). When an error, operator correction, or undocumented repo trap surfaces, capture one imperative rule in `CLAUDE.md` `## Failure Log` (or a scoped `guidance` entry in `shipglows_data/memory/` per `skills/references/zone-memory-and-impact-gate.md`) in the same commit and mention it in the summary. When the project declares per-surface harnesses under `shipglows_data/workflow/verification/*.md` or an Atlas, consult `skills/references/app-verification-harness.md` and pass `tools/shipglows_app_verify.py validate|audit-diff` (never deleting or weakening assertions without an authorized spec change). On multi-step chantiers, track skips and consecutive failed hypotheses through `skills/references/long-chantier-execution-fidelity.md` (`tools/chantier_decision_log.py`) and challenge the premise after two consecutive failures on the same hypothesis. Update durable progress only after actual completion. On scope growth, stop before the newly classified write, load its applicable contracts, and extend proof. Stop on conflicting contracts, new side effects, missing authority, or proof that cannot support the promised result.

At an explicit checkpoint, enforce the `Implementation Excellence Gate` against the actual diff and run focused checks matching the chosen proof path: user outcome, success and error behavior, authoritative persistence plus no-workaround E2E honesty on cross-layer flows, touched tests/lint/types/syntax, linked consumers, documentation coherence, and applicable security/abuse, UI drift, responsive composition (`$SHIPGLOWS_ROOT/skills/references/responsive-layout-composition-playbook.md`: intrinsic wrapping, alignment, `320/390/768/1024/1366px` web or compact/medium/expanded Flutter), runtime/Sentry, browser/auth, or checklist evidence. On any feature reading data, complete an explicit **data-read performance pass** (SQL/index shape, bounded pagination without `SELECT *`, `EXPLAIN ANALYZE` above ~10k rows, latency vs budget) and report what was checked; when performance, tail-latency, or reliability budgets apply, verify them per `skills/references/sla-slo-sli-quality-gates.md` against pinned baselines using the median of >=3 comparable runs. On substantive authored-code diffs, commits, or commit batches (skipping branch-free copy/doc `IEP-MICRO-EDIT` changes), also run read-only `tools/code_antipattern_probe.py diff --base <ref> [--head <ref>]`, plus `tools/security_pattern_probe.py diff --base <ref> [--head <ref>]` on security-relevant diffs, and `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (or `precommit_impact_check` MCP per `skills/references/zone-memory-and-impact-gate.md`) paired with a bounded adversarial review pass (`skills/references/adversarial-code-review-playbook.md`) by default before committing the milestone or marking the slice ready for verification (`--base HEAD` on uncommitted changes, as well as `--base <ref> [--head <ref>]` on commit batches; skip when already passed on the exact unchanged diff)—fixing any `P0 Blocker`/`P1 High` finding before commit unless explicitly bypassed by the operator, stopping on `verdict=blocked` unless explicitly human-overridden (`--override id=reason`), verifying surfaced `direct_dependents`, `affected_routes`, and `docs_to_align`, and catching complexity/nesting regressions, stubs, silent fallbacks, `log_and_swallow`, unjustified type bypasses (`unjustified_ts_expect_error`, `explicit_any_annotation`), quadratic accumulators, cosmetic/module-mocked tests, wall-clock `flaky_timer_tests`, internal `type_redundant_tests`, `disabled_or_focused_tests`, `ai_code_slop` (elision/chat residue, `useless_catch_rethrow`, conditional empty-object spreads, redundant booleans, Python mutable defaults/unguarded inline imports, internal wildcard barrels, undisposed Flutter controllers), speculative shims/unsolicited adjacent edits, or logic/security gaps. Passing technical checks alone does not prove compliance with the preflight or hosted, auth, production, device, manual, security, or product behavior.

For `local`, run suitable local proof. For preview-push or hosted-only behavior, finish bounded local checks then route through `005-sg-ship -> 405-sg-prod` before browser/manual proof. Hybrid mode keeps hosted/auth/serverless differences on that hosted path.

## Auto-Verify Scenarios

`START-AUTO-VERIFY-ELIGIBLE`: report `auto-verify: run` only when one ready spec owns the work, implementation/local checks passed, and remaining verification is defined, local, tool-backed, non-destructive, and decision-free.

`START-AUTO-VERIFY-SKIPPED`: report `auto-verify: skipped` plus `owner_skill`, `scenario`, and `target_or_environment` for preview/production, browser/auth, Sentry, manual/device, secret, ship, provider, data-mutation, or other external proof. Route non-auth browser to `108-sg-browser`, auth/session/provider to `109-sg-auth-debug`, hosted truth to `405-sg-prod`, durable manual QA to `107-sg-test`, and broader verification to `103-sg-verify`.

Auto-verify never commits, pushes, ships, deploys, mutates external state, prompts for secrets, closes the chantier, or upgrades implementation to verified.
