"""Check the standalone ContentGlows distribution of the offline ranker."""
import argparse
from pathlib import Path
import subprocess

SOURCE = "shipglows/tools/semantic_rank.py"
COPY = "contentglows/lab/api/services/semantic_rank.py"
HEADER = "# Generated from shipglows/tools/semantic_rank.py by sync_semantic_rank.py. Do not edit.\n"


def synchronize(project: Path, *, write=False):
    target = project / "lab/api/services/semantic_rank.py"
    if project.resolve() != project or target.resolve() != target or not target.is_file():
        raise ValueError("Expected the existing ContentGlows service in its checkout")
    source = Path(__file__).with_name("semantic_rank.py").read_text(encoding="utf-8")
    expected = HEADER + source
    current = target.read_text(encoding="utf-8")
    if current == expected:
        return True
    if not write:
        return False
    if current != source and not current.startswith(HEADER):
        raise ValueError("Refusing to overwrite an independent implementation")
    dirty = subprocess.check_output(
        ["git", "-C", str(project), "status", "--porcelain", "--", target.relative_to(project).as_posix()]
    )
    if dirty:
        raise ValueError("Local changes in generated file")
    target.write_text(expected, encoding="utf-8", newline="\n")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not synchronize(args.project.absolute().resolve(), write=args.write):
        raise SystemExit("Ranker copy out of sync. Review changes before regenerating with --write.")
    print("Ranker copy matches canonical source.")
