---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-09-05"
updated: "2026-12-30"
status: active
source_skill: 900-shipglows-core
scope: reporting-start
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/references/reporting-contract.md
depends_on: []
supersedes: []
evidence:
  - "Approved progressive loading pilot preserves the existing behavior in directly selected references."
next_review: "2026-10-05"
next_step: none
---

# Reporting Start

Select from reporting-contract.md for the substantive plan or actual start.

By default, show this compact summary once before substantive work, in the user's language. Integrate it into the approval request when required, then wait for approval. If already authorized without a visible summary, show it and proceed. Never repeat the approved plan or add an approval for a bounded edit.

🎯 Objectif · <benefit>
📐 Périmètre · <priorities in order and material safeguards>
🧪 Vérification prévue · <permitted evidence or limit>
📖 Documentation prévue · <scope, reason for no impact or uncertainty>

## Only for an explicitly requested structured report

After approval and at the true start of a substantive chantier, render this card once. Do not use it while approval is pending or for a branch-free micro-action.

```text
✨ OBJECTIF : <one compact outcome promise>

📐 PÉRIMÈTRE ✅ <in scope> · ➖ <material out of scope>

🛡️ GARDE-FOUS ✅ <applicable mandatory implementation rules>

🧪 PREUVES ATTENDUES ✅ <proof 1> · <proof 2> · <proof 3>

📖 DOCUMENTATION PRÉVUE ✅ Impactée · <mapped documentation scope>
```

Use `🎯 VERDICT (HH:mm) : 🚀 Démarré` in the header. Translate labels and explanatory text into the user's active language while preserving the main icons. Keep each section label and its content together on exactly one line; insert exactly one blank line between sections and separate compact items with ` · `. The guardrails line follows the same rule. Objective, scope, expected proof, and planned documentation are always mandatory. `🛡️ GARDE-FOUS` is additionally mandatory for substantive authored or materially modified code and follows `implementation-excellence-preflight.md`; omit it for `IEP-MICRO-EDIT` and non-code chantiers. Add `🧭 APPROCHE` only when the strategy materially improves operator understanding.

The planned documentation line uses exactly one of: `✅ Impactée · <scope included in the chantier>`, `➖ Non impactée · <concrete reason>`, or `⚠️ À confirmer · <surface>`. It is a plan, not a closure claim; only the closure card may use `updated`, `not impacted`, or `needs review`.
