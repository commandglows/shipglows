"""Registry-driven error metadata and semantic sysexit mappings for ShipGlows core CLIs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class ErrorSpec:
    """Authoritative metadata for one ShipGlows CLI error code."""

    code: str
    message: str
    recoverable: bool
    replay_safe: bool
    sysexit: int
    default_recovery_action: str
    operator_action: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        if payload["operator_action"] is None:
            payload.pop("operator_action")
        return payload


ERROR_CODES: dict[str, ErrorSpec] = {
    "INVALID_PARAM": ErrorSpec(
        code="INVALID_PARAM",
        message="Invalid command arguments or input payload.",
        recoverable=True,
        replay_safe=True,
        sysexit=64,
        default_recovery_action="Inspect the command schema (`shipglows schema`) and correct the parameters.",
    ),
    "UNSUPPORTED_COMMAND": ErrorSpec(
        code="UNSUPPORTED_COMMAND",
        message="Unknown or unsupported command or operation identifier.",
        recoverable=True,
        replay_safe=True,
        sysexit=64,
        default_recovery_action="Run `shipglows schema` to list supported operations and arguments.",
    ),
    "CONTRACT_ERROR": ErrorSpec(
        code="CONTRACT_ERROR",
        message="Input artifact, manifest, or patch violates its closed contract.",
        recoverable=False,
        replay_safe=True,
        sysexit=65,
        default_recovery_action="Fix the violating manifest, patch, or document structure before retrying.",
    ),
    "CONFIG_INVALID": ErrorSpec(
        code="CONFIG_INVALID",
        message="Local configuration file is corrupt or contains invalid settings.",
        recoverable=False,
        replay_safe=True,
        sysexit=78,
        default_recovery_action="Repair or reset the local configuration file before rerunning.",
    ),
    "AUTH_REQUIRED": ErrorSpec(
        code="AUTH_REQUIRED",
        message="Authentication or provider credentials are missing or expired.",
        recoverable=True,
        replay_safe=True,
        sysexit=77,
        default_recovery_action="Complete the interactive provider login flow or load Doppler credentials.",
        operator_action="Sign in interactively to the required provider or supply credentials via Doppler, then retry.",
    ),
    "PERMISSION_DENIED": ErrorSpec(
        code="PERMISSION_DENIED",
        message="Caller is not authorized to access or modify this resource.",
        recoverable=False,
        replay_safe=True,
        sysexit=77,
        default_recovery_action="Verify ownership, host permissions, or private-data capability declarations.",
        operator_action="Verify your account ownership or local permissions before retrying.",
    ),
    "APPROVAL_REQUIRED": ErrorSpec(
        code="APPROVAL_REQUIRED",
        message="Explicit operator confirmation or plan-digest approval is required.",
        recoverable=True,
        replay_safe=True,
        sysexit=77,
        default_recovery_action="Review the generated plan or action and confirm explicitly.",
        operator_action="Review the proposed plan/changes and re-run with explicit confirmation (digest or apply flag).",
    ),
    "STALE_PLAN": ErrorSpec(
        code="STALE_PLAN",
        message="The reviewed plan digest no longer matches the current project state.",
        recoverable=True,
        replay_safe=True,
        sysexit=65,
        default_recovery_action="Re-run plan generation, review the new digest, and submit the fresh digest.",
    ),
    "STALE_BASE": ErrorSpec(
        code="STALE_BASE",
        message="The target file changed since its base SHA-256 hash was inspected.",
        recoverable=True,
        replay_safe=True,
        sysexit=65,
        default_recovery_action="Re-inspect the target file to obtain the latest SHA-256 before patching.",
    ),
    "IDEMPOTENCY_CONFLICT": ErrorSpec(
        code="IDEMPOTENCY_CONFLICT",
        message="The supplied idempotency key was already used with a different payload.",
        recoverable=False,
        replay_safe=True,
        sysexit=65,
        default_recovery_action="Inspect the existing resource or generate a fresh idempotency key for a new request.",
    ),
    "NOT_FOUND": ErrorSpec(
        code="NOT_FOUND",
        message="The requested project, resource, section, or run identifier was not found.",
        recoverable=False,
        replay_safe=True,
        sysexit=65,
        default_recovery_action="Verify the identifier or search available candidates before retrying.",
    ),
    "NOT_SUPPORTED": ErrorSpec(
        code="NOT_SUPPORTED",
        message="This capability or operation is not supported on the current operating system or target.",
        recoverable=False,
        replay_safe=True,
        sysexit=69,
        default_recovery_action="Check `shipglows schema` for supported platforms and compatible operations.",
    ),
    "UNAVAILABLE": ErrorSpec(
        code="UNAVAILABLE",
        message="A required local service, runtime, or backend is currently unavailable.",
        recoverable=True,
        replay_safe=True,
        sysexit=69,
        default_recovery_action="Ensure the required runtime or local stack is started and healthy, then retry.",
    ),
    "DEPENDENCY_MISSING": ErrorSpec(
        code="DEPENDENCY_MISSING",
        message="A required external binary or toolchain dependency is not installed.",
        recoverable=True,
        replay_safe=True,
        sysexit=69,
        default_recovery_action="Install or activate the missing toolchain dependency before retrying.",
        operator_action="Install or activate the missing tool/SDK via the ShipGlows installer or toolchain command.",
    ),
    "ALL_PROVIDERS_FAILED": ErrorSpec(
        code="ALL_PROVIDERS_FAILED",
        message="Every configured search/fetch provider in the cascade failed or was skipped.",
        recoverable=True,
        replay_safe=True,
        sysexit=69,
        default_recovery_action="Check provider availability/keys or fall back to an alternative retrieval method.",
    ),
    "RATE_LIMITED": ErrorSpec(
        code="RATE_LIMITED",
        message="Upstream provider rate limit or quota threshold was reached.",
        recoverable=True,
        replay_safe=True,
        sysexit=75,
        default_recovery_action="Wait for the provider cooldown window and retry later.",
    ),
    "NETWORK_ERROR": ErrorSpec(
        code="NETWORK_ERROR",
        message="A network request failed or timed out.",
        recoverable=True,
        replay_safe=True,
        sysexit=75,
        default_recovery_action="Check network connectivity and retry when reachable.",
    ),
    "WORKFLOW_BUSY": ErrorSpec(
        code="WORKFLOW_BUSY",
        message="Another process already holds the execution lock for this workflow run.",
        recoverable=True,
        replay_safe=True,
        sysexit=75,
        default_recovery_action="Inspect progress with `shipglows workflow status <run_id>` and wait for completion.",
    ),
    "RESOURCE_BUSY": ErrorSpec(
        code="RESOURCE_BUSY",
        message="Another operation currently holds a lock on the target registry or resource.",
        recoverable=True,
        replay_safe=True,
        sysexit=75,
        default_recovery_action="Wait briefly for the concurrent operation to finish and retry.",
    ),
    "OPERATION_TIMEOUT": ErrorSpec(
        code="OPERATION_TIMEOUT",
        message="The operation did not complete within its allotted wall-clock timeout.",
        recoverable=False,
        replay_safe=False,
        sysexit=75,
        default_recovery_action="Inspect the target state before retrying; do not assume a mutating operation did not take effect.",
        operator_action="Verify whether the timed-out operation already completed on disk or remotely before retrying.",
    ),
    "OPERATION_CANCELLED": ErrorSpec(
        code="OPERATION_CANCELLED",
        message="The operation was interrupted or cancelled before completion.",
        recoverable=False,
        replay_safe=False,
        sysexit=75,
        default_recovery_action="Check current target state before deciding whether to resume or re-run.",
    ),
    "STOPPED_BY_OPERATOR": ErrorSpec(
        code="STOPPED_BY_OPERATOR",
        message="The workflow run was explicitly stopped by the operator.",
        recoverable=True,
        replay_safe=True,
        sysexit=75,
        default_recovery_action="Leave stopped until the operator explicitly confirms resumption.",
        operator_action="This run was stopped by operator request. Confirm explicitly (`--confirm-resume`) only if you want to resume it.",
    ),
    "BUDGET_EXCEEDED": ErrorSpec(
        code="BUDGET_EXCEEDED",
        message="Execution stopped because the configured step, retry, time, or credit budget was reached.",
        recoverable=False,
        replay_safe=True,
        sysexit=75,
        default_recovery_action="Inspect partial results/status and raise the explicit cap only if further spend/steps are intended.",
        operator_action="Review partial results and approve a higher budget if you want to proceed.",
    ),
    "REFUSED": ErrorSpec(
        code="REFUSED",
        message="The requested operation was refused by a safety or policy guard.",
        recoverable=False,
        replay_safe=True,
        sysexit=65,
        default_recovery_action="Address the specific safety or policy condition described in the error message.",
    ),
    "LOCAL_IO_ERROR": ErrorSpec(
        code="LOCAL_IO_ERROR",
        message="A local filesystem read, write, or lock operation failed.",
        recoverable=False,
        replay_safe=True,
        sysexit=74,
        default_recovery_action="Verify filesystem paths, permissions, and available disk space.",
    ),
    "INTERNAL_ERROR": ErrorSpec(
        code="INTERNAL_ERROR",
        message="An unexpected internal error occurred inside the CLI.",
        recoverable=False,
        replay_safe=False,
        sysexit=70,
        default_recovery_action="Inspect stderr diagnostics and report the defect if reproducible.",
    ),
}

DETERMINISTIC_ERROR_CODES = frozenset({
    "INVALID_PARAM",
    "UNSUPPORTED_COMMAND",
    "CONTRACT_ERROR",
    "CONFIG_INVALID",
    "PERMISSION_DENIED",
    "NOT_FOUND",
    "NOT_SUPPORTED",
    "REFUSED",
    "IDEMPOTENCY_CONFLICT",
})


def lookup_error_spec(code: str) -> ErrorSpec:
    """Return the registered ErrorSpec or raise KeyError for unregistered codes."""
    if code not in ERROR_CODES:
        raise KeyError(f"Unregistered ShipGlows CLI error code: {code!r}")
    return ERROR_CODES[code]


def resolve_exit_code(ok: bool, error_code: str | None = None, *, mode: str = "default") -> int:
    """Map ok/error_code to standard 0/1 or semantic sysexits codes."""
    if ok:
        return 0
    if mode == "default":
        return 1
    if mode != "sysexits":
        raise ValueError(f"Unsupported exit-codes mode: {mode!r}")
    if error_code and error_code in ERROR_CODES:
        return ERROR_CODES[error_code].sysexit
    return 70


def export_error_codes() -> dict[str, dict[str, Any]]:
    """Return a JSON-serializable map of all registered error codes."""
    return {code: spec.to_dict() for code, spec in sorted(ERROR_CODES.items())}
