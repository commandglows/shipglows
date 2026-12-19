#!/usr/bin/env python3
"""Aggregate sanitized Flutter profile samples into a comparable portfolio snapshot."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
from typing import Any

SAMPLE_SCHEMA = "shipglows.flutter.sample.v1"
AUDIT_SCHEMA = "shipglows.flutter.audit.v1"
HISTORY_NAME = "flutter-audit.v1.json"
MAX_AGE = timedelta(days=30)
SKIP = {".git", ".dart_tool", "build", "packages", "example", "examples", "demo", "demos", "test", "tests"}
SHA_RE = re.compile(r"^[0-9a-f]{7,64}$", re.I)


class AuditError(ValueError):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_time(value: Any) -> datetime:
    if not isinstance(value, str):
        raise AuditError("measured_at must be a UTC ISO8601 timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AuditError("measured_at must be a UTC ISO8601 timestamp") from exc
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise AuditError("measured_at must include UTC timezone")
    return result.astimezone(timezone.utc)


def validate_sample(data: Any, now: datetime | None = None) -> dict[str, Any]:
    if not isinstance(data, dict) or data.get("schema") != SAMPLE_SCHEMA:
        raise AuditError("unsupported sample schema")
    string_fields = ("project", "revision", "platform", "device", "scenario", "measured_at", "launch_id")
    if any(not isinstance(data.get(k), str) or not data[k].strip() for k in string_fields):
        raise AuditError("required identity fields must be non-empty strings")
    if not SHA_RE.fullmatch(data["revision"]):
        raise AuditError("revision must be a git SHA")
    if data.get("mode") != "profile":
        raise AuditError("only profile mode samples are accepted")
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,99}", data[k]) for k in ("project", "device", "scenario", "launch_id")):
        raise AuditError("identity fields contain unsafe characters")
    if data["platform"] not in {"windows", "android", "ios", "macos", "linux", "web"}:
        raise AuditError("unsupported platform")
    if isinstance(data.get("hz"), bool) or not isinstance(data.get("hz"), (int, float)) or not math.isfinite(data["hz"]) or data["hz"] <= 0:
        raise AuditError("hz must be positive")
    when = parse_time(data["measured_at"])
    now = now or utc_now()
    if when > now + timedelta(minutes=5) or when < now - MAX_AGE:
        raise AuditError("sample is stale or future-dated")
    for key in ("frames", "slow_frames", "duration_ms"):
        v = data.get(key)
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise AuditError(f"{key} must be a non-negative integer")
    if data["frames"] < 1 or data["slow_frames"] > data["frames"] or data["duration_ms"] < 1:
        raise AuditError("invalid frame or duration counts")
    for key in ("first_frame_ms", "first_useful_ms", "build_p95_ms", "raster_p95_ms", "span_p95_ms"):
        v = data.get(key)
        if key in ("build_p95_ms", "raster_p95_ms", "span_p95_ms") and v is None:
            raise AuditError(f"{key} is required")
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0):
            raise AuditError(f"{key} must be a finite non-negative number")
    return dict(data)


def _linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def discover_apps(workspace: Path) -> list[Path]:
    root = workspace.resolve(strict=True)
    found: set[Path] = set()
    candidates = [root] if root.name.lower() == "app" else [root / "app"]
    if root.name.lower() != "app":
        candidates.append(root)
    # Workspace-level scan is intentionally one repo directory deep.
    for repo in root.iterdir() if root.name.lower() != "app" else ():
        if repo.is_dir() and not _linked(repo) and repo.name.lower() not in SKIP:
            candidates.extend((repo / "app", repo))
    for candidate in candidates:
        if _linked(candidate) or _linked(candidate / "lib") or not candidate.is_dir():
            continue
        pubspec = candidate / "pubspec.yaml"
        main = candidate / "lib" / "main.dart"
        if pubspec.is_file() and not pubspec.is_symlink() and main.is_file() and not main.is_symlink():
            try:
                text = pubspec.read_text(encoding="utf-8")
            except OSError:
                continue
            if re.search(r"(?m)^\s*sdk\s*:\s*flutter\s*$", text):
                found.add(candidate.resolve())
    return sorted(found, key=lambda p: (p.name.lower(), str(p).lower()))


def _git_revision(app: Path) -> str | None:
    try:
        scope = ["."]
        if app.name.lower() == "app" and not (app / ".git").exists():
            scope.append("../packages")
        revision = subprocess.run(
            ["git", "-C", str(app), "log", "-1", "--format=%H", "--", *scope],
            check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        return revision or None
    except (OSError, subprocess.SubprocessError):
        return None


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    return round(median(values), 3)


def collect_samples(directory: Path | None, now: datetime) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    by_project: dict[str, list[dict[str, Any]]] = {}
    errors: list[str] = []
    if directory is None:
        return by_project, errors
    if not directory.is_dir():
        raise AuditError(f"sample directory does not exist: {directory}")
    seen = {}
    for file in sorted(directory.glob("*.json")):
        try:
            raw = file.read_text(encoding="utf-8-sig")
            data = validate_sample(json.loads(raw), now)
            key = (data["project"], data["launch_id"], parse_time(data["measured_at"]))
            if key in seen:
                if seen[key] != data:
                    raise AuditError("conflicting duplicate measurement")
                continue
            seen[key] = data
            by_project.setdefault(data["project"], []).append(data)
        except (OSError, ValueError, OverflowError) as exc:
            errors.append(f"{file.name}: {exc}")
    return by_project, errors


def aggregate(
    samples: list[dict[str, Any]],
    current_revision: str | None,
    now: datetime,
    startup_samples: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    if not samples:
        return None
    # A project may only contribute one comparable context and revision per snapshot.
    # Launch and timestamp identify one run; duplicate exports never count twice.
    contexts = {
        (x["revision"], x["platform"], x["device"], x["scenario"], x["hz"], x["duration_ms"])
        for x in samples
    }
    if len(contexts) != 1:
        return None
    revision, platform, device, scenario, hz, _duration = next(iter(contexts))
    if current_revision and revision != current_revision:
        return None
    observations = samples + (startup_samples or [])
    for record in startup_samples or []:
        if (record["revision"], record["platform"], record["device"], record["hz"]) != (
            revision, platform, device, hz
        ):
            return None
    latest = max(parse_time(s["measured_at"]) for s in samples)
    if latest < now - MAX_AGE:
        return None
    # Repeating the interaction does not provide another startup observation.
    def startup(field: str) -> dict[str, float]:
        values = {}
        for record in observations:
            value = record.get(field)
            if value is not None:
                values.setdefault(record["launch_id"], value)
        return values

    frames = startup("first_frame_ms")
    useful = startup("first_useful_ms")
    result = {
        "revision": revision, "platform": platform, "device": device,
        "scenario": scenario, "hz": hz, "duration_ms": _duration,
        "measured_at": latest.isoformat().replace("+00:00", "Z"),
        "runs": len(samples),
        "launches": len({s["launch_id"] for s in observations}),
        "first_frame_ms": _median(list(frames.values())),
        "first_useful_ms": _median(list(useful.values())),
        "startup_pairs": len(frames.keys() & useful.keys()),
        "slow_percent": _median([100 * s["slow_frames"] / s["frames"] for s in samples]),
        "frames": sum(s["frames"] for s in samples),
    }
    for key in ("build_p95_ms", "raster_p95_ms", "span_p95_ms"):
        result[key] = _median([s[key] for s in samples])
    return result


def build_snapshot(
    workspace: Path, samples_dir: Path | None, now: datetime | None = None,
    startup_dir: Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    now = now or utc_now()
    sampled, errors = collect_samples(samples_dir, now)
    starts, start_errors = collect_samples(startup_dir, now)
    errors.extend(start_errors)
    apps = []
    for app in discover_apps(workspace):
        project = app.parent.name if app.name.lower() == "app" else app.name
        records = sampled.pop(project, [])
        revision = _git_revision(app)
        startup = starts.pop(project, [])
        measurement = aggregate(records, revision, now, startup) if revision else None
        status = "unmeasured"
        if (records or startup) and measurement is None:
            errors.append(f"{project}: unverifiable revision or inconsistent sample conditions")
        if measurement:
            status = "measured" if measurement["startup_pairs"] >= 3 and measurement["runs"] >= 3 else "partial"
        apps.append({"project": project, "revision": revision, "measurement": measurement, "status": status})
    for project in sampled.keys() | starts.keys():
        errors.append(f"{project}: sample has no matching app")
    return {"schema": AUDIT_SCHEMA, "audited_at": now.isoformat().replace("+00:00", "Z"), "apps": apps}, errors


def history_path() -> Path:
    if os.name != "nt":
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        return base / "shipglows" / "audit-history" / HISTORY_NAME
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "ShipGlows" / "AuditHistory" / HISTORY_NAME


def atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False, newline="\n") as tmp:
            temp_name = tmp.name
            json.dump(payload, tmp, ensure_ascii=False, indent=2)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


HISTORY_LIMIT = 12
REGRESSION_METRICS = ("slow_percent", "build_p95_ms", "raster_p95_ms", "first_useful_ms")


def _measurement_key(value: Any) -> tuple[Any, Any] | None:
    if not isinstance(value, dict):
        return None
    return value.get("revision"), value.get("measured_at")


def _valid_measurement(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and isinstance(value.get("revision"), str)
        and isinstance(value.get("measured_at"), str)
        and all(value.get(k) for k in ("platform", "device", "scenario", "duration_ms", "hz"))
        and isinstance(value.get("runs"), int) and not isinstance(value.get("runs"), bool)
        and value["runs"] >= 3
    )


def _regression(current: Any, history: list[Any], status: str) -> dict[str, Any] | None:
    if status not in {"measured", "partial"} or not _valid_measurement(current):
        return None
    baseline = next((item for item in history if _valid_measurement(item)
                     and item["revision"] != current["revision"]
                     and all(item.get(k) == current.get(k) for k in
                             ("platform", "device", "scenario", "duration_ms", "hz"))), None)
    if baseline is None:
        return None
    for metric in REGRESSION_METRICS:
        previous, now = baseline.get(metric), current.get(metric)
        if (isinstance(previous, bool) or not isinstance(previous, (int, float))
                or isinstance(now, bool) or not isinstance(now, (int, float))):
            continue
        if metric == "slow_percent":
            regressed = now - previous >= 5
        elif metric in ("build_p95_ms", "raster_p95_ms"):
            regressed = previous > 0 and now >= previous * 1.2 and now - previous >= 2
        else:
            regressed = (current.get("startup_pairs", 0) >= 3 and baseline.get("startup_pairs", 0) >= 3
                         and previous > 0 and now >= previous * 1.2 and now - previous >= 100)
        if regressed:
            return {"metric": metric, "previous": previous, "current": now,
                    "baseline_revision": baseline["revision"]}
    return None


def _history_for(prior: dict[str, Any] | None, measurement: Any) -> list[Any]:
    values = []
    if prior and isinstance(prior.get("history"), list):
        values.extend(x for x in prior["history"] if isinstance(x, dict))
    if prior and isinstance(prior.get("measurement"), dict):
        values.append(prior["measurement"])

    unique = {}
    for item in values:
        key = _measurement_key(item)
        if key is not None and key != _measurement_key(measurement) and all(isinstance(v, str) for v in key):
            unique[key] = item
    return sorted(unique.values(), key=lambda x: x.get("measured_at", ""), reverse=True)[:HISTORY_LIMIT]


def persist(snapshot: dict[str, Any], path: Path, *, partial_scan: bool = False) -> None:
    # Reuse prior measurements only for apps still present in the portfolio.
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(old, dict) or old.get("schema") != AUDIT_SCHEMA or not isinstance(old.get("apps"), list):
                raise AuditError("existing audit history has an invalid schema")
        except (OSError, json.JSONDecodeError, AttributeError) as exc:
            raise AuditError(f"cannot preserve existing audit history: {exc}") from exc
        new_by_name = {a["project"]: a for a in snapshot["apps"]}
        old_by_name = {}
        for prior in old["apps"]:
            if not isinstance(prior, dict) or not isinstance(prior.get("project"), str):
                raise AuditError("invalid project in existing audit history")
            old_by_name[prior["project"]] = prior
        for prior in old["apps"]:
            current = new_by_name.get(prior["project"])
            if current is None and partial_scan:
                preserved = dict(prior)
                snapshot["apps"].append(preserved)
                continue
            previous = prior.get("measurement")
            if current is None:
                continue
            if current.get("measurement") is None and isinstance(previous, dict):
                current["measurement"] = previous
                current["status"] = "stale"
                try:
                    if previous.get("revision") == current.get("revision") and current.get("revision") and utc_now() - MAX_AGE <= parse_time(previous.get("measured_at")) <= utc_now():
                        current["status"] = prior.get("status", "partial")
                except (AuditError, TypeError):
                    current["status"] = "stale"
        for current in snapshot["apps"]:
            prior = old_by_name.get(current.get("project"))
            history = _history_for(prior, current.get("measurement"))
            current["history"] = history
            current["regression"] = _regression(current.get("measurement"), history, current.get("status", "unmeasured"))
    atomic_write(path, snapshot)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    portfolio = sub.add_parser("portfolio")
    portfolio.add_argument("workspace", type=Path)
    portfolio.add_argument("--samples", type=Path)
    portfolio.add_argument("--startup-samples", type=Path, help="Additional captures contributing only launch markers")
    portfolio.add_argument("--no-save", action="store_true")
    portfolio.add_argument("--snapshot", type=Path)
    args = parser.parse_args(argv)
    try:
        snapshot, errors = build_snapshot(args.workspace, args.samples, startup_dir=args.startup_samples)
        for error in errors:
            print(f"warning: rejected sample: {error}", file=sys.stderr)
        if errors:
            raise AuditError("invalid samples; history was not changed")
        if not args.no_save:
            if not snapshot["apps"]:
                raise AuditError("no apps found; history was not changed")
            root = args.workspace.resolve()
            single_repo = (root / ".git").exists() or root.name.lower() == "app"
            persist(snapshot, args.snapshot or history_path(), partial_scan=single_repo)
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        return 0
    except (OSError, AuditError) as exc:
        print(f"flutter-audit: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
