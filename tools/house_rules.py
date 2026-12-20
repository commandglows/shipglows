#!/usr/bin/env python3
"""Cross-repo SHA-256 drift auditor for ShipGlows synchronized house-rule files.

Checks (LF-normalized SHA-256, 100% stdlib, read-only by default):
1. `provide_engines_wrapper`: `run-provide-engines.sh` vs `templates/ci/run-provide-engines.sh`
2. `agent_instructions_block`: managed ShipGlows instruction block vs `cli/windows/ShipGlows.AgentInstructions.psm1`
3. `required_gate_workflow`: `.github/workflows/shipglows-required-gate.yml` vs `shipglows_required_gate.render_workflow()`
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[1])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from tools import shipglows_required_gate as req_gate
from tools.check_pins import CURL_PIPE_BASH_RE, HARDCODED_RESOLVE_RE, HARDCODED_SHA_LITERAL_RE, SKIP_DIRS

CORE_ROOT = Path(__file__).resolve().parents[1]
CANONICAL_PROVIDE_WRAPPER_REL = Path("templates/ci/run-provide-engines.sh")
CANONICAL_AGENT_INSTRUCTIONS_REL = Path("cli/windows/ShipGlows.AgentInstructions.psm1")

MARKER_START = "# >>> ShipGlows development environment >>>"
MARKER_END = "# <<< ShipGlows development environment <<<"
START_RE = re.compile(r"(?m)^# >>> ShipGlows development environment >>>\s*$")
END_RE = re.compile(r"(?m)^# <<< ShipGlows development environment <<<\s*$")
MANAGED_BLOCK_RE = re.compile(
    r"(?ms)^# >>> ShipGlows development environment >>>\n.*?^# <<< ShipGlows development environment <<<(?:\n|$)"
)
UMASK_077_RE = re.compile(r"(?m)^\s*umask\s+077\b")

REPO_INSTRUCTION_CANDIDATES: tuple[str, ...] = (
    "AGENTS.md",
    "CLAUDE.md",
    ".gemini/GEMINI.md",
)

USER_INSTRUCTION_CANDIDATES: tuple[str, ...] = (
    ".codex/AGENTS.md",
    ".claude/CLAUDE.md",
    ".config/opencode/AGENTS.md",
    ".config/kilo/AGENTS.md",
    ".gemini/GEMINI.md",
    ".gemini/config/rules/20-shipglows-environment.md",
)


def normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def sha256_text(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def load_canonical_provide_wrapper(core_root: Path = CORE_ROOT) -> tuple[str, str]:
    path = core_root / CANONICAL_PROVIDE_WRAPPER_REL
    content = normalize_text(path.read_text(encoding="utf-8"))
    return content, sha256_text(content)


def extract_managed_block(text: str) -> tuple[str, str | None]:
    """Return (status, block_text) where status is 'absent', 'ok', or 'invalid_markers'."""
    norm = normalize_text(text)
    starts = START_RE.findall(norm)
    ends = END_RE.findall(norm)
    if not starts and not ends:
        return "absent", None
    if len(starts) != 1 or len(ends) != 1:
        return "invalid_markers", None
    match = MANAGED_BLOCK_RE.search(norm)
    if not match:
        return "invalid_markers", None
    block = match.group(0)
    if not block.endswith("\n"):
        block += "\n"
    return "ok", block


def load_canonical_agent_block(core_root: Path = CORE_ROOT) -> tuple[str, str]:
    path = core_root / CANONICAL_AGENT_INSTRUCTIONS_REL
    raw = normalize_text(path.read_text(encoding="utf-8"))
    status, block = extract_managed_block(raw)
    if status != "ok" or block is None:
        raise RuntimeError(f"Canonical agent instruction block missing or malformed in {path}")
    return block, sha256_text(block)


def _uncommented_shell_lines(text: str) -> str:
    return "\n".join(
        line for line in normalize_text(text).splitlines() if not line.lstrip().startswith("#")
    )


def detect_wrapper_risk_flags(text: str) -> list[str]:
    code = _uncommented_shell_lines(text)
    flags: list[str] = []
    if CURL_PIPE_BASH_RE.search(code):
        flags.append("curl-pipe-bash")
    if HARDCODED_RESOLVE_RE.search(code) or HARDCODED_SHA_LITERAL_RE.search(code):
        flags.append("hardcoded-sha")
    if not UMASK_077_RE.search(code):
        flags.append("missing-umask")
    return flags


def discover_provide_wrappers(repo_root: Path) -> list[Path]:
    """Find run-provide-engines.sh files at repo root or up to depth 2 under tool/."""
    found: list[Path] = []
    repo_root = repo_root.resolve()
    for current, subdirs, filenames in os.walk(repo_root):
        cur_path = Path(current)
        rel_parts = () if cur_path == repo_root else cur_path.relative_to(repo_root).parts
        if len(rel_parts) >= 3:
            subdirs[:] = []
        else:
            subdirs[:] = sorted(d for d in subdirs if d not in SKIP_DIRS)
        if "run-provide-engines.sh" in filenames:
            if not rel_parts or rel_parts[-1] == "tool":
                found.append(cur_path / "run-provide-engines.sh")
    return sorted(found)


def _check_instruction_file(
    target: Path, label: str, expected_sha: str
) -> dict[str, Any] | None:
    if not target.is_file():
        return None
    raw = target.read_text(encoding="utf-8", errors="replace")
    marker_state, block = extract_managed_block(raw)
    if marker_state == "absent":
        return None
    if marker_state == "invalid_markers" or block is None:
        return {
            "rule": "agent_instructions_block",
            "path": label,
            "status": "invalid_markers",
            "expected_sha256": expected_sha,
            "actual_sha256": None,
            "detail": "managed instruction markers are malformed, duplicated, or unclosed",
        }
    actual_sha = sha256_text(block)
    status = "ok" if actual_sha == expected_sha else "drifted"
    return {
        "rule": "agent_instructions_block",
        "path": label,
        "status": status,
        "expected_sha256": expected_sha,
        "actual_sha256": actual_sha,
    }


def check_user_home_instructions(
    user_home: Path, *, core_root: Path = CORE_ROOT
) -> list[dict[str, Any]]:
    _, expected_sha = load_canonical_agent_block(core_root)
    results: list[dict[str, Any]] = []
    home_resolved = user_home.resolve()
    for rel in USER_INSTRUCTION_CANDIDATES:
        target = home_resolved / rel
        entry = _check_instruction_file(target, str(target), expected_sha)
        if entry is not None:
            results.append(entry)
    return results


def check_repo_rules(
    repo_root: Path, *, core_root: Path = CORE_ROOT
) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    _, wrapper_sha = load_canonical_provide_wrapper(core_root)
    _, agent_sha = load_canonical_agent_block(core_root)
    checks: list[dict[str, Any]] = []

    # 1. provide_engines_wrapper
    for wrapper in discover_provide_wrappers(repo_root):
        rel = wrapper.relative_to(repo_root).as_posix()
        text = wrapper.read_text(encoding="utf-8", errors="replace")
        actual_sha = sha256_text(text)
        risk_flags = detect_wrapper_risk_flags(text)
        checks.append(
            {
                "rule": "provide_engines_wrapper",
                "path": rel,
                "status": "ok" if actual_sha == wrapper_sha else "drifted",
                "expected_sha256": wrapper_sha,
                "actual_sha256": actual_sha,
                "risk_flags": risk_flags,
            }
        )

    # 2. agent_instructions_block (only repo files carrying ShipGlows markers)
    for rel in REPO_INSTRUCTION_CANDIDATES:
        entry = _check_instruction_file(repo_root / rel, rel, agent_sha)
        if entry is not None:
            checks.append(entry)

    # 3. required_gate_workflow
    wf_path = repo_root / req_gate.WORKFLOW_RELATIVE
    if wf_path.is_file():
        rel_wf = req_gate.WORKFLOW_RELATIVE.as_posix()
        actual_text = normalize_text(wf_path.read_text(encoding="utf-8", errors="replace"))
        actual_sha = sha256_text(actual_text)
        try:
            contract = req_gate.inspect_project(repo_root)
            expected_text = normalize_text(req_gate.render_workflow(contract))
            expected_sha = sha256_text(expected_text)
            checks.append(
                {
                    "rule": "required_gate_workflow",
                    "path": rel_wf,
                    "status": "ok" if actual_sha == expected_sha else "drifted",
                    "expected_sha256": expected_sha,
                    "actual_sha256": actual_sha,
                }
            )
        except req_gate.GateError as exc:
            checks.append(
                {
                    "rule": "required_gate_workflow",
                    "path": rel_wf,
                    "status": "error",
                    "expected_sha256": None,
                    "actual_sha256": actual_sha,
                    "detail": str(exc),
                }
            )

    drifted = [c for c in checks if c["status"] != "ok"]
    return {
        "repo": repo_root.name,
        "repo_path": str(repo_root),
        "ok": not drifted,
        "checked_count": len(checks),
        "drifted_count": len(drifted),
        "checks": checks,
    }


def check_workspace_rules(
    workspace: Path,
    *,
    core_root: Path = CORE_ROOT,
    user_home: Path | None = None,
) -> dict[str, Any]:
    workspace = workspace.resolve()
    repos: list[dict[str, Any]] = []
    for child in sorted(workspace.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if not (child / ".git").exists():
            continue
        report = check_repo_rules(child, core_root=core_root)
        if report["checked_count"] > 0:
            repos.append(report)
    user_checks = check_user_home_instructions(user_home, core_root=core_root) if user_home else []
    user_ok = all(c["status"] == "ok" for c in user_checks)
    all_ok = user_ok and all(r["ok"] for r in repos)
    return {
        "workspace": str(workspace),
        "ok": all_ok,
        "repo_count": len(repos),
        "drifted_repo_count": sum(1 for r in repos if not r["ok"]),
        "repos": repos,
        "user_home_checks": user_checks,
    }


def _assert_safe_target(repo_root: Path, target: Path) -> None:
    root_resolved = repo_root.resolve()
    if target.is_symlink():
        raise ValueError(f"Refusing symlink target: {target}")
    rel = target.relative_to(root_resolved)
    cur = root_resolved
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"Refusing symlink path component: {cur}")
    resolved = target.resolve(strict=False)
    if not resolved.is_relative_to(root_resolved) or resolved == root_resolved:
        raise ValueError(f"Target escapes repository root: {target}")


def sync_repo_rules(
    repo_root: Path,
    *,
    rule: str = "all",
    apply: bool = False,
    core_root: Path = CORE_ROOT,
) -> dict[str, Any]:
    """Dry-run by default; synchronize canonical house-rule files inside repo_root when apply=True."""
    repo_root = repo_root.resolve()
    actions: list[dict[str, Any]] = []
    errors: list[str] = []

    if rule in {"provide_engines_wrapper", "all"}:
        canonical_text, expected_sha = load_canonical_provide_wrapper(core_root)
        for wrapper in discover_provide_wrappers(repo_root):
            rel = wrapper.relative_to(repo_root).as_posix()
            try:
                _assert_safe_target(repo_root, wrapper)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            current_text = wrapper.read_text(encoding="utf-8", errors="replace")
            actual_sha = sha256_text(current_text)
            if actual_sha == expected_sha:
                actions.append({"rule": "provide_engines_wrapper", "path": rel, "action": "unchanged"})
                continue
            if apply:
                wrapper.write_text(canonical_text, encoding="utf-8", newline="\n")
                actions.append({"rule": "provide_engines_wrapper", "path": rel, "action": "updated"})
            else:
                actions.append({"rule": "provide_engines_wrapper", "path": rel, "action": "would_update"})

    if rule in {"required_gate_workflow", "all"}:
        wf_path = repo_root / req_gate.WORKFLOW_RELATIVE
        if wf_path.is_file() or wf_path.is_symlink():
            rel_wf = req_gate.WORKFLOW_RELATIVE.as_posix()
            try:
                _assert_safe_target(repo_root, wf_path)
                contract = req_gate.inspect_project(repo_root)
                expected_text = normalize_text(req_gate.render_workflow(contract))
                expected_sha = sha256_text(expected_text)
                actual_sha = sha256_text(wf_path.read_text(encoding="utf-8", errors="replace"))
                if actual_sha == expected_sha:
                    actions.append({"rule": "required_gate_workflow", "path": rel_wf, "action": "unchanged"})
                elif apply:
                    wf_path.write_text(expected_text, encoding="utf-8", newline="\n")
                    actions.append({"rule": "required_gate_workflow", "path": rel_wf, "action": "updated"})
                else:
                    actions.append({"rule": "required_gate_workflow", "path": rel_wf, "action": "would_update"})
            except (ValueError, req_gate.GateError) as exc:
                errors.append(str(exc))

    return {
        "repo": repo_root.name,
        "repo_path": str(repo_root),
        "rule": rule,
        "apply": apply,
        "ok": not errors,
        "actions": actions,
        "errors": errors,
    }


def _format_repo_text(report: dict[str, Any]) -> str:
    status = "OK" if report["ok"] else "DRIFTED"
    lines = [
        f"house-rules: {status} ({report['repo']}: {report['drifted_count']}/{report['checked_count']} drifted)"
    ]
    for check in report["checks"]:
        if check["status"] != "ok":
            flags = f" flags={','.join(check['risk_flags'])}" if check.get("risk_flags") else ""
            detail = f" — {check['detail']}" if check.get("detail") else ""
            actual = (check.get("actual_sha256") or "-")[:12]
            expected = (check.get("expected_sha256") or "-")[:12]
            lines.append(
                f"- [{check['rule']}:{check['status']}] {check['path']} ({actual} != {expected}){flags}{detail}"
            )
    return "\n".join(lines)


def _format_workspace_text(report: dict[str, Any]) -> str:
    status = "OK" if report["ok"] else "DRIFTED"
    lines = [
        f"house-rules workspace: {status} ({report['drifted_repo_count']}/{report['repo_count']} repo(s) drifted)"
    ]
    for repo in report["repos"]:
        if not repo["ok"]:
            lines.append(_format_repo_text(repo))
    for check in report.get("user_home_checks", []):
        if check["status"] != "ok":
            lines.append(f"- [user:{check['rule']}:{check['status']}] {check['path']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShipGlows SHA-256 cross-repo drift auditor")
    sub = parser.add_subparsers(dest="command", required=True)

    chk = sub.add_parser("check", help="Audit synchronized files by LF-normalized SHA-256")
    target = chk.add_mutually_exclusive_group(required=True)
    target.add_argument("--repo", type=Path, help="Single repository root")
    target.add_argument("--workspace", type=Path, help="Workspace directory holding sibling git repos")
    chk.add_argument("--include-user-home", action="store_true", help="Also audit user-level agent instruction files")
    chk.add_argument("--user-home", type=Path, default=None, help="Explicit user home directory to audit")
    chk.add_argument("--format", choices=("text", "json"), default="text")

    syn = sub.add_parser("sync", help="Preview or apply canonical updates for house-rule files in one repo")
    syn.add_argument("--repo", type=Path, required=True, help="Target repository root")
    syn.add_argument(
        "--rule",
        choices=("provide_engines_wrapper", "required_gate_workflow", "all"),
        default="all",
    )
    syn.add_argument("--apply", action="store_true", help="Write changes (default is dry-run)")
    syn.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _legacy_main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "sync":
        if not args.repo.is_dir():
            print(f"house-rules error: repository directory not found: {args.repo}", file=sys.stderr)
            return 2
        result = sync_repo_rules(args.repo, rule=args.rule, apply=args.apply)
        if args.format == "json":
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            stream = sys.stdout if result["ok"] else sys.stderr
            mode = "apply" if result["apply"] else "dry-run"
            print(f"house-rules sync ({mode}): {result['repo']}", file=stream)
            for act in result["actions"]:
                print(f"- [{act['rule']}] {act['path']}: {act['action']}", file=stream)
            for err in result["errors"]:
                print(f"- ERROR: {err}", file=stream)
        return 0 if result["ok"] else 1

    user_home: Path | None = None
    if args.user_home is not None:
        user_home = args.user_home
    elif args.include_user_home:
        user_home = Path.home()

    if args.repo is not None:
        if not args.repo.is_dir():
            print(f"house-rules error: repository directory not found: {args.repo}", file=sys.stderr)
            return 2
        report = check_repo_rules(args.repo)
        if user_home is not None:
            user_checks = check_user_home_instructions(user_home)
            report["user_home_checks"] = user_checks
            if any(c["status"] != "ok" for c in user_checks):
                report["ok"] = False
        if args.format == "json":
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            stream = sys.stdout if report["ok"] else sys.stderr
            print(_format_repo_text(report), file=stream)
            for check in report.get("user_home_checks", []):
                if check["status"] != "ok":
                    print(f"- [user:{check['rule']}:{check['status']}] {check['path']}", file=stream)
        return 0 if report["ok"] else 1

    if not args.workspace.is_dir():
        print(f"house-rules error: workspace directory not found: {args.workspace}", file=sys.stderr)
        return 2
    report = check_workspace_rules(args.workspace, user_home=user_home)
    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        stream = sys.stdout if report["ok"] else sys.stderr
        print(_format_workspace_text(report), file=stream)
    return 0 if report["ok"] else 1


def _error_classifier(exit_code: int, message: str, _data: Any, _native_code: str | None) -> dict[str, Any]:
    if exit_code == 2:
        return {"code": "INVALID_PARAM", "message": message}
    return {"code": "CONTRACT_ERROR", "message": "One or more house-rule drift checks failed."}


def main(argv: Sequence[str] | None = None) -> int:
    from cli.contract.cli_bridge import run_wrapped_main

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    wrapped = run_wrapped_main(
        "supply_chain.house_rules",
        _legacy_main,
        raw_argv,
        error_classifier=_error_classifier,
    )
    if wrapped is not None:
        return wrapped
    return _legacy_main(raw_argv)


if __name__ == "__main__":
    raise SystemExit(main())
