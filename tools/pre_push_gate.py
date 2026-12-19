#!/usr/bin/env python3
"""ShipGlows pre-push gate and shared engine-refs alignment tool.

Prevents broken GitHub CI and Vercel deployments before `git push` by enforcing:
1. Shared sibling engine pins (`engine-refs`) are present, current, and pushed.
2. Fast proportional static, schema, and format checks pass on touched surfaces.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Iterable, Sequence

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[1])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from tools import pre_commit_security_gate as pre_commit_sec
from tools import security_pattern_probe as sec_probe
from tools.shipglows_astro_site_meta import (
    detect_astro_site_url,
    is_public_html_vercel_source,
    strip_js_comments,
)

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
}

ZERO_SHA = "0" * 40
BYPASS_ENV = "SHIPGLOWS_PREPUSH_BYPASS_REASON"
PATH_DEP_RE = re.compile(r"""^\s+path:\s*["']?([^"'\s#]+)""", re.MULTILINE)
LINK_DEP_RE = re.compile(r"^(?:link|file):(.+)$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

CommandRunner = Callable[[Sequence[str], Path], tuple[int, str, str]]


def _default_runner(cmd: Sequence[str], cwd: Path) -> tuple[int, str, str]:
    executable = _resolve_executable(cmd[0])
    resolved_cmd = [executable, *cmd[1:]]
    proc = subprocess.run(
        resolved_cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout, proc.stderr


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


def _run_git(repo: Path, args: Sequence[str]) -> tuple[int, str, str]:
    return _default_runner(["git", "-C", str(repo), *args], repo)


def _git_head(checkout: Path) -> str:
    rc, out, _ = _run_git(checkout, ["rev-parse", "HEAD"])
    return out.strip() if rc == 0 else ""


def _git_is_pushed(checkout: Path, commit: str) -> bool:
    if not SHA_RE.match(commit):
        return False
    rc, out, _ = _run_git(checkout, ["branch", "-r", "--contains", commit])
    return rc == 0 and bool(out.strip())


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
    self_resolved = self_repo_root.resolve() if self_repo_root is not None else None
    for idx, part in enumerate(parts):
        repo_short = ENGINE_DIR_TO_REPO.get(part)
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
            m = LINK_DEP_RE.match(spec.strip())
            if not m:
                continue
            raw_target = Path(os.path.normpath(str(consumer_dir.resolve() / m.group(1))))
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


def read_engine_refs(consumer_dir: Path) -> dict[str, str]:
    refs_file = consumer_dir / "engine-refs"
    pins: dict[str, str] = {}
    if not refs_file.is_file():
        return pins
    for line in refs_file.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.strip().split()
        if len(parts) == 2:
            pins[parts[0]] = parts[1]
    return pins


def inspect_consumer_engines(
    consumer_dir: Path, engines_root: Path | None = None, self_repo_root: Path | None = None
) -> tuple[dict[str, Path], list[dict[str, str]]]:
    engines = find_consumer_engines(consumer_dir, engines_root=engines_root, self_repo_root=self_repo_root)
    pins = read_engine_refs(consumer_dir)
    statuses: list[dict[str, str]] = []
    for repo_short, checkout in engines.items():
        pin = pins.get(repo_short, "")
        if not (checkout / ".git").exists():
            statuses.append(
                {
                    "repository": repo_short,
                    "checkout": str(checkout),
                    "pin": pin,
                    "head": "",
                    "state": "missing_checkout",
                    "ok": "false",
                }
            )
            continue
        head = _git_head(checkout)
        if not pin:
            state = "missing_pin"
        elif not _git_is_pushed(checkout, pin):
            state = "unpushed"
        elif pin != head:
            state = "behind_head"
        else:
            state = "current"
        statuses.append(
            {
                "repository": repo_short,
                "checkout": str(checkout),
                "pin": pin,
                "head": head,
                "state": state,
                "ok": "true" if state == "current" else "false",
            }
        )
    return engines, statuses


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
                pushed_note = "pushed" if _git_is_pushed(checkout, head) else "NOT PUSHED YET"
                messages.append(f"[{label}] pinned {repo_short} -> {head[:8]} ({pushed_note})")
            if lines:
                (cdir / "engine-refs").write_text("\n".join(lines) + "\n", encoding="utf-8")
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
                elif state == "behind_head":
                    messages.append(f"[{label}] {repo_short}: {pin8} behind local HEAD {head8}")
                else:
                    messages.append(f"[{label}] {repo_short}: checkout missing at {st['checkout']}")
    return (1 if problems > 0 else 0), messages


def parse_ref_lines(lines: Iterable[str]) -> list[tuple[str, str, str, str]]:
    parsed: list[tuple[str, str, str, str]] = []
    for raw in lines:
        parts = raw.strip().split()
        if len(parts) == 4:
            parsed.append((parts[0], parts[1], parts[2], parts[3]))
    return parsed


def _default_base_ref(repo_root: Path) -> str:
    for candidate in ("origin/main", "origin/master", "main", "master"):
        rc, _, _ = _run_git(repo_root, ["rev-parse", "--verify", "--quiet", candidate])
        if rc == 0:
            return candidate
    return ""


def _changed_files_from_refs(
    repo_root: Path, ref_lines: list[tuple[str, str, str, str]]
) -> tuple[bool, list[str]]:
    """Return (has_non_delete_push, sorted_posix_paths)."""
    active = [item for item in ref_lines if item[1] != ZERO_SHA]
    if ref_lines and not active:
        return False, []

    files: set[str] = set()
    if active:
        for _, local_sha, _, remote_sha in active:
            if remote_sha != ZERO_SHA:
                rc, out, _ = _run_git(
                    repo_root,
                    ["diff", "--name-only", "--diff-filter=ACDMRTUXB", f"{remote_sha}..{local_sha}"],
                )
                if rc == 0:
                    files.update(line.strip() for line in out.splitlines() if line.strip())
                    continue
            base = _default_base_ref(repo_root)
            if base and base != local_sha:
                rc, out, _ = _run_git(
                    repo_root,
                    ["diff", "--name-only", "--diff-filter=ACDMRTUXB", f"{base}...{local_sha}"],
                )
                if rc == 0 and out.strip():
                    files.update(line.strip() for line in out.splitlines() if line.strip())
                    continue
            rc, out, _ = _run_git(repo_root, ["show", "--pretty=", "--name-only", local_sha])
            if rc == 0:
                files.update(line.strip() for line in out.splitlines() if line.strip())
    else:
        rc, out, _ = _run_git(
            repo_root, ["diff", "--name-only", "--diff-filter=ACDMRTUXB", "@{u}..HEAD"]
        )
        if rc == 0:
            files.update(line.strip() for line in out.splitlines() if line.strip())
        else:
            rc, out, _ = _run_git(repo_root, ["show", "--pretty=", "--name-only", "HEAD"])
            if rc == 0:
                files.update(line.strip() for line in out.splitlines() if line.strip())

    normalized = sorted(path.replace("\\", "/") for path in files if path)
    return True, normalized


def _is_path_under(rel_file: str, rel_dir: str) -> bool:
    if rel_dir in ("", "."):
        return True
    prefix = rel_dir.rstrip("/") + "/"
    return rel_file == rel_dir or rel_file.startswith(prefix)


def _is_astro_code_file(rel_file: str) -> bool:
    name = rel_file.rsplit("/", 1)[-1]
    if name in {"package.json", "tsconfig.json", "astro.config.mjs", "astro.config.ts"}:
        return True
    return rel_file.endswith((".astro", ".ts", ".tsx", ".mts", ".js", ".mjs", ".vue"))


def _uses_typescript_7(pkg: dict) -> bool:
    for section in ("dependencies", "devDependencies"):
        deps = pkg.get(section)
        if isinstance(deps, dict):
            spec = str(deps.get("typescript", "")).strip()
            if re.match(r"^(?:\^|~)?7(?:\.|$)", spec):
                return True
    return False


def _package_manager_name(package_json_path: Path) -> str:
    if not package_json_path.is_file():
        return ""
    try:
        pkg = json.loads(package_json_path.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        return ""
    pm = pkg.get("packageManager")
    return pm.strip().lower() if isinstance(pm, str) else ""


def _uses_pnpm(directory: Path, repo_root: Path) -> bool:
    cur = directory.resolve()
    root = repo_root.resolve()
    while True:
        pm = _package_manager_name(cur / "package.json")
        if pm.startswith("pnpm@"):
            return True
        if pm.startswith(("npm@", "yarn@", "bun@")):
            return False
        if (cur / "package-lock.json").is_file() or (cur / "npm-shrinkwrap.json").is_file():
            return False
        if (cur / "pnpm-lock.yaml").is_file() or (cur / "pnpm-workspace.yaml").is_file():
            return True
        if cur == root or cur.parent == cur:
            return False
        cur = cur.parent


def _check_astro_perf_seo_hygiene(
    directory: Path,
    rel_dir: str,
    site_changed: list[str],
    repo_root: Path,
) -> list[str]:
    """Proportional perf/SEO checks restricted to files touched in this push."""
    errors: list[str] = []
    prefix = f"{rel_dir}/" if rel_dir and rel_dir != "." else ""

    for changed in site_changed:
        full_path = repo_root / changed
        if not full_path.is_file():
            continue
        suffix = full_path.suffix.lower()
        name = full_path.name
        text = full_path.read_text(encoding="utf-8", errors="replace")

        if suffix in {".astro", ".html", ".css"} and "fonts.googleapis.com" in text:
            errors.append(
                f"{changed}: external fonts.googleapis.com reference blocks LCP; self-host fonts via @shipglows/astro-ui/fonts."
            )

        if suffix in {".astro", ".ts", ".tsx", ".mjs", ".js"} and re.search(
            r"""['"]@shipglows/astro-engine(?:['"/])""", text
        ):
            errors.append(
                f"{changed}: imports retired @shipglows/astro-engine; switch to the matching @shipglows/astro-<package>."
            )

        if name.startswith("astro.config."):
            uses_preset = "defineShipGlowsSite" in text
            if not uses_preset and "trailingSlash" not in text:
                print(
                    f"[pre-push-gate] warning: {changed} lacks explicit trailingSlash policy (or defineShipGlowsSite()).",
                    file=sys.stderr,
                )
            if (
                not uses_preset
                and ("@sentry/astro" in text or re.search(r"\bsentry\s*\(", text))
                and "bundleSizeOptimizations" not in text
                and "leanSentryOptions" not in text
            ):
                print(
                    f"[pre-push-gate] warning: {changed} configures Sentry without leanSentryOptions()/bundleSizeOptimizations.",
                    file=sys.stderr,
                )
            if not uses_preset and "prefetch" not in text and "shipglowsPerfDefaults" not in text:
                print(
                    f"[pre-push-gate] warning: {changed} lacks opt-in prefetch (shipglowsPerfDefaults() / defineShipGlowsSite()).",
                    file=sys.stderr,
                )

        if name.startswith("sentry.client.config.") and re.search(
            r"""import\s+\*\s+as\s+Sentry\s+from\s+['"]@sentry/astro['"]""", text
        ):
            print(
                f"[pre-push-gate] warning: {changed} uses wildcard @sentry/astro import; use named init(leanSentryClientConfig()).",
                file=sys.stderr,
            )

        if name == "vercel.json" and "Cache-Control" not in text:
            print(
                f"[pre-push-gate] warning: {changed} lacks Cache-Control headers; sync via @shipglows/astro-perf/vercel/sync.",
                file=sys.stderr,
            )

        is_test_file = bool(
            re.search(r"(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$", changed, re.I)
        )
        if not is_test_file:
            if suffix in {".astro", ".html", ".ts", ".tsx", ".mjs", ".js"}:
                if re.search(r"cdn\.onthe\.io|onthe\.io/io\.js|tt\.onthe\.io", text, re.I):
                    errors.append(
                        f"{changed}: non-exempt third-party tracker onthe.io detected; migrate to @shipglows/astro-analytics."
                    )
                if re.search(r"/a/s\.js\b", text, re.I):
                    errors.append(
                        f"{changed}: legacy /a/s.js script detected; migrate to @shipglows/astro-analytics (<Analytics />)."
                    )
            if name == "vercel.json" and "onthe.io" in text.lower():
                print(
                    f"[pre-push-gate] warning: {changed} still references onthe.io in Vercel headers/CSP.",
                    file=sys.stderr,
                )
            newsletter_scope = _newsletter_csp_scope(directory) if name == "vercel.json" else None
            if newsletter_scope:
                for issue in _check_vercel_newsletter_csp(text, directory, require_signup=newsletter_scope == "signup"):
                    errors.append(
                        f"{changed}: CSP blocks newsletter/Turnstile ({issue}); allow https://www.commandglows.com and https://challenges.cloudflare.com."
                    )
            if name == "vercel.json" and _site_uses_analytics(directory):
                for issue in _check_vercel_analytics_csp(text):
                    errors.append(
                        f"{changed}: CSP blocks CNIL analytics ({issue}); allow https://api.contentglows.com in connect-src."
                    )
            if suffix in {".astro", ".html"} and re.search(
                r"list-manage\.com|sibforms\.com|convertkit\.com/forms|buttondown\.email|substack\.com/embed",
                text,
                re.I,
            ):
                print(
                    f"[pre-push-gate] warning: {changed} embeds a third-party newsletter provider; migrate to @shipglows/astro-email.",
                    file=sys.stderr,
                )

    return errors


def _newsletter_csp_scope(directory: Path) -> str | None:
    has_package = False
    has_archive = False
    pkg_file = directory / "package.json"
    if pkg_file.is_file():
        try:
            pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            pkg = {}
        deps = {
            **(pkg.get("dependencies") if isinstance(pkg.get("dependencies"), dict) else {}),
            **(pkg.get("devDependencies") if isinstance(pkg.get("devDependencies"), dict) else {}),
        }
        has_package = "@shipglows/astro-email" in deps
    src_dir = directory / "src"
    if not src_dir.is_dir():
        return "signup" if has_package else None
    for dirpath, dirnames, filenames in os.walk(src_dir):
        dirnames[:] = [d for d in dirnames if d not in {"node_modules", "content", "a-ranger"}]
        for fn in filenames:
            if Path(fn).suffix.lower() not in {".astro", ".ts", ".js", ".mjs", ".html", ".jsx", ".tsx", ".vue", ".svelte"}:
                continue
            rel = (Path(dirpath) / fn).relative_to(directory).as_posix()
            if re.search(r"(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$", rel, re.I):
                continue
            try:
                raw = (Path(dirpath) / fn).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            source = strip_js_comments(raw)
            if re.search(
                r"NewsletterSignup|NewsletterSection|data-shipglows-subscribe"
                r"|/api/v1/email/public/subscriptions|@shipglows/astro-email/subscribe",
                source,
            ):
                return "signup"
            has_archive |= bool(re.search(r"NewsletterArchive|data-shipglows-archive", source))
    if has_archive:
        return "archive"
    # Preserve the signup checks when the dependency is present but its usage could not be resolved.
    return "signup" if has_package else None


def _csp_token_matches(token: str, host_pattern: str, allow_self: bool = False) -> bool:
    tok = token.strip().lower()
    if not tok or tok == "'none'":
        return False
    if tok in {"*", "https:"}:
        return True
    if allow_self and tok == "'self'":
        return True
    return bool(re.match(host_pattern, tok))


def _site_uses_analytics(directory: Path) -> bool:
    pkg_file = directory / "package.json"
    if pkg_file.is_file():
        try:
            pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            pkg = {}
        deps = {
            **(pkg.get("dependencies") if isinstance(pkg.get("dependencies"), dict) else {}),
            **(pkg.get("devDependencies") if isinstance(pkg.get("devDependencies"), dict) else {}),
        }
        if "@shipglows/astro-analytics" in deps:
            return True
    src_dir = directory / "src"
    if not src_dir.is_dir():
        return False
    for dirpath, dirnames, filenames in os.walk(src_dir):
        dirnames[:] = [d for d in dirnames if d not in {"node_modules", "content", "a-ranger"}]
        for fn in filenames:
            if Path(fn).suffix.lower() not in {".astro", ".ts", ".js", ".mjs", ".html"}:
                continue
            rel = (Path(dirpath) / fn).relative_to(directory).as_posix()
            if re.search(r"(?:^|/)(?:tests|__tests__)/|\.(?:test|spec)\.[a-z0-9]+$", rel, re.I):
                continue
            try:
                raw = (Path(dirpath) / fn).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if "@shipglows/astro-analytics" in raw or "data-sg-analytics" in raw:
                return True
    return False


def _is_central_email_host(directory: Path) -> bool:
    site_name = directory.parent.name if directory.name.lower() == "site" else directory.name
    return detect_astro_site_url(directory, site_name=site_name) == "https://www.commandglows.com"


def _check_vercel_analytics_csp(vercel_text: str) -> list[str]:
    try:
        data = json.loads(vercel_text)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, dict):
        return []
    issues: list[str] = []
    pattern = r"^(?:https://)?(?:api|\*)\.contentglows\.com(?::\d+)?(?:/|$)"
    for rule in data.get("headers") or []:
        if not isinstance(rule, dict):
            continue
        if not is_public_html_vercel_source(rule.get("source")):
            continue
        for hdr in rule.get("headers") or []:
            if not isinstance(hdr, dict):
                continue
            if str(hdr.get("key") or "").lower() != "content-security-policy":
                continue
            val = hdr.get("value")
            if not isinstance(val, str):
                continue
            directives: dict[str, list[str]] = {}
            for raw_part in val.split(";"):
                tokens = [t for t in raw_part.strip().split() if t]
                if tokens:
                    directives[tokens[0].lower()] = tokens[1:]
            eff_key = next((k for k in ("connect-src", "default-src") if k in directives), None)
            if eff_key is None:
                continue
            if not any(_csp_token_matches(tok, pattern) for tok in directives[eff_key]):
                msg = f"{eff_key} blocks https://api.contentglows.com"
                if msg not in issues:
                    issues.append(msg)
    return issues


def _check_vercel_newsletter_csp(
    vercel_text: str, directory: Path | None = None, *, require_signup: bool = True
) -> list[str]:
    try:
        data = json.loads(vercel_text)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, dict):
        return []
    is_central = bool(directory is not None and _is_central_email_host(directory))
    issues: list[str] = []
    checks = (
        ("connect-src", ("connect-src", "default-src"), r"^(?:https://)?(?:www|\*)\.commandglows\.com(?::\d+)?(?:/|$)", "https://www.commandglows.com", is_central),
        ("form-action", ("form-action",), r"^(?:https://)?(?:www|\*)\.commandglows\.com(?::\d+)?(?:/|$)", "https://www.commandglows.com", is_central),
        ("script-src", ("script-src-elem", "script-src", "default-src"), r"^(?:https://)?(?:challenges\.|\*\.)cloudflare\.com(?::\d+)?(?:/|$)", "https://challenges.cloudflare.com", False),
        ("frame-src", ("frame-src", "child-src", "default-src"), r"^(?:https://)?(?:challenges\.|\*\.)cloudflare\.com(?::\d+)?(?:/|$)", "https://challenges.cloudflare.com", False),
    )
    for rule in data.get("headers") or []:
        if not isinstance(rule, dict):
            continue
        if not is_public_html_vercel_source(rule.get("source")):
            continue
        for hdr in rule.get("headers") or []:
            if not isinstance(hdr, dict):
                continue
            if str(hdr.get("key") or "").lower() != "content-security-policy":
                continue
            val = hdr.get("value")
            if not isinstance(val, str):
                continue
            directives: dict[str, list[str]] = {}
            for raw_part in val.split(";"):
                tokens = [t for t in raw_part.strip().split() if t]
                if tokens:
                    directives[tokens[0].lower()] = tokens[1:]
            for name, chain, pattern, origin, allow_self in checks:
                if not require_signup and name != "connect-src":
                    continue
                eff_key = next((k for k in chain if k in directives), None)
                if eff_key is None:
                    continue
                if not any(_csp_token_matches(tok, pattern, allow_self=allow_self) for tok in directives[eff_key]):
                    msg = f"{name} blocks {origin}"
                    if msg not in issues:
                        issues.append(msg)
    return issues


def _check_astro_sites(
    repo_root: Path, changed_files: list[str], runner: CommandRunner
) -> list[str]:
    errors: list[str] = []
    for directory in _walk_project_dirs(repo_root):
        pkg_file = directory / "package.json"
        if not pkg_file.is_file():
            continue
        try:
            pkg = json.loads(pkg_file.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        all_deps = {
            **(pkg.get("dependencies") if isinstance(pkg.get("dependencies"), dict) else {}),
            **(pkg.get("devDependencies") if isinstance(pkg.get("devDependencies"), dict) else {}),
        }
        if "astro" not in all_deps:
            continue
        rel_dir = directory.relative_to(repo_root).as_posix()
        site_changed = [f for f in changed_files if _is_path_under(f, rel_dir)]
        if rel_dir == "site" and "vercel.json" in changed_files and not (directory / "vercel.json").is_file():
            site_changed.append("vercel.json")
        if not site_changed:
            continue
        errors.extend(_check_astro_perf_seo_hygiene(directory, rel_dir, site_changed, repo_root))
        scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
        use_pnpm = _uses_pnpm(directory, repo_root)
        sync_cmd = ["pnpm", "exec", "astro", "sync"] if use_pnpm else ["npx", "astro", "sync"]
        rc, out, err = runner(sync_cmd, directory)
        if rc != 0:
            detail = (err or out).strip().splitlines()[-10:]
            errors.append(
                f"Astro schema sync failed in {rel_dir} (`{' '.join(sync_cmd)}`): " + " | ".join(detail)
            )
            continue
        if "check" in scripts and any(_is_astro_code_file(f) for f in site_changed) and not _uses_typescript_7(pkg):
            check_cmd = ["pnpm", "run", "check"] if use_pnpm else ["npm", "run", "check"]
            rc, out, err = runner(check_cmd, directory)
            if rc != 0:
                combined = out + "\n" + err
                if "does not currently support TypeScript 7" in combined:
                    print(
                        f"[pre-push-gate] warning: skipping `astro check` in {rel_dir} (TypeScript 7 unsupported; astro sync passed).",
                        file=sys.stderr,
                    )
                else:
                    detail = combined.strip().splitlines()[-10:]
                    errors.append(
                        f"Astro check failed in {rel_dir} (`{' '.join(check_cmd)}`): " + " | ".join(detail)
                    )
    return errors


def _repo_requires_dart_format(repo_root: Path) -> bool:
    wf_dir = repo_root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return False
    for yml in wf_dir.glob("*.y*ml"):
        text = yml.read_text(encoding="utf-8", errors="replace")
        if "dart format" in text and "--set-exit-if-changed" in text:
            return True
    return False


def _repo_enforces_fatal_analyze_infos(repo_root: Path) -> bool:
    wf_dir = repo_root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return False
    for yml in wf_dir.glob("*.y*ml"):
        text = yml.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if re.search(r"\bflutter\s+analyze\b", line) and "--no-fatal-infos" not in line:
                return True
            if re.search(r"\bdart\s+analyze\b", line) and "--fatal-infos" in line:
                return True
    return False


def _has_package_config(pkg_dir: Path, repo_root: Path) -> bool:
    cur = pkg_dir.resolve()
    root = repo_root.resolve()
    while True:
        if (cur / ".dart_tool" / "package_config.json").is_file():
            return True
        if cur == root or cur.parent == cur:
            return False
        cur = cur.parent


MAX_CLI_CMD_CHARS = 6000


def _estimate_cmd_chars(cmd: Sequence[str]) -> int:
    return sum(len(arg) + 3 for arg in cmd)


def _chunk_args_for_cmd(
    base_cmd: Sequence[str], targets: Sequence[str], max_chars: int = MAX_CLI_CMD_CHARS
) -> list[list[str]]:
    chunks: list[list[str]] = []
    current: list[str] = []
    base_len = _estimate_cmd_chars(base_cmd)
    current_len = base_len
    for target in targets:
        item_len = len(target) + 3
        if current and current_len + item_len > max_chars:
            chunks.append(current)
            current = [target]
            current_len = base_len + item_len
        else:
            current.append(target)
            current_len += item_len
    if current:
        chunks.append(current)
    return chunks


def _check_flutter_dart_packages(
    repo_root: Path, changed_files: list[str], runner: CommandRunner
) -> list[str]:
    errors: list[str] = []
    pkg_dirs = [d for d in _walk_project_dirs(repo_root) if (d / "pubspec.yaml").is_file()]
    if not pkg_dirs:
        return errors

    pkg_rels = sorted(
        [(d, "" if d == repo_root else d.relative_to(repo_root).as_posix()) for d in pkg_dirs],
        key=lambda item: len(item[1]),
        reverse=True,
    )
    touched_by_pkg: dict[Path, list[str]] = {}
    for rel_file in changed_files:
        if not (
            rel_file.endswith(".dart")
            or rel_file.endswith("pubspec.yaml")
            or rel_file.endswith("analysis_options.yaml")
        ):
            continue
        for pkg_dir, pkg_rel in pkg_rels:
            if _is_path_under(rel_file, pkg_rel):
                touched_by_pkg.setdefault(pkg_dir, []).append(rel_file)
                break

    check_format = _repo_requires_dart_format(repo_root)
    fatal_infos = _repo_enforces_fatal_analyze_infos(repo_root)
    for pkg_dir, pkg_files in sorted(touched_by_pkg.items()):
        pub_text = (pkg_dir / "pubspec.yaml").read_text(encoding="utf-8", errors="replace")
        tool = "flutter" if re.search(r"^\s*flutter:\s*$", pub_text, re.MULTILINE) else "dart"
        rel_pkg = "." if pkg_dir == repo_root else pkg_dir.relative_to(repo_root).as_posix()
        manifest_touched = any(
            f.endswith("pubspec.yaml") or f.endswith("analysis_options.yaml") for f in pkg_files
        )
        existing_dart_rels: list[str] = []
        for f in pkg_files:
            if not f.endswith(".dart"):
                continue
            abs_f = repo_root / f
            if abs_f.is_file():
                existing_dart_rels.append(abs_f.relative_to(pkg_dir).as_posix())
        analyze_cmd = [tool, "analyze"]
        if tool == "flutter":
            if not manifest_touched and _has_package_config(pkg_dir, repo_root):
                analyze_cmd.append("--no-pub")
            if not fatal_infos:
                analyze_cmd.append("--no-fatal-infos")
        elif fatal_infos:
            analyze_cmd.append("--fatal-infos")
        if not manifest_touched and existing_dart_rels:
            candidate_cmd = [*analyze_cmd, *existing_dart_rels]
            if _estimate_cmd_chars(candidate_cmd) <= MAX_CLI_CMD_CHARS:
                analyze_cmd = candidate_cmd
        rc, out, err = runner(analyze_cmd, pkg_dir)
        if rc != 0:
            detail = (out + "\n" + err).strip().splitlines()[-12:]
            errors.append(
                f"{tool} analyze failed in {rel_pkg}: " + " | ".join(detail)
            )
        if check_format:
            dart_targets = [
                rel_to_pkg
                for rel_to_pkg in existing_dart_rels
                if rel_to_pkg.startswith("lib/") or rel_to_pkg.startswith("test/")
            ]
            if dart_targets:
                format_base = ["dart", "format", "--output=none", "--set-exit-if-changed"]
                for batch in _chunk_args_for_cmd(format_base, dart_targets):
                    rc, out, err = runner(
                        [*format_base, *batch],
                        pkg_dir,
                    )
                    if rc != 0:
                        errors.append(
                            f"dart format failed in {rel_pkg}: run `dart format {' '.join(batch)}`"
                        )
    return errors


def _check_tui(
    repo_root: Path, changed_files: list[str], runner: CommandRunner
) -> list[str]:
    tui_dir = repo_root / "tui"
    bun_lock = tui_dir / "bun.lock"
    if not bun_lock.is_file() or not any(_is_path_under(f, "tui") for f in changed_files):
        return []
    errors: list[str] = []
    lock_text = bun_lock.read_text(encoding="utf-8", errors="replace")
    if '"typescript@7.' in lock_text and "@typescript/typescript-linux-x64" not in lock_text:
        errors.append(
            "tui/bun.lock uses typescript@7 without @typescript/typescript-linux-x64 (Linux CI will fail). "
            "Pin TypeScript 5.x or include Linux optional native binaries."
        )
        return errors
    if runner is _default_runner and shutil.which("bun") is None:
        print(
            "[pre-push-gate] warning: bun not installed locally; tui/bun.lock verified, skipping local bun typecheck/test.",
            file=sys.stderr,
        )
        return []
    for subcmd in (["bun", "run", "typecheck"], ["bun", "test"]):
        rc, out, err = runner(subcmd, tui_dir)
        if rc != 0:
            detail = (err or out).strip().splitlines()[-10:]
            errors.append(f"`{' '.join(subcmd)}` failed in tui: " + " | ".join(detail))
    return errors


def _check_python_files(
    repo_root: Path, changed_files: list[str], runner: CommandRunner
) -> list[str]:
    targets = [
        str(repo_root / f)
        for f in changed_files
        if f.endswith(".py")
        and "/fixtures/" not in f
        and not f.startswith("fixtures/")
        and (repo_root / f).is_file()
    ]
    if not targets:
        return []
    base_cmd = [sys.executable, "-m", "py_compile"]
    for batch in _chunk_args_for_cmd(base_cmd, targets):
        rc, out, err = runner([*base_cmd, *batch], repo_root)
        if rc != 0:
            detail = (err or out).strip().splitlines()[-10:]
            return ["Python syntax check failed: " + " | ".join(detail)]
    return []


def _resolve_security_diff_range(
    repo_root: Path, ref_lines: list[tuple[str, str, str, str]]
) -> tuple[str | None, str | None]:
    active = [item for item in ref_lines if item[1] != ZERO_SHA]
    if len(active) == 1:
        _, local_sha, _, remote_sha = active[0]
        if remote_sha != ZERO_SHA:
            return remote_sha, local_sha
        base = _default_base_ref(repo_root)
        if base and base != local_sha:
            return base, local_sha
        return None, local_sha
    return None, None


def _check_security_on_changed_files(
    repo_root: Path,
    changed_files: list[str],
    ref_lines: list[tuple[str, str, str, str]],
) -> list[str]:
    if not changed_files:
        return []

    base_ref, head_ref = _resolve_security_diff_range(repo_root, ref_lines)
    errors: list[str] = []
    for rel in changed_files:
        if pre_commit_sec.is_sensitive_filename(rel):
            if head_ref is not None:
                rc, _, _ = _run_git(repo_root, ["cat-file", "-e", f"{head_ref}:{rel}"])
                if rc != 0:
                    continue
            elif not (repo_root / rel).exists():
                continue
            errors.append(
                f"[security] tracked sensitive file in push: {rel} — "
                "remove from Git history/commit or move to Doppler/SOPS."
            )

    scannable = [rel for rel in changed_files if sec_probe._is_any_candidate(rel)]
    if not scannable:
        return errors

    for rel in scannable:
        if head_ref is not None:
            cur_text = sec_probe._git_show_text(repo_root, head_ref, rel)
        else:
            cur_file = repo_root / rel
            if cur_file.is_symlink() or not cur_file.is_file():
                continue
            if not cur_file.resolve().is_relative_to(repo_root):
                continue
            cur_text = sec_probe._read_candidate_text(cur_file, rel, None)

        if cur_text is None:
            continue

        cur_findings, _ = sec_probe.scan_file_text(rel, cur_text)
        if base_ref is not None:
            base_text = sec_probe._git_show_text(repo_root, base_ref, rel)
            if base_text is not None:
                base_findings, _ = sec_probe.scan_file_text(rel, base_text)
                base_counts: Counter[tuple[str, str, int, str | None]] = Counter(
                    (f.path, f.signal, f.owasp_class, f.sub_signal) for f in base_findings
                )
                filtered_cur = []
                for item in cur_findings:
                    key = (item.path, item.signal, item.owasp_class, item.sub_signal)
                    if base_counts[key] > 0:
                        base_counts[key] -= 1
                        continue
                    filtered_cur.append(item)
                cur_findings = filtered_cur

        for item in cur_findings:
            if item.severity not in {"critical", "high"}:
                continue
            sub = f" ({item.sub_signal})" if item.sub_signal else ""
            errors.append(
                f"[security] [{item.severity}] {item.signal}{sub} {item.path}:{item.start_line} "
                f"| fp={item.fingerprint} (Class {item.owasp_class}/{item.top10}) -> {item.action} "
                f"(false positive: `# sg-security-ok: [fp:{item.fingerprint}] <reason>`)"
            )
    return errors


def run_check(
    repo_root: Path,
    ref_lines: list[tuple[str, str, str, str]] | None = None,
    explicit_changed_files: list[str] | None = None,
    engines_root: Path | None = None,
    runner: CommandRunner = _default_runner,
) -> tuple[int, list[str]]:
    repo_root = repo_root.resolve()
    bypass_reason = os.environ.get(BYPASS_ENV, "").strip()
    if bypass_reason:
        return 0, [f"[pre-push-gate] BYPASS active ({BYPASS_ENV}): {bypass_reason}"]

    if explicit_changed_files is not None:
        changed_files = sorted(f.replace("\\", "/") for f in explicit_changed_files if f)
    else:
        has_active, changed_files = _changed_files_from_refs(repo_root, ref_lines or [])
        if not has_active:
            return 0, ["[pre-push-gate] Deletion-only push; nothing to check."]

    errors: list[str] = []
    notes: list[str] = []

    # Gate A: Shared engine pins
    for cdir in discover_consumer_dirs(repo_root, engines_root=engines_root):
        rel_cdir = "" if cdir == repo_root else cdir.relative_to(repo_root).as_posix()
        label = "." if not rel_cdir else rel_cdir
        touched = any(
            _is_path_under(f, rel_cdir)
            or f in {"vercel.json", "tool/run-provide-engines.sh"}
            or (bool(rel_cdir) and f == f"{rel_cdir}/engine-refs")
            for f in changed_files
        )
        _, statuses = inspect_consumer_engines(cdir, engines_root=engines_root, self_repo_root=repo_root)
        for st in statuses:
            state = st["state"]
            repo_short = st["repository"]
            pin8 = st["pin"][:8] if st["pin"] else "-"
            head8 = st["head"][:8] if st["head"] else "-"
            if state == "unpushed":
                errors.append(
                    f"[{label}] engine-refs pins {repo_short}@{pin8} which is NOT pushed on GitHub yet. "
                    f"Push {repo_short} first."
                )
            elif touched and state != "current":
                if state == "missing_pin":
                    errors.append(
                        f"[{label}] missing {repo_short} pin in {label}/engine-refs. "
                        f"Run: python $SHIPGLOWS_ROOT/tools/pre_push_gate.py engine-refs update --repo {repo_root}"
                    )
                elif state == "behind_head":
                    errors.append(
                        f"[{label}] engine-refs pins {repo_short}@{pin8}, behind local HEAD {head8}. "
                        f"Run `pre_push_gate.py engine-refs update --repo {repo_root}` and push {repo_short} first."
                    )
                else:
                    errors.append(f"[{label}] local checkout missing for {repo_short} ({st['checkout']}).")
        if touched and not any(st["state"] != "current" for st in statuses):
            notes.append(f"[{label}] engine-refs current ({len(statuses)} engine(s))")

    # Gate B: Proportional static / schema / format checks on touched surfaces
    errors.extend(_check_astro_sites(repo_root, changed_files, runner))
    errors.extend(_check_flutter_dart_packages(repo_root, changed_files, runner))
    errors.extend(_check_tui(repo_root, changed_files, runner))
    errors.extend(_check_python_files(repo_root, changed_files, runner))

    # Gate C: Proportional security probe & tracked-secret gate on touched files
    errors.extend(_check_security_on_changed_files(repo_root, changed_files, ref_lines or []))

    if errors:
        return 1, [*notes, *errors]
    return 0, notes or ["[pre-push-gate] All pre-push checks passed."]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ShipGlows pre-push gate and engine-refs manager")
    sub = parser.add_subparsers(dest="command", required=True)

    eng = sub.add_parser("engine-refs", help="Check or update shared engine-refs files")
    eng.add_argument("action", choices=("status", "update"))
    eng.add_argument("--repo", required=True, help="Target repository root")
    eng.add_argument("--engines-root", default=None, help="Optional override directory holding engine checkouts")

    chk = sub.add_parser("check", help="Run pre-push gates on a repository")
    chk.add_argument("--repo", required=True, help="Target repository root")
    chk.add_argument("--ref-lines-stdin", action="store_true", help="Read git pre-push ref lines from stdin")
    chk.add_argument("--changed-file", action="append", default=None, help="Explicit changed path (repeatable)")
    chk.add_argument("--engines-root", default=None, help="Optional override directory holding engine checkouts")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    engines_root = Path(args.engines_root).resolve() if args.engines_root else None
    repo_root = Path(args.repo)

    if args.command == "engine-refs":
        rc, lines = cmd_engine_refs(args.action, repo_root, engines_root=engines_root)
        stream = sys.stderr if rc != 0 else sys.stdout
        for line in lines:
            print(line, file=stream)
        return rc

    ref_lines: list[tuple[str, str, str, str]] = []
    if args.ref_lines_stdin and not sys.stdin.isatty():
        ref_lines = parse_ref_lines(sys.stdin.read().splitlines())

    rc, lines = run_check(
        repo_root,
        ref_lines=ref_lines,
        explicit_changed_files=args.changed_file,
        engines_root=engines_root,
    )
    stream = sys.stderr if rc != 0 else sys.stdout
    for line in lines:
        print(line, file=stream)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
