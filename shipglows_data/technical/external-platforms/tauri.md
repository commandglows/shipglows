---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "0.1.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-26"
status: draft
source_skill: sg-docs
scope: external-platform-tauri
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/preferred-stacks.md
  - skills/references/cross-platform-runtime-selection.md
  - skills/references/documentation-freshness-gate.md
  - templates/project_platform_usage.md
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/README.md"
    artifact_version: "0.1.0"
    required_status: "draft"
supersedes: []
evidence:
  - "2026-12-26 primary-source review: v2.tauri.app/security/, npm @tauri-apps/cli@2.13.1 & @tauri-apps/api@2.13.0, and local environment.md baseline (Rust 1.97.1; Tauri CLI 2.11.4; Android API 36; NDK 29.0.14206865)."
next_review: "2027-06-26"
next_step: "/sg-docs technical audit"
---

# Tauri Platform Note

## Purpose

Global ShipGlows cheat sheet for Tauri v2 freshness checks, trust boundaries, capabilities/permissions/scopes, OS WebView security posture, and toolchain alignment. Tauri is a rare desktop exception in ShipGlows (Flutter remains the universal application default).

## Source Map

| Need | Source |
| --- | --- |
| Tauri v2 overview | https://v2.tauri.app/ |
| Security & trust boundaries | https://v2.tauri.app/security/ |
| Capabilities | https://v2.tauri.app/security/capabilities/ |
| Permissions & Scopes | https://v2.tauri.app/security/permissions/ , https://v2.tauri.app/security/scope/ |
| CSP & Isolation Pattern | https://v2.tauri.app/security/csp/ , https://v2.tauri.app/concept/inter-process-communication/isolation/ |
| CLI & API packages | https://www.npmjs.com/package/@tauri-apps/cli , https://www.npmjs.com/package/@tauri-apps/api |

Freshness evidence on 2026-12-26:

- Latest published packages: `@tauri-apps/cli` `2.13.1`, `@tauri-apps/api` `2.13.0`.
- Local validated baseline (`environment.md`): Rust `1.97.1`, Tauri CLI `2.11.4`, Android API `36`, NDK `29.0.14206865` (detected Tauri Android projects may show `migration_required` against that baseline).
- Tauri v2 relies on the OS WebView rather than bundling a browser engine, shrinking binary size and inheriting OS security patches faster, while enforcing strict IPC boundaries through **Capabilities**, **Permissions**, **Scopes**, and **Runtime Authority**.

## Freshness Gate Use

- `fresh-docs checked`: verified Tauri CLI/API, Rust toolchain, Android API/NDK pins, and capability/permission files before changing commands, plugins, or build settings.
- `fresh-docs gap`: adding IPC commands, plugins, filesystem/shell access, or upgrading Tauri/Rust without checking current v2 docs and local capability definitions.
- `fresh-docs conflict`: introducing React in a Tauri webview, bypassing capabilities with wildcard permissions, or proposing Tauri as a replacement for Flutter on greenfield apps.

## ShipGlows Decision Rules

- Keep Tauri as a rare, explicitly approved desktop exception (with Vue 3 for the webview frontend, never React); default greenfield apps to Flutter.
- Treat Rust core and WebView frontend as separate trust zones: expose only minimal, typed IPC commands with least-privilege **Capabilities**, **Permissions**, and **Scopes**.
- Never grant broad filesystem, shell, HTTP, or process scopes without explicit product justification and path/URL validation inside Rust.
- Clean up raw local build outputs (`target/`, bundle artifacts) immediately after recording local verification proof; store signing and distribution remain operator-gated.

## Common Project-Local Fields

Record in `<governance-root>/shipglows_data/technical/platforms/tauri.md`:
- Rust, `@tauri-apps/cli`, `@tauri-apps/api`, Android API, and NDK versions
- Enabled plugins and capability/permission files under `src-tauri/capabilities/`
- CSP policy and Isolation Pattern status
- Signing/updater setup (key names only, never values) and local validation commands

## Security Notes

- Every IPC command is a trust boundary: validate inputs and enforce **Runtime Authority** / **Scopes** in Rust, never rely on frontend checks alone.
- Configure a restrictive Tauri CSP and consider the **Isolation Pattern** when rendering untrusted or complex third-party content inside the WebView.
- Never embed private keys, updater signing keys, API secrets, or Doppler tokens in frontend assets or committed config files.

## Validation

Run Rust/frontend checks (`cargo check`, typecheck, focused tests) and, when genuinely verifying target compilation, a local build whose raw outputs (`target/`, bundle artifacts) are cleaned up immediately after recording proof.

```bash
python3 tools/shipglows_metadata_lint.py shipglows_data/technical/external-platforms/tauri.md
```

## Reader Checklist

- `src-tauri/`, `tauri.conf.json`, or `@tauri-apps/*` found -> load this note and verify Rust/CLI/NDK alignment.
- New Tauri command or plugin -> verify least-privilege Capability, Permission, and Scope definitions plus Rust-side validation.
- CSP or WebView change -> confirm restrictive CSP and no untrusted script/secret exposure.

## Maintenance Rule

Update this note on Tauri major/minor releases, Rust/Android NDK baseline changes, or ShipGlows IPC/security policy updates.
