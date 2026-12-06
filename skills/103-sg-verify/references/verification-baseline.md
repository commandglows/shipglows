---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.6.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-06"
status: active
source_skill: 103-sg-verify
scope: 103-sg-verify-baseline
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/103-sg-verify/SKILL.md
  - skills/references/context-quality-contract.md
  - skills/references/zone-memory-and-impact-gate.md
  - tools/zone_memory.py
depends_on:
  - artifact: skills/references/context-quality-contract.md
    artifact_version: "1.4.0"
    required_status: active
supersedes: []
evidence:
  - "Baseline gates with diff-first inspection and independent requirement property checks."
next_step: none
---

# Verification Baseline

Run the standard pass; the activation contract supplies shared gates.

## Order

1. Identify contract, changed surfaces, proof path, and development mode.
2. Verify outcome, observable success, and forbidden states.
3. Compare tasks, acceptance, invariants, dependencies, and consequences with reality.
4. Run proportional checks and applicable risk, quality, docs, and routing gates.
5. Return the strongest supported verdict; missing proof stays `partial` or worse.

For material work, refresh the bounded capsule and check reasons, invalidated dependents, gaps, and truncation against evidence. Small exact verification stays targeted. Wrong accepted outcome is `not verified`.

## Success And Error

Report observable success/error evidence. Unproven moderate risk is `partial`; unproven high-risk security, data, money, destructive, or critical gaps stay `not verified` or `blocked`.

## Proof Path Fit

Proof must match the surface; unrelated checks cannot upgrade verdicts. Atomic work uses focused evidence.

## Development And External Proof

Classify the validation surface. Missing required hosted, browser, or manual proof blocks ship readiness and routes to its owner. Use canonical `fresh-docs` verdicts.

## Requirement Stickiness

Review `git status`, `git diff --stat`, then the diff itself, never the implementer's summary; flag edited assertions that pinned a requirement (requiring an explicit rationale before changing any wrong test), newly introduced `.only` focus filters, or unjustified `.skip` unit tests (`disabled_or_focused_tests`). Verify that cross-layer E2E proofs confirm real persistence without working around failed steps and that data-reading features report an explicit performance pass (`EXPLAIN ANALYZE` above ~10k rows, bounded pagination, no `SELECT *`). For each critical or counter-intuitive requirement, a distinct agent writes, after implementation and unseen by the implementer, a property-level check across inputs, not one example. Measure claimed memory, time, or size externally. Apply `executable-invariants-and-property-testing.md` (laws/seed, proof boundary) and `sla-slo-sli-quality-gates.md` (`p95`/`p99`, median `n>=3`). On code changes run `tools.zone_memory check` (`skills/references/zone-memory-and-impact-gate.md`): `blocked` prevents `verified`; cover dependents, routes, and docs. Failing or dropped requirements stay `partial` or `not verified`.

## Decision And Structure

Challenge shortcuts; require intended outcome, owner boundaries, durable structure, and proportional behavior-focused quality.

## Baseline Result

Summarize outcome, success/error, proof fit, correctness, validation surface, risks, docs, and owner routes. Standard success is `verified`, never `excellent`.
