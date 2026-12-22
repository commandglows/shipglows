#!/usr/bin/env python3
"""Read-only validator of the Atlas product decision chain (goal -> need -> journey -> moment -> capability -> Atlas -> spec -> proof).

The tool never rewrites a business/product/spec/proof/Atlas input. It writes nothing unless
--index-output names a derived, disposable index outside the scanned corpus.
Exit codes: 0 clear or review (gap/warning only), 1 refused (usage/IO/parse error), 2 block (conflict/orphan).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# --- Narrow readings of what the spec leaves undefined (each isolated here) -------------------
NAMESPACES = ("goal", "need", "journey", "moment", "capability", "spec", "proof")  # spec "Corpus Decision Trace Contract"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")  # "minuscules ASCII, separes par des tirets"
ATLAS_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)*$")  # existing IDs: home.hero, ordering.place-order
STATES = ("confirmed", "evidence_backed", "hypothesis", "unknown", "superseded")
MATERIAL_STATES = {"confirmed", "evidence_backed"}
DEFAULT_ATLAS = "shipglows_data/workflow/atlas/approved-surfaces.json"
DEFAULT_GLOBS = (  # discovery topology: ShipGlows canonical corpus; extend with --include
    "shipglows_data/business/business.md",
    "shipglows_data/business/product.md",
    "shipglows_data/product/product.md",
    "shipglows_data/workflow/specs/*.md",
    "shipglows_data/workflow/test-checklists/*.md",
    "shipglows_data/workflow/verification/**/*.md",
    "shipglows_data/workflow/verification/**/*.json",
)
TRACE_SECTION_HEADING = "product decision trace"  # accent/case-insensitive substring of a Markdown heading
SPEC_SECTION_KEYS = ("customer_outcome", "affected_ids", "before_after", "preserved_invariants", "proof_ids")
COLUMNS = {  # normalized header -> role
    "id": "id", "etat": "state", "state": "state",
    "amont": "up", "upstream": "up", "upstream_ids": "up",
    "aval": "down", "downstream": "down", "downstream_ids": "down",
    "preuve": "proof", "proof": "proof", "proof_ids": "proof",
    "covers_ids": "covers", "couvre": "covers", "covers": "covers",
    "superseded_by": "superseded_by", "remplace par": "superseded_by",
}
UP_REQUIRED = {"need", "journey", "moment", "capability", "atlas"}
DOWN_REQUIRED = {"goal", "need", "journey", "moment", "capability"}
PROOF_REQUIRED = {"moment", "capability", "atlas", "spec"}
KIND_INDEX = "atlas_decision_trace_index"
SEVERITIES = ("conflict", "orphan", "gap", "warning")
BLOCKING = {"conflict", "orphan"}
MAX_CHAINS = 500


@dataclass
class Ref:
    present: bool = False
    ids: list[str] = field(default_factory=list)
    na: str | None = None
    unknown: bool = False
    bad: list[str] = field(default_factory=list)


@dataclass
class Node:
    id: str
    ns: str  # goal|need|...|atlas
    state: str
    file: str
    line: int | None
    section: str
    statement_digest: str = ""
    refs: dict[str, Ref] = field(default_factory=dict)  # up, down, proof, covers, superseded_by, affected, spec_ids


def norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).strip().strip("`").lower()


def classify_id(token: str) -> str | None:
    """Return the namespace of an exact ID, 'atlas' for a plain Atlas ID, None when the grammar is invalid."""
    prefix, dot, rest = token.partition(".")
    if dot and prefix in NAMESPACES:
        return prefix if SLUG_RE.match(rest) and not rest.replace("-", "").isdigit() else None
    return "atlas" if ATLAS_ID_RE.match(token) else None


def parse_ref(raw: str, proofs_only: bool = False) -> Ref:
    ref, text = Ref(present=True), raw.strip()
    low = norm(text)
    if low in {"", "-", "—", "n/a"}:
        return ref
    if low.startswith("not_applicable"):
        ref.na = text.split(":", 1)[1].strip() if ":" in text else ""
        return ref
    if proofs_only:  # Preuve cells may hold free-text evidence; only backticked proof.* tokens are IDs
        tokens = re.findall(r"`(proof\.[^`]*)`", text)
    else:
        tokens = [t.strip().strip("`").strip() for t in re.split(r"[,;]|<br\s*/?>", text)]
    for token in tokens:
        if not token:
            continue
        if not proofs_only and token.lower() == "unknown":
            ref.unknown = True
        elif classify_id(token):
            ref.ids.append(token)
        else:
            ref.bad.append(token)
    if proofs_only and not tokens and low == "unknown":
        ref.unknown = True
    return ref


def ref_from_list(value: Any) -> Ref:
    ref = Ref(present=True)
    for entry in value if isinstance(value, list) else []:
        text = str(entry).strip()
        if norm(text).startswith("not_applicable"):
            ref.na = text.split(":", 1)[1].strip() if ":" in text else ""
        elif classify_id(text):
            ref.ids.append(text)
        else:
            ref.bad.append(text)
    return ref


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: Path) -> bytes:
    with open(path, "rb") as handle:  # the only way inputs are opened: read-only
        return handle.read()


# --- Markdown extraction -----------------------------------------------------------------------
def split_row(line: str) -> list[str]:
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") else body
    return [cell.strip() for cell in body.split("|")]


SEPARATOR_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")


@dataclass
class Table:
    header: list[str]
    rows: list[tuple[int, list[str]]]
    section: str
    line: int


@dataclass
class Document:
    frontmatter: dict[str, str]
    tables: list[Table]
    trace: dict[str, str] | None
    trace_line: int | None
    trace_section: str


def parse_markdown(text: str) -> Document:
    lines = text.splitlines()
    frontmatter: dict[str, str] = {}
    start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                start = index + 1
                break
            match = re.match(r"^([A-Za-z_]+):\s*(.*)$", lines[index])
            if match:
                frontmatter[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    tables: list[Table] = []
    trace: dict[str, str] | None = None
    trace_line, trace_section, trace_level = None, "", 0
    in_fence, section, key = False, "(document)", None
    index = start
    while index < len(lines):
        line = lines[index]
        if re.match(r"^\s*(```|~~~)", line):
            in_fence = not in_fence
        elif not in_fence:
            heading = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
            if heading:
                section = heading.group(2)
                level = len(heading.group(1))
                if trace is not None and level <= trace_level:
                    trace_level = 99  # section closed
                if TRACE_SECTION_HEADING in norm(section) and trace is None:
                    trace, trace_line, trace_section, trace_level, key = {}, index + 1, section, level, None
            elif trace is not None and trace_level < 99:
                bullet = re.match(r"^\s*[-*]\s+`?([a-z_]+)`?\s*:\s*(.*)$", line)
                if bullet and bullet.group(1) in SPEC_SECTION_KEYS:
                    key = bullet.group(1)
                    trace[key] = bullet.group(2).strip()
                elif key and line.startswith((" ", "\t")) and line.strip():
                    trace[key] = (trace[key] + " " + line.strip().lstrip("-* ")).strip()
                elif not line.strip().startswith("|"):
                    key = None if not line.strip() else key
            if line.strip().startswith("|") and index + 1 < len(lines) and SEPARATOR_RE.match(lines[index + 1].strip()):
                header, rows, cursor = split_row(line), [], index + 2
                while cursor < len(lines) and lines[cursor].strip().startswith("|"):
                    rows.append((cursor + 1, split_row(lines[cursor])))
                    cursor += 1
                tables.append(Table(header, rows, section, index + 1))
                index = cursor
                continue
        index += 1
    return Document(frontmatter, tables, trace, trace_line, trace_section)


def nodes_from_markdown(rel: str, document: Document, diagnostics: list, nodes: list[Node]) -> int:
    """Extract node rows and the spec trace section. Returns the number of trace artifacts found."""
    found = 0
    for table in document.tables:
        by_role = {role: i for i, name in enumerate(table.header) if (role := COLUMNS.get(norm(name)))}
        if "id" not in by_role or not ({"up", "down", "covers"} & by_role.keys()):
            continue  # not a trace table
        statement_index = next((i for i, name in enumerate(table.header) if COLUMNS.get(norm(name)) is None), None)
        for line_no, cells in table.rows:
            cells = cells + [""] * (len(table.header) - len(cells))
            identifier = cells[by_role["id"]].strip().strip("`").strip()
            namespace = identifier.partition(".")[0]
            if namespace not in NAMESPACES or classify_id(identifier) != namespace:
                diagnostics.append(diag("conflict", "invalid-id-grammar", f"row ID {identifier!r} is not <namespace>.<slug> with a lowercase ASCII hyphenated meaningful slug", rel, line_no, table.section, identifier or rel))
                continue
            found += 1
            state = norm(cells[by_role["state"]]) if "state" in by_role else ("confirmed" if namespace == "proof" else "unknown")
            if state not in STATES:
                diagnostics.append(diag("conflict", "invalid-state", f"state {state!r} is not one of {', '.join(STATES)}", rel, line_no, table.section, identifier))
                state = "unknown"
            node = Node(identifier, namespace, state, rel, line_no, table.section)
            if statement_index is not None:
                node.statement_digest = sha256(cells[statement_index].strip().encode("utf-8"))
            for role in ("up", "down", "covers", "superseded_by"):
                if role in by_role:
                    node.refs[role] = parse_ref(cells[by_role[role]])
            if "proof" in by_role:
                node.refs["proof"] = parse_ref(cells[by_role["proof"]], proofs_only=True)
            nodes.append(node)
    if document.trace is not None:
        found += 1
        scope = document.frontmatter.get("scope", "")
        if not scope or classify_id("spec." + scope) != "spec":
            diagnostics.append(diag("gap", "spec-scope-missing", "Product Decision Trace section needs a frontmatter `scope` slug to name spec.<scope>", rel, document.trace_line, document.trace_section, rel))
        else:
            spec_id = "spec." + scope
            node = Node(spec_id, "spec", "confirmed", rel, document.trace_line, document.trace_section)
            node.refs["affected"] = parse_ref(document.trace.get("affected_ids", ""))
            node.refs["proof"] = parse_ref(document.trace.get("proof_ids", ""))
            node.refs["proof"].present = "proof_ids" in document.trace
            node.refs["affected"].present = "affected_ids" in document.trace
            node.refs["statement"] = Ref(present=True)  # marker only
            nodes.append(node)
            for missing in ("customer_outcome", "preserved_invariants", "affected_ids", "proof_ids"):
                value = document.trace.get(missing, "")
                if not value or norm(value) in {"unknown", "-"}:
                    diagnostics.append(diag("gap", "spec-trace-incomplete", f"Product Decision Trace is missing `{missing}`", rel, document.trace_line, document.trace_section, spec_id))
            if "before_after" not in document.trace:
                diagnostics.append(diag("warning", "spec-before-after-missing", "Product Decision Trace has no `before_after` (give it or `not_applicable: <reason>`)", rel, document.trace_line, document.trace_section, spec_id))
    return found


# --- JSON extraction ---------------------------------------------------------------------------
def nodes_from_atlas(rel: str, data: Any, diagnostics: list, nodes: list[Node]) -> None:
    if not isinstance(data, dict) or data.get("format_version") != "2.0":
        diagnostics.append(diag("conflict", "atlas-invalid", "Atlas registry must be a v2.0 JSON object", rel, None, "(file)", rel))
        return
    for collection, key in (("surfaces", "surface_id"), ("functions", "function_id")):
        for position, item in enumerate(data.get(collection) or []):
            identifier = item.get(key) if isinstance(item, dict) else None
            section = f"{collection}[{identifier or position}]"
            if not isinstance(identifier, str) or not identifier:
                diagnostics.append(diag("conflict", "atlas-invalid", f"{collection}[{position}] has no {key}", rel, None, section, rel))
                continue
            if not ATLAS_ID_RE.match(identifier):
                diagnostics.append(diag("warning", "atlas-id-nonconforming", f"existing Atlas ID {identifier!r} is kept as-is but is not lowercase dotted-hyphen", rel, None, section, identifier))
            retired = item.get("status") == "retired"
            node = Node(identifier, "atlas", "superseded" if retired else "confirmed", rel, None, section)
            for field_name, role in (("upstream_ids", "up"), ("spec_ids", "spec_ids")):
                if field_name in item:
                    node.refs[role] = ref_from_list(item[field_name])
            if item.get("superseded_by"):
                node.refs["superseded_by"] = ref_from_list([item["superseded_by"]])
            if any(isinstance(v, str) and re.search(r"(^|\n)#{1,6}\s|\|\s*-{3,}\s*\|", v) for k, v in item.items() if k not in {"selectors"}):
                diagnostics.append(diag("warning", "atlas-narrative-markdown", "Atlas node carries Markdown narrative; narrative belongs in the owning Markdown contract", rel, None, section, identifier))
            nodes.append(node)


def nodes_from_proof_json(rel: str, data: Any, diagnostics: list, nodes: list[Node]) -> int:
    found = 0
    for position, item in enumerate(data.get("proofs") or []):
        identifier = item.get("proof_id") if isinstance(item, dict) else None
        section = f"proofs[{identifier or position}]"
        if not isinstance(identifier, str) or classify_id(identifier) != "proof":
            diagnostics.append(diag("conflict", "invalid-id-grammar", f"proof ID {identifier!r} is not proof.<slug>", rel, None, section, rel))
            continue
        found += 1
        node = Node(identifier, "proof", "confirmed", rel, None, section)
        node.refs["covers"] = ref_from_list(item.get("covers_ids"))
        nodes.append(node)
    return found


# --- Analysis ----------------------------------------------------------------------------------
def diag(severity: str, code: str, message: str, file: str | None, line: int | None, section: str | None, scope: str) -> dict[str, Any]:
    return {"severity": severity, "code": code, "message": message, "file": file, "line": line, "section": section, "scope": scope, "blocks": severity in BLOCKING}


def where(node: Node) -> tuple[str, int | None, str]:
    return node.file, node.line, node.section


def has_field(node: Node, role: str) -> bool:
    ref = node.refs.get(role)
    return bool(ref and ref.present)


def analyze(nodes: list[Node], atlas_loaded: bool, previous: dict[str, Any] | None, diagnostics: list) -> dict[str, Any]:
    defs: dict[str, list[Node]] = {}
    for node in nodes:
        defs.setdefault(node.id, []).append(node)
    for identifier, group in defs.items():
        if len(group) > 1:
            for node in group:
                diagnostics.append(diag("conflict", "duplicate-id", f"{identifier} is defined {len(group)} times in namespace {node.ns}", *where(node), identifier))
    by_id = {identifier: group[0] for identifier, group in defs.items()}
    edges: dict[tuple[str, str, str], set[str]] = {}

    def add(kind: str, source: str, target: str, declarer: str) -> None:
        edges.setdefault((kind, source, target), set()).add(declarer)

    for node in by_id.values():
        for role, ref in node.refs.items():
            for bad in ref.bad:
                diagnostics.append(diag("conflict", "invalid-id-grammar", f"{role} reference {bad!r} is not an exact ID", *where(node), node.id))
            if ref.na == "":
                diagnostics.append(diag("gap", "not-applicable-without-reason", f"{role} says not_applicable without a reason", *where(node), node.id))
            seen: set[str] = set()
            for target in ref.ids:
                if target in seen:
                    continue
                seen.add(target)
                if target not in by_id:
                    if classify_id(target) == "atlas" and not atlas_loaded:
                        diagnostics.append(diag("warning", "unresolved-atlas-reference", f"{role} reference {target} cannot be checked: Atlas registry not loaded", *where(node), node.id))
                    else:
                        diagnostics.append(diag("conflict", "missing-reference", f"{role} reference {target} does not exist", *where(node), node.id))
                    continue
                if role == "up":
                    add("flow", target, node.id, node.id)
                elif role == "down":
                    add("flow", node.id, target, node.id)
                elif role == "spec_ids":
                    add("governs", node.id, target, node.id)
                elif role == "affected":
                    add("governs", target, node.id, node.id)
                elif role == "proof":
                    add("proof", node.id, target, node.id)
                elif role == "covers":
                    add("proof", target, node.id, node.id)
    # reciprocity of adjacent links
    for (kind, source, target), declarers in sorted(edges.items()):
        a, b = by_id[source], by_id[target]
        if kind == "flow":
            checks = ((a, "down", "downstream"), (b, "up", "upstream"))
        elif kind == "governs":
            checks = ((a, "spec_ids", "spec_ids"), (b, "affected", "affected_ids"))
        else:  # proof: only "expected by the requirement" -> "must be covered back by the proof" matters
            if source in declarers and target not in declarers and has_field(b, "covers"):
                diagnostics.append(diag("gap", "proof-back-link-missing", f"{target} is expected by {source} but its covers_ids does not list {source}", *where(b), target))
            continue
        for node, role, label in checks:
            if node.id not in declarers and has_field(node, role):
                other = target if node is a else source
                diagnostics.append(diag("gap", "missing-reciprocal-link", f"{node.id} does not list {other} in {label} although the link exists on the other side", *where(node), node.id))
    incoming = {k: set() for k in ("flow", "governs", "proof")}
    outgoing = {k: set() for k in ("flow", "governs", "proof")}
    for (kind, source, target), declarers in edges.items():
        if kind == "proof" and target not in declarers:
            continue  # an expectation is not coverage: only the proof's own covers_ids counts
        outgoing[kind].add(source)
        incoming[kind].add(target)
    for node in by_id.values():
        if node.state == "superseded":
            continue
        material = node.state in MATERIAL_STATES

        def missing(severity_ref: Ref | None, role_label: str, satisfied: bool) -> None:
            if satisfied or (severity_ref and severity_ref.na):
                return
            if severity_ref is None:
                diagnostics.append(diag("gap", "legacy-unmaterialized", f"no {role_label} link field yet (legacy artifact, not rewritten)", *where(node), node.id))
            elif severity_ref.unknown or not material:
                diagnostics.append(diag("gap", "unknown-link", f"{role_label} link is unknown: the smallest missing decision is one confirmed {role_label} ID or not_applicable: <reason>", *where(node), node.id))
            else:
                diagnostics.append(diag("orphan", "orphan-node", f"material node has no {role_label} link", *where(node), node.id))

        if node.state == "unknown":
            diagnostics.append(diag("gap", "unknown-decision", f"{node.id} is an unknown decision", *where(node), node.id))
        if node.ns in UP_REQUIRED:
            missing(node.refs.get("up"), "upstream", node.id in incoming["flow"])
        if node.ns in DOWN_REQUIRED:
            missing(node.refs.get("down"), "downstream", node.id in outgoing["flow"])
        if node.ns == "spec":
            missing(node.refs.get("affected"), "affected", node.id in incoming["governs"])
        if node.ns == "proof":
            missing(node.refs.get("covers"), "covers", node.id in incoming["proof"])
        if node.ns in PROOF_REQUIRED and material:
            ref = node.refs.get("proof")
            if node.id not in outgoing["proof"] and not (ref and ref.na):
                diagnostics.append(diag("gap", "uncovered-proof", f"{node.id} has no proof with covers_ids pointing to it", *where(node), node.id))
        for (kind, source, target) in edges:
            if kind == "flow" and target == node.id and by_id[source].state in {"hypothesis", "unknown"} and material:
                diagnostics.append(diag("warning", "weak-upstream", f"{node.id} is {node.state} but depends on {source} ({by_id[source].state})", *where(node), node.id))
    # supersession
    for node in by_id.values():
        if node.state == "superseded":
            ref = node.refs.get("superseded_by")
            if not (ref and ref.ids) and not (ref and ref.na):
                diagnostics.append(diag("gap", "superseded-without-replacement", f"{node.id} is superseded but has no superseded_by link", *where(node), node.id))
            for target in (ref.ids if ref else []):
                if target == node.id:
                    diagnostics.append(diag("conflict", "superseded-by-self", f"{node.id} supersedes itself", *where(node), node.id))
    for (kind, source, target) in edges:
        if kind == "flow" and by_id[target].state != "superseded" and by_id[source].state == "superseded":
            diagnostics.append(diag("warning", "references-superseded", f"{target} still links to superseded {source}", *where(by_id[target]), target))
    chain = {(a, b) for (kind, a, b) in edges}
    replacements = {n.id: n.refs["superseded_by"].ids[0] for n in by_id.values() if n.state == "superseded" and "superseded_by" in n.refs and n.refs["superseded_by"].ids and n.refs["superseded_by"].ids[0] in by_id}
    for start in replacements:
        walker, hops = start, 0
        while walker in replacements and hops <= len(replacements):
            walker, hops = replacements[walker], hops + 1
            if walker == start:
                diagnostics.append(diag("conflict", "superseded-cycle", f"supersession chain of {start} loops back to itself", *where(by_id[start]), start))
                break
    # cycles
    graph: dict[str, list[str]] = {}
    for a, b in sorted(chain):
        graph.setdefault(a, []).append(b)
    state_of: dict[str, int] = {}
    reported: set[str] = set()

    def visit(current: str, path: list[str]) -> None:
        state_of[current] = 1
        for nxt in graph.get(current, []):
            if state_of.get(nxt) == 1:
                cycle = path[path.index(nxt):] + [nxt] if nxt in path else [current, nxt]
                key = min(cycle)
                if key not in reported:
                    reported.add(key)
                    diagnostics.append(diag("conflict", "forbidden-cycle", "cycle: " + " -> ".join(cycle), *where(by_id[nxt]), nxt))
            elif nxt not in state_of:
                visit(nxt, path + [nxt])
        state_of[current] = 2

    for start in sorted(graph):
        if start not in state_of:
            visit(start, [start])
    # baseline comparison (supersession history, no silent rename/reuse)
    for identifier, old in sorted(((previous or {}).get("nodes") or {}).items()):
        node = by_id.get(identifier)
        if node is None:
            diagnostics.append(diag("conflict", "id-removed-or-renamed", f"{identifier} existed in the previous index and is gone; supersede or retire it instead of renaming", None, None, "(previous-index)", identifier))
        elif old.get("state") == "superseded" and node.state != "superseded":
            diagnostics.append(diag("conflict", "superseded-id-reused", f"{identifier} was superseded in the previous index and is live again", *where(node), identifier))
        elif node.state == "superseded" and old.get("state") != "superseded" and old.get("statement_digest") and node.statement_digest and old["statement_digest"] != node.statement_digest:
            diagnostics.append(diag("conflict", "superseded-statement-rewritten", f"{identifier} was superseded but its prior statement was rewritten", *where(node), identifier))
    return {"by_id": by_id, "edges": edges}


# --- Derived index -----------------------------------------------------------------------------
def build_index(by_id: dict[str, Node], edges: dict, source_digest: str) -> dict[str, Any]:
    adjacency = {identifier: {"upstream": [], "downstream": []} for identifier in sorted(by_id)}
    for (kind, source, target) in sorted(edges):
        adjacency[source]["downstream"].append(target)
        adjacency[target]["upstream"].append(source)
    for entry in adjacency.values():
        entry["upstream"], entry["downstream"] = sorted(set(entry["upstream"])), sorted(set(entry["downstream"]))
    chains: list[list[str]] = []

    def walk(path: list[str]) -> None:
        if len(chains) >= MAX_CHAINS:
            return
        nxt = [n for n in adjacency[path[-1]]["downstream"] if n not in path]
        if not nxt:
            chains.append(path)
        for n in nxt:
            walk(path + [n])

    for identifier, entry in adjacency.items():
        if not entry["upstream"] and entry["downstream"]:
            walk([identifier])
    return {
        "kind": KIND_INDEX, "format_version": "1.0", "generated": True, "authoritative": False,
        "notice": "Disposable derived view. Never edit or treat as a source of truth; regenerate from the owning artifacts.",
        "source_digest": source_digest,
        "nodes": {i: {"type": n.ns, "state": n.state, "file": n.file, "line": n.line, "section": n.section, "statement_digest": n.statement_digest} for i, n in sorted(by_id.items())},
        "edges": [{"kind": k, "from": s, "to": t, "declared_by": sorted(d)} for (k, s, t), d in sorted(edges.items())],
        "adjacency": adjacency, "chains": chains,
    }


def traverse(index: dict[str, Any], identifier: str, direction: str) -> list[str]:
    """Breadth-first closure over the derived index; direction is 'upstream' or 'downstream'."""
    seen, queue = [], [identifier]
    while queue:
        for nxt in index["adjacency"].get(queue.pop(0), {}).get(direction, []):
            if nxt not in seen and nxt != identifier:
                seen.append(nxt)
                queue.append(nxt)
    return seen


# --- Discovery and runner ----------------------------------------------------------------------
def static_dir(pattern: str) -> str:
    parts = []
    for part in pattern.split("/"):
        if any(c in part for c in "*?["):
            break
        parts.append(part)
    if parts and "." in parts[-1] and len(parts) == len(pattern.split("/")):
        parts.pop()
    return "/".join(parts)


def run(root: Path, atlas_path: Path | None, includes: list[str], previous_path: Path | None = None) -> dict[str, Any]:
    root = root.resolve()
    diagnostics: list[dict[str, Any]] = []
    nodes: list[Node] = []
    files: dict[str, bytes] = {}
    patterns = list(DEFAULT_GLOBS) + list(includes)
    for pattern in patterns:
        for path in sorted(root.glob(pattern)):
            if path.is_file():
                files.setdefault(path.relative_to(root).as_posix(), b"")
    atlas_rel = None
    atlas_file = atlas_path if atlas_path else root / DEFAULT_ATLAS
    atlas_loaded = False
    if atlas_file.is_file():
        atlas_rel = atlas_file.resolve().relative_to(root).as_posix() if atlas_file.resolve().is_relative_to(root) else atlas_file.name
    expected = {p for p in includes_files(root, includes)} | {"shipglows_data/business/business.md", "shipglows_data/business/product.md", "shipglows_data/product/product.md"}
    legacy = 0
    found_total = 0
    for rel in sorted(files):
        data = read_bytes(root / rel)
        files[rel] = data
        if rel.endswith(".json"):
            try:
                value = json.loads(data.decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError):
                diagnostics.append(diag("conflict", "unreadable-json", "JSON proof file cannot be parsed", rel, None, "(file)", rel))
                continue
            if isinstance(value, dict) and value.get("kind") == KIND_INDEX:
                diagnostics.append(diag("warning", "derived-index-ignored", "a generated index is never an input; it was ignored", rel, None, "(file)", rel))
            elif isinstance(value, dict) and isinstance(value.get("proofs"), list):
                found_total += nodes_from_proof_json(rel, value, diagnostics, nodes)
            continue
        document = parse_markdown(data.decode("utf-8-sig", errors="replace"))
        found = nodes_from_markdown(rel, document, diagnostics, nodes)
        found_total += found
        if not found and (rel in expected or document.frontmatter.get("artifact") == "spec"):
            legacy += 1
            diagnostics.append(diag("warning", "legacy-unmaterialized", "no decision trace materialized yet (legacy prose is left untouched; nothing is invented)", rel, None, "(file)", rel))
    if atlas_rel:
        data = read_bytes(atlas_file)
        files[atlas_rel] = data
        try:
            nodes_from_atlas(atlas_rel, json.loads(data.decode("utf-8-sig")), diagnostics, nodes)
            atlas_loaded = True
        except (ValueError, UnicodeDecodeError):
            diagnostics.append(diag("conflict", "atlas-invalid", "Atlas registry is not valid JSON", atlas_rel, None, "(file)", atlas_rel))
    else:
        diagnostics.append(diag("warning", "atlas-absent", "Atlas registry not found; Atlas references stay unresolved", None, None, "(atlas)", "atlas"))
    previous = None
    if previous_path is not None:
        previous = json.loads(read_bytes(previous_path).decode("utf-8-sig"))
        if not isinstance(previous, dict) or previous.get("kind") != KIND_INDEX:
            raise ValueError("--previous-index must be a decision trace index")
    result = analyze(nodes, atlas_loaded, previous, diagnostics)
    digest = sha256(json.dumps({k: sha256(v) for k, v in sorted(files.items())}, sort_keys=True).encode())
    index = build_index(result["by_id"], result["edges"], digest)
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    diagnostics.sort(key=lambda d: (rank[d["severity"]], d["file"] or "", d["line"] or 0, d["code"], d["scope"]))
    counts = {s: sum(1 for d in diagnostics if d["severity"] == s) for s in SEVERITIES}
    blocking = sorted({d["scope"] for d in diagnostics if d["blocks"]})
    verdict = "block" if blocking else "review" if counts["gap"] or counts["warning"] else "clear"
    corpus_dirs = sorted({static_dir(p) for p in patterns} | ({atlas_rel.rsplit("/", 1)[0]} if atlas_rel and "/" in atlas_rel else set()))
    report = {
        "kind": "atlas_decision_trace_report", "format_version": "1.0", "authoritative": False, "verdict": verdict,
        "trace_found": bool(result["by_id"]), "summary": {"nodes": len(result["by_id"]), "edges": len(result["edges"]), "scanned_files": len(files), "legacy_files": legacy, **counts},
        "blocking_scopes": blocking, "diagnostics": diagnostics, "scanned_files": sorted(files),
    }
    return {"report": report, "index": index, "corpus": {"root": root, "dirs": corpus_dirs, "files": set(files)}}


def includes_files(root: Path, includes: list[str]) -> list[str]:
    return [p.relative_to(root).as_posix() for pattern in includes for p in sorted(root.glob(pattern)) if p.is_file()]


def guard_output(output: Path, corpus: dict[str, Any]) -> None:
    target, root = output.resolve(), corpus["root"]
    if target.is_relative_to(root):
        rel = target.relative_to(root).as_posix()
        if rel in corpus["files"] or any(rel == d or rel.startswith(d + "/") for d in corpus["dirs"] if d):
            raise ValueError("index output must stay outside the scanned corpus")


def atomic_write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = Path(handle.name)
    os.replace(temporary, path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--atlas", type=Path, help=f"Atlas registry (default: <project-root>/{DEFAULT_ATLAS}; absence is reported, not fatal).")
    parser.add_argument("--include", action="append", default=[], help="Extra project-relative glob to scan; repeat as needed.")
    parser.add_argument("--previous-index", type=Path, help="Earlier derived index, used only to detect silently removed/renamed/reused IDs.")
    parser.add_argument("--index-output", type=Path, help="Write the disposable derived index here (atomic; refused inside the scanned corpus).")
    parser.add_argument("--trace", help="Add the upstream and downstream closure of this ID to the report.")
    args = parser.parse_args()
    try:
        result = run(args.project_root, args.atlas, args.include, args.previous_index)
        report, index = result["report"], result["index"]
        if args.trace:
            if args.trace not in index["nodes"]:
                raise ValueError(f"--trace ID not found: {args.trace}")
            report["trace"] = {"id": args.trace, "upstream": traverse(index, args.trace, "upstream"), "downstream": traverse(index, args.trace, "downstream")}
        if args.index_output:
            guard_output(args.index_output, result["corpus"])
            atomic_write(args.index_output, index)
            report["index_written"] = str(args.index_output)
    except (OSError, ValueError) as error:
        raise SystemExit(f"refused: {error}") from error
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if report["verdict"] == "block" else 0


if __name__ == "__main__":
    raise SystemExit(main())
