---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-27"
status: active
source_skill: 406-sg-seo
scope: seo-page-audit
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems: [skills/406-sg-seo/SKILL.md, skills/references/seo-onpage-intent-eeat-playbook.md, skills/references/seo-content-refresh-and-decay-playbook.md, skills/references/seo-semantic-architecture-and-linking-playbook.md]
depends_on: []
supersedes: []
evidence: ["Page audit extraction."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# SEO Page Audit

Read the target, layout/head injection, SEO defaults and sitemap context. When auditing a live, staging, or local URL (`--allow-local`), run `shipglows-seo-audit page <url>` in read-only mode to verify HTTP redirects, pixel-measured title/description, HTML + HTTP `Link` canonicals, robots/noindex, heading hierarchy, image `alt`, two-layer JSON-LD, and AI-vs-JS rendering parity. Assess intent/content truth, internal links, and SEO-impacting performance. Check indexed claims against current product/docs. Load only the matching shared leaf when relevant: `seo-onpage-intent-eeat-playbook.md` (intent & E-E-A-T), `seo-semantic-architecture-and-linking-playbook.md` (semantic clusters & internal linking), or `seo-content-refresh-and-decay-playbook.md` (content decay & refresh). Report scored findings with exact files/lines, evidence limits and proposed fixes; do not modify a project in audit mode.
