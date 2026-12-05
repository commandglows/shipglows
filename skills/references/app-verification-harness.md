---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-05"
status: active
source_skill: 900-shipglows-core
scope: app-verification-harness
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shipglows_app_verify.py
  - skills/references/atlas-cartography-lifecycle.md
  - skills/references/atlas-protection-preflight.md
  - skills/102-sg-start/references/execution-contract.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/103-sg-verify/references/verification-coherence.md
  - skills/108-sg-browser/references/browser-proof-playbook.md
  - skills/001-sg-build/references/build-delivery-route.md
  - skills/305-sg-init/references/bootstrap-governance-corpus.md
depends_on: []
supersedes: []
evidence:
  - "Approved Surface Protection & Product Atlas v2.0 contract + deterministic verification anti-cheat gate design."
next_review: "2027-06-05"
next_step: "Validate per-app verification harnesses with python tools/shipglows_app_verify.py"
---

# App Verification Harness

Direct leaf reference; it loads nothing else.

## Purpose & Canonical Placement

Per-app verification harnesses encode executable, regression-resistant surface checks in Markdown under:

- `<project-root>/shipglows_data/workflow/verification/<surface>.md`

Harnesses are derived from, and cross-checked read-only against, the project Atlas at `<project-root>/shipglows_data/workflow/atlas/approved-surfaces.json` (`format_version: "2.0"`). Never place verification harnesses under root `.shipglows/` or replace `approved-surfaces.json` as product cartography authority.

## Required Harness Structure

Each `<surface>.md` harness uses lightweight operational frontmatter:

- `artifact: verification_harness`
- `surface_id: <slug>` (lowercase kebab slug matching filename stem, `^[a-z0-9][a-z0-9-]{0,79}$`)
- `atlas_surface_ids`: YAML list of mapped Atlas `surface_id` values (`[]` if app has no Atlas entry yet)
- `atlas_function_ids`: YAML list of mapped Atlas `function_id` values (`[]` if none)
- `status: active`
- `updated: "YYYY-MM-DD"`

And required Markdown sections:

- `## Routes`: explicit URL patterns, screens, or entrypoints covered by this harness.
- `## Preconditions`: setup state, fixtures, seeded account role, or environment boundaries.
- `## Assertions`: checklist items using stable IDs `VER-<SURFACE>-NNN` and strength tags (`[MUST]`, `[SHOULD]`, `[OPTIONAL]`), e.g.:
  `- [ ] VER-HOME-HERO-001 [MUST] Primary CTA renders above fold without overflow and navigates to signup.`
- `## Evidence Commands`: exact project test, lint, Playwright, or smoke commands proving the assertions.
- `## Anti-Cheat Policy`: explicit reminder that assertion removal or weakening requires an approved spec change.

## CLI Operations (`tools/shipglows_app_verify.py`)

All subcommands accept `--project-root <dir>` and `--format text|json`:

- `scaffold --surface <slug>` or `scaffold --from-atlas`: generates starter `<surface>.md` harnesses from `approved-surfaces.json` (or explicit surface metadata) without overwriting existing harnesses unless `--force` is passed.
- `validate [--surface <slug>]`: enforces root containment, symlink/size bounds (`512 KiB`), zero leaked secrets, required frontmatter/headings, unique valid `VER-...` IDs, and non-empty assertions (rejects unexcused `skip`/`TODO`/`placeholder` stubs).
- `sync-check [--require-atlas] [--strict]`: compares existing harnesses read-only against `approved-surfaces.json` (`v2.0`). Fails on stale Atlas IDs or uncovered `gold`/`diamond` surfaces (`--strict` also fails on any uncovered Atlas surface).
- `audit-diff [--base HEAD] [--head <ref>] [--before <file> --after <file>] [--allow-spec-change <spec-path>]`: anti-cheat regression gate over changed harnesses.

## Anti-Cheat Gate

During fix (`106-sg-fix`), feature (`102-sg-start`), browser QA (`108-sg-browser`), build (`001-sg-build`), or verification (`103-sg-verify`) passes:

1. Never delete a verification harness file or drop an existing `VER-...` assertion ID to make verification pass.
2. Never downgrade `[MUST]` to `[SHOULD]`/`[OPTIONAL]`, replace assertions with `skip`/`disabled`/`xfail`/`TODO` placeholders, or hollow out expected outcomes.
3. Deletions or relaxations are permitted **only** when an existing, contained specification contract change under the project authorizes it via `--allow-spec-change <rel-spec-path>` and matching rationale.

## Security & Proportionality

- Enforce repository root containment, reject path traversal and symlinks escaping root, and reject secrets/tokens before writing or validating harness files.
- When an app has neither `approved-surfaces.json` nor any `shipglows_data/workflow/verification/*.md` harness and the change is bounded non-app or pure doc/tooling work, skip scaffolding unless requested or initiating an app surface.
