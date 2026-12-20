"""Read active project memory without opening private conversations or persisting queries."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

if __package__:
    from .semantic_rank import rank_texts, _model
    from .zone_memory import load_zone_memory, match_zone_memory, validate_touch_pattern
else:
    from semantic_rank import rank_texts, _model
    from zone_memory import load_zone_memory, match_zone_memory, validate_touch_pattern


def ranked_rules(entries, query, paths):
    active = [e for e in entries if e.status == "active"]
    hits = {m["entry"].id: m["matched_patterns"] for m in match_zone_memory(active, paths)}
    # A query may discover a rule before a file is known. Explicit paths narrow its scope.
    candidates = [e for e in active if not paths or e.id in hits]
    texts = [f"{e.id} {e.title} {' '.join(e.decided)[:900]}" for e in candidates]
    scores = rank_texts(query, texts)
    titles = rank_texts(query, [e.title for e in candidates])
    scores = [max(a, b) for a, b in zip(scores, titles)]
    results = []
    for entry, score in zip(candidates, scores):
        patterns = hits.get(entry.id, [])
        mandatory = bool(patterns) and entry.severity == "blocking"
        exact = entry.id in re.findall(r"[a-z0-9-]+", query.lower())
        if exact:
            score = 1.0
        if not mandatory and score < 0.35:
            continue
        results.append({
            "id": entry.id, "title": entry.title, "severity": entry.severity,
            "source_path": entry.source_path, "matched_patterns": patterns,
            "decided": [line[:300] for line in entry.decided[:2]],
            "has_source": bool(entry.source_conversation and entry.source_message),
            "score": score, "reason": "invariant" if mandatory else "id" if exact else "relevance",
        })
    return sorted(results, key=lambda x: (x["reason"] != "invariant", -x["score"], x["id"]))


def search_memory(root: Path, query: str, paths: list[str] | None = None) -> dict:
    if not isinstance(query, str) or not query.strip() or len(query) > 2000:
        raise ValueError("Expected a query of 1 to 2000 characters")
    if paths is not None and (not isinstance(paths, list) or len(paths) > 64):
        raise ValueError("Expected up to 64 relative paths")
    scope = [validate_touch_pattern(p) for p in paths or []]
    entries, diagnostics = load_zone_memory(root)
    results = ranked_rules(entries, query, scope)
    return {
        "mode": "hybrid" if _model() else "lexical", "matches": results[:8],
        "truncated": len(results) > 8, "skipped": len(diagnostics),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--query", required=True)
    parser.add_argument("--path", action="append", default=[])
    args = parser.parse_args()
    print(json.dumps(search_memory(args.project_root, args.query, args.path)))


if __name__ == "__main__":
    main()
