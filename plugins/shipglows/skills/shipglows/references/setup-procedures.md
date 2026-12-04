# ShipGlows Plugin Setup and Packaging Procedures

Procedures of the plugin-only router, moved verbatim from SKILL.md. Read only the section the request needs.

## Mission

ShipGlows is the public plugin entrypoint for ShipGlows workflows in Codex.
It presents a small métier-first surface: one router and thirteen outcome
owners. Numeric skill names are packaging engines, not the public vocabulary.

Use it when the operator wants to:

- understand which métier owns an outcome from the plugin
- route a project-shipping request to the right ShipGlows capability
- inspect the planned optional packs without installing many plugins manually
- audit a local ShipGlows source tree before packaging more skills
- install or update the sparse public skills corpus when the lightweight plugin is not enough
- prepare an editable ShipGlows maintainer checkout when the operator explicitly develops ShipGlows itself

## Reference Strategy

ShipGlows uses a hybrid reference model:

- local plugin references for execution-critical contracts
- hosted docs for long examples, tutorials, public explanations, changelogs, and upgrade paths

Do not require browsing for core workflow execution. Hosted docs can enrich an answer, but the plugin must remain usable when the network is unavailable or browsing is disabled.

For users who want the complete public skills corpus, prefer the sparse-corpus setup route instead of bundling every reference into the plugin:

```bash
scripts/bootstrap_shipglows_repo.sh
```

Resolve this script relative to the plugin root. It creates a sparse checkout of the public ShipGlows repository into `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}`.

When the operator asks about docs links, inspect:

```text
assets/docs-links.json
```

Resolve this path relative to the plugin root. Treat entries marked `executionRequired: false` as optional supporting material, not as gates required to obey a skill.

## Packaging Audit

When local ShipGlows source exists and the operator asks for packaging readiness, run:

```bash
python3 ~/plugins/shipglows/scripts/audit_shipglows_packaging.py
```

Use this audit to find:

- missing source skills in the pack catalog
- missing shared or skill-local references
- source-tree assumptions that are not portable in a public plugin
- overlarge skill bodies that should move detail into references before packaging

Do not rewrite skills from this plugin unless the operator explicitly asks for an edit pass.

## Pack Staging

When the operator asks to generate or stage one optional pack, use:

```bash
python3 ~/plugins/shipglows/scripts/refresh_shipglows_pack.py <pack-id>
```

The refresh script runs staging and Codex plugin validation. The staging step reads `assets/pack-catalog.json`, copies cataloged source skills into a staged plugin directory, copies detected shared references outside `skills/`, copies cross-skill references into the referenced skill when available, writes `.codex-plugin/plugin.json`, and writes `shipglows-pack-report.json`.

Default output:

```text
~/.shipglows/staged-packs/<pack-id>/
```

Do not call a staged pack public-ready unless `shipglows-pack-report.json` has zero hard findings and zero review findings. If the output directory already exists, use `--force` only when the operator has asked to replace the previous staging result.

## Optional Pack Rule

The user should install one public plugin first: `shipglows`.

Optional packs are implementation modules behind that entrypoint. They may become additional plugin packages later, but the user-facing route should stay:

```text
$shipglows <what I want to accomplish>
```

If a task requires an optional pack that is not installed, report:

- required pack id
- whether it is bundled, generated locally, planned, or unavailable
- exact next action if it can be installed now
- that Codex may need a new session before newly installed skills are loaded

Do not present numeric engine names or a list of many manual installation steps
as the default user experience. Reveal engine names only for expert packaging,
portability, or complete-corpus troubleshooting.

## Public Skills Corpus Setup

The lightweight plugin is the default install surface. The sparse public skills corpus is an optional compatibility surface; it is not a maintainer checkout.

Use the sparse skills-corpus setup script only when:

- the operator asks for all public skills or local packaging work without an editable maintainer checkout
- a requested workflow needs references or tools that are not bundled in the plugin
- the operator approves network access and the target directory

Default target:

```text
${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}
```

Default source:

```text
https://github.com/commandglows/shipglows.git
```

The sparse skills checkout includes only the skill/runtime corpus:

- `skills/`
- `templates/`
- `tools/`
- `shipglows_data/`
- `local/`

It intentionally excludes the public site, TUI app, generated builds, and dependency directories. Canonical archives, research, operator guides, and bug workflow records remain inside `shipglows_data/`.

If the target already exists and is a Git repo, update it by fetching and checking out the requested ref. If the target exists and is not a Git repo, stop and ask before changing anything.

## Maintainer Workstation Setup

This route is intentionally discreet and is never the public default. Use it only when the operator explicitly says they are developing or maintaining ShipGlows itself. It requires a complete editable, multi-branch Git clone; the sparse skills corpus is not sufficient.

On native Windows, use the canonical public PowerShell bootstrap with:

```powershell
-InstallMode full -InstallSurface maintainer
```

The expected target is `%USERPROFILE%\ShipGlows\shipglows`. The installer validates an existing checkout without updating or switching it, removes the conflicting public Codex plugin only after the approved channel switch, and links the public skills to that exact clone.

On Unix, the public bootstrap intentionally does not expose maintainer setup. Use an explicitly approved full Git clone, verify its origin and working-tree ownership, then run the repository's `shipglows skills link` workflow. Never replace this with the sparse corpus helper and never update an existing maintainer checkout implicitly.
