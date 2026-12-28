---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.12.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-28"
status: active
source_skill: 010-sg-technical
scope: technical-audit-protocol
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: [skills/010-sg-technical/SKILL.md, skills/references/clean-code-quality-contract.md, skills/references/code-antipattern-audit-playbook.md, skills/references/code-and-test-tidy-playbook.md, skills/references/adversarial-code-review-playbook.md, skills/references/dead-code-obsolescence-audit.md, skills/references/owasp-application-security-awareness.md, skills/references/threat-modeling-and-resilience-playbook.md, skills/references/auth-rls-sessions-isolation-playbook.md, skills/references/web-defense-and-extensions-playbook.md, skills/references/secrets-crypto-windows-audit-playbook.md, skills/references/executable-invariants-and-property-testing.md, skills/references/sla-slo-sli-quality-gates.md, skills/references/zone-memory-and-impact-gate.md, tools/code_antipattern_probe.py, tools/security_pattern_probe.py, tools/zone_memory.py]
depends_on: []
supersedes: []
evidence: ["Common doctrine, reporting and traffic-first tracking extracted from audit playbook.", "User decision 2026-08-07: technical code audits must apply the pragmatic Clean Code quality contract.", "User decision 2026-08-07: technical security audits use OWASP Top 10:2025 awareness and selected ASVS v5.0.0 controls.", "Operator approval 2026-09-01: project code audits require an explicit dead/obsolete-code coverage verdict grounded in application reachability rather than the ShipGlows activation graph.", "Operator request 2026-12-02: technical code audits apply deterministic CRAP/change-risk, unweighted structural-signal, and triaged duplication anti-pattern detection.", "Operator approval 2026-12-02: wire Git churn x complexity hotspots, AI false-guardrail checks, and tools/code_antipattern_probe.py into code audit protocol."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Technical Audit Protocol

Start with actor, user outcome, observable success, linked systems, invariants, and trust boundaries. Reconstruct a user story only when absent and label it inferred. Treat bypass, replay, stale state, partial failure, unauthorized actors, abuse, and product incoherence as first-class findings.

Report Business metadata versions for business, brand and guideline contracts. Missing, stale, draft, low-confidence or unversioned material caps confidence; it cannot support an A for User Story Fit, Workflow Integrity, or Security.

Audit is read-only unless exact fix scope is authorized explicitly or an active lifecycle contract grants it. Findings otherwise contain evidence, impact, findings and the proposed remediation only, proof gaps and a `Chantier potentiel` decision. Before reporting or recording a P1/P2 finding, apply `skills/references/bug-validation-gate.md` (`PASS`, `KILL`, `CHAIN-REQUIRED`, `DOWNGRADE`). Before any tracker write, load operational-record format, re-read the target immediately before a minimal change, and stop if the anchor remains ambiguous. Preserve traffic-first records and redact secrets, credentials, cookies, private payloads, customer data and raw logs.

For authored code, apply `skills/references/clean-code-quality-contract.md` and report a proportional `Clean Code Gate`. Findings must identify concrete maintenance or correctness impact; preferences without evidence are not defects.

For project or global authored-code scope, apply `skills/references/dead-code-obsolescence-audit.md` and report its separate coverage verdict. Apply it to narrower scopes when unused, unreachable, obsolete, legacy, compatibility, deprecation, or cleanup concerns are explicit. Governed contexts orient discovery, while a separately derived application reachability graph and language-native evidence establish reachability; the ShipGlows skill/resource activation graph is never application-code proof.

For project or global authored-code scope—and for narrower file, directory, diff, or PR audits naming complexity, duplication, maintainability, change-risk, CRAP, or anti-pattern concerns—apply `skills/references/code-antipattern-audit-playbook.md` and report an `Anti-Pattern & Risk Gate`. Use the zero-dependency local probe `tools/code_antipattern_probe.py` alongside declared ecosystem analyzers when available: keep the six structural signals unweighted, prefer delta/regression checks over composite scores, prioritize Git churn × complexity hotspots, check AI false-guardrails and low-evidence signals (`cosmetic_tests`, `silent_fallbacks`, `premature_abstractions`, `unsafe_type_bypasses`, `module_mocking`, `quadratic_accumulators`, `flaky_timer_tests`, `type_redundant_tests`, `disabled_or_focused_tests`, `ai_code_slop`), never fabricate CRAP without coverage or install missing scanners, and run 3-question semantic triage before proposing duplicate merges. For explicit code-cleanup or test-suite pruning requests, conditionally load `skills/references/code-and-test-tidy-playbook.md`, enforce the Hard Protection List and 4-outcome triage (`keep`/`merge`/`stabilize`/`delete`), and emit a `Code & Test Tidy Gate`. For explicit adversarial code, commit, commit-batch, or PR reviews (`sg-engineering review` or `shipglows review`/`revue`), also load `skills/references/adversarial-code-review-playbook.md`, run `python "<shipglows-root>/tools/zone_memory.py" --project-root "<project-root>" check --path "<target>" --json` (`skills/references/zone-memory-and-impact-gate.md`), keep the `Dismissed / Écarté` ledger visible (`Dismissed: none` when empty), and report an `Adversarial Review Gate`.

For applicable security scope, apply `skills/references/owasp-application-security-awareness.md` (which conditionally loads the stack vulnerability-class checklist; for targeted depth load `threat-modeling-and-resilience-playbook.md`, `auth-rls-sessions-isolation-playbook.md`, `web-defense-and-extensions-playbook.md`, or `secrets-crypto-windows-audit-playbook.md`) and run read-only `tools/security_pattern_probe.py` (`scan` for project/global audits, `diff --base <ref> [--head <ref>]` for file/diff/PR audits) without installing external scanners; report an `OWASP Security Gate`, map findings to relevant Top 10:2025 categories, selected ASVS v5.0.0 requirements, evidence, and residual owner route. Do not claim full OWASP coverage from static evidence or a clean probe/scanner alone. In Claude Code, findings from the built-in `/security-review` command (diff scope only) are candidate evidence for this gate: verify each against the code before reporting it, and still audit the requested scope beyond the diff.

For authored code with critical domain, state, ledger, parser, or concurrency invariants, apply `skills/references/executable-invariants-and-property-testing.md` and report an `Invariant & Property Gate` (protected laws never weakened, proportional property/oracle checks with pinned seed replay, explicit checked-vs-unchecked proof boundary). When latency, load, error-rate, availability, or Dev-severity commitments apply, apply `skills/references/sla-slo-sli-quality-gates.md` and report a `Service-Level Quality Gate` (SLI/SLO/SLA separation, `p95`/`p99`, median of `>=3` comparable runs, never inventing contractual SLAs).
