---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.1"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-23"
status: active
source_skill: 900-shipglows-core
scope: post-chantier-zone-reflection
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/zone_memory.py
  - tools/test_zone_memory.py
  - tools/chantier_decision_log.py
  - skills/references/zone-memory-and-impact-gate.md
  - skills/104-sg-end/references/closure-bookkeeping-playbook.md
  - skills/011-sg-pilotage/references/review-playbook.md
depends_on: []
supersedes: []
evidence:
  - "Operator choice 2026-12-05 (Option 5 Core): lightweight post-chantier reflection feeding zone memory with explicit zero-noise guard and human-confirmed blocking invariants."
next_review: "2027-06-05"
next_step: "Validate zone reflection discovery with python -m unittest tools.test_zone_memory"
---

# Post-Chantier Zone Memory Reflection

Direct leaf reference; it loads nothing else.

## Proportional Activation & Zero-Noise Law

Run this lightweight reflection at closure (`104-sg-end` outside `summary-only`) or retrospective review (`011-sg-pilotage review`) **only** when a substantive chantier uncovered:

- a reusable architectural decision or cross-module constraint (`Decided`);
- a rejected technical path worth warning future agents off (`Ruled Out`);
- a `premise_challenged` break or repeated `failed` hypothesis in `tools/chantier_decision_log.py`;
- a recurring bug root cause or non-obvious fragility (`Watch Out`).

When no durable cross-session lesson emerged, emit `Zone Memory Reflection: no new durable lesson` and create nothing.

## Read-Only Candidate Extraction

Run read-only candidate discovery before writing any memory entry:

```text
python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" reflect-candidates --path "<target>" --json
```

Repeat `--path` for each task-owned file and optionally supply `--decision-log "<relative-tsv>"`. Inspect `existing_overlaps[]` first so overlapping memories are updated with `add --overwrite` rather than duplicated.

## Promotion Boundary & Hygiene

- **`guidance` entries:** agents may add or refine `guidance` entries under `shipglows_data/memory/<slug>.md` via `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" add --severity guidance ...` once verified against existing overlaps. Reconcile and deduplicate any mid-task same-commit `CLAUDE.md` `## Failure Log` bullets with `shipglows_data/memory/*.md` at closure (graduating recurring module traps to scoped zone memory without duplicating prose).
- **`blocking` invariants:** promoting or creating a `blocking` invariant **always requires explicit operator confirmation** before writing.
- **Never store:** secrets/tokens/credentials, ephemeral task state, raw command logs, or routine formatting/micro-edit trivia.
