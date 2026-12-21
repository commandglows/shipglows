#!/usr/bin/env python3
"""Unified supply-chain pin, main-branch ancestry, lockfile, and wrapper checker.

Single source of truth for ShipGlows shared engine discovery (`engine-refs`)
imported by `tools/pre_push_gate.py` and exposed directly as `shipglows check-pins`.
100% Python stdlib; strictly read-only on `check` (never runs `git fetch`).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[1])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

ENGINE_DIR_TO_REPO: dict[str, str] = {
    "shipglows-app-engine": "app-engine",
    "shipglows-audio-engine": "audio-engine",
    "shipglows-email-engine": "email-engine",
    "shipglows-analytics-engine": "analytics-engine",
    "shipglows-astro-engine": "astro-engine",
    "shipglows-window-engine": "window-engine",
}

SKIP_DIRS: set[str] = {
    ".git",
    "node_modules",
    ".dart_tool",
    "build",
    "dist",
    ".astro",
    ".next",
    ".turbo",
    ".vercel",
    "__pycache__",
    ".venv",
    "venv",
    ".flox",
}

LOCKFILES: tuple[str, ...] = (
    "pnpm-lock.yaml",
    "package-lock.json",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
)

PACKAGE_MANAGER_LOCKFILES: dict[str, frozenset[str]] = {
    "pnpm": frozenset({"pnpm-lock.yaml"}),
    "npm": frozenset({"package-lock.json"}),
    "yarn": frozenset({"yarn.lock"}),
    "bun": frozenset({"bun.lock", "bun.lockb"}),
}

PATH_DEP_RE = re.compile(r"""^\s+path:\s*["']?([^"'\s#]+)""", re.MULTILINE)
LINK_DEP_RE = re.compile(r"^(?:link|file):(.+)$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
RETIRED_ASTRO_ENGINE_RE = re.compile(r"""(?:^|['"\s])@shipglows/astro-engine(?:['"/:@\s]|$)""")
CURL_PIPE_BASH_RE = re.compile(r"\bcurl\b[^\n|]*\|\s*(?:ba)?sh\b")
HARDCODED_SHA_LITERAL_RE = re.compile(r"""['"][0-9a-f]{40}['"]""")
HARDCODED_RESOLVE_RE = re.compile(r"\bresolve_pinned_ref\b")
DEFAULT_REMOTE_TIMEOUT_SECONDS = 10


def known_engine_dir_to_repo() -> dict[str, str]:
    """Merge built-in ENGINE_DIR_TO_REPO with valid engines from the private capabilities registry."""
    merged = dict(ENGINE_DIR_TO_REPO)
    try:
        from cli.private_data import load_config as load_private_data_config

        data_dir = load_private_data_config().get("SHIPGLOWS_PRIVATE_DATA_DIR")
        if not data_dir:
            return merged
        reg_path = Path(data_dir) / "capabilities" / "registry.json"
        if not reg_path.is_file() or reg_path.is_symlink():
            return merged
        if reg_path.stat().st_size > 16 * 1024 * 1024:
            return merged
        payload = json.loads(reg_path.read_text(encoding="utf-8", errors="replace"))
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            return merged
        for entry in payload.get("engines", []):
            if not isinstance(entry, dict):
                continue
            repo_dir = entry.get("repo_dir")
            slug = entry.get("slug")
            if isinstance(repo_dir, str) and repo_dir and isinstance(slug, str) and slug:
                merged.setdefault(repo_dir, slug)
    except Exception:
        return dict(ENGINE_DIR_TO_REPO)
    return merged


def _resolve_executable(name: str) -> str:
    if os.path.isabs(name):
        return name
    if os.name == "nt":
        for ext in (".cmd", ".bat", ".exe", ""):
            found = shutil.which(f"{name}{ext}" if ext else name)
            if found:
                return found
    found = shutil.which(name)
    return found or name


def _run_git(
    repo: Path, args: Sequence[str], *, timeout: int | None = None
) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    git_bin = _resolve_executable("git")
    try:
        proc = subprocess.run(
            [git_bin, "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"git timed out after {timeout}s"
    except OSError as exc:
        return 127, "", str(exc)


def _git_head(checkout: Path) -> str:
    rc, out, _ = _run_git(checkout, ["rev-parse", "HEAD"])
    return out.strip() if rc == 0 else ""


def _resolve_remote_default_ref(checkout: Path, default_branch: str = "main") -> str:
    candidates = [f"refs/remotes/origin/{default_branch}"]
    if default_branch == "main":
        candidates.append("refs/remotes/origin/master")
    for ref in candidates:
        rc, _, _ = _run_git(checkout, ["rev-parse", "--verify", "--quiet", ref])
        if rc == 0:
            return ref
    return ""


def _git_commit_exists(checkout: Path, commit: str) -> bool:
    if not SHA_RE.match(commit):
        return False
    rc, _, _ = _run_git(checkout, ["cat-file", "-e", f"{commit}^{{commit}}"])
    return rc == 0


def _git_is_ancestor(checkout: Path, ancestor: str, descendant: str) -> bool:
    if not SHA_RE.match(ancestor) or not descendant:
        return False
    rc, _, _ = _run_git(checkout, ["merge-base", "--is-ancestor", ancestor, descendant])
    return rc == 0


def _git_is_pushed(checkout: Path, commit: str) -> bool:
    if not SHA_RE.match(commit):
        return False
    rc, out, _ = _run_git(checkout, ["branch", "-r", "--contains", commit])
    return rc == 0 and bool(out.strip())


def _git_ls_remote_branch(
    checkout: Path, branch: str = "main", timeout: int = DEFAULT_REMOTE_TIMEOUT_SECONDS
) -> tuple[bool, str, str]:
    rc, out, err = _run_git(
        checkout, ["ls-remote", "--heads", "origin", branch], timeout=timeout
    )
    if rc != 0:
        return False, "", (err or out).strip() or f"exit {rc}"
    for line in out.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1] == f"refs/heads/{branch}" and SHA_RE.match(parts[0]):
            return True, parts[0], ""
    return False, "", f"remote branch refs/heads/{branch} not found on origin"


def _check_pin_on_main(
    checkout: Path,
    pin: str,
    *,
    default_branch: str = "main",
    verify_remote: bool = False,
) -> tuple[str, str]:
    """Return (state, note) validating pin presence and main-branch ancestry.

    Possible states:
    - "on_main": verified ancestor of origin/<default_branch> (and remote main if verify_remote=True)
    - "not_on_main": commit exists on a remote branch, but is not an ancestor of main
    - "unpushed": commit is not reachable from any remote branch
    - "remote_unreachable": verify_remote=True and origin could not be queried
    """
    local_remote_ref = _resolve_remote_default_ref(checkout, default_branch=default_branch)
    if verify_remote:
        ok, remote_sha, err = _git_ls_remote_branch(checkout, branch=default_branch)
        if not ok:
            return "remote_unreachable", err
        if pin == remote_sha:
            return "on_main", ""
        if _git_commit_exists(checkout, remote_sha):
            if _git_is_ancestor(checkout, pin, remote_sha):
                return "on_main", ""
            if _git_is_pushed(checkout, pin):
                return "not_on_main", f"not an ancestor of remote {default_branch} ({remote_sha[:8]})"
            return "unpushed", f"not pushed to remote {default_branch} ({remote_sha[:8]})"
        # Remote main moved ahead of local refs; never mutate via git fetch.
        if local_remote_ref and _git_is_ancestor(checkout, pin, local_remote_ref):
            return "on_main", f"remote {default_branch} moved ahead ({remote_sha[:8]}); local tracking ref confirms ancestry"
        if _git_is_pushed(checkout, pin):
            return "not_on_main", f"not an ancestor of local {local_remote_ref or default_branch} and differs from remote {remote_sha[:8]}"
        return "unpushed", f"not pushed to remote {default_branch} ({remote_sha[:8]})"

    if local_remote_ref and _git_is_ancestor(checkout, pin, local_remote_ref):
        return "on_main", ""
    if _git_is_pushed(checkout, pin):
        target = local_remote_ref.removeprefix("refs/remotes/") if local_remote_ref else f"origin/{default_branch}"
        return "not_on_main", f"commit is pushed on a remote ref but not on {target}"
    return "unpushed", ""


def _walk_project_dirs(repo_root: Path) -> list[Path]:
    dirs: list[Path] = []
    for root, subdirs, _ in os.walk(repo_root):
        subdirs[:] = sorted(d for d in subdirs if d not in SKIP_DIRS)
        dirs.append(Path(root))
    return sorted(set(dirs))


def _match_engine_segment(
    target_path: Path, engines_root: Path | None, self_repo_root: Path | None = None
) -> tuple[str, Path] | None:
    parts = target_path.parts
    engine_map = known_engine_dir_to_repo()
    self_resolved = self_repo_root.resolve() if self_repo_root is not None else None
    for idx, part in enumerate(parts):
        repo_short = engine_map.get(part)
        if not repo_short:
            continue
        candidate = Path(*parts[: idx + 1])
        if engines_root is not None and (engines_root / part).exists():
            candidate = engines_root / part
        if self_resolved is not None and candidate.resolve() == self_resolved:
            continue
        return repo_short, candidate
    return None


def _engines_from_pubspec(
    consumer_dir: Path, engines_root: Path | None, self_repo_root: Path | None = None
) -> dict[str, Path]:
    engines: dict[str, Path] = {}
    seen: set[Path] = set()
    queue: list[Path] = [consumer_dir.resolve()]
    while queue:
        directory = queue.pop()
        if directory in seen:
            continue
        seen.add(directory)
        pubspec = directory / "pubspec.yaml"
        if not pubspec.is_file():
            continue
        text = pubspec.read_text(encoding="utf-8", errors="replace")
        for match in PATH_DEP_RE.finditer(text):
            rel = match.group(1)
            raw_target = Path(os.path.normpath(str(directory / rel)))
            matched = _match_engine_segment(raw_target, engines_root, self_repo_root)
            if matched:
                repo_short, checkout = matched
                engines[repo_short] = checkout
                resolved_sub = raw_target
                if engines_root is not None and not resolved_sub.exists():
                    parts = raw_target.parts
                    idx = parts.index(checkout.name)
                    resolved_sub = engines_root / checkout.name / Path(*parts[idx + 1 :])
                if resolved_sub.exists():
                    queue.append(resolved_sub.resolve())
            elif raw_target.exists():
                queue.append(raw_target.resolve())
    return engines


def _engines_from_package_json(
    consumer_dir: Path, engines_root: Path | None, self_repo_root: Path | None = None
) -> dict[str, Path]:
    pkg_file = consumer_dir / "package.json"
    if not pkg_file.is_file():
        return {}
    try:
        pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        return {}
    engines: dict[str, Path] = {}
    for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        deps = pkg.get(section)
        if not isinstance(deps, dict):
            continue
        for spec in deps.values():
            if not isinstance(spec, str):
                continue
            match = LINK_DEP_RE.match(spec.strip())
            if not match:
                continue
            raw_target = Path(os.path.normpath(str(consumer_dir.resolve() / match.group(1))))
            matched = _match_engine_segment(raw_target, engines_root, self_repo_root)
            if matched:
                repo_short, checkout = matched
                engines[repo_short] = checkout
    return engines


def find_consumer_engines(
    consumer_dir: Path, engines_root: Path | None = None, self_repo_root: Path | None = None
) -> dict[str, Path]:
    """Return mapping of engine short name -> local checkout directory for a consumer dir."""
    engines: dict[str, Path] = {}
    if (consumer_dir / "pubspec.yaml").is_file():
        engines.update(_engines_from_pubspec(consumer_dir, engines_root, self_repo_root))
    if (consumer_dir / "package.json").is_file():
        engines.update(_engines_from_package_json(consumer_dir, engines_root, self_repo_root))
    return dict(sorted(engines.items()))


def discover_consumer_dirs(repo_root: Path, engines_root: Path | None = None) -> list[Path]:
    """Find all directories inside repo_root that depend on sibling shared engines."""
    consumers: list[Path] = []
    for directory in _walk_project_dirs(repo_root):
        if not ((directory / "pubspec.yaml").is_file() or (directory / "package.json").is_file()):
            continue
        if find_consumer_engines(directory, engines_root=engines_root, self_repo_root=repo_root):
            consumers.append(directory)
    return consumers


def discover_all_engine_ref_dirs(repo_root: Path, engines_root: Path | None = None) -> list[Path]:
    """Find all directories that either depend on sibling engines or contain an engine-refs file."""
    found: set[Path] = set(discover_consumer_dirs(repo_root, engines_root=engines_root))
    for directory in _walk_project_dirs(repo_root):
        if (directory / "engine-refs").is_file():
            found.add(directory)
    return sorted(found)


def parse_engine_refs_strict(consumer_dir: Path) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Parse engine-refs strictly, returning (pins_map, format_issues)."""
    refs_file = consumer_dir / "engine-refs"
    pins: dict[str, str] = {}
    issues: list[dict[str, str]] = []
    if not refs_file.is_file():
        return pins, issues

    for line_no, raw_line in enumerate(
        refs_file.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
    ):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if len(parts) != 2:
            issues.append(
                {
                    "repository": parts[0] if parts else f"line:{line_no}",
                    "pin": stripped,
                    "state": "invalid_pin",
                    "detail": f"line {line_no}: expected '<repo> <40-char-sha>'",
                }
            )
            continue
        repo_short, sha = parts
        if repo_short in pins:
            issues.append(
                {
                    "repository": repo_short,
                    "pin": sha,
                    "state": "duplicate_pin",
                    "detail": f"line {line_no}: duplicate entry for {repo_short}",
                }
            )
            continue
        pins[repo_short] = sha
        if not SHA_RE.match(sha):
            issues.append(
                {
                    "repository": repo_short,
                    "pin": sha,
                    "state": "invalid_pin",
                    "detail": f"line {line_no}: pin {sha!r} is not a 40-char lowercase hex SHA",
                }
            )
    return pins, issues


def read_engine_refs(consumer_dir: Path) -> dict[str, str]:
    pins, _ = parse_engine_refs_strict(consumer_dir)
    return pins


def inspect_consumer_engines(
    consumer_dir: Path,
    engines_root: Path | None = None,
    self_repo_root: Path | None = None,
    *,
    default_branch: str = "main",
    verify_remote: bool = False,
) -> tuple[dict[str, Path], list[dict[str, str]]]:
    engines = find_consumer_engines(consumer_dir, engines_root=engines_root, self_repo_root=self_repo_root)
    pins, format_issues = parse_engine_refs_strict(consumer_dir)
    format_issue_by_repo: dict[str, list[dict[str, str]]] = {}
    statuses: list[dict[str, str]] = []

    for issue in format_issues:
        repo_key = issue["repository"]
        if repo_key in engines:
            format_issue_by_repo.setdefault(repo_key, []).append(issue)
        else:
            statuses.append(
                {
                    "repository": repo_key,
                    "checkout": "",
                    "pin": issue["pin"],
                    "head": "",
                    "state": issue["state"],
                    "detail": issue["detail"],
                    "ok": "false",
                }
            )

    for repo_short, checkout in engines.items():
        pin = pins.get(repo_short, "")
        repo_issues = format_issue_by_repo.get(repo_short, [])
        dup_issue = next((i for i in repo_issues if i["state"] == "duplicate_pin"), None)
        inv_issue = next((i for i in repo_issues if i["state"] == "invalid_pin"), None)

        if dup_issue:
            statuses.append(
                {
                    "repository": repo_short,
                    "checkout": str(checkout),
                    "pin": pin,
                    "head": _git_head(checkout) if (checkout / ".git").exists() else "",
                    "state": "duplicate_pin",
                    "detail": dup_issue["detail"],
                    "ok": "false",
                }
            )
            continue
        if inv_issue:
            statuses.append(
                {
                    "repository": repo_short,
                    "checkout": str(checkout),
                    "pin": pin,
                    "head": _git_head(checkout) if (checkout / ".git").exists() else "",
                    "state": "invalid_pin",
                    "detail": inv_issue["detail"],
                    "ok": "false",
                }
            )
            continue
        if not (checkout / ".git").exists():
            statuses.append(
                {
                    "repository": repo_short,
                    "checkout": str(checkout),
                    "pin": pin,
                    "head": "",
                    "state": "missing_checkout",
                    "detail": f"checkout missing at {checkout}",
                    "ok": "false",
                }
            )
            continue

        head = _git_head(checkout)
        note = ""
        if not pin:
            state = "missing_pin"
        else:
            main_state, note = _check_pin_on_main(
                checkout,
                pin,
                default_branch=default_branch,
                verify_remote=verify_remote,
            )
            if main_state != "on_main":
                state = main_state
            elif pin != head:
                state = "behind_head"
            else:
                state = "current"

        entry: dict[str, str] = {
            "repository": repo_short,
            "checkout": str(checkout),
            "pin": pin,
            "head": head,
            "state": state,
            "ok": "true" if state == "current" else "false",
        }
        if note:
            entry["detail"] = note
        statuses.append(entry)

    # Detect orphaned entries that are valid SHAs in engine-refs but no longer referenced by manifests.
    for repo_short, pin in sorted(pins.items()):
        if repo_short in engines:
            continue
        if any(i["repository"] == repo_short and i["state"] == "invalid_pin" for i in format_issues):
            continue
        statuses.append(
            {
                "repository": repo_short,
                "checkout": "",
                "pin": pin,
                "head": "",
                "state": "orphaned_pin",
                "detail": f"engine-refs pins {repo_short} but no manifest in this directory depends on it",
                "ok": "false",
            }
        )
    return engines, statuses


def _uncommented_shell_lines(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )


def _pubspec_lock_engines(lock_path: Path) -> set[str]:
    text = lock_path.read_text(encoding="utf-8", errors="replace")
    engine_map = known_engine_dir_to_repo()
    found: set[str] = set()
    for match in PATH_DEP_RE.finditer(text):
        raw_path = match.group(1).replace("\\", "/")
        for segment in raw_path.split("/"):
            repo_short = engine_map.get(segment)
            if repo_short:
                found.add(repo_short)
    return found


def _is_path_under(rel_file: str, rel_dir: str) -> bool:
    if rel_dir in ("", "."):
        return True
    prefix = rel_dir.rstrip("/") + "/"
    return rel_file == rel_dir or rel_file.startswith(prefix)


def check_lockfiles(
    repo_root: Path,
    changed_files: Iterable[str] | None = None,
) -> list[dict[str, str]]:
    """Audit Node/Astro/TS lockfiles, Flutter pubspec.lock parity, and run-provide-engines.sh wrappers."""
    repo_root = repo_root.resolve()
    changed_set = (
        {item.replace("\\", "/") for item in changed_files}
        if changed_files is not None
        else None
    )
    findings: list[dict[str, str]] = []

    for directory in _walk_project_dirs(repo_root):
        rel_dir = "." if directory == repo_root else directory.relative_to(repo_root).as_posix()
        dir_touched = changed_set is None or any(
            _is_path_under(f, rel_dir)
            and Path(f).name in {"package.json", *LOCKFILES, "pubspec.yaml", "pubspec.lock", "run-provide-engines.sh"}
            for f in changed_set
        )
        if not dir_touched:
            continue

        # 1. Node / Astro / TS lockfile and packageManager coherence
        pkg_file = directory / "package.json"
        if pkg_file.is_file():
            present_locks = [name for name in LOCKFILES if (directory / name).is_file()]
            if len(present_locks) > 1:
                findings.append(
                    {
                        "code": "multiple_lockfiles",
                        "path": rel_dir,
                        "detail": f"multiple lockfiles present: {', '.join(present_locks)}",
                    }
                )
            try:
                pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="replace"))
            except json.JSONDecodeError:
                pkg = None
            if isinstance(pkg, dict):
                pm = pkg.get("packageManager")
                if isinstance(pm, str) and "@" in pm and present_locks:
                    pm_name = pm.split("@", 1)[0].strip().lower()
                    expected = PACKAGE_MANAGER_LOCKFILES.get(pm_name)
                    if expected and any(lock not in expected for lock in present_locks):
                        findings.append(
                            {
                                "code": "package_manager_lockfile_mismatch",
                                "path": rel_dir,
                                "detail": f"packageManager={pm!r} conflicts with lockfile(s): {', '.join(present_locks)}",
                            }
                        )
                all_deps: dict[str, Any] = {}
                for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                    sec = pkg.get(section)
                    if isinstance(sec, dict):
                        all_deps.update(sec)
                if "@shipglows/astro-engine" in all_deps:
                    findings.append(
                        {
                            "code": "retired_engine_reference",
                            "path": f"{rel_dir}/package.json" if rel_dir != "." else "package.json",
                            "detail": "retired @shipglows/astro-engine dependency present; use scoped @shipglows/astro-* packages",
                        }
                    )
            pnpm_lock = directory / "pnpm-lock.yaml"
            if pnpm_lock.is_file():
                lock_text = pnpm_lock.read_text(encoding="utf-8", errors="replace")
                if RETIRED_ASTRO_ENGINE_RE.search(lock_text):
                    findings.append(
                        {
                            "code": "retired_engine_reference",
                            "path": f"{rel_dir}/pnpm-lock.yaml" if rel_dir != "." else "pnpm-lock.yaml",
                            "detail": "retired @shipglows/astro-engine found in pnpm-lock.yaml",
                        }
                    )

        # 2. Flutter / Dart pubspec.lock vs engine-refs parity
        pub_lock = directory / "pubspec.lock"
        if (directory / "pubspec.yaml").is_file() and pub_lock.is_file():
            lock_engines = _pubspec_lock_engines(pub_lock)
            if lock_engines:
                pins = read_engine_refs(directory)
                missing = sorted(engine for engine in lock_engines if engine not in pins)
                if missing:
                    findings.append(
                        {
                            "code": "pubspec_lock_unpinned_engine",
                            "path": f"{rel_dir}/pubspec.lock" if rel_dir != "." else "pubspec.lock",
                            "detail": f"pubspec.lock references unpinned sibling engine(s): {', '.join(missing)}",
                        }
                    )

        # 3. run-provide-engines.sh wrapper hygiene
        wrapper = directory / "run-provide-engines.sh"
        if wrapper.is_file():
            rel_wrapper = wrapper.relative_to(repo_root).as_posix()
            if changed_set is None or rel_wrapper in changed_set:
                text = wrapper.read_text(encoding="utf-8", errors="replace")
                code = _uncommented_shell_lines(text)
                if HARDCODED_RESOLVE_RE.search(code) or HARDCODED_SHA_LITERAL_RE.search(code):
                    findings.append(
                        {
                            "code": "hardcoded_engine_sha_wrapper",
                            "path": rel_wrapper,
                            "detail": "run-provide-engines.sh hardcodes commit SHA(s) instead of reading engine-refs",
                        }
                    )
                if CURL_PIPE_BASH_RE.search(code):
                    findings.append(
                        {
                            "code": "unhardened_curl_pipe_bash",
                            "path": rel_wrapper,
                            "detail": "run-provide-engines.sh pipes curl directly into bash instead of downloading to a temp file over TLS 1.2+",
                        }
                    )

    return findings


def inspect_repo_pins(
    repo_root: Path,
    *,
    engines_root: Path | None = None,
    default_branch: str = "main",
    verify_remote: bool = True,
) -> dict[str, Any]:
    """Run full read-only pin + lockfile inspection on one repository."""
    repo_root = repo_root.resolve()
    ref_dirs = discover_all_engine_ref_dirs(repo_root, engines_root=engines_root)
    consumers: list[dict[str, Any]] = []
    problems: list[dict[str, Any]] = []

    for cdir in ref_dirs:
        rel = cdir.relative_to(repo_root).as_posix()
        label = "." if rel == "." else rel
        _, statuses = inspect_consumer_engines(
            cdir,
            engines_root=engines_root,
            self_repo_root=repo_root,
            default_branch=default_branch,
            verify_remote=verify_remote,
        )
        consumers.append({"path": label, "engines": statuses})
        for st in statuses:
            if st["ok"] != "true":
                problems.append({"path": label, **st})

    lockfile_findings = check_lockfiles(repo_root)
    ok = not problems and not lockfile_findings
    return {
        "repo": repo_root.name,
        "repo_path": str(repo_root),
        "default_branch": default_branch,
        "verify_remote": verify_remote,
        "ok": ok,
        "consumers": consumers,
        "pin_problems": problems,
        "lockfile_findings": lockfile_findings,
    }


def inspect_workspace_pins(
    workspace: Path,
    *,
    engines_root: Path | None = None,
    default_branch: str = "main",
    verify_remote: bool = True,
) -> dict[str, Any]:
    workspace = workspace.resolve()
    effective_engines_root = engines_root.resolve() if engines_root else workspace
    repos: list[dict[str, Any]] = []
    for child in sorted(workspace.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if not (child / ".git").exists():
            continue
        report = inspect_repo_pins(
            child,
            engines_root=effective_engines_root,
            default_branch=default_branch,
            verify_remote=verify_remote,
        )
        if report["consumers"] or report["lockfile_findings"]:
            repos.append(report)
    all_ok = all(item["ok"] for item in repos)
    return {
        "workspace": str(workspace),
        "default_branch": default_branch,
        "verify_remote": verify_remote,
        "ok": all_ok,
        "repo_count": len(repos),
        "failing_repo_count": sum(1 for item in repos if not item["ok"]),
        "repos": repos,
    }


def cmd_engine_refs(
    action: str, repo_root: Path, engines_root: Path | None = None
) -> tuple[int, list[str]]:
    repo_root = repo_root.resolve()
    consumers = discover_consumer_dirs(repo_root, engines_root=engines_root)
    messages: list[str] = []
    if not consumers:
        messages.append("No shared engine dependencies found.")
        return 0, messages

    problems = 0
    for cdir in consumers:
        rel = cdir.relative_to(repo_root).as_posix()
        label = "." if rel == "." else rel
        engines = find_consumer_engines(cdir, engines_root=engines_root, self_repo_root=repo_root)
        if action == "update":
            lines: list[str] = []
            for repo_short, checkout in sorted(engines.items()):
                head = _git_head(checkout) if (checkout / ".git").exists() else ""
                if not head:
                    messages.append(f"[{label}] {repo_short}: missing git checkout at {checkout}")
                    problems += 1
                    continue
                lines.append(f"{repo_short} {head}")
                main_state, _ = _check_pin_on_main(checkout, head, verify_remote=False)
                if main_state == "on_main":
                    note = "on origin/main"
                elif main_state == "not_on_main":
                    note = "NOT ON origin/main"
                else:
                    note = "NOT PUSHED YET"
                messages.append(f"[{label}] pinned {repo_short} -> {head[:8]} ({note})")
            if lines:
                (cdir / "engine-refs").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            continue

        _, statuses = inspect_consumer_engines(cdir, engines_root=engines_root, self_repo_root=repo_root)
        for st in statuses:
            repo_short = st["repository"]
            state = st["state"]
            pin8 = st["pin"][:8] if st["pin"] else "-"
            head8 = st["head"][:8] if st["head"] else "-"
            if state == "current":
                messages.append(f"[{label}] {repo_short}: {pin8} current")
            else:
                problems += 1
                if state == "missing_pin":
                    messages.append(f"[{label}] {repo_short}: missing pin in engine-refs (HEAD {head8})")
                elif state == "unpushed":
                    messages.append(f"[{label}] {repo_short}: pinned commit {pin8} is not pushed to remote")
                elif state == "not_on_main":
                    messages.append(f"[{label}] {repo_short}: pinned commit {pin8} is not on origin/main")
                elif state == "behind_head":
                    messages.append(f"[{label}] {repo_short}: {pin8} behind local HEAD {head8}")
                elif state in {"invalid_pin", "duplicate_pin", "orphaned_pin"}:
                    messages.append(f"[{label}] {repo_short}: {state} ({st.get('detail', pin8)})")
                else:
                    messages.append(f"[{label}] {repo_short}: checkout missing at {st['checkout']}")
    return (1 if problems > 0 else 0), messages


def _format_repo_text(report: dict[str, Any]) -> str:
    lines: list[str] = []
    status = "OK" if report["ok"] else "FAILED"
    lines.append(f"check-pins: {status} ({report['repo']})")
    for problem in report["pin_problems"]:
        detail = f" — {problem['detail']}" if problem.get("detail") else ""
        lines.append(
            f"- [pin:{problem['state']}] {problem['path']} ({problem['repository']}){detail}"
        )
    for finding in report["lockfile_findings"]:
        lines.append(f"- [lockfile:{finding['code']}] {finding['path']} — {finding['detail']}")
    if report["ok"] and not report["consumers"]:
        lines.append("- no shared engine dependencies found")
    return "\n".join(lines)


def _format_workspace_text(report: dict[str, Any]) -> str:
    status = "OK" if report["ok"] else "FAILED"
    lines = [
        f"check-pins workspace: {status} ({report['failing_repo_count']}/{report['repo_count']} repo(s) failing)"
    ]
    for repo in report["repos"]:
        if not repo["ok"]:
            lines.append(_format_repo_text(repo))
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShipGlows unified engine-refs and lockfile checker")
    sub = parser.add_subparsers(dest="command", required=True)

    chk = sub.add_parser("check", help="Verify engine pins, main ancestry, lockfiles, and wrapper hygiene")
    target = chk.add_mutually_exclusive_group(required=True)
    target.add_argument("--repo", type=Path, help="Single repository root")
    target.add_argument("--workspace", type=Path, help="Workspace directory holding sibling git repos")
    chk.add_argument("--engines-root", type=Path, default=None, help="Override directory containing engine checkouts")
    chk.add_argument("--default-branch", default="main", help="Expected engine branch (default: main)")
    chk.add_argument("--offline", action="store_true", help="Skip live git ls-remote checks and use local origin/* refs")
    chk.add_argument("--format", choices=("text", "json"), default="text")

    upd = sub.add_parser("update", help="Update engine-refs files in one repository from local engine HEADs")
    upd.add_argument("--repo", type=Path, required=True, help="Target repository root")
    upd.add_argument("--engines-root", type=Path, default=None, help="Override directory containing engine checkouts")
    return parser


def _legacy_main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engines_root = args.engines_root.resolve() if args.engines_root else None

    if args.command == "update":
        if not args.repo.is_dir():
            print(f"check-pins error: repository directory not found: {args.repo}", file=sys.stderr)
            return 2
        rc, lines = cmd_engine_refs("update", args.repo, engines_root=engines_root)
        stream = sys.stderr if rc != 0 else sys.stdout
        for line in lines:
            print(line, file=stream)
        return rc

    if args.repo is not None:
        if not args.repo.is_dir():
            print(f"check-pins error: repository directory not found: {args.repo}", file=sys.stderr)
            return 2
        report = inspect_repo_pins(
            args.repo,
            engines_root=engines_root,
            default_branch=args.default_branch,
            verify_remote=not args.offline,
        )
        if args.format == "json":
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            stream = sys.stdout if report["ok"] else sys.stderr
            print(_format_repo_text(report), file=stream)
        return 0 if report["ok"] else 1

    if not args.workspace.is_dir():
        print(f"check-pins error: workspace directory not found: {args.workspace}", file=sys.stderr)
        return 2
    report = inspect_workspace_pins(
        args.workspace,
        engines_root=engines_root,
        default_branch=args.default_branch,
        verify_remote=not args.offline,
    )
    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        stream = sys.stdout if report["ok"] else sys.stderr
        print(_format_workspace_text(report), file=stream)
    return 0 if report["ok"] else 1


def _error_classifier(exit_code: int, message: str, _data: Any, _native_code: str | None) -> dict[str, Any]:
    if exit_code == 2:
        return {"code": "INVALID_PARAM", "message": message}
    return {"code": "CONTRACT_ERROR", "message": "One or more engine-pin or lockfile checks failed."}


def main(argv: Sequence[str] | None = None) -> int:
    from cli.contract.cli_bridge import run_wrapped_main

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    wrapped = run_wrapped_main(
        "supply_chain.check_pins",
        _legacy_main,
        raw_argv,
        error_classifier=_error_classifier,
    )
    if wrapped is not None:
        return wrapped
    return _legacy_main(raw_argv)


if __name__ == "__main__":
    raise SystemExit(main())
