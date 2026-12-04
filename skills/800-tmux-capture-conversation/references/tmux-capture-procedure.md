---
artifact: skill_reference
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-04"
updated: "2026-12-04"
status: active
source_skill: 800-tmux-capture-conversation
scope: tmux-capture-procedure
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

# tmux Capture Procedure

Detailed procedure for `800-tmux-capture-conversation`. SKILL.md keeps the routing, privacy, destination-protection and consent rules.

## Naming And Destination Rules

Do not accept the tmux window name as the final title when it is generic (`node`, `bash`, `zsh`, `claude`, `codex`, `nvim`, etc.) and transcript content gives a better subject. Infer a human title from the captured conversation first, for example `Conversation 001-sg-build - architecture des skills`, not `Conversation tmux - panneau courant - node`.

### Presets and destination priority

When no destination is supplied, prefer the project that the captured conversation is about, not the shell's incidental current directory. Use this priority:

1. User-supplied destination.
2. Project root inferred from absolute paths visible in the transcript, such as `/home/ubuntu/shipglows/skills/...`.
3. Git project root of the command working directory.
4. Current working directory only when no project root can be identified.

For `docs` or no preset:

- project-root destinations write under `<project-root>/shipglows_data/workflow/conversations/` by default.
- if that directory does not exist, create it.
- write directly under `$HOME` only when the transcript has no identifiable project and the command was actually run from `$HOME`.

For `000-shipglows` preset, resolve `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}` and write under `$SHIPGLOWS_ROOT/shipglows_data/workflow/conversations/`.

`--destination` overrides preset inference only when it stays valid for that preset. For `000-shipglows`, explicit destinations outside `$SHIPGLOWS_ROOT/shipglows_data/workflow/conversations/` are blocked.

## Confirmation Prompt

The confirmation prompt must include the inferred title and full destination. It should also surface enough capture context to catch the wrong pane early, especially capture mode plus the first/last detected prompts when available. If any of that looks generic, stale, or misplaced, fix it before asking the user to approve.

## tmux Workflow

For tmux, continue with the existing steps:

1. Extract the tab number from the request when present. If absent, plan to capture the current tmux pane.
2. Infer missing values:
   - title: use the user's requested title when present; otherwise infer a concise transcript title from captured conversation content, falling back to tmux window metadata only when the content has no usable subject.
   - destination: use the user's path when present; otherwise infer the project root from transcript paths or the command working directory and write to `shipglows_data/workflow/conversations/<title-slug>-YYYYMMDD-HHMMSS.md`.
3. Confirm before writing unless the user already explicitly approved the inferred destination in the current request.
   - Tell the user the chosen title and destination.
   - Surface the capture mode and the first/last detected prompts when available so the operator can sanity-check the pane.
   - Ask whether it is OK.
   - Accept a replacement destination path as the answer and use that path instead.
4. Run the bundled script after confirmation.

## tmux Tab Resolution

When a tab number is provided, interpret it as a 1-based ordinal in the tmux window list. In a zero-based tmux session, tab 2 resolves to window index `:1`, matching `tmux capture-pane -t :1 -p -S -`; in a one-based tmux session, tab 2 resolves to `:2`.

## tmux Capture Mechanics

The bundled script captures tmux scrollback with wrapped-line joining and can prefer the alternate screen when it contains a richer conversation transcript than normal scrollback.

Use the legacy `docs` alias for intentionally project-local conversation notes; it still writes under the project's canonical workflow corpus.

The legacy `docs` alias remains accepted only for compatibility and never creates a root `docs/` directory.

## Script Recipes

Claude Code session (Windows or any OS):

```bash
SHIPGLOWS_ROOT="${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}"
python3 "$SHIPGLOWS_ROOT/skills/800-tmux-capture-conversation/scripts/capture_claude_conversation.py" [--dry-run]
```

Preview inferred values without writing:

```bash
SHIPGLOWS_ROOT="${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}"
"$SHIPGLOWS_ROOT/skills/800-tmux-capture-conversation/scripts/capture_tmux_conversation.sh" --dry-run
```

Capture the current pane after confirmation:

```bash
SHIPGLOWS_ROOT="${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}"
"$SHIPGLOWS_ROOT/skills/800-tmux-capture-conversation/scripts/capture_tmux_conversation.sh" --title "Conversation Codex" --destination ./conversation-codex.md --yes
```

Capture another tab after confirmation:

```bash
SHIPGLOWS_ROOT="${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}"
"$SHIPGLOWS_ROOT/skills/800-tmux-capture-conversation/scripts/capture_tmux_conversation.sh" --tab 2 --title "Conversation Codex" --destination ./conversation-codex.md --yes
```

## Arguments

Arguments:

- `--tab N`: optional user-facing 1-based tab ordinal. Omit to capture the current pane.
- `--title TEXT`: optional Markdown title.
- `--destination PATH`: optional file path or directory. Directories receive an inferred filename. Paths without `.md` get `.md`.
- `--session NAME`: optional tmux session. Omit to use the current session, or the only available session when outside tmux.
- `--dry-run`: show the inferred capture plan without writing.
- `--yes`: skip the script's interactive confirmation. Use only after the user has approved the title and destination in chat or supplied them explicitly with clear approval.

## Interactive Confirmation And Output

If running interactively without `--yes`, the script asks for confirmation. Press Enter to accept, type a new destination to change it, or type `q`/`no` to abort.

After writing the file, the script prints:

```text
Open with Neovim: cd /path/to/output-dir && nvim output-file.md
```
