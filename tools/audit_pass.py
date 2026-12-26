"""Index a consolidated, direct project audit without modifying the audited product."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import shipglows_blitz_claim as storage
else:
    import shipglows_blitz_claim as storage

SKILLS = Path(__file__).resolve().parents[1] / "skills"
MARKERS = {"healthy": "🟢", "warning": "🟠", "critical": "🔴", "unknown": "🟡"}


def record(args: argparse.Namespace) -> str:
    root = storage.resolve_git_root(args.root)
    if root != args.root.resolve(strict=True):
        raise ValueError("Select the project Git root explicitly")
    for value in (args.skill, args.surface, args.run_id):
        if not storage.SLUG_RE.fullmatch(value):
            raise ValueError("Use lowercase slugs for skill, run and surface")
    if not (SKILLS / args.skill / "SKILL.md").is_file():
        raise ValueError("Unknown skill")
    matrix = json.loads((SKILLS / "references/audit-cadence-matrix.json").read_text(encoding="utf-8"))
    if args.domain != "unclassified" and args.domain not in {d["id"] for d in matrix["domains"]}:
        raise ValueError("Unknown audit domain")
    for value in [root.name, args.scope, args.issues, args.run_id, args.surface,
                  *[v for v in (args.remaining, args.trigger) if v is not None]]:
        storage._validate_text("audit field", value)
        if any(c in value for c in r"|\[]"):
            raise ValueError("Use plain text without record delimiters")
    today = date.today()
    complete = args.coverage == "complete"
    if complete:
        if not args.verified or args.result == "unknown" or args.remaining is not None:
            raise ValueError("A complete review requires conclusive evidence with no outstanding checks")
        if args.next_due and args.next_due < today:
            raise ValueError("Deadline predates this audit")
    elif not args.remaining or args.result == "healthy" or args.next_due or args.resolves or args.verified:
        raise ValueError("A partial review needs outstanding checks and cannot renew coverage")
    for key in args.resolves:
        storage._validate_text("resolved id", key)
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", key):
            raise ValueError("Invalid pending audit ID")

    identifier = f"audit-{args.run_id}-{args.surface}-{args.domain}"
    fields = {
        "id": identifier, "date": today.isoformat(), "domain": args.domain,
        "scope": args.scope, "coverage": args.coverage,
        "verification": "verified" if complete else "pending",
        "remaining": args.remaining, "overall": args.result, "issues": args.issues,
        "source": "skill", "skill": args.skill, "surface": args.surface,
        "trigger": args.trigger, "next_due": args.next_due,
        "resolves": ",".join(args.resolves) or None,
    }
    head = f"{MARKERS[args.result]} [{root.name}] audit: {args.domain}"
    row = " | ".join([head, *(f"{k}: {v}" for k, v in fields.items() if v is not None)])
    return storage.save_audit_record(root, identifier, row, resolves=tuple(args.resolves), domain=args.domain)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    for option in ("skill", "run-id", "domain", "surface", "scope", "issues"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--coverage", choices=["complete", "partial"], required=True)
    parser.add_argument("--result", choices=MARKERS, required=True)
    parser.add_argument("--verified", action="store_true")
    parser.add_argument("--remaining")
    parser.add_argument("--trigger")
    parser.add_argument("--next-due", type=date.fromisoformat)
    parser.add_argument("--resolves", action="append", default=[])
    try:
        identifier = record(parser.parse_args())
    except (OSError, ValueError, storage.ClaimError) as error:
        print(json.dumps({"status": "not_confirmed", "reason": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps({"status": "ok", "id": identifier}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
