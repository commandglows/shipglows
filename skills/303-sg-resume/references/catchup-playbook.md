---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-26"
status: active
source_skill: 303-sg-resume
scope: thread-live-catchup
owner: Diane
confidence: high
risk_level: low
security_impact: none
docs_impact: yes
linked_systems:
  - skills/303-sg-resume/SKILL.md
  - skills/references/expert-mode-aliases.md
  - skills/references/entrypoint-routing.md
  - skills/706-continue/SKILL.md
depends_on: []
supersedes: []
evidence:
  - "Operator choice 2026-12-26: single-thread main-first live thread catch-up with human-gated cleanup and closure."
next_review: "2027-03-26"
next_step: "none"
---

# Live Thread Catch-Up Playbook (`point` / `catchup`)

## Trigger And Boundary

Load this playbook only when `303-sg-resume` runs in `point` or `catchup` mode (`shipglows point`, `shipglows catchup`, `303-sg-resume point`, `303-sg-resume catchup`, or natural-language « faire le point », « fais le point », « catch up », « rattrape-moi », « où en est ce fil par rapport au repo »).

Never load this playbook for default, `court`, or `ultra-court` instant recaps. Those modes stay strictly visible-conversation-only with zero commands or file reads.

This mode is read-only by default and tailored to a single active thread on `main` without assuming worktrees or pull requests exist.

## Step 1 — Read-Only Reality Check (`main`-first, no worktrees assumed)

- Under `#nolocal`: run zero shell, Git, or registry commands. Fall back transparently to the visible-thread recap and explicitly state that live repository checks were skipped under `#nolocal`.
- Otherwise inspect only focused, read-only state:
  - current branch (`git branch --show-current`) and working-tree status (`git status --short`);
  - recent history (`git log -n 10 --oneline`) and ahead/behind count against the configured upstream when present (never run `fetch`, `pull`, `rebase`, `reset`, or force-push automatically);
  - if the thread clearly targets a specific `shipglows_data/workflow/TASKS.md` entry, spec, or bug artifact, read only that target to check whether it moved, changed scope, or closed elsewhere;
  - if a feature branch or PR happens to exist for this thread, inspect its state read-only without assuming worktrees or PRs exist;
  - if this thread started managed DevServer sessions or background tasks, inspect only their recorded handles or DevServer registry status read-only.
- Preserve `verified`, `unverified`, and `unknown` evidence states separately. Never infer completion from prose alone.

## Step 2 — Relevance Verdict

- Choose `Obsolète / Déjà réglé (à ranger)` only when durable evidence clearly shows the original goal already landed on `main`, was closed or superseded, or no longer matters.
- Choose `Utile (à continuer)` whenever the goal still holds, implementation/verification/commit work remains open, or dropping is a borderline call.

## Step 3 — 15-Second Plain-Language Report

Respond in the user's active language (plain French by default), following `reporting-contract.md`. Keep it scannable in 15 seconds — no commit-log dumps and no diff play-by-play:

- **Pourquoi ce fil existe** : one short sentence on the original problem and whether it still matters.
- **Où on en est (vs état réel)** : what changed in the repository or project since, what is already committed or built, and any local dirty edits or active sessions tied to this thread.
- **Ce qu'il reste** : 1 to 3 concrete bullet points maximum (real blockers or remaining work), or « Rien — déjà réglé / obsolète ».
- **Prochaine étape recommandée** : one single concrete action or decision recommended first.

## Step 4 — Safe Cleanup And Closure Proposal (Human-Gated)

- When the verdict is `Obsolète / Déjà réglé (à ranger)`:
  - Ask for one explicit confirmation (using the host's single integrated choice prompt when available, otherwise one concise question) covering only applicable safe actions:
    - stopping only recorded DevServer sessions or background tasks started by this thread — strictly by recorded handle or session ID, never by port, process name, or wildcard, and never stopping shared services;
    - archiving/settling the thread (`t3_thread_organize` settle when running in T3 Code).
  - Wait for explicit confirmation before executing cleanup or settling, unless the operator explicitly opted in within the same prompt (for example « fais le point et range si obsolète » or « catch up and settle if done »).
  - On any failure or blocker during cleanup or settling, report the exact blocker and leave the thread unsettled.
  - Always leave user-owned dirty files, untracked files, shared data, and external or teammate PRs untouched, and note them explicitly when present.
- When the verdict is `Utile (à continuer)`:
  - Leave the thread open and unsettled.
  - If the operator confirms resuming work, hand off to `706-continue` (or the resolved owner skill). Never start implementation, mutate trackers or specs, or rewrite Git history from this mode.
