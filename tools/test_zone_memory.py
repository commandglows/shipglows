from __future__ import annotations

import json
import random
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.code_context_graph import build_graph
from tools.memory_search import search_memory
from tools.zone_memory import (
    ZoneMemoryEntry,
    ZoneMemoryError,
    load_zone_memory,
    match_code_docs_map,
    match_zone_memory,
    matches_glob,
    parse_code_docs_map,
    parse_zone_memory_markdown,
    reflect_candidates,
    run_precommit_check,
    serialize_zone_memory_entry,
    write_zone_memory_entry,
)


class ZoneMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "runner" / "src" / "auth").mkdir(parents=True, exist_ok=True)
        (self.root / "runner" / "src" / "routes").mkdir(parents=True, exist_ok=True)
        (self.root / "runner" / "src" / "auth" / "guard.ts").write_text(
            "export function verifyAuth() { return true; }\n",
            encoding="utf-8",
        )
        (self.root / "runner" / "src" / "routes" / "orders.ts").write_text(
            "import { verifyAuth } from '../auth/guard.js';\n"
            "export function registerOrders(app: any) {\n"
            "  app.post('/v1/orders', () => verifyAuth());\n"
            "}\n",
            encoding="utf-8",
        )
        (self.root / "shipglows_data" / "technical").mkdir(parents=True, exist_ok=True)
        (self.root / "shipglows_data" / "technical" / "code-docs-map.md").write_text(
            "# Code Docs Map\n\n"
            "## Map\n\n"
            "| Code area | Current role | Primary doc | Validation | Update trigger |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| `runner/src/auth/` | Auth guard | `shipglows_data/technical/auth.md` | `npm run typecheck` | Any auth change |\n"
            "| `runner/src/` | Runner | `shipglows_data/technical/runner.md` | `npm test` | Any runner change |\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_glob_matching_variants_and_normalization(self) -> None:
        self.assertTrue(matches_glob("*", "any/file.ts"))
        self.assertTrue(matches_glob("runner/src/**/*.ts", "runner\\src\\auth\\guard.ts"))
        self.assertTrue(matches_glob("runner/src/**/*.ts", "runner/src/main.ts"))
        self.assertTrue(matches_glob("runner/src/", "runner/src/auth/guard.ts"))
        self.assertTrue(matches_glob("runner/src", "runner/src/auth/guard.ts"))
        self.assertTrue(matches_glob("runner/src/auth/?.ts", "runner/src/auth/a.ts"))
        self.assertFalse(matches_glob("runner/src/auth/?.ts", "runner/src/auth/guard.ts"))
        self.assertFalse(matches_glob("app/lib/**", "runner/src/auth/guard.ts"))

        with self.assertRaises(ZoneMemoryError):
            matches_glob("../outside/**", "runner/src/auth/guard.ts")
        with self.assertRaises(ZoneMemoryError):
            matches_glob("/etc/passwd", "runner/src/auth/guard.ts")

    def test_markdown_round_trip_property_seeded(self) -> None:
        rng = random.Random(20261205)
        severities = ("guidance", "blocking")
        statuses = ("active", "superseded")
        for idx in range(25):
            slug = f"rule-{idx}-{rng.randint(100, 999)}"
            entry = ZoneMemoryEntry(
                id=slug,
                title=f'Rule "num" {idx}: keep invariants clean',
                severity=severities[idx % 2],
                status=statuses[(idx // 2) % 2],
                touches=("runner/src/**/*.ts", "app/lib/main.dart") if idx % 3 else ("*",),
                author="Diane",
                created="2026-12-05",
                updated="2026-12-05",
                decided=(f"Decision {idx} kept",),
                ruled_out=(f"Option {idx} discarded",),
                watch_out=(f"Watch edge {idx}",),
                source_path=f"shipglows_data/memory/{slug}.md",
                sha256="",
                source_conversation=f"conv_{idx}" if idx % 2 == 0 else None,
                source_message=f"evt_{idx}" if idx % 4 == 0 else None,
            )
            rendered = serialize_zone_memory_entry(entry)
            parsed = parse_zone_memory_markdown(rendered, source_path=entry.source_path)
            self.assertEqual(entry.id, parsed.id)
            self.assertEqual(entry.title, parsed.title)
            self.assertEqual(entry.severity, parsed.severity)
            self.assertEqual(entry.status, parsed.status)
            self.assertEqual(entry.touches, parsed.touches)
            self.assertEqual(entry.decided, parsed.decided)
            self.assertEqual(entry.ruled_out, parsed.ruled_out)
            self.assertEqual(entry.watch_out, parsed.watch_out)
            self.assertEqual(entry.source_conversation, parsed.source_conversation)
            self.assertEqual(entry.source_message, parsed.source_message)

    def test_secret_rejection_and_containment_guards(self) -> None:
        secret_entry = ZoneMemoryEntry(
            id="bad-secret",
            title="Contains token",
            severity="guidance",
            status="active",
            touches=("*",),
            author="Diane",
            created="2026-12-05",
            updated="2026-12-05",
            decided=("Never commit sk_live_1234567890abcdefghij",),
            ruled_out=(),
            watch_out=(),
            source_path="shipglows_data/memory/bad-secret.md",
            sha256="",
        )
        with self.assertRaises(ZoneMemoryError) as ctx:
            write_zone_memory_entry(self.root, secret_entry)
        self.assertEqual("secretDetected", ctx.exception.code)

        outside_dir = tempfile.TemporaryDirectory()
        self.addCleanup(outside_dir.cleanup)
        outside = Path(outside_dir.name) / "escape.md"
        outside.write_text("# escaped", encoding="utf-8")
        mem_dir = self.root / "shipglows_data" / "memory"
        mem_dir.mkdir(parents=True, exist_ok=True)
        try:
            (mem_dir / "escape.md").symlink_to(outside)
        except OSError as error:
            self.skipTest(f"symlink unavailable: {type(error).__name__}")
        entries, diagnostics = load_zone_memory(self.root)
        self.assertEqual([], entries)
        self.assertTrue(any(d["code"] == "containmentViolation" for d in diagnostics))

    def test_code_docs_map_matching(self) -> None:
        rows = parse_code_docs_map(self.root)
        self.assertEqual(2, len(rows))
        matched = match_code_docs_map(rows, ["runner/src/auth/guard.ts"])
        docs = [item["primary_docs"][0] for item in matched["docs_to_align"]]
        self.assertIn("shipglows_data/technical/auth.md", docs)
        self.assertFalse(matched["docs_to_align"][0]["already_touched"])

        aligned = match_code_docs_map(rows, ["runner/src/auth/guard.ts", "shipglows_data/technical/auth.md"])
        auth_row = next(item for item in aligned["docs_to_align"] if "shipglows_data/technical/auth.md" in item["primary_docs"])
        self.assertTrue(auth_row["already_touched"])

    def test_precommit_check_verdicts_override_and_mutated_blocking_file(self) -> None:
        blocking = ZoneMemoryEntry(
            id="auth-never-skip",
            title="Always enforce auth guard",
            severity="blocking",
            status="active",
            touches=("runner/src/auth/**",),
            author="Diane",
            created="2026-12-05",
            updated="2026-12-05",
            decided=("Require authenticationGuard on every protected route",),
            ruled_out=("Local bypass flag",),
            watch_out=("Check origin on mutations",),
            source_path="shipglows_data/memory/auth-never-skip.md",
            sha256="",
        )
        guidance = ZoneMemoryEntry(
            id="orders-style",
            title="Orders route convention",
            severity="guidance",
            status="active",
            touches=("runner/src/routes/**",),
            author="Diane",
            created="2026-12-05",
            updated="2026-12-05",
            decided=("Use TypeBox response schemas",),
            ruled_out=(),
            watch_out=(),
            source_path="shipglows_data/memory/orders-style.md",
            sha256="",
        )
        write_zone_memory_entry(self.root, blocking)
        write_zone_memory_entry(self.root, guidance)

        # Unrelated file -> clear
        clear_report = run_precommit_check(self.root, changed_paths=["README.md"])
        self.assertEqual("clear", clear_report["verdict"])

        # Routes edit without docs -> attention (guidance + docs_to_align)
        attention_report = run_precommit_check(self.root, changed_paths=["runner/src/routes/orders.ts"])
        self.assertEqual("attention", attention_report["verdict"])
        self.assertEqual(["orders-style"], [m["id"] for m in attention_report["guidance_memories"]])

        # Auth guard edit -> blocked (unacknowledged blocking invariant) + blast radius reaches orders.ts
        blocked_report = run_precommit_check(self.root, changed_paths=["runner/src/auth/guard.ts"])
        self.assertEqual("blocked", blocked_report["verdict"])
        self.assertEqual(["auth-never-skip"], blocked_report["unacknowledged_blocking"])
        self.assertEqual(["runner/src/routes/orders.ts"], blocked_report["blast_radius"]["direct_dependents"])

        # With explicit override -> attention (not blocked)
        overridden_report = run_precommit_check(
            self.root,
            changed_paths=["runner/src/auth/guard.ts"],
            overrides={"auth-never-skip": "Rotating token verifier while keeping guard active"},
        )
        self.assertEqual("attention", overridden_report["verdict"])
        self.assertEqual([], overridden_report["unacknowledged_blocking"])

        # Initialize git repo to test mutated blocking file detection against HEAD
        subprocess.run(["git", "-C", str(self.root), "init"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.email", "test@example.com"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "Test"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-m", "init"], check=True, capture_output=True)

        # Downgrade blocking invariant to guidance in working tree
        downgraded = ZoneMemoryEntry(
            id="auth-never-skip",
            title="Always enforce auth guard",
            severity="guidance",
            status="active",
            touches=("runner/src/auth/**",),
            author="Diane",
            created="2026-12-05",
            updated="2026-12-05",
            decided=("Weakened locally",),
            ruled_out=(),
            watch_out=(),
            source_path="shipglows_data/memory/auth-never-skip.md",
            sha256="",
        )
        write_zone_memory_entry(self.root, downgraded, overwrite=True)
        mutated_report = run_precommit_check(self.root)
        self.assertEqual("blocked", mutated_report["verdict"])
        self.assertEqual(["auth-never-skip"], [m["id"] for m in mutated_report["mutated_blocking_files"]])

        # Verify CLI returns exit code 2 when blocked and 0 when overridden
        repo_root = Path(__file__).resolve().parents[1]
        blocked_cli = subprocess.run(
            [sys.executable, "-m", "tools.zone_memory", "--project-root", str(self.root), "check", "--json"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
        )
        self.assertEqual(2, blocked_cli.returncode)
        parsed_cli = json.loads(blocked_cli.stdout)
        self.assertEqual("blocked", parsed_cli["verdict"])

        ok_cli = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.zone_memory",
                "--project-root",
                str(self.root),
                "check",
                "--override",
                "auth-never-skip=Operator approved retirement",
                "--json",
            ],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, ok_cli.returncode)
        self.assertEqual("attention", json.loads(ok_cli.stdout)["verdict"])

    def test_rust_and_vue_blast_radius_and_blocking_invariant(self) -> None:
        crate = self.root / "app" / "src-tauri"
        (crate / "src" / "auth").mkdir(parents=True, exist_ok=True)
        (crate / "Cargo.toml").write_text('[package]\nname = "sample"\n', encoding="utf-8")
        (crate / "src" / "auth" / "guard.rs").write_text(
            "pub fn require_owner() -> bool { true }\n",
            encoding="utf-8",
        )
        (crate / "src" / "commands.rs").write_text(
            "use crate::auth::guard::require_owner;\n"
            "#[tauri::command]\n"
            "pub fn save_state() -> bool { require_owner() }\n",
            encoding="utf-8",
        )
        (self.root / "ext" / "src" / "utils").mkdir(parents=True, exist_ok=True)
        (self.root / "ext" / "src" / "utils" / "state.ts").write_text(
            "export function syncState() { return true; }\n",
            encoding="utf-8",
        )
        (self.root / "ext" / "src" / "App.vue").write_text(
            "<script setup lang=\"ts\">\nimport { syncState } from '@/utils/state';\nsyncState();\n</script>\n",
            encoding="utf-8",
        )
        blocking = ZoneMemoryEntry(
            id="tauri-auth-guard",
            title="Never drop Rust owner guard",
            severity="blocking",
            status="active",
            touches=("app/src-tauri/src/auth/**",),
            author="Diane",
            created="2026-12-05",
            updated="2026-12-05",
            decided=("Enforce require_owner on Tauri state writes",),
            ruled_out=("Renderer-only auth check",),
            watch_out=("Check Tauri IPC callers",),
            source_path="shipglows_data/memory/tauri-auth-guard.md",
            sha256="",
        )
        write_zone_memory_entry(self.root, blocking)

        rust_report = run_precommit_check(self.root, changed_paths=["app/src-tauri/src/auth/guard.rs"])
        self.assertEqual("blocked", rust_report["verdict"])
        self.assertEqual(["tauri-auth-guard"], rust_report["unacknowledged_blocking"])
        self.assertEqual(["app/src-tauri/src/commands.rs"], rust_report["blast_radius"]["direct_dependents"])
        self.assertIn("tauri:save_state", rust_report["blast_radius"]["affected_routes"])

        overridden = run_precommit_check(
            self.root,
            changed_paths=["app/src-tauri/src/auth/guard.rs"],
            overrides={"tauri-auth-guard": "Verified owner check remains enforced"},
        )
        self.assertEqual("attention", overridden["verdict"])

        vue_report = run_precommit_check(self.root, changed_paths=["ext/src/utils/state.ts"])
        self.assertEqual("attention", vue_report["verdict"])
        self.assertEqual(["ext/src/App.vue"], vue_report["blast_radius"]["direct_dependents"])

    def test_reflect_candidates_extracts_lessons_overlaps_and_stays_read_only(self) -> None:
        existing = ZoneMemoryEntry(
            id="auth-single-guard",
            title="Keep auth verification in guard.ts",
            severity="guidance",
            status="active",
            touches=("runner/src/auth/**",),
            author="Diane",
            created="2026-12-05",
            updated="2026-12-05",
            decided=("Centralize verifyAuth",),
            ruled_out=("Inline JWT checks",),
            watch_out=(),
            source_path="shipglows_data/memory/auth-single-guard.md",
            sha256="",
        )
        write_zone_memory_entry(self.root, existing)
        before_files = sorted(p.name for p in (self.root / "shipglows_data" / "memory").glob("*.md"))

        log_dir = self.root / "shipglows_data" / "workflow" / "history"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "auth-fix.decisions.tsv"
        log_file.write_text(
            "ts_utc\tphase\tstep_id\taction\tstatus\thypothesis_or_premise\tdecision_or_skip_reason\tevidence_ref\n"
            "2026-12-05T10:00:00Z\tfix\tS1\tInspect token\tfailed\tBad secret env\tStill fails\tlog-1\n"
            "2026-12-05T10:01:00Z\tfix\tS1\tRetry env\tfailed\tBad secret env\tStill fails\tlog-2\n"
            "2026-12-05T10:02:00Z\tfix\tS1\tChallenge header\tpremise_challenged\tBad secret env\tRoute parser stripped Bearer prefix before guard.ts\ttrace-3\n",
            encoding="utf-8",
        )

        # Empty paths and no lessons yields zero-noise no_new_durable_lesson.
        empty_res = reflect_candidates(self.root, paths=[])
        self.assertTrue(empty_res["no_new_durable_lesson"])
        self.assertEqual([], empty_res["candidates"])

        res = reflect_candidates(
            self.root,
            paths=["runner/src/auth/guard.ts"],
            decision_log="shipglows_data/workflow/history/auth-fix.decisions.tsv",
        )
        self.assertTrue(res["read_only"])
        self.assertFalse(res["no_new_durable_lesson"])
        self.assertEqual(1, len(res["candidates"]))
        cand = res["candidates"][0]
        self.assertEqual("guidance", cand["suggested_severity"])
        self.assertTrue(cand["requires_human_confirmation_for_blocking"])
        self.assertEqual(["auth-single-guard"], [o["id"] for o in cand["existing_overlaps"]])
        self.assertEqual("premise_challenged", cand["lesson_signals"][0]["kind"])

        # CLI smoke check + confirm read-only (no files written into shipglows_data/memory/).
        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().parents[1] / "tools" / "zone_memory.py"),
                "--project-root",
                str(self.root),
                "reflect-candidates",
                "--path",
                "runner/src/auth/guard.ts",
                "--json",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, proc.returncode, proc.stderr)
        after_files = sorted(p.name for p in (self.root / "shipglows_data" / "memory").glob("*.md"))
        self.assertEqual(before_files, after_files)

        # Traversal and secrets in decision logs must be rejected.
        with self.assertRaises(ZoneMemoryError):
            reflect_candidates(self.root, paths=["../outside.ts"])
        bad_log = log_dir / "leak.decisions.tsv"
        bad_log.write_text(
            "ts_utc\tphase\tstep_id\taction\tstatus\thypothesis_or_premise\tdecision_or_skip_reason\tevidence_ref\n"
            f"2026-12-05T10:00:00Z\tfix\tS1\tTest\tfailed\tsk_live_{'a'*16}\tErr\trun\n",
            encoding="utf-8",
        )
        with self.assertRaises(ZoneMemoryError):
            reflect_candidates(self.root, decision_log="shipglows_data/workflow/history/leak.decisions.tsv")

    def test_documented_memory_commands_from_an_external_project(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        project = self.root / "selected project"
        project.mkdir()
        target = "runner/src/auth/new guard.ts"
        write_zone_memory_entry(project, ZoneMemoryEntry(
            id="preserve-approval", title="Preserve approval", severity="blocking", status="active",
            touches=("runner/src/auth/**",), author="operator", created="2026-12-19", updated="2026-12-19",
            decided=("Preserve approval",), ruled_out=(), watch_out=(), source_path="", sha256="",
        ))
        graph = project / "project graph.json"
        graph.write_text(json.dumps(build_graph(project)), encoding="utf-8")
        replacements = {
            "<shipglows-root>": repo.as_posix(), "<project-root>": project.as_posix(),
            "<target>": target, "<graph>": graph.as_posix(), "<topic>": "Preserve approval",
            "<outcome>": "Approval required",
        }
        def execute(command: str, expected: int) -> dict:
            for key, value in replacements.items():
                command = command.replace(key, value)
            argv = shlex.split(command)
            self.assertEqual(argv[0], "python")
            proc = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", *argv[1:]], cwd=project, capture_output=True,
                text=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(proc.returncode, expected, proc.stderr)
            return json.loads(proc.stdout)

        planning = (repo / "skills/100-sg-spec/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("memory_search", planning)
        self.assertEqual(search_memory(project, "Preserve approval")["matches"][0]["id"], "preserve-approval")
        context = (repo / "skills/301-sg-context/SKILL.md").read_text(encoding="utf-8")
        capsule = execute(re.search(r'`(python [^`]*context_capsule\.py[^`]*)`', context)[1], 0)
        self.assertIn("blocking_invariant:preserve-approval", capsule["constraints"])
        self.assertTrue(any(gap["kind"] == "missing_seed" for gap in capsule["gaps"]))

        stages = {
            "001-sg-build/references/build-delivery-route.md": {"check"},
            "005-sg-ship/references/ship-execution-playbook.md": {"check"},
            "010-sg-technical/references/technical-audit-protocol.md": {"check"},
            "010-sg-technical/references/technical-file-audit.md": {"check"},
            "011-sg-pilotage/references/review-playbook.md": {"reflect-candidates"},
            "102-sg-start/references/implementation-and-proof.md": {"list", "check"},
            "103-sg-verify/references/verification-baseline.md": {"check"},
            "103-sg-verify/references/verification-excellence.md": {"check"},
            "104-sg-end/references/closure-bookkeeping-playbook.md": {"check", "reflect-candidates"},
            "106-sg-fix/references/bug-fix-workflow.md": {"check"},
            "706-continue/SKILL.md": {"list"},
            "references/adversarial-code-review-playbook.md": {"check"},
            "references/git-milestone-delivery-contract.md": {"check"},
            "references/implementation-excellence-preflight.md": {"list", "check"},
            "references/multi-model-council-and-arena.md": {"check"},
            "references/post-chantier-zone-reflection.md": {"reflect-candidates"},
            "references/zone-memory-and-impact-gate.md": {"check", "reflect-candidates"},
        }
        for path, required in stages.items():
            with self.subTest(path=path):
                text = (repo / "skills" / path).read_text(encoding="utf-8")
                commands = re.findall(r'python (?:-m tools\.zone_memory|[^`\n]*?/zone_memory\.py)[^`\n]*', text)
                seen = set()
                for command in commands:
                    if " add " in command:
                        continue
                    action = re.search(r'\b(check|list|reflect-candidates)\b', command)[1]
                    seen.add(action)
                    report = execute(command, 2 if action == "check" else 0)
                    if action == "check":
                        self.assertEqual(report["changed_paths"], [target])
                        self.assertEqual(report["unacknowledged_blocking"], ["preserve-approval"])
                    elif action == "list":
                        self.assertEqual([entry["id"] for entry in report["entries"]], ["preserve-approval"])
                    else:
                        self.assertTrue(report["read_only"])
                self.assertEqual(seen, required)

    def test_lifecycle_wiring_of_zone_memory_and_impact_gate(self) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        wired_paths = (
            "skills/references/implementation-excellence-preflight.md",
            "skills/102-sg-start/references/implementation-and-proof.md",
            "skills/103-sg-verify/references/verification-baseline.md",
            "skills/103-sg-verify/references/verification-excellence.md",
            "skills/104-sg-end/references/closure-bookkeeping-playbook.md",
            "skills/001-sg-build/references/build-delivery-route.md",
            "skills/005-sg-ship/references/ship-execution-playbook.md",
            "skills/106-sg-fix/references/bug-fix-workflow.md",
            "skills/references/adversarial-code-review-playbook.md",
            "skills/references/git-milestone-delivery-contract.md",
        )
        for rel_path in wired_paths:
            text = (repo_root / rel_path).read_text(encoding="utf-8")
            self.assertIn("skills/references/zone-memory-and-impact-gate.md", text, rel_path)
            self.assertTrue(
                "tools.zone_memory" in text or "zone_memory.py" in text,
                f"{rel_path}: missing zone_memory CLI wiring",
            )


if __name__ == "__main__":
    unittest.main()
