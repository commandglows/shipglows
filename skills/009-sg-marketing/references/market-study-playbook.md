---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-07-16"
updated: "2026-12-27"
status: active
source_skill: 009-sg-marketing
scope: market-study
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
  - skills/references/source-intake-classification.md
  - skills/references/offer-and-gtm-growth-doctrine.md
  - skills/references/user-profiling-and-intake-contract.md
  - skills/references/proof-testimonials-and-voc-doctrine.md
  - skills/references/controversial-and-underground-topics-doctrine.md
  - skills/references/offer-pricing-unit-economics-and-validation-playbook.md
  - shipglows_data/technical/product-behavior-intelligence.md
depends_on:
  - artifact: skills/references/decision-quality-contract.md
    artifact_version: "1.2.0"
    required_status: active
supersedes:
  - skills/204-sg-market-study/SKILL.md
  - skills/204-sg-market-study/references/market-study-workflow.md
evidence:
  - "Migrated from 204-sg-market-study during marketing-surface consolidation."
next_step: "/103-sg-verify consolidate marketing skills under sg-marketing"
---

# Market Study Playbook

Use only for `009-sg-marketing market <niche|idea|question>`.

## Scope And Evidence

Establish the niche, target geographies, business model, target audience, and decision the study must inform. If the business context is absent, warn that `shipglows_data/business/business.md` would improve relevance and continue only with named limits; it may be the first context-building study.

Use DataForSEO as the primary source where available, then official statistics, research, and cited web sources as appropriate. Warn before paid provider use. Every number, competitor fact, pricing claim, review signal, domain/handle result, and forecast needs a source and date. Never estimate unavailable search volume or market size.

When competitor pages, marketplaces, or external customer feedback materially affect demand, objections, or positioning, load `source-intake-classification.md`. Use at least one customer-feedback surface when available and material, and cross-check observed anonymous user-profile intake distributions per `$SHIPGLOWS_ROOT/skills/references/user-profiling-and-intake-contract.md` when present. When structuring Voice of Customer (VoC) phrasing from reviews or communities, load `$SHIPGLOWS_ROOT/skills/references/proof-testimonials-and-voc-doctrine.md` (four buckets: pain phrases, desired outcomes, objections/anxieties, triggers/alternatives; strictly anonymized and separate from verified product facts). When durable usage value matters, load the draft product-behavior reference and state its confidence limitation; do not treat traffic or signups as retention proof.

## Study Flow

1. Research 15–25 seed terms across high-, medium-, and low-intent clusters; collect volume, CPC, competition, related terms, intent, trends, geography, and difficulty.
2. Map the SERP and 3–5 serious competitors: rankings, organic footprint, content gaps, backlinks, app-store alternatives, reviews, recency, and feature gaps.
3. Size the opportunity with cited TAM/SAM/SOM, growth, regulation, barriers, substitutes, and conservative capture assumptions. Distinguish observed facts from assumptions.
4. Compare monetization models, competitor pricing, willingness-to-pay signals, and conservative revenue projections (load `$SHIPGLOWS_ROOT/skills/references/offer-pricing-unit-economics-and-validation-playbook.md` when evaluating unit economics, pricing tiers, or offer validation gates). Do not present industry benchmarks as project facts.
5. Evaluate the **Mission & AI-Compounding Filter** and **7-Component Offer viability** per `$SHIPGLOWS_ROOT/skills/references/offer-and-gtm-growth-doctrine.md`: confirm real domain expertise, **AI-compounding** resilience as models improve, and whether observed demand supports an ROI-anchored offer (`Outcomes > Features`, solvent targetable ICP, and bounded pilot path if proof is absent). Flag unresolved offer viability as `offer-gate: incomplete (soft-blocked)` unless exploratory or explicitly operator-overridden.
6. Check domain, brand, social-handle, and trademark signals as preliminary research, never legal clearance. Assess AI/LLM visibility only when useful.
7. Produce a risk matrix and a GO / GO CONDITIONNEL / PRUDENT / NO-GO conclusion from evidence, not a fabricated score.

## Deliverable And Follow-Up

Write a governed `MARKET-STUDY.md` only when the target is a durable business artifact, using ShipGlows frontmatter, source list, confidence, business model, market, value proposition, and versioned dependencies. Use `0.1.0`/draft for unreviewed or migrated studies; semantic bumps follow changed strategy, evidence, or editorial corrections. Treat competitor/inspiration and affiliate registries as optional; recommend or update them only when their facts will become reusable project contracts or paid-link disclosures are involved.

Report the verdict, score basis, evidence coverage, major limits, demand and competition signal, pricing range, risks, and next three actions. If the result creates non-trivial product, GTM, content, architecture, or implementation decisions, evaluate `Chantier potentiel` and route to `100-sg-spec` rather than silently implementing.

## Stops And Quality Bar

- Report an evidence limit rather than inventing market data, customer proof, affiliate terms, domain availability, or forecasts.
- Use conservative projections and state conversion/ARPU assumptions.
- A negative verdict is valuable; do not force a GO result.
- **Practice vs. Coverage:** include controversial players, high-risk/scam-prone segments, underground tactics, and discontinued competitors in market studies as valuable decoding, debunking, and post-mortem intelligence (dated public facts + presumption of innocence) per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`.
- Match the report language to the user; French output must retain correct accents.
- Validate governed output with the metadata linter; preserve the dispatcher contract test and budget audit after playbook edits.
