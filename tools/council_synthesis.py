#!/usr/bin/env python3
"""Council-lite planner and deterministic moderator synthesis for cross-model review and read-only arena."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 512 * 1024
MAX_DEBATE_ROUNDS = 1
VALID_MODES = ("review", "arena")
VALID_SEVERITIES = ("P0", "P1", "P2")
NON_DISMISSABLE_TAGS = frozenset(
    {"security", "auth", "tenant", "billing", "data_loss", "secret", "blocking_invariant"}
)

# Keep aligned with tools/zone_memory.py SECRET_RE so credentials never enter council inputs/outputs.
SECRET_RE = re.compile(
    r"(?:"
    r"\b(?:(?:sk_live_|sk_test_)[A-Za-z0-9_]{10,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z-]{10,}|"
    r"AIza[0-9A-Za-z_-]{30,})\b"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\b(?:password|passwd|api[_-]?key|secret|bearer|token)\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{8,}"
    r"|https?://[^:@/\s]+:[^@/\s]+@[^\s]+"
    r")",
    re.IGNORECASE,
)


class CouncilError(ValueError):
    """Typed error for council planning, containment, or synthesis checks."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def normalize_rel_path(raw: str) -> str:
    """Normalize a project-relative POSIX path, rejecting absolute or traversal inputs."""
    cleaned = raw.strip().replace("\\", "/")
    if not cleaned:
        raise CouncilError("invalid_path", "Empty path is not allowed.")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise CouncilError("path_escape", f"Absolute paths are not allowed: {raw}")
    parts = [part for part in cleaned.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise CouncilError("path_escape", f"Path traversal is not allowed: {raw}")
    return "/".join(parts)


def resolve_contained_path(root: Path, raw_path: str) -> Path:
    """Resolve `raw_path` strictly inside `root` without following symlinks outside `root`."""
    rel = normalize_rel_path(raw_path)
    root_resolved = root.resolve()
    current = root
    for part in rel.split("/"):
        current = current / part
        if current.is_symlink():
            raise CouncilError("symlink_rejected", f"Symlink path is not allowed: {rel}")
    resolved = current.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise CouncilError("path_escape", f"Path escapes project root: {raw_path}") from exc
    if not current.is_file():
        raise CouncilError("missing_file", f"Input file does not exist: {rel}")
    size = current.stat().st_size
    if size > MAX_FILE_BYTES:
        raise CouncilError("file_too_large", f"File exceeds {MAX_FILE_BYTES} bytes: {rel}")
    return current


def normalize_provider_family(provider: str, model: str = "") -> str:
    """Normalize provider/model pair into a canonical provider family name."""
    p = provider.strip().lower()
    m = model.strip().lower()
    if p in ("openai", "codex") or m.startswith(("gpt-", "o1", "o3", "o4", "codex")):
        return "openai"
    if p in ("anthropic", "claude") or m.startswith(("claude", "opus", "sonnet", "haiku")):
        return "anthropic"
    if p in ("google", "gemini", "antigravity") or m.startswith("gemini"):
        return "google"
    if p in ("xai", "grok") or m.startswith("grok"):
        return "xai"
    return p or (m.split("-", 1)[0] if m else "unknown")


def _parse_available_specs(raw_items: list[str]) -> list[dict[str, str]]:
    parsed: list[dict[str, str]] = []
    for chunk in raw_items:
        for token in chunk.split(","):
            tok = token.strip()
            if not tok:
                continue
            if ":" in tok:
                prov, mod = tok.split(":", 1)
            else:
                prov, mod = "unknown", tok
            prov = prov.strip()
            mod = mod.strip()
            if not mod:
                raise CouncilError("invalid_model_spec", f"Invalid available model spec '{tok}'; expected provider:model.")
            parsed.append(
                {
                    "provider": prov,
                    "model": mod,
                    "family": normalize_provider_family(prov, mod),
                }
            )
    return parsed


def cmd_plan(args: argparse.Namespace) -> dict[str, Any]:
    if args.max_rounds < 0 or args.max_rounds > MAX_DEBATE_ROUNDS:
        raise CouncilError(
            "excessive_rounds",
            f"--max-rounds must be between 0 and {MAX_DEBATE_ROUNDS} to avoid sycophantic debate loops.",
        )

    author_provider = (args.author_provider or "unknown").strip()
    author_model = (args.author_model or "current").strip()
    author_family = normalize_provider_family(author_provider, author_model)
    available = _parse_available_specs(args.available or [])
    if not available:
        available = [{"provider": author_provider, "model": author_model, "family": author_family}]

    if args.roles:
        roles = [r.strip() for r in args.roles.split(",") if r.strip()]
    elif args.mode == "review":
        roles = ["challenger"]
    else:
        roles = ["architect", "critic", "appsec"]

    if args.mode == "arena" and (len(roles) < 2 or len(roles) > 3):
        raise CouncilError("invalid_roles", "Arena mode requires 2 to 3 distinct roles.")
    if args.mode == "review" and len(roles) < 1:
        raise CouncilError("invalid_roles", "Review mode requires at least 1 role.")

    assignments: list[dict[str, Any]] = []
    used_families: set[str] = {author_family} if args.mode == "review" else set()
    used_models: set[str] = {author_model.lower()} if args.mode == "review" else set()

    for role in roles:
        chosen = next((c for c in available if c["family"] not in used_families), None)
        if chosen is None:
            chosen = next((c for c in available if c["model"].lower() not in used_models), None)
        if chosen is None:
            chosen = available[0]
        used_families.add(chosen["family"])
        used_models.add(chosen["model"].lower())
        assignments.append(
            {
                "role": role,
                "provider": chosen["provider"],
                "model": chosen["model"],
                "family": chosen["family"],
                "independent_pass": True,
                "read_only": True,
            }
        )

    if args.mode == "review":
        distinct_families = {a["family"] for a in assignments} | {author_family}
        distinct_models = {a["model"].lower() for a in assignments} | {author_model.lower()}
    else:
        distinct_families = {a["family"] for a in assignments}
        distinct_models = {a["model"].lower() for a in assignments}

    if len(distinct_families) >= 2:
        cross_status = "cross_provider"
    elif len(distinct_models) >= 2:
        cross_status = "same_provider_distinct_tier"
    else:
        cross_status = "single_provider_fallback"

    return {
        "ok": True,
        "command": "plan",
        "mode": args.mode,
        "read_only": True,
        "no_anchoring": True,
        "risk_path_escalated": bool(args.risk_path),
        "max_debate_rounds": args.max_rounds,
        "author": {
            "provider": author_provider,
            "model": author_model,
            "family": author_family,
        },
        "cross_model_status": cross_status,
        "assignments": assignments,
    }


def _norm_key(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _normalize_tags(raw_tags: Any) -> list[str]:
    if not isinstance(raw_tags, list):
        return []
    return [str(t).strip().lower().replace("-", "_") for t in raw_tags if str(t).strip()]


def cmd_synthesize(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.project_root)
    input_path = resolve_contained_path(root, args.input)
    raw_text = input_path.read_text(encoding="utf-8")
    if SECRET_RE.search(raw_text):
        raise CouncilError("secret_detected", f"Potential secret/credential detected in {args.input}.")
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise CouncilError("invalid_json", f"Invalid JSON in {args.input}: {exc}") from exc

    if not isinstance(data, dict):
        raise CouncilError("invalid_schema", "Council synthesis input must be a JSON object.")
    mode = data.get("mode", "review")
    if mode not in VALID_MODES:
        raise CouncilError("invalid_schema", f"mode must be one of {VALID_MODES}.")
    ballots = data.get("ballots")
    if not isinstance(ballots, list):
        raise CouncilError("invalid_schema", "'ballots' must be a list.")
    min_ballots = 2 if mode == "arena" else 1
    if len(ballots) < min_ballots:
        raise CouncilError("insufficient_ballots", f"Mode '{mode}' requires at least {min_ballots} ballot(s).")

    merged_map: dict[tuple[str, str], dict[str, Any]] = {}
    dismissed_ledger: list[dict[str, Any]] = []
    blocked_dismissals: list[dict[str, Any]] = []
    dissenting_views: list[dict[str, Any]] = []
    agreements: list[str] = []
    recommendations: list[dict[str, str]] = []
    families_seen: set[str] = set()
    models_seen: set[str] = set()

    for idx, ballot in enumerate(ballots):
        if not isinstance(ballot, dict):
            raise CouncilError("invalid_schema", f"ballots[{idx}] must be an object.")
        role = str(ballot.get("role") or f"participant-{idx + 1}").strip()
        provider = str(ballot.get("provider") or "unknown").strip()
        model = str(ballot.get("model") or "unknown").strip()
        families_seen.add(normalize_provider_family(provider, model))
        models_seen.add(model.lower())

        rec = str(ballot.get("recommendation") or "").strip()
        if rec:
            recommendations.append({"role": role, "model": model, "recommendation": rec})

        for agr in ballot.get("agreements") or []:
            text = str(agr).strip()
            if text and text not in agreements:
                agreements.append(text)

        dissent_text = str(ballot.get("dissent") or "").strip()
        if dissent_text:
            dissenting_views.append({"role": role, "model": model, "dissent": dissent_text, "recommendation": rec})

        for finding in ballot.get("findings") or []:
            if not isinstance(finding, dict):
                raise CouncilError("invalid_schema", f"ballots[{idx}] finding must be an object.")
            sev = str(finding.get("severity") or "P2").upper()
            if sev not in VALID_SEVERITIES:
                raise CouncilError("invalid_schema", f"Invalid finding severity '{sev}'; expected {VALID_SEVERITIES}.")
            target = str(finding.get("target") or "").strip()
            summary = str(finding.get("summary") or "").strip()
            if not target or not summary:
                raise CouncilError("invalid_schema", "Every finding requires non-empty 'target' and 'summary'.")
            key = (_norm_key(target), sev)
            entry = merged_map.setdefault(
                key,
                {
                    "severity": sev,
                    "target": target,
                    "summaries": [],
                    "actions": [],
                    "sources": [],
                    "tags": [],
                    "corroborated": False,
                },
            )
            if summary not in entry["summaries"]:
                entry["summaries"].append(summary)
            action = str(finding.get("action") or "").strip()
            if action and action not in entry["actions"]:
                entry["actions"].append(action)
            src_label = f"{role} ({model})"
            if src_label not in entry["sources"]:
                entry["sources"].append(src_label)
            for t in _normalize_tags(finding.get("tags")):
                if t not in entry["tags"]:
                    entry["tags"].append(t)
            entry["corroborated"] = len(entry["sources"]) >= 2

        for dis in ballot.get("dismissed") or []:
            if not isinstance(dis, dict):
                raise CouncilError("invalid_schema", f"ballots[{idx}] dismissed item must be an object.")
            target = str(dis.get("target") or "").strip()
            reason = str(dis.get("reason") or "").strip()
            tags = _normalize_tags(dis.get("tags"))
            if not target or not reason:
                raise CouncilError("invalid_schema", "Every dismissed item requires non-empty 'target' and 'reason'.")
            forbidden = sorted(set(tags) & NON_DISMISSABLE_TAGS)
            if forbidden:
                blocked_dismissals.append(
                    {
                        "role": role,
                        "target": target,
                        "reason": reason,
                        "forbidden_tags": forbidden,
                    }
                )
            else:
                dismissed_ledger.append(
                    {
                        "role": role,
                        "model": model,
                        "target": target,
                        "reason": reason,
                    }
                )

    sev_rank = {"P0": 0, "P1": 1, "P2": 2}
    merged_findings = sorted(
        merged_map.values(),
        key=lambda f: (sev_rank[f["severity"]], not f["corroborated"], f["target"]),
    )

    rec_norm = {_norm_key(r["recommendation"]) for r in recommendations if r["recommendation"]}
    if len(rec_norm) > 1:
        for r in recommendations:
            if not any(d["role"] == r["role"] and d["recommendation"] == r["recommendation"] for d in dissenting_views):
                dissenting_views.append(
                    {
                        "role": r["role"],
                        "model": r["model"],
                        "dissent": f"Divergent recommendation: {r['recommendation']}",
                        "recommendation": r["recommendation"],
                    }
                )
    consensus = len(rec_norm) <= 1 and not any(d.get("dissent") for d in dissenting_views)

    declared_status = str(data.get("cross_model_status") or "").strip()
    if declared_status in {"cross_provider", "same_provider_distinct_tier", "single_provider_fallback"}:
        cross_status = declared_status
    elif len(families_seen) >= 2:
        cross_status = "cross_provider"
    elif len(models_seen) >= 2:
        cross_status = "same_provider_distinct_tier"
    else:
        cross_status = "single_provider_fallback"

    ok = len(blocked_dismissals) == 0
    return {
        "ok": ok,
        "command": "synthesize",
        "mode": mode,
        "scope": str(data.get("scope") or "").strip(),
        "read_only": True,
        "cross_model_status": cross_status,
        "consensus": consensus,
        "agreements": agreements,
        "merged_findings": merged_findings,
        "dismissed_ledger": dismissed_ledger,
        "blocked_dismissals": blocked_dismissals,
        "dissenting_views": dissenting_views,
    }


def _print_result(payload: dict[str, Any], fmt: str) -> None:
    if fmt == "json":
        print(json.dumps(payload, indent=2))
        return
    if payload.get("command") == "plan":
        print(f"Council Plan ({payload['mode']}): cross_model_status={payload['cross_model_status']} max_rounds={payload['max_debate_rounds']}")
        for item in payload["assignments"]:
            print(f"  - {item['role']}: {item['provider']}:{item['model']} (family={item['family']}, read_only={item['read_only']})")
        return

    status = "OK" if payload.get("ok") else "BLOCKED"
    print(f"Council Synthesis ({payload['mode']}) [{status}]: cross_model_status={payload['cross_model_status']} consensus={payload['consensus']}")
    if payload.get("merged_findings"):
        print("Merged Findings:")
        for f in payload["merged_findings"]:
            corr = " [CORROBORATED]" if f["corroborated"] else ""
            print(f"  - {f['severity']}{corr} {f['target']}: {' | '.join(f['summaries'])} (sources: {', '.join(f['sources'])})")
    print("Dismissed / Écarté:")
    if payload.get("dismissed_ledger"):
        for d in payload["dismissed_ledger"]:
            print(f"  - {d['target']} ({d['role']}): {d['reason']}")
    else:
        print("  - Dismissed: none")
    if payload.get("blocked_dismissals"):
        print("Blocked Dismissals (NON-DISMISSABLE):")
        for b in payload["blocked_dismissals"]:
            print(f"  - {b['target']} ({b['role']}): tags={','.join(b['forbidden_tags'])} — {b['reason']}")
    if payload.get("dissenting_views"):
        print("Dissenting Views:")
        for dv in payload["dissenting_views"]:
            print(f"  - {dv['role']} ({dv['model']}): {dv['dissent']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", default=".", help="Project root directory (default: .)")
    parser.add_argument("--format", choices=("text", "markdown", "json"), default="text", help="Output format")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_plan = sub.add_parser("plan", help="Plan cross-model review or read-only arena role assignments")
    p_plan.add_argument("--mode", choices=VALID_MODES, required=True)
    p_plan.add_argument("--author-provider", default="unknown")
    p_plan.add_argument("--author-model", default="current")
    p_plan.add_argument("--available", action="append", default=[], help="Available provider:model (repeatable or CSV)")
    p_plan.add_argument("--roles", default="", help="Comma-separated roles")
    p_plan.add_argument("--risk-path", action="store_true", help="Mark risk-path escalation active")
    p_plan.add_argument("--max-rounds", type=int, default=1, help=f"Max rebuttal/critique rounds (0..{MAX_DEBATE_ROUNDS})")

    p_syn = sub.add_parser("synthesize", help="Synthesize read-only ballots with Dissenting Views and Dismissed ledger")
    p_syn.add_argument("--input", required=True, help="Project-relative JSON file containing council ballots")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dispatch = {"plan": cmd_plan, "synthesize": cmd_synthesize}
        payload = dispatch[args.subcommand](args)
    except CouncilError as exc:
        err_payload = {"ok": False, "error_code": exc.code, "error": str(exc)}
        if args.format == "json":
            print(json.dumps(err_payload, indent=2))
        else:
            print(f"ERROR [{exc.code}]: {exc}", file=sys.stderr)
        return 1
    _print_result(payload, args.format)
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
