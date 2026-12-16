---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-10-20"
updated: "2026-12-16"
status: active
source_skill: 900-shipglows-core
scope: web-research-fallback
owner: Diane
confidence: high
risk_level: low
security_impact: none
docs_impact: yes
linked_systems:
  - tools/shipglows_search.py
  - tools/shipglows_fetch.py
  - tools/shipglows_alexandria.py
  - tools/shipglows_youtube.py
  - tools/shipglows_feed.py
  - tools/shipglows_browse.py
  - tools/shipglows_scraping.py
  - cli/shipglows-search.sh
  - local/scraping/README.md
  - cli/windows/ShipGlows.AgentInstructions.psm1
  - AGENT.md
depends_on: []
supersedes: []
evidence:
  - "Operator decision 2026-10-20: a provider out of credits must never stop research; fall through Firecrawl, Parallel, then native search."
  - "Operator decision 2026-12-13: the direct `shipglows-parallel` command is removed, Task and Monitor included, because an agent stopped on its HTTP 402 instead of using the cascade."
  - "Operator decision 2026-12-16: prioritize free tools first for web search, scientific literature, and page reading; use paid tiers only as fallback when free tools fail, and reserve tightly-quota-limited MCPs (such as Consensus) for explicit operator request or deliberate, bounded arbitration when free sources do not suffice."
next_review: "2027-01-20"
next_step: "Add further providers to shipglows-search only with an operator decision."
---

# Web Research Fallback

Load before any external web search or page read made by a skill or agent.

## Free-First Priority & Quota-Limited Tools

- Always start with free tools: `shipglows-search` (local SearXNG), `shipglows-alexandria papers` / `paper` / `gov` / `find`, `shipglows-fetch` (free HTTP, local `agent-browser` Chrome, local `Crawl4AI`), and native web search/fetch.
- Scientific literature & fact-checking: start with `shipglows-alexandria papers "<question>"` / `paper <id> --query "..."` (free biomedical + arXiv index with full-text passages), `shipglows-search`, and free `shipglows-fetch` on PubMed/PMC/Europe PMC/arXiv/DOI/open-access pages.
- Quota-limited MCPs (explicitly including `consensus`): never invoke by default or as an automatic reflex. Use `consensus` only on explicit operator request or for a deliberate, bounded scientific arbitration when free sources do not suffice. If its quota is exhausted, fall back silently to free sources; never block or ask for a top-up unless the operator specifically requested Consensus.

## Cascade

1. `doppler run --project dotfiles --config dev -- shipglows-search "<query>"`
   tries the free local SearXNG (`local/scraping/`), then DeepSeek
   ($0.75 per 1,000 requests), then Firecrawl, then Parallel, and reports each attempt in `attempts`.
   With `FIRECRAWL_API_KEY`, the result also lists `alexandria_tools`: Firecrawl
   Alexandria data providers matching the query (free catalogue match). Treat them
   as structured primary sources to query before scraping pages (see below).
2. Exit 3 means every CLI provider failed or was skipped: use a discovered
   Firecrawl or Parallel connector that was not already tried.
3. Then use the agent's native web search and fetch tools.

Switch without asking the operator. Exhausted credits (HTTP 402), rate limits,
missing keys, network errors and unsupported filters are reasons to move on,
never a final answer. Report the provider that served the results only when it
matters to the answer.

A stopped local stack, an empty SearXNG answer, `--after-date` or `--location`
move to DeepSeek after one attempt; `SHIPGLOWS_SEARXNG_URL` (default
`http://127.0.0.1:8888`, `off` disables) points at the instance. An unreachable
local stack is restarted in the background (Docker Desktop included) so the
next request finds it; `SHIPGLOWS_SCRAPING_AUTOSTART=off` disables that.

All providers share one transport (`tools/shipglows_http.py`): network errors
and HTTP 502/503/504 get up to 3 attempts with backoff; in `auto` mode
Firecrawl's 402/429 move straight to Parallel. `--timeout` (or
`SHIPGLOWS_SEARCH_TIMEOUT`, default 30 s) sets the per-attempt timeout for every
provider. Failure reasons name the error type, its cause and the attempt count.

## Limits

- Never print, pass or persist provider keys; keys come only from the Doppler
  `dotfiles/dev` scope.
- To read a page, RSS/Atom feed, or YouTube video, use `shipglows-fetch <url>`: free tiers first — plain HTTP (including native RSS/Atom Markdown conversion and zero-cookie YouTube `yt-dlp` subtitles + optional Groq/OpenAI Whisper audio transcription via `doppler run --project dotfiles --config dev` with `--transcribe auto|force|off` and `--lang`), then local `agent-browser` Chrome, then local `Crawl4AI` for JavaScript pages — then paid fallbacks when free tiers fail: a Firecrawl Alexandria record for the 27 URL shapes routed in `shipglows-alexandria routes` (package registries, Docker Hub, Hugging Face, Stack Exchange, Reddit, X and LinkedIn posts, arXiv, PubMed/PMC, Europe PMC, Nature, DOI, ClinicalTrials.gov, EUR-Lex, Cornell LII, French company registries, CVE/NVD, YC, App Store, Amazon — compact JSON, usually 1–5 credits capped by `SHIPGLOWS_ALEXANDRIA_MAX_CREDITS`; pass `--provider alexandria` when you explicitly need that compact record directly; other pages get `alexandria_tools`, the site's tools that accept the URL), then DeepSeek, Firecrawl, then Parallel Extract; exit 3 means use the native fetch for that URL. When paid credits are off-limits, add `--no-paid` (or set `SHIPGLOWS_FETCH_PAID=off`): Alexandria, DeepSeek, Firecrawl, Parallel, and Kernel cloud browser are skipped and a blocked page exits 3 instead of spending credits.
- Structured sources (Firecrawl Alexandria, ≈ 640 providers): start with the free indexes — `shipglows-alexandria papers "<question>"` / `paper <id> --query "..."` (biomedical and arXiv literature, full-text passages) and `shipglows-alexandria gov "<question>"` (US federal and state law) — and free discovery (`shipglows-alexandria find --query "..."` / `--url` / `--provider ... --detail`). Run paid `shipglows-alexandria run <provider> <capability> --options '{...}'` (within the credit cap; `--max-credits` for a pricier tool, justified) only when free sources or HTTP cannot serve the structured data cleanly. Research runs follow `skills/203-sg-research/references/research-execution-playbook.md`, Phase 1b. Details: `local/scraping/README.md`.
- `shipglows-browse <agent-browser command>` drives a real browser (snapshot, click, fill,
  screenshot, a11y) with safe defaults (or Kernel cloud via `-p kernel` / `SHIPGLOWS_BROWSE_PROVIDER=kernel|auto` with `KERNEL_API_KEY` in Doppler `dotfiles/dev`); it does not replace `s extension-lab` for extensions.
- No single-provider command exists: `shipglows-parallel` was retired on
  2026-12-13. Parallel is reached only as the last link of `shipglows-search`
  and `shipglows-fetch`.
- `shipglows-scraping status` shows whether the free local stack runs;
  `shipglows-scraping up` starts it (`local/scraping/README.md`).
- Relevance order from any provider is not a Google SERP position.
