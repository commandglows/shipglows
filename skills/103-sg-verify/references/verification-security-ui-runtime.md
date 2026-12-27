---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.7.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-24"
status: active
source_skill: 103-sg-verify
scope: 103-sg-verify-security-ui-runtime
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/103-sg-verify/SKILL.md
  - skills/references/webextension-api-contract.md
  - skills/references/obsidian-plugin-workflow.md
  - tools/security_pattern_probe.py
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-08-30: Flutter verification starts on the registry-backed live development target; standalone builds remain package-sensitive checkpoints."
  - "Security, UI, and runtime proof gates extracted from the former monolithic verification contract."
  - "Operator directive 2026-12-24: require end-to-end user-journey and real-gesture verification across web, desktop/Tauri/WebView, and mobile surfaces so helper unit tests never certify an interactive UX flow."
next_step: "/103-sg-verify progressive lifecycle activation compaction wave 4"
---

# Security, UI, And Runtime Verification

Use only for an applicable surface. The activation contract supplies selected shared contracts directly.

## Security And Data

Map the actual internet-facing or privileged surface to relevant OWASP Top 10:2025 risks and ASVS v5.0.0 requirements. Pair the applicable OWASP stack class checklist with read-only `tools/security_pattern_probe.py` (`diff --base <ref> [--head <ref>]` on changed security surfaces, `scan` on security audits, and `bundle-scan --auto` when built client artifacts already exist) as deterministic supporting evidence inside the `OWASP Security Gate`. Verify authorization/resource/tenant boundaries—requiring `templates/two_account_isolation_test_playbook.md` proof whenever a public route, query, mutation, or action reads or mutates a private resource by id—input and exceptional-condition handling, integrity, secrets/logging, and residual gaps. One scan never proves complete coverage. Unproven critical security/data/workflow behavior blocks.

## UI And Design System

Confirm UI, IME, keyboard, overlay, responsive, spacing, typography, color, motion, target size, layout, and components use the canonical token/theme/component/measurement authority. Any literal must be named, scoped, platform-bound, and proven. Run the changed-file drift check or accept equivalent specialist evidence; unresolved drift prevents clean verification. For responsive UI changes, verify against `$SHIPGLOWS_ROOT/skills/references/responsive-layout-composition-playbook.md` with multi-viewport evidence (`320/390/768/1024/1366px` on web; compact/medium/expanded resize on Flutter) confirming zero horizontal overflow, zero masked clipping, clean wrapping, single-row `1024px+` desktop headers, and aligned sibling cards without orphan columns.

Visual success requires rendered human evidence when the contract demands it. Static checks, HTTP success, or source inspection cannot prove visual resolution.

**User-journey and real-gesture proof:** for any interactive UI flow (prompts, modals, overlays, forms, shortcuts, navigation, or multi-step handoffs across web, desktop/Tauri/WebView, or mobile), verify the complete end-to-end user journey on the target runtime—trigger, immediate readiness (including initial focus on prompted controls), primary completion, cancellation/back with focus and context restored, and interruption/error recovery—explicitly checking that container defaults, timers, or native window/WebView boundaries do not visibly break or sabotage the journey. Helper unit tests, typechecks, lint, or static source inspection never certify an interactive user journey; when live target execution is unavailable or skipped, name the exact unexercised user journey/gesture and keep the verification verdict `partial` rather than clean/verified.

## Flutter Proof Ladder

After Flutter performance changes, check the local radar for fresh evidence on the new revision. For opted-in Windows projects reuse the automatic capture after a managed Profile rebuild. Verify the product action separately and report missing evidence.

For performance acceptance, load `$SHIPGLOWS_ROOT/skills/references/flutter-engineering-playbook.md` and `$SHIPGLOWS_ROOT/skills/010-sg-technical/references/performance-audit-playbook.md`; use the latter's managed profile procedure and target-specific evidence rules. Optional external Flutter guides may supplement the review when available, but are not prerequisites. For the managed Windows probe and target-specific procedure, consult `$SHIPGLOWS_ROOT/shipglows_data/technical/flutter-performance.md` when available; its absence does not block verification.

Use widget/unit tests first, then the managed live `flutter run` session on the registry-backed active development target. Measure performance only in the managed profile session (`s start -ProjectPath <p> -FlutterDevice <device> -FlutterMode profile`; rebuild with `s restart … -FlutterMode profile`, since profile supports neither hot reload nor hot restart), never from debug numbers and never with a hand-run `flutter run --profile` or `flutter drive --profile`. Use Flutter Web smoke (`108-sg-browser` for non-auth, `109-sg-auth-debug` for auth) when browser behavior is relevant, not as a substitute for the selected native target. APK/AAB or standalone Windows builds are release/package checkpoints for risks that depend on installation, packaging, native plugins/DLLs, production mode, or startup without Flutter attached. IME, permissions, overlays, notifications, services, native plugins/channels, pickers, camera/mic, storage, installation, and device performance remain target-scoped. Skipping practical live-target evidence without a concrete exception yields `partial` or `not verified`.

## Runtime And External Proof

Verify safe Sentry/observability, diagnostics or log-copy, and commit/build plus Paris/UTC build header when applicable; static sites may document a valid exception. Reuse the project diagnostic helper/surface or justify a bounded addition. Gather safe local/browser/app/log evidence before asking the operator. Requests to the operator are limited to decisions, secrets, inaccessible environments, manual/device-only proof, or unsafe external side effects.

Hosted, production, provider, browser, auth, and manual evidence must identify scenario and target/environment. Missing target starts discovery rather than a readiness claim.

## Browser Extension APIs

For browser-extension API behavior, use `skills/references/webextension-api-contract.md`
to assess the browser/version matrix, permission and message trust boundaries,
restart behavior and observable API outcome. Chromium lifecycle lab evidence
remains scoped to its documented collectors and scenarios; missing API-specific
or other-browser proof stays partial.

## Obsidian Plugins

Use `skills/references/obsidian-plugin-workflow.md` for explicit artifact/build
and vault boundaries. Verify actual host loading, the requested interaction,
diagnostics and cleanup separately in an authorized disposable host environment.
Build or copy success never proves plugin loading; unavailable host evidence
remains partial. Do not infer dev's Windows Lab commands exist on this branch.
