---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-06"
status: active
source_skill: 010-sg-technical
scope: sla-slo-sli-quality-gates
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/002-sg-maintain/references/maintenance-playbooks.md
  - skills/003-sg-bug/references/bug-state-routing.md
  - skills/004-sg-deploy/references/release-confidence-workflow.md
  - skills/004-sg-deploy/references/release-rollback-recovery.md
  - skills/010-sg-technical/references/performance-audit-playbook.md
  - skills/010-sg-technical/references/technical-audit-protocol.md
  - skills/100-sg-spec/SKILL.md
  - skills/100-sg-spec/references/spec-contract-authoring.md
  - skills/101-sg-ready/references/readiness-risk-review.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/103-sg-verify/references/verification-baseline.md
  - skills/103-sg-verify/references/verification-excellence.md
  - skills/400-sg-audit/references/audit-consolidation-and-proof.md
  - skills/405-sg-prod/references/prod-health-and-proof.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/spec-driven-development-discipline.md
  - shipglows_data/workflow/playbooks/maintenance-freshness-and-dependency-operations-playbook.md
  - shipglows_data/workflow/checklists/maintenance-freshness-and-dependency-operations-checklist.md
  - shipglows_data/workflow/playbooks/performance-project-readiness-and-monitoring-playbook.md
  - shipglows_data/workflow/checklists/performance-project-readiness-and-monitoring-checklist.md
  - shipglows_data/workflow/playbooks/production-health-and-operations-playbook.md
  - shipglows_data/workflow/checklists/production-health-and-operations-checklist.md
  - shipglows_data/workflow/playbooks/technical-project-readiness-and-operations-playbook.md
  - shipglows_data/workflow/checklists/technical-project-readiness-and-operations-checklist.md
  - templates/bug_record.md
  - templates/spec.md
  - templates/verification_report.md
  - tools/test_invariants_pbt_and_sla_contract.py
depends_on: []
supersedes: []
evidence:
  - "Operator request 2026-12-05: absorb Dev & QA SLA/SLO/SLI quality gates and Bend 2 pinned multi-run median benchmark gates into ShipGlows Core skills and operational playbooks."
  - "Inspired by Dev & QA/Perf SLA/SLO/SLI practices (severity-tiered dev response/fix commitments, tail-latency p95/p99 and load gates, formal remediation triggers) and Bend 2 gates/perf.ts (pinned hardware baselines evaluated via medians of at least 3 runs)."
next_review: "2027-06-05"
next_step: none
---

# SLA, SLO, And SLI Quality Gates

Credit and inspiration boundary: adapted from standard **Dev & QA/Perf SLA/SLO/SLI practice** and **Bend 2** (`gates/perf.ts`, pinned hardware baselines using multi-run medians). This doctrine governs measurement rigor and engineering quality gates; never fabricate legal/commercial SLAs on behalf of a client or product.

Direct leaf reference; it loads nothing else.

## SLI / SLO / SLA Separation

Keep all three tiers distinct in specs, audits, bug triage, performance baselines, and production checks:

- **SLI (Service Level Indicator):** raw external measurement captured under declared, repeatable conditions (latency quantiles, error rate, uptime, frame time, build/load cost). An agent must never treat self-reported in-process guesses or unpinned debug metrics as valid SLIs.
- **SLO (Service Level Objective):** stricter internal engineering target (plus implicit error/latency budget) used to catch degradation early before users or commitments suffer. If a project has no confirmed internal objective yet, label any working threshold `proposed internal SLO (hypothesis)`.
- **SLA (Service Level Agreement):** formal commitment (contractual, operator-declared, or explicit release gate) paired with mandatory remediation or blocking consequences on breach. Never invent an SLA; when none is declared by the project or operator, report `sla=undeclared`.

Never substitute an arithmetic average for tail latency (`p95`/`p99`) or availability SLIs.

## Plane 1 — Dev, Bug & Maintenance Commitments

When a project or engagement declares Dev/Maintenance service-level rules, evaluate and enforce four dimensions without inventing deadlines:

- **Severity-tiered triage & remediation targets:** distinguish `P0/Critical` (outage, security/auth/tenant breach, data loss, billing failure), `P1/High` (major broken journey or core regression), `P2/Medium` (bounded defect with workaround), and `P3/Low` (minor issue). Track elapsed age against declared response, mitigation, and verified-fix windows when specified, otherwise report `sla=undeclared` while preserving ship-blocking severity rules.
- **Environment availability:** distinguish availability and health expectations across managed local dev (`shipglows-dev` / `s`), preview deployments, staging, and production. A broken preview/staging surface blocks hosted proof rather than substituting local checks.
- **Expected deliverables per severity:** confirmed defect requires reproduction + validation verdict + regression proof + independent post-fix retest before closure.
- **Remediation trigger:** missed internal Dev SLOs escalate priority in backlog/triage; breached declared P0/P1 SLAs block clean release until mitigated or explicitly risk-accepted.

## Plane 2 — QA, Performance & Release Quality Gates

Use measurable SLIs and internal SLOs as explicit pass/warn/fail quality gates across four families:

1. **Tail latency:** `p95` and `p99` response, query, or interaction times under representative input/payload sizes (never mean latency alone).
2. **Throughput & load ceiling:** requests/operations per second, concurrent connections/sessions, queue depth, and maximum safe load / saturation behavior (no unbounded table scans, N+1 blowups, or quadratic accumulation).
3. **Error rate & availability:** HTTP 5xx percentage, failed mutations/jobs/webhooks percentage, timeout rate, crash-free session rate, and health-endpoint continuity.
4. **Portfolio client responsiveness budgets:**
   - **Flutter:** `<=16 ms` per frame at 60 Hz (`<=8 ms` at 120 Hz) on both UI and raster threads in managed **profile** mode (debug timings are rejected as non-evidence).
   - **Astro / Web:** hosted/preview `LCP <=2.5 s`, `INP <=200 ms`, `CLS <=0.1`, plus per-page JS and transfer budgets (dev server figures rejected).
   - **Tauri:** release startup and IPC round-trip/payload budgets (debug builds diagnose IPC counts only, never startup or Rust CPU timing).
   - **Convex:** indexed query shape (`withIndex`), bounded `.take(n)`/`.paginate()`, and action-vs-mutation latency separation.
   - **Backend / API endpoints:** gate against project-declared latency budgets; when undeclared, treat `p95 <= 200 ms` as a `proposed internal SLO (hypothesis)` for standard read/CRUD endpoints and run a data-read performance pass (`EXPLAIN ANALYZE` above ~10k rows, bounded pagination, no `SELECT *`, same-migration indexes) while keeping `sla=undeclared`.

## Pinned Multi-Run Median Baselines & Breach Remediation

- **Pin measurement context:** every baseline records exact surface, hardware/device class, network condition, build mode (`profile` / `hosted` / `production`), dataset/load size, and date. Cross-mode comparisons (e.g., debug vs release or local Vite vs Vercel edge) are invalid.
- **Median of >=3 comparable runs:** prove performance claims and before/after regressions using the **median of at least 3 comparable runs** under identical conditions; reject single noisy timing runs or unmeasured optimization guesses.
- **Tiered remediation actions:**
  - `SLO warning` (approaching threshold or consuming error budget): open/update a prioritized technical task, keep monitoring visible, and route optimization before release risk compounds.
  - `SLA breach` (or hard release-gate failure): block clean verification/ship, open or escalate a P0/P1 bug/incident record, or execute an operator-approved rollback.
- **Manual-CI policy compliance:** on ShipGlows-managed repositories, automated quality gates run locally on demand or inside manual (`workflow_dispatch`) workflows; never add or trigger automatic CI pipelines without explicit operator approval.

## Gate Format, Reporting & Pressure Scenarios

Emit one compact gate line when service-level, performance, or production reliability thresholds apply:

```text
Service-Level Quality Gate: <scope> · surface=<profile|hosted|prod|ci> · slis=<metrics> · slo=<pass|warn|na> · sla=<pass|breach|undeclared> · baseline=<pinned median(n>=3)|missing> · remediation=<none|task|block|rollback>
```

Reporting mapping:

- `report=agent`: preserve exact SLIs (`p95`/`p99`, error rate, load ceiling, frame budget), pinned baseline context (`median of n>=3`), SLO vs SLA status, and exact remediation route.
- `report=user`: state plainly whether observed speed, stability, and response times meet internal quality objectives or declared commitments, and name any required fix or rollback — without internal jargon.

Pressure scenarios:

- `SLA-MEAN-HIDES-TAIL`: average latency is 80 ms while `p99` hits 2.4 s or error rate spikes under load; reject average-only pass and gate on `p95`/`p99` + error rate.
- `SLA-INVENTED-CONTRACT`: an audit invents a "99.99% uptime SLA / 4h fix SLA" not present in project docs; reject fabricated contract and record `sla=undeclared` (or `proposed internal SLO (hypothesis)`).
- `SLA-SINGLE-NOISY-RUN`: an agent claims a 40% speedup from a single run or local debug mode; reject single-run/debug evidence and require median of `>=3` comparable runs on the proper surface.
- `SLA-SLO-WITHOUT-REMEDIATION`: an SLO breach or error-budget exhaustion is logged as informational with no task, block, or rollback route; require explicit remediation action (`task|block|rollback`).
- `SLA-AUTO-CI-VIOLATION`: adding quality-gate automation triggers unapproved auto-running GitHub/Blacksmith CI workflows; keep gates explicit/local or `workflow_dispatch` only.
