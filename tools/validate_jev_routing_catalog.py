#!/usr/bin/env python3
"""Fail-closed validator for ShipGlows Core Jev Block 2 routing catalog.

Pure Python standard library only. Enforces strict schema keys, the four canonical
agent profiles (fast, browser, editorial, heavy), non-downgradeable safety floors,
human authority locks, and secret/provider-key isolation.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG_PATH = ROOT / "skills" / "references" / "jev-routing-catalog.v1.json"

ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,48}$")
SKILL_RE = re.compile(r"^sg-[a-z0-9-]+$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")

REQUIRED_PROFILES = frozenset({"fast", "browser", "editorial", "heavy"})
TIERS = frozenset({"lightweight", "workhorse", "sota"})
SAFE_FLOOR_TIERS = frozenset({"workhorse", "sota"})
EFFORTS = frozenset({"off", "low", "medium", "high"})
SAFE_FLOOR_EFFORTS = frozenset({"low", "medium", "high"})
ESCALATE_PROFILES = frozenset({"browser", "editorial", "heavy"})

CATALOG_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "catalog_version",
        "description",
        "forbidden_routing_keys",
        "agent_profiles",
        "safety_floors",
        "intent_routes",
    }
)

PROFILE_KEYS = frozenset({"id", "label", "default_tier", "default_effort", "description"})
SAFETY_FLOOR_KEYS = frozenset(
    {"id", "label", "min_tier", "min_effort", "escalate_profile", "preserve_human_gate", "description"}
)
ROUTE_KEYS = frozenset(
    {"id", "public_skill", "label", "default_profile", "min_tier", "min_effort", "authority_lock", "criteria"}
)

MANDATORY_FORBIDDEN_KEYS = frozenset(
    {"api_key", "secret", "token", "auto_approve", "bypass_approval", "skip_human_gate", "disable_guard"}
)

SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}\b", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\bdp\.st\.[A-Za-z0-9_-]{16,}\b"),
)


def _scan_forbidden_and_secrets(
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
                errors.append(f"Forbidden authority/provider key '{child_path}' is not allowed in Core routing catalog.")
            _scan_forbidden_and_secrets(value, forbidden_keys, child_path, errors)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _scan_forbidden_and_secrets(item, forbidden_keys, f"{path}[{idx}]", errors)
    elif isinstance(node, str):
        for pattern in SECRET_PATTERNS:
            if pattern.search(node):
                errors.append(f"Potential secret detected at '{path}'.")
                break


def validate_routing_catalog(data: Any) -> list[str]:
    """Validate the Block 2 routing catalog JSON. Returns a list of error strings."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Routing catalog root must be a JSON object."]

    missing = sorted(CATALOG_REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - CATALOG_REQUIRED_KEYS)
    if missing:
        errors.append(f"Routing catalog missing required keys: {', '.join(missing)}.")
    if extra:
        errors.append(f"Routing catalog contains unknown keys: {', '.join(extra)}.")

    if data.get("schema_version") != 1:
        errors.append("Routing catalog schema_version must be 1.")
    if not isinstance(data.get("catalog_version"), str) or not SEMVER_RE.match(data["catalog_version"]):
        errors.append("Routing catalog catalog_version must be semver (X.Y.Z).")
    if not isinstance(data.get("description"), str) or not (10 <= len(data["description"]) <= 400):
        errors.append("Routing catalog description must be a string between 10 and 400 chars.")

    raw_forbidden = data.get("forbidden_routing_keys")
    forbidden_keys = set(MANDATORY_FORBIDDEN_KEYS)
    if not isinstance(raw_forbidden, list) or len(raw_forbidden) == 0:
        errors.append("forbidden_routing_keys must be a non-empty list.")
    else:
        seen_forbidden: set[str] = set()
        for idx, key in enumerate(raw_forbidden):
            if not isinstance(key, str) or not ID_RE.match(key):
                errors.append(f"forbidden_routing_keys[{idx}] is invalid.")
            elif key in seen_forbidden:
                errors.append(f"Duplicate forbidden_routing_keys entry '{key}'.")
            else:
                seen_forbidden.add(key)
                forbidden_keys.add(key)
        missing_guard = sorted(MANDATORY_FORBIDDEN_KEYS - seen_forbidden)
        if missing_guard:
            errors.append(f"forbidden_routing_keys missing mandatory keys: {', '.join(missing_guard)}.")

    _scan_forbidden_and_secrets(data, frozenset(forbidden_keys), "", errors)

    profiles = data.get("agent_profiles")
    seen_profiles: set[str] = set()
    if not isinstance(profiles, list):
        errors.append("agent_profiles must be a list.")
    else:
        for idx, profile in enumerate(profiles):
            if not isinstance(profile, dict):
                errors.append(f"agent_profiles[{idx}] must be an object.")
                continue
            p_missing = sorted(PROFILE_KEYS - set(profile.keys()))
            p_extra = sorted(set(profile.keys()) - PROFILE_KEYS)
            if p_missing:
                errors.append(f"agent_profiles[{idx}] missing keys: {', '.join(p_missing)}.")
            if p_extra:
                errors.append(f"agent_profiles[{idx}] has unknown keys: {', '.join(p_extra)}.")
            pid = profile.get("id")
            if not isinstance(pid, str) or pid not in REQUIRED_PROFILES:
                errors.append(f"agent_profiles[{idx}].id must be one of {sorted(REQUIRED_PROFILES)}.")
            elif pid in seen_profiles:
                errors.append(f"Duplicate agent profile id '{pid}'.")
            else:
                seen_profiles.add(pid)
            if not isinstance(profile.get("label"), str) or not (2 <= len(profile["label"]) <= 60):
                errors.append(f"agent_profiles[{idx}].label must be 2..60 chars.")
            if profile.get("default_tier") not in TIERS:
                errors.append(f"agent_profiles[{idx}].default_tier is invalid.")
            if profile.get("default_effort") not in EFFORTS:
                errors.append(f"agent_profiles[{idx}].default_effort is invalid.")
            if not isinstance(profile.get("description"), str) or not (10 <= len(profile["description"]) <= 320):
                errors.append(f"agent_profiles[{idx}].description must be 10..320 chars.")
        if seen_profiles != REQUIRED_PROFILES:
            errors.append(f"agent_profiles must declare exactly {sorted(REQUIRED_PROFILES)}.")

    floors = data.get("safety_floors")
    seen_floors: set[str] = set()
    if not isinstance(floors, list) or not (1 <= len(floors) <= 12):
        errors.append("safety_floors must be a list of 1..12 items.")
    else:
        for idx, floor in enumerate(floors):
            if not isinstance(floor, dict):
                errors.append(f"safety_floors[{idx}] must be an object.")
                continue
            f_missing = sorted(SAFETY_FLOOR_KEYS - set(floor.keys()))
            f_extra = sorted(set(floor.keys()) - SAFETY_FLOOR_KEYS)
            if f_missing:
                errors.append(f"safety_floors[{idx}] missing keys: {', '.join(f_missing)}.")
            if f_extra:
                errors.append(f"safety_floors[{idx}] has unknown keys: {', '.join(f_extra)}.")
            fid = floor.get("id")
            if not isinstance(fid, str) or not ID_RE.match(fid):
                errors.append(f"safety_floors[{idx}].id is invalid.")
            elif fid in seen_floors:
                errors.append(f"Duplicate safety_floors id '{fid}'.")
            else:
                seen_floors.add(fid)
            if not isinstance(floor.get("label"), str) or not (2 <= len(floor["label"]) <= 100):
                errors.append(f"safety_floors[{idx}].label must be 2..100 chars.")
            if floor.get("min_tier") not in SAFE_FLOOR_TIERS:
                errors.append(f"safety_floors[{idx}].min_tier cannot be lightweight.")
            if floor.get("min_effort") not in SAFE_FLOOR_EFFORTS:
                errors.append(f"safety_floors[{idx}].min_effort cannot be off.")
            if floor.get("escalate_profile") not in ESCALATE_PROFILES:
                errors.append(f"safety_floors[{idx}].escalate_profile cannot be fast.")
            if floor.get("preserve_human_gate") is not True:
                errors.append(f"safety_floors[{idx}].preserve_human_gate must be true.")
            if not isinstance(floor.get("description"), str) or not (10 <= len(floor["description"]) <= 320):
                errors.append(f"safety_floors[{idx}].description must be 10..320 chars.")

    routes = data.get("intent_routes")
    seen_routes: set[str] = set()
    seen_skills: set[str] = set()
    if not isinstance(routes, list) or not (1 <= len(routes) <= 20):
        errors.append("intent_routes must be a list of 1..20 items.")
    else:
        for idx, route in enumerate(routes):
            if not isinstance(route, dict):
                errors.append(f"intent_routes[{idx}] must be an object.")
                continue
            r_missing = sorted(ROUTE_KEYS - set(route.keys()))
            r_extra = sorted(set(route.keys()) - ROUTE_KEYS)
            if r_missing:
                errors.append(f"intent_routes[{idx}] missing keys: {', '.join(r_missing)}.")
            if r_extra:
                errors.append(f"intent_routes[{idx}] has unknown keys: {', '.join(r_extra)}.")
            rid = route.get("id")
            if not isinstance(rid, str) or not ID_RE.match(rid):
                errors.append(f"intent_routes[{idx}].id is invalid.")
            elif rid in seen_routes:
                errors.append(f"Duplicate intent_routes id '{rid}'.")
            else:
                seen_routes.add(rid)
            skill = route.get("public_skill")
            if skill is not None:
                if not isinstance(skill, str) or not SKILL_RE.match(skill):
                    errors.append(f"intent_routes[{idx}].public_skill must be null or sg-<name>.")
                elif skill in seen_skills:
                    errors.append(f"Duplicate public_skill '{skill}' in intent_routes.")
                else:
                    seen_skills.add(skill)
            if not isinstance(route.get("label"), str) or not (2 <= len(route["label"]) <= 80):
                errors.append(f"intent_routes[{idx}].label must be 2..80 chars.")
            if route.get("default_profile") not in REQUIRED_PROFILES:
                errors.append(f"intent_routes[{idx}].default_profile is invalid.")
            if route.get("min_tier") not in TIERS:
                errors.append(f"intent_routes[{idx}].min_tier is invalid.")
            if route.get("min_effort") not in EFFORTS:
                errors.append(f"intent_routes[{idx}].min_effort is invalid.")
            if not isinstance(route.get("authority_lock"), bool):
                errors.append(f"intent_routes[{idx}].authority_lock must be boolean.")
            if not isinstance(route.get("criteria"), str) or not (10 <= len(route["criteria"]) <= 320):
                errors.append(f"intent_routes[{idx}].criteria must be 10..320 chars.")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate ShipGlows Core Jev Block 2 routing catalog.")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG_PATH, help="Path to routing catalog JSON.")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.catalog.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [f"Cannot load catalog: {exc}"]}, ensure_ascii=False))
        return 1

    errors = validate_routing_catalog(data)
    print(json.dumps({"valid": len(errors) == 0, "errors": errors}, ensure_ascii=False))
    return 0 if len(errors) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
