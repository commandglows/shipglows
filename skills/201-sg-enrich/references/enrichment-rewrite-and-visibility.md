---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.5.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-27"
status: active
source_skill: 201-sg-enrich
scope: enrichment-rewrite-and-visibility
owner: Diane
confidence: high
risk_level: medium
security_impact: none
docs_impact: yes
linked_systems: [skills/201-sg-enrich/SKILL.md, skills/references/editorial-anti-slop-contract.md, skills/references/authentic-urgency-doctrine.md, skills/references/proof-testimonials-and-voc-doctrine.md, skills/references/conversion-pages-and-copy-approval-doctrine.md, skills/references/controversial-and-underground-topics-doctrine.md, skills/references/editorial-pillar-cluster-anti-slop-playbook.md, skills/references/seo-geo-ai-citations-playbook.md, skills/references/seo-semantic-architecture-and-linking-playbook.md, skills/references/transparent-affiliate-monetization-playbook.md, tools/editorial_slop_probe.py]
depends_on: []
supersedes: []
evidence: ["Extracted from the enrichment workflow during Wave 16."]
next_review: "2026-09-12"
next_step: "/103-sg-verify enrichment workflow compaction"
---

# Enrichment Rewrite And Visibility

Preserve the author's personality while making the piece clearer, more accurate, more scannable, and more actionable. Keep direct, viral-capable angles and factually sourced controversial or underground case studies intact instead of sanitizing them (`$SHIPGLOWS_ROOT/skills/references/controversial-and-underground-topics-doctrine.md`). Lead with the answer or outcome, use informative headings, short focused paragraphs, useful lists/tables, concrete examples, limitations, and a specific next step. Do not erase sound existing material merely to make the edit look substantial.

Add quick answers, takeaways, code, diagrams, screenshots, comparisons, FAQs, internal links, or interactive elements only when they improve the target and the runtime supports them. Verify code and destinations. Internal links must point to real relevant pages; CTAs must fit the reader journey and declared offer without converting neutral content into unsupported promotion. When strengthening BOFU or conversion passages, apply `$SHIPGLOWS_ROOT/skills/references/authentic-urgency-doctrine.md` rather than artificial urgency, keeping calm agency on sensitive health/addiction domains, and apply `$SHIPGLOWS_ROOT/skills/references/proof-testimonials-and-voc-doctrine.md` for proof hierarchy, launch-stage substitutes, and PII-free VoC wording. Per `$SHIPGLOWS_ROOT/skills/references/conversion-pages-and-copy-approval-doctrine.md`, any edit (even 1 word) to user-visible commercial copy, CTAs, or offer inserts requires Diane's explicit validation prompt with a Before/After table first (zero silent rewrites; purely informational prose stays flexible).

For AI visibility, keep atomic semantic sections, answer-first lead sentences, self-contained factual passages, named entities, and claim-source proximity (avoid freshness-faking date bumps; load `seo-geo-ai-citations-playbook.md`, `seo-semantic-architecture-and-linking-playbook.md`, `editorial-pillar-cluster-anti-slop-playbook.md`, or `transparent-affiliate-monetization-playbook.md` when applicable). Add JSON-LD only when visible content and project implementation satisfy the selected schema. Never fabricate author credentials, first-person experience, review status, ratings, methodology, screenshots, or before/after results.

Preserve the application frontmatter schema and update established modified-date fields for substantive edits. Keep language and French accents exact. Screen rewritten FR/EN prose against `skills/references/editorial-anti-slop-contract.md` (`tools/editorial_slop_probe.py diff`) while keeping honest limitations intact. Changelogs and visible “last updated” labels are conditional on the project's convention, not universal requirements.
