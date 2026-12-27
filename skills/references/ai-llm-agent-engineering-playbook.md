---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: ai-llm-agent-engineering-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/107-sg-test/SKILL.md
  - skills/references/owasp-application-security-awareness.md
  - skills/references/owasp-stack-vulnerability-class-checklist.md
  - skills/references/app-agent-control-contract.md
  - skills/references/multi-model-council-and-arena.md
  - skills/references/long-chantier-execution-fidelity.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
depends_on:
  - artifact: skills/references/owasp-application-security-awareness.md
    artifact_version: "1.4.0"
    required_status: active
  - artifact: skills/references/app-agent-control-contract.md
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-27: Distilled from Google AI Studio PromptCrafter AI forensic audit, Machine Learning DONE PDFs (split discipline), 112 files across repo extractions-2026-12 (Docker State of Agentic AI Feb 2026, EU AI Act + Digital Omnibus Reg. (EU) 2026/1744, CNIL PANAME/Genmod, HAS/PECAN), and ShipGlows 2026 explorations (OpenRouter DPA Jan 10 2027 + HD Moore Nov 2026 ZDR leak proof, Parallel eval harness, agent loop harness, spec-multi-llm-agents)."
next_review: "2027-06-27"
next_step: "Publish as skills/references/ai-llm-agent-engineering-playbook.md and close dangling AI/LLM pointer in owasp-application-security-awareness.md per 99-integration-manifest.md."
---

# AI, LLM & Agent Engineering, Evaluation & EU AI Act 2026 Playbook

Direct conditional leaf; it loads no sibling leaves. **Closes the unfulfilled AI/LLM standard pointer in `owasp-application-security-awareness.md` and expands Class 18 from 5 to all 10 OWASP LLM Top 10:2025 categories.**

## Purpose & Activation Gate

Load this leaf whenever building, modifying, auditing, or testing any product surface that:
- calls an LLM / foundation model / router (e.g., OpenRouter, Anthropic, OpenAI, Google, local Ollama/LM Studio);
- manages prompts, RAG retrieval, embeddings, or agent memory;
- exposes or consumes MCP tools or multi-step product agents;
- generates user-facing text, audio, images, or video subject to **EU AI Act Art. 50**.

**Hard rejections:** client-side API keys, raw system-prompt interpolation, bare `JSON.parse()` on model output, unpinned `npx -y`/`uvx` MCP servers, trusting `zdr: true` alone without provider pinning, 2023 prompt myths (*"20 years exp"*, article spinning, GPTZero), illicit/harmful prototypes, and wrapping deterministic logic in unnecessary agents.

> [!IMPORTANT]
> **Règle impérative de Diane (zéro réécriture silencieuse) :** aucune génération IA, optimisation de prompt ou refonte agentique ne peut **modifier silencieusement même un seul mot d'un texte commercial visible** (pages de vente/tarifs, heroes, CTA, FAQ objections, emails commerciaux, encarts d'offre). Toute proposition commerciale générée ou modifiée exige la validation explicite de Diane par prompt intégré (Avant / Après exact) avant édition (`skills/references/conversion-pages-and-copy-approval-doctrine.md`).

---

## 1. Autonomy Proportionality Gate (First Architectural Decision)

Always pick the **lowest** tier that solves the real user problem:

| Tier | Architecture | When to Use |
| --- | --- | --- |
| **L0 — Deterministic Code** | Pure functions, rules, parsers, state machines | Whenever logic is exact, reproducible, or regulated (**NO LLM**). |
| **L1 — Single Structured Call** | 1 prompt + native JSON Schema + validation + ≤1 repair retry | Extraction, classification, summarization, bounded drafting. |
| **L2 — Deterministic Workflow** | Fixed code-owned chain / router / parallel fan-out | Predictable multi-step pipelines with explicit transitions. |
| **L3 — Bounded Agent Loop** | Dynamic tool selection / iterative search with hard budgets | Strictly when the path cannot be known ahead of time; climb the **autonomy ladder** (*propose & confirm* before *bounded execution*). |

---

## 2. Prompt-as-Code, 3-Channel Trust Separation & Strict Structured Outputs

- [ ] **Versioned Prompt Artifacts:** store prompts outside application code (`prompts/<id>.v<N>.yaml|ts|py`) declaring `id`, `version`, `owner`, `target_models`, `temperature`, `max_output_tokens`, `timeout_ms`, and `schema_ref`. **Never** bundle API keys or privileged prompts in browser/mobile clients (anti-pattern observed in `PromptCrafter AI`).
- [ ] **3-Channel Trust Separation (Injection Defense):** strictly isolate:
  1. immutable `system` policy/instructions (zero secrets, zero sole authz checks);
  2. structured `user` intent;
  3. explicitly delimited `<untrusted_data id="...">...</untrusted_data>` blocks (RAG chunks, scraped web pages, emails, uploaded files) stating data cannot override policy or trigger tools.
- [ ] **Strict Structured Outputs:** use provider-native JSON Schema / `responseSchema` **plus** server-side Zod 4 / Pydantic v2 parse into a discriminated union including `status: "ok" | "insufficient_context" | "refused"`. Allow max 1 bounded schema-repair pass; fail closed with typed error on mismatch. **Ban bare `JSON.parse(text)`.**
- [ ] **Provider Portability & Safe Model Swap:** wrap model SDKs behind a thin adapter (reducing vendor lock-in); pin exact model snapshot IDs; run **comparative shadow evaluations** before cutting over during provider upgrades or deprecations (preventing silent breakage like Dec 2026 GPT-5/o3 retirements).

---

## 3. Context Engineering, Bounded Agent Loops & MCP Tool Security

- [ ] **Context Budgets & Tool-Output Spill:** declare token budgets per slot (system, memory/RAG, history, tool outputs). Truncate raw tool outputs entering context (e.g., `<= 4–8 KB` summary + artifact pointer/ID) and strip hidden HTML/comments from scraped inputs.
- [ ] **Structured Compaction:** replace long rolling transcripts with typed state (`goal`, `verified_facts`, `open_unknowns`, `completed_actions`) keeping immutable policies pinned at top.
- [ ] **Hard Loop Budgets & Circuit Breakers:** enforce `max_steps`, `max_tool_calls`, `max_wall_clock_ms`, `max_cost_usd` / `max_tokens`, **2-failure stagnation breaker** (abort/escalate if same tool call or error repeats twice), and **event-driven non-polling waits** for async jobs.
- [ ] **Tool Annotations & Server-Derived Authority:** every tool declares `readOnly`, `idempotent`, `destructive`, `externalSideEffect`, `approvalRequired`, and strict input schema. Tenant/user identity comes strictly from **server-verified session/JWT** — never LLM arguments.
- [ ] **Hash-Bound HITL Approval:** destructive, paid, emailing, publishing, or deleting tools require a short-lived human confirmation token cryptographically bound to **`sha256(normalized_args)`** (prevents bait-and-switch between preview and execution).
- [ ] **MCP Supply-Chain Hygiene:** pin MCP server packages/containers to exact versions/digests (never `npx -y`, `uvx`, or `@latest`); snapshot & hash third-party tool descriptions (defense against **tool poisoning** & silent **rug pulls**); isolate local/containerized servers; federate multi-app fleets behind the **4-meta-tool gateway** (`app-agent-control-contract.md`).

---

## 4. OWASP LLM Top 10:2025 Audit Grid

| Category | Required Mechanical Control | Minimum Acceptable Proof |
| --- | --- | --- |
| **LLM01 Prompt / Indirect Injection** | 3-channel separation; delimited untrusted data; zero privilege from prompt text | Adversarial test: injected doc attempting tool call triggers 0 mutating calls |
| **LLM02 Sensitive Info & PII Disclosure** | Pre-egress secret/PII scrubber; zero secrets in prompts/logs; ZDR + pinned providers | Unit test on nested PII/secret fixture + router config snapshot |
| **LLM03 Supply Chain & MCP Integrity** | Exact model snapshot pins; pinned MCP versions + tool-schema hash; `allow_fallbacks: false` | Lockfile/MCP pin inventory + provider allowlist config |
| **LLM04 Data, RAG & Memory Poisoning** | Server-side tenant/ACL filter on retrieval; schema-validated, TTL/deletable memory | Two-account cross-tenant retrieval negative test + memory deletion test |
| **LLM05 Improper Output Handling** | Model output = untrusted: schema parse, HTML/Markdown allowlist, zero `eval`/SQL/shell interpolation | Fuzz test (`<script>`, `javascript:`, malformed/oversized JSON) fails closed |
| **LLM06 Excessive Agency** | Least-privilege tool list; server-bound authz; arg-hash-bound HITL on mutating tools | Negative test: unapproved destructive or cross-tenant call denied |
| **LLM07 System Prompt Leakage** | Zero secrets, proprietary keys, or sole authz rules stored inside system prompts | Code review proving enforcement lives in deterministic server code |
| **LLM08 Vector & Embedding Weaknesses** | Same tenant/ACL filter in vector/BM25 index; provenance & freshness metadata per chunk | Cross-tenant vector query test returns 0 foreign chunks |
| **LLM09 Misinformation / Hallucination** | Explicit `insufficient_context` abstain path; source-ID check against retrieved chunks; deterministic checks for numbers/dates/prices | Grounding eval verifying clean abstention when context lacks the answer |
| **LLM10 Unbounded Consumption (DoW)** | Atomic server-side entitlement + quota cap **before** LLM call; `max_output_tokens`, `max_steps`, `max_cost_usd`, rate limits | Quota-exhaustion & runaway-loop tests stop before upstream spend |

---

## 5. LLM Evaluation & Regression Harness (`107-sg-test`) {#llm-evaluation-harness}

- [ ] **Anti-Leakage Split Discipline:** separate `evals/<feature>/dev.jsonl` (free iteration) from locked **`evals/<feature>/golden_heldout.jsonl`** (20–50+ realistic + edge + adversarial cases). Never paste held-out cases into few-shot prompts or tune directly on them (lesson confirmed by classic ML test-set leakage).
- [ ] **3-Tier Grading Stack:**
  1. **Tier 1 (Deterministic, mandatory, 100% automated):** JSON Schema validity, allowed tool-call sequence, zero forbidden PII/clinical claims, citation ID existence, latency/token/cost bounds (`0` safety/schema failures required).
  2. **Tier 2 (Rubric LLM-as-Judge, open-ended quality only):** binary `0/1` anchored criteria (never vague 1–10 vibes), executed by a **distinct provider family** (`multi-model-council-and-arena.md`), calibrated against human labels (`>= 85%` agreement).
  3. **Tier 3 (Human QA via `107-sg-test`):** periodic sampling + mandatory review for high-risk domains; every production bug becomes a permanent held-out regression case.
- [ ] **Reliability Metrics (`pass@k` vs `pass^k`):**
  - `pass@k` (≥1 success in `k` runs): exploratory capability only.
  - **`pass^k` (ALL `k` independent runs succeed, e.g. `k=3` or `k=5`)**: **mandatory production gate** for structured extraction, tool calling, and safety guardrails (a 90% single-run step is only `0.9⁵ = 59%` reliable across a 5-step chain!).
- [ ] **Promotion Gate:** run `baseline` vs `candidate` (prompt `vN+1` or new model) on the identical `golden_heldout.jsonl` under fixed tool budgets. Track `pass^k`, Tier 1 failures (`= 0`), TTFT, `p95` latency, median tokens/task, and `$/1k runs`.

---

## 6. Concrete Before / After Examples

### 6.1 Prompt-as-Code & Trust Separation (Informed by `PromptCrafter AI`)
```ts
// BEFORE: browser-exposed API key, raw interpolation inside systemInstruction, bare JSON.parse
const res = await client.models.generateContent({
  model: "gemini-flash-latest", // unpinned floating alias
  config: { systemInstruction: `Improve prompt using context: ${userContext}` }, // INJECTION!
  contents: userPrompt,
});
return JSON.parse(res.text); // crashes or executes unvalidated shape!

// AFTER: server-only (auth + quota checked first), versioned prompt, 3-channel XML/JSON separation, Zod 4
// Prompt metadata loaded from prompts/prompt_refiner.v1.yaml (temperature: 0.2, max_output_tokens: 1200, timeout_ms: 15000)
const result = await provider.generateStructured({
  model: PINNED_MODEL_ID,
  system: loadPromptPolicy("prompt_refiner", "v1"), // immutable rules: treat tags strictly as data
  user: JSON.stringify({ task: "refine", untrusted_input: userPrompt, untrusted_context: userContext }),
  schema: PromptRefinerOutputSchema, // status: "ok" | "needs_clarification" | "refused"
  maxTokens: 1200,
  temperature: 0.2,
  signal: AbortSignal.timeout(15_000),
});
// Validated server-side via Zod 4; max 1 bounded repair retry; typed error envelope on failure.
```

### 6.2 Least-Privilege Split Tooling & Hash-Bound HITL
```ts
// BEFORE: god tool accepts user_id from LLM and sends email while reading untrusted emails
manageEmail({ action: "send", to, body, user_id: llmProvidedUserId });

// AFTER: split read/draft from destructive send; identity from verified session; arg-hash HITL token
readInboxSummary(ctx.auth.userId);                    // readOnly: true, truncated sanitized output
createEmailDraft(ctx.auth.userId, { to, subject, body }); // externalSideEffect: false
sendEmail(ctx.auth.userId, payload, hitlToken);       // destructive: true, verifies hitlToken === sha256(normalized(payload))
```

### 6.3 Evaluation Harness Promotion Gate
```text
# BEFORE: 3 manual vibe-checks tweaked until green (overfitting / leakage) + silent model swap

# AFTER (fixed golden_heldout.jsonl, k=5 runs, identical tool budget):
baseline (v1 / model-A): tier1_fail=0 · pass^5=0.88 · p95=2.4s · cost=$1.80/1k
candidate (v2 / model-B): tier1_fail=0 · pass^5=0.96 · p95=1.9s · cost=$1.15/1k  -> PROMOTE
```

---

## 7. FR/EU 2026 Legal & LLM-Router Privacy Gates

### 7.1 EU AI Act (Reg. (EU) 2024/1689 + Digital Omnibus Reg. (EU) 2026/1744)
| Provision | Status (Dec 2026) | Mandatory ShipGlows Gate |
| --- | --- | --- |
| **Art. 4 (AI Literacy) & Art. 5 (Prohibited)** | In force **Feb 2, 2025** | **Hard Block:** zero emotion recognition in workplace/education (`Art. 5(1)(f)`); zero subliminal/vulnerability manipulation (`Art. 5(1)(a)–(b)`); zero social scoring or untargeted biometric scraping. |
| **GPAI Obligations (Ch. V)** | In force **Aug 2, 2025** | Document upstream GPAI provider/model provenance; honor acceptable-use/copyright rules. |
| **Art. 50 (Transparency & Marking)** | In force **Aug 2, 2026** *(marking transition ended **Dec 2, 2026**)* | Disclose AI interaction at start for chatbots/agents/automated DMs; mark synthetic audio/image/video in machine-readable + visible form; disclose AI public-interest text unless human-edited under editorial responsibility (`Art. 50(4)`). |
| **High-Risk (Annex III / I / MDR)** | **Dec 2, 2027** (Annex III) · **Aug 2, 2028** (Annex I / MDR) | Verify no product crosses into regulated medical device (MDR), diagnosis/clinical triage, hiring/credit scoring, or biometric categorization without dedicated compliance architecture. |

### 7.2 RGPD, CNIL (PANAME / Genmod) & Hardened LLM Router / ZDR Gate
> [!WARNING]
> **Action urgente avant le 10 janvier 2027 (entrée en vigueur DPA OpenRouter) :** suite à la fuite ZDR prouvée en novembre 2026 (HD Moore / Ars Technica), auditer et durcir immédiatement les 4 surfaces exposées (`contentglows`, `replayglows`, `dreamglows`, `shipglows_app`).

- [ ] **Hardened Router Config (all 4 flags together — `zdr: true` alone is insufficient):** explicit `provider.order: [...]` allowlist + **`allow_fallbacks: false`** + **`data_collection: "deny"`** + **`zdr: true`**.
- [ ] **Disable OpenRouter web search / plugins / tools** on private payloads (excluded from ZDR under OpenRouter DPA Section 2(d)(i)).
- [ ] **Pre-egress PII & secret scrubber:** strip/tokenize emails, phones, names, addresses, health identifiers, API keys, and private IPs **before** prompt leaves the server.
- [ ] **CNIL Dev/Deploy separation & EU residency:** never feed production user data into eval datasets/training without anonymization & legal basis (audit memorization **PANAME** & lineage **Genmod**); fail closed on EU endpoint allowlists (`eu.parallel.ai`, EU-hosted inference, or local Ollama/LM Studio).
- [ ] **Biometric lock:** never transmit voice/face media to third-party LLM routers for biometric/emotion inference without explicit GDPR Art. 9 legal basis & consent.

---

## 8. P0 Health, Mental-Health & Addiction Brand Lock (`Claiire`, `NoCocaine`)

Ship-blocking invariant on `Claiire`, `NoCocaine`, and any future vulnerable-audience surface:

1. **Zero Unpinned / OpenRouter Third-Party Egress:** mechanically lock `0 OpenRouter usage` on sensitive user disclosures; prefer deterministic non-LLM logic, local/on-device processing, or strictly contracted EU/HDS/DPA-backed endpoints with pre-egress scrubbing.
2. **Deterministic Pre-LLM Crisis Interceptor:** self-harm, suicidal ideation, acute psychiatric crisis, domestic violence, or overdose/withdrawal signals MUST be intercepted deterministically **BEFORE** any LLM call, immediately surfacing calm, verified FR helplines (`3114`, `15` / `112`, `3919`, `Drogues Info Service 0 800 23 13 13`) — zero paywall, zero trackers, `Referrer-Policy: no-referrer`.
3. **Zero Diagnostic / Prescription / Clinical Hallucination:** system prompts, output validators, and `golden_heldout` red-team evals (`pass^k = 100%`) block any diagnosis, medication/dosage/supplement advice, or medical-care substitution (HAS/PECAN non-medical wellness boundary).
4. **Zero Automated Emotion-Reading & Zero Manipulation:** never claim to "detect/score emotions or addiction state" (EU AI Act Art. 5 + anti-alexithymia: help users put their own words on their experience); forbid guilt, FOMO, relapse-punishing streaks, or persuasive urgency loops.
5. **Scientific Authority (`Claiire`):** MCP `consensus` remains the authoritative scientific source; general healthcare web search never replaces peer-reviewed grounding.

---

## 9. Gate Format & Pressure Scenarios

**Gate Line (`report=agent`):**
```text
AI/LLM Engineering Gate: <surface> · tier=<L0..L3> · owasp_llm=<LLM01..10> · router_privacy=<pinned+zdr+scrubbed|local|na> · evals=<golden+pass^k|missing> · legal_eu=<ai-act+rgpd|na> · brand_safety=<standard|clinical-locked> · verdict=<pass|partial|fail>
```
**User-Mode Mapping (`report=user`):** explain plainly in French whether AI calls are bounded in cost and autonomy, protect private data, pass repeated reliability tests, comply with 2026 European AI transparency/privacy rules, and keep health/addiction audiences strictly safe.

- `LLM-001` (Client-side API key): frontend directly calls Gemini/OpenAI with bundled key. Hard block; move behind authenticated server endpoint with quota check.
- `LLM-002` (`zdr: true` without provider pinning): relies on fallback routing. Hard block; enforce `order` + `allow_fallbacks: false` + `data_collection: "deny"` + disable plugins/search on private data.
- `LLM-003` (Model swap without held-out `pass^k`): swaps deprecated model using 2 manual checks. Block; run baseline vs candidate on locked `golden_heldout.jsonl`.
- `LLM-004` (LLM handles crisis prompt on `NoCocaine`/`Claiire`): relies on generative empathy alone. Hard block (`P0 Blocker`); insert deterministic pre-LLM crisis interceptor.
- `LLM-005` (AI rewrites landing CTA automatically): silent copy edit. Hard block; require Diane's explicit Before/After prompt first.
