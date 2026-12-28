#!/usr/bin/env python3
"""Fail-closed validator for ShipGlows Core Jev growth catalog and project profiles.

Pure Python standard library only. Enforces strict schema keys, authority-separation
rules (no autonomy/permissions/budget/commands in Git), action ceilings, public-repo
confidentiality, secret redaction checks, and review-freshness status.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG_PATH = ROOT / "skills" / "references" / "jev-growth-actions-catalog.v1.json"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,84}$")
ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,48}$")
CUSTOM_ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,48}$")
THEME_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,48}$")
SKILL_RE = re.compile(r"^sg-[a-z0-9-]+$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
AUDIT_REF_RE = re.compile(r"^shipglows_data/workflow/audits/[A-Za-z0-9._/-]+\.md$")

CHANNELS = frozenset({"content", "growth", "codable"})
DURABLE_FACTORIES = frozenset({"directory_update", "incident_maintenance", None})
VISIBILITIES = frozenset({"public_safe", "private_only"})
THEME_PRIORITIES = frozenset({"high", "medium"})

CATALOG_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "catalog_version",
        "description",
        "limits",
        "source_families",
        "maturity_dimensions",
        "maturity_levels",
        "forbidden_git_keys",
        "scoring_dimensions",
        "actions",
    }
)

PROFILE_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "project_slug",
        "visibility",
        "reviewed_at",
        "next_review",
        "sources",
        "maturity",
        "scoring_weights",
        "focus_themes",
        "deprioritized_themes",
        "enabled_core_actions",
        "custom_actions",
    }
)
PROFILE_OPTIONAL_KEYS = frozenset({"last_audit_ref", "action_context_overrides"})
PROFILE_ALLOWED_KEYS = PROFILE_REQUIRED_KEYS | PROFILE_OPTIONAL_KEYS

SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}\b", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\bdp\.st\.[A-Za-z0-9_-]{16,}\b"),
)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _parse_iso_date(value: Any) -> dt.date | None:
    if not isinstance(value, str) or not ISO_DATE_RE.match(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def _scan_forbidden_keys_and_secrets(
    node: Any,
    forbidden_keys: frozenset[str],
    path: str,
    errors: list[str],
) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            key_lower = str(key).lower()
            child_path = f"{path}.{key}" if path else str(key)
            if key_lower in forbidden_keys:
                errors.append(f"Forbidden authority/secret key '{child_path}' is not allowed in Git.")
            _scan_forbidden_keys_and_secrets(value, forbidden_keys, child_path, errors)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _scan_forbidden_keys_and_secrets(item, forbidden_keys, f"{path}[{idx}]", errors)
    elif isinstance(node, str):
        for pattern in SECRET_PATTERNS:
            if pattern.search(node):
                errors.append(f"Potential secret detected at '{path}'.")
                break


def validate_catalog(data: Any) -> list[str]:
    """Validate the ShipGlows Core base catalog JSON. Returns a list of error strings."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Catalog root must be a JSON object."]

    missing = sorted(CATALOG_REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - CATALOG_REQUIRED_KEYS)
    if missing:
        errors.append(f"Catalog missing required keys: {', '.join(missing)}.")
    if extra:
        errors.append(f"Catalog contains unknown keys: {', '.join(extra)}.")

    if data.get("schema_version") != 1:
        errors.append("Catalog schema_version must be 1.")
    if not isinstance(data.get("catalog_version"), str) or not SEMVER_RE.match(data["catalog_version"]):
        errors.append("Catalog catalog_version must be semver (X.Y.Z).")
    if not isinstance(data.get("description"), str) or not (10 <= len(data["description"]) <= 400):
        errors.append("Catalog description must be a string between 10 and 400 chars.")

    limits = data.get("limits")
    required_limits = {
        "max_active_actions_per_project": (1, 12),
        "recommended_min_actions_per_project": (1, 12),
        "recommended_max_actions_per_project": (1, 12),
        "max_custom_actions_per_project": (0, 3),
        "max_focus_themes": (1, 7),
        "max_deprioritized_themes": (0, 7),
        "max_action_context_override_chars": (40, 400),
        "max_criteria_chars": (40, 400),
    }
    if not isinstance(limits, dict):
        errors.append("Catalog limits must be an object.")
    else:
        lim_missing = sorted(set(required_limits) - set(limits))
        lim_extra = sorted(set(limits) - set(required_limits))
        if lim_missing:
            errors.append(f"Catalog limits missing keys: {', '.join(lim_missing)}.")
        if lim_extra:
            errors.append(f"Catalog limits has unknown keys: {', '.join(lim_extra)}.")
        for key, (lo, hi) in required_limits.items():
            val = limits.get(key)
            if not _is_int(val) or not (lo <= val <= hi):
                errors.append(f"Catalog limits.{key} must be an integer in [{lo}, {hi}].")

    for list_key in ("source_families", "maturity_dimensions", "maturity_levels", "forbidden_git_keys"):
        items = data.get(list_key)
        if not isinstance(items, list) or not items:
            errors.append(f"Catalog {list_key} must be a non-empty list.")
        else:
            seen: set[str] = set()
            for item in items:
                if not isinstance(item, str) or not ID_RE.match(item):
                    errors.append(f"Catalog {list_key} has invalid entry '{item}'.")
                elif item in seen:
                    errors.append(f"Catalog {list_key} has duplicate entry '{item}'.")
                else:
                    seen.add(item)

    scoring_dims = data.get("scoring_dimensions")
    if not isinstance(scoring_dims, list) or not (1 <= len(scoring_dims) <= 6):
        errors.append("Catalog scoring_dimensions must have 1 to 6 items.")
    else:
        seen_dims: set[str] = set()
        expected_dim_keys = {"id", "label", "scale_min", "scale_max", "default_weight", "criteria"}
        for idx, dim in enumerate(scoring_dims):
            if not isinstance(dim, dict):
                errors.append(f"scoring_dimensions[{idx}] must be an object.")
                continue
            if set(dim.keys()) != expected_dim_keys:
                errors.append(f"scoring_dimensions[{idx}] keys mismatch.")
                continue
            if not isinstance(dim["id"], str) or not ID_RE.match(dim["id"]):
                errors.append(f"scoring_dimensions[{idx}].id is invalid.")
            elif dim["id"] in seen_dims:
                errors.append(f"Duplicate scoring dimension id '{dim['id']}'.")
            else:
                seen_dims.add(dim["id"])
            if dim["scale_min"] != 0 or not _is_int(dim["scale_max"]) or not (1 <= dim["scale_max"] <= 5):
                errors.append(f"scoring_dimensions[{idx}] scale must start at 0 with max in 1..5.")
            if not _is_num(dim["default_weight"]) or not (0 <= dim["default_weight"] <= 3):
                errors.append(f"scoring_dimensions[{idx}].default_weight must be in [0, 3].")
            if not isinstance(dim["criteria"], str) or not (10 <= len(dim["criteria"]) <= 320):
                errors.append(f"scoring_dimensions[{idx}].criteria must be 10..320 chars.")

    actions = data.get("actions")
    if not isinstance(actions, list) or not (1 <= len(actions) <= 12):
        errors.append("Catalog actions must contain 1 to 12 items.")
    else:
        seen_actions: set[str] = set()
        expected_action_keys = {
            "id",
            "label",
            "channel",
            "target_skill",
            "durable_factory",
            "default_enabled",
            "positive_criteria",
            "negative_criteria",
        }
        max_crit = limits.get("max_criteria_chars", 320) if isinstance(limits, dict) else 320
        for idx, action in enumerate(actions):
            if not isinstance(action, dict):
                errors.append(f"actions[{idx}] must be an object.")
                continue
            if set(action.keys()) != expected_action_keys:
                errors.append(f"actions[{idx}] keys mismatch.")
                continue
            aid = action["id"]
            if not isinstance(aid, str) or not ID_RE.match(aid):
                errors.append(f"actions[{idx}].id is invalid.")
            elif aid in seen_actions:
                errors.append(f"Duplicate action id '{aid}'.")
            else:
                seen_actions.add(aid)
            if not isinstance(action["label"], str) or not (2 <= len(action["label"]) <= 100):
                errors.append(f"actions[{idx}].label must be 2..100 chars.")
            if action["channel"] not in CHANNELS:
                errors.append(f"actions[{idx}].channel must be one of {sorted(CHANNELS)}.")
            if not isinstance(action["target_skill"], str) or not SKILL_RE.match(action["target_skill"]):
                errors.append(f"actions[{idx}].target_skill must match sg-*.")
            if action["durable_factory"] not in DURABLE_FACTORIES:
                errors.append(f"actions[{idx}].durable_factory is invalid.")
            if not isinstance(action["default_enabled"], bool):
                errors.append(f"actions[{idx}].default_enabled must be boolean.")
            for ckey in ("positive_criteria", "negative_criteria"):
                cval = action[ckey]
                if not isinstance(cval, str) or not (10 <= len(cval) <= max_crit):
                    errors.append(f"actions[{idx}].{ckey} must be 10..{max_crit} chars.")

    return errors


def validate_profile(
    profile: Any,
    catalog: dict[str, Any],
    *,
    public_repo: bool = False,
    today: dt.date | None = None,
) -> tuple[list[str], list[str]]:
    """Validate a project Jev growth profile against the Core catalog.

    Returns (errors, warnings). Non-empty errors means fail-closed rejection.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(profile, dict):
        return ["Profile root must be a JSON object."], warnings

    forbidden_keys = frozenset(str(k).lower() for k in catalog.get("forbidden_git_keys", []))
    _scan_forbidden_keys_and_secrets(profile, forbidden_keys, "", errors)

    missing = sorted(PROFILE_REQUIRED_KEYS - set(profile.keys()))
    extra = sorted(set(profile.keys()) - PROFILE_ALLOWED_KEYS)
    if missing:
        errors.append(f"Profile missing required keys: {', '.join(missing)}.")
    if extra:
        errors.append(f"Profile contains unknown keys: {', '.join(extra)}.")

    if profile.get("schema_version") != 1:
        errors.append("Profile schema_version must be 1.")

    slug = profile.get("project_slug")
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        errors.append("Profile project_slug must be lowercase kebab-case (1..85 chars).")

    visibility = profile.get("visibility")
    if visibility not in VISIBILITIES:
        errors.append(f"Profile visibility must be one of {sorted(VISIBILITIES)}.")
    elif public_repo and visibility != "public_safe":
        errors.append("Public repository profile must declare visibility='public_safe'.")

    reviewed_date = _parse_iso_date(profile.get("reviewed_at"))
    next_review_date = _parse_iso_date(profile.get("next_review"))
    if reviewed_date is None:
        errors.append("Profile reviewed_at must be a valid YYYY-MM-DD date.")
    if next_review_date is None:
        errors.append("Profile next_review must be a valid YYYY-MM-DD date.")
    if reviewed_date and next_review_date and next_review_date < reviewed_date:
        errors.append("Profile next_review must not precede reviewed_at.")
    ref_today = today or dt.date.today()
    if next_review_date and next_review_date < ref_today:
        warnings.append(f"stale: next_review ({next_review_date.isoformat()}) is in the past.")

    audit_ref = profile.get("last_audit_ref")
    if audit_ref is not None:
        if not isinstance(audit_ref, str) or not AUDIT_REF_RE.match(audit_ref) or ".." in audit_ref:
            errors.append("Profile last_audit_ref must be a relative path under shipglows_data/workflow/audits/*.md.")

    # Sources
    allowed_sources = set(catalog["source_families"])
    sources = profile.get("sources")
    if not isinstance(sources, dict) or set(sources.keys()) != {"enabled", "ignored"}:
        errors.append("Profile sources must be an object with exact keys 'enabled' and 'ignored'.")
    else:
        enabled_s = sources.get("enabled")
        ignored_s = sources.get("ignored")
        if not isinstance(enabled_s, list) or not enabled_s:
            errors.append("Profile sources.enabled must be a non-empty list.")
        if not isinstance(ignored_s, list):
            errors.append("Profile sources.ignored must be a list.")
        if isinstance(enabled_s, list) and isinstance(ignored_s, list):
            if len(set(enabled_s)) != len(enabled_s):
                errors.append("Profile sources.enabled contains duplicates.")
            if len(set(ignored_s)) != len(ignored_s):
                errors.append("Profile sources.ignored contains duplicates.")
            unknown_s = (set(enabled_s) | set(ignored_s)) - allowed_sources
            if unknown_s:
                errors.append(f"Profile sources contains unknown families: {', '.join(sorted(unknown_s))}.")
            overlap_s = set(enabled_s) & set(ignored_s)
            if overlap_s:
                errors.append(f"Profile sources cannot be both enabled and ignored: {', '.join(sorted(overlap_s))}.")

    # Maturity
    expected_dims = set(catalog["maturity_dimensions"])
    allowed_levels = set(catalog["maturity_levels"])
    maturity = profile.get("maturity")
    if not isinstance(maturity, dict) or set(maturity.keys()) != expected_dims:
        errors.append(f"Profile maturity must declare exact dimensions: {', '.join(sorted(expected_dims))}.")
    else:
        for dim, level in maturity.items():
            if level not in allowed_levels:
                errors.append(f"Profile maturity.{dim} has invalid level '{level}'.")

    # Scoring weights (Level 3 composite scoring)
    expected_weights = {d["id"] for d in catalog["scoring_dimensions"]}
    weights = profile.get("scoring_weights")
    if not isinstance(weights, dict) or set(weights.keys()) != expected_weights:
        errors.append(f"Profile scoring_weights must declare exact dimensions: {', '.join(sorted(expected_weights))}.")
    else:
        for wkey, wval in weights.items():
            if not _is_num(wval) or not (0.0 <= float(wval) <= 3.0):
                errors.append(f"Profile scoring_weights.{wkey} must be a number in [0, 3].")

    limits = catalog["limits"]
    max_focus = limits["max_focus_themes"]
    max_deprio = limits["max_deprioritized_themes"]
    max_actions = limits["max_active_actions_per_project"]
    max_custom = limits["max_custom_actions_per_project"]
    max_override_chars = limits["max_action_context_override_chars"]
    max_crit_chars = limits["max_criteria_chars"]

    # Focus themes
    focus_themes = profile.get("focus_themes")
    focus_ids: set[str] = set()
    if not isinstance(focus_themes, list) or not (1 <= len(focus_themes) <= max_focus):
        errors.append(f"Profile focus_themes must contain 1 to {max_focus} items.")
    else:
        for idx, theme in enumerate(focus_themes):
            if not isinstance(theme, dict) or set(theme.keys()) != {"id", "label", "why_now", "priority"}:
                errors.append(f"focus_themes[{idx}] must have exact keys id, label, why_now, priority.")
                continue
            tid = theme["id"]
            if not isinstance(tid, str) or not THEME_ID_RE.match(tid):
                errors.append(f"focus_themes[{idx}].id is invalid.")
            elif tid in focus_ids:
                errors.append(f"Duplicate focus_themes id '{tid}'.")
            else:
                focus_ids.add(tid)
            if not isinstance(theme["label"], str) or not (2 <= len(theme["label"]) <= 100):
                errors.append(f"focus_themes[{idx}].label must be 2..100 chars.")
            if not isinstance(theme["why_now"], str) or not (5 <= len(theme["why_now"]) <= 240):
                errors.append(f"focus_themes[{idx}].why_now must be 5..240 chars.")
            if theme["priority"] not in THEME_PRIORITIES:
                errors.append(f"focus_themes[{idx}].priority must be 'high' or 'medium'.")

    # Deprioritized themes
    deprio_themes = profile.get("deprioritized_themes")
    deprio_ids: set[str] = set()
    if not isinstance(deprio_themes, list) or len(deprio_themes) > max_deprio:
        errors.append(f"Profile deprioritized_themes must be a list of at most {max_deprio} items.")
    else:
        for idx, theme in enumerate(deprio_themes):
            if not isinstance(theme, dict) or set(theme.keys()) != {"id", "label", "reason"}:
                errors.append(f"deprioritized_themes[{idx}] must have exact keys id, label, reason.")
                continue
            tid = theme["id"]
            if not isinstance(tid, str) or not THEME_ID_RE.match(tid):
                errors.append(f"deprioritized_themes[{idx}].id is invalid.")
            elif tid in deprio_ids:
                errors.append(f"Duplicate deprioritized_themes id '{tid}'.")
            elif tid in focus_ids:
                errors.append(f"Theme id '{tid}' cannot be in both focus_themes and deprioritized_themes.")
            else:
                deprio_ids.add(tid)
            if not isinstance(theme["label"], str) or not (2 <= len(theme["label"]) <= 100):
                errors.append(f"deprioritized_themes[{idx}].label must be 2..100 chars.")
            if not isinstance(theme["reason"], str) or not (5 <= len(theme["reason"]) <= 240):
                errors.append(f"deprioritized_themes[{idx}].reason must be 5..240 chars.")

    # Core actions + custom actions + ceiling
    core_action_ids = {a["id"] for a in catalog["actions"]}
    enabled_core = profile.get("enabled_core_actions")
    enabled_core_set: set[str] = set()
    if not isinstance(enabled_core, list) or not enabled_core:
        errors.append("Profile enabled_core_actions must be a non-empty list.")
    else:
        for aid in enabled_core:
            if not isinstance(aid, str) or aid not in core_action_ids:
                errors.append(f"Unknown core action id '{aid}' in enabled_core_actions.")
            elif aid in enabled_core_set:
                errors.append(f"Duplicate core action id '{aid}' in enabled_core_actions.")
            else:
                enabled_core_set.add(aid)

    overrides = profile.get("action_context_overrides")
    if overrides is not None:
        if not isinstance(overrides, dict):
            errors.append("Profile action_context_overrides must be an object.")
        else:
            for okey, oval in overrides.items():
                if okey not in core_action_ids:
                    errors.append(f"Unknown core action '{okey}' in action_context_overrides.")
                elif okey not in enabled_core_set:
                    warnings.append(f"action_context_overrides.{okey} targets a disabled core action.")
                if not isinstance(oval, str) or not (5 <= len(oval) <= max_override_chars):
                    errors.append(f"action_context_overrides.{okey} must be 5..{max_override_chars} chars.")

    custom_actions = profile.get("custom_actions")
    custom_ids: set[str] = set()
    if not isinstance(custom_actions, list):
        errors.append("Profile custom_actions must be a list.")
    else:
        if len(custom_actions) > max_custom:
            errors.append(f"Profile custom_actions exceeds ceiling of {max_custom}.")
        expected_custom_keys = {"id", "label", "channel", "target_skill", "positive_criteria", "negative_criteria"}
        for idx, action in enumerate(custom_actions):
            if not isinstance(action, dict) or set(action.keys()) != expected_custom_keys:
                errors.append(f"custom_actions[{idx}] must have exact keys {sorted(expected_custom_keys)}.")
                continue
            cid = action["id"]
            if not isinstance(cid, str) or not CUSTOM_ID_RE.match(cid):
                errors.append(f"custom_actions[{idx}].id is invalid.")
            elif cid in core_action_ids:
                errors.append(f"custom_actions[{idx}].id '{cid}' collides with a core catalog action id.")
            elif cid in custom_ids:
                errors.append(f"Duplicate custom action id '{cid}'.")
            else:
                custom_ids.add(cid)
            if not isinstance(action["label"], str) or not (2 <= len(action["label"]) <= 100):
                errors.append(f"custom_actions[{idx}].label must be 2..100 chars.")
            if action["channel"] not in CHANNELS:
                errors.append(f"custom_actions[{idx}].channel must be one of {sorted(CHANNELS)}.")
            if not isinstance(action["target_skill"], str) or not SKILL_RE.match(action["target_skill"]):
                errors.append(f"custom_actions[{idx}].target_skill must match sg-*.")
            for ckey in ("positive_criteria", "negative_criteria"):
                cval = action[ckey]
                if not isinstance(cval, str) or not (10 <= len(cval) <= max_crit_chars):
                    errors.append(f"custom_actions[{idx}].{ckey} must be 10..{max_crit_chars} chars.")

    total_active = len(enabled_core_set) + len(custom_ids)
    if total_active > max_actions:
        errors.append(f"Total active actions ({total_active}) exceeds strict ceiling of {max_actions}.")
    elif total_active > limits["recommended_max_actions_per_project"]:
        warnings.append(
            f"Active actions ({total_active}) above recommended range "
            f"({limits['recommended_min_actions_per_project']}..{limits['recommended_max_actions_per_project']})."
        )

    return errors, warnings


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate ShipGlows Jev growth catalog and project profiles.")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG_PATH, help="Path to Core catalog JSON.")
    parser.add_argument("--profile", type=Path, default=None, help="Optional path to a project profile JSON.")
    parser.add_argument("--public-repo", action="store_true", help="Enforce public repository visibility rules.")
    args = parser.parse_args(argv)

    try:
        catalog = _load_json(args.catalog)
    except Exception as exc:
        print(f"ERROR: failed to read catalog {args.catalog}: {exc}", file=sys.stderr)
        return 1

    catalog_errors = validate_catalog(catalog)
    if catalog_errors:
        for err in catalog_errors:
            print(f"CATALOG ERROR: {err}", file=sys.stderr)
        return 1

    if args.profile is None:
        print(f"OK: catalog valid ({len(catalog['actions'])} core actions, {len(catalog['scoring_dimensions'])} scoring dimensions).")
        return 0

    try:
        profile = _load_json(args.profile)
    except Exception as exc:
        print(f"ERROR: failed to read profile {args.profile}: {exc}", file=sys.stderr)
        return 1

    profile_errors, profile_warnings = validate_profile(profile, catalog, public_repo=args.public_repo)
    for warn in profile_warnings:
        print(f"WARNING: {warn}")
    if profile_errors:
        for err in profile_errors:
            print(f"PROFILE ERROR: {err}", file=sys.stderr)
        return 1

    active_count = len(profile["enabled_core_actions"]) + len(profile["custom_actions"])
    print(f"OK: profile '{profile['project_slug']}' valid ({active_count} active actions).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
