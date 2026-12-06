"""Shared workflow goal catalog metadata for ShipGlows core CLI schemas and runner."""

from __future__ import annotations

from typing import Any

WORKFLOW_GOALS: dict[str, dict[str, Any]] = {
    "project_health_check": {
        "goal": "project_health_check",
        "description": "Read-only multi-step project diagnosis across environment, private data, and local stack.",
        "read_only": True,
        "platforms": ["windows", "unix"],
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "project": {"type": "string", "minLength": 1, "description": "Target project root path (default '.')."},
                "offline": {"type": "boolean", "description": "Pass --offline to environment planning."},
                "include_stack": {"type": "boolean", "description": "Run Windows stack scan when available."},
                "include_doctor": {"type": "boolean", "description": "Run Windows DevServer doctor when available."},
            },
        },
        "steps": [
            {"id": "env_inspect", "operation_id": "env.inspect", "description": "Discover and inspect project environment."},
            {"id": "env_plan", "operation_id": "env.plan", "description": "Compute environment plan without mutating."},
            {"id": "private_data_status", "operation_id": "private_data.status", "description": "Inspect redacted private-data availability."},
            {"id": "stack_scan", "operation_id": "stack.scan", "optional": True, "description": "Detect technologies on Windows when requested."},
            {"id": "devserver_doctor", "operation_id": "devserver.doctor", "optional": True, "description": "Inspect DevServer health on Windows when requested."},
        ],
    },
    "environment_prepare_verify": {
        "goal": "environment_prepare_verify",
        "description": "Prepare and verify a project environment, pausing for operator digest confirmation if plan apply is needed.",
        "read_only": False,
        "platforms": ["windows", "unix"],
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "project": {"type": "string", "minLength": 1, "description": "Target project root path (default '.')."},
                "offline": {"type": "boolean", "description": "Pass --offline to environment commands."},
                "plan_digest": {"type": "string", "pattern": "^[0-9a-fA-F]{64}$", "description": "Explicitly approved plan digest for env.apply."},
            },
        },
        "steps": [
            {"id": "env_prepare", "operation_id": "env.prepare", "description": "Build post-clone environment preparation plan."},
            {"id": "env_inspect", "operation_id": "env.inspect", "description": "Inspect declared vs observed environment state."},
            {"id": "env_plan", "operation_id": "env.plan", "description": "Generate executable plan digest."},
            {"id": "env_apply", "operation_id": "env.apply", "optional": True, "description": "Apply approved plan when plan_digest is provided."},
            {"id": "env_verify", "operation_id": "env.verify", "description": "Verify environment readiness after inspection/apply."},
        ],
    },
    "doc_governed_patch": {
        "goal": "doc_governed_patch",
        "description": "Inspect a governed Markdown document, check patch preconditions, and pause for operator confirmation before write.",
        "read_only": False,
        "platforms": ["windows", "unix"],
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["file", "operations_file"],
            "properties": {
                "file": {"type": "string", "minLength": 1, "description": "Target Markdown file path."},
                "operations_file": {"type": "string", "minLength": 1, "description": "Path to doc-patch operations JSON file."},
                "confirm_apply": {"type": "boolean", "description": "When true, write changes after dry-run check passes; otherwise pause for operator confirmation."},
            },
        },
        "steps": [
            {"id": "doc_inspect", "operation_id": "doc.inspect", "description": "Read document SHA-256 and section outline."},
            {"id": "doc_check", "operation_id": "doc.apply", "description": "Validate patch operations in --check dry-run mode."},
            {"id": "doc_apply", "operation_id": "doc.apply", "optional": True, "description": "Write patch atomically when confirm_apply is true."},
        ],
    },
    "research_brief_fetch": {
        "goal": "research_brief_fetch",
        "description": "Bounded web search and top-URL fetch pipeline with explicit step and retry budgets.",
        "read_only": True,
        "platforms": ["windows", "unix"],
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["query"],
            "properties": {
                "query": {"type": "string", "minLength": 1, "maxLength": 200, "description": "Search query."},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Max search results (default 3)."},
                "max_fetch_urls": {"type": "integer", "minimum": 0, "maximum": 5, "description": "Max top URLs to fetch (default 2)."},
                "max_chars": {"type": "integer", "minimum": 500, "maximum": 40000, "description": "Max Markdown chars per page."},
            },
        },
        "steps": [
            {"id": "web_search", "operation_id": "web.search", "description": "Search web providers via fallback cascade."},
            {"id": "web_fetch", "operation_id": "web.fetch", "optional": True, "description": "Fetch top result URLs as Markdown."},
        ],
    },
}


def get_workflow_catalog() -> dict[str, dict[str, Any]]:
    """Return a clean copy of the registered ShipGlows core workflow goals."""
    return {
        goal: {
            "goal": meta["goal"],
            "description": meta["description"],
            "read_only": meta["read_only"],
            "platforms": list(meta["platforms"]),
            "input_schema": meta["input_schema"],
            "steps": [dict(step) for step in meta["steps"]],
        }
        for goal, meta in WORKFLOW_GOALS.items()
    }
