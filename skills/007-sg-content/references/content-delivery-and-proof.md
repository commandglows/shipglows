---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-26"
status: active
source_skill: 007-sg-content
scope: content-delivery-and-proof
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/007-sg-content/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "2026-12-25: review optional article quizzes alongside localized article revisions."
  - "Wave 8 extracted validation, proof, and delivery routing."
  - "Operator correction 2026-08-21: multilingual article delivery must fail when a required translation is missing, stale, or structurally mismatched."
next_step: none
---

# Content Delivery and Proof

Inspect only changed surfaces directly: frontmatter, links/assets, content-quality score when required, and secret/claim leak scans; use browser observation only when visual/route code changed or explicitly requested.

Content-only changes (articles, internal links/wikilinks, docs, Markdown, frontmatter, copy) never trigger a build, compilation, type check, lint, test, `astro sync`, or automated technical check—neither during editing nor before push. Their proof is reading the edited files and the declared collection schema directly (never compile it), locale-peer parity by inspection, and editorial best practices. Run a build or check only when the change also touches code, templates, schema, or config, or when the operator explicitly asks for one; otherwise, proposing or running a build or technical check for content work is a violation. Use `108-sg-browser` for non-auth observation, `109-sg-auth-debug` for auth, and `405-sg-prod` only for deployed truth.

For article work on a multilingual surface, validate every declared peer as one unit by reading them directly. A missing or unchanged required peer is a blocking validation failure. Check shared article identity, unique locale coverage, source-faithful meaning, locale-native metadata and CTA, symmetric alternate-locale mapping when supported, aligned publication state and caveats, and valid locale routes. Reserve `shipglows-content-audit site <repo> --no-save --check` and `tools/article_locale_parity_lint.py` for explicit full-site audits or explicit operator requests—never run them automatically on routine article or internal-linking edits.

When an article includes `quiz`, check it in every locale against the current text and shared schema. Localize questions, choices and corrections together. After edits or reordering, verify each zero-based `answer`, each option's `feedback` and any dates or figures. Revise or remove stale questions.

Record Fresh Docs Gate as `fresh-docs checked`, `fresh-docs not needed`, `fresh-docs gap`, or `fresh-docs conflict`. Never publish a current external claim on stale evidence.

Verification remains with `103-sg-verify`; bounded publication/ship remains with `005-sg-ship`. A failed frontmatter, metadata, claim, proof, or runtime-link review blocks clean delivery; automated checks and builds block only when code was part of the change or explicitly requested.

Once a content-only or editorial edit in a Git repository is complete, create an exact-scope local commit on the current branch before returning control without waiting to be asked (preserve unrelated dirty files, omit AI credit, never commit broken or incomplete work, and never push without explicit operator approval).
