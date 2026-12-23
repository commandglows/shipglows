---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.9.0"
project: ShipGlows
created: "2026-08-30"
updated: "2026-12-23"
status: active
source_skill: 102-sg-start
scope: native-code-context-graph
owner: Diane
confidence: medium
risk_level: medium
security_impact: yes
docs_impact: yes
linked_systems:
  - tools/code_context_graph.py
  - tools/test_code_context_graph.py
  - tools/zone_memory.py
  - tools/test_zone_memory.py
  - skills/references/context-quality-contract.md
  - skills/references/zone-memory-and-impact-gate.md
  - skills/references/post-chantier-zone-reflection.md
  - tools/code_antipattern_probe.py
  - tools/test_code_antipattern_probe.py
  - skills/references/code-antipattern-audit-playbook.md
depends_on:
  - artifact: skills/references/context-quality-contract.md
    artifact_version: "1.5.0"
    required_status: active
supersedes: []
evidence:
  - "The 2026-09-01 closure regression proves that graph and capsule output remain advisory: documentation classification revalidates exact Git paths against the canonical code-docs map and falls back canonically when context is stale or incomplete."
  - "Twelve deterministic unit tests cover graph construction, incremental updates, bounded explained queries, freshness diagnostics, migration, locking and path isolation."
  - "The ContentGlows trash pilot indexed 983 files and resolved exact content-assets, video-timelines and status-API seeds without truncation."
  - "2026-12-02: added sibling zero-dependency probe tools/code_antipattern_probe.py consuming code_context_graph.py coupling read-only without changing graph SCHEMA_VERSION or SUPPORTED_SUFFIXES; extended with low-evidence signals (unsafe_type_bypasses, module_mocking, quadratic_accumulators) and wired system-wide across technical, build, fix, check, verify, audit, and maintain flows."
  - "2026-12-05: bumped code_context_graph.py to schema 2.2 adding Rust (.rs, mod/use/struct/enum/trait/fn and #[tauri::command] IPC routes) and Vue (.vue, <script> blocks and @/ alias resolution), plus tools/zone_memory.py pre-commit impact and blocking-invariant checks wired across the development lifecycle."
next_review: "2027-06-05"
next_step: Measure the ContentGlows trash pilot and add only evidenced relationship types.
---

# Native Code Context Graph

ShipGlows can build a deterministic, repository-local graph of Python, Dart,
TypeScript/JavaScript, Astro, Vue, Rust, SQL, and governed Markdown surfaces.
The graph is a disposable discovery index: Git, source code, specs and governed
project documents remain authoritative.

## Commands

```powershell
python tools/code_context_graph.py --project-root C:\path\to\project build --output graph.json
python tools/code_context_graph.py --project-root C:\path\to\project update --graph graph.json
python tools/code_context_graph.py --project-root C:\path\to\project query --graph graph.json --seed table:content_assets --max-depth 1 --max-nodes 80
python tools/code_context_graph.py --project-root C:\path\to\project stale --graph graph.json
python tools/code_context_graph.py --project-root C:\path\to\project status --graph graph.json
python tools/code_context_graph.py --project-root C:\path\to\project explain --graph graph.json --seed table:content_assets
python tools/context_capsule.py --graph graph.json --task "content assets status" --accepted-outcome "Find owning surfaces" --seed table:content_assets
```

Schema 2 (`2.2` current) records per-file observations so `update` reparses
only new or changed supported files, removes deleted observations and reports
deterministic same-content renames. It indexes Python (AST), Dart (relative and
`package:<name>/...`), TypeScript/JavaScript (relative and `@/` aliases), Astro,
Vue (`<script>` and `<script setup>`), and Rust (`mod`/`use`/declarations and
`#[tauri::command]` IPC routes). Atomic replacement prevents partial graph
writes. `query` and `explain` attach a reason to every selected node; `status`
reports only aggregate freshness and identity state. Older schemas rebuild
explicitly.

`context_capsule.py` ranks explicit seeds, bounded task terms and graph edges.
It emits authority, certainty, freshness, reason codes, gaps and truncation,
without automatically persisting task text. Optional evaluation files contain
aggregate counts only: recall, misses, noise, selection, fallback and bounds.

## Safety And Privacy

- The index stores identifiers, paths, line pointers and hashes, never source
  bodies, secrets, signed URLs or runtime payloads.
- Generated, dependency, VCS and local-cache directories are excluded.
- Query results are advisory. They never authorize a mutation, prove ownership
  or replace server-side access checks, Git changed-path evidence, or the
  canonical code-to-documentation map.
- Persisted graph output belongs in an ignored local cache unless a governed
  proof artifact explicitly requires a bounded redacted sample.
- Cache identity includes branch, HEAD and a one-way worktree identifier; it
  never stores an absolute root path.

## ContentGlows Pilot Baseline

The 2026-08-30 trash pilot indexed 983 supported files into 9,947 nodes and
13,100 edges. Exact depth-one seeds found three owning files for
`content_assets`, five for `video_timelines`, and the Flutter API client for
`/api/status/content`, without truncation. Broad queries remain intentionally
bounded and expose `truncated: true` when their neighborhood exceeds the cap.

## Known Limits

- Python is parsed with the standard AST; Dart, TypeScript/JavaScript, Astro, Vue,
  Rust, and embedded SQL use conservative deterministic patterns.
- Dynamic dispatch, generated routes, cross-crate re-exports, and runtime
  dependency injection may be missed. Pilot verification must record those
  misses rather than treating the graph as complete.
- Languages outside `SUPPORTED_SUFFIXES` (e.g., Go, Ruby, Java, C/C++) and
  dynamic runtime relationships remain unsupported. Status, capsule gaps and
  targeted canonical fallback expose that limitation rather than claiming
  completeness.
- Closure consumers refresh the bounded capsule after branch, HEAD, staged or
  dirty state changes. If that view is stale, absent, truncated, unsupported,
  or misses a changed path, they inspect the exact canonical source and
  `code-docs-map.md` before classifying documentation impact.

## Local project memory search

From a project root run `s recall --query "mouvements de cette illustration"` or use the codebase MCP tool `memory_search` with `query` and optional relative `paths`. Discovery is limited to eight active project rules. If truncated, use the complete path lookup for invariants. No chat text or private profile is indexed. The context capsule ranks guidance within the path scope after mandatory rules. Personal preferences remain in each host's existing instruction channel.

Use discovery during spec intake and check the actual paths at readiness. A `file:` seed matches active rules even before the file exists. At resume, the Context Head lists up to 16 matching rule pointers, blocking first, for recent references and related files. Global and directly referenced rules survive a missing graph. The head stores a digest of project rules and diagnostics to detect stale memory. Recheck the next paths even on a fresh head.

Run `python tools/semantic_rank.py --install` once per user to download the pinned MIT-licensed minishlab/blink-multilingual-64M-int8 tokenizer and weights. Installation checks both SHA-256 digests. Queries never download files. Missing or invalid weights retain local word and product vocabulary matching. The pure Python scorer adds the signed 256-dimensional WordPiece vectors, normalizes the sum and compares it by cosine similarity. Exact word coverage and a small bilingual vocabulary can raise the score. The threshold is a ranking choice, not a probability. ContentGlows vendors the same module under lab/api/services for independent deployment. Keep the two files byte-identical on updates.

Run `python -m tools.evaluate_memory_search` at the ShipGlows root. The fixture compares top results above 0.35 on ten synthetic French questions, including exact terms, product vocabulary, paraphrases and a difficult indirect query. Keep misses distinct from wrong answers. On 2026-12-20 the combined method returned nine correct top results and abstained once. Word coverage alone returned three correct results and abstained seven times. Neither produced a wrong top result. The combined score includes vocabulary rules as well as embeddings. This small regression set does not estimate field accuracy.

## Zone Memory & Pre-Commit Impact Gate

A promoted rule can carry a `source_message` event ID paired with its
`source_conversation`. The graph tooling preserves these references without
reading conversation bodies. The managed runner can quote a missing detail
on request only after checking the original author and project. A reference
alone grants no access. Older entries without an event ID remain valid.

`tools/zone_memory.py` pairs `shipglows_data/memory/*.md` (`guidance` vs
`blocking` invariants) with `compute_blast_radius()` in `code_context_graph.py`
and `shipglows_data/technical/code-docs-map.md`:

```powershell
python "$env:SHIPGLOWS_ROOT/tools/zone_memory.py" --project-root "C:\path\to\project" list --path runner/src/auth/guard.ts --json
python "$env:SHIPGLOWS_ROOT/tools/zone_memory.py" --project-root "C:\path\to\project" check --json
python "$env:SHIPGLOWS_ROOT/tools/zone_memory.py" --project-root "C:\path\to\project" reflect-candidates --json
```

`reflect-candidates` performs read-only post-chantier discovery (grouping touched files, detecting active memory overlaps, and extracting `premise_challenged` / repeated failure signals from decision logs; zero noise when nothing durable emerged, while `blocking` promotion still requires explicit operator confirmation per `skills/references/post-chantier-zone-reflection.md`).

`check` returns `verdict=blocked` (exit code 2) on unacknowledged `blocking`
invariants or mutated blocking files unless explicitly human-overridden via
`--override id=reason`, and `verdict=attention` when reverse dependents,
`affected_routes` (HTTP + `tauri:<command>`), `affected_tables`, or unaligned
`docs_to_align` are surfaced. Enforced across context priming, pre-write
preflight, checkpoints, bug fixes, adversarial code review, verification,
closure documentation reflection, and pre-commit shipping (`skills/references/zone-memory-and-impact-gate.md`).

## 2026-08-30 Industrialization Baseline

The ShipGlows read-only runs indexed 1,238 files, 4,288 nodes and 6,423 edges in
about 2.5–3.6 seconds; a no-change incremental refresh took about 1.9 seconds.
The three expected native context owners reached 1.0 recall (3/3), with 8
additional selected paths and explicit truncation. The CommunityGlows
contrast run indexed 132 supported governed files, 422 nodes and 527 edges;
the manifest owner reached 1.0 recall through `targeted_filename_fallback`,
with 17 additional selected paths and explicit truncation/unsupported-language
gaps. TypeScript/Vue relationships remained unsupported. ContentGlows retained
its accepted 983-file / 9,947-node / 13,100-edge baseline and was not rebuilt.
Both external repositories had identical Git status before and after the run.

## Anti-Pattern & Hotspot Probe

`tools/code_antipattern_probe.py` is a read-only sibling stdlib tool that consumes
`code_context_graph.py` (`--with-graph` or `--graph`) for import `fan_in`/`fan_out`
coupling without altering the graph schema (`2.2`) or `SUPPORTED_SUFFIXES`:

```powershell
python tools/code_antipattern_probe.py --project-root C:\path\to\project scan --with-graph --format markdown
python tools/code_antipattern_probe.py --project-root C:\path\to\project diff --base HEAD --format markdown
python tools/code_antipattern_probe.py --project-root C:\path\to\project diff --base HEAD~3 --head HEAD --format markdown
```

It measures CRAP (when `--lcov` is supplied; otherwise `not_measured`), six
unweighted structural signals, Jaccard duplicate cliques, Git churn × complexity
hotspots, AI false-guardrail candidates (`cosmetic_tests`, `silent_fallbacks`,
`premature_abstractions`), and low-evidence signals (`unsafe_type_bypasses`,
`module_mocking`, `quadratic_accumulators`) across Python, TS/JS, Dart/Flutter,
Rust, Shell, and PowerShell while emitting identifiers, spans, and counts only;
shared Clean Code / preflight contracts and technical/workflow owners wire it
into `scan` and `diff` quality gates across the lifecycle.
