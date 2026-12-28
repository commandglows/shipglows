---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.9.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-28"
status: active
source_skill: 010-sg-technical
scope: technical-project-audit
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: [skills/010-sg-technical/SKILL.md, skills/references/code-antipattern-audit-playbook.md, skills/references/code-and-test-tidy-playbook.md, skills/references/dead-code-obsolescence-audit.md, tools/code_antipattern_probe.py, tools/security_pattern_probe.py, tools/shipglows_analytics_audit.py, tools/shipglows_product_audit.py, tools/shipglows_email_audit.py]
depends_on: []
supersedes: []
evidence: ["Project-mode phases extracted from audit playbook.", "Operator approval 2026-09-01: the dead/obsolete-code lane must cover the declared source scope rather than inherit the qualitative 10–15 file sample.", "Operator request 2026-12-02: project audits include deterministic anti-pattern, CRAP/change-risk, and triaged duplication detection.", "Operator approval 2026-12-02: project audits run tools/code_antipattern_probe.py scan for Git churn x complexity hotspots, structural signals, duplicates, and AI false-guardrail candidates."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Technical Project Audit

Audit one project through one connected pass: scope/user story; workflow integrity and abuse; architecture/data flow/conventions; quick performance; security; reliability/observability/recovery; framework practices; anti-patterns/change-risk/duplication (`skills/references/code-antipattern-audit-playbook.md`); dead/obsolete code; then report. Inspect representative entry points, config, manifests, CI and 10–15 consequential files for the qualitative review. That sample does not bound the dead/obsolete-code lane: apply `skills/references/dead-code-obsolescence-audit.md` across every declared source root and supported entrypoint class, using governed navigation context first when present, then a distinct application reachability graph and language-native analyzers. Report `partial` or `not proven` whenever that broader inventory or its dynamic/external-consumer challenge is incomplete. Likewise, run `tools/code_antipattern_probe.py` (`scan`, plus optional `--lcov` / `--with-graph`) alongside declared project analyzers to surface Git churn × complexity hotspots, CRAP (or untested-complexity proxy when coverage is `not measured`), the six unweighted structural signals, 3-question triaged duplicate clusters, and AI false-guardrail / low-evidence candidates (`cosmetic_tests`, `silent_fallbacks`, `premature_abstractions`, `unsafe_type_bypasses`, `module_mocking`, `quadratic_accumulators`, `flaky_timer_tests`, `type_redundant_tests`, `disabled_or_focused_tests`, `ai_code_slop`) without installing missing scanners, reporting `Anti-Pattern & Risk Gate` with explicit tool/coverage limits; when code cleanup or test-suite pruning is requested, conditionally load `skills/references/code-and-test-tidy-playbook.md` and report `Code & Test Tidy Gate`.

Security covers authn/authz and tenant boundaries, input/schema validation, secrets/config, HTTP/cookies/CORS/CSRF, data protection, structured JSON diagnostic redaction, logging/replay/source maps, webhooks and callback-ID payments, uploads, quotas/paywalls and abuse, shared-package isolation and fail-closed locks, sensitive-page trackers/headers, CI secret/SSH scoping, MCP package pinning, and supply-chain hygiene gaps (GitLeaks, dependency release-age cooldown). Run read-only `tools/security_pattern_probe.py scan` alongside the OWASP stack class checklist, and on Astro sites also run read-only `shipglows-analytics-audit site <repo>` to detect non-exempt third-party trackers (`onthe.io`), legacy `/a/s.js`, duplicate `@vercel/analytics`, missing CNIL opt-out, privacy-policy contradictions, and CSP rules blocking `https://api.contentglows.com`, plus read-only `shipglows-email-audit site <repo>` when newsletter signup or archive surfaces exist to verify `@shipglows/astro-email`, fail-closed Turnstile gating, CSP3 compatibility (`https://www.commandglows.com` and `https://challenges.cloudflare.com`), and absence of raw/third-party forms or broken archive anchors, and for applicable scope report the relevant OWASP Top 10:2025 categories, selected ASVS v5.0.0 requirements, evidence limits, and residual owner route. Reliability covers async failure, tests, health/diagnostics, deployment rollback and monitor/alert distinction. On product repositories declaring `.shipglows.product-updates.json`, run read-only `shipglows-product-audit site <repo>` to verify `/updates.json` and `/roadmap.json` CORS, cross-link integrity (`shippedIn`/`relatedRoadmap`), and site-to-Flutter app parity. Deep dependency and performance work route to their own `010` modes. Do not mutate unless separately authorized.
