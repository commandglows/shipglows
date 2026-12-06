---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-06"
status: active
source_skill: 305-sg-init
scope: bootstrap-entrypoint-and-development-mode
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [skills/305-sg-init/SKILL.md]
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-12-06: bootstrap stays Hobby-portable while recording Tier 1 ($0-included) and bounded Tier 2 (credit-covered) Pro opportunities when vercel_plan: pro is declared."
  - "Operator decision 2026-09-04: bootstrap preserves Hobby portability and records economical Vercel plan/build/spend/protection intent without enabling provider features."
  - "Operator decision 2026-09-01: bootstrap records main integration for non-live projects and canonical dev integration/staging for live projects, then converges Git without validation prompts."
  - "CLAUDE and development-mode extraction."
  - "Operator decision 2026-08-21: bootstrap records delivery posture separately from validation surface and never treats development as local-only."
next_step: "/103-sg-verify compact monolithic skill references"
---

# Bootstrap Entry Point And Development Mode

Detect framework/runtime/package manager/UI/CSS/content/i18n/auth/backend/storage/hosting/payment from actual project files. Create or update `CLAUDE.md` (from `templates/project_claude.md`) and `AGENT.md` (from `templates/agent_entrypoint.md`) only after confirmation; `CLAUDE.md` records project overview, `Where Things Live` lookup table, commands, contract/coding constraints, `## Failure Log`, and development mode while staying `<= 500` lines and `<= 12,000` chars (`tools/audit_project_governance_topology.py`). Product delivery posture belongs only in canonical business context. If absent, `SHIPGLOWS.md` may carry the development-mode section. Do not add unprompted files or folders at the repository root.

Choose `local`, `vercel-preview-push`, or `hybrid` from the real validation surface. Record hosting, preview source, production URL, observability, diagnostics/log-copy ownership, review date and explicit unknowns. For Vercel, load `skills/references/vercel-cost-conscious-operations.md` and record plan, build-machine policy, concurrency policy, spend posture, and preview protection without reading or storing secrets. Default to Hobby portability, Standard builds, and one active build per branch; a Pro declaration may exist for private organization repository deployment, commercial compliance, or Pro-included capabilities, and bootstrap records Tier 1/Tier 2 opportunities without mutating billing or add-ons. Bootstrap records intent and observed evidence but never enables billing, add-ons, builds, firewall rules, protection, or account settings. A runtime project needs Sentry and safe diagnostics unless it documents the strict static-site exception. Do not leave pipe-delimited placeholders.

Load `skills/references/project-delivery-policy.md` and run its read-only resolver. Read `delivery_posture` only from `shipglows_data/business/business.md`; never infer it from pitch, environment/runtime state, local scripts, branch names, repository visibility, or provider signals. A missing or invalid value is an unresolved product decision: present one evidence-backed question and do not derive a branch until it is answered and recorded in that canonical field. Then derive `production_branch: main`; non-live `development` uses `integration_branch: main` with no staging branch, while live `published` and `sensitive-production` use `integration_branch: dev` and `staging_branch: dev`. Keep `development_mode` and observed provider state separate. This resolver chooses targets only; it grants no Git, execution, environment, deployment, or production authority. Follow the applicable `AGENTS.md`, execution-posture, and mutation-approval rules.

Before considering creation of a temporary task branch or worktree, run `tools/project_git_policy.py` against the selected repository. Missing or invalid policy defaults each creation lane independently to `forbidden`; do not infer actual project values. `allowed` is permission, never a requirement or preference, and all other action-specific safety and approval gates still apply.

For an active GitHub-managed project, load `skills/references/managed-project-ci-policy.md`. Run the local required-gate audit before reporting bootstrap complete. Generate the canonical workflow only inside the approved bootstrap scope; do not enable branch protection until the workflow exists on the production branch and the exact `ShipGlows required gate` has succeeded there. A missing provider permission or unproven check remains visible bootstrap follow-up, never silent success.
