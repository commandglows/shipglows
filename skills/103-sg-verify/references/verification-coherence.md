---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-21"
status: active
source_skill: 103-sg-verify
scope: 103-sg-verify-coherence
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/103-sg-verify/SKILL.md
  - skills/references/app-verification-harness.md
  - tools/shipglows_app_verify.py
  - skills/references/editorial-anti-slop-contract.md
  - tools/editorial_slop_probe.py
depends_on: []
supersedes: []
evidence:
  - "Coherence gates extracted from the former monolithic verification contract."
  - "2026-09-01 regression: documentation coherence now derives from current changed paths, mapped owners and refreshed context."
next_step: "/103-sg-verify progressive lifecycle activation compaction wave 4"
---

# Verification Coherence

Use only for applicable documentation, closure, skill, Atlas, product-decision, editorial, dependency, or cross-contract scope. Shared contracts are selected directly by the activation contract.

## Documentation And Closure

Resolve the task-owned changed paths from current Git/delivery evidence. Require a fresh bounded capsule after relevant invalidation, or a targeted canonical fallback when the graph or Context Head is stale, absent, noisy, truncated, or unsupported. Compare changed code with `shipglows_data/technical/code-docs-map.md`; missing coverage or unresolved mapped owners prevent a clean verdict. Align behavior/contracts with mapped documentation or record the gate-derived no-impact result. Closure, changelog, archive, tracker, bug, spec, and source-of-truth state cannot claim more than implementation and proof. Editorial/public impact stays independent.

## Skill Coherence

For changed `skills/*/SKILL.md`, verify `Trace category` and `Process role`; chantier sources retain chantier-potential guidance; helpers do not claim source ownership; contract changes have scenario-first pressure proof or an explained exception; non-trivial behavior has proportional ZOMBIES coverage including justified not-applicable categories; runtime-discoverable changes pass the relevant sync check.

## Atlas And Product Decisions

Rerun Atlas protection against actual changed paths. Unapproved `block` fails; unresolved `review` prevents a clean protection claim. Compare actual artifacts and proof with accepted upstream need, journey, capability, critical moment, invariants, and cross-contract links. Material conflicts or orphan nodes fail coherence. When `shipglows_data/workflow/verification/*.md` or `approved-surfaces.json` applies, evaluate the direct `app-verification-harness` gate (`skills/references/app-verification-harness.md`) with `tools/shipglows_app_verify.py validate|sync-check|audit-diff` and reject undocumented assertion deletions or weakenings.

## Editorial Score

When required, validate score schema, signature, input refs, applied rules, status, evidence, confidence, and expiry. Reject stale/mismatched or recoverable non-final states. Only `ready`, `needs revision`, `blocked`, and `publishable with caveats` are final; any blocking criterion prevents ship-readiness. For touched editorial/copy surfaces, screen added prose via `skills/references/editorial-anti-slop-contract.md` (`tools/editorial_slop_probe.py diff`). For touched `content-tree-model` articles (`.shipglows.content.json`), require `shipglows-content-audit site <repo> --no-save --check --changed-path <touched files...>` to exit `0` (blocking broken wikilinks, missing/stale locale peers, missing descriptions, and titles > 60 / descriptions > 158) and surface any `without_media` warning on practical product guides.

## Dependencies And Risk

Inspect relevant new dependencies for necessity and vulnerability exposure plus obvious security, performance, data, destructive, migration, and public-claim consequences. Version drift is a warning unless it can change permissions, pricing, security, data behavior, public claims, or architecture; those cases are critical.
