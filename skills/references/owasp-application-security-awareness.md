---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.4.0"
project: ShipGlows
created: "2026-08-07"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: owasp-application-security-awareness
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/004-sg-deploy/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/100-sg-spec/SKILL.md
  - skills/101-sg-ready/SKILL.md
  - skills/102-sg-start/SKILL.md
  - skills/103-sg-verify/SKILL.md
  - skills/106-sg-fix/SKILL.md
  - skills/400-sg-audit/SKILL.md
  - skills/references/owasp-stack-vulnerability-class-checklist.md
  - skills/references/adversarial-code-review-playbook.md
  - skills/references/threat-modeling-and-resilience-playbook.md
  - skills/references/auth-rls-sessions-isolation-playbook.md
  - skills/references/web-defense-and-extensions-playbook.md
  - skills/references/secrets-crypto-windows-audit-playbook.md
  - skills/references/ai-llm-agent-engineering-playbook.md
  - skills/002-sg-maintain/references/maintenance-playbooks.md
  - tools/security_pattern_probe.py
depends_on:
  - artifact: "skills/references/documentation-freshness-gate.md"
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "OWASP Top 10:2025 official release: https://owasp.org/Top10/"
  - "OWASP ASVS 5.0.0 official project page: https://owasp.org/www-project-application-security-verification-standard/"
  - "User decision 2026-08-07: integrate OWASP awareness and verifiable security gates across ShipGlows skills."
  - "Operator approval 2026-12-03: conditional per-class defensive checklist for supported stacks (shipglows_data/workflow/specs/owasp-stack-vulnerability-class-checklist.md)."
  - "Hardening 2026-12-06: wired adversarial reviews, local MCP/CLI-OAuth/shared-package coverage, and deterministic tools/security_pattern_probe.py supporting scans into the OWASP gate."
  - "Hardening 2026-12-06 (SkillSpector-inspired): upgraded tools/security_pattern_probe.py to schema 1.1 (19 classes, fail-closed completeness ledger with --fail-on-incomplete, scope-local flow/taint, and fingerprint-bound [fp:<hash>] / --baseline suppressions)."
  - "Hardening 2026-12-07: wired 3-tier mechanical secret/isolation gates (`tools/pre_commit_security_gate.py`, `tools/pre_push_gate.py`, `tools/security_pattern_probe.py bundle-scan`), BYOK server-only encryption rules, and `templates/two_account_isolation_test_playbook.md`."
next_review: "2027-02-07"
next_step: "/103-sg-verify owasp-application-security-awareness"
---

# OWASP Application Security Awareness

## Purpose And Limits

Use OWASP Top 10:2025 as the shared awareness taxonomy for web application risk. It is a risk lens, not a claim of compliance, a complete threat model, or proof that a tool scan found every weakness.

Use OWASP ASVS v5.0.0 for selected, verifiable application-security requirements. When a report cites an ASVS requirement, retain its versioned form (`v5.0.0-<chapter>.<section>.<requirement>`). Do not claim that all of OWASP or all of ASVS is covered unless the evidence actually supports that statement.

For AI/LLM-specific application risk, load `skills/references/ai-llm-agent-engineering-playbook.md` (OWASP LLM Top 10:2025, trust separation, EU AI Act & ZDR/router privacy) in addition to this reference; the web Top 10 does not replace it. For deep security reviews, load only the matching shared leaf: `threat-modeling-and-resilience-playbook.md`, `auth-rls-sessions-isolation-playbook.md`, `web-defense-and-extensions-playbook.md`, or `secrets-crypto-windows-audit-playbook.md`.

## Top 10:2025 Risk Lens

Assess only categories relevant to the changed or audited surface:

- **A01 Broken Access Control:** server-side authorization, tenant/resource ownership, least privilege, admin paths, IDOR, and UI-versus-enforcement gaps.
- **A02 Security Misconfiguration:** deployment defaults, headers, CORS/cookies, debug surfaces, cloud/storage exposure, secrets, and unsafe environment configuration.
- **A03 Software Supply Chain Failures:** dependencies, lockfiles, registries, build/release provenance, CI actions, third-party scripts, and abandoned packages.
- **A04 Cryptographic Failures:** transport, secret/key handling, storage, password protection, randomness, and use of proven primitives.
- **A05 Injection:** untrusted input into queries, commands, HTML, URLs, templates, paths, prompts, files, or provider calls; use validation and contextual encoding/parameterization.
- **A06 Insecure Design:** missing abuse cases, unsafe workflows, bypass/replay/duplicate handling, missing rate/cost limits, and unaddressed trust assumptions.
- **A07 Authentication Failures:** identity lifecycle, session/token handling, MFA/recovery, credential handling, brute force, and login/OAuth/callback paths.
- **A08 Software or Data Integrity Failures:** untrusted updates, deserialization, webhooks, CI/CD artifacts, signatures, idempotency, integrity checks, and protected state transitions.
- **A09 Security Logging and Alerting Failures:** security-relevant events, actionable/redacted diagnostics, alert ownership, detection gaps, and incident evidence.
- **A10 Mishandling of Exceptional Conditions:** fail-open paths, swallowed errors, unsafe fallback, timeout/cancellation/retry behavior, partial failure, cleanup, and recovery.

## Applicability And Evidence

Load this reference for code, specifications, fixes, audits, verification, or releases touching an internet-facing or privileged surface: authentication, authorization, sensitive data, APIs, webhooks, files, uploads, HTML/Markdown, payments, admin, secrets, integrations, automations, CI/CD, cloud/deploy configuration, or security-sensitive failures.

For a dedicated security audit or adversarial review touching security-relevant surfaces (`adversarial-code-review-playbook.md`), or the security-proof step of a verification of a changed security-relevant surface, built on a supported ShipGlows stack (Astro/Vercel, Flutter, Convex, Clerk, Python, WXT extensions, Obsidian plugins, Tauri, Supabase client exception, GitHub Actions, local MCP servers, CLI helpers, and shared packages), also load `owasp-stack-vulnerability-class-checklist.md` and apply only its matching classes inside the gate below; do not load it for spec drafting, readiness, or not-applicable runs.

Pair that checklist with read-only `tools/security_pattern_probe.py` (`scan`, `diff --base <ref> [--head <ref>]`, and `bundle-scan --auto` on existing built client artifacts; schema `1.1`, fail-closed `completeness` / `--fail-on-incomplete`, code-bound `[fp:<hash>]` / `--baseline` suppressions), the prefixed ID/secret convention (`ids-and-secrets-convention.md`), and the Tier 1/2 Git gates (`tools/pre_commit_security_gate.py`, `tools/pre_push_gate.py`) inside the `OWASP Security Gate`. Never ship encryption keys or BYOK decryption to clients (encrypt user keys server-side with tenant AAD and key versioning). Require `templates/two_account_isolation_test_playbook.md` behavioral proof on private resource-by-id APIs; a partial or clean probe never substitutes for runtime authz proof.

For a branch-free local change with no security-relevant surface, record `OWASP: not applicable — <reason>` rather than manufacturing a review.

For every applicable run, retain a compact `OWASP Security Gate`:

`Top 10 categories considered · trust/data boundaries · selected ASVS v5.0.0 requirements or not applicable · proof/evidence · residual gap and owner`

Escalate to a ready spec, security owner, or current official guidance when the risk model, authorization policy, cryptographic choice, external trust boundary, or incident-recovery behavior is unresolved. A green build, lint pass, dependency scan, or static review alone is supporting evidence, not complete security proof.
