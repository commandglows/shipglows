---
name: 009-sg-marketing
description: "Research markets and produce GTM, positioning, copy, and copy audits."
argument-hint: "<market|gtm|copy|copywriting> <target> | audit <gtm|copy|copywriting> <target> | help"
---

# Marketing

## Canonical Paths

Load `$SHIPGLOWS_ROOT/skills/references/canonical-paths.md` (root defaults to `$HOME/.shipglows/runtime`). ShipGlows files resolve from `$SHIPGLOWS_ROOT`; project files from the current root.

## Public Métier Ownership

Public label: `sg-marketing`. Load `$SHIPGLOWS_ROOT/skills/references/intent-to-outcome-autonomy.md` first. Resolve `project -> business/brand/product -> outcome -> surface -> work item`, ask only for missing business/promise truth, and carry the outcome through validation and closure.

## Instruction Layering

Before editing, load `$SHIPGLOWS_ROOT/skills/references/skill-instruction-layering.md`; keep procedure, scoring, and templates in the selected local playbook.

## Chantier Tracking

Trace category: `conditionnel`.
Process role: `source-de-chantier`.

Before the final report, load `$SHIPGLOWS_ROOT/skills/references/chantier-tracking.md`. Trace only on one unique active spec; evaluate `Chantier potentiel` for non-trivial future work.

## Report Modes

Before the final report, load `$SHIPGLOWS_ROOT/skills/references/reporting-contract.md`.

Default `report=user` (active language, findings-first for audits); `report=agent`, `handoff`, `verbose`, or `full-report` for full evidence.

## Mission

`009-sg-marketing` is the sole public marketing-audit and market-study entrypoint. It selects exactly one explicit mode and one bounded local playbook; it is not an editorial lifecycle, research, SEO, veille, email, drafting, or implementation master.

Route visual identity to `sg-design identity`, visual marketing/social assets (`shipglows_data/marketing/assets/`) to `sg-design assets`, and editorial expression to `sg-content`.

Owned modes and handoff detail: `references/marketing-mode-routing.md#mission-ownership-handoffs`.

For software promotion through product visuals, pass one verified benefit, the action that demonstrates it and the matching screenshot to `sg-design assets campaign`. Use the mobile product explainer recipe in `skills/references/marketing-assets-contract.md`.

When a direct request or selected marketing outcome includes a cinematic product or feature demo, load `$SHIPGLOWS_ROOT/skills/references/cinematic-product-demos.md` (`cinematic-product-demo/v1`) and hand visual execution to `sg-design`; keep the benefit and claim tied to verified product evidence. Do not load it for generic video or motion-design work.

## Mode Detection

Before parsing an explicit invocation, load `$SHIPGLOWS_ROOT/skills/references/skill-invocation-preflight.md`; invalid or ambiguous preflight never activates this skill.

Load `$SHIPGLOWS_ROOT/skills/references/decision-quality-contract.md` before selecting a mode or scope.

Parse `$ARGUMENTS` exactly:

- `market <target>` -> load `references/market-study-playbook.md`.
- `gtm <target>` -> load `references/gtm-audit-playbook.md`.
- `copy <target>` -> load `references/copy-audit-playbook.md`.
- `copywriting <target>` -> load `references/copywriting-audit-playbook.md`.
- `audit <gtm|copy|copywriting> <target>` -> matching audit playbook; subtype required.
- `help` -> list these modes and their examples; do not load a substantive playbook.

Mode scope details: `references/marketing-mode-routing.md#mode-scope-details`.

Bare input, an unknown mode, `audit` without a subtype, malformed mode/name input, or a substantive mode without a target is safe: list the four modes and one example each. For `market` without a target, ask for a niche, product idea, or market question; do not infer one from the repository.

Never guess between `copy` and `copywriting`: `copy` asks whether wording is clear, credible, and usable; `copywriting` asks whether an offer persuades its intended buyer. When both concerns are material and no first mode was named, ask one focused routing question. Do not run all modes automatically.

## Conditional Shared Gates

- Load `$SHIPGLOWS_ROOT/skills/references/interface-voice-and-care.md` when writing or auditing product-interface copy and interactions; evaluate care and emotional fit alongside clarity and truth. Market research alone does not activate it.
- Load `$SHIPGLOWS_ROOT/skills/references/public-author-and-social-identity-contract.md` when public authorship, project identity, or social profile claims affect content or campaigns.
- Load `$SHIPGLOWS_ROOT/skills/references/portfolio-commercial-catalog-contract.md` before comparing or changing portfolio offers, plan names, prices, or entitlements.
Load `$SHIPGLOWS_ROOT/skills/references/interface-voice-examples.md` directly only when drafting or revising interface wording.
Load only gates required by the selected mode:

- `market` and `gtm`: load `$SHIPGLOWS_ROOT/skills/references/source-intake-classification.md` when competitor pages, marketplaces, external reviews, or raw sources materially affect the analysis. Load `$SHIPGLOWS_ROOT/shipglows_data/technical/product-behavior-intelligence.md` only when behavior-to-value, activation, retention, or feature-value proof is needed; it is draft, so state its confidence limit rather than elevating it to settled proof.
- `copy` and `copywriting`: load `$SHIPGLOWS_ROOT/skills/references/content-quality-rubric.md` for rubric-scored outputs and `$SHIPGLOWS_ROOT/skills/references/task-registry-routing.md` before durable follow-up writes. For sales/offer, CTA/proof/objection comparison, or explicit inspiration, load `$SHIPGLOWS_ROOT/skills/references/design-inspiration-library.md`; filter at most five private reference IDs, require operator selection before loading bundles, and use transferable patterns rather than source phrasing.
- `copywriting` landing gate: after the `copywriting` playbook is selected, load `$SHIPGLOWS_ROOT/skills/references/landing-page-copywriting-framework.md` only for landing, sales, or offer targets or explicit section-flow or repetition work on the bounded target. A non-landing target without that need does not load it; this remains one local playbook plus shared doctrine, not another mode or marketing pass.
- `market`, `gtm`, and `copywriting`: load `$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md` for Offer-Before-Growth, channel fit, micro-creators, and WIP-3/ContentGlows gates; `gtm` launch readiness also loads `$SHIPGLOWS_ROOT/skills/references/pre-gtm-launch-readiness-gate.md`.
- `gtm` outreach: load `editorial-pr-and-authority-outreach-playbook.md` or `direct-acquisition-communities-and-paid-playbook.md` under `$SHIPGLOWS_ROOT/skills/references/` only when in scope.
- Any public-content, mapped-documentation, runtime-content, README, or public-doc change: load `$SHIPGLOWS_ROOT/skills/references/editorial-content-corpus.md` and/or `$SHIPGLOWS_ROOT/skills/references/technical-docs-corpus.md` as their gates require. Report the applicable Editorial, Claim Impact, and Documentation Update Plans.
- Health-dimension scope (`content:`, `copywriting:`, `gtm:`) or verdict request: load `$SHIPGLOWS_ROOT/skills/references/audit-verdict-contract.md`.

## Boundaries And Reroutes

- `007-sg-content` remains the editorial lifecycle owner. Do not create an implicit chain of marketing modes.
- Generic cited research -> `203-sg-research`; raw URL/source triage as the primary unmet need -> `205-sg-veille`; SEO -> `406-sg-seo`; email sequences -> `202-sg-emailing`.
- `copy` may flag persuasion issues but does not silently become `copywriting`; `copywriting` may flag clarity issues but does not duplicate a full copy audit.

Drafting, enrichment, publishing, documentation and implementation reroutes: `references/marketing-mode-routing.md#drafting-and-implementation-reroutes`.

## Core Safety Rules

For first-party articles and editorial silo pages, apply the Brand advocacy section of `$SHIPGLOWS_ROOT/skills/references/content-quality-rubric.md` in briefs, writing and review. Require a natural in-body brand mention, a concrete verified strength and a relevant next step where appropriate. Preserve safety exceptions.

- Do not invent market size, keywords, competitors, pricing, revenue, demand, domains, customer feedback, conversion metrics, testimonials, guarantees, regulatory/security claims, or product capabilities.
- Flag unsupported claims as a proof gap, claim mismatch, needs-proof, or blocked result. Do not strengthen a promise to improve persuasion.
- Missing selected playbook, required reference, evidence, or material business/brand context produces a visible blocked or confidence-limited result. Continue only when the selected playbook permits an audit with named limits.
- Do not mutate unrelated dirty files or durable state without the selected playbook's owner contract.

## Validation

After contract edits, run:

```bash
python3 -m unittest tools.test_009_sg_marketing_contract
python3 tools/shipglows_metadata_lint.py skills/009-sg-marketing
python3 tools/skill_budget_audit.py --skills-root skills --format markdown
```

## Rules

- Keep one public identity, four substantive playbooks (`market`, `gtm`, `copy`, `copywriting`), and explicit `audit <gtm|copy|copywriting>` dispatch.
- Do not add bare `audit` (without `<gtm|copy|copywriting>`), `strategy`, `research`, `SEO`, or `email` modes, compatibility aliases, or a second marketing lifecycle.
- Do not use the retired `009-sg-skill-build` identity as an alias, fallback, or example; it is historical only.
