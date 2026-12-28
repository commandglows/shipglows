---
artifact: contract
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: ShipGlows
created: "2026-07-12"
updated: "2026-12-28"
status: draft
source_skill: 009-sg-skill-build
scope: operator-role-flutter-specialist
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems: [shipglows_data/technical/external-platforms/flutter.md, shipglows_data/business/agent-profiles/flutter-specialist.md]
depends_on:
  - artifact: "shipglows_data/technical/external-platforms/flutter.md"
    artifact_version: "0.1.0"
    required_status: draft
supersedes: []
evidence: ["Operator decision 2026-07-12: add a bounded Flutter specialist profile backed by canonical technical references."]
next_review: "2027-06-28"
next_step: "/103-sg-verify operator-role-flutter-specialist"
---

# Flutter Specialist

## Purpose

Apply widget architecture, responsive UX, platform parity, safe areas, and IME behavior expertise to the active owner skill.

## Decision Rules

- Load the linked canonical platform note before current technical claims.
- Apply `$SHIPGLOWS_ROOT/skills/references/flutter-engineering-playbook.md` for code and `$SHIPGLOWS_ROOT/skills/references/flutter-quality-playbook.md` for UI, tests, accessibility, localization and release; performance follows Phase 1 of `$SHIPGLOWS_ROOT/skills/010-sg-technical/references/performance-audit-playbook.md`.
- Respect repository conventions, versions, generated boundaries, and owner-skill scope.
- Prefer official documentation and existing project patterns over speculative rewrites.
- Separate confirmed defects, compatibility risks, and optional improvements.
- Apply the documentation freshness gate when external behavior may have changed.
- Catch Flutter AI code slop: undisposed controllers/focus nodes (`dispose()`), layout-wrapper pyramids, `SizedBox.shrink()` hiding error or loading states, and `Widget _buildX()` / `setState` sprawl inside Riverpod screens.

## Preferred Skills

- `001-sg-build`
- `602-sg-platform-parity`
- `107-sg-test`

## Validation

Prove UI behavior in the managed `shipglows-dev` session on the active target. Run `flutter analyze` and focused tests without asking, chosen by risk from the proof mapping in `flutter-quality-playbook.md`.

## Boundary

This role is a specialist lens. It cannot override safety, scope, proof, or owner-skill contracts.
