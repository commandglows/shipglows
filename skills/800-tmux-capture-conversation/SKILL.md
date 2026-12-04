---
name: 800-tmux-capture-conversation
description: "Capture the active Claude Code, Codex, KiloCode, or tmux conversation as project-local Markdown."
argument-hint: "[optional: --dry-run or Linux tmux tab]"
---

# tmux Capture Conversation

## Canonical Paths

Before resolving ShipGlows-owned files, load `$SHIPGLOWS_ROOT/skills/references/canonical-paths.md` (`$SHIPGLOWS_ROOT` defaults to `$HOME/.shipglows/runtime`) if present. Resolve this skill's script from `$SHIPGLOWS_ROOT/skills/800-tmux-capture-conversation/scripts/`.

## Chantier Tracking

Trace category: `non-applicable`.
Process role: `helper`.

This skill captures a local terminal transcript and does not write to chantier specs. If invoked inside a spec-first flow, do not modify `Skill Run History`; use a `(local)` chantier header only when the flow's report contract requires one.

## Core Rule

Default to the current tmux pane when the user does not provide a tab/window number.

This skill answers which active Claude Code, Codex or KiloCode session, or tmux pane, should be exported to a Markdown transcript and which project owns it.

It owns faithful transcript export only: exact active-session selection, project-root resolution, privacy boundaries, and deterministic Markdown capture through the bundled adapters.

Keep the boundary explicit:
- stay here when the user wants to export a tmux conversation into a Markdown transcript
- hand off to `801-clean-conversation-transcript` after capture when the user wants the transcript cleaned for readability
- hand off to `007-sg-content repurpose <source>` only when the user explicitly wants the captured transcript turned into downstream content

`800-tmux-capture-conversation` does not clean transcript content beyond capture planning, does not rewrite the exported conversation for readability, and does not become a content strategy skill.

## Runtime Selection

Capture the active conversation into `<git-root>/shipglows_data/workflow/conversations/` without asking for a title or destination. Include only visible user and assistant message text. Exclude instructions, tool calls and results, reasoning, and other internal runtime data.

- In Claude Code, require the exact `CLAUDE_CODE_SESSION_ID` and run `scripts/capture_claude_conversation.py`. It keeps main-thread user prompts and assistant text only; tool calls/results, thinking, attachments, meta entries, subagent sidechains and harness-injected blocks (`<system-reminder>` etc.) are dropped. The journal format is locally verified, not a public Claude Code API; unknown formats fail closed.

- On Windows Codex, require the exact `CODEX_THREAD_ID` and run `scripts/capture_codex_conversation.py`. The journal format is locally verified, not a public Codex API; unknown or ambiguous visible-message formats fail closed.

- In KiloCode, invoke the installed `shipglows_capture_conversation` plugin tool. Never choose a session by recency or read `kilo.db` directly.

- In Linux tmux, retain the existing pane, scrollback, tab, title, and destination behavior below.

Claude Code, Codex and KiloCode exports are intentionally unredacted. Keep them local until a separate review authorizes publication.

Ask for a tab/window number only when the user wants to capture a different tab and has not identified which one.

Resolution details: `references/runtime-adapters.md#claude-code-journal-resolution`, `references/runtime-adapters.md#codex-journal-resolution`, `references/runtime-adapters.md#kilocode-session-validation`; tab ordinals: `references/tmux-capture-procedure.md#tmux-tab-resolution`.

## Naming And Destination Rules

Title inference and destination priority: `references/tmux-capture-procedure.md#naming-and-destination-rules`.

- `000-shipglows`: route inferred destination to `shipglows_data/workflow/conversations/` under governance root. Keep this output private to the chantier workflow (no publication).
- `docs`: deprecated preset alias that routes to the project-local canonical `shipglows_data/workflow/conversations/` directory.

Use `--preset shipglows` or pass `000-shipglows` as the first positional preset for the ShipGlows-owned root.

The `000-shipglows` preset is a protected ShipGlows-owned evidence route. It must resolve to `${SHIPGLOWS_ROOT:-$HOME/.shipglows/runtime}/shipglows_data/workflow/conversations/`, not to the current project's governance root. If an explicit `--destination` for the `000-shipglows` preset points outside that directory, including a relative `shipglows_data/workflow/conversations/...` path from a product repo, the script must fail before writing.

## Workflow

For Claude Code, Codex or KiloCode, use the exact active session supplied by the runtime and write directly to its owning Git repository's canonical conversation directory. Use `--dry-run` only when diagnosis is requested; it must not print message bodies or create files.

For tmux, follow `references/tmux-capture-procedure.md#tmux-workflow`.

Confirm before writing unless the user already explicitly approved the inferred destination in the current request.

## Final Report

Report the final Markdown path, mention the tmux target that was captured, and relay the printed Neovim command so the user can open the file from its parent directory.

## Script

Use `scripts/capture_tmux_conversation.sh` for the deterministic export.

Recipes, arguments and the output of an interactive run: `references/tmux-capture-procedure.md#script-recipes`, `references/tmux-capture-procedure.md#arguments`, `references/tmux-capture-procedure.md#interactive-confirmation-and-output`.

- `--yes`: skip the script's interactive confirmation. Use only after the user has approved the title and destination in chat or supplied them explicitly with clear approval.
