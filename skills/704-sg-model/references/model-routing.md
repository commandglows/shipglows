# ShipGlows Model Routing

Sole detailed ShipGlows model catalogue. Snapshot reviewed 2026-12-30 against T3 Code and the [OpenAI guide](https://developers.openai.com/api/docs/guides/latest-model), [Claude Code aliases](https://code.claude.com/docs/en/model-config) and [Antigravity models](https://antigravity.google/docs/models/).

Before applying this matrix, load `$SHIPGLOWS_ROOT/skills/references/decision-quality-contract.md`. Preserve correctness, security, performance, maintainability, excellence and proof quality. Compare speed and cost only among equivalent options. Operator and host constraints take precedence.

## Freshness sources

- For current versions, migrations, defaults, pricing or availability, recheck official documentation and the live catalogue. Never infer access, prices, limits or settings from a name.
- Filter by enabled instance, permitted delegation, model and supported effort. Check omitted entries for named requests. In T3 inspect `orchestrator_capabilities` under the host's discovery rules. A listing proves neither quota nor successful dispatch.
- Respect an explicit choice. Report an unavailable requested model without silently substituting another. These examples do not grant permission to delegate, change provider, spend money or enable an integration.

## Shared mission policy

Use the adjacent [mission-models.json](mission-models.json) for exact tier assignments.
ShipGlows App loads the same file at runner startup. Match only available IDs,
respect explicit runtime tiers and manual choices. These are routing categories,
not measured quality rankings. Unknown IDs need independent capability evidence.

Choose the primary once per conversation or autonomous mission. Keep it through
follow-ups, retries and phase boundaries, even when another tier looks cheaper.
Only an explicit operator change can replace it. If unavailable, pause. A new
risk beyond its capabilities requires escalation to the operator, never silent
downgrading or an unapproved provider change. Preserve the reusable prefix.

For managed conversations Auto suggests a strategy. Solo uses the principal,
Compare asks for two independent assessments, Debate permits one extra rebuttal,
Collaborate assigns complementary contributions. Only explicit peer requests
may spend the peer allowance. Give each a short, isolated brief. The principal
checks the work and integrates the result. Report gaps, cache use and total
cost when available. Do not equate an unchanged model with a cache hit.

## Model IDs observed in T3 Code

| Route | Selection examples | Interpretation |
| --- | --- | --- |
| Codex | `gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6-luna` | Separate selectable IDs. Use only supported `reasoningEffort` values. |
| Antigravity · Google | `gemini-4-neon`, `gemini-4-carbon`, `gemini-helium`, `gemini-4-hydrogen` | Use each model's exposed `thought_level` values. |
| Antigravity · Anthropic | `claude-opus-5-5`, `claude-sonnet-5-5` | Claude via Antigravity has its own version and effort options. |
| Claude direct | `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5`, `claude-fable-5-2` | Listed on a disabled instance at review time. |
| GitHub Copilot | `auto` | Underlying family unknown until confirmed. |
| Grok Build | Disabled at review time | No assumed paid fallback. |

## Codex/OpenAI map

- **Frontier** (legacy ShipGlows tier “Sol”): Astra for ambiguous, cross-project or costly decisions. GPT-6.2 Sol is a separate comparison candidate. Honor literal model requests exactly.
- **Terra**: balanced work and bounded tradeoffs. **Luna**: lightweight, low-risk work when quality holds.
- **`codex`**: implementation profile for long coding and terminal work. Resolve against current Codex guidance and available models. **Spark** requires an explicit request and an exposed model.
- Fallbacks below are candidates only. Omit any that fail quality, risk, availability or authorization requirements. Compare actual latency and cost before claiming a saving.

## Codex/OpenAI routing matrix

| Situation | Primary | Reasoning | Fast fallback | Cheap fallback |
| --- | --- | --- | --- | --- |
| Ambiguous spec, architecture, high error cost | Frontier | `high` | Terra only for safe slices | Luna only for safe slices |
| Transverse audit, task prioritization, prompt/docs migration, business-risk synthesis | Frontier | `medium` or `high` | Terra | Luna only for safe slices |
| Bounded premium architecture or tradeoff | Terra | `medium` or `high` | Luna | Luna |
| Long implementation, multi-file implementation, refactor, hard bug | `codex` implementation profile | `medium` or `high` | Terra | Luna only for bounded low-risk slices |
| Small feature, local fix, triage with low error cost | Luna | `low` or `medium` | Spark only if requested and available | none assumed |
| Targeted UI iteration with bounded risk | Luna | `low` or `medium` | Spark only if requested and available | none assumed |
| Long terminal-heavy agentic loop | `codex` implementation profile | `medium` | Frontier | Luna only for bounded low-risk slices |

## Claude Code map

Resolve aliases on the selected Claude Code provider. For other hosts use their exact IDs. `fable` is a candidate for hard, long-running work when requested and available. Use `sonnet[1m]` only when it actually extends context (no gain on Sonnet 5+).

## Claude Code routing matrix

| Situation | Primary | Behavior | Fast fallback | Cheap fallback |
| --- | --- | --- | --- | --- |
| Plan-heavy architecture or ambiguous spec | `opusplan` | Opus plans, Sonnet executes | `sonnet` for bounded steps | `haiku` for triage only |
| High-risk reasoning, review, security, product arbitration | `opus` | preserve reasoning quality | none assumed | none assumed |
| Daily scoped coding or debugging | `sonnet` | balanced execution | `haiku` for side tasks | `haiku` for safe slices |
| Small local fix, triage, classification | `haiku` | low error cost | `sonnet` if needed | none assumed |

## Antigravity candidates

| Mission | Candidates to compare | Constraint |
| --- | --- | --- |
| Focused iteration, triage or scoped implementation | Gemini Helium or Hydrogen, Claude Sonnet | Require equivalent results on comparable work. |
| Architecture, planning or independent critique | Gemini Neon or Carbon, Claude Opus | Choose a distinct family for cross-model review. |
| Planning plus execution | `gemini-pro-orchestrator-neon` or `gemini-pro-orchestrator` | Only for authorized delegation. Confirm actual planner and executor before attributing results. |

## Default heuristics

Use one model for routine tasks. A ready spec can reduce ambiguity without reducing the cost of an error. For long Codex implementation use the coding profile. For consequential decisions preserve frontier reasoning. Keep existing defaults until a candidate proves itself on that mission.

## Subagent defaults

When ShipGlows delegates bounded work to subagents, use the smallest quality-equivalent model that fits the delegated mission, then apply the risk-path escalation below:

| Subagent mission | Codex/OpenAI default | Claude default | Reasoning |
| --- | --- | --- | --- |
| Default small bounded mission, triage, read, docs check, lightweight validation with low error cost | Luna | `haiku` | `low` or `medium` (operator may require `high`) |
| Micro-code or targeted UI/local edit with bounded risk | Luna | `haiku` | `low` or `medium` |
| Long implementation, multi-file coding, refactor, hard debugging, terminal-heavy execution | `codex` implementation profile | `sonnet` | `medium` or `high` |
| Transverse audit, risky arbitration, product/architecture decision, business-risk synthesis | Frontier | `opus` | `medium` or `high` |

If a child cannot start (quota, auth, refusal or empty list), report the failure. Where operator policy specifies a paid Grok relay, require an enabled, authorized route and supported `high` effort. Do not exceed the relay's cost except under risk-path escalation. Never switch providers against host or operator instructions.

## Risk-path escalation

This override sits on top of the mission-type tables; it never replaces them for other work.

- Trigger: the subagent writes (not only reads) a risk surface:
  - authentication and sessions: paths or symbols matching `auth`, `login`, `signin`, `session`, `token`, `oauth`, `jwt`, `password`, `clerk`, route guards;
  - payments and billing: `payment`, `billing`, `stripe`, `checkout`, `invoice`, `subscription`, `entitlement`, and their webhook handlers;
  - data migrations: `migrations/`, `migrate`, `schema`, `*.sql`, ORM schema files, drift/prisma/alembic migrations, backfills;
  - secrets: `.env*`, `doppler`, `secrets`, `credentials`, key vaults or KMS, CI secret wiring.
- Escalation: use the strongest suitable model of the active provider (Claude `opus`, OpenAI frontier) with at least `high` reasoning. If strength or effort cannot be established, do not delegate the write.
- Precedence: overrides cheap defaults (`haiku`, Luna, `mini`, Spark) and the relay cost cap. If no strong model is usable, report `degraded` and keep the write in the orchestrator or stop.
- Known limit: a dangerous change can look small or sit outside matching paths (a config flag, a shared helper, a dependency bump). Path matching is a floor, not a ceiling: escalate whenever the effect reaches those surfaces, and never downgrade a matching path because the diff is small.

## Subagent argument aliases

When a ShipGlows skill invocation includes one of these model-topology arguments, interpret it as a delegated subagent request, not as an internal text option:

| Argument | Meaning | Model policy |
| --- | --- | --- |
| `spark`, `--spark` | Run the requested bounded skill mission in a Spark subagent. | Use a Spark model only when exposed by the runtime; otherwise report it unavailable. Recommend Luna only if equivalent. |
| `codex`, `--codex` | Run the requested bounded skill mission in the Codex implementation profile. | Resolve via current official Codex guidance and the runtime's available model set; do not pin the profile to an old slug. |
| `sous-agent`, `subagent`, `agents`, `--sous-agent`, `--subagent`, `--agents` | Run the requested bounded skill mission in a subagent using the current model unless a stronger alias is supplied. | Inherit the current model/profile and still state model application status in the delegated mission. |
| `mini`, `--mini` | Run the requested bounded skill mission in a fast low-cost subagent. | Luna (`haiku` in Claude), `low` or `medium`, only when quality-equivalent and no risk-path escalation applies. |

If a requested alias would weaken correctness, security, performance, maintainability, excellence, or proof quality for the mission, escalate to the correct model or stop with a degraded/recommended-only report.

## Runtime application rule

- The main conversation can recommend a better model, route through `704-sg-model`, or tell the operator which model to use next; it must not claim that it can always switch its own active runtime model mid-thread.
- For authorized delegation, specify model and effort only when supported and permitted. Record what actually ran separately from the recommendation.
- When the runtime cannot apply a model override, report the recommendation as advisory and continue only if the degraded mode is safe for the work item.

## Model policy promotion

1. Keep the current model and effort as baseline. Use representative ShipGlows tasks such as a small UI fix, a multi-file bug and a high-risk review. Compare within each mission type.
2. On authorized comparisons, hold inputs, tools, evidence requirements and acceptance criteria constant. Change one variable at a time. Try one lower supported effort first where risk permits. Reserve `none` for supported latency baselines. Require measurable benefit for extra reasoning above the risk floor.
3. Score outputs blind to model names before revealing usage. Record completion, missed requirements, proof, human corrections, retries, tool errors, elapsed time, tokens and actual cost per accepted result. Mark missing data unknown. Include failed attempts and review time.
4. Promote only repeatable quality gains at acceptable cost, or equivalent quality with measured savings in time or cost. Keep or restore the baseline if evidence is weak or quality regresses. A catalogue refresh alone changes no defaults.

## Cross-Model & Role Assignment

Routine coding, triage and bounded fixes stay **mono-model**. For authorized `--cross-model` / *« revue croisée »*, high-risk reviews or read-only arenas, follow `skills/references/multi-model-council-and-arena.md` and `tools/council_synthesis.py`.

- Use a light quality-equivalent reader, a balanced executor and the strongest eligible challenger from a different family when available. For an arena, give 2–3 roles the same facts without peer answers or model names. Allow at most one targeted rebuttal round. Preserve dissent and keep attribution in the execution record.
- Count actual model families. Claude via Antigravity and native Claude are both Anthropic. Gemini via Antigravity is Google. An opaque automatic choice cannot prove diversity.
- Report `cross_provider` only for confirmed distinct families. Otherwise use `same_provider_distinct_tier` for demonstrated tier differences within one family or `single_provider_fallback` for isolated single-model passes. Disclose unverified coverage. Never install external council tools.
