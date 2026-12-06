#!/usr/bin/env python3
"""Read-only audit of a project's ShipGlows governance topology."""

from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


CANONICAL_DIR = "shipglows_data"
LEGACY_DIR = "shipflow_data"
LEGACY_ROOT_FILES = {
    "AFFILIATES.md",
    "ARCHITECTURE.md",
    "AUDIT_LOG.md",
    "BRANDING.md",
    "BUSINESS.md",
    "BUGS.md",
    "CONTENT_MAP.md",
    "CONTEXT-FUNCTION-TREE.md",
    "CONTEXT.md",
    "GTM.md",
    "GUIDELINES.md",
    "INSPIRATION.md",
    "PRODUCT.md",
    "TASKS.md",
    "TEST_LOG.md",
}
LEGACY_ROOT_DIRS = {
    "archive",
    "bugs",
    "docs",
    "research",
    "specs",
}
GENERATED_ROOT_NAMES = {
    ".astro",
    ".playwright-mcp",
    ".vercel",
    "build",
    "dist",
    "dist-site",
    "node_modules",
    "test-results",
}
SKIP_DIR_NAMES = GENERATED_ROOT_NAMES | {".git", "__pycache__"}
ROOT_INSTRUCTION_FILES = ("AGENT.md", "CLAUDE.md")
ROOT_INSTRUCTION_MAX_LINES = 500
ROOT_INSTRUCTION_MAX_CHARS = 12000
GIT_SYMLINK_MODE = "120000"
# A project declares frozen copies of a corpus (evidence snapshots, fixtures)
# in .gitattributes, e.g. `tools/fixtures/** shipglows-governance-snapshot`.
SNAPSHOT_ATTRIBUTE = "shipglows-governance-snapshot"


@dataclass(frozen=True)
class TopologyReport:
    root: str
    status: str
    canonical_present: bool
    migration_sources: list[str]
    review_items: list[str]
    standalone_exceptions: list[str]
    hygiene_signals: list[str]


def relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def is_nested_standalone(path: Path, root: Path) -> bool:
    """Return true when path belongs to a Git worktree below the target root."""
    current = path.parent
    while current != root and root in current.parents:
        if (current / ".git").exists():
            return True
        current = current.parent
    return False


def git_output(root: Path, *args: str, stdin: str | None = None) -> str | None:
    """Run a read-only git query in root; None when git or the repo is unavailable."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return None
    # check-ignore exits 1 when nothing matches: still a valid answer.
    if result.returncode not in (0, 1):
        return None
    return result.stdout


def is_git_worktree_root(root: Path) -> bool:
    return (root / ".git").exists()


def git_ignored(root: Path, paths: list[Path]) -> set[Path]:
    """Return the paths Git ignores; local ignored copies are not project governance."""
    if not paths or not is_git_worktree_root(root):
        return set()
    rels = [relative(path, root) for path in paths]
    # NUL-delimited: Windows text-mode pipes would otherwise turn "\n" into "\r\n".
    output = git_output(root, "check-ignore", "-z", "--stdin", stdin="\0".join(rels) + "\0")
    if not output:
        return set()
    ignored = {item for item in output.split("\0") if item}
    return {path for path, rel in zip(paths, rels) if rel in ignored}


def git_declared_snapshots(root: Path, paths: list[Path]) -> set[Path]:
    """Return the paths the project's .gitattributes declares as frozen corpus snapshots."""
    if not paths or not is_git_worktree_root(root):
        return set()
    rels = [relative(path, root) for path in paths]
    output = git_output(root, "check-attr", "-z", "--stdin", SNAPSHOT_ATTRIBUTE, stdin="\0".join(rels) + "\0")
    if not output:
        return set()
    # -z output is a flat sequence of path, attribute, value triples.
    fields = output.split("\0")
    declared = {
        fields[index]
        for index in range(0, len(fields) - 2, 3)
        if fields[index + 1] == SNAPSHOT_ATTRIBUTE and fields[index + 2] == "set"
    }
    return {path for path, rel in zip(paths, rels) if rel in declared}


def git_symlink_target(root: Path, name: str) -> str | None:
    """Return the target Git records for a symlink entry, even when the checkout
    materialised it as a plain file (Windows with core.symlinks=false)."""
    if not is_git_worktree_root(root):
        return None
    entry = git_output(root, "ls-files", "-s", "--", name)
    if not entry or not entry.split()[0] == GIT_SYMLINK_MODE:
        return None
    target = git_output(root, "cat-file", "-p", f":{name}")
    return target.strip() if target is not None else None


def governance_dirs(root: Path) -> list[Path]:
    found: list[Path] = []
    pending = [root]
    while pending:
        current = pending.pop()
        try:
            children = sorted(current.iterdir(), reverse=True)
        except OSError:
            continue
        for child in children:
            if not child.is_dir() or child.is_symlink():
                continue
            if child.name in SKIP_DIR_NAMES:
                continue
            if child.name in {CANONICAL_DIR, LEGACY_DIR}:
                found.append(child)
                continue
            pending.append(child)
    excluded = git_ignored(root, found) | git_declared_snapshots(root, found)
    return sorted(path for path in found if path not in excluded)


def root_instruction_budget_issues(root: Path) -> list[str]:
    """Flag client AGENT.md / CLAUDE.md files exceeding 500 lines or 12,000 normalized chars."""
    issues: list[str] = []
    for name in ROOT_INSTRUCTION_FILES:
        path = root / name
        if path.is_symlink() or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        lines = len(text.splitlines())
        chars = len(text)
        if lines > ROOT_INSTRUCTION_MAX_LINES or chars > ROOT_INSTRUCTION_MAX_CHARS:
            issues.append(
                f"{name} exceeds client context budget ({lines} lines, {chars} chars; "
                f"limit {ROOT_INSTRUCTION_MAX_LINES} lines / {ROOT_INSTRUCTION_MAX_CHARS} chars) "
                "- move detail behind section pointers or shipglows_data/"
            )
    return issues


def audit(root: Path) -> TopologyReport:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"project root is not a readable directory: {root}")

    migration: list[str] = []
    review: list[str] = []
    standalone: list[str] = []
    hygiene: list[str] = []

    canonical_root = root / CANONICAL_DIR
    canonical_present = canonical_root.is_dir()

    for path in governance_dirs(root):
        rel = relative(path, root)
        if path == canonical_root:
            continue
        if path.name == CANONICAL_DIR and is_nested_standalone(path, root):
            standalone.append(rel)
        else:
            migration.append(rel)

    migration.extend(
        path.name for path in sorted(root.iterdir()) if path.is_file() and path.name in LEGACY_ROOT_FILES
    )
    migration.extend(
        path.name for path in sorted(root.iterdir()) if path.is_dir() and path.name in LEGACY_ROOT_DIRS
    )

    agents = root / "AGENTS.md"
    if agents.exists() or agents.is_symlink():
        if agents.is_symlink():
            target = agents.readlink().as_posix()
        else:
            target = git_symlink_target(root, "AGENTS.md")
        if target is None:
            migration.append("AGENTS.md (must be a symlink to AGENT.md)")
        elif target != "AGENT.md":
            migration.append(f"AGENTS.md (points to {target}, expected AGENT.md)")

    for name in sorted(GENERATED_ROOT_NAMES):
        if (root / name).exists():
            hygiene.append(name)

    if not canonical_present:
        review.append(f"{CANONICAL_DIR}/ missing at project root")
    review.extend(root_instruction_budget_issues(root))

    migration = sorted(set(migration))
    review = sorted(set(review))
    standalone = sorted(set(standalone))
    if migration:
        status = "migration-required"
    elif review:
        status = "review-required"
    else:
        status = "compliant"

    return TopologyReport(
        root=str(root),
        status=status,
        canonical_present=canonical_present,
        migration_sources=migration,
        review_items=review,
        standalone_exceptions=standalone,
        hygiene_signals=hygiene,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", type=Path, help="Project root to audit.")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report.")
    return parser.parse_args()


def print_human(report: TopologyReport) -> None:
    print(f"Governance topology: {report.status}")
    print(f"Root: {report.root}")
    print(f"Canonical corpus: {'present' if report.canonical_present else 'missing'}")
    for label, items in (
        ("Migration sources", report.migration_sources),
        ("Review items", report.review_items),
        ("Standalone exceptions", report.standalone_exceptions),
        ("Hygiene signals", report.hygiene_signals),
    ):
        if items:
            print(f"{label}:")
            for item in items:
                print(f"- {item}")


def main() -> int:
    args = parse_args()
    try:
        report = audit(args.root)
    except ValueError as exc:
        print(f"Governance topology audit failed: {exc}")
        return 2

    if args.json:
        print(json.dumps(asdict(report), indent=2, sort_keys=True))
    else:
        print_human(report)

    return {"compliant": 0, "migration-required": 1, "review-required": 2}[report.status]


if __name__ == "__main__":
    raise SystemExit(main())
