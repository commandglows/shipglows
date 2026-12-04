# ShipGlows Router Routes

Detail sections of the plugin-only `shipglows` router, moved verbatim from SKILL.md. Read only the section named by the matched route.

## Required Reference

For empty, `help`, `aide`, capability, availability, or métier questions, load:

```text
references/public-help-catalog.md
```

For `packs`, `catalog`, `install`, or packaging questions, load:

```text
references/pack-catalog.md
```

For `references`, `docs`, `site`, `web docs`, or portability questions, load:

```text
references/reference-strategy.md
```

For `shipglows-main`, `portability matrix`, `bundle readiness`, or public-pack selection questions, load:

```text
references/shipglows-main-portability-matrix.md
```

For `pack maintenance`, `refresh pack`, `update pack`, `modify skills`, `publish pack`, or skill-to-pack update questions, load:

```text
references/pack-maintenance-playbook.md
```

For `spec`, `ready`, `start`, `verify`, `check`, `fix`, `vérifier`, `contrôle`, `corriger`, or `shipglows-main` workflow execution questions, load:

```text
references/shipglows-main-intents.md
```

Resolve this path relative to this skill directory inside the plugin.

## Mode Detection

Parse the operator instruction.

Before mode routing, extract execution-posture tags. `#local`, `#nolocal`, and
`#ci` are transversal controls rather than modes. `#ci` implies `#nolocal`;
`#local` conflicts with either `#nolocal` or `#ci` and must fail closed. Tags
never grant mutation, installation, push, workflow-dispatch, deployment, or
other external-write authority.

### Empty help

- Empty, `help`, `aide`, `métiers`, or `workflows`: answer from the bundled public help catalog and ask for the outcome to route when useful.

### Init

- `init [context|agents|memory|resume]` with optional `role=<local|remote|consult|test>` and `lifetime=<persistent|ephemeral>`: load bundled `references/workstation-entry.md` directly. It handles portable guidance before requiring a local corpus, then hands off to the verified canonical init workflow when available. Do not treat init as project scaffolding, a shell command, or an implicit installation request.

### Arrival

- A current first-person arrival/setup intent addressed to ShipGlows with no more specific outcome, such as « je viens d'arriver sur un nouvel ordi » or a new phone/tablet/VM/host environment, selects that same init entry. Preserve original wording/constraints/tags. Questions, quotations, hypothetical or third-party discussion, new-project onboarding and concrete app/bug tasks merely mentioning a new device keep their own route; arrival grants no installation, auth or role assumption.

### Context

- `context`, `contexte`, `env`, or `environment`: run the direct runtime-context mode below; do not route it to a generic métier.

### Resume

- `resume`, `résume`, or `reprends`: summarize the current conversation state: active outcome, settled decisions, completed work, pending proof, blockers, and the next safe action. This mode is read-only. It never approves a pending plan, installation, mutation, or external action merely because work is being resumed.

### Auto

- `auto [focus]`: when the complete corpus is available, route to its canonical autonomous business-improvement workflow. Otherwise report that autonomous execution needs the complete corpus and keep the lightweight plugin read-only.

### Blitz

- `blitz [scope or horizon]`: when the complete corpus is available, route to its canonical autonomous workflow. Otherwise report that autonomous execution needs the complete corpus and keep the lightweight plugin read-only. `blitz` always implies `#nolocal`, rejects `#local`, permits useful subagents only for independently valuable work, and never creates busywork merely to consume credits.

### Packs

- `packs`, `catalog`, `modules`, or `capabilities`: summarize `references/pack-catalog.md`.

### Stage pack

- `stage pack`, `generate pack`, `refresh pack`, `update pack`, `pack generation`, or `stager pack`: run `scripts/refresh_shipglows_pack.py <pack-id>` when a pack id is supplied and local ShipGlows source exists.

### Pack maintenance

- `pack maintenance`, `modify skills`, `publish pack`, or skill-to-pack update questions: summarize `references/pack-maintenance-playbook.md`.

### Shipglows main portability

- `shipglows-main`, `portability matrix`, `bundle readiness`, or `public pack`: summarize `references/shipglows-main-portability-matrix.md`.

### Spec ready start verify

- `spec`, `ready`, `start`, `verify`, `check`, `fix`, or their French equivalents: route through `references/shipglows-main-intents.md`.

### References

- `references`, `docs`, `site`, `web docs`, or `hosted docs`: summarize `references/reference-strategy.md`.

### Audit packaging

- `audit packaging`, `audit packs`, `portability`, or `local ShipGlows packaging`: run the packaging audit script when available.

### Maintainer

- `version dev de ShipGlows`, `develop ShipGlows itself`, `maintainer`, `owner workstation`, `editable ShipGlows clone`, or an equivalent explicit request to modify ShipGlows itself: use the maintainer workstation route below. Never reinterpret generic `full`, `all`, `development environment`, or `corpus` wording as maintainer authority.

### Install complete corpus

- `installation complète`, `corpus complet`, `install skills corpus`, or `full ShipGlows skills`: offer the sparse public skills-corpus setup script and run it only with explicit operator approval.

### Install optional packs

- Requests to install optional packs: install only when the named pack exists as a plugin or skill source. Otherwise report that the pack is planned but not generated yet.

### Product work

- Product, code, release, content, design, engineering, docs, or planning work: identify the matching public métier first, then resolve the matching pack and installed capability. Execute only with capabilities that are actually bundled or installed in the current session.

### Shipglows main intents

- For public `shipglows-main` intents, perform the portable gate, planning, checklist, command discovery, or bug triage that can be done from the current workspace. If the requested workflow needs unbundled ShipGlows references, tracking files, or tools, continue in partial mode and state the exact complete-corpus requirement instead of stopping early.
