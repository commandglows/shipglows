---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-26"
status: draft
source_skill: 300-sg-docs
scope: external-platform-typescript
owner: Diane
confidence: high
risk_level: medium
security_impact: medium
docs_impact: yes
linked_systems:
  - skills/references/operator-roles/typescript-specialist.md
  - shipglows_data/technical/external-platforms/vue.md
  - shipglows_data/technical/external-platforms/astro.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "Canonical sources: TypeScript Handbook, TSConfig Reference, and release notes."
  - "2026-12-26 primary-source review: TypeScript 7.0 (July 2026) and 7.1 (7.1.2, Dec 17, 2026) native Go compiler announcements, TypeScript 6.0 final JS compiler note, npm registry versions, and local portfolio package.json survey."
next_review: "2027-06-26"
next_step: "/300-sg-docs technical audit"
---

# TypeScript Platform Note

## Purpose

Global ShipGlows cheat sheet for TypeScript freshness checks, compiler architecture (TS 6.0 JS compiler vs TS 7.x native Go compiler), `tsconfig` strictness, and primary-source verification across Astro sites, Vue 3 islands, Convex backends, WXT extensions, Obsidian plugins, TUI, and shared libraries.

## Source Map

| Need | Source |
| --- | --- |
| TypeScript Handbook | https://www.typescriptlang.org/docs/handbook/intro.html |
| TSConfig Reference | https://www.typescriptlang.org/tsconfig/ |
| Release notes overview | https://www.typescriptlang.org/docs/handbook/release-notes/overview.html |
| TypeScript 7.0 (native Go compiler) | https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/ |
| TypeScript 7.1 announcement | https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/ |

## Freshness Evidence (2026-12-26: TypeScript 6.0 -> 7.1.2)

- **Native Go compiler (TypeScript 7.0 / 7.1.2):** TypeScript 7.0 (July 2026) and 7.1 (`7.1.2`, Dec 17, 2026) ship the native Go `tsc` port (typically 8–12x faster builds, lower memory, LSP editor server). TypeScript 6.0 is the final JS-based compiler release.
- **TypeScript 7.1 additions:** import attributes in ambient modules (`with { type: "json" | "text" | "bytes" | "css" }`), content mapper packages and updated programmatic API, `--disableDynamicImportExtensionRewriting`, and an experimental Wasm package.
- **Embedded-language dual-compiler boundary:** Volar / `vue-tsc` (`3.4.x`), `@astrojs/check`, and MDX tooling may still rely on TypeScript 6.0's JS programmatic API until migrated. Keep `"typescript": "npm:@typescript/typescript6@^6.0.2"` (optionally alongside `"@typescript/native": "npm:typescript@^7.0.2"` for fast CLI checks) where embedded-language tools require it, and use native `typescript@^7.1` directly in pure TS projects (Convex backends, TUI, CLI, Obsidian plugins, libraries).
- **Modern strictness & runtime defaults:** `strict: true`, `noUncheckedIndexedAccess` where adopted, `verbatimModuleSyntax` (`import type`), `erasableSyntaxOnly` when targeting Node.js native type-stripping, `satisfies` over broad `as` casts, and `unknown` + Zod at trust boundaries.

## Freshness Gate Use

- `fresh-docs checked`: verified project `typescript` / `@typescript/native` versions, `tsconfig`, and Volar/`astro check` compatibility before compiler upgrades or new syntax adoption.
- `fresh-docs gap`: upgrading an Astro/Vue/MDX workspace from TS 6 alias to TS 7 without checking `vue-tsc` / `@astrojs/check` API support.
- `fresh-docs conflict`: transpilation or bundler success treated as type proof, or TS 7 assumed drop-in for every embedded-language plugin.

## ShipGlows Decision Rules

- Respect the project `tsconfig` and framework build contract; keep the TS 6/7 dual-compiler setup intentional in embedded-language repos.
- Prefer explicit domain types, discriminated unions, `satisfies`, and narrowing over unsafe assertions (`as any`, non-null `!`).
- Treat generated types (Convex `_generated`, Astro content types) and provider SDK types as owned boundaries.
- Run the project typecheck (`tsc`, `vue-tsc`, `astro check`); transpilation alone is not type proof.
- Check current release notes before relying on recently introduced syntax or compiler behavior.

## Common Project-Local Fields

Record in `<governance-root>/shipglows_data/technical/platforms/typescript.md` only when non-standard:
- Compiler pin (`typescript` native 7.x vs TS 6 alias + `@typescript/native`)
- Embedded-language checker (`vue-tsc`, `@astrojs/check`) and strictness deviations
- Validation scripts and build/typecheck order

## Security Notes

- Validate external JSON, HTTP payloads, webhooks, and form inputs at runtime (`unknown` + Zod); TypeScript types are erased at runtime and never enforce trust boundaries.
- Never suppress type checks with blanket `@ts-ignore` / `as any` around auth, entitlement, billing, or input-validation paths.

## Validation

Use the project package manager and declared typecheck/build scripts. Add focused tests when runtime behavior is not proven by types.

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/typescript.md
```

## Reader Checklist

- Touching `tsconfig.json` or `typescript` dependency -> confirm pure TS vs embedded-language (Astro/Vue/MDX) compiler requirement.
- Touching boundary parsers or API handlers -> verify runtime validation backs the TypeScript type.

## Maintenance Rule

Update this note when TypeScript major/minor releases change native compiler API coverage, embedded-language compatibility (Volar/`vue-tsc`/Astro), or ShipGlows strictness conventions.
