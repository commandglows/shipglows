---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 705-sg-conversation-audit
scope: conversation-audit-workflow
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/705-sg-conversation-audit/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "B4 compaction 2026-12-04: detailed procedure moved verbatim from SKILL.md; SKILL.md keeps the guardrails and pointers."
next_step: "/103-sg-verify skill body compaction"
---

# Conversation Audit Workflow

## Canonical Workflow

1. Resolve target transcript set:
   - explicit `path` argument,
   - `claude` session JSONL or project directory,
   - `latest`,
   - or default latest-in-folder.
3. Derive a cleaned classifier input that removes obvious terminal chrome, command output, diffs, JSON payloads, and long log/search noise while preserving user/agent turns.
4. Classify the cleaned view with deterministic categories (below), while keeping raw unsafe detection tied to the original transcript.
6. Write report to `$SHIPGLOWS_ROOT/shipglows_data/workflow/conversation-audits/<slug>.md` using template `templates/conversation_audit.md`.
8. Print top findings + evidence summary + routing recommendation + any automatic skill-contract audit result.

## Claude Project Audit Command

A project directory resolves to its newest top-level session JSONL (default: the current checkout's project directory).

  ```bash
  python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/shipglows_conversation_audit.py" ~/.claude/projects/<project>
  ```

## Skill-Contract Audit Routes

Preferred route:

```text
$900-shipglows-core audit local ShipGlows skills for the skill-contract gap found in this conversation
```

If the skill is not available in the current session but the local ShipGlows source exists, run the versioned audit tool directly:

```bash
python3 "${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/tools/audit_shipglows_skills.py"
```

When a conversation finding names specific owner skills, map the ShipGlows Core follow-up to those files first, then broaden to all local skills only if the owner skill is ambiguous.
