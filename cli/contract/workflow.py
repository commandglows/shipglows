"""Persisted resumable workflow engine with SQLite WAL checkpoints, OS locks, budgets, and stop-latch."""

from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import time
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .envelope import build_error_envelope, build_success_envelope
from .path_confinement import WINDOWS_RESERVED_DEVICE_NAMES, is_reparse_or_symlink
from .redaction import ensure_private_dir, ensure_storable_json, protect_private_path, redact
from .runner import DEFAULT_TIMEOUT, ArgumentValidationError, _validate_object, invoke_operation
from .workflow_catalog import WORKFLOW_GOALS, get_workflow_catalog

if os.name == "nt":
    import msvcrt
else:
    import fcntl

StepExecutor = Callable[[str, dict[str, Any], float], tuple[dict[str, Any], int]]

DEFAULT_MAX_STEPS = 20
DEFAULT_MAX_RETRIES = 1
DEFAULT_MAX_SECONDS = 300.0
HUMAN_HANDOFF_CODES = frozenset({"AUTH_REQUIRED", "APPROVAL_REQUIRED", "PERMISSION_DENIED"})
RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
_RUN_UPDATE_COLUMNS = frozenset({
    "status",
    "current_step_index",
    "steps_executed",
    "stop_requested",
    "stopped_by",
    "stop_reason",
    "last_error_code",
    "last_error_message",
    "outcome_unknown",
    "updated_at",
    "finished_at",
    "elapsed_seconds",
})
_STEP_UPDATE_COLUMNS = frozenset({
    "status",
    "attempts",
    "input_json",
    "output_json",
    "error_code",
    "error_message",
    "started_at",
    "finished_at",
})


class WorkflowError(RuntimeError):
    """Structured workflow failure mapped to a registered ShipGlows error code."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        run_id: str | None = None,
        next_actions: list[str] | None = None,
        operator_actions: list[str] | None = None,
        forbidden_next_fragments: tuple[str, ...] = (),
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.run_id = run_id
        self.next_actions = next_actions or []
        self.operator_actions = operator_actions or []
        self.forbidden_next_fragments = forbidden_next_fragments
        self.data = data


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"


def resolve_state_dir(state_dir: Path | None = None) -> Path:
    if state_dir is not None:
        root = Path(state_dir).expanduser().resolve()
    else:
        env_dir = os.environ.get("SHIPGLOWS_WORKFLOW_STATE_DIR", "").strip()
        root = Path(env_dir).expanduser().resolve() if env_dir else (Path.home() / ".shipglows" / "state").resolve()
    return root


@contextmanager
def workflow_execution_lock(state_dir: Path, run_id: str):
    """Acquire a non-blocking OS advisory lock for one run_id; auto-released on process exit/crash."""
    if (
        not isinstance(run_id, str)
        or not RUN_ID_RE.fullmatch(run_id)
        or run_id.lower() in WINDOWS_RESERVED_DEVICE_NAMES
    ):
        raise WorkflowError("INVALID_PARAM", f"Invalid workflow run_id: {run_id!r}")
    locks_dir = ensure_private_dir(state_dir / "locks")
    lock_path = locks_dir / f"{run_id}.lock"
    if is_reparse_or_symlink(lock_path):
        raise WorkflowError("LOCAL_IO_ERROR", f"Lock path must not be a symlink: {lock_path}")

    flags = os.O_CREAT | os.O_RDWR
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(lock_path), flags, 0o600)
    acquired = False
    try:
        if os.name == "nt":
            # Ensure byte 0 exists and seek to 0 before both LK_NBLCK and LK_UNLCK.
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"0")
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                acquired = True
            except OSError:
                raise WorkflowError(
                    "WORKFLOW_BUSY",
                    f"Workflow run {run_id} is currently being executed by another process.",
                    run_id=run_id,
                    next_actions=[f"shipglows workflow status {run_id}"],
                ) from None
        else:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except OSError:
                raise WorkflowError(
                    "WORKFLOW_BUSY",
                    f"Workflow run {run_id} is currently being executed by another process.",
                    run_id=run_id,
                    next_actions=[f"shipglows workflow status {run_id}"],
                ) from None
        yield lock_path
    finally:
        if acquired:
            try:
                if os.name == "nt":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
        os.close(fd)


class WorkflowStore:
    """SQLite WAL checkpoint store for workflow runs and steps."""

    def __init__(self, state_dir: Path | None = None) -> None:
        self.state_dir = resolve_state_dir(state_dir)
        ensure_private_dir(self.state_dir)
        self.db_path = self.state_dir / "workflows.db"
        for candidate in (self.db_path, Path(f"{self.db_path}-wal"), Path(f"{self.db_path}-shm")):
            if is_reparse_or_symlink(candidate):
                raise WorkflowError("LOCAL_IO_ERROR", f"Workflow database path must not be a symlink: {candidate}")
        self._init_schema()
        protect_private_path(self.db_path, is_dir=False)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workflow_runs (
                    run_id TEXT PRIMARY KEY,
                    goal TEXT NOT NULL,
                    status TEXT NOT NULL,
                    inputs_json TEXT NOT NULL,
                    budget_json TEXT NOT NULL,
                    current_step_index INTEGER NOT NULL DEFAULT 0,
                    steps_executed INTEGER NOT NULL DEFAULT 0,
                    stop_requested INTEGER NOT NULL DEFAULT 0,
                    stopped_by TEXT NOT NULL DEFAULT '',
                    stop_reason TEXT NOT NULL DEFAULT '',
                    last_error_code TEXT,
                    last_error_message TEXT,
                    outcome_unknown INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    finished_at TEXT,
                    elapsed_seconds REAL NOT NULL DEFAULT 0.0
                );
                CREATE TABLE IF NOT EXISTS workflow_steps (
                    run_id TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    step_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    optional INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    input_json TEXT NOT NULL,
                    output_json TEXT,
                    error_code TEXT,
                    error_message TEXT,
                    started_at TEXT,
                    finished_at TEXT,
                    PRIMARY KEY (run_id, step_index),
                    FOREIGN KEY (run_id) REFERENCES workflow_runs(run_id) ON DELETE CASCADE
                );
                """
            )

    def create_run(
        self,
        goal: str,
        inputs: dict[str, Any],
        budget: dict[str, Any],
        steps: list[dict[str, Any]],
        *,
        initial_status: str = "running",
    ) -> str:
        run_id = f"wfr_{secrets.token_hex(8)}"
        now = _utc_now()
        with self._connect() as conn:
            conn.execute("BEGIN")
            try:
                conn.execute(
                    """
                    INSERT INTO workflow_runs (
                        run_id, goal, status, inputs_json, budget_json,
                        current_step_index, steps_executed, stop_requested, stopped_by,
                        stop_reason, created_at, updated_at, finished_at, elapsed_seconds
                    ) VALUES (?, ?, ?, ?, ?, 0, 0, 0, '', '', ?, ?, ?, 0.0)
                    """,
                    (
                        run_id,
                        goal,
                        initial_status,
                        json.dumps(redact(inputs), ensure_ascii=False, allow_nan=False),
                        json.dumps(budget, ensure_ascii=False, allow_nan=False),
                        now,
                        now,
                        now if initial_status == "pending" else None,
                    ),
                )
                for idx, step in enumerate(steps):
                    conn.execute(
                        """
                        INSERT INTO workflow_steps (
                            run_id, step_index, step_id, operation_id, optional, status, attempts, input_json
                        ) VALUES (?, ?, ?, ?, ?, 'pending', 0, ?)
                        """,
                        (
                            run_id,
                            idx,
                            step["step_id"],
                            step["operation_id"],
                            1 if step.get("optional") else 0,
                            json.dumps(redact(step.get("arguments") or {}), ensure_ascii=False, allow_nan=False),
                        ),
                    )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return run_id

    def get_run(self, run_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM workflow_runs WHERE run_id = ?", (run_id,)).fetchone()
            if row is None:
                raise WorkflowError("NOT_FOUND", f"Workflow run not found: {run_id}", run_id=run_id)
            step_rows = conn.execute(
                "SELECT * FROM workflow_steps WHERE run_id = ? ORDER BY step_index ASC",
                (run_id,),
            ).fetchall()
        return self._hydrate_run(row, step_rows)

    def list_runs(self, *, status: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        query = "SELECT * FROM workflow_runs"
        params: list[Any] = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        results = []
        for row in rows:
            results.append({
                "run_id": row["run_id"],
                "goal": row["goal"],
                "status": row["status"],
                "current_step_index": row["current_step_index"],
                "steps_executed": row["steps_executed"],
                "stop_requested": bool(row["stop_requested"]),
                "stopped_by": row["stopped_by"] or None,
                "last_error_code": row["last_error_code"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "finished_at": row["finished_at"],
            })
        return results

    def _hydrate_run(self, row: sqlite3.Row, step_rows: list[sqlite3.Row]) -> dict[str, Any]:
        steps = []
        for step in step_rows:
            steps.append({
                "step_index": step["step_index"],
                "step_id": step["step_id"],
                "operation_id": step["operation_id"],
                "optional": bool(step["optional"]),
                "status": step["status"],
                "attempts": step["attempts"],
                "inputs": json.loads(step["input_json"]),
                "output": json.loads(step["output_json"]) if step["output_json"] else None,
                "error_code": step["error_code"],
                "error_message": step["error_message"],
                "started_at": step["started_at"],
                "finished_at": step["finished_at"],
            })
        return {
            "run_id": row["run_id"],
            "goal": row["goal"],
            "status": row["status"],
            "inputs": json.loads(row["inputs_json"]),
            "budget": json.loads(row["budget_json"]),
            "current_step_index": row["current_step_index"],
            "steps_executed": row["steps_executed"],
            "stop_requested": bool(row["stop_requested"]),
            "stopped_by": row["stopped_by"] or None,
            "stop_reason": row["stop_reason"] or None,
            "last_error_code": row["last_error_code"],
            "last_error_message": row["last_error_message"],
            "outcome_unknown": bool(row["outcome_unknown"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "finished_at": row["finished_at"],
            "elapsed_seconds": row["elapsed_seconds"],
            "steps": steps,
        }

    def update_run(self, run_id: str, **fields: Any) -> None:
        if not fields:
            return
        unknown = set(fields) - _RUN_UPDATE_COLUMNS
        if unknown:
            raise WorkflowError("INTERNAL_ERROR", f"Unsupported workflow_runs columns: {sorted(unknown)}")
        for text_col in ("last_error_message", "stop_reason"):
            if isinstance(fields.get(text_col), str):
                fields[text_col] = redact(fields[text_col])
        fields["updated_at"] = _utc_now()
        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = [*fields.values(), run_id]
        with self._connect() as conn:
            conn.execute(f"UPDATE workflow_runs SET {assignments} WHERE run_id = ?", values)

    def update_step(self, run_id: str, step_index: int, **fields: Any) -> None:
        if not fields:
            return
        unknown = set(fields) - _STEP_UPDATE_COLUMNS
        if unknown:
            raise WorkflowError("INTERNAL_ERROR", f"Unsupported workflow_steps columns: {sorted(unknown)}")
        if isinstance(fields.get("error_message"), str):
            fields["error_message"] = redact(fields["error_message"])
        if "output_json" in fields and not isinstance(fields["output_json"], str) and fields["output_json"] is not None:
            fields["output_json"] = json.dumps(redact(fields["output_json"]), ensure_ascii=False, allow_nan=False)
        if "input_json" in fields and not isinstance(fields["input_json"], str):
            fields["input_json"] = json.dumps(redact(fields["input_json"]), ensure_ascii=False, allow_nan=False)
        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = [*fields.values(), run_id, step_index]
        with self._connect() as conn:
            conn.execute(
                f"UPDATE workflow_steps SET {assignments} WHERE run_id = ? AND step_index = ?",
                values,
            )

    def is_stop_requested(self, run_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT stop_requested FROM workflow_runs WHERE run_id = ?", (run_id,)).fetchone()
        return bool(row and row["stop_requested"])

    def request_operator_stop(self, run_id: str, reason: str = "") -> dict[str, Any]:
        run = self.get_run(run_id)
        now = _utc_now()
        updates: dict[str, Any] = {
            "stop_requested": 1,
            "stopped_by": "operator",
            "stop_reason": reason or "Stopped by operator request.",
            "last_error_code": "STOPPED_BY_OPERATOR",
            "last_error_message": reason or "Stopped by operator request.",
        }
        if run["status"] != "running":
            updates["status"] = "stopped"
            updates["finished_at"] = now
        self.update_run(run_id, **updates)
        return self.get_run(run_id)


def _validate_goal_inputs(goal: str, inputs: Mapping[str, Any] | None) -> dict[str, Any]:
    if goal not in WORKFLOW_GOALS:
        raise WorkflowError(
            "NOT_FOUND",
            f"Unknown workflow goal {goal!r}.",
            next_actions=["shipglows workflow catalog"],
        )
    raw = dict(inputs or {})
    try:
        ensure_storable_json(raw, path="inputs")
        return _validate_object(raw, WORKFLOW_GOALS[goal]["input_schema"], "inputs")
    except (ValueError, ArgumentValidationError) as exc:
        raise WorkflowError("INVALID_PARAM", str(exc)) from exc


def _plan_goal_steps(goal: str, inputs: dict[str, Any]) -> list[dict[str, Any]]:
    project = inputs.get("project")
    offline = bool(inputs.get("offline", False))

    if goal == "project_health_check":
        env_args = {"project": project} if project else {}
        plan_args = {**env_args, **({"offline": True} if offline else {})}
        steps = [
            {"step_id": "env_inspect", "operation_id": "env.inspect", "arguments": env_args, "optional": False},
            {"step_id": "env_plan", "operation_id": "env.plan", "arguments": plan_args, "optional": False},
            {"step_id": "private_data_status", "operation_id": "private_data.status", "arguments": {}, "optional": False},
        ]
        if inputs.get("include_stack"):
            steps.append({
                "step_id": "stack_scan",
                "operation_id": "stack.scan",
                "arguments": {"project": project or "."},
                "optional": True,
            })
        if inputs.get("include_doctor"):
            steps.append({
                "step_id": "devserver_doctor",
                "operation_id": "devserver.doctor",
                "arguments": {},
                "optional": True,
            })
        return steps

    if goal == "environment_prepare_verify":
        env_args = {"project": project} if project else {}
        plan_args = {**env_args, **({"offline": True} if offline else {})}
        apply_args = {**plan_args}
        if inputs.get("plan_digest"):
            apply_args["plan_digest"] = inputs["plan_digest"]
        return [
            {"step_id": "env_prepare", "operation_id": "env.prepare", "arguments": env_args, "optional": False},
            {"step_id": "env_inspect", "operation_id": "env.inspect", "arguments": env_args, "optional": False},
            {"step_id": "env_plan", "operation_id": "env.plan", "arguments": plan_args, "optional": False},
            {"step_id": "env_apply", "operation_id": "env.apply", "arguments": apply_args, "optional": True},
            {"step_id": "env_verify", "operation_id": "env.verify", "arguments": plan_args, "optional": False},
        ]

    if goal == "doc_governed_patch":
        steps = [
            {"step_id": "doc_inspect", "operation_id": "doc.inspect", "arguments": {"file": inputs["file"]}, "optional": False},
            {
                "step_id": "doc_check",
                "operation_id": "doc.apply",
                "arguments": {"file": inputs["file"], "ops_file": inputs["operations_file"], "check": True},
                "optional": False,
            },
        ]
        if inputs.get("confirm_apply"):
            steps.append({
                "step_id": "doc_apply",
                "operation_id": "doc.apply",
                "arguments": {"file": inputs["file"], "ops_file": inputs["operations_file"], "check": False},
                "optional": False,
            })
        else:
            steps.append({
                "step_id": "doc_apply",
                "operation_id": "doc.apply",
                "arguments": {"file": inputs["file"], "ops_file": inputs["operations_file"], "check": False},
                "optional": True,
            })
        return steps

    # research_brief_fetch
    search_args: dict[str, Any] = {
        "queries": [inputs["query"]],
        "max_results": int(inputs.get("max_results", 3)),
    }
    fetch_args: dict[str, Any] = {
        "max_chars": int(inputs.get("max_chars", 15000)),
        "max_fetch_urls": int(inputs.get("max_fetch_urls", 2)),
    }
    return [
        {"step_id": "web_search", "operation_id": "web.search", "arguments": search_args, "optional": False},
        {"step_id": "web_fetch", "operation_id": "web.fetch", "arguments": fetch_args, "optional": True},
    ]


def _default_executor(operation_id: str, arguments: dict[str, Any], timeout: float) -> tuple[dict[str, Any], int]:
    return invoke_operation(operation_id, arguments, timeout=timeout)


def _prepare_dynamic_step(
    run: dict[str, Any],
    step: dict[str, Any],
    completed_outputs: dict[str, Any],
) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
    """Resolve data-dependent step arguments or signal skip / human approval pause.

    Returns: (arguments, skip_reason, pause_envelope_override)
    """
    args = dict(step["inputs"])
    goal = run["goal"]
    step_id = step["step_id"]

    if goal == "environment_prepare_verify" and step_id == "env_apply":
        if args.get("plan_digest"):
            return args, None, None
        plan_payload = (completed_outputs.get("env_plan") or {}).get("plan") or {}
        if not plan_payload.get("executable"):
            return args, "Plan has no executable operations; skipping env.apply.", None
        digest = plan_payload.get("digest") or ""
        pause_env = build_error_envelope(
            "env.apply",
            "APPROVAL_REQUIRED",
            f"Environment plan {digest} is executable and requires explicit operator approval before applying.",
            operator_actions=[
                f"Review the environment plan and resume with inputs.plan_digest={digest} (or run `shipglows env apply --plan-digest {digest}`)."
            ],
        )
        return args, None, pause_env

    if goal == "doc_governed_patch" and step_id in {"doc_check", "doc_apply"}:
        inspect_payload = completed_outputs.get("doc_inspect") or {}
        sha = inspect_payload.get("sha256")
        if sha and not args.get("base_sha256"):
            args["base_sha256"] = sha
        if step_id == "doc_apply" and not run["inputs"].get("confirm_apply"):
            pause_env = build_error_envelope(
                "doc.apply",
                "APPROVAL_REQUIRED",
                "Dry-run patch validation passed; explicit confirmation (`confirm_apply=true`) is required to write the document.",
                operator_actions=[
                    "Review the doc_check dry-run result and run `doc.apply` explicitly without `--check` if approved."
                ],
            )
            return args, None, pause_env

    if goal == "research_brief_fetch" and step_id == "web_fetch":
        max_urls = int(args.pop("max_fetch_urls", 2))
        if max_urls <= 0:
            return args, "max_fetch_urls is 0; skipping web.fetch.", None
        search_payload = completed_outputs.get("web_search") or {}
        results = search_payload.get("results") or []
        urls = [item["url"] for item in results if isinstance(item, dict) and isinstance(item.get("url"), str)][:max_urls]
        if not urls:
            return args, "No URLs returned by web.search; skipping web.fetch.", None
        args["urls"] = urls

    return args, None, None


def _run_hints(run: dict[str, Any]) -> tuple[list[str], list[str], tuple[str, ...]]:
    status = run["status"]
    run_id = run["run_id"]
    if run.get("stopped_by") == "operator" or status == "stopped":
        return (
            [],
            [
                f"Workflow {run_id} was stopped by the operator. Confirm explicitly (`--confirm-resume`) only if you want to resume it."
            ],
            ("workflow resume",),
        )
    if status == "waiting_input":
        return (
            [],
            [
                run.get("last_error_message")
                or f"Workflow {run_id} is awaiting operator action before resuming."
            ],
            (),
        )
    if status == "failed":
        if run.get("outcome_unknown"):
            return (
                [],
                [
                    f"Workflow {run_id} stopped after a write timeout with unknown outcome. Verify target state before resuming."
                ],
                (),
            )
        if run.get("last_error_code") == "BUDGET_EXCEEDED":
            return (
                [],
                [
                    f"Workflow {run_id} reached its budget limit. Inspect partial step outputs before increasing limits and resuming."
                ],
                (),
            )
        return ([f"shipglows workflow resume {run_id}"], [], ())
    return ([], [], ())


def _execute_run(
    store: WorkflowStore,
    run_id: str,
    *,
    executor: StepExecutor = _default_executor,
    max_seconds_override: float | None = None,
) -> dict[str, Any]:
    with workflow_execution_lock(store.state_dir, run_id):
        run = store.get_run(run_id)
        budget = dict(run["budget"])
        max_steps = int(budget.get("max_steps", DEFAULT_MAX_STEPS))
        max_retries = int(budget.get("max_retries", DEFAULT_MAX_RETRIES))
        max_seconds = float(max_seconds_override if max_seconds_override is not None else budget.get("max_seconds", DEFAULT_MAX_SECONDS))
        started_wall = time.monotonic()
        prior_elapsed = float(run.get("elapsed_seconds") or 0.0)
        steps_executed = int(run.get("steps_executed") or 0)

        store.update_run(run_id, status="running", last_error_code=None, last_error_message=None, finished_at=None)
        completed_outputs: dict[str, Any] = {
            step["step_id"]: step["output"]
            for step in run["steps"]
            if step["status"] == "completed" and isinstance(step.get("output"), dict)
        }

        for step in run["steps"]:
            idx = step["step_index"]
            if step["status"] in ("completed", "skipped"):
                continue

            if store.is_stop_requested(run_id):
                elapsed = prior_elapsed + (time.monotonic() - started_wall)
                store.update_run(
                    run_id,
                    status="stopped",
                    stopped_by="operator",
                    current_step_index=idx,
                    steps_executed=steps_executed,
                    elapsed_seconds=elapsed,
                    finished_at=_utc_now(),
                    last_error_code="STOPPED_BY_OPERATOR",
                    last_error_message="Stopped at operator checkpoint before next step.",
                )
                return store.get_run(run_id)

            elapsed = prior_elapsed + (time.monotonic() - started_wall)
            if steps_executed >= max_steps or (time.monotonic() - started_wall) >= max_seconds:
                reason = (
                    f"Step budget reached ({steps_executed}/{max_steps})."
                    if steps_executed >= max_steps
                    else f"Wall-clock budget reached ({max_seconds:g}s)."
                )
                store.update_run(
                    run_id,
                    status="failed",
                    stopped_by="budget",
                    current_step_index=idx,
                    steps_executed=steps_executed,
                    elapsed_seconds=elapsed,
                    finished_at=_utc_now(),
                    last_error_code="BUDGET_EXCEEDED",
                    last_error_message=reason,
                )
                return store.get_run(run_id)

            store.update_run(run_id, current_step_index=idx)
            dyn_args, skip_reason, pause_env = _prepare_dynamic_step(run, step, completed_outputs)
            if skip_reason is not None:
                now = _utc_now()
                store.update_step(
                    run_id, idx,
                    status="skipped",
                    started_at=now,
                    finished_at=now,
                    output_json={"skipped": True, "reason": skip_reason},
                )
                continue

            if pause_env is not None:
                now = _utc_now()
                err = pause_env["error"]
                elapsed = prior_elapsed + (time.monotonic() - started_wall)
                store.update_step(
                    run_id, idx,
                    status="waiting_input",
                    input_json=dyn_args,
                    started_at=now,
                    finished_at=now,
                    error_code=err["code"],
                    error_message=err["message"],
                )
                store.update_run(
                    run_id,
                    status="waiting_input",
                    current_step_index=idx,
                    steps_executed=steps_executed,
                    elapsed_seconds=elapsed,
                    last_error_code=err["code"],
                    last_error_message=err["message"],
                )
                return store.get_run(run_id)

            attempts = int(step["attempts"])
            step_started = step["started_at"] or _utc_now()
            store.update_step(run_id, idx, status="running", input_json=dyn_args, started_at=step_started)

            while True:
                if store.is_stop_requested(run_id):
                    elapsed = prior_elapsed + (time.monotonic() - started_wall)
                    store.update_step(run_id, idx, status="pending", attempts=attempts)
                    store.update_run(
                        run_id,
                        status="stopped",
                        stopped_by="operator",
                        current_step_index=idx,
                        steps_executed=steps_executed,
                        elapsed_seconds=elapsed,
                        finished_at=_utc_now(),
                        last_error_code="STOPPED_BY_OPERATOR",
                        last_error_message="Stopped by operator before step attempt.",
                    )
                    return store.get_run(run_id)

                remaining_timeout = max(1.0, min(DEFAULT_TIMEOUT, max_seconds - (time.monotonic() - started_wall)))
                attempts += 1
                steps_executed += 1
                env, _rc = executor(step["operation_id"], dyn_args, remaining_timeout)

                if env.get("ok"):
                    step_data = env.get("data")
                    store.update_step(
                        run_id, idx,
                        status="completed",
                        attempts=attempts,
                        output_json=step_data,
                        error_code=None,
                        error_message=None,
                        finished_at=_utc_now(),
                    )
                    if isinstance(step_data, dict):
                        completed_outputs[step["step_id"]] = step_data
                    break

                err = env.get("error") or {}
                err_code = str(err.get("code") or "INTERNAL_ERROR")
                err_msg = str(err.get("message") or "Step failed.")
                details = err.get("details") or {}
                recoverable = bool(err.get("recoverable"))
                replay_safe = bool(details.get("replay_safe"))
                outcome_unknown = bool(details.get("outcome_unknown"))
                elapsed = prior_elapsed + (time.monotonic() - started_wall)

                if err_code in HUMAN_HANDOFF_CODES:
                    store.update_step(
                        run_id, idx,
                        status="waiting_input",
                        attempts=attempts,
                        output_json=env.get("data"),
                        error_code=err_code,
                        error_message=err_msg,
                        finished_at=_utc_now(),
                    )
                    store.update_run(
                        run_id,
                        status="waiting_input",
                        current_step_index=idx,
                        steps_executed=steps_executed,
                        elapsed_seconds=elapsed,
                        last_error_code=err_code,
                        last_error_message=err_msg,
                    )
                    return store.get_run(run_id)

                if outcome_unknown:
                    store.update_step(
                        run_id, idx,
                        status="failed",
                        attempts=attempts,
                        output_json=env.get("data"),
                        error_code=err_code,
                        error_message=err_msg,
                        finished_at=_utc_now(),
                    )
                    store.update_run(
                        run_id,
                        status="failed",
                        stopped_by="error",
                        current_step_index=idx,
                        steps_executed=steps_executed,
                        elapsed_seconds=elapsed,
                        finished_at=_utc_now(),
                        outcome_unknown=1,
                        last_error_code=err_code,
                        last_error_message=err_msg,
                    )
                    return store.get_run(run_id)

                # Retry ONLY when recoverable AND proven replay_safe AND within budgets.
                retries_used = attempts - 1
                if (
                    recoverable
                    and replay_safe
                    and retries_used < max_retries
                    and steps_executed < max_steps
                    and (time.monotonic() - started_wall) < max_seconds
                ):
                    continue

                store.update_step(
                    run_id, idx,
                    status="failed",
                    attempts=attempts,
                    output_json=env.get("data"),
                    error_code=err_code,
                    error_message=err_msg,
                    finished_at=_utc_now(),
                )
                store.update_run(
                    run_id,
                    status="failed",
                    stopped_by="error",
                    current_step_index=idx,
                    steps_executed=steps_executed,
                    elapsed_seconds=elapsed,
                    finished_at=_utc_now(),
                    last_error_code=err_code,
                    last_error_message=err_msg,
                )
                return store.get_run(run_id)

        elapsed = prior_elapsed + (time.monotonic() - started_wall)
        store.update_run(
            run_id,
            status="completed",
            current_step_index=len(run["steps"]),
            steps_executed=steps_executed,
            elapsed_seconds=elapsed,
            finished_at=_utc_now(),
            last_error_code=None,
            last_error_message=None,
        )
        return store.get_run(run_id)


def start_workflow(
    goal: str,
    inputs: Mapping[str, Any] | None = None,
    *,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    max_seconds: float = DEFAULT_MAX_SECONDS,
    dry_run: bool = False,
    state_dir: Path | None = None,
    executor: StepExecutor = _default_executor,
) -> dict[str, Any]:
    """Create and execute (or dry-run plan) a persisted workflow run."""
    if max_steps < 1 or max_retries < 0 or max_seconds <= 0:
        raise WorkflowError("INVALID_PARAM", "Workflow budgets must satisfy max_steps>=1, max_retries>=0, max_seconds>0.")
    clean_inputs = _validate_goal_inputs(goal, inputs)
    steps = _plan_goal_steps(goal, clean_inputs)
    budget = {"max_steps": max_steps, "max_retries": max_retries, "max_seconds": max_seconds}
    store = WorkflowStore(state_dir)
    run_id = store.create_run(
        goal, clean_inputs, budget, steps, initial_status="pending" if dry_run else "running",
    )
    if dry_run:
        return store.get_run(run_id)
    return _execute_run(store, run_id, executor=executor)


def resume_workflow(
    run_id: str,
    *,
    confirm_resume: bool = False,
    max_seconds: float | None = None,
    state_dir: Path | None = None,
    executor: StepExecutor = _default_executor,
) -> dict[str, Any]:
    """Resume a persisted workflow run while enforcing the operator stop-latch."""
    if max_seconds is not None and max_seconds <= 0:
        raise WorkflowError("INVALID_PARAM", "--max-seconds must be > 0.")
    store = WorkflowStore(state_dir)
    run = store.get_run(run_id)
    if run["status"] == "completed":
        return run
    if (run.get("stopped_by") == "operator" or run["status"] == "stopped") and not confirm_resume:
        raise WorkflowError(
            "STOPPED_BY_OPERATOR",
            f"Workflow run {run_id} was stopped by the operator and will not resume automatically.",
            run_id=run_id,
            next_actions=[],
            operator_actions=[
                f"Confirm explicitly with `shipglows workflow resume {run_id} --confirm-resume` only if you want to resume this stopped run."
            ],
            forbidden_next_fragments=("workflow resume",),
            data=run,
        )
    if run.get("stopped_by") == "operator" or run["status"] == "stopped":
        store.update_run(run_id, stop_requested=0, stopped_by="", stop_reason="")
    return _execute_run(store, run_id, executor=executor, max_seconds_override=max_seconds)


def status_workflow(run_id: str, *, state_dir: Path | None = None) -> dict[str, Any]:
    return WorkflowStore(state_dir).get_run(run_id)


def stop_workflow(run_id: str, *, reason: str = "", state_dir: Path | None = None) -> dict[str, Any]:
    return WorkflowStore(state_dir).request_operator_stop(run_id, reason=reason)


def list_workflows(*, status: str | None = None, limit: int = 20, state_dir: Path | None = None) -> list[dict[str, Any]]:
    return WorkflowStore(state_dir).list_runs(status=status, limit=limit)


def workflow_run_to_envelope(command: str, run: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Convert a workflow run snapshot into the canonical 7-key envelope and semantic status."""
    next_actions, operator_actions, forbidden = _run_hints(run)
    status = run["status"]
    if status in ("completed", "pending", "running"):
        return (
            build_success_envelope(
                command,
                run,
                next_actions=next_actions,
                operator_actions=operator_actions,
                forbidden_next_fragments=forbidden,
            ),
            0,
        )
    if status == "stopped":
        return (
            build_error_envelope(
                command,
                "STOPPED_BY_OPERATOR",
                run.get("stop_reason") or "Workflow run was stopped by the operator.",
                data=run,
                next_actions=next_actions,
                operator_actions=operator_actions,
                forbidden_next_fragments=forbidden,
            ),
            1,
        )
    err_code = run.get("last_error_code") or ("APPROVAL_REQUIRED" if status == "waiting_input" else "UNAVAILABLE")
    err_msg = run.get("last_error_message") or f"Workflow ended with status {status}."
    outcome_unknown = bool(run.get("outcome_unknown"))
    return (
        build_error_envelope(
            command,
            err_code,
            err_msg,
            replay_safe=not outcome_unknown,
            outcome_unknown=outcome_unknown,
            data=run,
            next_actions=next_actions,
            operator_actions=operator_actions,
            forbidden_next_fragments=forbidden,
        ),
        1,
    )


def catalog_envelope() -> dict[str, Any]:
    return build_success_envelope("workflow.catalog", {"goals": get_workflow_catalog()})
