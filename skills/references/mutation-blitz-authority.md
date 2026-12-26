---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.2.0"
project: ShipGlows
created: "2026-09-05"
updated: "2026-12-26"
status: active
source_skill: 900-shipglows-core
scope: mutation-blitz-authority
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: []
depends_on: []
supersedes: []
evidence:
  - "Verbatim conditional sections extracted from mutation-plan-approval 1.17.0."
next_review: "2026-10-05"
next_step: none
---

## Blitz-session authority

An explicit `shipglows blitz` invocation is authority for one bounded autonomous
session of safe, reversible, current-project local file creation and editing.
This is a narrow first-message exception so the credit-window mode can continue
without a plan/approval round trip for every selected candidate. Quoted text,
discussion about the mode, any execution posture tag alone, an implicit inference, or an
invocation aimed at an unresolved project does not activate it.

At activation, freeze the chantier and its roots: the current Git top-level
when available, otherwise the already resolved managed project root, plus any
repositories explicitly named by the operator or required by a declared
cross-repository chantier (for example a shared package and its consumers).
This authority covers only project edits and ignored blitz-coordination claims,
decision logs, and handoff manifests kept per frozen root. Reading canonical
ShipGlows contracts or current official sources outside those roots does not
authorize outside-project edits. Switching to an unrelated sibling repository,
cloning, creating or entering a different worktree, or following a roadmap item
into an unrelated project is outside the authority.

The authority applies only while every selected candidate:

- is grounded in existing roadmap, planning, spec, backlog, architecture,
  code-risk, security, or compliance evidence;
- has resolved current-project ownership and no collision with unrelated dirty
  work;
- is limited to non-destructive, readily reviewable local file edits;
- loads and obeys `skills/references/no-local-execution-policy.md`;
- remains inside the supplied scope or current project and preserves governed
  product, architecture, data, and security decisions;
- records its result as `implemented — unverified` with deferred proof.

The same invocation authorizes bounded subagents dispatched by `708-sg-blitz`
when their mission is independently useful and explicitly carries the frozen
root, mandatory nolocal policy, owned paths, forbidden paths, reasoning choice,
and stop conditions. It does not authorize agents created merely to consume
credits. Parallel writes are authorized either via ready non-overlapping
`Execution Batches` or across distinct independent candidates whose
non-overlapping file ownership is reserved atomically via
`tools/shipglows_blitz_claim.py` before dispatch; parent owns integration.
Cross-conversation claims make ownership visible but never widen it.

This authority never permits destructive or irreversible changes; deletion;
credential, secret, permission, auth-policy, billing, payment, production,
tenant, or private-data mutation; dependency installation or upgrade; builds,
tests, lint, typechecks, servers, browsers, containers, migrations, or runtime
workloads; commits, branches, worktrees, tags, pushes, pull requests, releases,
deployments, publication, messages, or any external write. It also never permits
the blitz run to modify its own authority, no-local policy, agent permissions, or
equivalent safety guardrails.

In `blitz live`, live operator choices steer product, UX, and scope direction
inside the frozen root(s) and unblock those bounded reversible local edits
immediately without lifting `#nolocal` or any excluded boundary above (still no
commits, pushes, builds/tests, secrets, billing, or destructive actions).

When one candidate reaches an excluded boundary, skip it and continue another
safe candidate. Stop the whole session when the project is unresolved, no safe
candidate remains, the platform/horizon ends, or continuing would require a
material product/security/data decision absent from governed truth. Never widen
the authority merely to keep the session busy.

`#local`, `#nolocal`, and `#ci` remain subject to the ordinary approval path and
grant no mutation authority. The legacy `shipglows nolocal <objective>` alias
does the same. `shipglows blitz #nolocal` and legacy `shipglows blitz nolocal` are
redundant spellings of the same bounded Blitz-session authority; no `#local` or
legacy `local` override exists. `#ci` never authorizes push, dispatch, remote
execution, deployment, or another external write.

