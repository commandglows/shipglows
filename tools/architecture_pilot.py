"""Read-only pilot. Keep source references, never source text, in the registry."""
from collections import defaultdict
from pathlib import Path
import re
import subprocess

PILOT = ("beatglows", "commandglows", "contentglows")
IMPORT = re.compile(r"""^\s*(?:import|export)\s+['"]package:([a-z0-9_]+)/""", re.M)
WORD = re.compile(r"[a-z][a-z0-9_]{3,}")
IGNORE = set("class final const void return this true false required static override async build context widget child children string import package flutter material dart extends super null late state".split())


def sources(repo: Path):
    paths = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-z", "--", "app/lib/*.dart",
         "app/test/*.dart", "shipglows_data/technical/*.md", "shipglows_data/memory/*.md",
         "shipglows_data/workflow/specs/*.md", "shipglows_data/workflow/bugs/*.md"],
        capture_output=True, check=True, timeout=30,
    ).stdout.decode("utf-8").split("\0")
    for rel in sorted(paths):
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+", rel) or rel.endswith((".g.dart", ".freezed.dart")):
            continue
        # A nested home directory is ambiguous for portable registry readers.
        if "/home/" in rel or "/Users/" in rel:
            continue
        path = repo / rel
        if not path.is_file() or path.resolve() != path or path.stat().st_size > 512_000:
            continue
        yield rel, path.read_text(encoding="utf-8", errors="replace")


def declared_status(readme):
    match = re.search(
        r"^(?:# [^\n]+\((active|experimental|deprecated|archived)\)|"
        r"status: *(active|experimental|deprecated|archived)) *$",
        readme, re.I | re.M,
    )
    return (match[1] or match[2]).lower() if match else "unknown"


def enrich(root, registry):
    groups = defaultdict(list)
    projects = {p["slug"]: p for p in registry["projects"]}
    caps = registry["capabilities"]
    hints = {
        "shipglows_window": ["barre", "titre", "fenetre", "titlebar"],
        "shipglows_test_kit": ["tests", "widgets", "fixtures", "testkit"],
        "shipglows_audio": ["lecture", "playback", "enregistrement", "recording"],
    }
    for cap in caps:
        if cap["name"] in hints:
            cap["keywords"] = sorted(set(cap["keywords"]) | set(hints[cap["name"]]))
        if cap.get("engine_dir") and (cap["name"] in hints or set(PILOT).intersection(cap["used_by_projects"])):
            doc = root / cap["engine_dir"] / cap["path"] / "README.md"
            if doc.is_file() and doc.resolve() == doc and doc.is_relative_to(root):
                cap.setdefault("references", []).append(doc.relative_to(root).as_posix())
                with doc.open(encoding="utf-8-sig", errors="replace") as stream:
                    cap["lifecycle"] = declared_status(stream.read(1024))
    for slug in PILOT:
        if slug not in projects:
            continue
        by_name = {c["name"]: c for c in caps if c["id"] in projects[slug]["consumed_capabilities"]}
        mentions = re.compile(r"\b(?:shipglows_[a-z0-9_]+)\b")
        seen = set()
        for rel, text in sources(root / slug):
            is_doc = rel.endswith(".md")
            kind = rel.split("/")[1]
            names = mentions.findall(text) if is_doc else IMPORT.findall(text)
            for name in sorted(set(names) & by_name.keys()):
                if (kind, name) not in seen:
                    by_name[name].setdefault("references", []).append(f"{slug}/{rel}")
                    seen.add((kind, name))
            if not rel.startswith("app/lib/") or rel.endswith("/main.dart"):
                continue
            words = set(WORD.findall(text.lower())) - IGNORE
            if len(words) >= 20:
                groups[Path(rel).stem].append((slug, rel, words, set(names)))
    # Also compare differently named files that share uncommon identifiers.
    index = defaultdict(list)
    for rows in groups.values():
        for row in rows:
            for word in sorted(row[2]):
                if len(word) >= 10:
                    index[word].append(row)
    for word, rows in index.items():
        if 2 <= len(rows) <= 5:
            groups["~" + word] = rows
    radar = []
    compared = set()
    for feature, rows in groups.items():
        for i, (a, pa, wa, imports) in enumerate(rows):
            for b, pb, wb, other in rows[i+1:]:
                if a == b or (a, pa, b, pb) in compared:
                    continue
                compared.add((a, pa, b, pb))
                similarity = len(wa & wb) / len(wa | wb)
                renamed = feature.startswith("~")
                if similarity < (.72 if renamed else .12):
                    continue
                effort = "faible" if len(wa | wb) < 120 else "élevé"
                risk = "modéré" if similarity >= .5 else "élevé"
                shared = sorted(n for n in imports & other if n.startswith("shipglows_"))
                label = Path(pa).stem + " / " + Path(pb).stem if renamed else feature
                radar.append((round(100 * similarity), label, f"{a}/{pa}", f"{b}/{pb}", effort, risk, shared))
    registry["audit"]["reuse_candidates"] = [
        f"{name} · {score}% de vocabulaire commun · effort {effort} · risque {risk}\n{a}\n{b}"
        + ("\nDéjà partagé : " + ", ".join(shared) if shared else "")
        for score, name, a, b, effort, risk, shared in sorted(radar, reverse=True)
    ]
