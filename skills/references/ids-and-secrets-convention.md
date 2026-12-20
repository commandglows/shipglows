---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-20"
updated: "2026-12-20"
status: active
source_skill: 900-shipglows-core
scope: ids-and-secrets-convention
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - cli/contract/redaction.py
  - tools/pre_commit_security_gate.py
  - tools/security_pattern_probe.py
  - skills/references/clean-code-quality-contract.md
  - skills/references/owasp-application-security-awareness.md
depends_on: []
supersedes: []
evidence:
  - "Axis 3 alignment (2026-12-20): prefixed entity IDs complement ID-TECHNICAL-INSTANCE while sg_* secret/webhook prefixes are mechanically coupled to redaction.py, pre_commit_security_gate.py, and security_pattern_probe.py."
next_review: "2027-06-20"
next_step: none
---

# Prefixed Entity IDs And Secret Prefixes Convention

Short reference coupling human-readable technical instance IDs and scannable secret prefixes across ShipGlows code, logs, and mechanical gates. Complements `ID-TECHNICAL-INSTANCE` in `clean-code-quality-contract.md` without altering external or vendor ID formats.

## Prefixed Entity IDs

Use `<prefix>_<ulid|base62|hex>` for newly created technical instance IDs when log readability or type-safety at boundaries helps. Keep IDs immutable once persisted, and never confuse an entity ID with a credential.

| Prefix | Entity |
| --- | --- |
| `usr_` | User account |
| `org_` | Organization / tenant |
| `proj_` | Project or workspace |
| `task_` | Tracked task |
| `job_` | Background / async job |
| `fb_` | Feedback entry |
| `wfr_` | Resumable workflow run |
| `evt_` | Domain or webhook event |
| `doc_` | Document / artifact instance |
| `key_` | Public key record ID (never raw secret material) |

## Prefixed Secrets And Webhooks

Use an explicit environment/purpose prefix followed by at least 16 high-entropy characters (`[A-Za-z0-9_-]{16,}`):

| Prefix | Purpose |
| --- | --- |
| `sg_live_` | Production API key / bearer token |
| `sg_test_` | Non-production test API key |
| `sg_hook_` | Webhook signing secret |
| `sg_pat_` | Personal access token |
| `sg_sec_` | Internal shared / encryption-derived secret |

## Mechanical Coupling And Rules

- The `sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}` pattern is enforced in `cli/contract/redaction.py`, `tools/pre_commit_security_gate.py` (`LIVE_TOKEN_PREFIX_RE`), and inherited by `tools/security_pattern_probe.py`.
- Keep entity IDs outside secret prefixes so logs, traces, and envelopes preserve diagnostic traceability while secrets are redacted automatically.
- Never log, commit, or expose secret-prefixed values in client bundles; validate expected ID prefix at trust boundaries (authorization still requires server-side ownership checks).
- When adding a new secret prefix, update `redaction.py`, `pre_commit_security_gate.py`, and their unit tests in the same commit.
