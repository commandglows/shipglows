---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-12"
status: active
source_skill: 101-sg-ready
scope: readiness-baseline
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/101-sg-ready/SKILL.md
  - tools/spec_delta_merge.py
depends_on: []
supersedes: []
evidence:
  - "Wave 6 extracted the always-run readiness baseline."
  - "Operator approval 2026-12-12: readiness refuses a spec that declares no capability delta, after one of three specs written since 2026-11-22 omitted it."
next_step: none
---

# Readiness Baseline

## Structure and metadata

Require governed spec metadata and the canonical behavioral, scope, task, proof, risk, consequence, documentation, execution, history, and flow sections. Critical placeholders, `TBD`, unresolved open questions, stale required dependencies, or a pre-existing unsupported `ready` status fail.

## Capability delta

Run `python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/spec_delta_merge.py" <spec> --require-delta`; it writes nothing. A refusal is `not ready`: the spec names the capability it changes with at least one valid requirement, or states `- Capability: none, because <reason>`, and its delta must be mergeable into the living spec. Route the missing or invalid delta to `100-sg-spec`; never add it during readiness. A spec created before 2026-11-22 is exempt.

## User-story fit

A fresh reader must identify actor, trigger, value, observable success, observable failure, primary edge case, explicit non-goals, and how proof demonstrates the promise. Minimal behavior, tasks, acceptance criteria, and proof must trace to the same outcome.

## Execution quality

Tasks name target, action, order/dependency, user-story link, and exact validation. `Links & Consequences` covers consumers and cross-validation. `Documentation Coherence` names updates or a justified `None`. `Execution Notes` names first-read files, approach, constraints, commands, stops, and reroutes.

## Proof contract

Require surface/profile, automated checks, browser/auth/integration/provider/manual order, checklist/required scenarios where applicable, observable success/error evidence, and explicit exceptions. Non-trivial work uses proportional ZOMBIES coverage; coverage matters more than scenario count.

Any material ambiguity yields `not ready`.
