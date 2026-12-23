#!/usr/bin/env python3
"""Create a bounded, explainable task-context capsule from a derived graph."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Iterable

if __package__:
    from .context_receipt import validate_read_receipt
    from .semantic_rank import rank_texts
    from .zone_memory import ZoneMemoryError, load_zone_memory, matches_glob, normalize_rel_path
else:
    from context_receipt import validate_read_receipt
    from semantic_rank import rank_texts
    from zone_memory import ZoneMemoryError, load_zone_memory, matches_glob, normalize_rel_path


SCHEMA_VERSION = "shipglows.context-capsule/v1"
TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_./:-]{2,}")
STOP_WORDS = {
    "and", "avec", "dans", "des", "for", "from", "les", "pour", "that", "the", "this", "une", "with",
}


def _task_fingerprint(task: str) -> str:
    return hashlib.sha256(task.encode("utf-8")).hexdigest()[:16]


def _task_terms(task: str) -> list[str]:
    return sorted({token.casefold() for token in TOKEN_RE.findall(task) if token.casefold() not in STOP_WORDS})[:24]


def _matches(node: dict[str, Any], term: str) -> bool:
    values = (str(node.get("id", "")), str(node.get("name", "")), str(node.get("path", "")))
    return any(term in value.casefold() for value in values)


def rank_context(
    graph: dict[str, Any], task: str, explicit_seeds: Iterable[str] = (), *, max_items: int = 40, max_depth: int = 2
) -> dict[str, Any]:
    nodes = {node["id"]: node for node in graph.get("nodes", [])}
    for path in graph.get("fallback_files", []):
        node_id = f"fallback-file:{path}"
        nodes[node_id] = {"id": node_id, "kind": "fallback_file", "name": Path(path).name, "path": path}
    reasons: dict[str, set[str]] = defaultdict(set)
    scores: dict[str, int] = defaultdict(int)
    missing: list[str] = []
    seed_ids: set[str] = set()
    for seed in dict.fromkeys(explicit_seeds):
        matches = {node_id for node_id, node in nodes.items() if _matches(node, seed.casefold())}
        if not matches:
            missing.append(seed)
        for node_id in matches:
            seed_ids.add(node_id)
            fallback = nodes[node_id].get("kind") == "fallback_file"
            reasons[node_id].add("targeted_filename_fallback" if fallback else "explicit_seed")
            scores[node_id] += 60 if fallback else 100
    for term in _task_terms(task):
        for node_id, node in nodes.items():
            if _matches(node, term):
                seed_ids.add(node_id)
                fallback = node.get("kind") == "fallback_file"
                reasons[node_id].add("targeted_filename_fallback" if fallback else "task_term")
                scores[node_id] += 15 if fallback else 20
    adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for edge in graph.get("edges", []):
        adjacency[edge["source"]].append((edge["target"], edge["kind"]))
        adjacency[edge["target"]].append((edge["source"], edge["kind"]))
    queue = deque((node_id, 0) for node_id in sorted(seed_ids))
    best_depth = {node_id: 0 for node_id in seed_ids}
    while queue:
        node_id, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for neighbor, edge_kind in sorted(adjacency[node_id]):
            next_depth = depth + 1
            if neighbor not in nodes:
                continue
            reasons[neighbor].add(f"graph_edge:{edge_kind}:depth_{next_depth}")
            scores[neighbor] += max(1, 10 - next_depth)
            if neighbor not in best_depth or next_depth < best_depth[neighbor]:
                best_depth[neighbor] = next_depth
                queue.append((neighbor, next_depth))
    ranked = sorted(reasons, key=lambda node_id: (-scores[node_id], node_id))
    selected = ranked[:max_items]
    return {
        "items": [
            {"node": nodes[node_id], "score": scores[node_id], "reasons": sorted(reasons[node_id])}
            for node_id in selected
        ],
        "missing_seeds": missing,
        "candidate_count": len(ranked),
        "truncated": len(ranked) > len(selected),
        "withheld_paths": _withheld_paths(nodes, ranked, selected),
    }


def _withheld_paths(nodes: dict[str, Any], ranked: list[str], selected: list[str]) -> list[str]:
    chosen = {nodes[node_id].get("path") for node_id in selected}
    withheld: list[str] = []
    for node_id in ranked:
        if node_id in selected:
            continue
        path = nodes[node_id].get("path")
        if path and path not in chosen and path not in withheld:
            withheld.append(path)
    return withheld


def _read_receipt(
    ranked: dict[str, Any],
    evidence: list[dict[str, Any]],
    gaps: list[dict[str, Any]],
    extra_served_pointers: Iterable[str] = (),
) -> dict[str, Any]:
    served: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in evidence:
        pointer = item.get("path")
        if not isinstance(pointer, str) or pointer in seen:
            continue
        seen.add(pointer)
        served.append({"pointer": pointer, "state": "evidence_backed", "reason": "selected"})
    for pointer in extra_served_pointers:
        if not isinstance(pointer, str) or not pointer or pointer in seen:
            continue
        seen.add(pointer)
        served.append({"pointer": pointer, "state": "evidence_backed", "reason": "selected"})
    withheld: list[dict[str, str]] = []
    for pointer in ranked.get("withheld_paths", []):
        if pointer in seen:
            continue
        seen.add(pointer)
        withheld.append({"pointer": pointer, "reason": "not_needed"})
    for gap in gaps:
        if gap.get("kind") == "missing_seed":
            withheld.append({"pointer": f"seed:{gap['seed_fingerprint']}", "reason": "absent"})
    return {"served": served, "withheld": withheld, "verdict": "context_partial"}


def _match_zone_memories(
    zone_memories: Iterable[Any], evidence_paths: list[str], task: str = ""
) -> list[dict[str, Any]]:
    normalized_paths = sorted({normalize_rel_path(p) for p in evidence_paths if isinstance(p, str) and normalize_rel_path(p)})
    selected: list[dict[str, Any]] = []
    for raw in zone_memories:
        item = raw.to_dict() if hasattr(raw, "to_dict") else dict(raw)
        if item.get("status", "active") != "active":
            continue
        touches = [str(t) for t in (item.get("touches") or []) if isinstance(t, str) and t.strip()]
        hits: list[str] = []
        for pattern in touches:
            try:
                if pattern.strip() == "*":
                    hits.append("*")
                elif any(matches_glob(pattern, target) for target in normalized_paths):
                    hits.append(pattern)
            except ZoneMemoryError:
                continue
        if not hits:
            continue
        selected.append(
            {
                "id": str(item.get("id", "")),
                "title": str(item.get("title", "")),
                "severity": str(item.get("severity", "guidance")),
                "source_path": str(item.get("source_path") or f"shipglows_data/memory/{item.get('id', '')}.md"),
                "matched_patterns": sorted(set(hits)),
                "decided": list(item.get("decided") or [])[:5],
                "ruled_out": list(item.get("ruled_out") or [])[:5],
                "watch_out": list(item.get("watch_out") or [])[:5],
            }
        )
    if task and len(selected) > 1:
        scores = rank_texts(task, [m["title"] + " " + " ".join(m["decided"]) for m in selected])
        for item, score in zip(selected, scores):
            item["relevance"] = score
    selected.sort(key=lambda entry: (entry["severity"] != "blocking", -entry.get("relevance", 0), entry["id"]))
    return selected[:16]


def build_capsule(
    graph: dict[str, Any],
    *,
    task: str,
    accepted_outcome: str,
    explicit_seeds: Iterable[str] = (),
    max_items: int = 40,
    zone_memories: Iterable[Any] = (),
) -> dict[str, Any]:
    explicit_seeds = tuple(explicit_seeds)
    ranked = rank_context(graph, task, explicit_seeds, max_items=max_items)
    repository = graph.get("repository", {})
    evidence = []
    for item in ranked["items"]:
        node = item["node"]
        evidence.append(
            {
                "kind": node.get("kind"),
                "pointer": node.get("id"),
                "path": node.get("path"),
                "line": node.get("line"),
                "authority": "derived_discovery",
                "certainty": "evidence_backed",
                "freshness": "current_index",
                "score": item["score"],
                "reasons": item["reasons"],
            }
        )
    gaps = [
        {"kind": "missing_seed", "seed_fingerprint": _task_fingerprint(seed), "state": "unknown", "fallback": "targeted_canonical_retrieval"}
        for seed in ranked["missing_seeds"]
    ]
    if ranked["truncated"]:
        gaps.append({"kind": "truncation", "state": "unknown", "fallback": "narrow_seeds_or_targeted_retrieval"})
    unsupported = graph.get("language_coverage", {}).get("unsupported", {})
    if unsupported:
        gaps.append(
            {
                "kind": "unsupported_languages",
                "languages": sorted(unsupported),
                "file_count": sum(int(count) for count in unsupported.values()),
                "state": "unknown",
                "fallback": "targeted_canonical_retrieval",
            }
        )
    evidence_paths = [str(item["path"]) for item in evidence if item.get("path")]
    # A planned file can be subject to a rule before it exists in the graph.
    evidence_paths.extend(seed[5:] for seed in explicit_seeds if seed.startswith("file:"))
    matched_memories = _match_zone_memories(zone_memories, evidence_paths, task)
    constraints = ["canonical_truth_outranks_derived_context", "context_never_authorizes_mutation"]
    for memory in matched_memories:
        if memory["severity"] == "blocking" and memory["id"]:
            tag = f"blocking_invariant:{memory['id']}"
            if tag not in constraints:
                constraints.append(tag)
    capsule: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "target": {
            "project": graph.get("project_root_name"),
            "branch": repository.get("branch"),
            "head": repository.get("head"),
            "worktree_id": repository.get("worktree_id"),
            "work_item": _task_fingerprint(task),
        },
        "accepted_outcome": accepted_outcome,
        "qualified_truth": [],
        "constraints": constraints,
        "evidence": evidence,
        "gaps": gaps,
        "bounds": {"max_items": max_items, "candidate_count": ranked["candidate_count"], "truncated": ranked["truncated"]},
        "next_action": "revalidate decision-changing evidence against canonical sources",
        "read_receipt": _read_receipt(
            ranked,
            evidence,
            gaps,
            extra_served_pointers=[m["source_path"] for m in matched_memories],
        ),
    }
    if matched_memories:
        capsule["zone_memory"] = matched_memories
    validate_read_receipt(capsule)
    return capsule


def evaluate_selection(capsule: dict[str, Any], *, expected_paths: Iterable[str]) -> dict[str, Any]:
    expected = set(expected_paths)
    selected = {item.get("path") for item in capsule.get("evidence", []) if item.get("path")}
    hits = len(expected & selected)
    return {
        "schema_version": "shipglows.context-evaluation/v1",
        "expected_count": len(expected),
        "selected_count": len(selected),
        "relevant_count": hits,
        "miss_count": len(expected) - hits,
        "noise_count": len(selected - expected),
        "recall": 1.0 if not expected else round(hits / len(expected), 6),
        "truncated": bool(capsule.get("bounds", {}).get("truncated")),
        "fallback_count": len(capsule.get("gaps", [])),
    }


def write_evaluation(path: Path, evaluation: dict[str, Any]) -> None:
    allowed = {
        "schema_version", "expected_count", "selected_count", "relevant_count", "miss_count",
        "noise_count", "recall", "truncated", "fallback_count",
    }
    if set(evaluation) - allowed:
        raise ValueError("evaluation contains non-aggregate fields")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(evaluation, indent=2, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, help="Attach active rules from the selected project")
    parser.add_argument("--task", required=True)
    parser.add_argument("--accepted-outcome", required=True)
    parser.add_argument("--seed", action="append", default=[])
    parser.add_argument("--max-items", type=int, default=40)
    parser.add_argument("--expected-path", action="append", default=[])
    parser.add_argument("--evaluation-output", type=Path)
    args = parser.parse_args()
    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    capsule = build_capsule(graph, task=args.task, accepted_outcome=args.accepted_outcome, explicit_seeds=args.seed, max_items=args.max_items,
                            zone_memories=load_zone_memory(args.project_root)[0] if args.project_root else ())
    print(json.dumps(capsule, indent=2, ensure_ascii=False))
    if args.evaluation_output:
        write_evaluation(args.evaluation_output, evaluate_selection(capsule, expected_paths=args.expected_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
