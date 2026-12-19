---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.1"
project: ShipGlows
created: "2026-08-07"
updated: "2026-12-19"
status: active
source_skill: 202-sg-emailing
scope: accessible-email-technical-setup
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/202-sg-emailing/SKILL.md
  - skills/202-sg-emailing/references/accessible-email-writing-playbook.md
  - skills/references/documentation-freshness-gate.md
depends_on: []
supersedes: []
evidence:
  - "Resend, 6 Tips for Accessible Emails, updated 2026-07-09: https://resend.com/blog/6-tips-for-accessible-emails"
  - "Email Markup Consortium, Accessibility Report 2026: https://emailmarkup.org/en/reports/accessibility/2026/"
next_review: "2027-02-07"
next_step: "/103-sg-verify accessible email technical setup"
---

# Accessible Email Technical Playbook

Minimum technical setup and verification for accessible HTML email. Clients sanitize markup unevenly, so accessible source never guarantees an accessible received message. Copy lives in the writing playbook; sending identity/DNS/compliance live in the deliverability playbook.

## Freshness And Benchmark

Dated benchmark: [Email Markup Consortium — Accessibility Report 2026](https://emailmarkup.org/en/reports/accessibility/2026/) (tests sent markup and 37 HTML/CSS accessibility features across 43 client surfaces, not client apps themselves). Variance is wide: never generalize one client score. Before changing client behavior, stack setup, or QA matrix, apply `skills/references/documentation-freshness-gate.md`, recheck the report, and consult current official docs.

## Markup Baseline

- Complete document with short message-specific `<title>` for web fallbacks.
- BCP 47 `lang` and `dir` on `<html>`, duplicated on each direct `<body>` child (`lang="und"` only as explicit last resort).
- Semantic source order and native headings, paragraphs, lists, links, and buttons (never layout position as reading order).
- Avoid layout tables; when required, add `role="presentation"` or `role="none"` (never on real data tables).
- Every `<img>` needs explicit `alt`: meaningful for informative/functional images, `alt=""` for decoration. Linked images must expose destination even without ARIA.
- Prefer visible descriptive link text; treat `aria-label`, `title`, generated content, and visually hidden repairs as fallbacks.
- Keep zoom/scaling enabled, touch targets usable, live text readable, and narrow viewports free of essential text baked into images.
- Set explicit foreground/background colors with sufficient contrast. Treat `prefers-color-scheme`, `prefers-reduced-motion`, `:hover`, `:focus`, and ARIA as progressive enhancement only.
- Generate and test a meaningful `text/plain` part preserving message, links, CTA, footer, and opt-out path.

## Safe Component Defaults

Centralize `lang`/`dir`/title plumbing, explicit `alt` review (not blank-default theater), `presentation` roles on layout primitives only, semantic heading/text components, contrast-safe dark-mode-resistant tokens, descriptive CTA APIs, and plain-text rendering. Check local versions/changelogs, Freshness Gate, and regressions before upgrading packages.

## Verification Ladder

1. **Static checks:** `lang`/`dir`, title, heading order, `alt`, link names, layout-table roles, zoom, computed contrast.
2. **Rendered inspection:** check HTML after framework and ESP transformation, not just source.
3. **Manual review:** screen reader in source order, keyboard where interactive, images off, zoom/scaling, forced dark mode.
4. **Client matrix:** representative audience clients—at minimum WebKit renderer plus relevant Gmail/Outlook (add legacy Windows Outlook if enterprise/gov users rely on it).
5. **Fallback review:** `plain-text` part and web version preserve purpose, links, CTA, preferences, and unsubscribe.

Record client, platform, version/date, assistive tech, message ID/redacted fixture, and result; never extrapolate from one inbox or screenshot.

## Release Gate

Ready only when: writing review is done; transformed HTML passes static checks; manual review covers contextual `alt`, link purpose, reading order, zoom, contrast, images-off, and primary assistive-tech flow; client matrix results and accepted limits are recorded; plain-text and unsubscribe/preferences work; limitations have content-preserving fallbacks. Automated passes are evidence, not conformance.

## Validation

```bash
python3 tools/shipglows_metadata_lint.py skills/202-sg-emailing/references/accessible-email-technical-playbook.md
rg -n "Accessibility Report 2026|lang|dir|presentation|alt|contrast|plain-text|Client matrix|Release Gate" skills/202-sg-emailing/references/accessible-email-technical-playbook.md
```
