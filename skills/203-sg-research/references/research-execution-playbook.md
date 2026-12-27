---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-27"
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
  - skills/references/controversial-and-underground-topics-doctrine.md
depends_on: []
supersedes: []
evidence:
  - "Wave-5 independent audit restored mandatory persistence and encoding integrity."
  - "Operator decision 2026-12-03: Firecrawl Alexandria structured sources are part of every research run, not an occasional shortcut."
  - "Operator decision 2026-12-16: prioritize free tools first (`shipglows-alexandria papers`/`paper`/`gov`/`find`, `shipglows-search`, free `shipglows-fetch` HTTP); use paid Alexandria `run` or paid fetch tiers only as fallback, and reserve quota-limited MCPs like `consensus` for explicit operator requests or deliberate arbitration."
next_step: none
---

# Research Execution Playbook

Run this playbook only for bounded, owner-scoped research.

## Phase 1 — Source Intake

- Clarify topic, scope, geography, audience, and claim horizon.
- For technical or product decisions, require official or primary sources.
- Separate current/dated sources from historical ones.

## Phase 1b — Free-first structured & literature sources (Alexandria / search)

Run this before paid queries or heavy page scraping. Commands run under
`doppler run --project dotfiles --config dev --` (see `skills/references/web-research-fallback.md`).

- Start with **free** structured indexes first:
  - Scientific, biomedical or arXiv questions: `shipglows-alexandria papers "<question>"`
    then `paper <id> --query "<claim>"` for full-text passages (free).
  - US law and regulation: `shipglows-alexandria gov "<question>"` with
    `--jurisdiction`, `--court` or `--cites` (free).
  - Free discovery: read `alexandria_tools` from `shipglows-search` (which tries local SearXNG first) and run `shipglows-alexandria find --query "<sub-question>"` or `--url <url>`.
  - Read open-access pages, papers, feeds, and EU law/registries first with free `shipglows-fetch` (`HTTP → local browser → Crawl4AI` before any paid tier).
- Use paid `shipglows-alexandria run <p> <capability> --options '{...}'` (capped by
  `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS`; pass `--max-credits` only for a tool whose
  value justifies its listed price, and say so in the report) or `--provider alexandria`
  only as a fallback when free HTML/indexes do not cleanly cover the needed structured record (e.g., anti-bot/login-walled sites or deep typed filings/registries).
- Quota-limited MCPs (such as `consensus`): never invoke automatically; use only on explicit operator request or for a deliberate, bounded scientific arbitration when free literature sources leave an unresolved gap.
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
- Classify controversial, manipulative, high-risk, or obsolete findings using the three-way split from `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`: (1) adoptable practice, (2) reframe as editorial gold (decoding, debunking, post-mortem, trap-spotting, healthy alternative), or (3) hard discard only for spam stubs, corrupted files, secrets/PII, actionable harm, or baseless rumors.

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
- For public figures with convictions or ongoing proceedings, record exact dated primary facts, procedural stage, and explicit presumption of innocence when non-final — never censor a public case solely for being controversial or active (`controversial-and-underground-topics-doctrine.md`).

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
