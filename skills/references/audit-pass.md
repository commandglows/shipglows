---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-26"
status: active
source_skill: 400-sg-audit
scope: project-audit-pass
owner: Diane
confidence: high
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/audit_pass.py
  - skills/references/reporting-contract.md
depends_on:
  - artifact: "skills/references/operational-record-format.md"
    artifact_version: "1.3.0"
    required_status: active
supersedes: []
evidence: ["2026-12-26: operator requested consistent indexing across direct audit skills."]
next_review: "2027-03-26"
next_step: none
---

# Project audit pass

Under `skills/references/operational-record-format.md`, before the final report, every direct audit owner follows this gate, including specialist, maintenance and global audits, even without findings. The operator-requested project audit includes one local index entry per reviewed domain and surface. The audited product stays read-only. This narrow approval covers no tasks, fixes, commits, external writes or other trackers.

- Only the consolidating owner records each selected project after evidence review. Workers return coverage and gaps. No entry for skipped or unexamined targets, help, a routine check, monitoring, conversation analysis or internal skill maintenance. Explicit read-only/no-write instructions and restricted workspaces always win. Report an unrecorded result honestly.
- App-launched audits use the runner verdict only. Include coverage and remaining checks. Blitz uses its own handoff-backed audit-pass. Never double-write either path. For a direct audit use only the command below, replacing any manual audit-log step. Never mirror the row at the repository root.
- Select actual domain IDs from `skills/references/audit-cadence-matrix.json` using `skills/references/health-dimensions.json`. Split security, code and reliability by what was checked. Use `unclassified` for an unmapped project audit: preserve history without moving an unrelated deadline. Keep workflow-tidy and shared-engines with their existing owners and do not duplicate their records.
- Run `python3 "$SHIPGLOWS_ROOT/tools/audit_pass.py" --root <project-git-root> --skill <owner-directory-name> --run-id <unique-run-slug> --surface <stable-surface-slug> --domain <id> --scope "<examined scope>" --issues "<count or short summary>" --coverage partial --result unknown --remaining "<missing checks>"`. Use lowercase slugs, short redacted plain text, no record delimiters. Reuse the run ID on retries, never for a new pass.
- A file, journey, narrow recheck, incomplete surface or missing proof stays partial. Report real warning or critical findings even on partial passes. Only verified whole-domain coverage replaces the last three options with `--coverage complete --verified --result healthy|warning|critical`. Include `--resolves <partial-id>` per same-day gap actually covered. Use `--next-due YYYY-MM-DD` only for a complete review with a project override, `--trigger "<event>"` if applicable.
- Require success and the returned ID after locked read-back of `shipglows_data/workflow/AUDIT_LOG.md`. A conflict, rejected input or missing tool leaves indexing unconfirmed. Fix invalid inputs within scope, never silently skip or manually duplicate the entry. Report remaining gaps. Never claim an index update from a report alone.
