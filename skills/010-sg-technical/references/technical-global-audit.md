---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-08-03"
updated: "2026-12-19"
status: active
source_skill: 010-sg-technical
scope: technical-global-audit
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: [skills/010-sg-technical/SKILL.md, skills/references/code-antipattern-audit-playbook.md, tools/code_antipattern_probe.py, tools/security_pattern_probe.py, tools/shipglows_product_audit.py]
depends_on: []
supersedes: []
evidence: ["Global aggregation route extracted from audit playbook.", "Operator selection 2026-12-02: roll up cross-project churn hotspots, duplicate patterns, AI guardrail / low-evidence findings, and Anti-Pattern & Risk Gate verdicts across projects."]
next_step: "/103-sg-verify compact monolithic skill references"
---

# Technical Global Audit

Discover code-applicable projects, ask the operator to select scope when needed, and run the project audit contract independently for each selected project (including read-only `tools/security_pattern_probe.py scan`). Each sub-audit is read-only except for authorized operational records. Aggregate scores, cross-project patterns, severity, cross-project churn × complexity hotspots, triaged duplicate patterns, AI guardrail / low-evidence findings, `Anti-Pattern & Risk Gate` verdicts, cross-project security patterns (shared-package blast radius e.g. `shipglows-app-engine`, CI secret/SSH key scoping across repos, unpinned MCP runners, fleet-wide GitLeaks and dependency release-age cooldown posture), `OWASP Security Gate` summaries, fleet-wide product lifecycle health and site-to-app parity (`shipglows-product-audit portfolio --workspace <dir>`, read-only), and evidence limits; never infer a fix authorization from the aggregate.
