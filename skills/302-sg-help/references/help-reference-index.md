---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 302-sg-help
scope: help-reference-index
owner: Diane
confidence: high
risk_level: low
security_impact: no
docs_impact: yes
linked_systems: [skills/302-sg-help/SKILL.md]
depends_on: []
supersedes: []
evidence: ["Required-reference list and doctrine pointers moved verbatim from the compacted help activation body."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Help Reference Index

This index holds the shared and skill-local reference gates that moved out of the `302-sg-help` activation body. Read the section named by the pointer in `SKILL.md`; each gate applies only when its condition is met.

## Required References

Always load shared references only when their gate applies. Load skill-local references precisely by mode:

- `references/help-catalog.md`: bounded index for skill discovery, workflow recipes, and quick answers.
- `references/help-modes-catalog.md`: canonical one-line-per-public-métier mode list for exact `mode` or `modes` requests.
- `references/help-modes-expert-catalog.md`: complete runtime-engine list for exact `mode --expert`, `modes --expert`, or explicit internal-catalog requests.
- `skills/references/shipglows-terms.md`: canonical package terminology for `Dev Server`, `TUI`, `local tools`, and skill-scope references.
- `skills/references/execution-posture-tags.md`: canonical distinction between workflow modes and `#local`, `#nolocal`, or `#ci` proof posture.
- `skills/references/question-contract.md`: canonical doctrine for when ShipGlows should ask questions, what shape they should take, and when not asking is the correct autonomous behavior.
- `skills/references/operator-partnership-contract.md`: canonical doctrine for operator collaboration, delegated intent, and the boundary between technical autonomy and operator-owned business truth.
- `skills/references/profile-activation.md`: canonical profile resolution, precedence, fallback, and reporting contract.
- `skills/references/profile-project-context.md`: canonical project-context bundle mapping for named profiles.
- `skills/references/operator-roles/` and `shipglows_data/business/agent-profiles/`: canonical operator-role and named-profile layer when the user asks who should answer, how a named profile works, or how `%Profile` / `profile=` should be used.
- `skills/references/project-governance-rules.md`: canonical answer when the user asks what rules a ShipGlows-governed project must respect or what `#rules` means.
- `skills/references/documentation-governance-rules.md`: canonical answer when the user asks about documentation architecture, metadata, doc placement, or what `#docs` means.
- `skills/references/private-data-repo-contract.md`: canonical answer when the user asks where durable private ShipGlows data lives, whether it is versioned, how it differs from ephemeral private state, how install/bootstrap should treat it, or how an explicit private-data capability works.

## Doctrine Pointers

The canonical `Chantier Registry` doctrine lives in `$SHIPGLOWS_ROOT/skills/references/chantier-tracking.md`; this skill only summarizes it for help output.

The canonical decision-quality doctrine lives in `$SHIPGLOWS_ROOT/skills/references/decision-quality-contract.md`; this skill summarizes it when users ask about quality, minimal changes, shortcuts, model choice, best practices, security, performance, engineering standards, or the rule "does this replace part of the current structure with less friction, more speed, or less maintenance?"

The canonical numeric skill-code index lives in `$SHIPGLOWS_ROOT/skills/references/skill-code-index.md`; load it when users ask about skill codes, numeric prefixes, shortcuts, faster skill lookup, or exact skill discovery.

When users ask about app creation, blueprints, "crée une app", "quoi de neuf", or how `001-sg-build` handles new app projects, load `$SHIPGLOWS_ROOT/skills/references/app-blueprints.md` and `$SHIPGLOWS_ROOT/skills/app-blueprints/README.md`. Blueprints are global spec skeletons that pre-fill architecture, stack, models, and routes for recurring app archetypes. `001-sg-build` loads them at the Blueprint Gate (after chantier check, before spec). If no blueprint matches, the normal spec-first workflow runs unchanged. Available blueprints are indexed in `$SHIPGLOWS_ROOT/skills/app-blueprints/README.md`.
When users ask who should answer, ask for a named business/operator profile, or ask how `%Profile` / `profile=...` works, load `skills/references/profile-activation.md` and `skills/references/profile-project-context.md` and explain the distinction: skill = capability, operator role = decision contract, profile = human-readable invocation layer. `%<Profile>` is canonical; `#<Tag>` remains a focus-tag surface. Load the matching files when a concrete profile is named.
