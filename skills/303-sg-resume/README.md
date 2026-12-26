# 303-sg-resume

> Summarize the current thread fast, or run a read-only live repo catch-up (`point` / `catchup`) before continuing or closing.

## What It Does

`303-sg-resume` has two modes:

- **Instant recap** (`default`, `court`, `ultra-court`): summarizes the visible conversation only. It lists the main completed, in-progress, or planned items, notes visible commits, and gives a closure verdict.
- **Live catch-up** (`point`, `catchup`, `shipglows point`, `shipglows catchup`, « faire le point »): cross-checks the thread against real repository state (`main`-first, no worktrees assumed), reports whether the work is still useful or already settled in a 15-second summary, and proposes cleanup/archival only after explicit human confirmation.

For solo founders juggling threads or returning after a pause, this avoids lost loose ends and wasted work on already-solved topics.

## Who It's For

- Founders juggling multiple parallel threads
- Developers returning to a conversation after context switching
- Anyone who wants a quick closure check before ending a session

## When To Use It

- at the end of a work session
- when you are unsure what this thread actually accomplished
- before closing a chat and moving to a fresh one

## What You Give It

- the current conversation thread
- optionally, a shorter mode such as `court` or `ultra-court`

## What You Get Back

- a short bullet summary
- a short commits section, either `Aucun commit effectué dans cette conversation.` or short hashes with 2-3 descriptive words
- a closure verdict
- one “do not forget” item if something important remains

## Typical Examples

```bash
/303-sg-resume
/303-sg-resume court
/303-sg-resume ultra-court
/303-sg-resume point
shipglows point
shipglows catchup
```

## Limits

- Default, `court`, and `ultra-court` only use the visible thread, not external files or repo state.
- `point` / `catchup` runs strictly read-only checks (skipped transparently under `#nolocal`), never rewrites Git history or touches dirty user files, never stops processes by port or name, and never settles a thread or stops recorded sessions without explicit confirmation (or explicit same-prompt opt-in).
- It is a snapshot and relevance check, not a verification or implementation pass. Confirmed continuation hands off to `706-continue`.
- If the thread itself is ambiguous, the summary will reflect that uncertainty.

## Related Skills

- `102-sg-start` to continue work in a fresh thread
- `011-sg-pilotage priorities` if the summary shows too many competing next steps
- `101-sg-ready` or `103-sg-verify` when the missing item is execution-critical
