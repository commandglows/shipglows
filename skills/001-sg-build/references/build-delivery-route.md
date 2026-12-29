---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.6.0"
project: shipglows
created: "2026-08-12"
updated: "2026-12-28"
status: active
source_skill: 001-sg-build
scope: build-delivery-route
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/zone-memory-and-impact-gate.md
  - skills/references/app-verification-harness.md
  - skills/references/long-chantier-execution-fidelity.md
  - skills/references/pre-build-prototype-and-dogfooding-gate.md
  - skills/references/pre-gtm-launch-readiness-gate.md
  - skills/references/testing-strategy-and-e2e-playbook.md
  - skills/references/ai-llm-agent-engineering-playbook.md
  - tools/code_antipattern_probe.py
  - tools/security_pattern_probe.py
  - tools/zone_memory.py
  - tools/shipglows_app_verify.py
  - tools/chantier_decision_log.py
depends_on: []
supersedes: []
evidence:
  - "BUILD-PROOF-OWNER and BUILD-CONTINUE-THROUGH-SHIP preserve lifecycle continuation."
next_step: none
---

# Build Delivery Route

Run `102-sg-start` only from a ready contract, then judge remaining evidence through `103-sg-verify`. Local `auto-verify: run` satisfies only the named local checks, never full lifecycle verification. For long multi-batch builds, enforce verbatim step tracking, explicit `skip: <reason>`, and the 2-failure premise challenge per `skills/references/long-chantier-execution-fidelity.md` (`tools/chantier_decision_log.py`). On app surfaces with `shipglows_data/workflow/verification/*.md` or Atlas coverage, verify `tools/shipglows_app_verify.py validate|sync-check|audit-diff` (`skills/references/app-verification-harness.md`) before closure.

`BUILD-PROOF-OWNER`: route non-auth browser evidence to `108-sg-browser`, auth/session/callback/provider/tenant/protected routes to `109-sg-auth-debug`, hosted runtime/deployment truth to `405-sg-prod`, and durable manual QA/retest to `107-sg-test` (load `testing-strategy-and-e2e-playbook.md` for Playwright E2E/mutation/ZOMBIES test strategy and `ai-llm-agent-engineering-playbook.md` §5 for LLM regression harnesses), always with scenario and target/environment. Preview-required flows use bounded ship then hosted proof. Failed or partial proof returns to correction or explicit risk decision before closure.

Evaluate `008-sg-customer` when a feature changes setup, first-run/empty state, permissions, integrations, settings, multi-step discovery, public promises, or support expectations. Route onboarding before closure when acceptance requires it; otherwise suggest only material adoption gains.

On user-facing product milestones, run a milestone **dogfooding** pass per `$SHIPGLOWS_ROOT/skills/references/pre-build-prototype-and-dogfooding-gate.md` (exercising the real value loop end-to-end before advancing to the next milestone or traffic launch), and route first public launches or pricing/payment changes through `$SHIPGLOWS_ROOT/skills/references/pre-gtm-launch-readiness-gate.md` before declaring launch readiness.

`BUILD-CONTINUE-THROUGH-SHIP`: before committing substantive code changes (defaulting to `--base HEAD` on uncommitted diffs, and on commit batches before closure or shipping; skipping branch-free copy/doc `IEP-MICRO-EDIT` changes or already-reviewed unchanged diffs), run a bounded read-only adversarial review (`skills/references/adversarial-code-review-playbook.md` + `tools/code_antipattern_probe.py diff --base <ref> [--head <ref>]`, plus `tools/security_pattern_probe.py diff --base <ref> [--head <ref>]` on security-relevant diffs) paired with `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (`skills/references/zone-memory-and-impact-gate.md`) and route any `P0 Blocker`/`P1 High` finding (including `ai_code_slop` regressions or unsolicited adjacent edits) or `verdict=blocked` zone invariant (unless explicitly bypassed, risk-accepted, or operator-overridden) back to repair before commit, closure, or shipping. After verification passes, orchestrate `104-sg-end`, then `005-sg-ship` with chantier-bounded staging. Never ship unrelated dirty files or use all-dirty authority implicitly. Do not end with closure/ship as a manual operator command unless a named stop condition blocks automatic continuation. Under operator rules requiring per-change local commits and explicit push approval, commit every completed in-scope slice or small isolated change locally on the current branch before handoff (exact scope, no AI credit, never commit broken work) and never push without explicit operator instruction.

