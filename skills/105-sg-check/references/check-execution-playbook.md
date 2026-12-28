---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-28"
status: active
source_skill: 105-sg-check
scope: check-execution
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: no
linked_systems:
  - skills/105-sg-check/SKILL.md
  - skills/references/code-antipattern-audit-playbook.md
  - tools/code_antipattern_probe.py
depends_on: []
supersedes: []
evidence:
  - "Wave-2 compaction extracted stack-specific check execution from the activation contract."
next_step: "/103-sg-verify progressive-skill-activation-compaction-wave-2"
---

# Check Execution Playbook

Load this reference only after the target project and check scope are known.

## Detect the target

Inspect project instructions, lockfiles, manifests, source roots, and declared scripts. Match the existing package manager. If no project marker exists but several project directories do, ask for the target rather than guessing. Shared `TASKS.md`, `AUDIT_LOG.md`, and legacy `PROJECTS.md` are read-only here.

## Select and run checks

Run dependent checks sequentially so the first meaningful failure remains clear.

- TypeScript/JavaScript: declared typecheck, lint, test, and build scripts through npm, pnpm, or yarn according to the lockfile.
- Astro: the declared Astro check and build commands.
- Python: match the declared runner (`uv run` when `uv.lock` or `pyproject.toml` is present), run `ruff check` and `ruff format --check` when configured, compile changed modules or collect tests first, and run the relevant `pytest` or stdlib `python -m unittest` scope with early failure (see `skills/references/python-engineering-playbook.md`).
- Bash: `bash -n` on relevant scripts, then existing focused test scripts.

Prefer the project's documented commands over generic defaults. Missing commands are coverage gaps, not silent passes. Do not run a framework-heavy full sequence when a scoped syntax, type, lint, or test check is sufficient.

## Advisory anti-pattern diff probe

On substantive authored-code diffs, optionally run read-only `tools/code_antipattern_probe.py diff --base <ref>` alongside project checks to surface newly introduced structural regressions, stubs, silent fallbacks, unjustified type bypasses, quadratic accumulators, cosmetic/module-mocked tests, wall-clock `flaky_timer_tests`, internal `type_redundant_tests`, `disabled_or_focused_tests`, or `ai_code_slop` (`skills/references/code-antipattern-audit-playbook.md`). Treat its output as supporting evidence only—never as a substitute for behavioral proof or `010-sg-technical audit`.

## ShipGlows runtime visibility

When skills were added, renamed, edited, or reported stale, run the canonical sync helper in check mode for the affected skill or catalog. Report missing, stale, or non-link entries. Repair only in authorized `fix` mode and only when the task owns runtime visibility.

## Quick dependency scan

When selected, use the installed package manager's audit and outdated commands. Report high/critical vulnerabilities and summarize outdated packages. For Python, use `pip-audit` only if already available and inspect `uv.lock` / `uv pip list --outdated` (or the active environment's outdated packages) without installing tooling.

Treat unavailable registries, missing audit tools, auth requirements, and partial output as incomplete proof. Never auto-update dependencies. Route comprehensive analysis to `/010-sg-technical deps <project>`.
