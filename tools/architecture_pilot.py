"""Portfolio architecture radar. Keep source references, never source text, in the registry."""
from collections import defaultdict
from itertools import combinations
import hashlib
import json
from pathlib import Path
import re
import subprocess
import stat

from tools import sync_semantic_rank as ranker

EXCLUDED = {"private", "tools", "archives", "engines", "shipglows-private", "dotfiles"}
SURFACES = {"app", "src", "web", "site", "packages", "lib", "runner", "backend",
            "lab", "obsidian", "ext", "extension", "convex", "api", "cli", "tools"}
SKIP = {"node_modules", "vendor", "third_party", "generated", "_generated", "dist", "build", "fixtures", "coverage", "__snapshots__"}
DOCS = ("shipglows_data/technical/", "shipglows_data/memory/",
        "shipglows_data/workflow/specs/", "shipglows_data/workflow/bugs/")
WEB_IMPORT = re.compile(r"""(?:from\s+|import\s*(?:\(\s*)?|require\(\s*)['"](@shipglows/[\w.-]+)""")
IMPORT = re.compile(r"""^\s*(?:import|export)\s+['"]package:([a-z0-9_]+)/""", re.M)
# Ignore literals and comments when matching executable identifiers.
NON_CODE = re.compile(r"""//[^\n]*|/\*.*?\*/|'{3}.*?'{3}|"{3}.*?"{3}|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*" """.strip(), re.S)
CALL = re.compile(r"\b([A-Za-z_]\w*)\s*(?:<[\w ,?]+>)?\(")
PUBLIC_CLASS = re.compile(r"\bclass\s+([A-Z]\w{4,})\b")
GENERIC = set("paint shouldRepaint build watch read listen write update dispose initState setState if for while switch catch map where toList add remove copyWith notifyListeners toString print debugPrint".split())


def signature(text):
    code = NON_CODE.sub(" ", text)
    calls = [name for name in CALL.findall(code)
             if len(name) >= 5 and name[0].islower() and name not in GENERIC]
    return set(zip(calls, calls[1:], calls[2:]))


def suggest(rows, reviewed, contracts=None, fingerprints=None):
    # Index ordered call triples across files, independent of file or class names.
    index = defaultdict(list)
    for path, (windows, _) in rows.items():
        for triple in windows:
            index[triple].append(path)
    fingerprints = fingerprints or {}
    contracts = contracts or {}
    for path, names in contracts.items():
        for name in names:
            index[name].append(path)
    pairs = set()
    for paths in index.values():
        if 2 <= len(paths) <= 8:
            pairs.update(combinations(sorted(paths), 2))
    hits = []
    for a, b in sorted(pairs):
        if a.split("/")[0] == b.split("/")[0] or (a, b) in reviewed:
            continue
        left, imports = rows[a]
        right, other = rows[b]
        common = left & right
        count = len(set().union(*common))
        coverage = len(common) / max(1, min(len(left), len(right)))
        shared = sorted(n for n in imports & other if n.startswith("shipglows_"))
        classes = contracts.get(a, set()) & contracts.get(b, set())
        if count >= 5 and len(common) >= 3 and coverage >= .35:
            reason = f"{count} appels distincts · {len(common)} séquences communes de trois appels"
        elif shared and len(classes) >= 2:
            reason = f"{len(classes)} classes publiques de même nom et une dépendance commune"
        else:
            continue
        identical = a in fingerprints and fingerprints[a] == fingerprints.get(b)
        if identical:
            reason = "Texte identique · fins de ligne normalisées"
        label = f"{reason}\n{a}\n{b}"
        if shared:
            label += "\nDéjà partagé · " + ", ".join(shared)
        hits.append(((identical, len(common)), label))
    return [label for _, label in sorted(hits, reverse=True)]


def apply_decisions(registry, decisions, fingerprints):
    reviewed = set()
    alerts = []
    for record in decisions:
        evidence = record["evidence"]
        pair = tuple(sorted(evidence))
        consumers = {path.split("/")[0] for path in pair}
        if "projects" in registry and not consumers.issubset({p["slug"] for p in registry["projects"]}):
            continue
        matches = [cap for cap in registry["capabilities"] if cap["name"] == record["package"]
                   and consumers.issubset(cap.get("used_by_projects", []))]
        if len(matches) != 1:
            alerts.append(f"À réexaminer · {record['package']} · dépendance absente ou ambiguë")
            continue
        cap = matches[0]
        changed = [path for path in pair if fingerprints.get(path) != evidence[path]]
        status = "À réexaminer" if changed else "Décision architecturale"
        if changed:
            alerts.append(f"{status} · {cap['name']}\nSources modifiées ou absentes\n" + "\n".join(changed))
        else:
            reviewed.add(pair)
        note = (f"{status} · {record['date']}\n{record['choice']}\n{record['why']}\n"
                f"{record['review']}\n" + "\n".join(pair))
        cap.setdefault("decisions", []).append(note)
    return reviewed, alerts


def sources(repo: Path):
    paths = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-z"],
        capture_output=True, check=True, timeout=30,
    ).stdout.decode("utf-8").split("\0")
    parents = {}
    for rel in sorted(paths):
        if not re.fullmatch(r"[a-zA-Z0-9_./@\[\]()-]+", rel) or rel.endswith((".g.dart", ".freezed.dart")):
            continue
        parts = rel.split("/")
        if SKIP.intersection(parts) or rel.endswith((".min.js", ".d.ts", ".generated.ts")):
            continue
        if rel.endswith(".md"):
            if not rel.startswith(DOCS):
                continue
        elif (len(parts) > 1 and parts[0] not in SURFACES) or Path(rel).suffix.lower() not in {
            ".dart", ".ts", ".tsx", ".js", ".jsx", ".vue", ".astro", ".py", ".mjs", ".svelte"
        }:
            continue
        # A nested home directory is ambiguous for portable registry readers.
        if "/home/" in rel or "/Users/" in rel:
            continue
        path = repo / rel
        if path.parent not in parents:
            parents[path.parent] = path.parent.resolve() == path.parent
        if not parents[path.parent]:
            continue
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_size > 512_000 or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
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
    rows = {}
    contracts = {}
    decisions = json.loads(Path(__file__).with_name("architecture_decisions.json").read_text(encoding="utf-8"))
    tracked = {path for record in decisions for path in record["evidence"]}
    fingerprints = {}
    projects = {p["slug"]: p for p in registry["projects"]}
    caps = registry["capabilities"]
    hints = {
        "shipglows_window": ["barre", "titre", "fenetre", "titlebar"],
        "shipglows_test_kit": ["tests", "widgets", "fixtures", "testkit"],
        "shipglows_audio": ["lecture", "playback", "enregistrement", "recording"],
    }
    eligible = {slug for slug, project in projects.items()
             if slug.lower() not in EXCLUDED and project.get("type", "app") not in {"tool", "engine", "archive", "private"}}
    for cap in caps:
        if cap["name"] in hints:
            cap["keywords"] = sorted(set(cap["keywords"]) | set(hints[cap["name"]]))
        if cap.get("engine_dir") and (cap["name"] in hints or eligible.intersection(cap["used_by_projects"])):
            doc = root / cap["engine_dir"] / cap["path"] / "README.md"
            if doc.is_file() and doc.resolve() == doc and doc.is_relative_to(root):
                cap.setdefault("references", []).append(doc.relative_to(root).as_posix())
                with doc.open(encoding="utf-8-sig", errors="replace") as stream:
                    cap["lifecycle"] = declared_status(stream.read(1024))
    coverage = []
    distribution = {}
    for slug in sorted(eligible):
        by_name = {c["name"]: c for c in caps if c["id"] in projects[slug]["consumed_capabilities"]}
        mentions = re.compile(r"(?:\bshipglows_[a-z0-9_]+|@shipglows/[\w.-]+)\b")
        seen = set()
        scanned = examples = 0
        for rel, text in sources(root / projects[slug].get("repo_dir", slug)):
            is_doc = rel.endswith(".md")
            test = bool({"test", "tests", "__tests__", "integration_test"}.intersection(rel.split("/"))
                        or re.search(r"(?:_test|\.test|\.spec)\.", rel))
            kind = rel.split("/")[1] if is_doc else ("test" if test else rel.split("/")[0])
            names = mentions.findall(text) if is_doc else IMPORT.findall(text) + WEB_IMPORT.findall(text)
            for name in sorted(set(names) & by_name.keys()):
                if (kind, name) not in seen:
                    by_name[name].setdefault("references", []).append(f"{slug}/{rel}")
                    seen.add((kind, name))
            if is_doc or test:
                examples += 1
                continue
            scanned += 1
            path = f"{slug}/{rel}"
            if path in (ranker.SOURCE, ranker.COPY):
                distribution[path] = text
            if path in tracked:
                fingerprints[path] = hashlib.sha256(text.encode()).hexdigest()
            windows = signature(text)
            classes = set(PUBLIC_CLASS.findall(NON_CODE.sub(" ", text)))
            if len(classes) >= 2:
                contracts[path] = classes
            if len(windows) >= 3 or path in contracts:
                rows[path] = windows, set(names)
                fingerprints[path] = hashlib.sha256(text.encode()).hexdigest()
        coverage.append(f"{slug} · {scanned} sources · {examples} tests et documents")
    reviewed, alerts = apply_decisions(registry, decisions, fingerprints)
    if ranker.SOURCE in distribution and "contentglows" in eligible:
        if distribution.get(ranker.COPY) == ranker.HEADER + distribution[ranker.SOURCE]:
            reviewed.add(tuple(sorted((ranker.SOURCE, ranker.COPY))))
        else:
            alerts.append(f"À réexaminer · copie du classement sémantique divergente ou absente\n{ranker.SOURCE}\n{ranker.COPY}")
    registry["audit"]["reuse_candidates"] = alerts + suggest(rows, reviewed, contracts, fingerprints)
    registry["audit"]["architecture_coverage"] = coverage
