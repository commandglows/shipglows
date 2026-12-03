---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-03"
status: active
source_skill: 203-sg-research
scope: research-execution-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: none
docs_impact: yes
linked_systems:
  - skills/203-sg-research/SKILL.md
  - tools/shipglows_alexandria.py
  - tools/shipglows_search.py
  - tools/shipglows_fetch.py
  - skills/references/web-research-fallback.md
depends_on: []
supersedes: []
evidence:
  - "Wave-5 independent audit restored mandatory persistence and encoding integrity."
  - "Operator decision 2026-12-03: Firecrawl Alexandria structured sources are part of every research run, not an occasional shortcut."
next_step: none
---

# Research Execution Playbook

Run this playbook only for bounded, owner-scoped research.

## Phase 1 — Source Intake

- Clarify topic, scope, geography, audience, and claim horizon.
- For technical or product decisions, require official or primary sources.
- Separate current/dated sources from historical ones.

## Phase 1b — Structured primary sources (Alexandria)

Run this for every research run, before scraping pages. Commands run under
`doppler run --project dotfiles --config dev --` (see `skills/references/web-research-fallback.md`).

- Read `alexandria_tools` from every `shipglows-search` result: they are catalogued
  data providers matching the question (filings, company registries, law,
  literature, clinical trials, vulnerabilities, prices, jobs...). For a niche or
  data-heavy question, also run `shipglows-alexandria find --query "<sub-question>"`
  for each sub-question; discovery is free.
- Prefer a provider record over a scraped page when both cover the claim: it is a
  primary, typed, dated source with its own `source_url`. Inspect inputs with
  `shipglows-alexandria find --provider <p> --detail`, then
  `shipglows-alexandria run <p> <capability> --options '{...}'` (capped by
  `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS`; pass `--max-credits` only for a tool whose
  value justifies its listed price, and say so in the report).
- Scientific, biomedical or arXiv questions: `shipglows-alexandria papers "<question>"`
  then `paper <id> --query "<claim>"` for full-text passages (free).
- US law and regulation: `shipglows-alexandria gov "<question>"` with
  `--jurisdiction`, `--court` or `--cites` (free). EU law and French company
  registries are covered by EUR-Lex, INPI and Annuaire des Entreprises routes.
- `shipglows-fetch` already reads routed URLs (papers, trials, EUR-Lex, registries,
  Reddit, X...) as records; for other pages its `alexandria_tools` list names the
  site's structured tools worth running instead of re-reading the page.
- Ledger: mark each Alexandria-sourced fact with provider/capability and the
  record's `source_url`; a record is primary evidence only for what its provider
  publishes. If no catalogue tool fits, note "no structured source" in the ledger.

## Phase 2 — Capture and classify

- Keep a short source ledger with:
  - source type (primary/secondary/official),
  - date,
  - relevance score,
  - claim coverage.
- For each source, keep one sentence of what it supports.
- Mark contradictory sources explicitly and preserve both lines of evidence.

## Phase 3 — Synthesis

- Compare approaches by the same objective function.
- Call out trade-offs and constraints before recommendation.
- Keep implementation claims separate from market/strategy claims.
- If no source supports a conclusion, return an uncertainty-based recommendation.

## Phase 4 — Output safety

- Route all factual claims to explicit evidence bullets.
- Add confidence and limits (`high|medium|low`).
- Never overclaim freshness or adoption.
- If a claim is for public content, add explicit editorial handoff.

## Phase 5 — Persist

- Every valid research run must save its report. Use:
  - `shipglows_data/workflow/research/<topic-slug>.md` for project-scoped research;
  - `$SHIPGLOWS_ROOT/shipglows_data/workflow/research/<topic-slug>.md` for ShipGlows-wide or portfolio research.
- Save only with:
  - clear slug,
  - source count,
  - evidence list,
  - explicit recommendation.
- Never write random scratch files for the final output.
- If persistence fails, report `blocked` with a recoverable synthesis; never claim completion.
