#!/usr/bin/env python3
"""Tier 1 fast pre-commit security gate for ShipGlows repositories.

Inspects ONLY staged files and staged added diff lines (never walks the whole
repository) to block leaked secrets, encryption keys, sensitive tracked files,
and client-exposed secret environment variables in sub-second time.

Privacy-safe: never prints raw secret values or source code lines.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from typing import Any, Sequence


BYPASS_ENV = "SHIPGLOWS_PRECOMMIT_BYPASS_REASON"
SCHEMA_VERSION = "1.0"

SAFE_ENV_BASENAMES = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
        ".env.schema",
    }
)
SAFE_ENV_SUFFIXES = (
    ".env.example",
    ".env.sample",
    ".env.template",
    ".env.dist",
    ".env.schema",
    ".sops.env",
    ".sops.yaml",
    ".sops.yml",
    ".sops.json",
)
SENSITIVE_EXTS = frozenset({".pem", ".key", ".p12", ".pfx", ".jks"})
SENSITIVE_EXACT_NAMES = frozenset({"id_rsa", "id_ed25519", "id_ecdsa"})
SENSITIVE_JSON_RE = re.compile(r"(?:service-account|credentials).*\.json$", re.IGNORECASE)

FIXTURE_OR_TESTDATA_PARTS = frozenset({"fixtures", "testdata"})
SKIP_CODE_PARTS = frozenset(
    {
        "test",
        "tests",
        "__tests__",
        "fixtures",
        "testdata",
        "skills",
        "shipglows_data",
        "templates",
        "docs",
    }
)
SELF_SKIP_PATHS = frozenset(
    {
        "tools/security_pattern_probe.py",
        "tools/pre_commit_security_gate.py",
        "cli/contract/redaction.py",
    }
)
SKIP_CODE_TEST_ENDINGS = (
    "_test.py",
    "_test.dart",
    "_test.rs",
    ".test.ts",
    ".test.tsx",
    ".test.js",
    ".test.jsx",
    ".spec.ts",
    ".spec.tsx",
    ".spec.js",
    ".spec.jsx",
    ".tests.ps1",
)

INLINE_SUPPRESSION_RE = re.compile(r"(?:#|//|<!--)\s*sg-security-ok\s*:\s*\S+", re.IGNORECASE)
PRIVATE_KEY_HEADER_RE = re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")
LIVE_TOKEN_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(?:"
    r"sk-proj-[A-Za-z0-9_-]{16,}"
    r"|sk-live-[A-Za-z0-9_-]{16,}"
    r"|sk-ant-[A-Za-z0-9_-]{16,}"
    r"|sk-or-v1-[A-Za-z0-9]{16,}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|gho_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{16,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|whsec_[A-Za-z0-9]{20,}"
    r"|sg_(?:live|test|hook|pat|sec)_[A-Za-z0-9_-]{16,}"
    r"|opr_live_[A-Za-z0-9_-]{8,}"
    r"|sbp_[a-f0-9]{30,}"
    r"|re_(?=[A-Za-z0-9_]{0,40}[0-9A-Z])[A-Za-z0-9_]{20,}"
    r")"
)
HARDCODED_SECRET_ASSIGN_RE = re.compile(
    r"\b[A-Za-z0-9_]*(?:"
    r"ENCRYPTION_KEY|CIPHER_KEY|MASTER_KEY|VAULT_KEY|SIGNING_KEY|HMAC_KEY|AES_KEY|"
    r"PRIVATE_KEY|SERVICE_ROLE_KEY|API_SECRET|CLIENT_SECRET|WEBHOOK_SECRET|SECRET_KEY|"
    r"OPENAI_API_KEY|OPENROUTER_API_KEY|ANTHROPIC_API_KEY"
    r")\b\s*[:=]\s*(['\"])([^'\"]{12,})\1"
)
PLACEHOLDER_VALUE_RE = re.compile(
    r"(?:example|placeholder|dummy|changeme|your[_-]|xxx|fake|redacted|masqu|replace_me|<[^>]+>|\$\{|process\.env|os\.environ)",
    re.IGNORECASE,
)

SAFE_PUBLIC_KEY_SUFFIX_RE = re.compile(
    r"(?:PUBLISHABLE_KEY|PUBLIC_KEY|ANON_KEY|SITE_KEY)\b",
    re.IGNORECASE,
)
WEB_PUBLIC_ENV_VAR_RE = re.compile(
    r"\b((?:PUBLIC|VITE|NEXT_PUBLIC|EXPO_PUBLIC|NUXT_PUBLIC)_[A-Z0-9_]+)\b"
)
WEB_PUBLIC_SECRET_TERMS_RE = re.compile(
    r"(?:SECRET|PASSWORD|PASSWD|PRIVATE_KEY|SERVICE_ROLE|DEPLOY_KEY|ENCRYPTION_KEY|CIPHER_KEY|"
    r"MASTER_KEY|VAULT_KEY|SIGNING_KEY|HMAC_KEY|AES_KEY|ACCESS_TOKEN|AUTH_TOKEN|REFRESH_TOKEN|"
    r"OPENAI_API_KEY|OPENAI_KEY|OPENROUTER_API_KEY|OPENROUTER_KEY|ANTHROPIC_API_KEY|"
    r"GEMINI_API_KEY|RESEND_API_KEY|DATAFORSEO|API_KEY)(?:_|(?![A-Za-z0-9]))"
)

FLUTTER_DEFINE_KEY_RE = re.compile(
    r"(?:String\.fromEnvironment\s*\(\s*['\"]([A-Z0-9_]+)['\"]|--dart-define\s*(?:=|\s+)\s*([A-Z0-9_]+)=)"
)
FLUTTER_SECRET_TERMS_RE = re.compile(
    r"(?:SECRET|PASSWORD|PASSWD|PRIVATE_KEY|SERVICE_ROLE|DEPLOY_KEY|ENCRYPTION_KEY|CIPHER_KEY|"
    r"MASTER_KEY|VAULT_KEY|SIGNING_KEY|HMAC_KEY|AES_KEY|ACCESS_TOKEN|AUTH_TOKEN|REFRESH_TOKEN|"
    r"OPENAI_API_KEY|OPENROUTER_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|STRIPE_SECRET|"
    r"RESEND_API_KEY|DATAFORSEO)(?:_|(?![A-Za-z0-9]))"
)

HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@dataclass(frozen=True)
class StagedFinding:
    path: str
    line: int
    signal: str
    sub_signal: str
    severity: str
    action: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "line": self.line,
            "signal": self.signal,
            "sub_signal": self.sub_signal,
            "severity": self.severity,
            "action": self.action,
        }


def _norm_rel(rel: str) -> str:
    value = rel.strip().replace("\\", "/")
    if value.startswith("./"):
        value = value[2:]
    return value


def is_sensitive_filename(rel: str) -> bool:
    """Return True if rel names an unignored env, key, cert, or credential file."""
    norm = _norm_rel(rel)
    if not norm:
        return False
    p = PurePosixPath(norm)
    parts_lower = {part.lower() for part in p.parts[:-1]}
    if parts_lower & FIXTURE_OR_TESTDATA_PARTS:
        return False

    name = p.name
    lower_name = name.lower()

    if lower_name in SAFE_ENV_BASENAMES or any(lower_name.endswith(s) for s in SAFE_ENV_SUFFIXES):
        return False

    if lower_name == ".env" or lower_name.startswith(".env."):
        return True
    if p.suffix.lower() in SENSITIVE_EXTS:
        return True
    if lower_name in SENSITIVE_EXACT_NAMES:
        return True
    if SENSITIVE_JSON_RE.search(lower_name):
        return True
    return False


def _is_skipped_code_path(rel: str) -> bool:
    norm = _norm_rel(rel)
    if norm in SELF_SKIP_PATHS:
        return True
    p = PurePosixPath(norm)
    if any(part.lower() in SKIP_CODE_PARTS for part in p.parts[:-1]):
        return True
    lower_name = p.name.lower()
    if lower_name.endswith(".md"):
        return True
    if lower_name.startswith("test_"):
        return True
    return any(lower_name.endswith(ending) for ending in SKIP_CODE_TEST_ENDINGS)


def _is_comment_only(line: str, rel: str) -> bool:
    stripped = line.lstrip()
    if not stripped:
        return True
    suffix = PurePosixPath(rel).suffix.lower()
    if suffix in {".py", ".sh", ".ps1", ".psm1", ".yml", ".yaml", ".toml", ".env"} and stripped.startswith("#"):
        return True
    if stripped.startswith(("//", "/*", "*", "<!--")):
        return True
    return False


def _is_placeholder_literal(value: str) -> bool:
    if PLACEHOLDER_VALUE_RE.search(value):
        return True
    stripped = value.strip()
    if not stripped:
        return True
    # Uniform repeated character like "aaaaaaaaaaaa" or "000000000000"
    if len(set(stripped)) <= 2:
        return True
    return False


def scan_added_line(rel: str, line_no: int, line: str) -> list[StagedFinding]:
    """Scan a single staged added line (privacy-safe: never captures raw value)."""
    if _is_skipped_code_path(rel):
        return []
    if _is_comment_only(line, rel):
        return []
    if INLINE_SUPPRESSION_RE.search(line):
        return []

    findings: list[StagedFinding] = []

    if PRIVATE_KEY_HEADER_RE.search(line):
        findings.append(
            StagedFinding(
                path=rel,
                line=line_no,
                signal="hardcoded_secret_or_encryption_key",
                sub_signal="private_key_block",
                severity="critical",
                action="remove-private-key-from-repo-use-doppler-or-sops",
            )
        )
    elif LIVE_TOKEN_PREFIX_RE.search(line):
        findings.append(
            StagedFinding(
                path=rel,
                line=line_no,
                signal="hardcoded_secret_or_encryption_key",
                sub_signal="live_provider_token_prefix",
                severity="critical",
                action="revoke-and-move-secret-to-doppler",
            )
        )
    else:
        for match in HARDCODED_SECRET_ASSIGN_RE.finditer(line):
            val = match.group(2)
            if not _is_placeholder_literal(val):
                findings.append(
                    StagedFinding(
                        path=rel,
                        line=line_no,
                        signal="hardcoded_secret_or_encryption_key",
                        sub_signal="hardcoded_secret_or_encryption_key_literal",
                        severity="critical",
                        action="move-encryption-or-secret-key-to-server-vault",
                    )
                )
                break

    flagged_client_env = False
    for match in WEB_PUBLIC_ENV_VAR_RE.finditer(line):
        var_name = match.group(1)
        if SAFE_PUBLIC_KEY_SUFFIX_RE.search(var_name):
            continue
        if WEB_PUBLIC_SECRET_TERMS_RE.search(var_name):
            findings.append(
                StagedFinding(
                    path=rel,
                    line=line_no,
                    signal="client_exposed_secret_env",
                    sub_signal="web_public_env_secret",
                    severity="critical",
                    action="remove-public-prefix-keep-secret-server-only",
                )
            )
            flagged_client_env = True
            break

    if not flagged_client_env:
        for match in FLUTTER_DEFINE_KEY_RE.finditer(line):
            var_name = match.group(1) or match.group(2) or ""
            if not var_name or SAFE_PUBLIC_KEY_SUFFIX_RE.search(var_name):
                continue
            if FLUTTER_SECRET_TERMS_RE.search(var_name):
                findings.append(
                    StagedFinding(
                        path=rel,
                        line=line_no,
                        signal="client_exposed_secret_env",
                        sub_signal="flutter_define_secret",
                        severity="critical",
                        action="remove-secret-from-flutter-dart-define",
                    )
                )
                break

    return findings


def scan_staged_diff(staged_files: Sequence[str], diff_text: str) -> list[StagedFinding]:
    """Scan staged filenames and unified `-U0` diff text for security blocks."""
    findings: list[StagedFinding] = []
    seen_files: set[str] = set()

    for raw in staged_files:
        rel = _norm_rel(raw)
        if not rel or rel in seen_files:
            continue
        seen_files.add(rel)
        if is_sensitive_filename(rel):
            findings.append(
                StagedFinding(
                    path=rel,
                    line=1,
                    signal="staged_sensitive_file",
                    sub_signal="sensitive_file_path",
                    severity="critical",
                    action="unstage-and-gitignore-use-doppler-or-sops",
                )
            )

    current_file: str | None = None
    next_line_no = 0
    in_binary = False

    for raw_line in diff_text.splitlines():
        if raw_line.startswith("diff --git "):
            current_file = None
            next_line_no = 0
            in_binary = False
            continue
        if raw_line.startswith("Binary files "):
            in_binary = True
            continue
        if raw_line.startswith("+++ "):
            target = raw_line[4:].strip()
            if target == "/dev/null":
                current_file = None
            elif target.startswith("b/"):
                current_file = _norm_rel(target[2:])
            elif target.startswith('"b/') and target.endswith('"'):
                current_file = _norm_rel(target[3:-1])
            else:
                current_file = _norm_rel(target)
            continue
        hunk_match = HUNK_HEADER_RE.match(raw_line)
        if hunk_match:
            next_line_no = int(hunk_match.group(1))
            in_binary = False
            continue
        if in_binary or current_file is None:
            continue
        if raw_line.startswith("+"):
            findings.extend(scan_added_line(current_file, next_line_no, raw_line[1:]))
            next_line_no += 1

    return findings


def _run_git(repo: Path, args: Sequence[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_check(repo_root: Path) -> tuple[int, dict[str, Any]]:
    """Run Tier 1 staged-only security check on repo_root."""
    resolved = repo_root.resolve()
    bypass_reason = os.environ.get(BYPASS_ENV, "").strip()
    if bypass_reason:
        return 0, {
            "schema_version": SCHEMA_VERSION,
            "status": "bypassed",
            "bypass_env": BYPASS_ENV,
            "bypass_reason_present": True,
            "staged_files": 0,
            "findings": [],
            "message": f"[pre-commit-security-gate] BYPASS active ({BYPASS_ENV}): {bypass_reason}",
        }

    rc_names, out_names, err_names = _run_git(
        resolved,
        ["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
    )
    if rc_names != 0:
        raise RuntimeError(err_names.strip() or "git diff --cached --name-only failed")

    staged_files = [_norm_rel(item) for item in out_names.split("\x00") if item]
    if not staged_files:
        return 0, {
            "schema_version": SCHEMA_VERSION,
            "status": "clean",
            "staged_files": 0,
            "findings": [],
            "message": "[pre-commit-security-gate] No staged files to inspect.",
        }

    rc_diff, diff_text, err_diff = _run_git(
        resolved,
        ["diff", "--cached", "-U0", "--no-color", "--diff-filter=ACMR"],
    )
    if rc_diff != 0:
        raise RuntimeError(err_diff.strip() or "git diff --cached failed")

    findings = scan_staged_diff(staged_files, diff_text)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "status": "blocked" if findings else "clean",
        "staged_files": len(staged_files),
        "findings": [f.to_dict() for f in findings],
    }
    return (1 if findings else 0), payload


def format_text(payload: dict[str, Any]) -> str:
    if payload["status"] == "bypassed":
        return payload["message"] + "\n"
    if payload["status"] == "clean":
        return f"[pre-commit-security-gate] OK ({payload['staged_files']} staged file(s)).\n"
    lines = [
        f"[pre-commit-security-gate] BLOCKED: {len(payload['findings'])} staged security issue(s) detected:"
    ]
    for item in payload["findings"]:
        lines.append(
            f"- [{item['severity']}] {item['signal']} ({item['sub_signal']}) "
            f"{item['path']}:{item['line']} -> {item['action']}"
        )
    lines.append(
        f"Fix or unstage the lines above. False positive: add inline `# sg-security-ok: <reason>` "
        f"or bypass explicitly with {BYPASS_ENV}=<reason>."
    )
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Tier 1 fast pre-commit security gate")
    sub = parser.add_subparsers(dest="command", required=True)
    chk = sub.add_parser("check", help="Inspect staged files and added diff lines")
    chk.add_argument("--repo", required=True, type=Path, help="Target git repository root")
    chk.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        rc, payload = run_check(args.repo)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"[pre-commit-security-gate] error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        stream = sys.stderr if rc != 0 else sys.stdout
        print(format_text(payload), end="", file=stream)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
