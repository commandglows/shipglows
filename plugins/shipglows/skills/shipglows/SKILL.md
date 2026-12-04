---
name: shipglows
description: Route ShipGlows plugin workflows, inspect optional packs, and audit local packaging readiness.
---

# ShipGlows

## Mission

ShipGlows is the public plugin entrypoint for ShipGlows workflows in Codex.
It presents a small métier-first surface: one router and thirteen outcome
owners. Numeric skill names are packaging engines, not the public vocabulary.

Use-case intents: `references/setup-procedures.md#mission`.

## Default Scope

Default to read-only analysis unless the operator explicitly asks to edit, install, update, or publish a plugin or skill.

A clear bounded request is authority for its few coherent enumerable actions and targets; it does not authorize a chantier. An unbounded outcome, or one where the agent must choose a material direction, needs a short plan before mutation. Force push and destructive or irreversible actions keep stricter dedicated gates. With a verified complete corpus, the canonical approval contract governs instead (see Canonical Router Delegation).

This plugin is the distribution nucleus. It must not assume that the full private ShipGlows source tree exists on the user's machine.

Prefer the local source tree for development audits; explicit `init` also hands
off to an already verified complete corpus without selecting a developer channel:

```text
${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}
```

If that path is missing, explain that the plugin is installed but local source-tree packaging checks cannot run.

## Canonical Router Delegation

This file is the plugin-only router: it serves help, packs, packaging, corpus
setup and portable guidance when no complete corpus exists. It is not a second
copy of the canonical router. Resolve `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}`;
if it contains `skills/shipglows/SKILL.md` and `skills/000-shipglows/SKILL.md`,
load `skills/shipglows/SKILL.md` from that root and follow it for every
routing, authority, validation and reporting decision outside the plugin-only
modes below (packs, packaging audit, pack staging, corpus or maintainer setup).
When routing, authority or validation rules change, edit the canonical router
first; mirror here only what plugin-only mode needs without a corpus.

## Mode Detection

Parse the operator instruction.

Before mode routing, extract execution-posture tags. `#local`, `#nolocal`, and
`#ci` are transversal controls rather than modes. `#ci` implies `#nolocal`;
`#local` conflicts with either `#nolocal` or `#ci` and must fail closed. Tags
never grant mutation, installation, push, workflow-dispatch, deployment, or
other external-write authority.

Read a route detail with `shipglows doc inspect <path> --section <anchor>` when the CLI is available, otherwise by opening the file at that heading. Loading map: `references/routes.md#required-reference`.

- Empty, `help`, `aide`, or `workflows` → `references/routes.md#empty-help`.
- `init` → `references/routes.md#init`.
- First-person arrival or setup intent → `references/routes.md#arrival`.
- `context` or `env` → `references/routes.md#context`.
- `resume`, `résume`, or `reprends` → `references/routes.md#resume`. This mode is read-only. It never approves a pending plan, installation, mutation, or external action merely because work is being resumed.
- `auto [focus]` → `references/routes.md#auto`.
- `blitz` → `references/routes.md#blitz`. `blitz` always implies `#nolocal`, rejects `#local`, permits useful subagents only for independently valuable work, and never creates busywork merely to consume credits.
- `packs` or `catalog` → `references/routes.md#packs`.
- `stage pack` or `refresh pack` → `references/routes.md#stage-pack`.
- `pack maintenance` or `publish pack` → `references/routes.md#pack-maintenance`.
- `shipglows-main` or `portability matrix` → `references/routes.md#shipglows-main-portability`.
- `spec`, `ready`, `start`, `verify`, `check`, or `fix` → `references/routes.md#spec-ready-start-verify`.
- `references` or `docs` → `references/routes.md#references`.
- `audit packaging` or `audit packs` → `references/routes.md#audit-packaging`.
- `maintainer` or `develop ShipGlows itself` → `references/routes.md#maintainer`. Never reinterpret generic `full`, `all`, `development environment`, or `corpus` wording as maintainer authority.
- `installation complète` or `corpus complet` → `references/routes.md#install-complete-corpus`.
- Requests to install optional packs → `references/routes.md#install-optional-packs`. install only when the named pack exists as a plugin or skill source.
- Product, code, release, content, design, engineering, docs, or planning work → `references/routes.md#product-work`. Execute only with capabilities that are actually bundled or installed in the current session.
- Public `shipglows-main` intents → `references/routes.md#shipglows-main-intents`. If the requested workflow needs unbundled ShipGlows references, tracking files, or tools, continue in partial mode and state the exact complete-corpus requirement instead of stopping early.

## Runtime Context Mode

For `$shipglows context`, follow `references/runtime-context.md#runtime-context-mode`. Flutter, Android, Windows desktop, or Firebase Device Streaming work reports the mobile and Windows toolchain and the exact next action.

This mode is read-only. A missing project document, missing registry entry, or inactive server blocks only server-dependent actions and never authorizes launching a replacement server. End with a compact `Contexte actif` summary that governs subsequent work in the conversation.

Never authenticate, select a Firebase project, enable billing, or reserve a streamed device for the user.

## Reference Strategy

Do not require browsing for core workflow execution. Hosted docs can enrich an answer, but the plugin must remain usable when the network is unavailable or browsing is disabled.

Details: `references/setup-procedures.md#reference-strategy`.

## Packaging Audit

Do not rewrite skills from this plugin unless the operator explicitly asks for an edit pass.

Command and findings: `references/setup-procedures.md#packaging-audit`.

## Pack Staging

Do not call a staged pack public-ready unless `shipglows-pack-report.json` has zero hard findings and zero review findings. If the output directory already exists, use `--force` only when the operator has asked to replace the previous staging result.

Command and output: `references/setup-procedures.md#pack-staging`.

## Optional Pack Rule

The user should install one public plugin first: `shipglows`. Do not present numeric engine names or a list of many manual installation steps as the default user experience. Reveal engine names only for expert packaging, portability, or complete-corpus troubleshooting.

Pack report fields: `references/setup-procedures.md#optional-pack-rule`.

## Public Skills Corpus Setup

The lightweight plugin is the default install surface. The sparse public skills corpus is an optional compatibility surface; it is not a maintainer checkout.

Use the sparse skills-corpus setup script only when:
- the operator approves network access and the target directory

If the target exists and is not a Git repo, stop and ask before changing anything.

Setup details: `references/setup-procedures.md#public-skills-corpus-setup`.

## Maintainer Workstation Setup

This route is intentionally discreet and is never the public default. Use it only when the operator explicitly says they are developing or maintaining ShipGlows itself.

On native Windows, use the canonical public PowerShell bootstrap with:

```powershell
-InstallMode full -InstallSurface maintainer
```

Never replace this with the sparse corpus helper and never update an existing maintainer checkout implicitly.

Installer and Unix details: `references/setup-procedures.md#maintainer-workstation-setup`.

## Operator-Last-Resort Rule

When safe local inspection or validation is possible, do it before asking the operator to continue or retest.

Ask the operator to act only when:

- the required pack does not exist yet
- installation needs credentials or approval
- the task requires private product judgment
- a newly installed skill requires a new Codex session to load

## Stop Conditions

Stop and report blocked if:

- the requested pack or source path does not exist
- a packaging audit would need to read private source outside the declared ShipGlows tree
- installation would overwrite an existing plugin, skill, or marketplace entry without explicit approval
- repo bootstrap would write into a non-empty non-Git directory
- the request needs full private ShipGlows workflows that are not bundled or installed

## Reporting

Keep the response in the operator's language.

For pack questions, report:

- current plugin status
- relevant pack id
- bundled/generated/planned state
- next automatic action taken or why it is blocked

For packaging audits, lead with findings and affected skills.
