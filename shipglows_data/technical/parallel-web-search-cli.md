---
artifact: technical_module_context
metadata_schema_version: "1.0"
artifact_version: "2.0.0"
project: ShipGlows
created: "2026-10-01"
updated: "2026-12-13"
status: active
source_skill: 900-shipglows-core
scope: parallel-web-search-cli
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/shipglows_parallel.py
  - tools/shipglows_http.py
  - tools/shipglows_search.py
  - tools/test_shipglows_search.py
  - tools/shipglows_fetch.py
  - cli/windows/install-devserver.ps1
  - cli/install.sh
  - tools/test_shipglows_parallel.py
depends_on: []
supersedes: []
evidence:
  - "Parallel Search API endpoint, request, response, and modes reviewed in official docs on 2026-10-01."
  - "Parallel Extract, Search filters, Task runs, and Monitor lifecycle checked against current official API documentation on 2026-10-04."
  - "Retry, Retry-After, timeout override and network-reason reporting covered by fake-transport unit tests on 2026-10-20."
  - "Operator decision 2026-12-13: the `shipglows-parallel` command, its Task research and Monitor subcommands are removed; `monitor list` returned no monitor on the account before removal."
  - "Official EU Data Residency docs reviewed on 2026-12-09 (https://docs.parallel.ai/resources/eu-data-residency); EU endpoint routing and fail-closed checks covered by fake-transport unit tests on 2026-12-09."
next_review: "2027-03-09"
next_step: none
---

# Parallel Provider Library

## Purpose and boundary

`tools/shipglows_parallel.py` is a library, not a command. It sends Parallel Search and Extract requests for the two provider cascades:

- `shipglows-search` calls `request_search` as its last provider (SearXNG, DeepSeek, Firecrawl, then Parallel).
- `shipglows-fetch` calls `request_extract` as its last provider.

The `shipglows-parallel` command was retired on 2026-12-13, together with its `research` (Task) and `monitor` subcommands. It called one provider with no fallback: an agent that ran it stopped on Parallel's HTTP 402 instead of moving to the next provider. Do not add a direct single-provider command back; `tools/test_shipglows_parallel.py` fails if the module regains an entry point or the installers register a launcher. `cli/install.sh` and `cli/windows/install-devserver.ps1` delete a leftover `shipglows-parallel` launcher.

Parallel relevance order is not a Google ranking: `shipglows-serp` returns Google SERP snapshots and `shipglows-gsc` reads Search Console performance.

## Use

Run the cascades, never this module:

```bash
doppler run --project dotfiles --config dev -- shipglows-search "coaching bien-être France"
doppler run --project dotfiles --config dev -- shipglows-fetch https://example.fr/guide
```

`PARALLEL_API_KEY` comes from the process environment. The library never prompts for, saves, or prints the key, and makes no request when the variable is absent (the cascade then reports Parallel as skipped). See `skills/references/web-research-fallback.md` for the cascade and its exit codes.

## Request contract

- `request_search(args)` takes a namespace with `terms`, `query`, `objective`, `mode`, `domain`, `include_domain`, `exclude_domain`, `after_date`, `location`, `max_results` and optional `eu` and `timeout`. It accepts one to five queries of at most 200 characters, an objective of at most 5000 characters, at most ten included or excluded domains, a `YYYY-MM-DD` date and a two-letter country code. `shipglows-search` always passes `mode="fast"`.
- `request_extract(args)` takes `url`, `objective`, `full_content` and optional `eu` and `timeout`. It accepts 1 to 20 distinct public HTTP(S) URLs without embedded credentials; private and loopback addresses are rejected. `errors` in the output lists URLs that failed while others succeeded.
- Search uses `POST https://api.parallel.ai/v1/search` and Extract uses `/v1/extract`, both over HTTPS with `x-api-key` authentication.
- Requests go through the shared transport `tools/shipglows_http.py` (`send_json`): up to 3 attempts with exponential backoff and jitter on network failures and HTTP 429/502/503/504. A `Retry-After` header sets the wait; above 60 s the request stops instead of waiting. Other 4xx errors, including 402, are never retried and raise `ParallelError`, which the cascade records as a failed attempt.
- Redirects are rejected so the authenticated request is not forwarded to another host.
- Each response body is capped at 4 MiB. The per-attempt timeout comes from the `timeout` argument, else `SHIPGLOWS_PARALLEL_TIMEOUT`, else 30 seconds for Search and 60 for Extract; values must be above 0 and at most 600. Errors are bounded and redact the API key.
- Queries and URLs go to Parallel. Do not submit sensitive or personal queries, or private and authenticated URLs.

## EU Data Residency (`SHIPGLOWS_PARALLEL_REGION=eu`)

`SHIPGLOWS_PARALLEL_REGION=eu` (default `us`) routes requests to `https://eu.parallel.ai/v1/search` and `https://eu.parallel.ai/v1/extract` with Zero Data Retention in the EU:

- **Enterprise prerequisite**: `eu.parallel.ai` requires a Parallel Enterprise agreement and DPA; it is not available on self-serve plans.
- **Search constraints enforced fail-closed**: EU Search only supports mode `basic` and at most 20 results. Because `shipglows-search` passes `mode="fast"`, its Parallel attempt fails under the EU region and is reported in `attempts`; Extract through `shipglows-fetch` works.
- **Host allowlist**: only the two hardcoded endpoints (`api.parallel.ai` and `eu.parallel.ai`) can be selected, which prevents `x-api-key` exfiltration through an arbitrary URL override.

## Cost

Parallel lists Search `fast` at **$1 per 1,000 requests**. Pricing and quotas can change; verify [current pricing](https://docs.parallel.ai/getting-started/pricing). The library creates no Task run and no Monitor, so it causes no recurring charge.

## Validation

```bash
python -m unittest tools.test_shipglows_parallel tools.test_shipglows_search tools.test_shipglows_fetch
bash -n cli/install.sh
python tools/shipglows_metadata_lint.py shipglows_data/technical/parallel-web-search-cli.md
```

The tests use a fake HTTP transport and make no provider request.

## Official references

- [Parallel Search API reference](https://docs.parallel.ai/api-reference/search/search)
- [Parallel Search modes](https://docs.parallel.ai/search/modes)
- [Parallel Extract quickstart](https://docs.parallel.ai/extract/extract-quickstart)
- [Parallel pricing](https://docs.parallel.ai/getting-started/pricing)
- [Parallel EU data residency](https://docs.parallel.ai/resources/eu-data-residency)

## Maintenance rule

Update this guide when the endpoint, authentication, response contract, pricing, key handling, or validation changes. Keep Parallel search relevance separate from Google SERP snapshots and Search Console metrics.
