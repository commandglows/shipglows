---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-05"
status: active
source_skill: 100-sg-spec
scope: spec-contract-authoring
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/100-sg-spec/SKILL.md
  - skills/references/executable-invariants-and-property-testing.md
  - skills/references/sla-slo-sli-quality-gates.md
depends_on: []
supersedes: []
evidence:
  - "Wave 6 extracted the autonomous contract authoring schema."
  - "Operator decision 2026-11-22: change specs carry a capability delta merged into living capability specs at closure."
next_step: none
---

# Spec Contract Authoring

Write the canonical metadata plus these sections: `Title`, `Status`, `User Story`, `Minimal Behavior Contract`, `Success Behavior`, `Error Behavior`, `Problem`, `Solution`, `Scope In`, `Scope Out`, `Constraints`, `Test Contract`, `Dependencies`, `Invariants`, `Links & Consequences`, `Documentation Coherence`, `Edge Cases`, `Implementation Tasks`, `Acceptance Criteria`, `Capability Delta` (with `ADDED`/`MODIFIED`/`REMOVED Requirements`), `Test Strategy`, `Risks`, `Execution Notes`, `Open Questions`, `Skill Run History`, and `Current Chantier Flow`.

## Behavioral core

The minimal behavior paragraph states trigger/input, observable result, failure behavior, and the easiest missed edge case without implementation detail. Success and failure each name observable user/operator and system states plus proof.

## Tasks and acceptance

Each ordered task names target, explicit action, user-story link, dependency, exact validation, and constraints. Acceptance criteria cover success, failure, boundaries, integrations, misuse/abuse where relevant, and compact proportional `ZOMBIES coverage`.

## Capability delta

Before writing `Capability Delta`, load `$SHIPGLOWS_ROOT/skills/references/capability-spec-delta.md` and read the living spec `shipglows_data/workflow/specs/capabilities/<domain>.md` when it exists. Name the capability or `none, because ...`; write each changed behavior as an `ADDED`, `MODIFIED` (full new text, same name), or `REMOVED` (with `**Reason**`) requirement using SHALL/MUST and at least one `WHEN`/`THEN` scenario. `MODIFIED` and `REMOVED` must name a requirement that exists in the living spec. Every new or modified scenario maps to an acceptance criterion or named test.

## Proof and consequences

The `Test Contract` declares surface/profile, automated proof, browser/auth/integration/provider/manual proof order, checklist path/required rows when applicable, and explicit exceptions. `Links & Consequences` names upstream/downstream consumers and revalidation. Documentation coherence names impacted artifacts or `None, because ...`. For critical domain/security/state invariants, require protected executable laws, proportional property/oracle checks, and explicit checked-vs-unchecked proof boundaries (`skills/references/executable-invariants-and-property-testing.md`); for latency, load, availability, or Dev-severity commitments, separate SLIs, stricter internal SLOs, and declared SLAs with breach remediation (`skills/references/sla-slo-sli-quality-gates.md`, never inventing contractual SLAs).

## Risk gates

Record trust boundaries, authorized/unauthorized actors, data/tenant/auth rules, misuse cases, rollback/retry/idempotency, sensitive logging/redaction, and residual risk where relevant. Internet-facing/privileged work includes an `OWASP Security Gate` with applicable Top 10/ASVS mapping and proof. UI, Atlas, product, runtime, analytics, public-claim, and external-doc authorities remain explicit.

No `TBD`, vague verbs without proof, hidden conversation dependencies, or optimistic readiness claims.
