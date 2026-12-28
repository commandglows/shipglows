---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.13.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-28"
status: active
source_skill: 002-sg-maintain
scope: maintenance-playbooks
owner: ShipGlows
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/002-sg-maintain/SKILL.md
  - skills/references/master-workflow-lifecycle.md
  - skills/references/master-delegation-semantics.md
  - skills/references/audit-cadence-matrix.json
  - skills/references/next-outcome-selection.md
  - skills/references/vercel-cost-conscious-operations.md
  - skills/references/code-antipattern-audit-playbook.md
  - skills/references/code-and-test-tidy-playbook.md
  - skills/references/sla-slo-sli-quality-gates.md
  - skills/references/owasp-application-security-awareness.md
  - tools/code_antipattern_probe.py
  - tools/security_pattern_probe.py
  - tools/spec_delta_merge.py
  - skills/references/capability-spec-delta.md
depends_on:
  - artifact: skills/references/master-workflow-lifecycle.md
    artifact_version: "1.8.0"
    required_status: active
  - artifact: skills/references/master-delegation-semantics.md
    artifact_version: "1.8.0"
    required_status: active
supersedes: []
evidence:
  - "Operator decision 2026-12-06: preserve Hobby compatibility while auditing underused $0-included and bounded credit-covered Pro capabilities (Fluid Compute, staging env, free Viewer seats, WAF, first-year domain, Web Analytics, Speed Insights, Sandbox) with Auto-Approval seats and out-of-credit add-ons off."
  - "Operator decision 2026-09-04: Vercel Pro maintenance must optimize for measured, controlled consumption rather than speed or credit exhaustion, while preserving Hobby portability."
  - "Operator decision 2026-09-01: hygiene remains proposal-only for non-Git corrections while safe Git/GitHub convergence uses standing authority without validation prompts."
  - "2026-08-12: extracted 002-sg-maintain lane detail so its activation contract stays below the progressive-disclosure risk threshold."
  - "2026-08-16: operator approved a current-project-only, proposal-first hygiene audit."
  - "2026-08-21: operator required audit freshness to become the deterministic fallback after active conversation and tracker work are exhausted."
  - "2026-12-06: added Lane 5 (Code & Test Suite Tidy) to shipglows tidy with focused tidy code and tidy tests scopes, parallel fast read-only scouts, protected guards, and measured before/after reporting."
next_review: "2026-11-12"
next_step: "/103-sg-verify maintenance-playbooks"
---

# Maintenance Playbooks

## Context Discovery

Before triage, inspect only evidence relevant to the selected lanes: current project and git state; documented development mode and package scripts; bug files then the optional bug index; recent tests; local tasks and audit log; active specs; and the applicable docs/governance surfaces (`AGENTS.md`/`CLAUDE.md`, technical/editorial maps, claim register, `SECURITY.md`, `.env.example`). Compare audit-log dates with `skills/references/audit-cadence-matrix.json` through `tools/audit_cadence_status.py`; complete pending partial checks without renewing full dates. Event-triggered, never-run, and overdue domains are freshness findings, while project governance may declare stricter intervals. Use focused discovery rather than treating an absent optional tracker as negative evidence.

## Quick Triage

`quick` is read-only. Inspect bugs, tasks, audit freshness, docs, dependencies, check coverage, and development-mode state; return the three highest-value maintenance actions with their owner routes. Classify documentation findings as bootstrap gap, migration debt, drift, or non-compliance. Rank event-triggered and overdue audits through the shared matrix without inventing severity. Do not launch audits, edits, installs, commits, or ships. When the project declares Dev severity SLA triage/fix windows or internal SLO budgets (`skills/references/sla-slo-sli-quality-gates.md`), surface overdue P0/P1 items and repeated SLO drift in the top maintenance actions without inventing contractual SLAs.

## Current-Project Hygiene

`hygiene` is a comprehensive read-only audit, not the abbreviated `quick`
triage and not the mutating `full` lifecycle. Inspect the current project only:

- Git and temporary worktree residue, using local status, refs, worktree metadata, and already available PR evidence without an implicit fetch, plus `tools/git_storage_check.py` for local storage upkeep (`git worktree prune`, `git gc`) routed to `shipglows git` when due
- dependencies and supply-chain posture
- security and trust-boundary gaps (including read-only `tools/security_pattern_probe.py scan` routed to `010-sg-technical audit` or `deps`, separating verified findings from advisory supply-chain hygiene gaps such as missing GitLeaks or dependency release-age cooldown; on Astro sites, also run read-only `shipglows-analytics-audit site .` via `cli/shipglows-analytics-audit.sh` to check CNIL exemption, non-exempt trackers such as `onthe.io` / `/a/s.js` / duplicate `@vercel/analytics`, opt-out presence, and CSP compatibility with `https://api.contentglows.com`; when newsletter signup or archive surfaces exist, also run read-only `shipglows-email-audit site .` via `cli/shipglows-email-audit.sh` to check `@shipglows/astro-email`, fail-closed Turnstile gating, CSP3 compatibility with `https://www.commandglows.com` and `https://challenges.cloudflare.com`, and broken archive anchors)
- product lifecycle hygiene on repositories with `.shipglows.product-updates.json` (read-only `shipglows-product-audit site .` via `cli/shipglows-product-audit.sh`, or `portfolio` in fleet upkeep, surfacing stale/draft updates, missing `/roadmap.json` CORS, unlinked shipped roadmap items, broken `shippedIn`/`relatedRoadmap` links, and Flutter app parity or version drift)
- documentation and governance drift, plus the read-only workflow tidy inventory (`tools/project_docs_tidy_audit.py`) as a proposal when its `--check` or the `workflow-tidy` cadence says due, and the read-only spec audit `python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/spec_delta_merge.py" --audit shipglows_data/workflow/specs` whose findings (invalid living spec, missing capability delta, closed spec with an unmerged delta) route to `100-sg-spec` or `104-sg-end` per `skills/references/capability-spec-delta.md`
- checks, audits, and quality debt, including read-only `tools/code_antipattern_probe.py scan --with-graph` (guided by `skills/references/code-antipattern-audit-playbook.md`) to surface Git churn × complexity hotspots, structural/duplication debt, AI false-guardrails (`cosmetic_tests`, `silent_fallbacks`, `premature_abstractions`, `unsafe_type_bypasses`, `module_mocking`, `quadratic_accumulators`, `ai_code_slop`), and slow/flaky, disabled, or type-redundant test bloat (`flaky_timer_tests`, `type_redundant_tests`, `disabled_or_focused_tests`) as a proposal routed to `010-sg-technical audit` or `tidy code` / `tidy tests`
- service-level drift and declared Dev/Perf SLA/SLO health (`skills/references/sla-slo-sli-quality-gates.md`): overdue P0/P1 fixes, sustained SLO error-budget burn, or missing pinned median baselines routed as proposals to `003-sg-bug`, `010-sg-technical performance`, or `405-sg-prod`
- stale generated, cache, build, or task residue only when ownership and disposability can be classified without deleting it

Deduplicate findings by evidence identity, rank them by risk and leverage, name
their normal owner route, and return one grouped correction proposal. Distinguish
verified findings, freshness gaps, unavailable-tool gaps, and informational
notes. Zero findings returns a clean verdict; one or many findings retain the
same report shape.

No non-Git correction is authorized by the hygiene invocation. Do not install,
edit, fix, migrate, deploy, or delete application or content artifacts. Those
corrections require their normal owner contract. Ordinary Git/GitHub
stewardship remains standing authority: the audit may fetch/prune and route
proven reconciliation or cleanup to `shipglows git` without a validation
prompt. Never invoke native `git clean`; `shipglows hygiene git` instead routes
to the safe Git lifecycle, which proves ownership and integration, preserves
unique or ambiguous state, and records a terminal disposition.

## Tidy Lane

`tidy` (aliases `shipglows tidy`, `ménage`) brings the current project back to a light, at-rest state. It is the operator-facing entrypoint for cleanup that closure, next-outcome selection, and maintenance otherwise trigger by project activity. Optional focused scopes narrow execution without changing safety gates: `tidy code` (Code & Test Suite Tidy Tracks A + B), `tidy tests` (Track B test-suite pruning only), `tidy docs`, and `tidy git`.

1. **Inventory, read-only, together:** `tools/project_docs_tidy_audit.py .` (workflow docs and specs), `python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/spec_delta_merge.py" --audit shipglows_data/workflow/specs` (living specs and capability deltas; a spec it reports is never deleted by this run), `tools/git_resting_state.py . --integration <canonical integration branch>` (worktrees, branches, pull requests, upstream drift), `tools/git_storage_check.py .` (worktree prune, gc), when the project is ShipGlows itself `tools/orphan_reference_audit.py`, and **Lane 5 — Code & Test Suite Tidy** (`skills/references/code-and-test-tidy-playbook.md` + `tools/code_antipattern_probe.py scan` + `skills/references/dead-code-obsolescence-audit.md`) covering confirmed dead/obsolete code (Track A) and taxonomy-first test-suite signal-to-noise pruning across the 7 low-signal categories (Track B, using parallel fast read-only scouts when suite size repays fan-out and capturing baseline file/test counts and measured suite duration or `not_measured` under `#nolocal`).
2. **Triage** each lane with its owner rules: `300-sg-docs` TIDY MODE for workflow docs, the Resting State of `git-temporary-artifact-lifecycle.md` for Git artifacts, the storage check's prescribed commands, the value triage of `dead-code-obsolescence-audit.md` (`reconnect -> merge -> retain -> delete`) for orphan skill docs and confirmed dead/obsolete code, and the 4-outcome test triage (`keep` / `merge` / `stabilize` / `delete`) honoring the Hard Protection List (executable laws, security/tenant/billing guards, `BUG-ID`/pinned-seed regressions, untrusted-boundary contracts, Atlas verification harnesses) with zero arbitrary deletion quotas.
3. **One approval packet** for the whole run, grouped by lane: what converges automatically under standing Git authority, and what needs approval (deletions, merges of work this run does not own, `dormant` decisions, plus Track A/B code and test-suite `merge` / `stabilize` / `delete` proposals and a compact `Dismissed / Retained` ledger of kept protected/high-signal items). Never split it into several questions.
4. **Apply** through the owners in this order: Git convergence and storage upkeep, then documentation merges, then `reconnect`/`merge`/`stabilize` edits before deletions in one reversible commit per lane whose message lists every deleted path/symbol (code cleanup commit separate from test-suite pruning commit). Untracked files are never deleted.
5. **Report** before/after sizes, test count and measured suite duration delta (or `not_measured`), probe signal deltas, protected-guards intact confirmation, what converged, what was stabilized/merged/deleted (with the recovery commits), what remains and why, and end with `Git: at rest on <branch>` or the remaining proposal.

Tidy never archives, rewrites history, force-pushes, or uses expiring-now Git commands.

**Machine lane (Windows DevServer host):** tidy also runs `s disk` (read-only) and reports free space, cache sizes, forgotten dev sessions, stale ignored build outputs, and unpinned Gradle versions. Its plan joins the same approval packet and is applied only through `s disk clean`; never delete caches, stores, or virtual disks by path. When `s disk schedule` is not registered, propose it once.

## Full Lane Order

For broad maintenance, collect independent read-only evidence first, then sequence dependent owner work:

```text
003-sg-bug -> 010-sg-technical deps -> 300-sg-docs update/audit [-> 300-sg-docs tidy]
-> 105-sg-check nofix -> 010-sg-technical audit or 400-sg-audit
-> 010-sg-technical migrate candidates -> 106-sg-fix/001-sg-build
-> 011-sg-pilotage tasks -> 103-sg-verify -> 004-sg-deploy/005-sg-ship
```

Run `300-sg-docs tidy` inside the docs lane whenever `python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/project_docs_tidy_audit.py" . --check` reports `due` (operational trigger, primary) or `tools/audit_cadence_status.py` reports the `workflow-tidy` domain overdue (time backstop); its own approval packet still gates every move, and a declined or deferred packet is reported, not retried in the same run.

Use the shared lifecycle for readiness, validation, documentation reflection, closure, and ship; the `010-sg-technical audit` / `400-sg-audit` pass includes the `Anti-Pattern & Risk Gate` and Git churn × complexity hotspots. A finding crosses the implementation threshold when it is not safely resolved as factual read-only reporting and needs a durable work item or write.

## Delegated Roles

Load the matching `$SHIPGLOWS_ROOT/skills/references/subagent-roles/` contract when delegating: `technical-reader.md` for technical documentation impact, `editorial-reader.md` for public-content/claim impact, `sequential-executor.md` for one bounded write mission, and `integrator.md` for cross-output coherence.

- Triage Reader: read-only bugs, dependencies, docs, checks, audits, migrations, security, specs, and project mode; returns a ranked plan.
- Lane Executor: owns exactly one bounded write set through the selected owner.
- Technical and Editorial Readers: produce documentation, editorial, and claim-impact plans where relevant.
- Integrator: consolidates evidence, runs focused proof, and decides whether verification may begin.
- Ship Executor: uses `004-sg-deploy` for deployment proof or `005-sg-ship` for bounded repo/docs/tooling changes.

Every delegated mission states the project root, active spec or mini-contract, mission, owned and forbidden surfaces, validation commands, report mode, and stop conditions.

## Security Lane

`security` first reviews bug files, then the optional bug index, for open high/critical security, auth, permission, data, webhook, or secret issues. Identify whether the project exposes auth, payments, webhooks, public APIs, multi-tenant data, admin actions, or production secrets. Load `skills/references/owasp-application-security-awareness.md` and run read-only `tools/security_pattern_probe.py scan` as deterministic baseline evidence feeding `010-sg-technical audit` (code-level authn/authz, tenant/trust boundaries, secrets, webhooks, destructive actions, validation, secure failure, abuse resistance, shared-package isolation, sensitive-route headers/trackers) and `010-sg-technical deps` (dependency, release-age cooldown, secret-scanning guard, and supply-chain posture).

Agent fast path: when the current agent is Claude Code and its built-in `/security-review` command is callable, run it first on the pending branch changes as a vulnerability-finding pass, then feed its findings into the `010-sg-technical audit` OWASP Security Gate for triage, remediation, and verification. `/security-review` covers the diff only, uses the operator's Claude subscription, and never replaces the full audit or the dependency lane. On any other agent, or when the command is not callable, follow the `010-sg-technical audit` and `deps` route directly; never invoke a hosted or CI security scanner without operator approval.

Create or continue a spec when remediation crosses the chantier threshold; execute only safe remediations through bounded owners. Verify and ship only when the security, dependency, documentation, and check gates pass. Missing `SECURITY.md`, `.env.example`, development mode, or preview-proof policy are gaps, not vulnerabilities by themselves. Recommend a dedicated security audit skill only when repeated security-only work proves that need; do not create it from this lane.

## Vercel Economy Lane

When Vercel is declared, load `skills/references/vercel-cost-conscious-operations.md`. In quick or hygiene mode, inspect only available project policy and provider evidence; do not mutate the account. Report plan-policy gaps, Standard/Enhanced/Turbo choice, concurrency mode, skipped/superseded build posture, spend ownership, current and projected usage when callable evidence exists, top resource contributors, preview protection, WAF review state, observability fit, and paid add-ons. Preserve Hobby compatibility as the baseline and never recommend consuming credit merely because it is included. When `vercel_plan: pro` is declared, also flag underused $0-included features (Fluid Compute, 1 `staging` custom environment, free Viewer seats, staged WAF, free first-year domain, Spend Management alerts, Auto-Approval Developer seats OFF) and bounded credit-covered value (Speed Insights, Sandbox; never recommend Vercel Web Analytics on Astro sites covered by `@shipglows/astro-analytics`) while keeping out-of-credit add-ons off. Provider usage, billing, firewall, or protection state that is configured but not callable remains an evidence gap.

In mutating maintenance, changing spend thresholds, billing, add-ons, build settings, deployment protection, WAF rules, domains, environments, or production availability retains its explicit provider/security authority. A spend webhook may open a redacted finding through a separately approved receiver, but it never silently pauses or resumes projects.

## Detailed Report

User mode reports the chantier, verdict, project, result (`completed`, `verified`, `shipped`, `ship-ready`, `needs attention`, or `blocked`), topology, agents, lifecycle, checks, ship route, security posture, and proof gaps. Agent/handoff mode may include file/tracker evidence, the complete bug/dependency/docs/audit matrix, per-domain routes, proposed tracker entries, delegated missions, and validation/ship gates.
