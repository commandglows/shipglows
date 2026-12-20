---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-19"
status: active
source_skill: 305-sg-init
scope: bootstrap-governance-corpus
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems: [skills/305-sg-init/SKILL.md, skills/references/app-verification-harness.md, tools/shipglows_app_verify.py]
depends_on: []
supersedes: []
evidence: ["Governance corpus bootstrap extraction."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Bootstrap Governance Corpus

Load technical/editorial corpus references before creating governance. For code areas, create only concise technical index/map when missing; preserve existing material and route detail to `300-sg-docs technical`. For real public surfaces, create only evidence-backed editorial index/roadmap and required maps when missing; preserve runtime-content schemas and never invent a route. If no surface exists, report skipped with reason.

`AGENT.md` is canonical. Create a project-specific entrypoint only when absent; `AGENTS.md` may be a compatibility symlink. A real conflicting `AGENTS.md` requires a decision, not conversion. Report every governance layer visibly.

When an application project has product surfaces or an Atlas (`shipglows_data/workflow/atlas/approved-surfaces.json`), optionally scaffold starter harnesses under `shipglows_data/workflow/verification/<surface>.md` via `tools/shipglows_app_verify.py scaffold` (`skills/references/app-verification-harness.md`).

Check project favicon status with `python tools/project_favicon_audit.py project <repo>` (`skills/references/project-favicon-contract.md`). Report missing real brand favicons or verbatim stock Flutter/Vite placeholder icons explicitly instead of leaving them silent; repositories without a public surface keep only the optional master file under `shipglows_data/branding/assets/logo/` without creating a fake `public/` folder.
