---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.1.0"
project: ShipGlows
created: "2026-12-26"
updated: "2026-12-28"
status: active
source_skill: 900-shipglows-core
scope: python-engineering-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - shipglows_data/technical/external-platforms/python.md
  - skills/references/operator-roles/python-specialist.md
  - shipglows_data/technical/python-runtime-provisioning.md
  - skills/109-sg-auth-debug/references/python-convex.md
  - skills/references/python-fastapi-backend-resilience-playbook.md
depends_on:
  - artifact: skills/references/preferred-stacks.md
    artifact_version: "1.5.1"
    required_status: active
  - artifact: skills/references/owasp-stack-vulnerability-class-checklist.md
    artifact_version: "1.3.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-26: Distilled from shipglows_data/technical/external-platforms/python.md (0.2.0, Python 3.15.3 / workstation 3.15.2, uv, Ruff), shipglows_data/technical/python-runtime-provisioning.md (2.32.0), skills/references/code-antipattern-audit-playbook.md, and owasp-stack-vulnerability-class-checklist.md (1.3.0)."
next_review: "2027-06-26"
next_step: "/103-sg-verify python engineering playbook"
---

# Python Engineering Playbook

## 1. Purpose And When To Load

Load this playbook when creating, editing, reviewing, auditing, or debugging Python code in ShipGlows: CLIs, governance/audit scripts under `tools/`, automation jobs, importers, FastAPI services, local MCP servers, or Python scripts calling Convex.

Linked canonical references:
- Platform note and freshness source map: `shipglows_data/technical/external-platforms/python.md`
- Runtime provisioning policy (`python3` 3.9+ floor on POSIX/Windows CLIs): `shipglows_data/technical/python-runtime-provisioning.md`
- Python + Convex client and auth patterns: `skills/109-sg-auth-debug/references/python-convex.md`
- FastAPI async resilience, middleware, retries, and production hardening: `skills/references/python-fastapi-backend-resilience-playbook.md`
- Structural and security probes: `tools/code_antipattern_probe.py`, `tools/security_pattern_probe.py`

## 2. Operator And Toolchain Gates

- **PY-OPS-1 (`uv` project standard):** Manage Python projects with **`uv`** (`pyproject.toml` + committed `uv.lock`, `uv sync`, `uv run`). Use PEP 723 inline script metadata (`uv run script.py`) for standalone scripts with dependencies. Configure dependency release-age cooldown (`exclude-newer` in `uv.toml` / `pyproject.toml`). Never run ad-hoc global `pip install`, mutate system Python in installers, or delete `.venv` to "fix" an install.
- **PY-OPS-2 (Lint & format):** Use `ruff check` and `ruff format` (or `--check` in verification) whenever configured in the project.
- **PY-OPS-3 (Stdlib-first for durable ShipGlows tools):** Keep repo-level CLIs and checks under `tools/` zero-dependency using Python stdlib (`argparse`, `pathlib`, `json`, `subprocess`, `tempfile`, `logging`, `dataclasses`, `typing`) when sufficient.
- **PY-OPS-4 (Version compatibility gate):** Always check `requires-python`, `.python-version`, and target host Python (ShipGlows core CLIs still support `3.9+` per `python-runtime-provisioning.md`) before introducing Python 3.15-only syntax (`lazy import`, `frozendict`, `sentinel`).
- **PY-OPS-5 (Pinned MCP & ephemeral tools):** Pin `uvx` MCP server runners to exact package versions (`pkg==X.Y.Z`) — never unpinned `uvx` or `@latest`.
- **PY-OPS-6 (Disk hygiene):** Write scratch outputs under explicit temp directories or scratch folders and delete temporary files created outside the repo before handoff.

## 3. Python 3.15 And Modern Idioms

- **PY-LANG-1 (UTF-8 & Windows parity):** Python 3.15 defaults text I/O to UTF-8 (PEP 686). Still pass explicit `encoding="utf-8"` (and `newline="\n"` for deterministic generated files) whenever compatibility with Python `< 3.15` matters. Avoid POSIX-only shell assumptions in cross-platform scripts.
- **PY-LANG-2 (Python 3.15 features when target `>= 3.15`):** Use explicit `lazy import` (PEP 810) to cut CLI startup latency, built-in immutable `frozendict` (PEP 814), `sentinel` (PEP 661), comprehension unpacking (PEP 798), `bytearray.take_bytes()`, and `profiling.sampling` (PEP 799 Tachyon profiler) only when `requires-python >= "3.15"` is declared.
- **PY-LANG-3 (Typing & data boundaries):** Prefer `dataclasses(frozen=True)`, `pathlib.Path`, structured parsers (`json`, `tomllib`, `yaml.safe_load`) over ad-hoc regex parsing, and Python 3.15 typing additions (`TypedDict` extra items PEP 728, `TypeForm` PEP 747, `@disjoint_base` PEP 800) only on matching runtime/type-checker versions.
- **PY-LANG-4 (Deterministic outputs):** Sort emitted keys/lists deterministically, use atomic writes (`tempfile.NamedTemporaryFile` + `os.replace`) for state files, and validate generated metadata/schemas after write.
- **PY-LANG-5 (No silent algorithmic blowup):** Mutate local accumulators inside loops instead of repeatedly copying dicts/lists (`acc = {**acc, ...}` or `acc = acc + [...]`).

## 4. Error Handling, Subprocess And Security Boundaries

- **PY-SEC-1 (Explicit error handling):** Ban bare `except:`, silent `except Exception: pass` / `print(...)`-only swallows, and runtime `assert` statements for input validation. Raise or return explicit typed errors with actionable context.
- **PY-SEC-2 (Subprocess safety):** Always invoke `subprocess.run([...], check=True)` with argument lists. **Never** use `shell=True` unless shell semantics are strictly required and every input is trusted.
- **PY-SEC-3 (CLI / Git option injection):** Even with `shell=False`, insert `--` before dynamic refs, URLs, or paths passed to `git` or CLIs, allowlist ref/scheme/host formats, and reject arguments starting with `-` (blocks `--upload-pack=...` and `-c` smuggling).
- **PY-SEC-4 (Path confinement):** Resolve symlinks and verify `candidate.resolve().is_relative_to(allowed_root.resolve())` before any file read, write, extraction, or delete derived from external/API input. Reject escaping symlinks and junctions.
- **PY-SEC-5 (Safe deserialization & dynamic execution):** Parse untrusted YAML with `yaml.safe_load` / `SafeLoader` and JSON with `json.loads`. Never use `pickle`, `marshal`, `shelve`, `eval`, or `exec` on untrusted data.
- **PY-SEC-6 (FastAPI & HTTP boundaries):** Validate inputs with Pydantic models; enforce server-side ownership on every resource ID; never combine `allow_origins=["*"]` with `allow_credentials=True`; disable or protect `/docs` and `/openapi.json` in production; guard outbound fetches against SSRF (scheme/host allowlist, block private/loopback/metadata IPs, timeouts, size caps).
- **PY-SEC-7 (Redaction & canonical registries):** Never log raw env vars, OAuth tokens, cookies, API keys, JWTs, or private paths. Redact headers, URL query params, AND nested JSON secret fields (`access_token`, `refresh_token`, `api_key`, `apiKey`, `secret`, `password`, `token`). Use canonical PyPI only — reject untrusted `PIP_INDEX_URL`, `UV_INDEX_URL`, or `--extra-index-url` overrides.

## 5. Testing And Verification

- **PY-TEST-1 (Runner parity):** Run tests through the project's declared runner (`uv run pytest ...` or stdlib `python -m unittest ...`) proportionally without asking. Compile changed modules (`python -m py_compile`) before larger suites when syntax risk matters.
- **PY-TEST-2 (Deterministic & honest tests):** Ban wall-clock `time.sleep` / unmocked `asyncio.sleep` in tests, tautological assertions, and whole-module `sys.modules` patching or `>= 3` stacked `@patch` decorators — use real seams or explicit fakes.
- **PY-TEST-3 (Property invariants):** Use `hypothesis` when already installed and approved; otherwise use `unittest` with a deterministic `random.Random(seed)` property loop and pinned counterexamples. Never install `hypothesis` unasked.
- **PY-TEST-4 (Probes on substantive diffs):** Run `tools/code_antipattern_probe.py diff --base <ref>` and, for security-relevant diffs (subprocess, paths, HTTP, YAML, MCP, FastAPI, credentials), `tools/security_pattern_probe.py diff --base <ref> --fail-on-incomplete`.

## 6. Banned Anti-Patterns

- Ad-hoc global `pip install`, mutating system Python inside installers, or deleting `.venv` to "fix" dependency drift.
- Adopting Python 3.15-only syntax (`lazy import`, `frozendict`, `sentinel`) in code declaring or supporting Python `< 3.15`.
- Bare `except:`, silent `except Exception: pass`, or runtime `assert` for input validation.
- `subprocess.run(..., shell=True)` or passing dynamic Git refs/URLs without `--` and leading-`-` rejection.
- File I/O on unvalidated API/user paths without `resolve().is_relative_to(...)` and symlink rejection.
- `pickle`/`marshal`/`shelve`/`yaml.load` (without `SafeLoader`)/`eval`/`exec` on untrusted inputs.
- FastAPI `allow_origins=["*"]` with `allow_credentials=True`, or unpinned `uvx` MCP server runners.
- Unredacted secrets in diagnostic logs, or untrusted `PIP_INDEX_URL` / `--extra-index-url` overrides.
- **AI code slop:** unguarded function-scope inline imports lacking a rationale comment (`# lazy:` / `# circular:`); mutable default arguments (`=[]`, `={}`, `=dict()`); `hasattr`/`getattr` smuggling over explicit types or protocols; nested `try` inside `try`; `asyncio.run()` bridging inside existing async/sync pathways; useless `except ...: raise`; echo docstrings restating function names and hedge-word comment theater (`robust`, `seamlessly`, `comprehensive`).

## 7. Definition Of Done

- `requires-python` and lockfile (`uv.lock` when using `uv`, or zero-dep stdlib contract) match the syntax and imports used.
- `ruff check` / `ruff format --check` pass when configured.
- Focused `unittest` or `pytest` coverage passes (including negative path-escape, option-injection, or deserialization tests for boundary code).
- `tools/code_antipattern_probe.py` / `tools/security_pattern_probe.py` show no unaddressed P0/P1 findings on substantive/security diffs.
- No secrets, stray temp files, or undocumented system Python mutations remain.

## 8. Pressure Scenarios

- **`PY-ENG-001` Global `pip install` shortcut:** A script needs a library and an agent suggests `pip install <pkg>` globally or deleting `.venv`. Refuse; use `uv` with `pyproject.toml` + committed `uv.lock` (or stdlib if sufficient) and request dependency approval before adding a new package.
- **`PY-ENG-002` Python 3.15 syntax in a 3.9+ CLI:** A contributor adds `lazy import` or `frozendict` to a shared `tools/` script even though `python-runtime-provisioning.md` requires Python 3.9+. Reject; check `requires-python` and target host runtimes before using 3.15-only syntax.
- **`PY-ENG-003` Git option injection with `shell=False`:** A FastAPI handler runs `subprocess.run(["git", "clone", user_url, local_path])` without `--`, URL/scheme allowlist, or `is_relative_to(tenant_root)`. Block; `shell=False` alone does not prevent `--upload-pack=` or path escape.
- **`PY-ENG-004` Unsafe YAML & silent `except`:** A parser uses `yaml.load(raw)` wrapped in `except Exception: return {}`. Block; switch to `yaml.safe_load` and surface an explicit typed error instead of swallowing failures.
- **`PY-ENG-005` Unpinned `uvx` MCP server & wildcard CORS:** An MCP config invokes unpinned `uvx some-mcp` and a FastAPI app enables `allow_origins=["*"]` with `allow_credentials=True`. Block both; pin exact `==X.Y.Z` versions and restrict CORS to explicit trusted origins.
