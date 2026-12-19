"""Local cockpit bridge. Never start, restart or stop a development session."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from . import shipglows_flutter_audit as audit
else:
    import shipglows_flutter_audit as audit

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")
DEVICE = "windows-local"


@contextmanager
def exclusive(folder):
    # The OS releases the lock even if the cockpit or a worker crashes.
    import msvcrt
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "flutter-loop.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def session_for(app, registry):
    matches = [
        s for p in registry["projects"] if Path(p["path"]) == app
        for s in (p.get("sessions") or [])
        if s.get("flutterDevice") == "windows" and s.get("status") == "running"
        and s.get("flutterMode") == "profile" and s.get("flutterEnvironment") == "dev"
    ]
    if len(matches) != 1:
        return None
    start = audit.parse_time(matches[0].get("startedAtUtc") or matches[0].get("startTimeUtc"))
    elapsed = start - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return str(elapsed // datetime.resolution)


def source_ready(app, revision, launch):
    def git(*args):
        return subprocess.run(["git", "-C", str(app), *args], capture_output=True,
                              text=True, timeout=15, check=True).stdout.strip()
    if not revision or int(git("show", "-s", "--format=%ct", revision)) >= int(launch) // 1000000:
        return False
    paths = ["lib", "windows", "assets", "pubspec.yaml", "pubspec.lock"]
    if not (app / ".git").exists():
        paths.append("../packages")
    return not git("status", "--porcelain", "--", *paths)


def capture(app, folder, hz, launch):
    worker = ROOT / "tools" / "collect_flutter_profile.ps1"
    command = [os.getenv("SHIPGLOWS_MANAGED_PWSH") or "pwsh.exe", "-NoProfile",
               "-NonInteractive", "-File", str(worker), "-ProjectPath", str(app),
               "-Samples", str(folder), "-Device", DEVICE, "-Hz", str(hz),
               "-ExpectedLaunchId", launch]
    subprocess.run(command, cwd=ROOT, timeout=180, check=True, capture_output=True)


def run_project(app, path, registry, hz, manual=False, collect=capture, ready=source_ready):
    if not 1 <= hz <= 1000:
        raise ValueError("Invalid refresh rate")
    project = app.parent.name
    snapshot, errors = audit.build_snapshot(app, None)
    if errors or len(snapshot["apps"]) != 1 or snapshot["apps"][0]["project"] != project:
        return "missing"
    row = snapshot["apps"][0]
    prior = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"apps": []}
    old = next((p for p in prior["apps"] if p["project"] == project), {})
    if old.get("revision") != row["revision"] or not old:
        audit.persist(snapshot, path, partial_scan=True)
    launch = session_for(app, registry)
    if not launch:
        return "waiting"
    last = old.get("measurement") or {}
    if last.get("profile_launch") == launch:
        if last.get("revision") != row["revision"]:
            return "rebuild"
        if not manual:
            return "current"
    revision = row["revision"]
    if not ready(app, revision, launch):
        return "rebuild"
    with tempfile.TemporaryDirectory(prefix="sg-profile-") as tmp:
        folder = Path(tmp)
        collect(app, folder, hz, launch)
        records, errors = audit.collect_samples(folder, audit.utc_now())
        batch = records.get(project, [])
        if errors or len(batch) != 3 or len(records) != 1 or any(
            s["launch_id"] != launch or s["device"] != DEVICE or s["hz"] != hz
            or s["scenario"] != "window-resize" or s["platform"] != "windows"
            or s["duration_ms"] != 5000 or s["revision"] != revision for s in batch
        ):
            return "invalid"
        result, errors = audit.build_snapshot(app, folder)
        if errors or result["apps"][0]["revision"] != revision or not ready(app, revision, launch):
            return "invalid"
        measurement = result["apps"][0]["measurement"]
        measurement["profile_launch"] = launch
        # Preserve one independent startup pair per managed launch, never
        # pooling different revisions, display rates or interaction contexts.
        pairs = {}
        for record in [last, *old.get("history", [])]:
            if (record.get("profile_launch") and record.get("profile_launch") != launch
                    and all(record.get(k) == measurement[k] for k in
                            ("device", "hz", "revision", "platform", "scenario", "duration_ms"))
                    and record.get("launch_pair") and
                    audit.parse_time(record["measured_at"]) >= audit.utc_now() - audit.MAX_AGE):
                pairs.setdefault(record["profile_launch"], record["launch_pair"])
        if measurement["startup_pairs"]:
            pair = [measurement["first_frame_ms"], measurement["first_useful_ms"]]
            measurement["launch_pair"] = pair
            pairs[launch] = pair
            measurement["startup_pairs"] = len(pairs)
            measurement["launches"] = len(pairs)
            measurement["first_frame_ms"] = audit._median([p[0] for p in pairs.values()])
            measurement["first_useful_ms"] = audit._median([p[1] for p in pairs.values()])
            if len(pairs) >= 3:
                result["apps"][0]["status"] = "measured"
        audit.persist(result, path, partial_scan=True)
    return "measured"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["scan", "tick", "measure", "enable", "disable"])
    parser.add_argument("--project", default="")
    parser.add_argument("--hz", type=int)
    args = parser.parse_args()
    path = audit.history_path()
    with exclusive(path.parent) as acquired:
        if not acquired:
            return "busy"
        workspace = ROOT.parent
        if args.action == "scan":
            snapshot, errors = audit.build_snapshot(workspace, None)
            if errors or not snapshot["apps"]:
                return "missing"
            audit.persist(snapshot, path)
            return "scanned"
        if not NAME.fullmatch(args.project):
            return "missing"
        app = workspace / args.project / "app"
        if app.resolve() != app or not app.is_dir():
            return "missing"
        settings = path.parent / "flutter-auto.v1.json"
        enabled = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
        if args.action in ("enable", "disable"):
            if args.action == "enable":
                if not args.hz or not 1 <= args.hz <= 1000:
                    return "invalid"
                enabled[args.project] = args.hz
            else:
                enabled.pop(args.project, None)
            audit.atomic_write(settings, enabled)
            return "saved"
        if args.action == "tick":
            if args.project not in enabled:
                return "disabled"
            args.hz = enabled[args.project]
        registry = path.parent.parent / "DevServer" / "registry.json"
        return run_project(app, path, json.loads(registry.read_text(encoding="utf-8-sig")),
                           args.hz, manual=args.action == "measure")


if __name__ == "__main__":
    try:
        print(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("failed")
        raise SystemExit(1)
