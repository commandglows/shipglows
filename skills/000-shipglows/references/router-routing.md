---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-26"
status: active
source_skill: 000-shipglows
scope: router-routing
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/000-shipglows/SKILL.md
  - skills/000-shipglows/references/router-modes.md
  - skills/references/profile-activation.md
  - skills/references/shipglows-terms.md
  - skills/references/source-intake-classification.md
  - skills/references/operator-partnership-contract.md
depends_on:
  - artifact: "skills/000-shipglows/SKILL.md"
    artifact_version: "1.0.0"
    required_status: "active"
supersedes: []
evidence:
  - "Compaction task B2 (2026-12-04) moved the 000-shipglows portfolio, profile, focus, intake and bounded-gate classification detail verbatim into this reference."
next_review: "2026-12-18"
next_step: "/103-sg-verify 000-shipglows router compaction"
---

# Router Routing Detail

## Purpose

Detail behind the `000-shipglows` router sections Intent-to-Outcome Ownership, Bounded Direct-Execution Gate and Shared Routing Reference. Read only the section the router points to, with `shipglows doc inspect <this path> --section <anchor>`.

## Portfolio Index

When which projects exist or which one is meant matters (plain phrases like "mes projets",
"mes pitchs", "par projet" or a project name), first read `$SHIPGLOWS_PRIVATE_DATA_DIR/projects/index.md`
and `projects/registry.json` read-only (writes stay with `sg-private` and the CLI): the standing
portfolio-index exception, with no namespace or capability gate and no folder or GitHub search before it.
Offer once to privately remember verified reusable pointers, unless known saved or declined.

## Profiles, Focus And Intake

Named profiles load `profile-activation.md` and minimal profile context; focus tags
load `shipglows-terms.md` and matching explicit gates; source intake loads
`source-intake-classification.md`. Sparse/partnership decisions load
`operator-partnership-contract.md` through the intention core.

## Bounded Gate Classification

This includes exact edits, exact-scope commits, ordinary resolved pushes or a small
sequence; local/remote and model reasoning do not change classification.

Content-only changes (articles, internal links/wikilinks, docs, Markdown, frontmatter, copy)
never trigger any build, compilation, test, lint, type/schema check, `astro sync`, or automated
technical/content-audit check (including before push) unless code, templates, schema, or config
also changed or the operator explicitly asks; verify by reading the edited files directly.

Every completed in-scope mutation in a Git repository—including small isolated edits, direct fixes, documentation updates, and content-only changes—must be committed locally on the current branch before returning control, without waiting for an operator prompt. Stage strictly task-owned paths, leave unrelated dirty changes untouched, include no AI credit, never commit broken or blocked work (report it plainly instead), and never run `git push` unless explicitly requested by the operator.
