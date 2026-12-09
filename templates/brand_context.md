---
artifact: brand_context
metadata_schema_version: "1.0"
artifact_version: "0.3.0"
project: "[project name]"
created: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
status: draft
source_skill: 300-sg-docs
scope: brand
owner: "[owner]"
confidence: medium
risk_level: medium
brand_voice: "[voice]"
trust_posture: "[trust posture]"
security_impact: unknown
docs_impact: yes
evidence: []
linked_artifacts: []
depends_on: []
supersedes: []
next_review: "YYYY-MM-DD"
next_step: "/sg-docs audit"
---

# Brand Context

## Brand Core

<!-- Purpose, promise, point of view and durable principles grounded in the business/customer context. -->

## Desired Emotional Response

<!-- What the priority customer should feel before, during and after the experience. -->

## Personality

<!-- Three to five traits with behavioral meaning and explicit opposites. -->

## Voice And Tone

<!-- Stable voice plus contextual tone shifts for discovery, success, error, payment, support and recovery. -->

## Trust Posture

<!-- How the brand earns trust: transparency, proof, restraint, control, privacy and recovery behavior. -->

## Messaging And Vocabulary

<!-- Preferred terms, avoided terms, naming conventions and message hierarchy. -->

## Claims Boundaries

<!-- Supported, prohibited and evidence-pending claims. -->

## Visual Direction

<!-- Desired qualities, references, anti-references and accessibility constraints; avoid prescribing arbitrary implementation. -->

- Visual identity authority: `shipglows_data/branding/visual-identity.md` (initialized from `templates/brand_visual_identity.md` for canonical token binding, measured color/contrast, cross-surface typography open-font fallback matrix, and logo Do/Don't rules).
- Master brand assets and standalone HTML Brand Sheet: `shipglows_data/branding/assets/README.md` (initialized from `templates/brand_assets_index.md`).

## Touchpoint Behavior

<!-- How brand choices appear in onboarding, core value, empty/error states, conversion and support. -->

## Decisions, Hypotheses And Unknowns

<!-- Make confirmed brand rules and unresolved choices independently visible. -->

## Bundle And Shareability Boundary

- Canonical `shipglows_data/branding/` bundle: `branding.md` (`brand_context`), `visual-identity.md` (`brand_visual_identity`), `assets/README.md` (`brand_assets_index`), plus optional leaves (`voice-and-tone.md`, `messaging-pillars.md`, `brand-rules.md`).
- Internal governance boundary: `branding.md` contains internal strategy, positioning decisions, and claims boundaries; never export it verbatim as an external Brand Kit or press kit (follow the Shareable External Brand Kit Boundary in `skills/006-sg-design/references/brand-identity-playbook.md`).
