---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: ShipGlows
created: "2026-12-27"
updated: "2026-12-27"
status: active
source_skill: 010-sg-technical
scope: python-fastapi-backend-resilience-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems:
  - skills/001-sg-build/SKILL.md
  - skills/010-sg-technical/SKILL.md
  - skills/references/python-engineering-playbook.md
  - skills/010-sg-technical/references/performance-audit-playbook.md
  - skills/references/owasp-stack-vulnerability-class-checklist.md
  - skills/references/conversion-pages-and-copy-approval-doctrine.md
depends_on:
  - artifact: skills/references/python-engineering-playbook.md
    artifact_version: "1.0.0"
    required_status: active
supersedes: []
evidence:
  - "2026-12-27: Distilled from Fluent Python TOC (Parts I–IV), Python Microservices Development Ch. 5–7, Dunod Python 3 (2e éd.) Ch. 10–11, Elephorm Python Qualité/Avancé syllabi & NFO, Mosh/ZTM Python transcripts, Digging Into Node.js (11 SRTs), Intro to Node.js (5 SRTs), and Complete Node.js Course recap PDFs — strictly filtered to 2026 Python 3.12–3.15 / FastAPI / uv / Node 22+ parity."
next_review: "2027-06-27"
next_step: "Extend python-engineering-playbook.md or attach as direct conditional leaf per 99-integration-manifest.md."
---

# Python, FastAPI, Backend Resilience & CLI/MCP Playbook (2026)

Direct conditional leaf; it loads no sibling leaves. Complements (does not repeat) `python-engineering-playbook.md` (`uv`, Ruff, `requires-python` 3.9+ floor, `subprocess` `shell=False` / `--`, symlink `is_relative_to`, `yaml.safe_load`, SSRF, secret redaction).

## Purpose & Activation Gate

Load this leaf when building, refactoring, or auditing:
- Python data pipelines, parsers, generators, or reusable `src/` packages;
- async Python (`asyncio`), **FastAPI** APIs, webhooks, outbound HTTP clients, or Convex-calling workers;
- POSIX/Windows CLIs or `stdio` MCP servers (Python or Node 22+ TS parity);
- backends persisting personal or health/addiction data under **FR/EU RGPD & HDS**.

Reject legacy Python 2.7/3.7, `pipenv`/`setup.py`/`flake8`+`pylint`, Flask WSGI/`gevent`, Django monoliths, Express 4/MongoDB/Mongoose, `Bluebird`/`node-fetch`/`minimist`, offensive pentest scripts, and `Tkinter`/`PyQt5`.

> [!IMPORTANT]
> **Règle impérative de Diane (zéro réécriture silencieuse) :** si une API Python/FastAPI renvoie des libellés commerciaux ou des textes d'offre affichés aux utilisateurs, **aucun mot commercial visible** ne peut être modifié sans validation explicite de Diane par prompt intégré (Avant / Après exact) (`skills/references/conversion-pages-and-copy-approval-doctrine.md`).

---

## 1. Python Data Model, Structural Typing & Mutability (`PY-DATA-1`, `PY-DATA-2`)

- [ ] **`PY-DATA-1` (Structural interfaces & immutability):** define collaborator seams with `typing.Protocol` (reserve `abc.ABC` for shared invariant base logic). Use `@dataclass(frozen=True, slots=True)` for internal value objects and `MappingProxyType` / `frozendict` (Python 3.15+ only) for shared read-only config. **Ban** mutable default arguments (`def f(x=[])`), mutable class attributes shared across instances (e.g., `MyGen.current` leak), and `__del__` finalizers (use deterministic `with` / `async with` + `contextlib.ExitStack`).
- [ ] **`PY-DATA-2` (Data model & decorator hygiene):** always define an unambiguous, redacted `__repr__` alongside `__str__`; maintain `a == b => hash(a) == hash(b)` (never hash mutable objects); wrap every decorator with **`@functools.wraps`** + `ParamSpec`/`TypeVar`; **ban custom metaclasses** unless `__init_subclass__` and class decorators are proven insufficient. Keep domain functions pure (never mutate caller-passed lists/dicts or read module globals).
- [ ] **Bounded containers:** use `collections.deque(maxlen=N)` for sliding windows/in-memory buffers (prevents OOM dict leaks), `heapq` for incremental Top-K, and `set`/`dict` for `O(1)` membership. Avoid exception-driven control flow inside hot loops (~4× slower than conditional guards).

---

## 2. Memory-Bounded Streaming & Backpressure (`PY-DATA-3`)

Reading a full payload into RAM, transforming, and re-serializing allocates **~3× payload size** and triggers OOM kills:

- [ ] **Chunked lazy streaming:** stream large files, CSV/JSONL/NDJSON exports, and HTTP bodies (`yield`, generator expressions, 64 KiB binary chunks, `httpx.stream()`, FastAPI `StreamingResponse`, Node 22+ `await pipeline(readable, transform, writable)` from `node:stream/promises`).
- [ ] **Generator & `itertools` pitfalls:** generators are **single-pass** (silently empty on second loop — accept `Sequence` or coerce explicitly when multi-pass is required); `itertools.groupby` requires pre-sorted input; `itertools.tee` buffers unboundedly when consumers diverge.
- [ ] **Backpressure & completion truth:** never report done before downstream flush/close finishes. Bound producer-consumer queues with `asyncio.Queue(maxsize=N)`.

---

## 3. Structured Concurrency, Event-Loop Hygiene & Deep Cancellation (`PY-ASYNC-1`, `PY-ASYNC-2`)

- [ ] **`PY-ASYNC-1` (Never block the event loop):** one synchronous call (`requests.get`, sync DB driver, `time.sleep`, `fs.readFileSync`, heavy CPU loop) inside an `async def` FastAPI route or Node server stalls **every** concurrent client. Use async drivers (`httpx.AsyncClient`), offload blocking sync libs via `asyncio.to_thread()`, and offload measured CPU work to `ProcessPoolExecutor` / Worker Threads — never unbounded child-process spawning per request (OS process exhaustion).
- [ ] **`PY-ASYNC-2` (Structured concurrency & deep cancellation):** prefer **`asyncio.TaskGroup`** (Python 3.11+) over orphaned `asyncio.create_task`; bound fan-out with **`asyncio.Semaphore(N)`** (never unbounded `gather` / `Promise.all`). Wrap outbound I/O with **`asyncio.timeout(seconds)`** / Node **`AbortSignal.timeout(ms)`** and propagate cancellation into upstream streams/sockets (**deep** cancellation, not shallow caller abandonment). **Never swallow `asyncio.CancelledError`** — clean up in `finally:` or re-raise.

---

## 4. FastAPI Architecture, Lifespan, DI & Pydantic v2 (`PY-API-1`)

- [ ] **Lifespan-managed shared pools:** create `httpx.AsyncClient` (explicit split `Timeout` + `Limits`) and DB pools inside `@asynccontextmanager async def lifespan(app)` — never per request (socket exhaustion) and never share sync `requests.Session` unsafely across threads.
- [ ] **Pydantic v2 strict boundaries:** set `model_config = ConfigDict(extra="forbid", frozen=True)` on inbound request/webhook DTOs; declare explicit output **`response_model`** DTOs so internal DB/secret/PII columns never leak; validate startup config fail-fast with `pydantic-settings` (never lazy `os.getenv` mid-request or gitignored `config.py`).
- [ ] **Operational vs programmer error boundary:** map typed domain 4xx exceptions centrally via FastAPI exception handlers to **RFC 9457 Problem Details** (`application/problem+json`) with safe `code` + opaque `correlation_id`. 4xx errors never crash the server; 5xx errors never expose tracebacks, SQL, or internal paths.
- [ ] **Dependency injection seams:** inject repositories, verified auth principals, clocks, and HTTP clients via `Depends()` so integration tests swap seams cleanly via `app.dependency_overrides` without `@patch` chains.

---

## 5. Outbound Resilience, Conditional Caching & Graceful Shutdown (`PY-API-2`, `PY-API-3`)

- [ ] **Split timeouts mandatory:** set connect/read/write/pool timeouts (`httpx.Timeout(connect=3.0, read=10.0, write=10.0, pool=5.0)`); infinite default wait is forbidden.
- [ ] **Bounded idempotent retries:** retry ONLY transient faults (`429` honoring `Retry-After`, `502`/`503`/`504`, connect/read timeout), capped at `<= 3` attempts with exponential backoff + jitter, **strictly on idempotent verbs (`GET`/`HEAD`/`PUT`/`DELETE`) or `POST` with explicit `Idempotency-Key`**. **Ban silent fallback `except ReadTimeout: return {}`.**
- [ ] **Circuit breaker & load shedding:** fail fast with `503 Service Unavailable` + `Retry-After` when a downstream dependency trips its error threshold or local concurrency saturates (prevents retry storms).
- [ ] **Conditional HTTP caching (`ETag`/`304`):** derive `ETag` from monotonic DB revision or content hash — **never** server wall-clock timestamps (clock skew/sub-ms race). Enforce `Cache-Control: private, no-store` on authenticated/sensitive routes.
- [ ] **`PY-API-3` (Graceful shutdown vs fail-fast boot):** handle `SIGINT`/`SIGTERM` cleanly (stop new admissions, drain in-flight requests/streams within grace period, flush telemetry, close pools via lifespan/`atexit`; never abrupt `os._exit` / `process.exit` before flush). On unrecoverable startup/config faults (or Node `uncaughtException`/`unhandledRejection`), log structured error and exit non-zero for clean supervisor restart.

---

## 6. POSIX / Windows CLI & MCP `stdio` Contract (`PY-CLI-1`)

- [ ] **Strict `stdout` / `stderr` separation:** `stdout` (FD 1) emits **only** machine-readable data / JSON / MCP JSON-RPC frames. All logs, progress, warnings, and errors go to `stderr` (FD 2). *(Logging to `stdout` breaks pipes and corrupts `stdio` MCP servers.)*
- [ ] **Deterministic exit codes & flushing:** `0` = success, `1` = runtime failure, `2` = invalid usage, `130` = interrupted (`SIGINT`). Return exit code from `main() -> int` (Node: `process.exitCode = 1`).
- [ ] **Piping, Windows UTF-8 & timeouts:** support `--in` / `-` for `stdin`, `--json` for structured output, `NO_COLOR`, `sys.stdout.reconfigure(encoding="utf-8")` on Windows `< 3.15`, and mandatory **`timeout=`** on every `subprocess.run(...)`.

---

## 7. Static Typing, Packaging & Testing Maturity (`PY-TEST-5`)

- [ ] **Static type checker alongside Ruff:** Ruff is a linter/formatter, NOT a type checker. Run declared `pyright`/`basedpyright` or `mypy --strict` on non-trivial services/packages, plus Ruff Bandit `S` security rules (`S101`, `S506`, `S602`, `S608`).
- [ ] **Modern `src/` layout:** use `src/<pkg>/` + PEP 621 `pyproject.toml` + `uv.lock` + `py.typed` marker (prevents testing uninstalled working-tree imports).
- [ ] **Structured logging & monotonic timing:** use stdlib `logging` (never `print`) with JSON formatting and `contextvars.ContextVar` `request_id` (never `username` or thread-local Flask `g`). Measure durations with **`time.perf_counter()`**, never `time.time()`.
- [ ] **Integration seams over mocking:** test FastAPI via `httpx.AsyncClient(transport=ASGITransport(app=app))` + `dependency_overrides` + ephemeral SQLite/`tmp_path` DB cleaned per test; verify errors with `pytest.raises`/`assertRaises` (never return exception objects).

---

## 8. Concrete Before / After Examples

### 8.1 Data Model, `Protocol` & O(1)-Memory Streaming
```python
# BEFORE: O(n) RAM load, mutable default arg, class-level state leak, OS encoding, leaked FD
class CsvExporter:
    seen_ids = set()  # BUG: shared across ALL instances!
    def __init__(self, filters=[]):  # BUG: mutable default!
        self.filters = filters
    def export_all(self, path: str) -> list[dict]:
        rows = open(path).read().splitlines()
        return [parse(r) for r in rows]

# AFTER: structural Protocol, frozen slotted dataclass, O(1) lazy UTF-8 generator
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

class RowParser(Protocol):
    def parse(self, line: str) -> "ExportRecord": ...

@dataclass(frozen=True, slots=True)
class ExportRecord:
    record_id: str
    category_code: str

def stream_records(path: Path, parser: RowParser) -> Iterator[ExportRecord]:
    seen_ids: set[str] = set()
    with path.open("r", encoding="utf-8", newline="") as fh:
        for raw_line in fh:
            rec = parser.parse(raw_line)
            if rec.record_id not in seen_ids:
                seen_ids.add(rec.record_id)
                yield rec
```

### 8.2 FastAPI + Lifespan Pool + Pydantic v2 + Deep Timeout + Idempotency
```python
# BEFORE: sync requests blocks event loop, infinite hang, silent {} swallow, raw dict I/O
@app.post("/v1/reports/{user_id}")
async def create_report(user_id: str, payload: dict):
    try:
        return requests.post(f"{UPSTREAM}/jobs", json=payload).json()
    except Exception:
        return {}  # Silent failure!

# AFTER: lifespan pool, strict Pydantic v2 DTOs, auth principal, deep timeout, Idempotency-Key
from contextlib import asynccontextmanager
import asyncio, httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict

class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    period_days: int

class ReportResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    job_id: str
    status: str

@asynccontextmanager
async def lifespan(app: FastAPI):
    timeout = httpx.Timeout(connect=3.0, read=10.0, write=10.0, pool=5.0)
    limits = httpx.Limits(max_connections=50, max_keepalive_connections=20)
    async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
        app.state.http = client
        yield

app = FastAPI(lifespan=lifespan, docs_url=None, openapi_url=None)
get_http = lambda request: request.app.state.http

@app.post("/v1/reports", response_model=ReportResponse)
async def create_report(
    body: ReportRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=16),
    principal: VerifiedUser = Depends(require_authenticated_user),
    http: httpx.AsyncClient = Depends(get_http),
) -> ReportResponse:
    try:
        async with asyncio.timeout(8.0):
            resp = await http.post(
                f"{UPSTREAM}/jobs",
                json={"subject_id": principal.subject_id, "period_days": body.period_days},
                headers={"Idempotency-Key": idempotency_key},
            )
            resp.raise_for_status()
            data = resp.json()
    except (TimeoutError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=503, detail="Upstream report service unavailable") from exc
    return ReportResponse(job_id=data["job_id"], status=data["status"])
```

### 8.3 CLI / MCP `stdio` Contract (Python + Node 22+ Parity)
```python
# BEFORE: pollutes stdout with logs, shell=True injection, no timeout
print("Loading...")
subprocess.run(f"git log {ref}", shell=True)
print(json.dumps({"ok": True}))

# AFTER: stdout=data only, stderr=diagnostics, safe argv + '--' + timeout, clean return code
import json, logging, subprocess, sys

def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(message)s")
    ref = parse_validated_ref(argv)  # rejects leading '-'
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--verify", "--", ref],
            capture_output=True, text=True, encoding="utf-8", check=True, timeout=10.0,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        logging.error("git verification failed: %s", type(exc).__name__)
        return 1
    sys.stdout.write(json.dumps({"sha": proc.stdout.strip()}, sort_keys=True) + "\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```
*(Node 22+ parity: `const signal = AbortSignal.timeout(8000); await pipeline(src, xform, dst, { signal });` — diagnostics via `console.error`, data via `process.stdout.write`, exit via `process.exitCode = 1`.)*

---

## 9. Audit Grid, Gate Verdict & FR/EU 2026 RGPD / HDS Privacy Lock (`PY-RGPD-1`)

| Dimension | Pass Criterion | Owner Target |
| --- | --- | --- |
| **Data Model & Mutability** | `Protocol` seams, frozen dataclasses, no mutable defaults/class attrs/`__del__`/raw metaclasses, `@functools.wraps` | `python-engineering-playbook.md` |
| **Streaming & Memory** | Chunked `yield`/`StreamingResponse`/`pipeline()`, `deque(maxlen=N)`, zero 3× RAM blowup | `performance-audit-playbook.md` |
| **Async & Cancellation** | Zero sync I/O in `async def`, `TaskGroup` + `Semaphore` + `asyncio.timeout`, `CancelledError` never swallowed | `python-engineering-playbook.md` |
| **FastAPI & Resilience** | Lifespan pools, `ConfigDict(extra="forbid")`, `response_model`, RFC 9457, split timeouts, idempotent retry, graceful drain | `001-sg-build` / `010-sg-technical` |
| **CLI & MCP `stdio`** | `stdout`=data, `stderr`=logs, exit `0/1/2/130`, `-` stdin, `timeout=` on subprocess | `python-engineering-playbook.md` |
| **Typing & Tests** | `pyright`/`mypy` + `ruff S`, `src/` layout, `contextvars`, `perf_counter`, `ASGITransport` + `pytest.raises` | `clean-code-quality-contract.md` |
| **RGPD / Art. 9 / HDS** | Opaque IDs only in logs/URLs, output allowlists, TTL + Art. 17 delete + Art. 20 streaming export, EU region + HDS gate | `owasp-stack-vulnerability-class-checklist.md` |

**Gate Line (`report=agent`):**
```text
Python/Backend Resilience Gate: <service/cli> · data_model=<pass|issue> · streaming=<pass|na|issue> · async_cancel=<pass|na|issue> · api_resilience=<pass|na|issue> · cli_stdio=<pass|na|issue> · rgpd_hds=<pass|na|blocked> · verdict=<pass|partial|fail>
```
**User-Mode Mapping (`report=user`):** explain plainly in French whether the service avoids slowdowns/hangs, protects against duplicate charges/actions, cleans up properly, and keeps personal or health data private.

### FR/EU 2026 Legal Filter & Health/Addiction Backend Protection (`PY-RGPD-1`)
- **Classification before storage:** label every schema field `public`, `personal` (RGPD Art. 4), or `special_category_health` (RGPD Art. 9 — mental health, addiction/sobriety, cravings, therapy/journal text).
- **Zero telemetry/URL leakage (`Claiire`, `NoCocaine`):** never write `email`, `username`, IP, or Art. 9 text into logs, URL paths/queries, HTTP cache keys, Sentry breadcrumbs, or unencrypted temp files. Correlate strictly via opaque `request_id` (`contextvars`). Pair with `Cache-Control: private, no-store` and `Referrer-Policy: no-referrer`.
- **Rights by design (RGPD Art. 5, 17, 20):** declare explicit retention TTL + automated purge job; atomic cascading deletion (DB rows, object storage, active API tokens, caches); streaming machine-readable export (`StreamingResponse`) so large histories export without OOM.
- **EU residency & French HDS (`Code de la santé publique Art. L1111-8`):** pin EU regions (`de.sentry.io`, EU compute/storage). If any French-facing backend persists identified health/addiction data in a care/medical context, **block production launch** until HDS-certified hosting or strict local-only/zero-knowledge architecture is explicitly validated by Diane + legal counsel.
- **Zero dark patterns & commercial copy lock:** backend billing/entitlement APIs never silently renew/upsell or ignore cancellation requests; Diane explicitly validates any commercial string before edit (`conversion-pages-and-copy-approval-doctrine.md`).

### Pressure Scenarios
- `PY-RES-001` (Silent timeout swallow): handler catches `ReadTimeout` and returns `{}`. Block; propagate `503` + structured correlation error.
- `PY-RES-002` (Blind `POST` retry): client retries `POST /payments` 3 times without `Idempotency-Key`. Block; require idempotency key or disable retry.
- `PY-RES-003` (Logging `stdout` in MCP server): Python MCP prints debug lines via `print(...)`. Block; redirect all logs to `stderr`.
- `PY-RES-004` (Health note in log filter): `logging.Filter` attaches `record.username` and raw craving note. Block (`P0 Blocker`); emit opaque IDs only.
- `PY-RES-005` (Sync `requests` in FastAPI `async def`): stalls all concurrent users. Block; inject lifespan `httpx.AsyncClient`.
