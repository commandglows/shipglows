#!/usr/bin/env python3
"""CLI adapter for the ShipGlows environment control-plane foundation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from cli.environment.core import (  # type: ignore
        ApplyRefused,
        ContractError,
        apply_plan,
        build_plan,
        default_state_root,
        discover_project,
        observe_project,
        redact,
        status_project,
        verify_project,
    )
    from cli.environment.preparation import apply_preparation_plan, build_preparation_plan  # type: ignore
    from cli.environment.tool_catalog import ToolCatalogError  # type: ignore
else:
    from .core import (
        ApplyRefused,
        ContractError,
        apply_plan,
        build_plan,
        default_state_root,
        discover_project,
        observe_project,
        redact,
        status_project,
        verify_project,
    )
    from .preparation import apply_preparation_plan, build_preparation_plan
    from .tool_catalog import ToolCatalogError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shipglows env")
    parser.add_argument("command", choices=("inspect", "plan", "verify", "status", "apply", "prepare", "prepare-apply"))
    parser.add_argument("--project", default=".")
    parser.add_argument("--state-root")
    parser.add_argument("--plan-digest")
    parser.add_argument("--offline", action="store_true")
    return parser


def _emit(value, stream=None):
    if stream is None:
        stream = sys.stdout
    json.dump(redact(value), stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")


def _semantic_exit(status: str, management: str) -> int:
    if management == "unmanaged":
        return 0
    return 0 if status == "ready" else 4


def _load_cli_bridge():
    try:
        from cli.contract.cli_bridge import run_wrapped_main
        return run_wrapped_main
    except ImportError:
        for base in (Path(__file__).resolve().parents[1], Path(__file__).resolve().parents[2]):
            if (base / "contract" / "cli_bridge.py").is_file():
                if str(base.parent) not in sys.path:
                    sys.path.insert(0, str(base.parent))
                try:
                    from cli.contract.cli_bridge import run_wrapped_main
                    return run_wrapped_main
                except ImportError:
                    pass
    return None


def _resolve_env_command(argv: list[str]) -> str:
    for token in argv:
        if not token.startswith("-"):
            return f"env.{token.replace('-', '_')}"
    return "env"


def _classify_env_error(exit_code: int, message: str, stdout_data: Any, native_code: str | None) -> dict[str, Any]:
    if exit_code == 4 and isinstance(stdout_data, dict):
        observed_status = ""
        state = stdout_data.get("state")
        if isinstance(state, dict):
            obs = state.get("observed")
            observed_status = str((obs.get("status") if isinstance(obs, dict) else state.get("status")) or "")
        if observed_status in {"blocked", "pending", "incompatible"}:
            return {
                "code": "DEPENDENCY_MISSING",
                "message": f"Environment status is {observed_status}.",
                "recoverable": True,
                "recovery_action": "Run `shipglows env plan` (or `prepare`) to inspect missing or blocking requirements.",
                "next_actions": ["shipglows env plan --envelope"],
            }
        return {
            "code": "UNAVAILABLE",
            "message": f"Environment status is {observed_status or 'not_ready'}.",
            "recoverable": True,
            "recovery_action": "Run `shipglows env plan` and `shipglows env verify` to reconcile state.",
            "next_actions": ["shipglows env plan --envelope"],
        }
    refused_map = {
        "stale_plan": "STALE_PLAN",
        "backend_drift": "STALE_PLAN",
        "wrong_approval": "APPROVAL_REQUIRED",
        "no_active_backend": "NOT_SUPPORTED",
        "plan_blocked": "REFUSED",
        "backend_timeout": "OPERATION_TIMEOUT",
        "backend_offline": "UNAVAILABLE",
        "backend_failed": "UNAVAILABLE",
        "contract_error": "CONTRACT_ERROR",
    }
    mapped = refused_map.get(native_code or "")
    if mapped is None:
        mapped = "INVALID_PARAM" if exit_code == 2 else ("CONTRACT_ERROR" if exit_code == 2 else "REFUSED")
    result: dict[str, Any] = {"code": mapped, "message": message}
    if mapped == "OPERATION_TIMEOUT":
        result["replay_safe"] = False
        result["outcome_unknown"] = True
    if mapped in {"STALE_PLAN", "APPROVAL_REQUIRED"}:
        result["next_actions"] = ["shipglows env plan --envelope"]
    return result


def _env_hints(exit_code: int, stdout_data: Any, clean_argv: list[str]) -> tuple[list[str], list[str]]:
    if exit_code != 0 or not isinstance(stdout_data, dict):
        return [], []
    cmd = stdout_data.get("command")
    if cmd == "plan" and isinstance(stdout_data.get("plan"), dict):
        digest = stdout_data["plan"].get("digest")
        executable = bool(stdout_data["plan"].get("executable"))
        if digest and executable:
            return (
                [],
                [f"Review the environment plan and explicitly approve execution with `--plan-digest {digest}`."],
            )
    if cmd == "prepare" and isinstance(stdout_data.get("digest"), str):
        digest = stdout_data["digest"]
        return (
            [],
            [f"Review the preparation plan and explicitly apply with `prepare-apply --plan-digest {digest}`."],
        )
    return [], []


def _legacy_main(argv=None) -> int:
    arguments = _parser().parse_args(argv)
    project = Path(arguments.project).expanduser().resolve()
    state_root = Path(arguments.state_root).expanduser().resolve() if arguments.state_root else default_state_root()
    exit_code = 0
    try:
        if arguments.command == "prepare":
            result = build_preparation_plan(project)
        elif arguments.command == "prepare-apply":
            if not arguments.plan_digest:
                raise ContractError("prepare-apply requires --plan-digest")
            result = apply_preparation_plan(project, arguments.plan_digest)
        elif arguments.command == "inspect":
            desired = discover_project(project)
            result = redact({"command": "inspect", "desired": desired, "observed": observe_project(desired), "mutated": False})
        elif arguments.command == "plan":
            result = redact(
                {
                    "command": "plan",
                    "plan": build_plan(discover_project(project), offline=arguments.offline),
                    "mutated": False,
                }
            )
        elif arguments.command == "verify":
            state = verify_project(project, state_root, offline=arguments.offline)
            result = {
                "command": "verify",
                "state": state,
                "mutated": True,
            }
            exit_code = _semantic_exit(state["observed"]["status"], state["management"])
        elif arguments.command == "status":
            state = status_project(project, state_root)
            result = redact({"command": "status", "state": state, "mutated": False})
            exit_code = _semantic_exit(state["status"], state.get("management", "unmanaged"))
        else:
            if not arguments.plan_digest:
                raise ApplyRefused(
                    "wrong_approval",
                    "apply requires the exact digest copied from a separately reviewed plan",
                )
            plan = build_plan(discover_project(project), offline=arguments.offline)
            applied = apply_plan(plan, arguments.plan_digest)
            result = redact({"command": "apply", "result": applied, "mutated": bool(applied.get("completed"))})
        _emit(result)
        return exit_code
    except ApplyRefused as exc:
        _emit({"command": arguments.command, "status": "refused", "code": exc.code, "message": str(exc), "mutated": False})
        return 3
    except (ContractError, ToolCatalogError) as exc:
        _emit({"command": arguments.command, "status": "invalid", "code": "contract_error", "message": str(exc), "mutated": False}, sys.stderr)
        return 2


def main(argv=None) -> int:
    run_wrapped_main = _load_cli_bridge()
    if run_wrapped_main is not None:
        wrapped = run_wrapped_main(
            "env",
            _legacy_main,
            list(sys.argv[1:] if argv is None else argv),
            command_resolver=_resolve_env_command,
            error_classifier=_classify_env_error,
            hints_extractor=_env_hints,
        )
        if wrapped is not None:
            return wrapped
    return _legacy_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
