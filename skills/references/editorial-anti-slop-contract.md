---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-05"
updated: "2026-12-27"
status: active
source_skill: 900-shipglows-core
scope: editorial-anti-slop-contract
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/editorial_slop_probe.py
  - tools/test_editorial_slop_probe.py
  - skills/references/content-quality-rubric.md
  - skills/references/functional-excellence-contract.md
  - skills/references/controversial-and-underground-topics-doctrine.md
  - skills/200-sg-redact/references/redaction-drafting-and-optimization.md
  - skills/201-sg-enrich/references/enrichment-rewrite-and-visibility.md
  - skills/007-sg-content/references/content-governance-and-quality.md
  - skills/009-sg-marketing/references/copy-audit-playbook.md
  - skills/009-sg-marketing/references/copywriting-audit-playbook.md
  - skills/103-sg-verify/references/verification-coherence.md
depends_on: []
supersedes: []
evidence:
  - "Operator selection 2026-12-05 (Option 5 Core): deterministic FR/EN prose anti-slop probe complementing content-quality-rubric.md without stripping honest nuance or provenance."
next_review: "2027-06-05"
next_step: "Validate editorial anti-slop probe with python -m unittest tools.test_editorial_slop_probe"
---

# Editorial Anti-Slop Contract

Direct leaf reference; it loads nothing else.

## Purpose & Functional Excellence Boundary

Eliminate generic AI prose tics, empty hype, and unsubstantiated promotional claims across bilingual (FR & EN) public content, marketing copy, and user-facing prose without sacrificing clarity, caveats, source fidelity, or reader utility (`functional-excellence-contract.md`).

- Replace filler rather than deleting substance: swap each flagged tic for a verifiable product fact, user boundary, concrete example, or plain-language action.
- Preserve required qualifications, limitations, security caveats, and French accents/orthography exactness.
- Target empty AI filler and unsubstantiated promises *of our own brands* — never blunt sharp, direct, viral-capable headlines that honestly match their content, and never strip quoted manipulative claims or hype being analyzed or debunked per `$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md` (exempt quoted lines via `<!-- editorial-anti-slop: allow <concrete reason> -->`).

## Six Bilingual Slop Classes

| Class | Severity | Examples (FR / EN) | Required Replacement |
| --- | --- | --- | --- |
| `ai_opener` | `high` | *« Dans le monde en constante évolution… »*, *« À l'ère du numérique… »*, *"In today's fast-paced world…"*, *"Let's dive into…"* | Open directly with the reader's concrete problem, fact, or decision. |
| `unsubstantiated_claim` | `high` | *« 100 % garanti »*, *« sans aucun effort »*, *« de nombreuses études montrent »*, *"studies show that"*, *"industry-leading"*, *"guaranteed results"* | Cite verifiable evidence or remove the absolute claim. |
| `buzzword_cliche` | `medium` | *« levier incontournable »*, *« libérez tout le potentiel »*, *« révolutionner votre »*, *"game-changer"*, *"cutting-edge"*, *"seamlessly"*, *"delve into"* | Name the exact mechanism, integration, or measurable benefit. |
| `antithesis_tic` | `medium` | *« Ce n'est pas seulement X, c'est aussi Y »*, *"It's not just X — it's Y"*, *"Not only X, but also Y"* | State directly what the capability does without rhetorical contrast crutch. |
| `hedge_filler` | `medium` | *« En conclusion, il est clair que… »*, *« En résumé, force est de constater… »*, *"Ultimately, whether you…"*, *"All things considered,"* | End with one specific next step or decision rule. |
| `em_dash_overuse` | `medium` | >= 3 em-dashes (`—`) inside a single prose paragraph/line | Split into clear short sentences or structured bullets. |

## Deterministic Probe (`tools/editorial_slop_probe.py`)

Run read-only prose scanning before closing or verifying content edits:

- Full/targeted scan: `python tools/editorial_slop_probe.py --project-root <dir> scan <paths...> --fail-on high`
- Diff-scoped scan (newly added lines only): `python tools/editorial_slop_probe.py --project-root <dir> diff --base <ref> [--head <ref>] --fail-on high`

Scanner exclusions & escape hatch:

- Automatically ignores YAML frontmatter, fenced code blocks, and inline code spans.
- When a quote, counter-example, or legal wording genuinely requires a matched phrase, exempt that line explicitly via `<!-- editorial-anti-slop: allow <concrete reason> -->` inline or on the line immediately above.
