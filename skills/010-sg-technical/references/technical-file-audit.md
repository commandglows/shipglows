---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.8.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-28"
status: active
source_skill: 010-sg-technical
scope: technical-file-audit
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: [skills/010-sg-technical/SKILL.md, skills/references/code-antipattern-audit-playbook.md, skills/references/code-and-test-tidy-playbook.md, skills/references/adversarial-code-review-playbook.md, skills/references/zone-memory-and-impact-gate.md, tools/code_antipattern_probe.py, tools/security_pattern_probe.py, tools/zone_memory.py]
depends_on: []
supersedes: []
evidence: ["File-mode checklist extracted from audit playbook.", "Operator request 2026-12-02: file, directory, diff, and PR audits conditionally apply deterministic delta/structural-signal anti-pattern checks.", "Operator approval 2026-12-02: diff/PR and targeted audits may run tools/code_antipattern_probe.py diff --base <ref> for delta regressions and AI false-guardrail checks."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Technical File Audit

Read the file, direct imports/dependents, types, nearby equivalent patterns and product context. Score user-story fit, workflow integrity and abuse resistance, architecture/reuse, type safety, error handling, performance, security, modern practices and reliability.

When the request names complexity, duplication, maintainability, change-risk, CRAP, or anti-pattern concerns—or on diff/PR review of authored production code—apply `skills/references/code-antipattern-audit-playbook.md` in delta/snapshot mode (using `tools/code_antipattern_probe.py diff --base <ref>` when applicable): check regressions across the six unweighted structural signals (`nesting`, `lines`, `bumps`, `bool_ops`, `stubs`, `panics`), newly introduced stubs/panics/`silent_fallbacks`/`cosmetic_tests`/`unsafe_type_bypasses`/`module_mocking`/`quadratic_accumulators`/`flaky_timer_tests`/`type_redundant_tests`/`disabled_or_focused_tests`/`ai_code_slop`, CRAP or untested-complexity proxy, and 3-question duplicate triage, reporting exact `file:line-line` spans, deterministic actions, and an `Anti-Pattern & Risk Gate` verdict (plus `skills/references/code-and-test-tidy-playbook.md` and `Code & Test Tidy Gate` when code/test-suite pruning is requested). For `sg-engineering review`, `shipglows review`/`revue`, or adversarial commit/batch review requests, also load `skills/references/adversarial-code-review-playbook.md`, run `tools/code_antipattern_probe.py diff --base <ref> [--head <ref>]` plus `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (`skills/references/zone-memory-and-impact-gate.md`), execute the 6-surface attack matrix, surface the transparent `Dismissed / Écarté` ledger (`Dismissed: none` when empty), and report an `Adversarial Review Gate` (read-only by default).

At boundaries check authentication and per-resource authorization, validation, XSS/injection/Git-or-CLI-option-injection/open redirects/IDOR/SSRF, secrets, sensitive telemetry/JSON redaction, external/webhook/Mollie/upload trust, rate limits/quotas and idempotency, and run read-only `tools/security_pattern_probe.py diff --base <ref> [--head <ref>]` on security-relevant diffs/files. Check loading/error/denied/retry states, fail-closed locks, and whether UI is wrongly treated as enforcement. For applicable scope, map findings to the shared OWASP Top 10:2025 risk lens and record selected ASVS v5.0.0 requirements or `not applicable`. Report file:line evidence, user impact, confidence and proposed remediation. This route is read-only: only apply an exact authorized fix; otherwise do not change project code.
