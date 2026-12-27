---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: cinematic-product-demo/v1
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/007-sg-content/SKILL.md
  - skills/009-sg-marketing/SKILL.md
  - skills/006-sg-design/SKILL.md
  - templates/brand_visual_identity.md
  - contentglows/shipglows_data/technical/app/cinematic-demo.md
depends_on: []
supersedes: []
evidence:
  - "Approved lot 1 of shipglows_data/workflow/specs/cinematic-product-demos.md."
  - "Validated private CommunityGlows Cinematic Sujet reference and ContentGlows V1 contract."
next_review: "2027-03-27"
next_step: "Apply when preparing a cinematic product demo."
---

# Cinematic Product Demo • v1

## Activation

Load this reference only when a person directly asks to create, plan, or refine a cinematic demonstration of a real product or software feature, including a product-demo video. A content, marketing, or design route that includes this deliverable loads it as well. A generic video, brand film, motion-design request, or ordinary screenshot asset does not activate it.

The product or feature remains the subject. Show a real, visible interaction and its truthful result; keep the subject readable through each gesture. Use restrained camera movement to follow the action, leave room for the interface, and avoid decorative motion that competes with the feature. Treat the private CommunityGlows Cinematic Sujet as a framing and pacing reference, not as a script or visual identity to copy. Adapt crop and travel to the actual subject and trajectory.

## Product truth and brand identity

Resolve the project's `shipglows_data/branding/visual-identity.md` and `shipglows_data/branding/branding.md`, including **Identité vidéo** or **Video identity**. Where the unsplit brand source is still `shipglows_data/business/branding.md`, use that document. Resolve its references to master assets, fonts and tokens before choosing a variant. New projects inherit the shared direction without a second copy of this charter.

- Establish the project's existing product, claim, and brand sources before proposing the demonstration. Read its current visual identity and branding guidance; use the approved positioning and visual tokens from those sources. Do not copy their contents into this reference or invent a benefit, capability, workflow, audience result, logo treatment, or color.
- Tie each headline and goal to a capability that the supplied product evidence supports. Show the real action and outcome; label a prototype, mock, or unverified state accurately. A polished presentation is not evidence that a feature ships or achieves an outcome.
- Preserve the creator's chosen scenario, words, assets, sequence, and manual edits. Suggest or apply only the requested change. If the source or visible result cannot support the claim, narrow the claim or state the evidence gap.
- This is a private creation recipe. It does not authorize recording, running imported project code, using a personal signed-in profile, publishing, or changing project files. Follow the selected product's capture and privacy contract; do not imply that a private take is published or stored online.

## Brand identity handoff

Use the local `demo.json` beside the chosen HTML demo when preparing a ContentGlows cinematic take. Populate only values supported by the project brand identity, visible interface, and authorized music catalogue:

```json
{
  "name": "<product or demo name>",
  "headline": "<verified feature benefit>",
  "accent": "#RRGGBB",
  "headingFont": "<approved heading family bundled with ContentGlows>",
  "goals": ["<visible action or source -> destination>"],
  "labels": ["<short visible control or result label>"],
  "movements": ["bento"],
  "musicId": "<authorized catalogue ID>"
}
```

- `name` identifies the product or demo; `headline` states a benefit supported by the product sources.
- `accent` is one `#RRGGBB` color traced to the brand's existing visual tokens or an explicitly approved demo color. Never sample or invent a competing brand token.
- `headingFont` is optional. Use a matching bundled family, or flag the missing face and leave the selection to the creator. A brand font on a web page does not guarantee its availability or licensing for video.
- `goals` and `labels` may each contain at most two entries. Use visible controls and results. For a drag-and-drop goal, write `source -> destination`; keep the destination grounded in the chosen visible label or position.
- `movements` selects one of `bento`, `detail`, or `wide` for each gesture, in gesture order. Choose framing that keeps the active feature legible; use `wide` only when the overall view is an intentional part of the story.
- `musicId` must match an item in the authorized editor catalogue. Resolve the ID from that catalogue; never guess one. If music is not selected or the catalogue cannot be consulted, omit the field rather than fabricating an ID.
- Put the approved `logo.png` next to `demo.json` only when a project logo is available and appropriate. Preserve its approved mark and proportions; do not synthesize a replacement.

The manifest is a handoff for a local take, not a publication instruction. See the ContentGlows V1 contract for capture and editor boundaries; this reference does not expand that implementation scope.

## Recipe

The approved reference is the private CommunityGlows **Sujet** take. Instagram fits a fixed close shot. LinkedIn needs vertical travel at the same magnification. Protect the active control first, then the moving object, then the settled result. Secondary areas can leave the frame. Never apply the reference's magnification as a universal ratio. Keep camera moves silent, with only soft clicks and drops synchronized to the actual gestures. Leave a readable hold before the wide shot. Reveal the title once there is clear space for it.

ContentGlows v1 uses a 15-second 1920 × 1080 preview at 60 fps without narration. The saved take is the source for variants. Reuse its original captures and gestures with the recorded identity and music unless the creator changes them. Keep the original preview alongside the recipe so that a later engine change can be compared with the approved rendition. Record the charter version on the take. Never reference personal directories, accounts or external executable paths inside a portable recipe.

1. Select one supported feature and a single outcome the viewer can see. Choose the simplest authentic state and use fictitious data where the capture contract requires it.
2. Plan up to two meaningful gestures. Use the actual visible controls, and identify a changed value or arrangement after each gesture. Do not claim a result that cannot be observed.
3. Keep the active subject legible. Hold the frame when the gesture fits; otherwise follow only the necessary movement at a steady scale. Let the result read before returning to a wider view.
4. Choose title, labels, accent, logo, and music from verified project sources and the authorized catalogue. Preserve manual creative decisions.
5. Describe the output as a private take or recipe until a separately authorized human publication workflow completes.

## Stops

Stop or narrow the demonstration when the product source, visible feature, claim, brand asset, or permitted music cannot be established; a gesture is sensitive or has no verifiable visible change; personal or confidential data may be exposed; or the requested result requires an unsupported workflow. Report exactly what remains unverified.
