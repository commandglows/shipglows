---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-26"
status: draft
source_skill: 300-sg-docs
scope: external-platform-flutter
owner: Diane
confidence: high
risk_level: medium
security_impact: medium
docs_impact: yes
linked_systems:
  - skills/references/operator-roles/flutter-specialist.md
  - skills/references/flutter-engineering-playbook.md
  - skills/references/flutter-quality-playbook.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "Canonical sources: Flutter documentation, breaking changes, and testing guides."
  - "Flutter 3.47.1 dependency checks set the supported Android floors to Gradle 8.14.0, AGP 8.11.1, and KGP 2.2.20 while warning below the AGP 9 transition target."
  - "Flutter issue 189383 and pull request 188716 document the AGP 9 transition and explicitly validate AGP 8.11.1 with Gradle 8.14."
  - "2026-12-26 primary-source review: Flutter 3.47 (Aug 2026) and Flutter 3.50 (Nov 11, 2026) announcements, breaking changes, material_ui/cupertino_ui migration guide, android-build-tool-minimum-versions, native interop docs, web Wasm/content-hashing docs, Widget Previews, AI tools, and local workstation baseline (Flutter 3.50.3, Dart 3.14.3)."
next_review: "2027-03-26"
next_step: "/300-sg-docs technical audit"
---

# Flutter Platform Note

## Purpose

Global ShipGlows cheat sheet for Flutter freshness checks, compatibility thresholds, and primary-source verification across Web, Android, iOS, Windows, macOS, and Linux. It complements `skills/references/flutter-engineering-playbook.md` and `skills/references/flutter-quality-playbook.md`.

## Source Map

| Need | Source |
| --- | --- |
| Docs overview | https://docs.flutter.dev/ |
| What's new in docs | https://docs.flutter.dev/release/whats-new |
| Breaking changes & migrations | https://docs.flutter.dev/release/breaking-changes |
| Standalone `material_ui` & `cupertino_ui` migration | https://docs.flutter.dev/release/breaking-changes/material-ui-and-cupertino-ui |
| Android build-tool minimums (3.50) | https://docs.flutter.dev/release/breaking-changes/android-build-tool-minimum-versions |
| Built-in Kotlin Gradle migration | https://docs.flutter.dev/release/breaking-changes/migrate-to-built-in-kotlin |
| Direct native interop (`ffigen`, `jnigen`, Pigeon, hooks) | https://docs.flutter.dev/interop |
| WebAssembly & Web deployment | https://docs.flutter.dev/platform-integration/web/wasm |
| Flutter Widget Previewer | https://docs.flutter.dev/tools/widget-previewer |
| App architecture guide | https://docs.flutter.dev/app-architecture/guide |
| AI tools & Flutter Accessibility agent | https://docs.flutter.dev/ai/tools |
| Testing overview | https://docs.flutter.dev/testing/overview |
| Flutter 3.47.1 DependencyVersionChecker | https://github.com/flutter/flutter/blob/3.47.1/packages/flutter_tools/gradle/src/main/kotlin/DependencyVersionChecker.kt |
| AGP 9 transition references | https://github.com/flutter/flutter/issues/189383 , https://github.com/flutter/flutter/pull/188716 , https://github.com/flutter/flutter/issues/181557 |

## Freshness Evidence (2026-12-26: Flutter 3.47 -> 3.50 Transition)

- **Workstation baseline vs latest stable:** Local host runs Flutter `3.50.3` / Dart `3.14.3` (on the Flutter `3.50` / Dart `3.14` stable line released Nov 11, 2026). Keep existing 3.47 apps compatible until an explicit upgrade is planned and proved.
- **Android compatibility matrix (3.47 vs 3.50):**
  - Flutter 3.47 floor (inclusive minimum): AGP `8.11.1`, Gradle `8.14.0`, KGP `2.2.20` (warnings toward AGP 9 / Gradle 9.1). Preserve the project pin until AGP 9 migration is explicitly implemented and proved; do not label AGP `8.11.1` + Gradle `8.14` incompatible with Flutter 3.47 without a failing Android build.
  - Flutter 3.50 floor: AGP `9.1.1` (warns `< 9.3.1`, rejects `>= 10.0`), Gradle `9.3.1` (warns `< 9.5.0`), KGP `2.4.10` (warns `< 2.4.20`; skipped when `android.builtInKotlin=true`), Java `17+`. Default SDK variables: `compileSdk`/`targetSdk` API `36`, `minSdk` API `24`. Direct Gradle invocations keep `android.builtInKotlin=false` and `android.newDsl=false` until every plugin supports Built-in Kotlin.
  - Keep Android toolchain compatibility separate from Windows execution trust. A Windows Application Control refusal to load unsigned Dart binaries is not evidence of an AGP or Gradle failure.
- **Design system decoupling:** Flutter 3.47 introduced standalone `package:material_ui` and `package:cupertino_ui` 1.0; Flutter 3.50 formally deprecates bundled `package:flutter/material.dart`, `package:flutter/cupertino.dart`, and their `flutter_localizations` delegates, and defaults new projects to `package:material_ui`. Migrate with `dart fix --apply --code=migrate_design_widgets`, restrict `flutter_localizations` to `show GlobalWidgetsLocalizations`, and use `MaterialUiCompatibilityBridge` for legacy dependencies. Upgrading a UI dependency to a `material_ui`-migrated major (e.g. `go_router >= 18`, `flutter_riverpod >= 3.5`) inside an unmigrated app breaks `MaterialLocalizations`, theme lookup, and ancestor widgets (`MaterialUiCompatibilityBridge` only works inside a migrated app).
- **Direct native interop (3.50):** `package:ffigen` (C / Objective-C) and `package:jnigen` (Java / Kotlin) are stable alongside Pigeon native interop mode and Dart Build Hooks (`hook/build.dart`, `hook/link.dart` + `@RecordUse` tree-shaking).
- **Web & Wasm (3.50):** `flutter build web --wasm` supports opt-in Safari 26.2+ and Firefox 147+ via `wasmAllowList` in `web/flutter_bootstrap.js`; `--web-content-hash` enables immutable long-TTL caching for hashed assets with `no-cache` on `index.html` and `flutter_bootstrap.js`; `--no-deprecated-js-interop` fails builds using legacy JS libraries; `SafeArea` supports `viewport-fit=cover` on mobile browsers; `WebParagraph` (Chrome experimental) shrinks CanvasKit text payload.
- **Desktop, Apple & Engine:** Impeller is default on desktop (3.47+); Flutter 3.50 adds GPU SDF rendering, Windows OpenGL ES 3 default (with ES 2 fallback), desktop flavor guides, and HCPP on Android API 34+ Vulkan. Swift Package Manager is replacing CocoaPods (CocoaPods trunk read-only Dec 2026); Xcode 27 / iOS 27 readiness and Apple Silicon host transition (`--enable-macos-arm64-only`) are active. Widget Previews graduated to stable (3.47+); official Flutter AI plugins and `package:skills_lint` are documented under `/ai`.

## Freshness Gate Use

- `fresh-docs checked`: verified target Flutter version, breaking changes, dependency majors (`material_ui` alignment), and platform build-tool pins against primary sources and local `pubspec.yaml` / `pubspec.lock`.
- `fresh-docs gap`: SDK upgrades, Android/Apple toolchain changes, or Wasm deployment assumptions made without checking the current Flutter version and breaking-change pages.
- `fresh-docs conflict`: local project config, dependency majors, or docs contradict current Flutter SDK behavior (e.g. `material_ui` dependency inside an unmigrated app, AGP below 3.50 floor, or `Semantics(header: true)` on mobile).

## ShipGlows Decision Rules

- Preserve platform parity, responsive layout, safe areas, and keyboard/IME behavior across all six targets.
- Follow project state-management and navigation conventions; do not mix `package:flutter/material.dart` dependencies carelessly during the 3.47 -> 3.50 transition.
- Keep widgets focused and avoid business logic in presentation code.
- Check current breaking changes before SDK-sensitive migrations; recheck exact Flutter source before raising managed baselines.
- Require analyzer, tests, and managed-session device/browser proof proportional to the change.

## Common Project-Local Fields

A project using Flutter with local platform nuances records in `<governance-root>/shipglows_data/technical/platforms/flutter.md`:
- Pinned Flutter/Dart versions and target list (Web, Android, iOS, Windows, macOS, Linux)
- UI library state (`package:flutter/material.dart` vs standalone `material_ui` / `cupertino_ui`)
- Android AGP / Gradle / KGP / `builtInKotlin` flags and Apple SwiftPM status
- Declared `.shipglows.flutter.json` recipe and Doppler scope name (names only, never secret values)
- Web Wasm / caching headers and validation commands

## Security Notes

- Flutter 3.50 release Android builds ignore external `Intent` extras (`route`, `dart_entrypoint`, `cached_engine_id`) and reject runtime engine flags (`--dart-flags`); route deep links through `go_router` and keep configuration in declared recipes.
- Security locks over `flutter_secure_storage` / Android Keystore must fail closed; shared packages never call blanket `deleteAll()` or enable `resetOnError: true`.
- Identity uses Clerk hosted OIDC + PKCE via `shipglows_clerk_auth` — never add auth bypass flags, debug routes, or fake sessions.

## Validation

Run `flutter analyze`, focused tests, and the managed-session verification or operator-approved platform build proof.

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/flutter.md
```

## Reader Checklist

- Touching `pubspec.yaml`, `material_ui`/`cupertino_ui`, `go_router >= 18`, or `flutter_riverpod >= 3.5` -> verify UI library alignment first.
- Touching `android/` Gradle/AGP/KGP -> check the 3.47 vs 3.50 compatibility matrix before changing pins.
- Touching Web builds or JS interop -> check `--wasm`, `--web-content-hash`, and `--no-deprecated-js-interop`.
- Touching iOS/macOS plugins -> keep SwiftPM enabled and verify Xcode 27 readiness.

## Maintenance Rule

Update this note on each Flutter stable release, breaking-change shift in Android/Apple/Web baselines, UI-package migration milestone, or ShipGlows runtime/toolchain change.
