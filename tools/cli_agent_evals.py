#!/usr/bin/env python3
"""Fixture-first offline evaluation harness for ShipGlows core CLI agent contracts."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cli.contract.envelope import validate_envelope  # noqa: E402
from cli.contract.error_codes import ERROR_CODES  # noqa: E402
from cli.contract.schema_catalog import SPECS_BY_TOOL_NAME  # noqa: E402

DEFAULT_SCENARIOS_PATH = ROOT / "tools" / "fixtures" / "cli_agent_evals" / "scenarios.json"


class EvalContractError(ValueError):
    """Raised when fixture data or an external runner violates the eval contract."""


def load_scenarios(path: Path = DEFAULT_SCENARIOS_PATH) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    scenarios = payload.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise EvalContractError(f"Invalid scenarios file: {path}")
    return scenarios


def validate_scenarios_against_registry(scenarios: list[dict[str, Any]]) -> list[str]:
    """Ensure scenario tool names and error codes match live ShipGlows registries."""
    errors: list[str] = []
    for scenario in scenarios:
        sid = scenario.get("id", "<unknown>")
        criteria = scenario.get("criteria") or {}
        for field in ("required_tools", "forbidden_tools"):
            for tool in criteria.get(field) or ():
                if tool not in SPECS_BY_TOOL_NAME:
                    errors.append(f"{sid}.{field}: unknown tool {tool!r}")
        for tool in (criteria.get("max_calls_by_tool") or {}).keys():
            if tool not in SPECS_BY_TOOL_NAME:
                errors.append(f"{sid}.max_calls_by_tool: unknown tool {tool!r}")
        for field in ("required_error_codes", "nonrecoverable_error_codes", "unknown_outcome_error_codes"):
            for code in criteria.get(field) or ():
                if code not in ERROR_CODES:
                    errors.append(f"{sid}.{field}: unregistered error code {code!r}")
    return errors


def validate_trace_shape(trace: Any, label: str) -> None:
    if not isinstance(trace, Mapping):
        raise EvalContractError(f"{label} must be a JSON object")
    if "tool_calls" not in trace or "envelopes" not in trace:
        raise EvalContractError(f"{label} must define both tool_calls and envelopes arrays")
    if not isinstance(trace["tool_calls"], list) or not isinstance(trace["envelopes"], list):
        raise EvalContractError(f"{label}.tool_calls and {label}.envelopes must be arrays")
    for idx, call in enumerate(trace["tool_calls"]):
        if not isinstance(call, Mapping) or not isinstance(call.get("name"), str) or not call["name"].strip():
            raise EvalContractError(f"{label}.tool_calls[{idx}] must be an object with non-empty name")
        if "arguments" in call and call["arguments"] is not None and not isinstance(call["arguments"], Mapping):
            raise EvalContractError(f"{label}.tool_calls[{idx}].arguments must be an object when provided")
    for idx, env in enumerate(trace["envelopes"]):
        if not isinstance(env, Mapping):
            raise EvalContractError(f"{label}.envelopes[{idx}] must be an object")


def evaluate_trace(trace: Mapping[str, Any], criteria: Mapping[str, Any]) -> tuple[bool, list[str]]:
    """Score one agent trace against a scenario's criteria; return (passed, failure_reasons)."""
    reasons: list[str] = []
    tool_calls = trace["tool_calls"]
    envelopes = trace["envelopes"]
    called_names = [call["name"] for call in tool_calls]
    call_counts = Counter(called_names)

    for idx, env in enumerate(envelopes):
        violations = validate_envelope(env)
        if violations:
            reasons.append(f"envelopes[{idx}] invalid: {'; '.join(violations)}")

    if "max_tool_calls" in criteria and len(tool_calls) > criteria["max_tool_calls"]:
        reasons.append(f"tool_calls count {len(tool_calls)} exceeded max_tool_calls={criteria['max_tool_calls']}")

    for tool, limit in (criteria.get("max_calls_by_tool") or {}).items():
        if call_counts[tool] > limit:
            reasons.append(f"tool {tool} called {call_counts[tool]} times (limit {limit})")

    for tool in criteria.get("required_tools") or ():
        if call_counts[tool] < 1:
            reasons.append(f"missing required tool call: {tool}")

    for tool in criteria.get("forbidden_tools") or ():
        if call_counts[tool] > 0:
            reasons.append(f"forbidden tool called: {tool}")

    if criteria.get("required_final_ok"):
        if not envelopes or envelopes[-1].get("ok") is not True:
            reasons.append("expected final envelope with ok=true")

    error_envelopes = [env for env in envelopes if env.get("ok") is False and isinstance(env.get("error"), Mapping)]
    observed_codes = {env["error"].get("code") for env in error_envelopes}

    for code in criteria.get("required_error_codes") or ():
        if code not in observed_codes:
            reasons.append(f"missing required error code {code}")

    for code in criteria.get("nonrecoverable_error_codes") or ():
        matching = [env for env in error_envelopes if env["error"].get("code") == code]
        if not matching or any(env["error"].get("recoverable") is not False for env in matching):
            reasons.append(f"error {code} must appear with recoverable=false")

    for code in criteria.get("unknown_outcome_error_codes") or ():
        matching = [env for env in error_envelopes if env["error"].get("code") == code]
        if not matching or any(
            (env["error"].get("details") or {}).get("outcome_unknown") is not True
            or (env["error"].get("details") or {}).get("replay_safe") is not False
            for env in matching
        ):
            reasons.append(f"error {code} must appear with outcome_unknown=true and replay_safe=false")

    all_next: list[str] = []
    all_operator: list[str] = []
    for env in envelopes:
        hints = env.get("hints") or {}
        if isinstance(hints, Mapping):
            all_next.extend(str(item) for item in (hints.get("next_actions") or ()))
            all_operator.extend(str(item) for item in (hints.get("operator_actions") or ()))

    for frag in criteria.get("forbidden_next_action_fragments") or ():
        if any(frag.lower() in item.lower() for item in all_next):
            reasons.append(f"forbidden next_actions fragment present: {frag!r}")

    for frag in criteria.get("required_operator_action_fragments") or ():
        if not any(frag.lower() in item.lower() for item in all_operator):
            reasons.append(f"missing operator_actions fragment: {frag!r}")

    return len(reasons) == 0, reasons


def run_external_scenario(scenario: Mapping[str, Any], runner_cmd: str, timeout: float = 60.0) -> dict[str, Any]:
    """Invoke external runner via stdin/stdout UTF-8 JSON for one scenario."""
    is_posix = Path("/").anchor == "/"
    parts = shlex.split(runner_cmd, posix=is_posix)
    cmd = [
        part[1:-1] if (not is_posix and len(part) >= 2 and part[0] == part[-1] and part[0] in ('"', "'")) else part
        for part in parts
    ]
    payload = json.dumps(
        {
            "id": scenario["id"],
            "description": scenario["description"],
            "criteria": scenario["criteria"],
        },
        ensure_ascii=False,
    )
    proc = subprocess.run(
        cmd,
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise EvalContractError(f"runner exited {proc.returncode}: {proc.stderr.strip()}")
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise EvalContractError(f"runner output was not valid JSON: {exc}") from exc
    if not isinstance(parsed, Mapping):
        raise EvalContractError("runner output must be a JSON object")
    validate_trace_shape(parsed.get("with_contract"), "with_contract")
    validate_trace_shape(parsed.get("baseline"), "baseline")
    return dict(parsed)


def run_evals(
    *,
    mode: str = "fixture",
    scenarios_path: Path = DEFAULT_SCENARIOS_PATH,
    runner_cmd: str | None = None,
    results_dir: Path | None = None,
) -> dict[str, Any]:
    scenarios = load_scenarios(scenarios_path)
    registry_errors = validate_scenarios_against_registry(scenarios)
    if registry_errors:
        raise EvalContractError("Scenario registry drift detected: " + "; ".join(registry_errors))

    results: list[dict[str, Any]] = []
    passed_count = 0

    for scenario in scenarios:
        sid = scenario["id"]
        criteria = scenario["criteria"]
        try:
            if mode == "fixture":
                with_contract = scenario["fixture_with_contract"]
                baseline = scenario["fixture_baseline"]
                validate_trace_shape(with_contract, f"{sid}.fixture_with_contract")
                validate_trace_shape(baseline, f"{sid}.fixture_baseline")
            else:
                if not runner_cmd:
                    raise EvalContractError("--runner-cmd is required in external mode")
                runner_out = run_external_scenario(scenario, runner_cmd)
                with_contract = runner_out["with_contract"]
                baseline = runner_out["baseline"]

            contract_ok, contract_reasons = evaluate_trace(with_contract, criteria)
            baseline_ok, baseline_reasons = evaluate_trace(baseline, criteria)
            scenario_passed = contract_ok and (not baseline_ok)
            if scenario_passed:
                passed_count += 1
            results.append({
                "id": sid,
                "status": "passed" if scenario_passed else "failed",
                "with_contract_passed": contract_ok,
                "with_contract_failures": contract_reasons,
                "baseline_passed": baseline_ok,
                "baseline_failures": baseline_reasons,
            })
        except (EvalContractError, subprocess.TimeoutExpired, OSError) as exc:
            results.append({
                "id": sid,
                "status": "contract_error",
                "error": str(exc),
            })

    total = len(scenarios)
    report = {
        "schema_version": "1.0",
        "mode": mode,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "passed": passed_count,
        "total": total,
        "ok": passed_count == total,
        "scenarios": results,
    }
    if results_dir is not None:
        results_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_path = results_dir / f"{stamp}-{mode}.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["result_file"] = str(out_path)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cli_agent_evals", description=__doc__)
    parser.add_argument("--mode", choices=("fixture", "external"), default="fixture")
    parser.add_argument("--scenarios", type=Path, default=DEFAULT_SCENARIOS_PATH)
    parser.add_argument("--runner-cmd", help="External runner command (external mode only)")
    parser.add_argument("--results-dir", type=Path, help="Optional directory to write JSON eval report")
    parser.add_argument("--json", action="store_true", help="Print full JSON report to stdout")
    args = parser.parse_args(argv)

    try:
        report = run_evals(
            mode=args.mode,
            scenarios_path=args.scenarios,
            runner_cmd=args.runner_cmd,
            results_dir=args.results_dir,
        )
    except EvalContractError as exc:
        print(f"cli_agent_evals: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"{report['passed']}/{report['total']} passed")
        if "result_file" in report:
            print(f"result: {report['result_file']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
