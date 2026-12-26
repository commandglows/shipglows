---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.2.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-26"
status: draft
source_skill: 300-sg-docs
scope: external-platform-dart
owner: Diane
confidence: high
risk_level: medium
security_impact: medium
docs_impact: yes
linked_systems:
  - skills/references/operator-roles/dart-specialist.md
  - skills/references/flutter-engineering-playbook.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "Canonical sources: Dart language, effective Dart, and package documentation."
  - "2026-12-26 primary-source review: Dart 3.12, 3.13, and 3.14 announcements, dart.dev/changelog, dart.dev/resources/whats-new, very_good_analysis 11.1.0, and riverpod_lint 3.2.0."
next_review: "2027-03-26"
next_step: "/300-sg-docs technical audit"
---

# Dart Platform Note

## Purpose

Global ShipGlows cheat sheet for Dart language features, SDK migrations, analyzer plugins, build/link hooks, and primary-source verification across Flutter apps, shared pure packages, and Dart tooling.

## Source Map

| Need | Source |
| --- | --- |
| Language overview | https://dart.dev/language |
| Effective Dart | https://dart.dev/effective-dart |
| Primary constructors | https://dart.dev/language/primary-constructors |
| Dot shorthands & language evolution | https://dart.dev/resources/language/evolution |
| Automated SDK upgrades (`dart migrate`) | https://dart.dev/tools/dart-migrate |
| JS interop & `package:web` | https://dart.dev/interop/js-interop/package-web |
| Native build & link hooks (`@RecordUse`) | https://dart.dev/tools/hooks#link-hooks |
| Linter rules & analyzer options | https://dart.dev/tools/analysis |
| Package skills (`package:skills_lint`) | https://dart.dev/ai/package-skills |
| Pub tooling & workspaces | https://dart.dev/tools/pub |
| SDK changelog | https://dart.dev/changelog |
| Dart 3.12 / 3.13 / 3.14 announcements | https://dart.dev/blog/announcing-dart-3-12 , https://dart.dev/blog/announcing-dart-3-13 , https://dart.dev/blog/announcing-dart-3-14 |

## Freshness Evidence (2026-12-26: Dart 3.10 -> 3.14)

- **3.10:** Dot shorthands for concise unambiguous enum/static/named-constructor syntax.
- **3.11:** Deprecated lints `prefer_final_parameters`, `avoid_null_checks_in_equality_operators`, and `use_if_null_to_convert_nulls_to_bools`.
- **3.12:** Private named parameters (`{required this._field}`), Agentic Hot Reload via Dart MCP, native Git LFS in `dart pub`, and `dart info record-performance`.
- **3.13 (local workstation baseline `3.13.5`):** Stable primary constructors (`class Point(final int x, final int y);`) and semicolon empty bodies; `final` on ordinary parameters becomes a compile-time error; `@RecordUse` + `hook/link.dart` native library tree-shaking; `dart format` tall style and section-separated imports; `dart pub workspace list --json`; `analysis_server_plugin` protocol required by `riverpod_lint >= 3.1.9` (replacing `custom_lint`).
- **3.14 (Nov 11, 2026):** `dart migrate` (`--dry-run`, `--apply`, `--step=prepare|bump,cleanup`), stable `package:ffigen` (C/Objective-C) and `package:jnigen` (Java/Kotlin), `Uint8List.rangeEquals`, Wasm SIMD and standalone Wasm, `--no-deprecated-js-interop`, multi-`include:` in `analysis_options.yaml`, `async_return_with_no_await`, deprecated `avoid_private_typedef_functions` and `one_member_abstracts`, and removal of built-in fallback root certificates from the standalone Dart VM (use `--root-certs-file` / `--root-certs-cache` if system certificates are missing).
- **Ecosystem alignment:** `very_good_analysis` 11.1.0 requires Dart `^3.14.0`, adds `future_sync_value` and opt-outable `migrate_design_widgets`, and removes `use_late_for_private_fields_and_variables`. `riverpod_lint` 3.2.0 runs on `analysis_server_plugin` and recognizes `material_ui`/`cupertino_ui`.

## Freshness Gate Use

- `fresh-docs checked`: verified project `environment: sdk` constraint, `analysis_options.yaml` includes/plugins, and changelog impact before adopting new syntax or upgrading analyzer/lint packages.
- `fresh-docs gap`: adopting primary constructors, `very_good_analysis >= 11.1`, or `riverpod_lint >= 3.1.9` without verifying the project's Dart SDK floor and `dart.dev/changelog`.
- `fresh-docs conflict`: deprecated/removed lints still enabled, `custom_lint` configured alongside `analysis_server_plugin`, or `final` left on ordinary parameters under Dart 3.13+.

## ShipGlows Decision Rules

- Preserve null-safety and explicit async error handling (`unawaited_futures`, `discarded_futures`, `async_return_with_no_await`).
- Follow Effective Dart and the repository analyzer configuration; use `dart migrate --dry-run` before staged SDK bumps.
- Keep domain, data, and presentation boundaries explicit; use dot shorthands, private named parameters, and primary constructors only when supported by the package's `environment: sdk` floor.
- Avoid generated-file edits; update the generator source instead.
- Validate format, analyzer, tests, and code generation when applicable.

## Common Project-Local Fields

Record in `<governance-root>/shipglows_data/technical/platforms/dart.md` only when non-standard:
- SDK constraint floor and workspace layout (`resolution: workspace`)
- `analysis_options.yaml` include pins and `analysis_server_plugin` plugins
- Native hook / `ffigen` / `jnigen` build requirements and standalone VM certificate flags

## Security Notes

- Forbid deprecated JS interop (`dart:html`, `dart:js`, `dart:js_util`, `package:js`) and enforce `--no-deprecated-js-interop` for Web/Wasm builds.
- Inspect transitive dependencies with `dart pub deps` and `dart pub add --dry-run` before adoption; commit `pubspec.lock` for applications.
- Standalone Dart VM tools under 3.14+ must handle missing system CA bundles explicitly via `--root-certs-file` / `--root-certs-cache` rather than disabling TLS verification.

## Validation

Run `dart format --output=none --set-exit-if-changed`, `dart analyze`, and focused tests or generation checks.

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/dart.md
```

## Reader Checklist

- Bumping `environment: sdk` -> preview with `dart migrate --dry-run` and check removed/deprecated lints.
- Adding `riverpod_lint` or custom analyzer plugins -> verify `analysis_server_plugin` and Dart 3.13+ compatibility.
- Touching Web/Wasm code -> confirm `dart:js_interop` / `package:web` only.
- Touching native FFI/JNI -> keep bindings generated under `lib/services/native/` with `ffigen`/`jnigen` and `@RecordUse` link hooks where needed.

## Maintenance Rule

Update this note on each Dart stable release, breaking lint/formatter change, analyzer-plugin protocol change, or native-interop/Wasm baseline update.
