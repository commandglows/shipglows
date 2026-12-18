"""Authoritative schema catalog, static read-only policy, and tool-schema exporters."""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass
from typing import Any

from .envelope import SCHEMA_VERSION as ENVELOPE_SCHEMA_VERSION
from .error_codes import ERROR_CODES, export_error_codes
from .workflow_catalog import get_workflow_catalog

_TOP_LEVEL_CONSTRAINT_KEYWORDS = ("anyOf", "oneOf", "allOf", "not", "if", "then", "else")
_LOCAL_OUTPUT_PARAM_KEYS = frozenset({"output", "output_file", "write"})


@dataclass(frozen=True)
class CommandSpec:
    """Single source of truth for one ShipGlows core CLI operation."""

    operation_id: str
    tool_name: str
    group: str
    cli_command: tuple[str, ...]
    description: str
    platforms: tuple[str, ...]
    read_only: bool
    replay_safe: bool
    destructive: bool
    approval_required: bool
    side_effects: str
    input_schema: dict[str, Any]
    error_codes: tuple[str, ...]
    execution_target: dict[str, Any]

    def to_native_dict(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "tool_name": self.tool_name,
            "group": self.group,
            "cli_command": list(self.cli_command),
            "description": self.description,
            "platforms": list(self.platforms),
            "read_only": self.read_only,
            "static_read_only": static_read_only(self),
            "replay_safe": self.replay_safe,
            "destructive": self.destructive,
            "approval_required": self.approval_required,
            "side_effects": self.side_effects,
            "input_schema": self.input_schema,
            "error_codes": list(self.error_codes),
        }


def static_read_only(spec: CommandSpec) -> bool:
    """Authoritative readOnlyHint shared between schema export and live MCP tools/list."""
    if not spec.read_only or spec.destructive or spec.approval_required:
        return False
    properties = spec.input_schema.get("properties", {})
    if not isinstance(properties, dict) or "action" in properties:
        return False
    return not (_LOCAL_OUTPUT_PARAM_KEYS & set(properties))


def _obj_schema(
    properties: dict[str, Any] | None = None,
    *,
    required: tuple[str, ...] = (),
    extra_constraints: dict[str, Any] | None = None,
) -> dict[str, Any]:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties or {},
        "additionalProperties": False,
    }
    if required:
        schema["required"] = list(required)
    if extra_constraints:
        schema.update(extra_constraints)
    return schema


def _common_error_codes(*codes: str) -> tuple[str, ...]:
    base = ("INVALID_PARAM", "INTERNAL_ERROR")
    merged = list(base)
    for code in codes:
        if code not in merged:
            merged.append(code)
    return tuple(merged)


COMMAND_SPECS: tuple[CommandSpec, ...] = (
    # --- Meta & Workflow ---
    CommandSpec(
        operation_id="schema.read",
        tool_name="shipglows_schema",
        group="meta",
        cli_command=("shipglows", "schema"),
        description="Read ShipGlows core CLI capabilities, command schemas, error codes, and workflow catalog.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({
            "format": {
                "type": "string",
                "enum": ["native", "openai-tools", "anthropic-tools", "mcp-tools"],
                "description": "Output schema projection format (default native).",
            },
            "group": {"type": "string", "minLength": 1, "description": "Optional command group filter."},
            "operation": {"type": "string", "minLength": 1, "description": "Optional operation_id or tool_name filter."},
            "platform": {
                "type": "string",
                "enum": ["all", "current", "windows", "unix"],
                "description": "Filter commands by platform availability.",
            },
        }),
        error_codes=_common_error_codes("NOT_FOUND"),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_schema.py", "subcommand": []},
    ),
    CommandSpec(
        operation_id="workflow.catalog",
        tool_name="shipglows_workflow_catalog",
        group="workflow",
        cli_command=("shipglows", "workflow", "catalog"),
        description="List available resumable ShipGlows local workflow goals and their input schemas.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes(),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_workflow.py", "subcommand": ["catalog"]},
    ),
    CommandSpec(
        operation_id="workflow.list",
        tool_name="shipglows_workflow_list",
        group="workflow",
        cli_command=("shipglows", "workflow", "list"),
        description="List persisted workflow runs with status and step progress.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({
            "status": {
                "type": "string",
                "enum": ["pending", "running", "waiting_input", "completed", "failed", "stopped"],
            },
            "limit": {"type": "integer", "minimum": 1, "maximum": 100},
        }),
        error_codes=_common_error_codes("LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_workflow.py", "subcommand": ["list"]},
    ),
    CommandSpec(
        operation_id="workflow.start",
        tool_name="shipglows_workflow_start",
        group="workflow",
        cli_command=("shipglows", "workflow", "start"),
        description="Start a bounded, checkpointed local ShipGlows workflow run and persist its run_id.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema(
            {
                "goal": {"type": "string", "minLength": 1, "description": "Registered workflow goal from workflow.catalog."},
                "inputs": {"type": "object", "description": "Goal-specific input parameters."},
                "max_steps": {"type": "integer", "minimum": 1, "maximum": 50},
                "max_retries": {"type": "integer", "minimum": 0, "maximum": 5},
                "max_seconds": {"type": "number", "minimum": 1, "maximum": 3600},
                "dry_run": {"type": "boolean", "description": "Plan and validate workflow steps without executing sub-steps."},
            },
            required=("goal",),
        ),
        error_codes=_common_error_codes(
            "NOT_FOUND", "WORKFLOW_BUSY", "BUDGET_EXCEEDED", "AUTH_REQUIRED",
            "APPROVAL_REQUIRED", "STOPPED_BY_OPERATOR", "OPERATION_TIMEOUT", "LOCAL_IO_ERROR",
        ),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_workflow.py", "subcommand": ["start"]},
    ),
    CommandSpec(
        operation_id="workflow.status",
        tool_name="shipglows_workflow_status",
        group="workflow",
        cli_command=("shipglows", "workflow", "status"),
        description="Read persisted checkpoint status and step outputs for one workflow run_id without mutating state.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {"run_id": {"type": "string", "minLength": 1}},
            required=("run_id",),
        ),
        error_codes=_common_error_codes("NOT_FOUND", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_workflow.py", "subcommand": ["status"]},
    ),
    CommandSpec(
        operation_id="workflow.resume",
        tool_name="shipglows_workflow_resume",
        group="workflow",
        cli_command=("shipglows", "workflow", "resume"),
        description="Resume an interrupted or waiting workflow run; refuses operator-stopped runs unless confirm_resume=true.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema(
            {
                "run_id": {"type": "string", "minLength": 1},
                "confirm_resume": {"type": "boolean", "description": "Explicitly override an operator stop latch."},
                "max_seconds": {"type": "number", "minimum": 1, "maximum": 3600},
            },
            required=("run_id",),
        ),
        error_codes=_common_error_codes(
            "NOT_FOUND", "WORKFLOW_BUSY", "STOPPED_BY_OPERATOR", "BUDGET_EXCEEDED",
            "AUTH_REQUIRED", "APPROVAL_REQUIRED", "OPERATION_TIMEOUT", "LOCAL_IO_ERROR",
        ),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_workflow.py", "subcommand": ["resume"]},
    ),
    CommandSpec(
        operation_id="workflow.stop",
        tool_name="shipglows_workflow_stop",
        group="workflow",
        cli_command=("shipglows", "workflow", "stop"),
        description="Record an operator stop latch on a workflow run so execution stops cleanly and agents cannot auto-resume it.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema(
            {
                "run_id": {"type": "string", "minLength": 1},
                "reason": {"type": "string", "maxLength": 240},
            },
            required=("run_id",),
        ),
        error_codes=_common_error_codes("NOT_FOUND", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "cli/contract/shipglows_workflow.py", "subcommand": ["stop"]},
    ),
    # --- Environment Control Plane ---
    CommandSpec(
        operation_id="env.inspect",
        tool_name="shipglows_env_inspect",
        group="env",
        cli_command=("shipglows", "env", "inspect"),
        description="Read-only discovery of declared/inferred environment manifests and filesystem tool presence.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({"project": {"type": "string", "minLength": 1}}),
        error_codes=_common_error_codes("CONTRACT_ERROR"),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["inspect"]},
    ),
    CommandSpec(
        operation_id="env.plan",
        tool_name="shipglows_env_plan",
        group="env",
        cli_command=("shipglows", "env", "plan"),
        description="Compute a deterministic SHA-256-digested environment plan without mutating project or host state.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({
            "project": {"type": "string", "minLength": 1},
            "offline": {"type": "boolean"},
        }),
        error_codes=_common_error_codes("CONTRACT_ERROR"),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["plan"]},
    ),
    CommandSpec(
        operation_id="env.status",
        tool_name="shipglows_env_status",
        group="env",
        cli_command=("shipglows", "env", "status"),
        description="Read persisted environment verification state for a project.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({"project": {"type": "string", "minLength": 1}}),
        error_codes=_common_error_codes("CONTRACT_ERROR", "DEPENDENCY_MISSING", "UNAVAILABLE"),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["status"]},
    ),
    CommandSpec(
        operation_id="env.verify",
        tool_name="shipglows_env_verify",
        group="env",
        cli_command=("shipglows", "env", "verify"),
        description="Run trusted version probes and write the verified environment state file.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema({
            "project": {"type": "string", "minLength": 1},
            "offline": {"type": "boolean"},
        }),
        error_codes=_common_error_codes("CONTRACT_ERROR", "DEPENDENCY_MISSING", "UNAVAILABLE"),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["verify"]},
    ),
    CommandSpec(
        operation_id="env.prepare",
        tool_name="shipglows_env_prepare",
        group="env",
        cli_command=("shipglows", "env", "prepare"),
        description="Diagnose a cloned project and compute a digest-gated manifest preparation plan without mutating files.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({"project": {"type": "string", "minLength": 1}}),
        error_codes=_common_error_codes("CONTRACT_ERROR"),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["prepare"]},
    ),
    CommandSpec(
        operation_id="env.apply",
        tool_name="shipglows_env_apply",
        group="env",
        cli_command=("shipglows", "env", "apply"),
        description="Execute an explicitly approved environment plan bound to its exact SHA-256 plan_digest.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=True,
        side_effects="project_files",
        input_schema=_obj_schema(
            {
                "project": {"type": "string", "minLength": 1},
                "plan_digest": {"type": "string", "pattern": "^[0-9a-fA-F]{64}$"},
                "offline": {"type": "boolean"},
            },
            required=("plan_digest",),
        ),
        error_codes=_common_error_codes(
            "APPROVAL_REQUIRED", "STALE_PLAN", "NOT_SUPPORTED", "REFUSED",
            "OPERATION_TIMEOUT", "UNAVAILABLE", "CONTRACT_ERROR",
        ),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["apply"]},
    ),
    CommandSpec(
        operation_id="env.prepare_apply",
        tool_name="shipglows_env_prepare_apply",
        group="env",
        cli_command=("shipglows", "env", "prepare-apply"),
        description="Create a missing shipglows.environment.json matching an explicitly reviewed preparation digest.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=True,
        side_effects="project_files",
        input_schema=_obj_schema(
            {
                "project": {"type": "string", "minLength": 1},
                "plan_digest": {"type": "string", "pattern": "^[0-9a-fA-F]{64}$"},
            },
            required=("plan_digest",),
        ),
        error_codes=_common_error_codes("APPROVAL_REQUIRED", "STALE_PLAN", "CONTRACT_ERROR"),
        execution_target={"kind": "python", "script": "cli/environment/shipglows_environment.py", "subcommand": ["prepare-apply"]},
    ),
    # --- Private Data ---
    CommandSpec(
        operation_id="private_data.status",
        tool_name="shipglows_private_data_status",
        group="private_data",
        cli_command=("shipglows", "private-data", "status"),
        description="Report redacted private-data availability, git cleanliness, and declared namespaces.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("PERMISSION_DENIED", "UNAVAILABLE"),
        execution_target={"kind": "python", "script": "cli/private_data.py", "subcommand": ["--format", "json", "status"]},
    ),
    CommandSpec(
        operation_id="private_data.doctor",
        tool_name="shipglows_private_data_doctor",
        group="private_data",
        cli_command=("shipglows", "private-data", "doctor"),
        description="Verify private-data repository health, manifest v1 compatibility, and Windows path portability.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("PERMISSION_DENIED", "UNAVAILABLE"),
        execution_target={"kind": "python", "script": "cli/private_data.py", "subcommand": ["--format", "json", "doctor"]},
    ),
    CommandSpec(
        operation_id="private_data.capability",
        tool_name="shipglows_private_data_capability",
        group="private_data",
        cli_command=("shipglows", "private-data", "capability"),
        description="Verify whether read or write access is declared and available for one private-data namespace.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "namespace": {"type": "string", "minLength": 1},
                "operation": {"type": "string", "enum": ["read", "write"]},
            },
            required=("namespace", "operation"),
        ),
        error_codes=_common_error_codes("PERMISSION_DENIED", "UNAVAILABLE"),
        execution_target={"kind": "python", "script": "cli/private_data.py", "subcommand": ["--format", "json", "capability"]},
    ),
    # --- Docs & Resources ---
    CommandSpec(
        operation_id="resource.resolve",
        tool_name="shipglows_resource_resolve",
        group="docs",
        cli_command=("shipglows", "resource"),
        description="Resolve a bounded starter pack of ShipGlows skill references or expand one resource within a token budget.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "skill": {"type": "string", "minLength": 1, "description": "Registered skill identity (e.g. sg-design)."},
                "expand": {"type": "string", "minLength": 1, "description": "Stable resource ID to expand."},
                "mode": {"type": "string"},
                "intent": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                "max_tokens": {"type": "integer", "minimum": 1, "maximum": 100000},
                "include_inactive": {"type": "boolean"},
            },
            extra_constraints={"anyOf": [{"required": ["skill"]}, {"required": ["expand"]}]},
        ),
        error_codes=_common_error_codes("NOT_FOUND"),
        execution_target={"kind": "python", "script": "tools/resource_resolver.py", "subcommand": []},
    ),
    CommandSpec(
        operation_id="resource.get",
        tool_name="shipglows_resource_get",
        group="docs",
        cli_command=("shipglows", "resource", "--get"),
        description="Retrieve metadata, section outline, or targeted sections for one ShipGlows resource ID.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "resource_id": {"type": "string", "minLength": 1},
                "outline": {"type": "boolean"},
                "sections": {"type": "array", "items": {"type": "string", "minLength": 1}},
                "include_inactive": {"type": "boolean"},
            },
            required=("resource_id",),
        ),
        error_codes=_common_error_codes("NOT_FOUND"),
        execution_target={"kind": "python", "script": "tools/resource_resolver.py", "subcommand": []},
    ),
    CommandSpec(
        operation_id="doc.inspect",
        tool_name="shipglows_doc_inspect",
        group="docs",
        cli_command=("shipglows", "doc", "inspect"),
        description="Inspect a governed Markdown file's SHA-256 hash and section outline or targeted sections.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "file": {"type": "string", "minLength": 1},
                "sections": {"type": "array", "items": {"type": "string", "minLength": 1}},
            },
            required=("file",),
        ),
        error_codes=_common_error_codes("NOT_FOUND", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "tools/doc_patch.py", "subcommand": ["inspect"]},
    ),
    CommandSpec(
        operation_id="doc.apply",
        tool_name="shipglows_doc_apply",
        group="docs",
        cli_command=("shipglows", "doc", "apply"),
        description="Apply precondition-checked Markdown patches bound to --base-sha256 (supports --check dry run).",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=False,
        side_effects="project_files",
        input_schema=_obj_schema(
            {
                "file": {"type": "string", "minLength": 1},
                "base_sha256": {"type": "string", "pattern": "^[0-9a-fA-F]{64}$"},
                "ops_file": {"type": "string", "minLength": 1},
                "check": {"type": "boolean", "description": "Validate without modifying the target file."},
            },
            required=("file", "base_sha256", "ops_file"),
        ),
        error_codes=_common_error_codes("STALE_BASE", "CONTRACT_ERROR", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "tools/doc_patch.py", "subcommand": ["apply"]},
    ),
    # --- Project & Stack ---
    CommandSpec(
        operation_id="stack.scan",
        tool_name="shipglows_stack_scan",
        group="project",
        cli_command=("shipglows", "stack", "scan"),
        description="Detect declared technologies across surface roots of a Windows project without mutating files.",
        platforms=("windows",),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {"project": {"type": "string", "minLength": 1}},
            required=("project",),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND"),
        execution_target={"kind": "powershell", "script": "cli/windows/shipglows.ps1", "subcommand": ["stack", "scan"]},
    ),
    CommandSpec(
        operation_id="stack.checks",
        tool_name="shipglows_stack_checks",
        group="project",
        cli_command=("shipglows", "stack", "scan", "-Checks"),
        description="Run read-only Astro surface and content-tree conformity checks across a project.",
        platforms=("windows",),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {"project": {"type": "string", "minLength": 1}},
            required=("project",),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND"),
        execution_target={"kind": "powershell", "script": "cli/windows/shipglows.ps1", "subcommand": ["stack", "scan", "-Checks"]},
    ),
    CommandSpec(
        operation_id="check.run",
        tool_name="shipglows_check_run",
        group="project",
        cli_command=("shipglows", "check"),
        description="Run declared lint and test scripts in the target directory (package.json / pubspec.yaml).",
        platforms=("windows",),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema({"project": {"type": "string", "minLength": 1}}),
        error_codes=_common_error_codes("NOT_SUPPORTED", "REFUSED", "UNAVAILABLE"),
        execution_target={"kind": "powershell", "script": "cli/windows/shipglows.ps1", "subcommand": ["check"]},
    ),
    CommandSpec(
        operation_id="project.create",
        tool_name="shipglows_project_create",
        group="project",
        cli_command=("shipglows", "project", "create"),
        description="Register a project in the closed Unix project registry with an idempotency key.",
        platforms=("unix",),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema(
            {
                "idempotency_key": {"type": "string", "minLength": 16, "maxLength": 128},
                "display_name": {"type": "string", "minLength": 1, "maxLength": 120},
                "owner_account_id": {"type": "string", "minLength": 8, "maxLength": 129},
                "repository": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "fullName", "rootPath"],
                    "properties": {
                        "id": {"type": "string", "minLength": 1},
                        "fullName": {"type": "string", "minLength": 3},
                        "rootPath": {"type": "string", "minLength": 1},
                    },
                },
            },
            required=("idempotency_key", "display_name", "owner_account_id", "repository"),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "IDEMPOTENCY_CONFLICT", "RESOURCE_BUSY", "PERMISSION_DENIED", "REFUSED"),
        execution_target={"kind": "python", "script": "cli/project_control.py", "subcommand": ["create"], "stdin_json": True},
    ),
    CommandSpec(
        operation_id="project.rename",
        tool_name="shipglows_project_rename",
        group="project",
        cli_command=("shipglows", "project", "rename"),
        description="Rename an owned project in the closed Unix project registry.",
        platforms=("unix",),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema(
            {
                "project_id": {"type": "string", "minLength": 1},
                "owner_account_id": {"type": "string", "minLength": 8},
                "display_name": {"type": "string", "minLength": 1, "maxLength": 120},
            },
            required=("project_id", "owner_account_id", "display_name"),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND", "PERMISSION_DENIED", "RESOURCE_BUSY"),
        execution_target={"kind": "python", "script": "cli/project_control.py", "subcommand": ["rename"], "stdin_json": True},
    ),
    CommandSpec(
        operation_id="project.delete",
        tool_name="shipglows_project_delete",
        group="project",
        cli_command=("shipglows", "project", "delete"),
        description="Delete an owned project registration from the closed Unix project registry (files on disk are untouched).",
        platforms=("unix",),
        read_only=False,
        replay_safe=False,
        destructive=True,
        approval_required=False,
        side_effects="local_state",
        input_schema=_obj_schema(
            {
                "project_id": {"type": "string", "minLength": 1},
                "owner_account_id": {"type": "string", "minLength": 8},
            },
            required=("project_id", "owner_account_id"),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND", "PERMISSION_DENIED", "RESOURCE_BUSY"),
        execution_target={"kind": "python", "script": "cli/project_control.py", "subcommand": ["delete"], "stdin_json": True},
    ),
    # --- Windows DevServer ---
    CommandSpec(
        operation_id="devserver.capabilities",
        tool_name="shipglows_devserver_capabilities",
        group="devserver",
        cli_command=("s", "capabilities"),
        description="Read the closed Windows DevServer CLI capability inventory snapshot.",
        platforms=("windows",),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("NOT_SUPPORTED", "LOCAL_IO_ERROR"),
        execution_target={"kind": "devserver", "action": "capabilities"},
    ),
    CommandSpec(
        operation_id="devserver.status",
        tool_name="shipglows_devserver_status",
        group="devserver",
        cli_command=("s", "status"),
        description="Inspect live managed DevServer surfaces or a specific project's targets, ports, and log paths.",
        platforms=("windows",),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema({"project": {"type": "string", "minLength": 1}}),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND"),
        execution_target={"kind": "devserver", "action": "status"},
    ),
    CommandSpec(
        operation_id="devserver.doctor",
        tool_name="shipglows_devserver_doctor",
        group="devserver",
        cli_command=("s", "doctor"),
        description="Inspect Windows DevServer registry lock, excluded TCP port ranges, and managed processes.",
        platforms=("windows",),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("NOT_SUPPORTED"),
        execution_target={"kind": "devserver", "action": "doctor"},
    ),
    CommandSpec(
        operation_id="devserver.disk",
        tool_name="shipglows_devserver_disk",
        group="devserver",
        cli_command=("s", "disk"),
        description="Measure Windows free disk space, cache sizes, and the read-only cleanup plan.",
        platforms=("windows",),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("NOT_SUPPORTED"),
        execution_target={"kind": "devserver", "action": "disk"},
    ),
    CommandSpec(
        operation_id="devserver.start",
        tool_name="shipglows_devserver_start",
        group="devserver",
        cli_command=("s", "start"),
        description="Start a registered Windows DevServer project target in managed background mode.",
        platforms=("windows",),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=False,
        side_effects="process_lifecycle",
        input_schema=_obj_schema(
            {
                "project": {"type": "string", "minLength": 1},
                "port": {"type": "integer", "minimum": 1024, "maximum": 65535},
                "flutter_device": {"type": "string", "enum": ["windows", "android", "chrome", "web-server"]},
                "flutter_mode": {"type": "string", "enum": ["debug", "profile"]},
                "tauri_device": {"type": "string", "enum": ["windows", "android"]},
                "frontend": {"type": "string", "enum": ["own", "shared"]},
                "replace": {"type": "boolean"},
            },
            required=("project",),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND", "UNAVAILABLE", "RESOURCE_BUSY", "OPERATION_TIMEOUT"),
        execution_target={"kind": "devserver", "action": "start"},
    ),
    CommandSpec(
        operation_id="devserver.stop",
        tool_name="shipglows_devserver_stop",
        group="devserver",
        cli_command=("s", "stop"),
        description="Stop running DevServer target(s) for a Windows project.",
        platforms=("windows",),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="process_lifecycle",
        input_schema=_obj_schema(
            {
                "project": {"type": "string", "minLength": 1},
                "flutter_device": {"type": "string", "enum": ["windows", "android", "chrome", "web-server"]},
                "tauri_device": {"type": "string", "enum": ["windows", "android"]},
            },
            required=("project",),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND"),
        execution_target={"kind": "devserver", "action": "stop"},
    ),
    CommandSpec(
        operation_id="devserver.restart",
        tool_name="shipglows_devserver_restart",
        group="devserver",
        cli_command=("s", "restart"),
        description="Restart running target(s) for a Windows project.",
        platforms=("windows",),
        read_only=False,
        replay_safe=False,
        destructive=False,
        approval_required=False,
        side_effects="process_lifecycle",
        input_schema=_obj_schema(
            {
                "project": {"type": "string", "minLength": 1},
                "port": {"type": "integer", "minimum": 1024, "maximum": 65535},
            },
            required=("project",),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "NOT_FOUND", "UNAVAILABLE", "OPERATION_TIMEOUT"),
        execution_target={"kind": "devserver", "action": "restart"},
    ),
    CommandSpec(
        operation_id="devserver.reload",
        tool_name="shipglows_devserver_reload",
        group="devserver",
        cli_command=("s", "reload"),
        description="Trigger hot reload (or full hot restart) on a running Flutter DevServer target.",
        platforms=("windows",),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="process_lifecycle",
        input_schema=_obj_schema(
            {
                "project": {"type": "string", "minLength": 1},
                "full": {"type": "boolean"},
                "flutter_device": {"type": "string", "enum": ["windows", "android", "chrome", "web-server"]},
            },
            required=("project",),
        ),
        error_codes=_common_error_codes("NOT_SUPPORTED", "UNAVAILABLE"),
        execution_target={"kind": "devserver", "action": "reload"},
    ),
    # --- Web / Research / Knowledge ---
    CommandSpec(
        operation_id="web.search",
        tool_name="shipglows_web_search",
        group="web",
        cli_command=("shipglows-search",),
        description="Search the web via SearXNG -> DeepSeek -> Firecrawl -> Parallel fallback cascade with Alexandria hints.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "queries": {"type": "array", "minItems": 1, "maxItems": 5, "items": {"type": "string", "minLength": 1, "maxLength": 200}},
                "objective": {"type": "string"},
                "provider": {"type": "string", "enum": ["auto", "searxng", "deepseek", "firecrawl", "parallel"]},
                "include_domains": {"type": "array", "maxItems": 10, "items": {"type": "string", "minLength": 1}},
                "exclude_domains": {"type": "array", "maxItems": 10, "items": {"type": "string", "minLength": 1}},
                "after_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                "location": {"type": "string", "pattern": "^[A-Za-z]{2}$"},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 50},
                "timeout": {"type": "number", "minimum": 1, "maximum": 600},
            },
            required=("queries",),
        ),
        error_codes=_common_error_codes("ALL_PROVIDERS_FAILED", "AUTH_REQUIRED", "RATE_LIMITED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_search.py", "subcommand": []},
    ),
    CommandSpec(
        operation_id="web.fetch",
        tool_name="shipglows_web_fetch",
        group="web",
        cli_command=("shipglows-fetch",),
        description="Read public URLs, RSS/Atom feeds, or YouTube transcripts as bounded Markdown via free-first HTTP/browser then Alexandria/paid fallback cascade.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "urls": {"type": "array", "minItems": 1, "maxItems": 10, "items": {"type": "string", "minLength": 1}},
                "provider": {"type": "string", "enum": ["auto", "http", "agent-browser", "crawl4ai", "alexandria", "deepseek", "firecrawl", "parallel"]},
                "full": {"type": "boolean"},
                "query": {"type": "string"},
                "max_chars": {"type": "integer", "minimum": 0, "maximum": 500000},
                "timeout": {"type": "number", "minimum": 1, "maximum": 600},
            },
            required=("urls",),
        ),
        error_codes=_common_error_codes("ALL_PROVIDERS_FAILED", "AUTH_REQUIRED", "RATE_LIMITED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_fetch.py", "subcommand": []},
    ),
    CommandSpec(
        operation_id="web.alexandria_routes",
        tool_name="shipglows_alexandria_routes",
        group="web",
        cli_command=("shipglows-alexandria", "routes"),
        description="List offline URL routes handled by Firecrawl Alexandria structured records as a paid fallback (or with --provider alexandria).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes(),
        execution_target={"kind": "python", "script": "tools/shipglows_alexandria.py", "subcommand": ["routes"]},
    ),
    CommandSpec(
        operation_id="web.alexandria_find",
        tool_name="shipglows_alexandria_find",
        group="web",
        cli_command=("shipglows-alexandria", "find"),
        description="Free Alexandria catalogue lookup for structured data providers matching a URL, query, or provider id.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "urls": {"type": "array", "items": {"type": "string", "minLength": 1}},
                "query": {"type": "string", "minLength": 1},
                "providers": {"type": "array", "items": {"type": "string", "minLength": 1}},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                "detail": {"type": "boolean"},
            },
            extra_constraints={"anyOf": [{"required": ["urls"]}, {"required": ["query"]}, {"required": ["providers"]}]},
        ),
        error_codes=_common_error_codes("AUTH_REQUIRED", "RATE_LIMITED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_alexandria.py", "subcommand": ["find"]},
    ),
    CommandSpec(
        operation_id="web.alexandria_run",
        tool_name="shipglows_alexandria_run",
        group="web",
        cli_command=("shipglows-alexandria", "run"),
        description="Execute one credit-capped Firecrawl Alexandria capability with daily idempotency protection.",
        platforms=("windows", "unix"),
        read_only=False,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "provider": {"type": "string", "minLength": 1},
                "capability": {"type": "string", "minLength": 1},
                "options": {"type": "object"},
                "max_credits": {"type": "integer", "minimum": 0, "maximum": 100},
                "raw": {"type": "boolean"},
            },
            required=("provider", "capability"),
        ),
        error_codes=_common_error_codes("AUTH_REQUIRED", "BUDGET_EXCEEDED", "APPROVAL_REQUIRED", "RATE_LIMITED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_alexandria.py", "subcommand": ["run"]},
    ),
    CommandSpec(
        operation_id="web.serp_search",
        tool_name="shipglows_serp_search",
        group="web",
        cli_command=("shipglows-serp", "search"),
        description="Query one localized Google SERP snapshot via SerpApi.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "query": {"type": "string", "minLength": 1, "maxLength": 512},
                "country": {"type": "string", "pattern": "^[A-Za-z]{2}$"},
                "language": {"type": "string", "minLength": 2},
                "device": {"type": "string", "enum": ["desktop", "mobile", "tablet"]},
                "location": {"type": "string", "maxLength": 200},
                "domain": {"type": "string", "minLength": 3},
            },
            required=("query",),
        ),
        error_codes=_common_error_codes("AUTH_REQUIRED", "RATE_LIMITED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_serp.py", "subcommand": ["search"]},
    ),
    CommandSpec(
        operation_id="web.gsc_sites",
        tool_name="shipglows_gsc_sites",
        group="web",
        cli_command=("shipglows-gsc", "sites"),
        description="List verified Google Search Console properties for a profile (read-only).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema({"profile": {"type": "string", "minLength": 1}}),
        error_codes=_common_error_codes("AUTH_REQUIRED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_gsc.py", "subcommand": ["sites"]},
    ),
    CommandSpec(
        operation_id="web.gsc_performance",
        tool_name="shipglows_gsc_performance",
        group="web",
        cli_command=("shipglows-gsc", "performance"),
        description="Query Google Search Console search analytics for one site and date window (read-only).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "profile": {"type": "string", "minLength": 1},
                "site": {"type": "string", "minLength": 1},
                "start_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                "end_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
                "dimensions": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["date", "query", "page", "country", "device", "searchAppearance"]},
                },
                "search_type": {"type": "string", "enum": ["web", "image", "video", "news", "discover", "googleNews"]},
                "row_limit": {"type": "integer", "minimum": 1, "maximum": 25000},
            },
            required=("site", "start_date", "end_date"),
        ),
        error_codes=_common_error_codes("AUTH_REQUIRED", "NETWORK_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_gsc.py", "subcommand": ["performance"]},
    ),
    CommandSpec(
        operation_id="web.seo_audit_page",
        tool_name="shipglows_seo_audit_page",
        group="web",
        cli_command=("shipglows-seo-audit", "page"),
        description="Run a deterministic read-only technical SEO and AEO audit on one URL (zero paid dependencies).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "url": {"type": "string", "minLength": 1},
                "browser": {"type": "string", "enum": ["auto", "on", "off"]},
                "allow_local": {"type": "boolean"},
                "skip_site_files": {"type": "boolean"},
                "timeout": {"type": "number", "minimum": 1, "maximum": 45},
            },
            required=("url",),
        ),
        error_codes=_common_error_codes("REFUSED", "DEPENDENCY_MISSING", "NETWORK_ERROR", "OPERATION_TIMEOUT"),
        execution_target={"kind": "python", "script": "tools/shipglows_seo_audit.py", "subcommand": ["page"]},
    ),
    CommandSpec(
        operation_id="web.seo_audit_site",
        tool_name="shipglows_seo_audit_site",
        group="web",
        cli_command=("shipglows-seo-audit", "site"),
        description="Discover XML sitemaps and run a bounded read-only technical SEO and AEO site audit (up to 100 URLs).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "url": {"type": "string", "minLength": 1},
                "max_urls": {"type": "integer", "minimum": 1, "maximum": 100},
                "browser": {"type": "string", "enum": ["off", "auto", "on"]},
                "allow_local": {"type": "boolean"},
                "timeout": {"type": "number", "minimum": 1, "maximum": 30},
                "max_seconds": {"type": "number", "minimum": 5, "maximum": 55},
                "concurrency": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            required=("url",),
        ),
        error_codes=_common_error_codes("REFUSED", "DEPENDENCY_MISSING", "NETWORK_ERROR", "OPERATION_TIMEOUT"),
        execution_target={"kind": "python", "script": "tools/shipglows_seo_audit.py", "subcommand": ["site"]},
    ),
    CommandSpec(
        operation_id="web.seo_audit_authority",
        tool_name="shipglows_seo_audit_authority",
        group="web",
        cli_command=("shipglows-seo-audit", "authority"),
        description="Optional Open Page Rank domain authority qualification (0-10 score, 2018+ monthly history, monthly cache).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "domains": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "maxItems": 500,
                },
                "mode": {"type": "string", "enum": ["lookup", "usage", "health"]},
                "include_history": {"type": "boolean"},
                "use_cache": {"type": "boolean"},
                "cache_only": {"type": "boolean"},
                "timeout": {"type": "number", "minimum": 1, "maximum": 45},
            },
        ),
        error_codes=_common_error_codes(
            "AUTH_REQUIRED",
            "PERMISSION_DENIED",
            "RATE_LIMITED",
            "BUDGET_EXCEEDED",
            "NETWORK_ERROR",
            "UNAVAILABLE",
            "OPERATION_TIMEOUT",
        ),
        execution_target={"kind": "python", "script": "tools/shipglows_seo_audit.py", "subcommand": ["authority"]},
    ),
    CommandSpec(
        operation_id="web.seo_audit_perf",
        tool_name="shipglows_seo_audit_perf",
        group="web",
        cli_command=("shipglows-seo-audit", "perf"),
        description="Measure throttled mobile or desktop Core Web Vitals and transfer weights using local Playwright CDP.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "url": {"type": "string", "minLength": 1},
                "device": {"type": "string", "enum": ["mobile", "desktop"]},
                "runs": {"type": "integer", "minimum": 1, "maximum": 5},
                "throttle": {"type": "boolean"},
                "allow_local": {"type": "boolean"},
                "timeout": {"type": "number", "minimum": 1, "maximum": 45},
            },
            required=("url",),
        ),
        error_codes=_common_error_codes("REFUSED", "DEPENDENCY_MISSING", "NETWORK_ERROR", "OPERATION_TIMEOUT"),
        execution_target={"kind": "python", "script": "tools/shipglows_seo_audit.py", "subcommand": ["perf"]},
    ),
    CommandSpec(
        operation_id="web.seo_audit_portfolio",
        tool_name="shipglows_seo_audit_portfolio",
        group="web",
        cli_command=("shipglows-seo-audit", "portfolio"),
        description="Run sequential mobile perf and optional HTTP SEO sweep across up to 30 URLs, ranked worst-first.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="network_read",
        input_schema=_obj_schema(
            {
                "urls": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "minItems": 1,
                    "maxItems": 30,
                },
                "device": {"type": "string", "enum": ["mobile", "desktop"]},
                "runs": {"type": "integer", "minimum": 1, "maximum": 5},
                "throttle": {"type": "boolean"},
                "include_seo": {"type": "boolean"},
                "allow_local": {"type": "boolean"},
                "timeout": {"type": "number", "minimum": 1, "maximum": 45},
            },
            required=("urls",),
        ),
        error_codes=_common_error_codes("REFUSED", "DEPENDENCY_MISSING", "NETWORK_ERROR", "OPERATION_TIMEOUT"),
        execution_target={"kind": "python", "script": "tools/shipglows_seo_audit.py", "subcommand": ["portfolio"]},
    ),
    CommandSpec(
        operation_id="web.content_audit_site",
        tool_name="shipglows_content_audit_site",
        group="web",
        cli_command=("shipglows-content-audit", "site"),
        description="Run a deterministic read-only content-tree audit on one repository root or site/ directory (100% Python stdlib, zero network).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "path": {"type": "string", "minLength": 1},
                "format": {"type": "string", "enum": ["json", "markdown"]},
                "stale_days": {"type": "integer", "minimum": 1},
                "very_stale_days": {"type": "integer", "minimum": 1},
                "short_words": {"type": "integer", "minimum": 1},
                "thin_topic": {"type": "integer", "minimum": 0},
                "long_without_h2": {"type": "integer", "minimum": 1},
                "no_save": {"type": "boolean"},
            },
            required=("path",),
        ),
        error_codes=_common_error_codes("NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_content_audit.py", "subcommand": ["site"]},
    ),
    CommandSpec(
        operation_id="web.content_audit_portfolio",
        tool_name="shipglows_content_audit_portfolio",
        group="web",
        cli_command=("shipglows-content-audit", "portfolio"),
        description="Audit up to 30 content-tree repositories locally and rank worst-first with portfolio aggregates and unmigrated Astro discovery.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "paths": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "maxItems": 30,
                },
                "workspace": {"type": "string", "minLength": 1},
                "max_sites": {"type": "integer", "minimum": 1, "maximum": 30},
                "format": {"type": "string", "enum": ["json", "markdown"]},
                "stale_days": {"type": "integer", "minimum": 1},
                "very_stale_days": {"type": "integer", "minimum": 1},
                "short_words": {"type": "integer", "minimum": 1},
                "thin_topic": {"type": "integer", "minimum": 0},
                "long_without_h2": {"type": "integer", "minimum": 1},
                "no_save": {"type": "boolean"},
            },
        ),
        error_codes=_common_error_codes("NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_content_audit.py", "subcommand": ["portfolio"]},
    ),
    CommandSpec(
        operation_id="web.analytics_audit_site",
        tool_name="shipglows_analytics_audit_site",
        group="web",
        cli_command=("shipglows-analytics-audit", "site"),
        description="Run a deterministic read-only audience measurement & CNIL compliance audit on one Astro repository (100% Python stdlib, zero network).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "path": {"type": "string", "minLength": 1},
                "format": {"type": "string", "enum": ["json", "markdown"]},
                "no_save": {"type": "boolean"},
            },
            required=("path",),
        ),
        error_codes=_common_error_codes("NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_analytics_audit.py", "subcommand": ["site"]},
    ),
    CommandSpec(
        operation_id="web.analytics_audit_portfolio",
        tool_name="shipglows_analytics_audit_portfolio",
        group="web",
        cli_command=("shipglows-analytics-audit", "portfolio"),
        description="Audit up to 30 Astro repositories for CNIL audience measurement compliance, third-party trackers, CSP readiness, and @shipglows/astro-analytics adoption.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "paths": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "maxItems": 30,
                },
                "workspace": {"type": "string", "minLength": 1},
                "max_sites": {"type": "integer", "minimum": 1, "maximum": 30},
                "format": {"type": "string", "enum": ["json", "markdown"]},
                "no_save": {"type": "boolean"},
            },
        ),
        error_codes=_common_error_codes("NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "tools/shipglows_analytics_audit.py", "subcommand": ["portfolio"]},
    ),
    CommandSpec(
        operation_id="web.ui_audit_site",
        tool_name="shipglows_ui_audit_site",
        group="web",
        cli_command=("shipglows-ui-audit", "site"),
        description="Run a deterministic read-only branding, design-system, and accessibility audit on one Astro repository (with optional local Playwright probe).",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "path": {"type": "string", "minLength": 1},
                "url": {"type": "string", "minLength": 1},
                "live": {"type": "boolean"},
                "format": {"type": "string", "enum": ["json", "markdown"]},
                "no_save": {"type": "boolean"},
            },
            required=("path",),
        ),
        error_codes=_common_error_codes("NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR", "DEPENDENCY_MISSING"),
        execution_target={"kind": "python", "script": "tools/shipglows_ui_audit.py", "subcommand": ["site"]},
    ),
    CommandSpec(
        operation_id="web.ui_audit_portfolio",
        tool_name="shipglows_ui_audit_portfolio",
        group="web",
        cli_command=("shipglows-ui-audit", "portfolio"),
        description="Audit up to 30 Astro repositories for branding palettes, WCAG contrast, touch targets, design drift, and @shipglows/astro-ui adoption.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(
            {
                "paths": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                    "maxItems": 30,
                },
                "workspace": {"type": "string", "minLength": 1},
                "max_sites": {"type": "integer", "minimum": 1, "maximum": 30},
                "live": {"type": "boolean"},
                "format": {"type": "string", "enum": ["json", "markdown"]},
                "no_save": {"type": "boolean"},
            },
        ),
        error_codes=_common_error_codes("NOT_FOUND", "CONTRACT_ERROR", "CONFIG_INVALID", "LOCAL_IO_ERROR", "DEPENDENCY_MISSING"),
        execution_target={"kind": "python", "script": "tools/shipglows_ui_audit.py", "subcommand": ["portfolio"]},
    ),
    CommandSpec(
        operation_id="web.scraping_status",
        tool_name="shipglows_scraping_status",
        group="web",
        cli_command=("shipglows-scraping", "status"),
        description="Inspect Docker, container, and health endpoint status for the local SearXNG/Crawl4AI stack.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("DEPENDENCY_MISSING", "UNAVAILABLE"),
        execution_target={"kind": "python", "script": "tools/shipglows_scraping.py", "subcommand": ["status"]},
    ),
    CommandSpec(
        operation_id="readwise.status",
        tool_name="shipglows_readwise_status",
        group="knowledge",
        cli_command=("shipglows", "readwise", "status"),
        description="Inspect local Readwise CLI installation and presence of credentials without exposing secrets.",
        platforms=("windows", "unix"),
        read_only=True,
        replay_safe=True,
        destructive=False,
        approval_required=False,
        side_effects="none",
        input_schema=_obj_schema(),
        error_codes=_common_error_codes("CONFIG_INVALID", "LOCAL_IO_ERROR"),
        execution_target={"kind": "python", "script": "cli/shipglows_readwise.py", "subcommand": ["status"]},
    ),
)

SPECS_BY_OPERATION: dict[str, CommandSpec] = {spec.operation_id: spec for spec in COMMAND_SPECS}
SPECS_BY_TOOL_NAME: dict[str, CommandSpec] = {spec.tool_name: spec for spec in COMMAND_SPECS}


def current_platform_tag() -> str:
    return "windows" if platform.system().lower().startswith("win") else "unix"


def resolve_command_spec(identifier: str) -> CommandSpec:
    """Resolve either an operation_id (e.g. env.inspect) or a tool_name (e.g. shipglows_env_inspect)."""
    if identifier in SPECS_BY_OPERATION:
        return SPECS_BY_OPERATION[identifier]
    if identifier in SPECS_BY_TOOL_NAME:
        return SPECS_BY_TOOL_NAME[identifier]
    raise KeyError(f"Unknown ShipGlows operation or tool: {identifier!r}")


def filter_specs(
    *,
    group: str | None = None,
    operation: str | None = None,
    platform_filter: str | None = None,
) -> list[CommandSpec]:
    specs = list(COMMAND_SPECS)
    if group:
        specs = [spec for spec in specs if spec.group == group]
    if operation:
        specs = [spec for spec in specs if operation in (spec.operation_id, spec.tool_name)]
    if platform_filter and platform_filter != "all":
        target = current_platform_tag() if platform_filter == "current" else platform_filter
        specs = [spec for spec in specs if target in spec.platforms]
    return specs


def _provider_tool_schema(description: str, input_schema: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Flatten top-level combinators into description for OpenAI/Anthropic tool schemas."""
    constraints = {key: input_schema[key] for key in _TOP_LEVEL_CONSTRAINT_KEYWORDS if key in input_schema}
    if not constraints:
        return description, input_schema
    plain = {key: value for key, value in input_schema.items() if key not in constraints}
    note = json.dumps(constraints, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{description}\nParameter constraints (validated by CLI): {note}", plain


def format_schema(
    fmt: str = "native",
    *,
    group: str | None = None,
    operation: str | None = None,
    platform_filter: str | None = None,
) -> Any:
    """Project the authoritative command catalog into native, OpenAI, Anthropic, or MCP tool formats."""
    specs = filter_specs(group=group, operation=operation, platform_filter=platform_filter)
    if fmt == "native":
        return {
            "schema_version": ENVELOPE_SCHEMA_VERSION,
            "current_platform": current_platform_tag(),
            "platforms": ["windows", "unix"],
            "command_count": len(specs),
            "commands": [spec.to_native_dict() for spec in specs],
            "workflow_catalog": get_workflow_catalog(),
            "error_codes": export_error_codes(),
            "exit_codes": {
                "default": {"0": "ok=true", "1": "ok=false"},
                "sysexits": {code: spec.sysexit for code, spec in sorted(ERROR_CODES.items())},
            },
        }
    if fmt == "openai-tools":
        result = []
        for spec in specs:
            desc, params = _provider_tool_schema(spec.description, spec.input_schema)
            result.append({
                "type": "function",
                "function": {
                    "name": spec.tool_name,
                    "description": desc,
                    "parameters": params,
                },
            })
        return result
    if fmt == "anthropic-tools":
        result = []
        for spec in specs:
            desc, input_schema = _provider_tool_schema(spec.description, spec.input_schema)
            result.append({
                "name": spec.tool_name,
                "description": desc,
                "input_schema": input_schema,
            })
        return result
    if fmt == "mcp-tools":
        return [
            {
                "name": spec.tool_name,
                "description": spec.description,
                "inputSchema": spec.input_schema,
                "annotations": {
                    "readOnlyHint": static_read_only(spec),
                    "destructiveHint": spec.destructive,
                    "idempotentHint": spec.replay_safe and not spec.destructive,
                    "openWorldHint": spec.side_effects in {"network_read", "network_write"},
                },
            }
            for spec in specs
        ]
    raise ValueError(f"Unsupported schema format: {fmt!r}")
