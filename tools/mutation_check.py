#!/usr/bin/env python3
"""Zero-dependency targeted mutation checker for ShipGlows security boundaries.

Injects 21 surgical mutations across:
- `redaction`: `cli/contract/redaction.py`
- `codebase-mcp`: `tools/codebase-mcp/server.py`
- `pre-commit`: `tools/pre_commit_security_gate.py`

Guarantees byte-exact SHA-256 restoration via `try/finally` and signal handlers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class Mutation:
    id: str
    target_group: str
    rel_path: str
    description: str
    target: str
    replacement: str
    test_module: str


MUTATIONS: tuple[Mutation, ...] = (
    # --- cli/contract/redaction.py ---
    Mutation(
        id="redact_exact_key",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable exact sensitive-key check in _is_sensitive_key",
        target="    if lowered in _SENSITIVE_KEY_EXACT:\n        return True",
        replacement="    if lowered in _SENSITIVE_KEY_EXACT:\n        return False",
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    Mutation(
        id="redact_regex_key",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable regex sensitive-key check in _is_sensitive_key",
        target="    return bool(_SENSITIVE_KEY_PART_RE.search(key))",
        replacement="    return False",
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    Mutation(
        id="redact_max_depth",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable MAX_REDACTION_DEPTH guard in redact()",
        target="    if depth > MAX_REDACTION_DEPTH:",
        replacement="    if False:",
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    Mutation(
        id="redact_credential_fullmatch",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable standalone _CREDENTIAL_VALUE_RE check",
        target="        if _CREDENTIAL_VALUE_RE.fullmatch(value.strip()):",
        replacement="        if False:",
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    Mutation(
        id="redact_url_userinfo",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable URL userinfo stripping in redact_url()",
        target="    if parts.username is not None or parts.password is not None:",
        replacement="    if False:",
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    Mutation(
        id="redact_extra_secrets_text",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable extra_secrets replacement in redact_text()",
        target="            result = result.replace(secret, REDACTED)",
        replacement="            result = result",
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    Mutation(
        id="redact_sg_prefix_text",
        target_group="redaction",
        rel_path="cli/contract/redaction.py",
        description="Disable sg_* secret prefix match in _TEXT_PATTERNS",
        target=(
            '            r"|sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}"\n'
            '            r"|whsec_[A-Za-z0-9]{16,}"'
        ),
        replacement=(
            '            r"|sg_disabled_mutation_[A-Za-z0-9_-]{16,}"\n'
            '            r"|whsec_[A-Za-z0-9]{16,}"'
        ),
        test_module="tools.test_cli_contract.RedactionContractTests",
    ),
    # --- tools/codebase-mcp/server.py ---
    Mutation(
        id="mcp_nul_byte",
        target_group="codebase-mcp",
        rel_path="cli/contract/path_confinement.py",
        description="Disable NUL byte rejection in check_portable_path_segments",
        target='    if not raw_path.strip() or "\\x00" in raw_path:',
        replacement="    if not raw_path.strip():",
        test_module="tools.test_mcp_gateway.PathConfinementTests",
    ),
    Mutation(
        id="mcp_absolute_path",
        target_group="codebase-mcp",
        rel_path="tools/codebase-mcp/server.py",
        description="Disable Windows drive-letter rejection in _resolve_contained_path",
        target="        or bool(PureWindowsPath(raw).drive)",
        replacement="        or False",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_root_escape",
        target_group="codebase-mcp",
        rel_path="tools/codebase-mcp/server.py",
        description="Disable root containment check in _resolve_contained_path",
        target="    if not resolved.is_relative_to(root_resolved) or resolved == root_resolved:",
        replacement="    if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_sensitive_env",
        target_group="codebase-mcp",
        rel_path="tools/codebase-mcp/server.py",
        description="Disable .env detection in _is_sensitive_path",
        target='    if name == ".env" or name.startswith(".env."):',
        replacement="    if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_sensitive_dirs",
        target_group="codebase-mcp",
        rel_path="tools/codebase-mcp/server.py",
        description="Disable SENSITIVE_DIRS detection in _is_sensitive_path",
        target="    if any(part in SENSITIVE_DIRS for part in parts):",
        replacement="    if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_sensitive_exts",
        target_group="codebase-mcp",
        rel_path="tools/codebase-mcp/server.py",
        description="Disable SENSITIVE_EXTS detection in _is_sensitive_path",
        target="    if any(name.endswith(ext) for ext in SENSITIVE_EXTS):",
        replacement="    if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_sensitive_check_in_resolve",
        target_group="codebase-mcp",
        rel_path="tools/codebase-mcp/server.py",
        description="Disable sensitive-path check inside _resolve_contained_path",
        target="    if _is_sensitive_path(rel_resolved_posix) or _is_sensitive_path(rel_candidate.as_posix()):",
        replacement="    if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_windows_device_name",
        target_group="codebase-mcp",
        rel_path="cli/contract/path_confinement.py",
        description="Disable Windows reserved device-name check in check_portable_path_segments",
        target="        if stem in WINDOWS_RESERVED_DEVICE_NAMES:",
        replacement="        if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    Mutation(
        id="mcp_windows_ads",
        target_group="codebase-mcp",
        rel_path="cli/contract/path_confinement.py",
        description="Disable NTFS Alternate Data Stream colon check in check_portable_path_segments",
        target='        if ":" in segment:',
        replacement="        if False:",
        test_module="tools.test_codebase_mcp_security",
    ),
    # --- tools/pre_commit_security_gate.py ---
    Mutation(
        id="precommit_env_filename",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable .env filename check in is_sensitive_filename",
        target='    if lower_name == ".env" or lower_name.startswith(".env."):',
        replacement="    if False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
    Mutation(
        id="precommit_sensitive_ext",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable SENSITIVE_EXTS check in is_sensitive_filename",
        target="    if p.suffix.lower() in SENSITIVE_EXTS:",
        replacement="    if False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
    Mutation(
        id="precommit_private_key_header",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable PRIVATE_KEY_HEADER_RE check in scan_added_line",
        target="    if PRIVATE_KEY_HEADER_RE.search(line):",
        replacement="    if False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
    Mutation(
        id="precommit_live_token_prefix",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable LIVE_TOKEN_PREFIX_RE check in scan_added_line",
        target="    elif LIVE_TOKEN_PREFIX_RE.search(line):",
        replacement="    elif False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
    Mutation(
        id="precommit_hardcoded_assign",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable hardcoded secret literal check in scan_added_line",
        target="            if not _is_placeholder_literal(val):",
        replacement="            if False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
    Mutation(
        id="precommit_web_public_env",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable web public secret env check in scan_added_line",
        target="        if WEB_PUBLIC_SECRET_TERMS_RE.search(var_name):",
        replacement="        if False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
    Mutation(
        id="precommit_flutter_define",
        target_group="pre-commit",
        rel_path="tools/pre_commit_security_gate.py",
        description="Disable Flutter dart-define secret check in scan_added_line",
        target="            if FLUTTER_SECRET_TERMS_RE.search(var_name):",
        replacement="            if False:",
        test_module="tools.test_pre_commit_security_gate",
    ),
)

TestRunner = Callable[[str, Path, float], int]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _default_test_runner(test_module: str, repo_root: Path, timeout: float) -> int:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", test_module],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode
    except subprocess.TimeoutExpired:
        # Timeout during a mutation (e.g. infinite recursion or stall) counts as killed.
        return 124


def select_mutations(
    mutations: Sequence[Mutation] = MUTATIONS,
    *,
    target_group: str = "all",
    only_ids: Sequence[str] | None = None,
) -> list[Mutation]:
    selected = list(mutations)
    if target_group != "all":
        selected = [m for m in selected if m.target_group == target_group]
    if only_ids:
        wanted = set(only_ids)
        selected = [m for m in selected if m.id in wanted]
        unknown = sorted(wanted - {m.id for m in selected})
        if unknown:
            raise ValueError(f"Unknown mutation id(s): {', '.join(unknown)}")
    return selected


def apply_single_replacement(original_bytes: bytes, target: str, replacement: str) -> bytes:
    """Replace target exactly once while preserving original LF/CRLF line endings."""
    has_crlf = b"\r\n" in original_bytes
    text = original_bytes.decode("utf-8").replace("\r\n", "\n")
    count = text.count(target)
    if count != 1:
        raise ValueError(f"Expected target to occur exactly once, found {count}: {target!r}")
    mutated = text.replace(target, replacement, 1)
    if has_crlf:
        mutated = mutated.replace("\n", "\r\n")
    return mutated.encode("utf-8")


def run_mutations(
    repo_root: Path,
    mutations: Sequence[Mutation],
    *,
    dry_run: bool = False,
    skip_baseline: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    runner: TestRunner = _default_test_runner,
) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    validation_errors: list[str] = []
    for mutation in mutations:
        path = repo_root / mutation.rel_path
        if not path.is_file():
            validation_errors.append(f"{mutation.id}: missing file {mutation.rel_path}")
            continue
        try:
            apply_single_replacement(path.read_bytes(), mutation.target, mutation.replacement)
        except ValueError as exc:
            validation_errors.append(f"{mutation.id}: {exc}")

    if validation_errors:
        return {
            "ok": False,
            "stage": "validation",
            "total": len(mutations),
            "killed": 0,
            "survived": 0,
            "errors": validation_errors,
            "results": [],
        }

    if dry_run:
        return {
            "ok": True,
            "stage": "dry-run",
            "total": len(mutations),
            "killed": 0,
            "survived": 0,
            "errors": [],
            "results": [asdict(m) for m in mutations],
        }

    if not skip_baseline:
        unique_modules = list(dict.fromkeys(m.test_module for m in mutations))
        baseline_failures: list[str] = []
        for module in unique_modules:
            rc = runner(module, repo_root, timeout)
            if rc != 0:
                baseline_failures.append(f"Baseline failed for {module} (exit {rc})")
        if baseline_failures:
            return {
                "ok": False,
                "stage": "baseline",
                "total": len(mutations),
                "killed": 0,
                "survived": 0,
                "errors": baseline_failures,
                "results": [],
            }

    active_restore: list[tuple[Path, bytes, str]] = []

    def _restore_active() -> None:
        while active_restore:
            target_path, orig_bytes, orig_sha = active_restore.pop()
            target_path.write_bytes(orig_bytes)
            restored_sha = _sha256_bytes(target_path.read_bytes())
            if restored_sha != orig_sha:
                raise RuntimeError(
                    f"RESTORATION FAILED for {target_path}: expected {orig_sha}, got {restored_sha}"
                )

    def _handle_signal(signum: int, _frame: Any) -> None:
        _restore_active()
        raise SystemExit(128 + signum)

    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    results: list[dict[str, Any]] = []
    killed = 0
    survived = 0
    try:
        for mutation in mutations:
            path = repo_root / mutation.rel_path
            original_bytes = path.read_bytes()
            original_sha = _sha256_bytes(original_bytes)
            mutated_bytes = apply_single_replacement(
                original_bytes, mutation.target, mutation.replacement
            )
            start = time.monotonic()
            active_restore.append((path, original_bytes, original_sha))
            try:
                path.write_bytes(mutated_bytes)
                rc = runner(mutation.test_module, repo_root, timeout)
            finally:
                _restore_active()
            elapsed = round(time.monotonic() - start, 2)
            status = "killed" if rc != 0 else "survived"
            if status == "killed":
                killed += 1
            else:
                survived += 1
            results.append(
                {
                    "id": mutation.id,
                    "target_group": mutation.target_group,
                    "rel_path": mutation.rel_path,
                    "description": mutation.description,
                    "status": status,
                    "exit_code": rc,
                    "duration_s": elapsed,
                }
            )
    finally:
        _restore_active()
        signal.signal(signal.SIGINT, prev_sigint)
        signal.signal(signal.SIGTERM, prev_sigterm)

    return {
        "ok": survived == 0,
        "stage": "complete",
        "total": len(mutations),
        "killed": killed,
        "survived": survived,
        "errors": [],
        "results": results,
    }


def _format_text(report: dict[str, Any]) -> str:
    stage = report["stage"]
    if stage == "dry-run":
        return f"mutation-check dry-run: OK ({report['total']} mutation(s) validated)"
    if stage in {"validation", "baseline"}:
        lines = [f"mutation-check {stage}: FAILED"]
        lines.extend(f"- {err}" for err in report["errors"])
        return "\n".join(lines)
    verdict = "OK" if report["ok"] else "FAILED"
    lines = [
        f"mutation-check: {verdict} ({report['killed']}/{report['total']} killed, {report['survived']} survived)"
    ]
    for item in report["results"]:
        if item["status"] != "killed":
            lines.append(
                f"- [SURVIVED] {item['id']} ({item['rel_path']}): {item['description']}"
            )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Targeted zero-dependency security mutation tester")
    parser.add_argument("--list", action="store_true", help="List available mutations and exit")
    parser.add_argument("--dry-run", action="store_true", help="Validate exact unique targets without mutating files")
    parser.add_argument(
        "--target",
        choices=("all", "redaction", "codebase-mcp", "pre-commit"),
        default="all",
    )
    parser.add_argument("--only", action="append", default=None, help="Run specific mutation ID (repeatable)")
    parser.add_argument("--skip-baseline", action="store_true", help="Skip pre-mutation baseline unittest run")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        selected = select_mutations(target_group=args.target, only_ids=args.only)
    except ValueError as exc:
        print(f"mutation-check error: {exc}", file=sys.stderr)
        return 1

    if args.list:
        if args.format == "json":
            print(json.dumps([asdict(m) for m in selected], indent=2, ensure_ascii=False))
        else:
            for m in selected:
                print(f"{m.id:32s}  {m.target_group:12s}  {m.rel_path} — {m.description}")
        return 0

    report = run_mutations(
        args.repo_root,
        selected,
        dry_run=args.dry_run,
        skip_baseline=args.skip_baseline,
        timeout=args.timeout,
    )
    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        stream = sys.stdout if report["ok"] else sys.stderr
        print(_format_text(report), file=stream)
    if report["stage"] == "baseline":
        return 2
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
