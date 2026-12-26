---
name: 302-sg-help
description: "Answer ShipGlows workflow, skill, mode, and prompt questions."
argument-hint: <mode|modes|mode --expert|help topic or route question>
---

## Canonical Paths

Before resolving any ShipGlows-owned file, load `$SHIPGLOWS_ROOT/skills/references/canonical-paths.md` (`$SHIPGLOWS_ROOT` defaults to `$HOME/.shipglows/runtime`). ShipGlows tools, shared references, skill-local `references/*`, templates, workflow docs, and internal scripts must resolve from `$SHIPGLOWS_ROOT`, not from the project repo where the skill is running. Project artifacts and source files still resolve from the current project root unless explicitly stated otherwise.

## Public Métier Ownership

Public label: `sg-help`. Load `$SHIPGLOWS_ROOT/skills/references/intent-to-outcome-autonomy.md`. For explanation-only requests, answer directly. For an actionable request whose owner becomes clear, transition into that public métier owner in the same conversation instead of requiring the operator to invoke another command. Resolve `project -> business/brand/product -> outcome -> surface -> work item` only to the depth needed for accurate help.

## Instruction Layering

This `SKILL.md` is the activation contract. Before editing or expanding this skill, load `$SHIPGLOWS_ROOT/skills/references/skill-instruction-layering.md` and keep bulky workflow detail in skill-local references.

## Chantier Tracking

Trace category: `non-applicable`.
Process role: `helper`.

This skill does not write to chantier specs. If invoked inside a spec-first flow, do not modify `Skill Run History`; use a `(local)` chantier header with a short work name.

## Report Modes

Before producing the final report, load `$SHIPGLOWS_ROOT/skills/references/reporting-contract.md`.

Default to `report=user`: concise, outcome-first, and in the user's active language. Use `report=agent`, `handoff`, `verbose`, or `full-report` only when the user or next owner needs detailed evidence.

## Required References

Load shared references only when their gate applies; the full gate list and doctrine pointers are in `references/help-reference-index.md#required-references`.

- `shared:resource-discovery`: resolve this semantic resource ID when the user asks how agents find references or playbooks, how starter packs work, how resources expand, or why skills should avoid repeated physical paths.

## Mode Detection

Parse `$ARGUMENTS` and choose the smallest safe mode as defined by `decision-quality-contract`: bounded and professional, never shortcut quality. When the question is about doctrine or tradeoffs, answer through the `Structure Replacement Doctrine` rather than treating novelty, tooling, or extra process as value by default.

`302-sg-help` answers one helper question:

```text
What workflow, skill, mode, or doctrine does the operator need explained right now?
```

- If the user asks a direct help question, answer concisely from the top-level route; if the answer depends on a mode, owner, or doctrine detail absent from that route, load its indexed local reference first.
- If the exact request is `mode` or `modes`, load `references/help-modes-catalog.md` and return its list verbatim: one line per public métier plus `shipglows`, followed by the distinct execution-tag line, preserving the six-domain order.
- If the exact request is `mode --expert`, `modes --expert`, or asks for internal engines, load `references/help-modes-expert-catalog.md` and return its complete runtime list verbatim.
- If the user asks for skill codes, numeric prefixes, or shortcut lookup, load `skill-code-index.md` and answer from the code table without renaming canonical skills.
- If the user asks how ShipGlows is invoked from Codex, Claude, OpenCode, KiloCode, another runtime, skill codes, taxonomy, or blueprints, load `references/help-skill-discovery.md`.
- If the user needs workflow cheat sheets, load `references/help-workflow-recipes.md`; for a short route load `references/help-quick-answers.md`.
- Other question classes (why ShipGlows asked, partnership, named profiles, `%Profile` or `#Tag`, execution tags, `#feature`, governance tags, private data, reference discovery, chantier doctrine): one route each in `references/help-mode-detection.md#question-routes`; the shared contracts they name are `question-contract.md`, `operator-partnership-contract.md`, `profile-activation.md`, `execution-posture-tags.md`, `private-data-repo-contract.md`, and `chantier-tracking.md`.
- For a catalog route, load `references/help-catalog.md` then only its direct target.

Keep the boundary explicit: `302-sg-help` explains and clarifies. For explanation-only requests it returns the answer; for an actionable request it transitions to the public owner in the same conversation. It does not itself own chantier mutation or pretend that a route recommendation completed the work.

Route immediately instead of staying in help mode when the operator is no longer asking for explanation:

- continue or advance the current work item -> `706-continue`
- summarize this visible thread or run a live repo catch-up -> `303-sg-resume`
- do real lifecycle work -> route to the owning lifecycle or specialist skill

## Core Execution Rules

- For shared capability help, use `$SHIPGLOWS_ROOT/skills/references/shared-capabilities-reuse-gate.md` to explain `shipglows capabilities` search, impact, audit and sync (read-only `sync --check`). Distinguish the DevServer snapshot `s capabilities`. Help performs no writes.

- Do not write chantier specs or trackers.
- Keep answers user-facing and in the active user language.
- Route to an owner skill when the user asks ShipGlows to do work rather than explain it.

## Stop Conditions

Stop and report blocked when:

- A required reference is missing or contradicts this activation contract.
- The requested work would change behavior outside this skill's scope.
- A safety, security, documentation, source-faithfulness, or chantier guardrail would need to be weakened.
- The action would edit unrelated dirty files or mutate durable state without an owner-skill contract.

## Validation

Validate this skill after edits with:

- `rg -n "Trace category|Process role|Chantier Registry|Skills at a Glance|Quick Answers|references/" skills/302-sg-help/SKILL.md`
- `python3 tools/skill_budget_audit.py --skills-root skills --format markdown`
- `tools/shipglows_sync_skills.sh --check --all`
