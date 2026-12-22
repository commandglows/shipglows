---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-21"
updated: "2026-12-21"
status: active
source_skill: 900-shipglows-core
scope: shared-capabilities-reuse-gate
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shared_capabilities.py
  - tools/check_pins.py
  - tools/codebase-mcp/server.py
  - cli/contract/schema_catalog.py
  - skills/references/private-data-repo-contract.md
  - skills/references/implementation-excellence-preflight.md
  - skills/100-sg-spec/references/spec-intake-and-investigation.md
  - skills/306-sg-scaffold/references/scaffold-discovery-playbook.md
  - skills/102-sg-start/references/implementation-and-proof.md
  - skills/301-sg-context/SKILL.md
depends_on:
  - artifact: skills/references/private-data-repo-contract.md
    artifact_version: "2.2.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-21 Temps 1: auto-generated shared capabilities registry, CLI/contract/MCP read-only surface, and Build-vs-Reuse Gate."
next_review: "2027-06-21"
next_step: none
---

# Shared Capabilities Reuse Gate

Direct leaf reference; it loads nothing else.

## Canonical Generated Registry

The shared capabilities registry is generated solely from real manifests (`pubspec.yaml`, local plugins in `analysis_options.yaml`, `package.json`, `pyproject.toml`, `shared/`, `contracts/`, and optional validated `shipglows.capabilities.json` sidecars) by `shipglows capabilities sync`. It lives at `$SHIPGLOWS_PRIVATE_DATA_DIR/capabilities/registry.json` (`schema_version: 1`) with its human summary `$SHIPGLOWS_PRIVATE_DATA_DIR/capabilities/index.md`.

- **Never hand-edit** `registry.json` or `index.md`; regenerate with `shipglows capabilities sync` (check drift with `sync --check`).
- **Standing read-only access:** reading `capabilities/registry.json` and `capabilities/index.md` is ambient read-only context like `projects/`; writing requires manifest `write` permission on the `capabilities` namespace and explicit approval.
- **Portability and safety:** persisted entries contain repo slugs and repo-relative POSIX paths only—never absolute host paths or credentials.
- **Truth precedence:** actual source manifests remain authoritative if the snapshot is stale; never infer unverified runtime availability from the registry alone.

## Build-vs-Reuse Gate (Before Spec, Scaffold, or Code)

Before designing, scaffolding, or coding any reusable UI component, service, domain core, Astro module, analyzer plugin, backend helper, or cross-surface contract:

1. Search existing capabilities in FR or EN with `shipglows capabilities search --query "<need>"` or MCP tool `shared_capabilities_search`.
2. Reuse the maintained shared package or contract whenever it covers the need (respecting `shipglows_app` vs framework boundaries and `engine-refs` pins).
3. If declining an existing match, record the concrete technical or product constraint why it cannot apply; never silently duplicate a maintained shared brick.
4. Exclude demo/example/gallery entries (default behavior) unless inspecting usage examples.

## Cross-Repo Impact Gate (Before Editing a Shared Engine or Contract)

Before modifying or removing a public API, schema, token, or contract in any shared engine:

1. Run `shipglows capabilities impact --capability <id-or-name>` or MCP tool `shared_capabilities_impact`.
2. Review direct and transitive intra-engine dependents, cross-repo consumer projects, pinned-commit drift (`behind_head`, `missing_pin`, `unpushed`, `not_on_main`), related contract mirrors, and duplicate-engine warnings.
3. Align affected consumers and `engine-refs` before approved pushes (see delivery checks below).

## Delivery checks

Before verifying or shipping a shared engine manifest or public API change, review impact for each affected capability. For removals, capture consumers before regeneration. Run `shipglows capabilities sync --check` against the proposed state and `shipglows check-pins check --repo <consumer-root>` for each affected repository. Report missing evidence or drift before clearance. Neither check authorizes regeneration, pin updates or publication.

## DRY Drift & Extraction Audit

Run `shipglows capabilities audit` to inspect:

- `duplicate_capabilities`: same package name exported by more than one engine;
- `orphan_engines`: engines with zero non-demo consumer projects;
- `unused_capabilities`: non-demo libraries without observed consumers or dependents, including development usage. Standalone Flutter apps with an `app/lib/main.dart` entry point are excluded;
- `contract_mirror_drifts`: SHA-256 mismatches between embedded `contract/*.json` copies and canonical `shared/<name>/` schemas;
- `pin_drift_consumers`: consumer surfaces with stale, missing, or unpushed pins. For `behind_head`, `remote_tracking: current` means the pin matches the last known remote tip. Verify remote freshness before updates and keep the local HEAD check before shipping;
- `projects_missing_stack_json`: scanned project repos lacking `shipglows_data/stack.json`.

## Portfolio feedback loop

For every project, inspect package references returned by search.
Read the relevant owner decision and usage before choosing reuse, extension or local code.
On a fix, inspect affected consumers for the same failure and report evidence separately.
Record constraints, rejected alternatives and follow-up in the existing owner spec.
Review audit suggestions against product behavior, existing shared imports and change cost.
Search and impact return decision notes from tools/architecture_decisions.json.
For À réexaminer, check both sources and the reopening condition before relying on the choice.
Never refresh evidence fingerprints just to clear a warning.
Check architecture_coverage for actual local sources, tests and docs. Missing checkouts are unverified. Shared engines are inventoried separately. Similarity is a lead only. Never extract or propagate changes automatically.
At closure check snapshot drift, including reference changes. Keep regeneration approval explicit.

## Reporting

- `report=user`: state in plain language which shared brick is reused (or why a new one is justified), which consumer products are impacted by a shared-engine change, and any duplicate or drift found.
- `report=agent`: cite capability IDs, engines, consumer counts, pin-drift states, and mirror-drift statuses without dumping full registry payloads.
