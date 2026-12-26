---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-26"
status: active
source_skill: 200-sg-redact
scope: redaction-quality-and-reporting
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: [skills/200-sg-redact/SKILL.md]
depends_on: []
supersedes: []
evidence: ["Extracted from the redaction workflow during Wave 16."]
next_review: "2026-09-12"
next_step: "/103-sg-verify redaction workflow compaction"
---

# Redaction Quality And Reporting

Before completion, verify language and accents, brand/author voice, factual support, source proximity, copyright-safe synthesis, technical examples, links, heading flow, actionability, frontmatter validity, declared surface, and absence of placeholders or invented claims by reading the edited files and declared schema directly. For content-only work (articles, internal links, docs, Markdown, copy), run zero build, compilation, test, lint, type/schema check, or `astro sync` (even before push) unless the operator explicitly asks.

Load `skills/references/content-quality-rubric.md` for a near-final draft. Report its verdict honestly: failed source, claim, schema, authorship, or surface criteria block `ready` even when prose is polished.

For `report=user`, name the created files, topics/formats, principal sources or proof, quality verdict, and any remaining gap concisely. Include context versions or metadata gaps plus relevant editorial, claim, and documentation plan outcomes. For explicit detailed handoff, add word counts, target audience, keywords, validation run, and blocked criteria. Do not reproduce a large decorative report template.
