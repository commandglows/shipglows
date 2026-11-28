# Test Log

## 2026-07-05 - Deploy target matrix founder-app routing proof

- Scope: shipglows_data/workflow/specs/deploy-target-matrix-for-shipglows-managed-app-projects.md
- Environment: local transcript review
- Tester: user
- Source: 107-sg-test
- Status: pass
- Confidence: high
- Result summary: User-provided transcript shows `000-shipglows` routed a generic founder CRUD deploy question to `004-sg-deploy`, recommended Railway by default, and kept the "final choice depends on project context" boundary explicit.
- Bug pointer: none
- Evidence pointer: chat-provided transcript excerpt plus `conversation-000-shipglows-o-je-devrais-d-ployer-une-app-crud-simple-pour.md` for partial export context
- Follow-up: /107-sg-test --preview deploy target matrix for ShipGlows-managed app projects

## 2026-05-08 - ShipGlows menu startup and Health cleanup guard retest

- Scope: BUG-2026-05-08-001, BUG-2026-05-08-002
- Environment: local
- Tester: Codex tooling
- Source: sg-test
- Status: pass
- Confidence: high
- Result summary: Top-level menu startup completed in 0.495s and isolated Gum render in 0.246s; Health blank input stayed on process/options view and explicit `g` was required for Aggressive Cleanup.
- Bug pointer: BUG-2026-05-08-001; BUG-2026-05-08-002 (closed records removed by tidy 2026-10-20; see Git history)
- Evidence pointer: `/tmp/sg-test-shipglows-start.out`, `/tmp/sg-test-menu-gum.out`, `/tmp/sg-test-health-blank.out`, `/tmp/sg-test-health-g.out`
- Follow-up: none; both bugs closed by this retest.

## 2026-05-08 - PM2 orphan stop and crash-loop guard retest

- Scope: BUG-2026-05-06-001
- Environment: local
- Tester: Codex tooling
- Source: sg-test
- Status: pass
- Confidence: high
- Result summary: `env_stop` stopped a PM2-only/orphan-style app by name; isolated `batch_stop_all` stopped the temporary PM2-only app; generated ecosystem config contains crash-loop limits.
- Bug pointer: BUG-2026-05-06-001 (closed record removed by tidy 2026-10-21; see Git history)
- Evidence pointer: local PM2 commands with temporary `shipglows_retest_*` app names; no secrets or private payloads stored
- Follow-up: completed by `/sg-verify BUG-2026-05-06-001` on 2026-05-08; no further retest required for this bug.

## 2026-05-05 - Flutter + Convex dev command retest

- Scope: BUG-2026-05-04-004
- Environment: local
- Tester: user
- Source: sg-test
- Status: pass
- Confidence: high
- Result summary: ShipGlows restart for `nococaine` detected the Flutter Web command and PM2 launched the app online on port `3002`.
- Bug pointer: BUG-2026-05-04-004 -> shipglows_data/workflow/bugs/BUG-2026-05-04-004.md
- Evidence pointer: chat-provided restart log; no secrets or private payloads stored
- Follow-up: `/sg-verify BUG-2026-05-04-004`

## 2026-05-03 - sg-skill-build runtime visibility retest

- Scope: BUG-2026-05-03-001
- Environment: local
- Tester: user
- Source: sg-test
- Status: pass
- Confidence: high
- Result summary: Operator invoked `$sg-skill-build hi` and confirmed the skill was recognized by Codex.
- Bug pointer: BUG-2026-05-03-001 -> git:72740b6d:shipglows_data/workflow/bugs/BUG-2026-05-03-001.md
- Evidence pointer: chat confirmation; no secrets or private runtime data stored
- Follow-up: `/sg-verify BUG-2026-05-03-001`

## 2026-05-02 - Local SSH bare identity key retest

- Scope: BUG-2026-05-02-003
- Environment: local
- Tester: user
- Source: sg-test
- Status: pass
- Confidence: high
- Result summary: Operator confirmed the ShipGlows local SSH connection now works after the bare identity filename fix.
- Bug pointer: BUG-2026-05-02-003 (closed record removed by tidy 2026-10-20; see Git history)
- Evidence pointer: chat confirmation, no raw IP or key material stored
- Follow-up: none; verified by sg-verify on 2026-05-02
## 2026-07-13 - Mail Intelligence structured AI classification

- Scope: daily-mail-intake-review-v2.md / Task 4
- Environment: local Neovim + Mail Intelligence
- Tester: user
- Source: 107-sg-test
- Status: fail
- Confidence: high
- Result summary: first run crashed on the ACP provider lookup; after that fix, Avante received the source but ended with `-32603 Internal error`.
- Bug pointer: BUG-2026-07-13-001 -> shipglows_data/workflow/bugs/BUG-2026-07-13-001.md
- Evidence pointer: chat-provided Neovim stack trace; no private email content stored
- Follow-up: /107-sg-test --retest BUG-2026-07-13-001

## 2026-07-13 - Password-to-SSH-key promotion on retained Hetzner QA server

- Scope: shipglows_data/workflow/specs/password-to-ssh-key-promotion.md
- Environment: retained Hetzner QA VM plus isolated Linux local-device homes; Android Termux pending
- Tester: Codex tooling
- Source: 107-sg-test
- Status: blocked
- Confidence: high
- Result summary: SSHKEY-M01, M02, M04, and M05 passed; Linux key-mode tunnel proof passed after closing the password master, but required Android Termux scenario SSHKEY-M03 is not run.
- Bug pointer: BUG-2026-07-13-002 -> shipglows_data/workflow/bugs/BUG-2026-07-13-002.md
- Evidence pointer: shipglows_data/workflow/test-checklists/password-to-ssh-key-promotion.md; provider VM retained by operator request; no host, password, token, or key material recorded
- Follow-up: /107-sg-test password-to-ssh-key-promotion from Android Termux on the retained QA server

## 2026-08-09 - Physical Android Termux SSH-key and tunnel proof

- Scope: shipglows_data/workflow/specs/password-to-ssh-key-promotion.md
- Environment: physical Android Termux plus retained QA VM
- Tester: operator with Codex-assisted diagnostics
- Source: 107-sg-test
- Status: pass
- Confidence: high
- Result summary: The operator completed password-first pairing, device-key creation and installation, key-only reconnection, session identity lookup, registered-port selection, and a browser localhost tunnel proof. No subsequent server-password prompt occurred.
- Evidence pointer: shipglows_data/workflow/test-checklists/password-to-ssh-key-promotion.md; no host, credential, key material, or raw SSH output retained
- Follow-up: none

## 2026-07-17 - Public ShipGlows bootstrap on Android Termux

- Scope: BUG-2026-07-17-001
- Environment: production public endpoint on Android Termux
- Tester: user
- Source: 107-sg-test
- Status: fail
- Confidence: high
- Result summary: The documented sudo pipeline fails because Termux has no sudo; without sudo, the public bootstrap exits on its root guard and never routes to `local/install.sh`.
- Bug pointer: BUG-2026-07-17-001 -> shipglows_data/workflow/bugs/BUG-2026-07-17-001.md
- Evidence pointer: user-reported real-device reproduction plus supplied HTTP 200, short SHA-prefix mismatch, and public route ownership; no secrets or device identifiers stored
- Follow-up: /106-sg-fix BUG-2026-07-17-001

## 2026-08-25 - GitHub required Windows gate and conversation-contract salvage

- Scope: `git-github-hygiene-and-ci.md`; PR 34; replacement PR 35 for draft PR 29
- Environment: Windows 11; Git Bash; GitHub Actions Windows runner; GitHub ruleset 20563834
- Tester: Codex tooling and GitHub Actions
- Source: 102-sg-start
- Status: partially passed; integration gate pending
- Confidence: high
- Result summary: PR 34's exact heads passed `ShipGlows required gate` with the complete Windows contract, while a deliberate manual failure at SHA `92b113f` failed as expected. A transient anonymous GitHub API `403` on the first `761a49b` run passed unchanged on retry and exposed a redundant API lookup for already-complete SHAs; strict SHA resolution now bypasses only that lookup and passes the focused regression plus complete local Windows contract. PR 35 preserves the three PR 29 patches on current main and passes 20 focused tests, metadata lint, and `git diff --check`; GitHub cannot schedule its newly required check until PR 34 installs that workflow on main. The independent `d18e779` replay stopped cleanly on two documentation conflicts and its original branch remains untouched.
- Evidence pointer: GitHub PRs 34 and 35; Actions runs 32880874842 and 32881079150; local focused and complete Windows-contract outputs; no credential, private payload, or destructive operation retained
- Follow-up: obtain separate merge authority for PR 34, verify PR 35's exact-head gate after integration, and obtain explicit semantic-merge authority before reconciling `d18e779`

## 2026-08-25 - CLI SaaS capability snapshot salvage

- Scope: `d18e779`; PR 36; private CLI-to-SaaS discovery contract
- Environment: Windows 11; Git Bash; Python 3.14
- Tester: Codex tooling
- Source: sg-engineering
- Status: pass with one documented unrelated baseline failure
- Confidence: high
- Result summary: The unique capability-snapshot work was reapplied to current main with only document-version reconciliation. The focused cloud-preview catalogue contract passes, including closed capability IDs/states, redaction boundaries, zero/one/many fixtures, byte limits, and preservation of the last valid snapshot. POSIX `0600` remains asserted on Unix-like filesystems and is skipped only on MSYS/MINGW/Cygwin where NTFS does not expose chmod semantics. The neighboring startup-cache test fails identically on clean main at its emoji picker assertion and is not caused by this change.
- Evidence pointer: PR 36 commit `f575916`; focused Bash syntax/contract output; metadata lint; `git diff --check`
- Follow-up: review PR 36 and run its exact-head required gate; Linux permission proof remains represented by the retained Unix assertion

## 2026-08-25 - Git, GitHub, runtime, and CI hygiene closeout

- Scope: `git-github-hygiene-and-ci.md`; PRs 34-36; approved temporary-artifact cleanup batch
- Environment: Windows 11; PowerShell; GitHub Actions; GitHub ruleset 20563834
- Tester: Codex tooling and GitHub Actions
- Source: sg-engineering / sg-docs
- Status: pass with three explicit retained artifacts
- Confidence: high
- Result summary: PRs 34, 35, and 36 passed their exact-head required gates, merged through protected `main`, and passed post-merge gates. The canonical runtime reached merge commit `67c6688` with 68/68 skill links valid. Six clean, unused, ancestry-proven worktrees and local branches plus seven ancestry-proven remote branches were removed under separate approval. The original PR 29, development, and UTF-8 artifacts remain retained because their exact tips are not ancestors of `main`; the development worktree also had active Dart processes during audit. The unrelated operator-owned runtime modification remained content-identical.
- Evidence pointer: GitHub PRs 34-36 and their required-gate runs; refreshed Git ancestry and worktree/process preflight; post-cleanup local/remote ref audit; canonical skill-link check
- Follow-up: review retained artifacts no earlier than 2026-08-26 and resolve the unrelated runtime modification before requiring a clean canonical worktree

