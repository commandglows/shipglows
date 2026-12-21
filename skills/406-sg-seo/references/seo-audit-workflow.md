---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-05-01"
updated: "2026-12-21"
status: active
source_skill: 406-sg-seo
scope: seo-audit-index
owner: Diane
confidence: high
risk_level: medium
security_impact: no
docs_impact: yes
linked_systems: [skills/406-sg-seo/SKILL.md]
depends_on: []
supersedes: []
evidence: ["Former SEO audit monolith split by target and AI-visibility decision."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# SEO Audit Index

Load `seo-audit-protocol.md` for every audit/fix. Then load exactly one target branch: `seo-page-audit.md`, `seo-project-audit.md`, or `seo-global-audit.md`. Load `seo-ai-visibility-review.md` only for AEO/GEO, AI crawler, or OpenAI/ChatGPT claims. Audit is read-only; only explicit `fix` authority or an active implementation chantier permits mutation.

For project/site, launch, and global/portfolio audits, acquire the live read-only monthly AI-click report, sitemap registration check (`sitemaps`), and bounded core/priority-page indexation check (`inspect`) for each confirmed GSC property as specified in `gsc-evidence-workflow.md`; property confirmation is a prerequisite, but GSC availability is not. For page audits, use them only when the page's confirmed property and page-level report are relevant. Resolve authorization and property once, issue at most one report and one sitemap query per property per audit, and continue the audit with a clear unavailable-evidence note on any GSC failure or ambiguity.
