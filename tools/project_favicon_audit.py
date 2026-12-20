#!/usr/bin/env python3
"""Read-only audit of canonical project favicons and stock template placeholders.

100% Python stdlib. Mirrors the forbidden Flutter/Vite stock SHA-256 registry
from `shipglows_app/runner/src/projects/projectFavicon.ts` and enforces the
canonical convention defined in `skills/references/project-favicon-contract.md`.

Subcommands:
  project <path> [--format json|markdown] [--strict]
  portfolio [paths...] [--workspace <dir>] [--max-projects 50] [--format json|markdown] [--strict]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

FAVICON_AUDIT_SCHEMA = "shipglows-favicon-audit/v1"
FAVICON_PORTFOLIO_SCHEMA = "shipglows-favicon-portfolio-audit/v1"

MAX_BYTES = 512 * 1024
MAX_SVG_BYTES = 256 * 1024
MAX_PORTFOLIO_CAP = 100

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ICO_SIGNATURE = b"\x00\x00\x01\x00"
JPEG_SIGNATURE = b"\xff\xd8\xff"

SVG_TAG_RE = re.compile(r"<svg[\s>]", re.IGNORECASE)
UNSAFE_SVG_RE = re.compile(r"<script\b|<foreignObject\b|javascript\s*:", re.IGNORECASE)
FLUTTER_PUBSPEC_RE = re.compile(r"(?m)^\s*(?:sdk\s*:\s*flutter|flutter\s*:)")

CANONICAL_MASTER_PATHS: tuple[str, ...] = (
    "shipglows_data/branding/assets/logo/favicon.svg",
    "shipglows_data/branding/assets/logo/app-icon.png",
)
LEGACY_MASTER_PATHS: tuple[str, ...] = (
    "shipglows_data/branding/assets/logo/icone-app.png",
)

# Mirror verbatim from C:\Users\Diane\ShipGlows\shipglows_app\runner\src\projects\projectFavicon.ts
STOCK_PLACEHOLDER_SHA256: dict[str, str] = {
    "7ab2525f4b86b65d3e4c70358a17e5a1aaf6f437f99cbcc046dad73d59bb9015": "Flutter web/favicon.png",
    "3dce99077602f70421c1c6b2a240bc9b83d64d86681d45f2154143310c980be3": "Flutter web/icons/Icon-192.png",
    "baccb205ae45f0b421be1657259b4943ac40c95094ab877f3bcbe12cd544dcbe": "Flutter web/icons/Icon-512.png",
    "d2c842e22a9f4ec9d996b23373a905c88d9a203b220c5c151885ad621f974b5c": "Flutter Icon-maskable-192.png",
    "6aee06cdcab6b2aef74b1734c4778f4421d2da100b0ff9e52b21b55240202929": "Flutter Icon-maskable-512.png",
    "3c34e1f298d0c9ea3455d46db6b7759c8211a49e9ec6e44b635fc5c87dfb4180": "Flutter Android xxxhdpi ic_launcher.png",
    "4d470bf22d5c17d84edc5f82516d1ba8a1c09559cd761cefb792f86d9f52b540": "Flutter Android xxhdpi ic_launcher.png",
    "e14aa40904929bf313fded22cf7e7ffcbf1d1aac4263b5ef1be8bfce650397aa": "Flutter Android xhdpi ic_launcher.png",
    "319d34f9202e5755eca5b5682e99f72ab79f7e119684a59e3c5f6513a1ca86b2": "Vite stock logo.png",
}

SKIP_SURFACE_DIRS = frozenset({
    "node_modules",
    "build",
    "dist",
    ".output",
    "target",
    "vendor",
    "third_party",
    "public",
    "shipglows_data",
    ".git",
    ".astro",
    ".vercel",
    ".next",
    ".dart_tool",
    "__pycache__",
})

ASTRO_CANDIDATES: tuple[str, ...] = (
    "public/favicon.svg",
    "public/favicon.png",
    "public/favicon-64x64.png",
    "public/favicon-32x32.png",
    "public/icon-192.png",
    "public/apple-touch-icon.png",
    "public/favicon.ico",
    "public/logo-512.png",
    "public/logo.png",
)

FLUTTER_CANDIDATES: tuple[str, ...] = (
    "web/favicon.svg",
    "web/favicon.png",
    "web/favicon.ico",
    "web/icons/Icon-192.png",
    "web/icons/Icon-512.png",
    "web/icons/Icon-maskable-192.png",
    "web/icons/Icon-maskable-512.png",
    "android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png",
    "android/app/src/main/res/mipmap-xxhdpi/ic_launcher.png",
    "android/app/src/main/res/mipmap-xhdpi/ic_launcher.png",
    "android/app/src/main/res/mipmap-hdpi/ic_launcher.png",
    "android/app/src/main/res/mipmap-mdpi/ic_launcher.png",
    "windows/runner/resources/app_icon.ico",
    "assets/icon.png",
    "assets/favicon.png",
    "assets/images/logo.png",
)

TAURI_CANDIDATES: tuple[str, ...] = (
    "src-tauri/icons/icon.png",
    "src-tauri/icons/128x128.png",
    "src-tauri/icons/icon.ico",
)

EXTENSION_CANDIDATES: tuple[str, ...] = (
    "public/icons/icon-128.png",
    "public/icons/icon-48.png",
    "public/icons/icon-32.png",
    "public/icons/icon-16.png",
    "public/icons/icon128.png",
    "public/icons/icon48.png",
    "public/icon-128.png",
    "public/favicon.svg",
    "public/brand/logo-mark.svg",
    "src/assets/logo.png",
)

ROOT_EXTRA_CANDIDATES: tuple[str, ...] = (
    "public/favicon.svg",
    "public/favicon.png",
    "public/favicon.ico",
    "public/apple-touch-icon.png",
    "public/logo.png",
    "favicon.svg",
    "favicon.png",
    "favicon.ico",
    "logo.svg",
    "logo.png",
)

PUBLIC_UI_SURFACE_KINDS = frozenset({"astro", "flutter", "tauri", "extension"})


@dataclass(frozen=True)
class Surface:
    kind: str
    rel_path: str
    abs_path: Path


@dataclass(frozen=True)
class IconInspection:
    rel_path: str
    kind: str  # "valid" | "stock_placeholder" | "invalid"
    format: str | None = None
    sha256: str | None = None
    placeholder_label: str | None = None
    reason: str | None = None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json_dict(path: Path) -> dict[str, Any] | None:
    try:
        if not path.is_file() or path.stat().st_size > 1024 * 1024:
            return None
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _package_deps(pkg: dict[str, Any]) -> set[str]:
    deps: set[str] = set()
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        block = pkg.get(section)
        if isinstance(block, dict):
            deps.update(str(k) for k in block.keys())
    return deps


def _detect_format(raw: bytes) -> str | None:
    if len(raw) >= len(PNG_SIGNATURE) and raw.startswith(PNG_SIGNATURE):
        return "png"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    if len(raw) >= 3 and raw.startswith(JPEG_SIGNATURE):
        return "jpeg"
    if len(raw) >= 6 and raw[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if len(raw) >= 6 and raw[:4] == ICO_SIGNATURE:
        return "ico"
    if len(raw) <= MAX_SVG_BYTES and b"\x00" not in raw:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
        if SVG_TAG_RE.search(text) and not UNSAFE_SVG_RE.search(text):
            return "svg"
    return None


def _inspect_icon_file(root_real: Path, rel_path: str) -> IconInspection | None:
    candidate = root_real / rel_path
    if not os.path.lexists(candidate):
        return None

    try:
        target_real = candidate.resolve(strict=False)
        if not target_real.is_relative_to(root_real):
            return IconInspection(rel_path=rel_path, kind="invalid", reason="symlink escapes repository root")
        if not target_real.exists():
            if candidate.is_symlink():
                return IconInspection(rel_path=rel_path, kind="invalid", reason="broken symlink")
            return None
        st = target_real.stat()
    except OSError as exc:
        return IconInspection(rel_path=rel_path, kind="invalid", reason=f"unreadable path: {exc.strerror or exc}")

    if not target_real.is_file():
        return None
    if st.st_size <= 0:
        return IconInspection(rel_path=rel_path, kind="invalid", reason="empty file")
    if st.st_size > MAX_BYTES:
        return IconInspection(rel_path=rel_path, kind="invalid", reason=f"file exceeds {MAX_BYTES} bytes")

    try:
        raw = target_real.read_bytes()
    except OSError as exc:
        return IconInspection(rel_path=rel_path, kind="invalid", reason=f"read error: {exc.strerror or exc}")

    digest = hashlib.sha256(raw).hexdigest()
    label = STOCK_PLACEHOLDER_SHA256.get(digest)
    if label is not None:
        return IconInspection(
            rel_path=rel_path,
            kind="stock_placeholder",
            sha256=digest,
            placeholder_label=label,
        )

    fmt = _detect_format(raw)
    if fmt is None:
        reason = "unsafe or invalid SVG" if rel_path.lower().endswith(".svg") else "unrecognized or invalid icon format"
        if rel_path.lower().endswith(".svg") and len(raw) > MAX_SVG_BYTES:
            reason = f"SVG exceeds {MAX_SVG_BYTES} bytes"
        return IconInspection(rel_path=rel_path, kind="invalid", sha256=digest, reason=reason)

    return IconInspection(rel_path=rel_path, kind="valid", format=fmt, sha256=digest)


def _join_rel(surface_rel: str, item_rel: str) -> str:
    if surface_rel in ("", "."):
        return item_rel.replace("\\", "/")
    return f"{surface_rel.rstrip('/')}/{item_rel}".replace("\\", "/")


def _iter_surface_dirs(root_real: Path) -> list[tuple[str, Path]]:
    dirs: list[tuple[str, Path]] = [(".", root_real)]
    try:
        children = sorted(root_real.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return dirs
    for child in children:
        if not child.is_dir() or child.is_symlink():
            continue
        if child.name.startswith(".") or child.name in SKIP_SURFACE_DIRS:
            continue
        dirs.append((child.name, child))
        if child.name.lower() == "extensions":
            try:
                subchildren = sorted(child.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                continue
            for sub in subchildren:
                if not sub.is_dir() or sub.is_symlink():
                    continue
                if sub.name.startswith(".") or sub.name in SKIP_SURFACE_DIRS:
                    continue
                dirs.append((f"{child.name}/{sub.name}", sub))
    return dirs


def detect_surfaces(root_real: Path) -> list[Surface]:
    surfaces: list[Surface] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, rel: str, path: Path) -> None:
        key = (kind, rel)
        if key not in seen:
            seen.add(key)
            surfaces.append(Surface(kind=kind, rel_path=rel, abs_path=path))

    for rel, path in _iter_surface_dirs(root_real):
        pkg = _read_json_dict(path / "package.json")
        deps = _package_deps(pkg) if pkg else set()
        pkg_name = str(pkg.get("name") or "") if pkg else ""

        if "astro" in deps and not pkg_name.startswith("@shipglows/astro-"):
            add("astro", rel, path)

        pubspec = path / "pubspec.yaml"
        if pubspec.is_file() and not pubspec.is_symlink():
            try:
                text = pubspec.read_text(encoding="utf-8", errors="replace")
            except OSError:
                text = ""
            if FLUTTER_PUBSPEC_RE.search(text):
                add("flutter", rel, path)

        if (path / "src-tauri" / "Cargo.toml").is_file() or (path / "src-tauri" / "tauri.conf.json").is_file():
            add("tauri", rel, path)

        manifest = _read_json_dict(path / "manifest.json")
        is_ext_manifest = isinstance(manifest, dict) and "manifest_version" in manifest
        if is_ext_manifest or "wxt" in deps or "@crxjs/vite-plugin" in deps:
            add("extension", rel, path)
        elif "obsidian" in deps and isinstance(manifest, dict) and "manifest_version" not in manifest:
            add("obsidian", rel, path)

    return surfaces


def _surface_candidates(kind: str) -> tuple[str, ...]:
    if kind == "astro":
        return ASTRO_CANDIDATES
    if kind == "flutter":
        return FLUTTER_CANDIDATES
    if kind == "tauri":
        return TAURI_CANDIDATES
    if kind == "extension":
        return EXTENSION_CANDIDATES
    return ()


def audit_project(project_path: Path) -> dict[str, Any]:
    resolved = project_path.expanduser().resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise ValueError(f"project root is not a readable directory: {resolved}")

    surfaces = detect_surfaces(resolved)
    ui_surfaces = [s for s in surfaces if s.kind in PUBLIC_UI_SURFACE_KINDS]
    surface_kinds = sorted({s.kind for s in surfaces}) if surfaces else ["no_public_surface"]

    inspected: dict[str, IconInspection] = {}

    def inspect_once(rel_path: str) -> IconInspection | None:
        norm = rel_path.replace("\\", "/")
        if norm in inspected:
            return inspected[norm]
        result = _inspect_icon_file(resolved, norm)
        if result is not None:
            inspected[norm] = result
        return result

    findings: list[dict[str, Any]] = []
    stock_placeholders: list[dict[str, Any]] = []

    def add_finding(
        severity: str,
        code: str,
        surface: str,
        path: str,
        message: str,
        *,
        sha256: str | None = None,
        placeholder: str | None = None,
    ) -> None:
        entry: dict[str, Any] = {
            "severity": severity,
            "code": code,
            "surface": surface,
            "path": path,
            "message": message,
        }
        if sha256:
            entry["sha256"] = sha256
        if placeholder:
            entry["placeholder"] = placeholder
        findings.append(entry)

    # 1. Inspect master icon paths (canonical + legacy alias).
    master_canonical_valid: list[str] = []
    master_legacy_valid: list[str] = []
    for rel in CANONICAL_MASTER_PATHS:
        res = inspect_once(rel)
        if res is None:
            continue
        if res.kind == "valid":
            master_canonical_valid.append(rel)
        elif res.kind == "stock_placeholder":
            stock_placeholders.append({"path": rel, "surface": "master", "sha256": res.sha256, "placeholder": res.placeholder_label})
            add_finding(
                "error",
                "favicon-stock-placeholder",
                "master",
                rel,
                f"Stock template placeholder icon detected ({res.placeholder_label}). Replace with real brand icon.",
                sha256=res.sha256,
                placeholder=res.placeholder_label,
            )
        else:
            add_finding("error", "favicon-invalid", "master", rel, f"Invalid master favicon ({res.reason}).", sha256=res.sha256)

    for rel in LEGACY_MASTER_PATHS:
        res = inspect_once(rel)
        if res is None:
            continue
        if res.kind == "valid":
            master_legacy_valid.append(rel)
        elif res.kind == "stock_placeholder":
            stock_placeholders.append({"path": rel, "surface": "master", "sha256": res.sha256, "placeholder": res.placeholder_label})
            add_finding(
                "error",
                "favicon-stock-placeholder",
                "master",
                rel,
                f"Stock template placeholder icon detected ({res.placeholder_label}). Replace with real brand icon.",
                sha256=res.sha256,
                placeholder=res.placeholder_label,
            )
        else:
            add_finding("error", "favicon-invalid", "master", rel, f"Invalid legacy master favicon ({res.reason}).", sha256=res.sha256)

    master_path = master_canonical_valid[0] if master_canonical_valid else (master_legacy_valid[0] if master_legacy_valid else None)
    has_canonical_master = bool(master_canonical_valid)

    if master_legacy_valid and not master_canonical_valid:
        add_finding(
            "info",
            "favicon-master-legacy-name",
            "master",
            master_legacy_valid[0],
            "Legacy master icon name 'icone-app.png' is tolerated; prefer 'shipglows_data/branding/assets/logo/favicon.svg' or 'app-icon.png'.",
        )

    # 2. Scan each detected UI surface.
    surface_valid_icons: dict[str, list[str]] = {}
    reported_paths: set[str] = {f["path"] for f in findings if f["code"] in ("favicon-stock-placeholder", "favicon-invalid")}
    all_valid_surface_paths: list[str] = []

    for surface in ui_surfaces:
        valid_here: list[str] = []
        for cand in _surface_candidates(surface.kind):
            rel = _join_rel(surface.rel_path, cand)
            res = inspect_once(rel)
            if res is None:
                continue
            if res.kind == "valid":
                valid_here.append(rel)
                if rel not in all_valid_surface_paths:
                    all_valid_surface_paths.append(rel)
            elif res.kind == "stock_placeholder" and rel not in reported_paths:
                reported_paths.add(rel)
                stock_placeholders.append({"path": rel, "surface": surface.rel_path, "sha256": res.sha256, "placeholder": res.placeholder_label})
                add_finding(
                    "error",
                    "favicon-stock-placeholder",
                    surface.rel_path,
                    rel,
                    f"Stock template placeholder icon detected ({res.placeholder_label}). Replace with real brand icon.",
                    sha256=res.sha256,
                    placeholder=res.placeholder_label,
                )
            elif res.kind == "invalid" and rel not in reported_paths:
                reported_paths.add(rel)
                add_finding(
                    "error",
                    "favicon-invalid",
                    surface.rel_path,
                    rel,
                    f"Invalid favicon file ({res.reason}).",
                    sha256=res.sha256,
                )
        surface_valid_icons[f"{surface.kind}:{surface.rel_path}"] = valid_here

    # 3. Also scan root-level extra candidates so Vite stock logo.png or root favicons are caught.
    for cand in ROOT_EXTRA_CANDIDATES:
        res = inspect_once(cand)
        if res is None:
            continue
        if res.kind == "valid":
            if cand not in all_valid_surface_paths:
                all_valid_surface_paths.append(cand)
        elif res.kind == "stock_placeholder" and cand not in reported_paths:
            reported_paths.add(cand)
            stock_placeholders.append({"path": cand, "surface": ".", "sha256": res.sha256, "placeholder": res.placeholder_label})
            add_finding(
                "error",
                "favicon-stock-placeholder",
                ".",
                cand,
                f"Stock template placeholder icon detected ({res.placeholder_label}). Replace with real brand icon.",
                sha256=res.sha256,
                placeholder=res.placeholder_label,
            )
        elif res.kind == "invalid" and cand not in reported_paths:
            reported_paths.add(cand)
            add_finding(
                "error",
                "favicon-invalid",
                ".",
                cand,
                f"Invalid favicon file ({res.reason}).",
                sha256=res.sha256,
            )

    # 4. Completeness & canonical master rules.
    has_real_favicon = bool(master_path or all_valid_surface_paths)
    if ui_surfaces:
        if not has_real_favicon:
            add_finding(
                "error",
                "favicon-missing",
                ".",
                CANONICAL_MASTER_PATHS[0],
                "No real brand favicon found (neither canonical master under shipglows_data/branding/assets/logo/ nor any valid UI surface icon).",
            )
        for surface in ui_surfaces:
            key = f"{surface.kind}:{surface.rel_path}"
            valid_here = surface_valid_icons.get(key, [])
            if not valid_here:
                add_finding(
                    "error",
                    "favicon-surface-missing",
                    surface.rel_path,
                    surface.rel_path,
                    f"{surface.kind} surface '{surface.rel_path}' has no valid real brand favicon.",
                )
            elif surface.kind == "astro":
                has_primary = any(
                    _join_rel(surface.rel_path, p) in valid_here
                    for p in ("public/favicon.svg", "public/favicon.png")
                )
                missing_companions = [
                    name
                    for name in ("public/apple-touch-icon.png", "public/favicon.ico")
                    if _join_rel(surface.rel_path, name) not in valid_here
                ]
                if has_primary and missing_companions:
                    add_finding(
                        "info",
                        "favicon-astro-incomplete",
                        surface.rel_path,
                        _join_rel(surface.rel_path, missing_companions[0]),
                        f"Astro surface is missing companion icon(s): {', '.join(missing_companions)}.",
                    )
        if all_valid_surface_paths and not master_path:
            add_finding(
                "warn",
                "favicon-master-missing",
                "master",
                CANONICAL_MASTER_PATHS[0],
                "Real surface favicon exists, but canonical master copy is missing under shipglows_data/branding/assets/logo/favicon.svg (or app-icon.png).",
            )
    elif not master_path:
        add_finding(
            "info",
            "favicon-master-missing-non-public",
            "master",
            CANONICAL_MASTER_PATHS[0],
            "Repository has no public UI surface; optional master icon is absent under shipglows_data/branding/assets/logo/ (do not create a fake public/ folder).",
        )

    errors = sum(1 for f in findings if f["severity"] == "error")
    warns = sum(1 for f in findings if f["severity"] == "warn")
    infos = sum(1 for f in findings if f["severity"] == "info")
    status = "fail" if errors > 0 else ("warn" if warns > 0 else "pass")
    resolved_path = master_path or (all_valid_surface_paths[0] if all_valid_surface_paths else None)

    return {
        "schema": FAVICON_AUDIT_SCHEMA,
        "audited_at": _utc_now_iso(),
        "name": resolved.name,
        "root": str(resolved),
        "status": status,
        "surfaces": [{"kind": s.kind, "path": s.rel_path} for s in surfaces],
        "surface_kinds": surface_kinds,
        "has_real_favicon": has_real_favicon,
        "has_canonical_master": has_canonical_master,
        "master_path": master_path,
        "resolved_path": resolved_path,
        "surface_icons": all_valid_surface_paths,
        "stock_placeholders": stock_placeholders,
        "counts": {"errors": errors, "warns": warns, "infos": infos},
        "findings": findings,
    }


def _status_rank(status: str) -> int:
    return {"fail": 0, "warn": 1, "pass": 2}.get(status, 3)


def audit_portfolio(
    paths: list[Path],
    *,
    workspace: Path | None = None,
    max_projects: int = 50,
) -> dict[str, Any]:
    capped = max(1, min(MAX_PORTFOLIO_CAP, int(max_projects)))
    targets = [p for p in paths[:capped]]
    if not targets and workspace is not None:
        ws = workspace.expanduser().resolve()
        if not ws.is_dir():
            raise ValueError(f"workspace is not a readable directory: {ws}")
        for entry in sorted(ws.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir() or entry.name.startswith(".") or entry.name in SKIP_SURFACE_DIRS:
                continue
            targets.append(entry)
            if len(targets) >= capped:
                break
    if not targets:
        raise ValueError("no project directories supplied")

    reports: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for target in targets:
        try:
            reports.append(audit_project(target))
        except ValueError as exc:
            errors.append({"name": target.name, "message": str(exc)})

    reports.sort(key=lambda r: (_status_rank(r["status"]), -r["counts"]["errors"], -len(r["stock_placeholders"]), r["name"].lower()))

    return {
        "schema": FAVICON_PORTFOLIO_SCHEMA,
        "audited_at": _utc_now_iso(),
        "totals": {
            "projects_count": len(reports),
            "fail_count": sum(1 for r in reports if r["status"] == "fail"),
            "warn_count": sum(1 for r in reports if r["status"] == "warn"),
            "pass_count": sum(1 for r in reports if r["status"] == "pass"),
            "stock_placeholder_files": sum(len(r["stock_placeholders"]) for r in reports),
            "errors_count": len(errors),
        },
        "projects": reports,
        "errors": errors,
    }


def render_markdown_project(report: dict[str, Any]) -> str:
    lines = [
        f"# Audit Favicon — {report['name']}",
        "",
        f"- Statut : {report['status']}",
        f"- Surfaces : {', '.join(report['surface_kinds'])}",
        f"- Source maîtresse : {report['master_path'] or 'absente'}",
        f"- Icône résolue : {report['resolved_path'] or 'aucune'}",
        f"- Icônes par défaut Flutter/Vite : {len(report['stock_placeholders'])}",
        f"- Constats : {report['counts']['errors']} erreur(s) · {report['counts']['warns']} alerte(s) · {report['counts']['infos']} info(s)",
    ]
    if report["findings"]:
        lines.extend(["", "## Constats", ""])
        for f in report["findings"]:
            lines.append(f"- [{f['severity']}] `{f['code']}` (`{f['path']}`): {f['message']}")
    return "\n".join(lines) + "\n"


def render_markdown_portfolio(payload: dict[str, Any]) -> str:
    t = payload["totals"]
    lines = [
        "# Audit Favicon Portefeuille",
        "",
        f"- Projets : {t['projects_count']} ({t['fail_count']} en échec · {t['warn_count']} à migrer · {t['pass_count']} conformes)",
        f"- Fichiers d’icônes par défaut Flutter/Vite : {t['stock_placeholder_files']}",
        "",
        "| Projet | Statut | Surfaces | Master | Placeholders | Erreurs | Alertes |",
        "| --- | --- | --- | --- | ---: | ---: | ---: |",
    ]
    for r in payload["projects"]:
        lines.append(
            f"| {r['name']} | {r['status']} | {', '.join(r['surface_kinds'])} | "
            f"{r['master_path'] or '—'} | {len(r['stock_placeholders'])} | {r['counts']['errors']} | {r['counts']['warns']} |"
        )
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_proj = sub.add_parser("project", help="Audit one project directory for canonical favicon compliance.")
    p_proj.add_argument("path")
    p_proj.add_argument("--format", choices=("json", "markdown"), default="json")
    p_proj.add_argument("--strict", action="store_true", help="Exit 1 on warn status as well as fail.")

    p_port = sub.add_parser("portfolio", help="Audit multiple project directories or a workspace.")
    p_port.add_argument("paths", nargs="*")
    p_port.add_argument("--workspace", default=None)
    p_port.add_argument("--max-projects", type=int, default=50)
    p_port.add_argument("--format", choices=("json", "markdown"), default="json")
    p_port.add_argument("--strict", action="store_true", help="Exit 1 on warn status as well as fail.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "project":
            report = audit_project(Path(args.path))
            if args.format == "markdown":
                print(render_markdown_project(report), end="")
            else:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            if report["status"] == "fail":
                return 1
            if report["status"] == "warn" and args.strict:
                return 1
            return 0

        workspace = Path(args.workspace) if args.workspace else None
        payload = audit_portfolio(
            [Path(p) for p in args.paths],
            workspace=workspace,
            max_projects=args.max_projects,
        )
        if args.format == "markdown":
            print(render_markdown_portfolio(payload), end="")
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        if payload["totals"]["fail_count"] > 0 or payload["totals"]["errors_count"] > 0:
            return 1
        if payload["totals"]["warn_count"] > 0 and args.strict:
            return 1
        return 0
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
