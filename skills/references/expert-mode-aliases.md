---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.8.0"
project: ShipGlows
created: "2026-08-05"
updated: "2026-12-26"
status: active
source_skill: 000-shipglows
scope: codex-expert-mode-aliases
owner: Diane
confidence: high
risk_level: low
security_impact: none
docs_impact: yes
linked_systems:
  - skills/000-shipglows/SKILL.md
  - skills/302-sg-help/SKILL.md
  - skills/302-sg-help/references/help-modes-expert-catalog.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/code-and-test-tidy-playbook.md
  - shipglows_data/technical/operator-guides/skill-launch-cheatsheet.md
depends_on:
  - artifact: skills/references/skill-invocation-preflight.md
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "Operator decisions 2026-08-05, 2026-08-16, and 2026-12-02: Codex-only aliases bind capture/tmux, git, hygiene, tidy, verify, and review/revue to owner-bound engines without changing shell CLI."
  - "Operator request 2026-12-06: extend shipglows tidy (ménage) to include confirmed dead code and low-signal/slow/flaky test-suite cleanup plus focused tidy code, tidy tests, tidy docs, and tidy git scopes."
next_review: "2026-09-05"
next_step: "/103-sg-verify expert mode aliases"
---

# Codex Expert Mode Aliases

Codex-only router aliases (never shell commands in `cli/shipglows.sh`; canonical map in `skills/references/skill-invocation-registry.json`).

Form: `shipglows <alias> <instruction>`, resolved before natural-language/numeric lookup via `public owner -> owner mode -> internal engine`; text, workflow, proof, and stop rules stay unchanged with the owner and engine.

| Alias | Public owner | Owner mode | Internal engine |
| --- | --- | --- | --- |
| `core` | `shipglows` | `core` | `900-shipglows-core` |
| `explore` | `sg-planning` | `explore` | `700-sg-explore` |
| `spec` | `sg-planning` | `spec` | `100-sg-spec` |
| `status` | `sg-planning` | `status` | `308-sg-status` |
| `resume`, `point`, `catchup` | `sg-planning` | `resume` | `303-sg-resume` |
| `build` | `sg-development` | `build` | `001-sg-build` |
| `fix` | `sg-bug` | `fix` | `106-sg-fix` |
| `verify` | `sg-engineering` by default; specialist when explicit | `verify` or specialist audit mode | `103-sg-verify` or specialist proof engine |
| `test` | `sg-engineering` | `test` | `107-sg-test` |
| `browser` | `sg-engineering` | `browser` | `108-sg-browser` |
| `git` | `sg-engineering` | `github` | `010-sg-technical` |
| `review`, `revue` | `sg-engineering` | `review` | `010-sg-technical` |
| `hygiene` | `sg-maintenance` (`sg-engineering` for explicit Git scope) | `hygiene` or `github clean` | `002-sg-maintain` or `010-sg-technical` |
| `tidy`, `ménage` | `sg-maintenance` | `tidy` | `002-sg-maintain` |
| `capture` | `sg-content` | `capture` | `800-tmux-capture-conversation` |
| `tmux` | `sg-content` | `capture` | `800-tmux-capture-conversation` |
| `ship` | `sg-release` | `ship` | `005-sg-ship` |
| `deploy` | `sg-release` | `deploy` | `004-sg-deploy` |
| `prod` | `sg-release` | `prod` | `405-sg-prod` |

`shipglows hygiene` is current-project-only, read-only grouped audit; `shipglows hygiene git` runs only safe `shipglows git clean` (never native `git clean` or multi-project scope).

`shipglows tidy` (`ménage`) cleans current-project docs, Git resting state, Git storage, ShipGlows orphan docs, and code & test suites (`skills/references/code-and-test-tidy-playbook.md`) after one consolidated approval packet (delete, no archive); use `tidy code`, `tidy tests`, `tidy docs`, or `tidy git` for a single focused lane.

`shipglows review` (`revue`) runs read-only adversarial commit/diff review via `skills/references/adversarial-code-review-playbook.md` and `tools/code_antipattern_probe.py diff` (distinct from `sg-planning review`).

`shipglows point` (`catchup`) checks thread relevance against live repo state via `303-sg-resume` (`point` mode) and proposes cleanup/closure or one next step without silent writes.

`verify` keeps specialist ownership for explicit scopes: design, accessibility, UI, or animation (`sg-design`); SEO or search (`sg-seo`); release, deploy, preview, live, or production (`sg-release`); bug, regression, reproduction, or retest (`sg-bug`). Otherwise implementation-quality proof uses `sg-engineering verify`; generic `103-sg-verify` never replaces an applicable specialist audit.

Other aliases use their declared owner and mode. Natural-language requests still route by intent; an alias applies only as the first token after `shipglows`.

`core` is a hard context switch: every word after `shipglows core` concerns the ShipGlows system, never the current project. It may request a repair, audit, design, or other Core work; project names, quoted routes, and desired outcomes are evidence about ShipGlows, not targets. Exit `core` to invoke another mode or métier for project work.
