#!/usr/bin/env python3
"""Deterministic tests for tools/code_antipattern_probe.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.code_antipattern_probe import _git_show_text, run_diff, run_scan


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(root: Path) -> None:
    _git(root, "init")
    _git(root, "config", "user.email", "test@shipglows.local")
    _git(root, "config", "user.name", "ShipGlows Test")


class CodeAntiPatternProbeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_python_ast_signals_and_nested_function_isolation(self) -> None:
        (self.root / "module.py").write_text(
            """def outer(a, b, c, d):
    if a and b or c:
        for i in range(3):
            if i > 1:
                pass
    elif d:
        while False:
            if True:
                break

    def inner_helper(x):
        if x:
            raise NotImplementedError("later")
        assert x > 0
        return x

    return inner_helper(1)
""",
            encoding="utf-8",
        )

        result = run_scan(self.root)
        by_sym = {fn["symbol"]: fn for fn in result["top_functions"]}

        outer = by_sym["outer"]
        inner = by_sym["outer::inner_helper"]

        # outer: 1 + if(1) + bool_op(2) + for(1) + if(1) + elif(1) + while(1) + if(1) = 9
        self.assertEqual(9, outer["cc"])
        self.assertEqual(3, outer["nesting"])  # elif(depth 1) -> while(depth 2) -> if(depth 3)
        self.assertEqual(1, outer["bumps"])    # top-level `if` chain is 1 statement reaching depth 3
        self.assertEqual(2, outer["bool_ops"]) # `a and b or c`
        self.assertEqual(0, outer["stubs"])    # inner's NotImplementedError not double-counted
        self.assertEqual(0, outer["panics"])   # inner's assert not double-counted

        self.assertEqual(2, inner["cc"])
        self.assertEqual(1, inner["stubs"])
        self.assertEqual(1, inner["panics"])

    def test_brace_languages_ts_dart_rust_and_shell_ignore_strings_and_comments(self) -> None:
        (self.root / "handler.ts").write_text(
            """export function processOrder(a: boolean, b: boolean, c: boolean, input: any) {
  // Comments with .unwrap() todo!() if (x) { if (y) {} } and throw new Error("TODO") must be ignored
  const msg = "if (a && b && c) { debugger; throw new Error('TODO'); }";
  // @ts-ignore
  const forced = input!.id as any;
  if (a && b && c) {
    for (let i = 0; i < 2; i++) {
      if (i === 1) {
        return forced;
      }
    }
  }
  throw new Error("TODO: finish branch");
}
""",
            encoding="utf-8",
        )
        (self.root / "client.dart").write_text(
            """class ApiClient {
  Future<void> send(String? id, dynamic payload) async {
    // UnimplementedError() inside comment is ignored
    final note = "dynamic x = y!; catch (e) {}";
    if (id != null && id.isNotEmpty) {
      print(id!);
    }
    throw UnimplementedError("TODO");
  }
}
""",
            encoding="utf-8",
        )
        (self.root / "worker.rs").write_text(
            """pub fn run_job(flag: bool, life: &str) -> i32 {
    let text = "todo!() panic!() .unwrap()";
    if flag {
        return text.len().try_into().unwrap();
    }
    todo!("missing")
}
""",
            encoding="utf-8",
        )
        (self.root / "deploy.ps1").write_text(
            """function Invoke-Clean {
    # -ErrorAction SilentlyContinue in comment is ignored
    $note = "-ErrorAction SilentlyContinue"
    Get-Item "foo" -ErrorAction SilentlyContinue
}
""",
            encoding="utf-8",
        )
        (self.root / "build.sh").write_text(
            """build_step() {
  local base=${#1}
  if [ "$base" -gt 0 ]; then
    echo "ok"
  fi
}

next_step() {
  echo "done"
}
""",
            encoding="utf-8",
        )

        result = run_scan(self.root)
        by_path = {fn["path"]: fn for fn in result["top_functions"]}
        by_sym = {(fn["path"], fn["symbol"]): fn for fn in result["top_functions"]}

        ts_fn = by_path["handler.ts"]
        self.assertEqual(3, ts_fn["nesting"])   # if -> for -> if
        self.assertEqual(1, ts_fn["bumps"])
        self.assertEqual(2, ts_fn["bool_ops"])  # a && b && c
        self.assertEqual(1, ts_fn["stubs"])     # throw new Error("TODO: ...")
        self.assertEqual(3, ts_fn["panics"])    # input!, as any, @ts-ignore

        dart_fn = by_path["client.dart"]
        self.assertEqual(1, dart_fn["stubs"])   # UnimplementedError
        self.assertEqual(2, dart_fn["panics"])  # id! + dynamic

        rust_fn = by_path["worker.rs"]
        self.assertEqual(1, rust_fn["stubs"])   # real todo!(), string ignored
        self.assertEqual(1, rust_fn["panics"])  # real .unwrap(), string ignored

        ps_fn = by_path["deploy.ps1"]
        self.assertEqual(1, ps_fn["panics"])    # real -ErrorAction SilentlyContinue only

        sh_fn = by_sym[("build.sh", "build_step")]
        next_sh_fn = by_sym[("build.sh", "next_step")]
        self.assertLess(sh_fn["end_line"], next_sh_fn["start_line"])
        self.assertEqual(2, sh_fn["cc"])

    def test_lcov_computes_exact_crap_and_absent_lcov_is_not_measured(self) -> None:
        (self.root / "calc.py").write_text(
            """def branchy(a, b, c):
    if a:
        if b:
            return 1
        elif c:
            return 2
    return 0
""",
            encoding="utf-8",
        )
        (self.root / "widget.dart").write_text(
            """int score(bool x) {
  if (x) {
    return 10;
  }
  return 0;
}
""",
            encoding="utf-8",
        )

        no_cov = run_scan(self.root)
        self.assertEqual("not_measured", no_cov["coverage_status"])
        self.assertTrue(all("crap" not in fn for fn in no_cov["top_functions"]))

        lcov = self.root / "lcov.info"
        # calc.py: lines 2..7 -> 2 covered out of 4 DA lines = 50.0%
        # widget.dart: lines 2..5 -> 2 covered out of 2 DA lines = 100.0%
        lcov.write_text(
            """SF:calc.py
DA:2,1
DA:3,0
DA:4,0
DA:7,1
end_of_record
SF:./widget.dart
DA:2,1
DA:3,1
end_of_record
""",
            encoding="utf-8",
        )

        with_cov = run_scan(self.root, lcov=lcov)
        self.assertEqual("measured", with_cov["coverage_status"])
        by_path = {fn["path"]: fn for fn in with_cov["top_functions"]}

        # branchy CC=4, cov=50% => CRAP = 16 * (0.5^3) + 4 = 6.0
        self.assertEqual(4, by_path["calc.py"]["cc"])
        self.assertEqual(50.0, by_path["calc.py"]["coverage"])
        self.assertEqual(6.0, by_path["calc.py"]["crap"])

        # score CC=2, cov=100% => CRAP = 2.0
        self.assertEqual(2, by_path["widget.dart"]["cc"])
        self.assertEqual(100.0, by_path["widget.dart"]["coverage"])
        self.assertEqual(2.0, by_path["widget.dart"]["crap"])

    def test_duplicate_clustering_groups_three_copies_as_one_group(self) -> None:
        template = """def {name}(items):
    total = 0
    for item in items:
        if item > 0:
            if item % 2 == 0:
                total += item
            else:
                total += 1
        else:
            total -= 1
    return total
"""
        (self.root / "dups.py").write_text(
            template.format(name="compute_alpha")
            + "\n"
            + template.format(name="compute_beta")
            + "\n"
            + template.format(name="compute_gamma")
            + "\n"
            + "def tiny(x):\n    return x\n",
            encoding="utf-8",
        )
        (self.root / "tests").mkdir()
        (self.root / "tests" / "test_dups.py").write_text(
            template.format(name="helper_a") + "\n" + template.format(name="helper_b"),
            encoding="utf-8",
        )

        result = run_scan(self.root)
        self.assertEqual(1, len(result["duplicate_groups"]))
        group = result["duplicate_groups"][0]
        self.assertEqual(3, group["group_size"])
        self.assertEqual(1.0, group["similarity"])
        self.assertTrue(group["triage_required"])
        self.assertEqual("merge-duplicate", group["action"])
        self.assertEqual(["compute_alpha", "compute_beta", "compute_gamma"], [m["symbol"] for m in group["members"]])

    def test_git_churn_hotspots_and_non_git_fallback(self) -> None:
        (self.root / "hot.py").write_text(
            "def complex_hot(a, b):\n    if a:\n        if b:\n            return 1\n    return 0\n",
            encoding="utf-8",
        )
        (self.root / "cold.py").write_text("def simple_cold(x):\n    return x\n", encoding="utf-8")

        non_git = run_scan(self.root)
        self.assertEqual("unavailable", non_git["git_status"])

        _init_git_repo(self.root)
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "initial")
        for idx in range(3):
            (self.root / "hot.py").write_text(
                f"def complex_hot(a, b):\n    if a:\n        if b:\n            return {idx + 2}\n    return 0\n",
                encoding="utf-8",
            )
            _git(self.root, "add", "hot.py")
            _git(self.root, "commit", "-m", f"churn {idx}")

        with_git = run_scan(self.root)
        self.assertEqual("measured", with_git["git_status"])
        self.assertEqual("hot.py", with_git["hotspots"][0]["path"])
        self.assertEqual(4, with_git["hotspots"][0]["commits"])
        self.assertEqual(3, with_git["hotspots"][0]["max_cc"])
        self.assertEqual(2, with_git["hotspots"][0]["max_nesting"])

    def test_diff_regression_gate_detects_structural_and_guardrail_regressions(self) -> None:
        _init_git_repo(self.root)
        (self.root / "app.py").write_text(
            "def apply(x):\n    if x:\n        return 1\n    return 0\n",
            encoding="utf-8",
        )
        (self.root / "test_app.py").write_text(
            "def test_apply():\n    assert 1 == 2 - 1\n",
            encoding="utf-8",
        )
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "base")

        (self.root / "app.py").write_text(
            """def apply(x, y, z):
    if x and y:
        for i in range(z):
            if i > 0:
                print("DEBUG: step")
    try:
        return 1
    except Exception:
        return []
""",
            encoding="utf-8",
        )
        (self.root / "test_app.py").write_text(
            "def test_apply():\n    assert True\n",
            encoding="utf-8",
        )

        diff = run_diff(self.root, base="HEAD")
        signals = {(r["symbol"], r["signal"]): r for r in diff["regressions"]}
        self.assertIn(("apply", "nesting"), signals)
        self.assertEqual("flatten-nesting", signals[("apply", "nesting")]["action"])
        self.assertIn(("apply", "stubs"), signals)
        self.assertEqual("remove-stub", signals[("apply", "stubs")]["action"])
        self.assertIn(("apply", "panics"), signals)
        self.assertEqual("handle-error", signals[("apply", "panics")]["action"])

        guard_actions = {g["action"] for g in diff["guardrail_regressions"]}
        self.assertIn("surface-failure", guard_actions)
        self.assertIn("strengthen-test", guard_actions)

        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "code_antipattern_probe.py"), "--project-root", str(self.root), "diff", "--base", "HEAD", "--fail-regression"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(1, proc.returncode)

    def test_ai_false_guardrails_detection_and_clean_negatives(self) -> None:
        (self.root / "prod.py").write_text(
            """from abc import ABC, abstractmethod

class UnusedPort(ABC):
    @abstractmethod
    def run(self):
        pass

class SinglePortImpl(UnusedPort):
    def run(self):
        return 1

class MultiPort(ABC):
    @abstractmethod
    def go(self):
        pass

class MultiA(MultiPort):
    def go(self):
        return 1

class MultiB(MultiPort):
    def go(self):
        return 2

def _passthrough_only(x):
    return _real_work(x)

def _real_work(x):
    return x + 1

def bad_fallback():
    try:
        return 1
    except Exception:
        return []

def bad_dict_fallback():
    try:
        return 1
    except Exception:
        return {}

def logged_fallback(logger):
    try:
        return 1
    except Exception:
        logger.warning("boom")
        return []

def intentional_fallback():
    try:
        return 1
    except ValueError:
        # intentional default when optional config is absent
        return None
""",
            encoding="utf-8",
        )
        (self.root / "service.ts").write_text(
            """export interface SingleAdapter {
  ping(): void;
}
export class RealAdapter implements SingleAdapter {
  ping(): void {}
}
export function quietCatch() {
  try {
    return 1;
  } catch (err) {
    return null;
  }
}
export function loggedCatch() {
  try {
    return 1;
  } catch (err) {
    console.error(err);
    return null;
  }
}
""",
            encoding="utf-8",
        )
        (self.root / "test_suite.py").write_text(
            """from unittest.mock import MagicMock, patch

def test_no_assert():
    value = 1 + 1

def test_tautology():
    assert True

def test_over_mocked():
    m1 = MagicMock()
    m2 = MagicMock()
    with patch("os.getcwd"):
        m1()
        m1.assert_called_once()

def test_real_behavior():
    result = 2 + 2
    assert result == 4
""",
            encoding="utf-8",
        )
        (self.root / "suite.test.ts").write_text(
            """it("checks nothing", () => {
  const x = 1;
});
it("tautology", () => {
  expect(true).toBe(true);
});
it("real test", () => {
  expect(2 + 2).toBe(4);
});
""",
            encoding="utf-8",
        )

        scan = run_scan(self.root)
        guard = scan["ai_guardrails"]

        ct_kinds = {(item["path"], item["symbol"]): item["kind"] for item in guard["cosmetic_tests"]}
        self.assertEqual("assertionless_test", ct_kinds[("test_suite.py", "test_no_assert")])
        self.assertEqual("tautological_assertion", ct_kinds[("test_suite.py", "test_tautology")])
        self.assertEqual("over_mocked_test", ct_kinds[("test_suite.py", "test_over_mocked")])
        self.assertNotIn(("test_suite.py", "test_real_behavior"), ct_kinds)
        self.assertEqual(2, sum(1 for item in guard["cosmetic_tests"] if item["path"] == "suite.test.ts"))

        sf_syms = {(item["path"], item["symbol"]) for item in guard["silent_fallbacks"]}
        self.assertIn(("prod.py", "bad_fallback"), sf_syms)
        self.assertIn(("prod.py", "bad_dict_fallback"), sf_syms)
        self.assertNotIn(("prod.py", "logged_fallback"), sf_syms)
        self.assertNotIn(("prod.py", "intentional_fallback"), sf_syms)
        self.assertIn(("service.ts", "quietCatch"), sf_syms)
        self.assertNotIn(("service.ts", "loggedCatch"), sf_syms)

        pa_syms = {(item["path"], item["symbol"]): item for item in guard["premature_abstractions"]}
        self.assertIn(("prod.py", "UnusedPort"), pa_syms)
        self.assertTrue(pa_syms[("prod.py", "UnusedPort")]["advisory"])
        self.assertNotIn(("prod.py", "MultiPort"), pa_syms)
        self.assertIn(("prod.py", "_passthrough_only"), pa_syms)
        self.assertNotIn(("prod.py", "_real_work"), pa_syms)
        self.assertIn(("service.ts", "SingleAdapter"), pa_syms)

    def test_with_graph_attaches_fan_in_and_fan_out_without_breaking_graph_schema(self) -> None:
        (self.root / "api.py").write_text("import service\n\ndef handle(x):\n    if x:\n        return service.run(x)\n    return 0\n", encoding="utf-8")
        (self.root / "service.py").write_text("def run(x):\n    if x > 1:\n        return x\n    return 0\n", encoding="utf-8")

        scan = run_scan(self.root, with_graph=True)
        self.assertTrue(scan["graph_coupling_included"])
        by_path = {row["path"]: row for row in scan["hotspots"]}
        self.assertEqual(0, by_path["api.py"]["fan_in"])
        self.assertEqual(1, by_path["api.py"]["fan_out"])
        self.assertEqual(1, by_path["service.py"]["fan_in"])
        self.assertEqual(0, by_path["service.py"]["fan_out"])

    def test_privacy_no_source_bodies_symlink_confinement_and_cli_smoke(self) -> None:
        sentinel = "TOP_SECRET_CREDENTIAL_VALUE_9911"
        (self.root / "secret_holder.py").write_text(
            f'def check_token(x):\n    token = "{sentinel}"\n    if x:\n        return token\n    return ""\n',
            encoding="utf-8",
        )
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        outside_file = Path(outside.name) / "outside.py"
        outside_file.write_text("def outside_fn():\n    raise NotImplementedError()\n", encoding="utf-8")
        try:
            (self.root / "escaped.py").symlink_to(outside_file)
        except OSError:
            pass

        probe_script = Path(__file__).resolve().parent / "code_antipattern_probe.py"
        first = subprocess.run(
            [sys.executable, str(probe_script), "--project-root", str(self.root), "scan", "--format", "json"],
            capture_output=True,
            text=True,
            check=True,
        )
        second = subprocess.run(
            [sys.executable, str(probe_script), "--project-root", str(self.root), "scan", "--format", "json"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(first.stdout, second.stdout)
        self.assertNotIn(sentinel, first.stdout)
        self.assertNotIn(str(self.root.resolve()), first.stdout)
        self.assertNotIn("outside_fn", first.stdout)
        parsed = json.loads(first.stdout)
        self.assertEqual("1.0", parsed["schema_version"])

        md = subprocess.run(
            [sys.executable, str(probe_script), "--project-root", str(self.root), "scan", "--format", "markdown"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("## Code Anti-Pattern Probe (scan)", md.stdout)
        self.assertNotIn(sentinel, md.stdout)

    def test_low_evidence_anti_slop_signals_and_clean_negatives(self) -> None:
        (self.root / "api.ts").write_text(
            """import * as fs from "fs";

const SECRET_LITERAL = "SECRET_VALUE_MUST_NOT_LEAK";

export function chainedCast(raw: unknown) {
  return raw as unknown as User;
}

export function widenCast(data: number) {
  const tmp: unknown = data;
  return tmp as User;
}

export function widenIntentionalOnly(data: number) {
  const tmp: unknown = data;
  // intentional cast
  return tmp as User;
}

export function bareCast(raw: object) {
  return raw as User;
}

export function safeCasts(raw: unknown) {
  const pair = [1, 2] as const;
  // SAFETY: validated schema upstream
  return { pair, user: raw as User, tag: SECRET_LITERAL };
}

export function slowReduceMap(items: string[]) {
  return items.reduce((acc, x) => ({ ...acc, [x]: true }), {});
}

export function slowReduceArr(items: string[]) {
  return items.reduce((acc, x) => [...acc, x], []);
}

export function fastReduce(items: string[]) {
  return items.reduce((acc, x) => {
    acc[x] = true;
    return acc;
  }, {});
}

export { bareCast as exportedCast };
""",
            encoding="utf-8",
        )
        (self.root / "widget.dart").write_text(
            """import 'package:foo/foo.dart' as p;

class Helper {
  User parseWidget(Object raw) {
    final a = raw as dynamic as User;
    final b = raw as Account;
    // INVARIANT: guaranteed by exhaustive switch
    final ok = raw as Box;
    return a;
  }

  List<int> slowFold(List<int> items) {
    return items.fold<List<int>>([], (acc, x) => [...acc, x]);
  }

  List<int> fastFold(List<int> items) {
    return items.fold<List<int>>([], (acc, x) {
      acc.add(x);
      return acc;
    });
  }
}
""",
            encoding="utf-8",
        )
        (self.root / "worker.py").write_text(
            """from typing import cast

def bad_cast(raw):
    return cast(int, raw)

def bare_ignore(raw):
    val = raw  # type: ignore
    return val

def clean_casts(raw):
    # SAFETY: narrowed by isinstance guard above
    a = cast(int, raw)
    b = raw  # type: ignore[arg-type]
    note = "# type: ignore"
    return a, b, note

def slow_loops(items):
    d = {}
    arr = []
    total = 0
    for item in items:
        d = {**d, item: True}
        arr = arr + [item]
        total = total + 1
    return d, arr, total

def fast_loop(items):
    arr = []
    d = {}
    for item in items:
        arr.append(item)
        d[item] = True
    return arr, d
""",
            encoding="utf-8",
        )
        (self.root / "suite.test.ts").write_text(
            """vi.mock("./db");
jest.unstable_mockModule("./auth", () => ({}));

it("uses dependency seam", () => {
  expect(2 + 2).toBe(4);
});
""",
            encoding="utf-8",
        )
        (self.root / "test_mod.py").write_text(
            """import sys
from unittest.mock import patch

sys.modules["foo"] = object()

@patch("os.getcwd")
@patch("os.getpid")
@patch("os.getuid")
def test_many_patches(a, b, c):
    assert a is not None

def test_single_patch():
    with patch("os.getcwd"):
        assert 2 + 2 == 4
""",
            encoding="utf-8",
        )

        scan = run_scan(self.root)
        summary = scan["summary"]
        guard = scan["ai_guardrails"]

        self.assertEqual(8, summary["unsafe_type_bypasses"])
        self.assertEqual(4, summary["module_mocking"])
        self.assertEqual(5, summary["quadratic_accumulators"])

        utb = {(x["path"], x["symbol"], x["kind"]): x["action"] for x in guard["unsafe_type_bypasses"]}
        self.assertEqual("justify-or-parse", utb[("api.ts", "chainedCast", "chained_type_assertion")])
        self.assertEqual("justify-or-parse", utb[("api.ts", "widenCast", "widen_then_assert")])
        self.assertEqual("justify-or-parse", utb[("api.ts", "widenIntentionalOnly", "widen_then_assert")])
        self.assertEqual("justify-or-parse", utb[("api.ts", "bareCast", "unjustified_type_assertion")])
        self.assertFalse(any(k[1] == "safeCasts" for k in utb))
        self.assertFalse(any(k[1] == "<module>" and k[0] == "api.ts" for k in utb))

        self.assertEqual("justify-or-parse", utb[("widget.dart", "parseWidget", "chained_type_assertion")])
        self.assertEqual("justify-or-parse", utb[("widget.dart", "parseWidget", "unjustified_type_assertion")])
        self.assertEqual(2, sum(1 for x in guard["unsafe_type_bypasses"] if x["path"] == "widget.dart"))

        self.assertEqual("justify-or-parse", utb[("worker.py", "bad_cast", "unjustified_type_assertion")])
        self.assertEqual("justify-or-parse", utb[("worker.py", "bare_ignore", "unjustified_type_ignore")])
        self.assertFalse(any(k[1] == "clean_casts" for k in utb))

        mm = {(x["path"], x["symbol"], x["kind"]) for x in guard["module_mocking"]}
        self.assertEqual(2, sum(1 for x in guard["module_mocking"] if x["path"] == "suite.test.ts" and x["kind"] == "whole_module_mock"))
        self.assertIn(("test_mod.py", "<module>", "sys_modules_patch"), mm)
        self.assertIn(("test_mod.py", "test_many_patches", "stacked_patch_decorators"), mm)
        self.assertFalse(any(k[1] == "test_single_patch" for k in mm))
        self.assertTrue(all(x["action"] == "use-dependency-seam" for x in guard["module_mocking"]))

        qa = {(x["path"], x["symbol"], x["kind"]): x["action"] for x in guard["quadratic_accumulators"]}
        self.assertEqual("mutate-local-accumulator", qa[("api.ts", "slowReduceMap", "reduce_accumulator_copy")])
        self.assertEqual("mutate-local-accumulator", qa[("api.ts", "slowReduceArr", "reduce_accumulator_copy")])
        self.assertNotIn(("api.ts", "fastReduce", "reduce_accumulator_copy"), qa)
        self.assertEqual("mutate-local-accumulator", qa[("widget.dart", "slowFold", "fold_accumulator_copy")])
        self.assertNotIn(("widget.dart", "fastFold", "fold_accumulator_copy"), qa)
        self.assertEqual(2, sum(1 for x in guard["quadratic_accumulators"] if x["path"] == "worker.py" and x["symbol"] == "slow_loops"))
        self.assertFalse(any(x["symbol"] == "fast_loop" for x in guard["quadratic_accumulators"]))

        self.assertNotIn("SECRET_VALUE_MUST_NOT_LEAK", json.dumps(scan))

    def test_diff_catches_new_low_evidence_regressions(self) -> None:
        _init_git_repo(self.root)
        (self.root / "mod.ts").write_text(
            "export function sum(items: number[]) {\n  return items.reduce((acc, x) => acc + x, 0);\n}\n",
            encoding="utf-8",
        )
        (self.root / "mod.py").write_text(
            "def collect(items):\n    out = {}\n    for x in items:\n        out[x] = True\n    return out\n",
            encoding="utf-8",
        )
        (self.root / "suite.test.ts").write_text(
            'it("adds", () => {\n  expect(1 + 1).toBe(2);\n});\n',
            encoding="utf-8",
        )
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "clean base")

        (self.root / "mod.ts").write_text(
            """export function sum(items: number[], raw: unknown) {
  const user = raw as unknown as User;
  return items.reduce((acc, x) => ({ ...acc, [x]: user }), {});
}
""",
            encoding="utf-8",
        )
        (self.root / "mod.py").write_text(
            """def collect(items):
    out = {}
    for x in items:
        out = {**out, x: True}
    return out
""",
            encoding="utf-8",
        )
        (self.root / "suite.test.ts").write_text(
            """vi.mock("./db");
it("adds", () => {
  expect(1 + 1).toBe(2);
});
""",
            encoding="utf-8",
        )

        diff = run_diff(self.root, base="HEAD")
        actions = {item["action"] for item in diff["guardrail_regressions"]}
        signals = {item["signal"] for item in diff["guardrail_regressions"]}
        self.assertIn("justify-or-parse", actions)
        self.assertIn("mutate-local-accumulator", actions)
        self.assertIn("use-dependency-seam", actions)
        self.assertIn("chained_type_assertion", signals)
        self.assertIn("reduce_accumulator_copy", signals)
        self.assertIn("loop_accumulator_copy", signals)
        self.assertIn("whole_module_mock", signals)

        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().parent / "code_antipattern_probe.py"),
                "--project-root",
                str(self.root),
                "diff",
                "--base",
                "HEAD",
                "--fail-regression",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(1, proc.returncode)

    def test_diff_head_commit_range_ignores_unrelated_dirty_worktree(self) -> None:
        _init_git_repo(self.root)
        (self.root / "app.ts").write_text(
            "export function sum(items: number[]) {\n  return items.reduce((acc, x) => acc + x, 0);\n}\n",
            encoding="utf-8",
        )
        (self.root / "unrelated.py").write_text(
            "def clean():\n    return 1\n",
            encoding="utf-8",
        )
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "base")

        (self.root / "app.ts").write_text(
            """export function sum(items: number[], raw: unknown) {
  const user = raw as unknown as User;
  return items.reduce((acc, x) => ({ ...acc, [x]: user }), {});
}
""",
            encoding="utf-8",
        )
        _git(self.root, "add", "app.ts")
        _git(self.root, "commit", "-m", "bad commit")

        # Dirty unrelated file in working tree must be excluded when --head is explicit.
        (self.root / "unrelated.py").write_text(
            """def dirty_wip():
    try:
        raise NotImplementedError("wip")
    except Exception:
        return []
""",
            encoding="utf-8",
        )

        payload = run_diff(self.root, base="HEAD~1", head="HEAD")
        self.assertEqual("HEAD", payload["head"])
        self.assertEqual(1, payload["summary"]["files_checked"])
        actions = {item["action"] for item in payload["guardrail_regressions"]}
        self.assertEqual({"justify-or-parse", "mutate-local-accumulator"}, actions)
        self.assertTrue(all(item["path"] == "app.ts" for item in payload["regressions"] + payload["guardrail_regressions"]))

        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().parent / "code_antipattern_probe.py"),
                "--project-root",
                str(self.root),
                "diff",
                "--base",
                "HEAD~1",
                "--head",
                "HEAD",
                "--fail-regression",
                "--format",
                "markdown",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(1, proc.returncode)
        self.assertIn("Head: `HEAD`", proc.stdout)
        self.assertNotIn("unrelated.py", proc.stdout)

    def test_flaky_timer_and_type_redundant_test_signals_across_stacks(self) -> None:
        (self.root / "test_timers.py").write_text(
            """import asyncio
import time
import unittest
from unittest.mock import patch

SECRET_TIMER_TOKEN = "SECRET_TIMER_DO_NOT_LEAK"

def test_blocking_sleep():
    time.sleep(0.05)
    assert 1 + 1 == 2

async def test_async_sleep():
    await asyncio.sleep(0.1)
    assert True is not False

async def test_async_yield_zero():
    await asyncio.sleep(0)
    assert 2 + 2 == 4

@patch("time.sleep")
def test_patched_sleep(mock_sleep):
    time.sleep(5)
    assert mock_sleep is not None

def test_comment_and_string_ignored():
    msg = "time.sleep(99) asyncio.sleep(99)"
    # time.sleep(10)
    assert len(msg) > 0

def test_type_only_isinstance():
    val = "hello"
    assert isinstance(val, str)

def test_type_only_type_is():
    val = 42
    assert type(val) is int

class TypeTestCase(unittest.TestCase):
    def test_assert_isinstance_only(self):
        self.assertIsInstance("abc", str)

def test_behavior_and_type_kept():
    val = "hello"
    assert isinstance(val, str)
    assert val.upper() == "HELLO"

def test_not_none_allowed():
    val = object()
    assert val is not None
""",
            encoding="utf-8",
        )
        (self.root / "timers_and_types.test.ts").write_text(
            """const SECRET_TS = "SECRET_TS_DO_NOT_LEAK";

it("uses raw setTimeout", async () => {
  await setTimeout(() => {}, 100);
  expect(1).toBe(1);
});

it("uses promise setTimeout", async () => {
  await new Promise((r) => setTimeout(r, 50));
  expect(2).toBe(2);
});

it("uses sleep helper", async () => {
  await sleep(50);
  expect(3).toBe(3);
});

it("allows zero setTimeout", () => {
  setTimeout(() => {}, 0);
  // setTimeout(() => {}, 500)
  const note = "sleep(999) expect(typeof x).toBe('string')";
  expect(note.length).toBeGreaterThan(0);
});

it("type only typeof", () => {
  const x = "ok";
  expect(typeof x).toBe("string");
});

it("type only toBeTypeOf", () => {
  const x = 1;
  expect(x).toBeTypeOf("number");
});

it("type only toBeDefined", () => {
  const x = { ok: true };
  expect(x).toBeDefined();
});

it("behavior plus type ok", () => {
  const x = "ok";
  expect(typeof x).toBe("string");
  expect(x).toBe("ok");
});
""",
            encoding="utf-8",
        )
        (self.root / "fake_timers.test.ts").write_text(
            """vi.useFakeTimers();

it("advances fake timers safely", () => {
  setTimeout(() => {}, 100);
  expect(1 + 1).toBe(2);
});
""",
            encoding="utf-8",
        )
        (self.root / "plain.test.js").write_text(
            """it("untyped js runtime typeof allowed", () => {
  const x = "ok";
  expect(typeof x).toBe("string");
});
""",
            encoding="utf-8",
        )
        (self.root / "widget_test.dart").write_text(
            """void main() {
  test('real delayed timer', () async {
    await Future.delayed(Duration(milliseconds: 50));
    expect(1, 1);
  });

  test('zero duration allowed', () async {
    await Future.delayed(Duration.zero);
    expect(1, 1);
  });

  test('type only isA', () {
    final s = 'ok';
    expect(s, isA<String>());
  });

  test('behavior plus isA allowed', () {
    final s = 'ok';
    expect(s, isA<String>());
    expect(s, 'ok');
  });
}
""",
            encoding="utf-8",
        )
        (self.root / "fake_async_test.dart").write_text(
            """void main() {
  test('fakeAsync allowed', () {
    fakeAsync((async) {
      Future.delayed(Duration(milliseconds: 50));
      expect(1, 1);
    });
  });
}
""",
            encoding="utf-8",
        )
        (self.root / "sleep_test.rs").write_text(
            """#[test]
fn real_rust_sleep() {
    std::thread::sleep(std::time::Duration::from_millis(20));
    assert_eq!(2 + 2, 4);
}
""",
            encoding="utf-8",
        )
        (self.root / "paused_test.rs").write_text(
            """#[tokio::test(start_paused = true)]
async fn paused_tokio_sleep() {
    tokio::time::sleep(std::time::Duration::from_secs(5)).await;
    assert_eq!(2 + 2, 4);
}
""",
            encoding="utf-8",
        )
        (self.root / "suite.tests.ps1").write_text(
            """It "sleeps on wall clock" {
    Start-Sleep -Milliseconds 50
    $true | Should -BeTrue
}
""",
            encoding="utf-8",
        )

        scan = run_scan(self.root, top=50)
        summary = scan["summary"]
        guard = scan["ai_guardrails"]

        ft = {(x["path"], x["symbol"]): x for x in guard["flaky_timer_tests"]}
        self.assertIn(("test_timers.py", "test_blocking_sleep"), ft)
        self.assertIn(("test_timers.py", "test_async_sleep"), ft)
        self.assertNotIn(("test_timers.py", "test_async_yield_zero"), ft)
        self.assertNotIn(("test_timers.py", "test_patched_sleep"), ft)
        self.assertNotIn(("test_timers.py", "test_comment_and_string_ignored"), ft)

        ts_ft = [x for x in guard["flaky_timer_tests"] if x["path"] == "timers_and_types.test.ts"]
        self.assertEqual(3, len(ts_ft), ts_ft)
        self.assertFalse(any(x["path"] == "fake_timers.test.ts" for x in guard["flaky_timer_tests"]))

        dart_ft = [x for x in guard["flaky_timer_tests"] if x["path"] == "widget_test.dart"]
        self.assertEqual(1, len(dart_ft), dart_ft)
        self.assertFalse(any(x["path"] == "fake_async_test.dart" for x in guard["flaky_timer_tests"]))

        self.assertIn(("sleep_test.rs", "real_rust_sleep"), ft)
        self.assertFalse(any(x["path"] == "paused_test.rs" for x in guard["flaky_timer_tests"]))
        self.assertEqual(1, sum(1 for x in guard["flaky_timer_tests"] if x["path"] == "suite.tests.ps1"))
        self.assertTrue(all(x["action"] == "stabilize-or-prune-test" for x in guard["flaky_timer_tests"]))
        self.assertEqual(len(guard["flaky_timer_tests"]), summary["flaky_timer_tests"])

        tr = {(x["path"], x["symbol"]): x for x in guard["type_redundant_tests"]}
        self.assertIn(("test_timers.py", "test_type_only_isinstance"), tr)
        self.assertIn(("test_timers.py", "test_type_only_type_is"), tr)
        self.assertIn(("test_timers.py", "TypeTestCase::test_assert_isinstance_only"), tr)
        self.assertNotIn(("test_timers.py", "test_behavior_and_type_kept"), tr)
        self.assertNotIn(("test_timers.py", "test_not_none_allowed"), tr)

        ts_tr = [x for x in guard["type_redundant_tests"] if x["path"] == "timers_and_types.test.ts"]
        self.assertEqual(3, len(ts_tr), ts_tr)
        self.assertFalse(any(x["path"] == "plain.test.js" for x in guard["type_redundant_tests"]))

        dart_tr = [x for x in guard["type_redundant_tests"] if x["path"] == "widget_test.dart"]
        self.assertEqual(1, len(dart_tr), dart_tr)
        self.assertTrue(all(x["action"] == "prune-or-strengthen-test" and x.get("advisory") is True for x in guard["type_redundant_tests"]))
        self.assertEqual(len(guard["type_redundant_tests"]), summary["type_redundant_tests"])

        probe_script = Path(__file__).resolve().parent / "code_antipattern_probe.py"
        md = subprocess.run(
            [sys.executable, str(probe_script), "--project-root", str(self.root), "scan", "--format", "markdown"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("Flaky timer tests:", md.stdout)
        self.assertIn("Type-redundant tests (advisory):", md.stdout)
        self.assertNotIn("SECRET_TIMER_DO_NOT_LEAK", md.stdout)
        self.assertNotIn("SECRET_TS_DO_NOT_LEAK", md.stdout)

    def test_diff_catches_new_flaky_timer_and_type_redundant_tests(self) -> None:
        _init_git_repo(self.root)
        (self.root / "sample.test.ts").write_text(
            'it("adds", () => {\n  expect(1 + 1).toBe(2);\n});\n',
            encoding="utf-8",
        )
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "clean base")

        (self.root / "sample.test.ts").write_text(
            """it("sleeps", async () => {
  await setTimeout(() => {}, 100);
  expect(1 + 1).toBe(2);
});

it("checks type only", () => {
  const res = "ok";
  expect(res).toBeTypeOf("string");
});
""",
            encoding="utf-8",
        )

        diff = run_diff(self.root, base="HEAD")
        actions = {item["action"] for item in diff["guardrail_regressions"]}
        signals = {item["signal"] for item in diff["guardrail_regressions"]}
        self.assertIn("stabilize-or-prune-test", actions)
        self.assertIn("prune-or-strengthen-test", actions)
        self.assertIn("wall_clock_sleep_test", signals)
        self.assertIn("type_only_assertion", signals)

        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().parent / "code_antipattern_probe.py"),
                "--project-root",
                str(self.root),
                "diff",
                "--base",
                "HEAD",
                "--fail-regression",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(1, proc.returncode)

    def test_log_and_swallow_ts_expect_error_any_and_disabled_focused_tests(self) -> None:
        (self.root / "errors.py").write_text(
            """import logging

logger = logging.getLogger(__name__)

def bad_print_swallow():
    try:
        return 1
    except Exception as err:
        print(err)
        return None

def bare_print_swallow():
    try:
        return 1
    except ValueError as err:
        print("failed", err)

def ok_logger_fallback():
    try:
        return 1
    except Exception as err:
        logger.warning("ok: %s", err)
        return None

def ok_rethrow_after_print():
    try:
        return 1
    except Exception as err:
        print(err)
        raise
""",
            encoding="utf-8",
        )
        (self.root / "typed_and_errors.ts").write_text(
            """export function logSwallowTs() {
  try {
    return 1;
  } catch (err) {
    console.log("oops", err);
    return null;
  }
}

export function logErrorOk() {
  try {
    return 1;
  } catch (err) {
    console.error(err);
    return null;
  }
}

export function logRethrowOk() {
  try {
    return 1;
  } catch (err) {
    console.log(err);
    throw err;
  }
}

// @ts-expect-error fix later
export const badExpectError = 1;

// @ts-expect-error upstream issue #412
export const okExpectError = 2;

export function leakyTypes(raw: any): Record<string, any> {
  const items: any[] = [];
  // SAFETY: upstream runtime check ensures shape
  const trusted: any = raw;
  return { raw, items, trusted };
}
""",
            encoding="utf-8",
        )
        (self.root / "client.dart").write_text(
            """void runCatch() {
  try {
    print("work");
  } catch (e) {
    print(e);
    return;
  }
}
""",
            encoding="utf-8",
        )
        (self.root / "test_skips.py").write_text(
            """import unittest

@unittest.skip
def test_bare_unittest_skip():
    assert True

@unittest.skip("blocked on upstream ticket #99")
def test_reasoned_unittest_skip():
    assert True

@unittest.skipIf(True, "platform guard")
def test_conditional_skip():
    assert True

class TestSuiteSkip:
    @pytest.mark.skip()
    def test_empty_pytest_skip(self):
        assert 1 == 1
""",
            encoding="utf-8",
        )
        (self.root / "suite_filters.test.ts").write_text(
            """describe.only("focused suite", () => {
  it.only("focused case", () => {
    expect(1 + 1).toBe(2);
  });
});

it.skip("skipped without reason", () => {
  expect(1 + 1).toBe(2);
});

// upstream issue #77
it.skip("skipped with issue ref", () => {
  expect(1 + 1).toBe(2);
});
""",
            encoding="utf-8",
        )
        (self.root / "skip_test.dart").write_text(
            """void main() {
  test('unjustified dart skip', () {
    expect(1, 1);
  }, skip: true);

  test('reasoned dart skip', () {
    expect(1, 1);
  }, skip: 'upstream bug #12');
}
""",
            encoding="utf-8",
        )
        (self.root / "ignore_test.rs").write_text(
            """#[test]
#[ignore]
fn bare_ignored() {
    assert_eq!(1, 1);
}

#[test]
#[ignore = "requires live device"]
fn reasoned_ignored() {
    assert_eq!(1, 1);
}
""",
            encoding="utf-8",
        )

        scan = run_scan(self.root, top=50)
        summary = scan["summary"]
        guard = scan["ai_guardrails"]

        sf = {(x["path"], x["symbol"]): x.get("kind") for x in guard["silent_fallbacks"]}
        self.assertEqual("log_and_swallow", sf[("errors.py", "bad_print_swallow")])
        self.assertEqual("log_and_swallow", sf[("errors.py", "bare_print_swallow")])
        self.assertNotIn(("errors.py", "ok_logger_fallback"), sf)
        self.assertNotIn(("errors.py", "ok_rethrow_after_print"), sf)
        self.assertEqual("log_and_swallow", sf[("typed_and_errors.ts", "logSwallowTs")])
        self.assertNotIn(("typed_and_errors.ts", "logErrorOk"), sf)
        self.assertNotIn(("typed_and_errors.ts", "logRethrowOk"), sf)
        self.assertEqual("log_and_swallow", sf[("client.dart", "runCatch")])

        utb = [(x["path"], x["symbol"], x["kind"]) for x in guard["unsafe_type_bypasses"]]
        self.assertIn(("typed_and_errors.ts", "<module>", "unjustified_ts_expect_error"), utb)
        self.assertEqual(1, sum(1 for item in utb if item[2] == "unjustified_ts_expect_error"))
        self.assertEqual(2, sum(1 for item in utb if item[2] == "explicit_any_annotation"))

        df_items = guard["disabled_or_focused_tests"]
        df = {(x["path"], x["symbol"], x["kind"]) for x in df_items}
        self.assertIn(("test_skips.py", "test_bare_unittest_skip", "unjustified_skipped_test"), df)
        self.assertIn(("test_skips.py", "TestSuiteSkip::test_empty_pytest_skip", "unjustified_skipped_test"), df)
        self.assertFalse(any(x[1] == "test_reasoned_unittest_skip" for x in df))
        self.assertFalse(any(x[1] == "test_conditional_skip" for x in df))
        self.assertEqual(2, sum(1 for x in df_items if x["path"] == "suite_filters.test.ts" and x["kind"] == "focused_test_only"))
        self.assertEqual(1, sum(1 for x in df_items if x["path"] == "suite_filters.test.ts" and x["kind"] == "unjustified_skipped_test"))
        self.assertEqual(1, sum(1 for x in df_items if x["path"] == "skip_test.dart"))
        self.assertEqual(1, sum(1 for x in df_items if x["path"] == "ignore_test.rs"))
        self.assertEqual(len(df_items), summary["disabled_or_focused_tests"])

    def test_diff_catches_disabled_test_and_log_swallow_regressions(self) -> None:
        _init_git_repo(self.root)
        (self.root / "handler.ts").write_text("export function ok() { return 1; }\n", encoding="utf-8")
        (self.root / "unit.test.ts").write_text('it("works", () => { expect(1).toBe(1); });\n', encoding="utf-8")
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "base")

        (self.root / "handler.ts").write_text(
            """// @ts-expect-error
export function ok(raw: any) {
  try {
    return raw;
  } catch (err) {
    console.log(err);
    return null;
  }
}
""",
            encoding="utf-8",
        )
        (self.root / "unit.test.ts").write_text(
            'it.only("works", () => { expect(1).toBe(1); });\n',
            encoding="utf-8",
        )
        diff = run_diff(self.root, base="HEAD")
        signals = {item["signal"] for item in diff["guardrail_regressions"]}
        self.assertIn("log_and_swallow", signals)
        self.assertIn("unjustified_ts_expect_error", signals)
        self.assertIn("explicit_any_annotation", signals)
        self.assertIn("focused_test_only", signals)

    def test_git_option_injection_rejected(self) -> None:
        _init_git_repo(self.root)
        (self.root / "sample.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "base")

        self.assertIsNone(_git_show_text(self.root, "--upload-pack=evil", "sample.py"))
        self.assertIsNone(_git_show_text(self.root, "HEAD", "--help"))
        with self.assertRaises(ValueError):
            run_diff(self.root, base="--upload-pack=evil")

    def test_ai_code_slop_detectors_positive_and_negative(self) -> None:
        (self.root / "slop.py").write_text(
            """from typing import TYPE_CHECKING

# ... rest of code unchanged
def bad_py(items=[], mapping=dict()):
    import json
    if TYPE_CHECKING:
        import typing
    try:
        import optional_mod
    except ImportError:
        optional_mod = None
    # lazy: only needed in rare branch
    import pathlib
    try:
        return json.dumps(items)
    except ValueError as err:
        raise err

def ok_py(items=None):
    note = "# ... rest of code unchanged"
    # Certainly! Here's the updated implementation
    try:
        return note
    except ValueError as err:
        raise ValueError("wrapped") from err
""",
            encoding="utf-8",
        )
        (self.root / "index.ts").write_text(
            """export * from './alpha';
export * from './beta';
""",
            encoding="utf-8",
        )
        (self.root / "public").mkdir()
        (self.root / "public" / "index.ts").write_text(
            """// public-entrypoint
export * from './api';
""",
            encoding="utf-8",
        )
        (self.root / "slop.ts").write_text(
            """// Certainly! Here's the updated code
export function build(flag: boolean, ready: boolean, fn: () => number) {
  const obj = { ...(flag ? { a: 1 } : {}) };
  const ok = ready ? true : false;
  const redundant = Boolean(ready === true);
  try {
    return fn() + (ok && redundant ? Object.keys(obj).length : 0);
  } catch (err) {
    throw err;
  }
}
""",
            encoding="utf-8",
        )
        (self.root / "widget.dart").write_text(
            """class BadState extends State<MyWidget> {
  final TextEditingController _ctrl = TextEditingController();
  void run() {
    try {
      _ctrl.clear();
    } catch (e) {
      rethrow;
    }
  }
}

class GoodState extends State<MyWidget> {
  final FocusNode _node = FocusNode();
  @override
  void dispose() {
    _node.dispose();
    super.dispose();
  }
  void run() {
    try {
      _node.unfocus();
    } on StateError catch (e) {
      rethrow;
    } catch (e) {
      logError(e);
    }
  }
}
""",
            encoding="utf-8",
        )

        scan = run_scan(self.root, top=50)
        slop = scan["ai_guardrails"]["ai_code_slop"]
        self.assertEqual(len(slop), scan["summary"]["ai_code_slop"])
        entries = {(x["path"], x["symbol"], x["kind"]) for x in slop}

        # Python positives & negatives
        self.assertIn(("slop.py", "<module>", "elision_or_chat_artifact"), entries)
        self.assertIn(("slop.py", "ok_py", "elision_or_chat_artifact"), entries)
        self.assertEqual(2, sum(1 for x in slop if x["path"] == "slop.py" and x["kind"] == "mutable_default_argument"))
        self.assertEqual(1, sum(1 for x in slop if x["path"] == "slop.py" and x["kind"] == "unguarded_inline_import"))
        self.assertEqual(1, sum(1 for x in slop if x["path"] == "slop.py" and x["kind"] == "useless_catch_rethrow"))
        self.assertFalse(any(x["symbol"] == "ok_py" and x["kind"] == "useless_catch_rethrow" for x in slop))

        # TypeScript positives & negatives
        self.assertEqual(2, sum(1 for x in slop if x["path"] == "index.ts" and x["kind"] == "wildcard_barrel_reexport"))
        self.assertFalse(any(x["path"] == "public/index.ts" for x in slop))
        self.assertIn(("slop.ts", "<module>", "elision_or_chat_artifact"), entries)
        self.assertIn(("slop.ts", "build", "conditional_empty_object_spread"), entries)
        self.assertEqual(2, sum(1 for x in slop if x["path"] == "slop.ts" and x["kind"] == "redundant_boolean_expression"))
        self.assertIn(("slop.ts", "build", "useless_catch_rethrow"), entries)

        # Dart positives & negatives
        self.assertIn(("widget.dart", "BadState", "undisposed_flutter_controller"), entries)
        self.assertIn(("widget.dart", "run", "useless_catch_rethrow"), entries)
        self.assertFalse(any(x["symbol"] == "GoodState" for x in slop))

    def test_diff_catches_ai_code_slop_regressions(self) -> None:
        _init_git_repo(self.root)
        (self.root / "app.ts").write_text("export function f(x: boolean) { return x; }\n", encoding="utf-8")
        (self.root / "app.test.ts").write_text('it("ok", () => { expect(1).toBe(1); });\n', encoding="utf-8")
        _git(self.root, "add", ".")
        _git(self.root, "commit", "-m", "base")

        (self.root / "app.ts").write_text(
            "export function f(x: boolean) { return x ? true : false; }\n",
            encoding="utf-8",
        )
        (self.root / "app.test.ts").write_text(
            '// ... rest of code unchanged\nit("ok", () => { expect(1).toBe(1); });\n',
            encoding="utf-8",
        )
        diff = run_diff(self.root, base="HEAD")
        signals = {item["signal"] for item in diff["guardrail_regressions"]}
        self.assertIn("redundant_boolean_expression", signals)
        self.assertIn("elision_or_chat_artifact", signals)


if __name__ == "__main__":
    unittest.main()
