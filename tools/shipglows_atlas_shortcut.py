#!/usr/bin/env python3
"""Execute an Atlas operator shortcut through the validated import path.

    sg-copy     :<quality> <surface-id>
    sg-design   :<quality> <surface-id>
    sg-function :<quality> <function-id>

The shortcut never writes the registry itself.  It builds the same annotation
patch a browser export produces (one annotation per step of the fixed
unknown > red > bronze > silver > gold > diamond cycle, because the importer only
accepts the next level) and hands it to ``shipglows_atlas_import``, so digest,
validation, atomic merge and no-partial-write behaviour are inherited.  For
gold and diamond the typed shortcut is the operator's explicit instruction
naming the ID and the dimension: the importer is called with the equivalent of
``--approve-protected`` and all of its safeguards (clean worktree, full SHA,
atlas inside the repository, valid bundle) stay in force.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shipglows_atlas_import as importer  # noqa: E402

DEFAULT_ATLAS = "shipglows_data/workflow/atlas/approved-surfaces.json"
DIMENSION_BY_SHORTCUT = {"sg-copy": "copy", "sg-design": "design", "sg-function": "function"}
USAGE = "usage: sg-copy :<quality> <surface-id> | sg-design :<quality> <surface-id> | sg-function :<quality> <function-id>"
LEVELS = ", ".join(importer.QUALITIES)


class Refusal(ValueError):
    """Operator-facing rejection; nothing was written (exit 1)."""


class UsageRefusal(Refusal):
    """Malformed or unsupported shortcut text (exit 2)."""


def parse_shortcut(tokens: list[str]) -> tuple[str, str, str, str]:
    """Return (shortcut, dimension, quality, target_id) or raise Refusal."""
    if not tokens:
        raise UsageRefusal(USAGE)
    name = tokens[0]
    if name == "sg-surface":
        raise UsageRefusal("sg-surface is not supported: rate copy, design and function separately with sg-copy, sg-design and sg-function")
    if name in {"sg-focus", ":focus"}:
        raise UsageRefusal("focus is not executable: the spec defines focus as an independent boolean but gives no on/off command, no dimension and no import path that changes focus without a quality step")
    if name not in DIMENSION_BY_SHORTCUT:
        raise UsageRefusal(f"unknown shortcut '{name}'. {USAGE}")
    if len(tokens) != 3:
        raise UsageRefusal(f"{name} takes exactly one :<quality> and one ID. {USAGE}")
    quality_token, target_id = tokens[1], tokens[2]
    if not quality_token.startswith(":") or quality_token.count(":") != 1:
        raise UsageRefusal(f"the quality must be written :<quality>. {USAGE}")
    quality = quality_token[1:]
    if quality not in importer.QUALITY_SET:
        raise UsageRefusal(f"invalid quality '{quality}'; valid levels: {LEVELS}")
    if not target_id or target_id.startswith(("-", ":")) or any(ch.isspace() for ch in target_id):
        raise UsageRefusal(f"invalid ID. {USAGE}")
    return name, DIMENSION_BY_SHORTCUT[name], quality, target_id


def resolve_target(atlas: dict[str, Any], dimension: str, target_id: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Return (surface, assessment, function-or-surface owner) for an exact registered ID."""
    surfaces, functions = importer.index_atlas(atlas)
    importer.validate_atlas(atlas, surfaces, functions)
    if dimension == "function":
        if target_id in surfaces:
            raise Refusal(f"'{target_id}' is a surface; sg-function needs a function ID")
        if target_id not in functions:
            raise Refusal(f"'{target_id}' is not registered in the atlas")
        function = functions[target_id]
        linked = sorted(surface_id for surface_id in function.get("surface_ids", []) if surface_id in surfaces)
        if not function.get("operator_observable") or not linked:
            raise Refusal(f"'{target_id}' is not an operator-observable function linked to a surface")
        return surfaces[linked[0]], function.get("assessment") or {}, function
    if target_id in functions:
        raise Refusal(f"'{target_id}' is a function; sg-copy and sg-design need a surface ID")
    if target_id not in surfaces:
        raise Refusal(f"'{target_id}' is not registered in the atlas")
    surface = surfaces[target_id]
    return surface, (surface.get("assessments") or {}).get(dimension) or {}, surface


def cycle_steps(previous: str, wanted: str) -> list[str]:
    levels = importer.QUALITIES
    steps: list[str] = []
    index = levels.index(previous)
    while levels[index] != wanted:
        index = (index + 1) % len(levels)
        steps.append(levels[index])
    return steps


def build_patch(atlas: dict[str, Any], atlas_path: Path, surface: dict[str, Any], dimension: str, target_id: str, focus: bool, steps: list[str]) -> dict[str, Any]:
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    routes = surface.get("route_patterns") or [""]
    function_ids = list(surface.get("function_ids", []))
    annotations = []
    for quality in steps:
        change: dict[str, Any] = {"dimension": dimension, "quality": quality, "focus": focus, "function_id": target_id if dimension == "function" else None}
        annotations.append({
            "format_version": "2.0", "captured_at": now,
            "target": {"surface_id": surface["surface_id"], "target_id": surface["target_id"], "route": routes[0], "function_ids": function_ids},
            "selectors": {"stable": (surface.get("selectors") or {}).get("stable")},
            "annotation": change,
            "reference": {"commit": None, "viewport": None, "unavailable_reason": "Operator shortcut: no browser session, viewport or Git metadata."},
            "evidence": {"local_ref": None, "unavailable_reason": "Operator shortcut: no evidence attached."},
        })
    return {"format_version": "2.0", "kind": "atlas_annotation_patch", "project": atlas.get("project"), "base_atlas_digest": importer.digest(atlas_path), "exported_at": now, "evidence_manifest": [], "annotations": annotations}


def run(tokens: list[str], atlas_path: Path, project_root: Path, dry_run: bool) -> tuple[int, dict[str, Any]]:
    report: dict[str, Any] = {"kind": "atlas_shortcut_report", "format_version": "1.0", "shortcut": " ".join(tokens), "dry_run": dry_run}
    try:
        name, dimension, quality, target_id = parse_shortcut(tokens)
        report.update(target_id=target_id, dimension=dimension, new_level=quality)
        atlas = importer.read_object(atlas_path, "atlas")
        surface, assessment, _owner = resolve_target(atlas, dimension, target_id)
        previous = assessment.get("quality", "unknown")
        report["previous_level"] = previous
        if previous == quality:
            report.update(status="unchanged", message="already at this level; nothing written")
            return 0, report
        steps = cycle_steps(previous, quality)
        protected_path = any(step in importer.PROTECTED_QUALITIES for step in steps)
        patch = build_patch(atlas, atlas_path, surface, dimension, target_id, bool(assessment.get("focus", False)), steps)
        report["steps"] = steps
        if quality in importer.PROTECTED_QUALITIES:
            report["explicit_instruction"] = f"{name} :{quality} {target_id} was taken as the operator's explicit instruction naming the ID and the {dimension} dimension; no second confirmation was requested"
        with tempfile.TemporaryDirectory() as folder:
            patch_path = Path(folder) / "shortcut-patch.json"
            patch_path.write_text(json.dumps(patch, ensure_ascii=False), encoding="utf-8")
            candidate, annotations = importer.build_candidate(atlas_path, patch_path, protected_path, project_root, allow_missing_viewport=True)
            if dry_run:
                report.update(status="dry-run", verdict="accepted; nothing written", patch=patch)
                return 0, report
            result = importer.commit_candidate(atlas_path, patch_path, candidate, annotations)
        report.update(status="applied", atlas=result["atlas"], count=result["count"])
        return 0, report
    except (OSError, ValueError, json.JSONDecodeError) as error:
        exit_code = 2 if isinstance(error, UsageRefusal) else 1
        report.update(status="refused", error=str(error), exit_code=exit_code)
        return exit_code, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, usage=USAGE + " [--atlas FILE] [--project-root DIR] [--dry-run]", formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("shortcut", nargs="*", help="Shortcut tokens, e.g. sg-copy :gold bfc.home.hero")
    parser.add_argument("--atlas", type=Path, help=f"Atlas registry (default: <project-root>/{DEFAULT_ATLAS}).")
    parser.add_argument("--project-root", type=Path, default=Path.cwd(), help="Git repository used for Gold/Diamond baselines (default: current directory).")
    parser.add_argument("--dry-run", action="store_true", help="Print the patch and verdict without writing.")
    args = parser.parse_args()
    root = args.project_root.resolve()
    atlas_path = args.atlas if args.atlas else root / DEFAULT_ATLAS
    code, report = run(args.shortcut, atlas_path, root, args.dry_run)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["status"] == "refused":
        print(f"refused: {report['error']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
