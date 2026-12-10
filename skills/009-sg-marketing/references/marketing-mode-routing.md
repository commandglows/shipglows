---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-10"
status: active
source_skill: 009-sg-marketing
scope: marketing-mode-routing
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/009-sg-marketing/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "B4 compaction 2026-12-04: detailed procedure moved verbatim from SKILL.md; SKILL.md keeps the guardrails and pointers."
next_step: "/103-sg-verify skill body compaction"
---

# Marketing Mode Routing

Scope details for `009-sg-marketing` mode selection and owner boundaries. SKILL.md keeps the mode grammar, the loaded playbook per mode and the reroute owners.

## Mode Scope Details

- `market <target>` -> load `references/market-study-playbook.md` for demand, competitors, keywords, monetization, brand/domain, AI visibility, and a data-backed go/no-go view.
- `gtm <target>` -> load `references/gtm-audit-playbook.md` for positioning, offer, funnel, trust, analytics, launch readiness, and product/claim coherence.
- `copy <target>` -> load `references/copy-audit-playbook.md` for clarity, tone, readability, CTA, microcopy, friction, claim evidence, and public-surface coherence.
- `copywriting <target>` -> load `references/copywriting-audit-playbook.md` for persona, offer, objections, persuasion sequence, proof, conversion strategy, and message-market fit.
- `audit <gtm|copy|copywriting> <target>` -> explicit audit entrypoint dispatching directly to the matching `gtm`, `copy`, or `copywriting` playbook without combining them; bare `audit` asks for a subtype.

## Mission Ownership Handoffs

Marketing owns business positioning, offer, message strategy, and verbal brand foundations inside its existing `market`, `gtm`, `copy`, and `copywriting` modes.

## Drafting And Implementation Reroutes

- Drafting, enrichment, publishing, documentation, or implementation requests route to their existing owner unless an active unique chantier explicitly owns bounded remediation under the selected mode.
