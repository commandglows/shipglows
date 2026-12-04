---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 800-tmux-capture-conversation
scope: tmux-capture-runtime-adapters
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/800-tmux-capture-conversation/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "B4 compaction 2026-12-04: detailed procedure moved verbatim from SKILL.md; SKILL.md keeps the guardrails and pointers."
next_step: "/103-sg-verify skill body compaction"
---

# tmux Capture Runtime Adapters

Read a runtime section only when its adapter is the active one; SKILL.md keeps the selection and the privacy filter.

## Claude Code Journal Resolution

It resolves the one matching top-level journal `~/.claude/projects/<project>/<session-id>.jsonl` (`CLAUDE_CONFIG_DIR` overrides `~/.claude`) and uses its recorded `cwd` to find the owning Git root.

## Codex Journal Resolution

It resolves one matching local journal and uses its session working directory to find the owning Git root.

## KiloCode Session Validation

It passes the active session ID, directory, and worktree to `scripts/capture_kilo_conversation.py`, which validates those values against `kilo export`.
