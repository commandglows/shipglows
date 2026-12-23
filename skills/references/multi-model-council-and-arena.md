---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.1"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-23"
status: active
source_skill: 900-shipglows-core
scope: multi-model-council-and-arena
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/council_synthesis.py
  - skills/references/adversarial-code-review-playbook.md
  - skills/704-sg-model/references/model-routing.md
  - skills/references/master-delegation-semantics.md
  - skills/700-sg-explore/references/exploration-posture-and-techniques.md
  - skills/references/entrypoint-routing.md
depends_on: []
supersedes: []
evidence:
  - "Operator choice 2026-12-05 (Council-Lite Option 4): cross-model adversarial review, read-only parallel decision arena capped at <=1 debate round, and honest role-based model routing with mono-model fallback."
next_review: "2027-06-05"
next_step: "Validate Council planning/synthesis with python -m unittest tools.test_council_synthesis"
---

# Multi-Model Council And Arena (Council-Lite)

Direct leaf reference; it loads nothing else.

## 1. Cross-Model Adversarial Review

Trigger on explicit `shipglows review --cross-model` (*« revue croisée »*) or optional high-risk diff escalation (authentication/sessions, payments/billing, data migrations, secrets, critical architecture).

- **Model pairing:** inspect the exposed runtime capability catalog first (for example `orchestrator_capabilities` or the session model list). Pair the author's code with a challenger from a **distinct provider family** (`openai`, `anthropic`, `google`, `xai`) whenever exposed; never fabricate availability, read unconfigured API keys, or install external council binaries.
- **Read-only posture:** the challenger receives the exact resolved Git diff, `tools/code_antipattern_probe.py diff` output, and `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` output. Zero file writes, commits, or external mutations occur during review.
- **Anti-loop rule:** run one independent challenger pass plus at most **one targeted factual rebuttal** if the author disputes a `P0`/`P1` finding with direct code evidence (`max_debate_rounds = 1`).
- **Ledger & dissent:** synthesize findings with `tools/council_synthesis.py synthesize`, keeping investigated non-promoted leads in `Dismissed / Écarté` (never dismissing `security`, `auth`, `tenant`, `billing`, `data_loss`, `secret`, or `blocking_invariant` defects) and preserving unresolved **Dissenting Views** for the operator.

## 2. Read-Only Design / Decision Arena

Trigger on high-stakes architectural, product, UX, or positioning forks via `sg-planning explore` arena (*« arène »*, *« council »*, *« débat d’options multi-modèles »*). Never activate on routine tasks or clear bounded micro-edits.

1. **Phase 1 — Independent Parallel Proposals (No Anchoring):** assign 2 (up to 3 max) distinct roles (such as *Architect*, *Skeptical Critic*, optional *AppSec / UX Advocate*) across available models (`tools/council_synthesis.py plan --mode arena`). Give every role identical grounded project truth (Atlas, business/product contracts, zone memory, technical constraints) and generate proposals independently without showing peer outputs.
2. **Phase 2 — Optional Targeted Cross-Critique (0 or 1 Round Max):** skip when proposals cleanly clarify the choice; run at most **one** cross-critique round only when options materially conflict on architecture, risk, or tradeoffs. Never run multi-turn politeness/convergence loops.
3. **Phase 3 — Decision-Ready Synthesis:** compile factual consensus points, compact tradeoffs, verbatim **Dissenting Views**, recommended option, and next owner (`100-sg-spec` or `001-sg-build`) via `tools/council_synthesis.py synthesize`. No files change until the operator selects a direction.

## 3. Role-Based Model Policy & Honest Fallback

Routine daily coding, triage, and bounded fixes remain **mono-model** by default to control cost and latency. For every cross-model review or arena run, report exact `cross_model_status`:

- `cross_provider`: roles genuinely ran on distinct provider families.
- `same_provider_distinct_tier`: only one provider family was exposed, so distinct model tiers/capabilities were paired (for example Opus vs Sonnet or Sol vs Terra).
- `single_provider_fallback`: only a single model/provider was available; fresh-context isolated passes substituted cleanly without pretending cross-model diversity.
