---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.3.0"
project: ShipGlows
created: "2026-08-12"
updated: "2026-12-25"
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

Validate only changed surfaces: metadata/schema, links/assets, content-quality score when required, secret/claim leak scans, and browser observation for public visual/route behavior.

Content-only changes (articles, docs, Markdown, frontmatter, copy) never trigger a build, type check, lint, or test run. Their proof is frontmatter conformity with the declared collection schema (read it, do not compile it), locale-peer parity, and editorial best practices. Run a build or check only when the change also touches code, templates, schema, or config, or when the operator explicitly asks for one; otherwise, proposing a build as proof for content work is a violation. Use `108-sg-browser` for non-auth observation, `109-sg-auth-debug` for auth, and `405-sg-prod` only for deployed truth.

For article work on a multilingual surface, validate every declared peer as one unit. A missing or unchanged required peer is a blocking validation failure. Check shared article identity, unique locale coverage, source-faithful meaning, locale-native metadata and CTA, symmetric alternate-locale mapping when supported, aligned publication state and caveats, and valid locale routes. For modern `content-tree-model` sites (`translationKey`, `<locale>/<slug>.md`), run `shipglows-content-audit site <repo> --no-save --check --changed-path <peer1> --changed-path <peer2>` as the blocking pre-publish gate (or `--check` without `--changed-path` for full-site audits) covering schema, wikilinks, locale parity, title ≤ 60 / description ≤ 158 metadata budgets, and visual-media warnings. Run `tools/article_locale_parity_lint.py` for both `translationKey` `<locale>/<slug>.md` collections and legacy `articleKey`/`alternateSlug` Markdown collections (or an equivalent deterministic project validator), passing the current article key and all materially changed peer paths so one-sided updates fail as `ARTICLE-LOCALE-STALE`.

When an article includes `quiz`, check it in every locale against the current text and shared schema. Localize questions, choices and corrections together. After edits or reordering, verify each zero-based `answer`, each option's `feedback` and any dates or figures. Revise or remove stale questions.

Record Fresh Docs Gate as `fresh-docs checked`, `fresh-docs not needed`, `fresh-docs gap`, or `fresh-docs conflict`. Never publish a current external claim on stale evidence.

Verification remains with `103-sg-verify`; bounded publication/ship remains with `005-sg-ship`. A failed schema, metadata, claim, proof, or runtime-link check blocks clean delivery; a failed build blocks only when code was part of the change.
