---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-26"
status: active
source_skill: 008-sg-customer
scope: user-profiling-and-intake
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/008-sg-customer/SKILL.md
  - skills/008-sg-customer/references/onboarding-playbook.md
  - skills/006-sg-design/references/design-reference-index.md
  - skills/009-sg-marketing/references/gtm-audit-playbook.md
  - skills/009-sg-marketing/references/market-study-playbook.md
  - shipglows_data/technical/product-behavior-intelligence.md
depends_on: []
supersedes: []
evidence:
  - "Operator direction 2026-12-26: ShipGlows skills present products well but lacked a systematic doctrine and shared packages for investigating user profiles and primary problems with live product previews."
next_review: "2027-03-26"
next_step: "Apply when creating or auditing onboarding, web pre-qualification, or in-app user profiling."
---

# User Profiling And Intake Contract

## Purpose And When To Load

Load this contract whenever designing, implementing, changing, or auditing:

- first-run product onboarding or setup flows;
- marketing-site pre-qualification cards or entry quizzes;
- in-app user profiling, intent discovery, or template/guide choosers;
- GTM, positioning, or retention analyses that rely on declared user profiles.

## Show, Don't Just Ask (Enriched Choices + Live Preview)

- Prefer 1–3 high-signal questions focused on the user's primary problem, role, or goal rather than long demographic forms.
- Present each choice as an enriched card: clear icon or emoji, bold action/problem title, and a one-line subtitle stating the concrete outcome.
- Pair choices with a live contextual preview ("What this looks like in [Product]") that updates immediately on hover, keyboard focus, and selection.
- Personalize the preview with already-known safe context (for example a display name or chosen locale) when available; never invent facts or hide unavailable product capabilities.
- On narrow viewports, place a compact live preview inline under the choices instead of dropping it silently or causing overflow.

## Where To Profile Beyond Onboarding

1. **First-run onboarding**: ask the primary problem/goal before generic feature tours so the first screen reflects the user's need.
2. **Marketing-site pre-qualification**: hand off structured choice IDs via `vf_*` query parameters (`QuizHandoffContext`) into the app or booking link so users never repeat themselves.
3. **Contextual in-app micro-questions**: place lightweight 1-question prompts at high-signal moments: first entry to a major module, template/guide picker, post-first-success pulse, or upgrade/cancellation exit.

## Actionable Loop (Capture -> Personalize -> Measure -> Feed Product & GTM)

- **Personalize immediately**: map declared option `tags` to initial workspace state, suggested templates, and `shipglows_guide` `GuideLauncher(recommendedTags:)` / `GuideTour.audienceTags`.
- **Measure anonymously (CNIL-safe)**: emit only structured choice-ID labels, never free text or PII, capped at 100 characters:
  - `intake:<intakeId>:view`
  - `intake:<intakeId>:choice:<stepId>.<optionId>`
  - `intake:<intakeId>:complete`
  - `intake:<intakeId>:skip`
  Backend aggregates drop groups below 10 distinct visitors and round visible counts to the nearest ten.
- **Feed Product & GTM**: cross-segment activation and retention by declared profile/problem inside `shipglows_data/technical/product-behavior-intelligence.md`, and ground `009-sg-marketing` positioning, copy, and channel priorities in observed profile distributions rather than guesses.

## Privacy, Optionality, And Sensitive-App Guardrails

- Keep profiling skippable and deferrable without punishment; never coerce answers or block core product access behind optional profiling.
- On sensitive, health, addiction, or wellbeing apps (for example Claiire), make skip explicit and non-coercive, keep tone calm, and avoid urgency or pressure.
- Never transmit free-text answers in URLs (`vf_*`), handoff links, or analytics events.
- Never fabricate user profiles, quotes, or demand percentages; missing or sub-threshold data stays hidden or labeled as insufficient.

## Shared ShipGlows Packages

- **Flutter contract & tracking labels**: `shipglows_quiz_core` (`QuizOption` `description`/`icon`/`tags`, `QuizSession.profileTags`, `profileIntakeTrackLabel`, `QuizHandoffContext.problem`).
- **Portable TypeScript contract**: `@shipglows/quiz` (`description`/`icon`/`tags`, `QuizSession.profileTags`, `profileIntakeTrackLabel`).
- **Flutter quiz widgets**: `shipglows_quiz` (`QuizOptionTile`, `QuizQuestion`, `QuizJourney` with `optionLeadingBuilder` and `onActiveOptionChanged`).
- **Flutter onboarding flow**: `shipglows_onboarding` (`OnboardingProfilePage`, `OnboardingProfileOption`, `OnboardingProfileResult`, live `previewBuilder` on `OnboardingQuizPage`).
- **Flutter recommended guides**: `shipglows_guide` (`GuideLauncher(recommendedTags:)`, `GuideTour.audienceTags`).
- **Web onboarding / pre-qualification**: `@shipglows/astro-onboarding` (`ProfileIntakeCard.astro`, `defineProfileIntake`, `buildProfileHandoffUrl`).
- **Anonymous profile analytics**: `shipglows-analytics-engine` (`AudienceProfileIntake`, `ProfileIntakesPanel`) fed by ContentGlows `get_profile_intakes` / `profileIntakes`.

## Proof

Verify real end-to-end behavior before claiming completion:

- hover, keyboard focus, and selection all update the live preview without layout shift or overflow (desktop and narrow viewports);
- reduced motion disables preview/page transition animations with the same end state;
- skip advances cleanly without penalty and does not emit false completion events;
- selection tags flow to recommendations/handoff URLs cleanly with zero free-text or `sg_*` leakage;
- telemetry emits only bounded choice-ID labels and backend aggregates enforce the 10-visitor minimum and rounding.
