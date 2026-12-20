import base64
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import shipglows_required_gate as gate


class RequiredGateContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.project = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, relative: str, content: str = "") -> Path:
        path = self.project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def configured_contract(self) -> gate.ProjectContract:
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "production_branch": "main",
                "lanes": [
                    {"id": "app", "runtime": "flutter", "flutter_version": "3.47.1", "root": "app", "paths": ["app/**"], "commands": ["flutter analyze", "flutter test"]},
                    {"id": "site", "runtime": "node", "node_version": "24", "root": "site", "paths": ["site/**"], "commands": ["npm ci", "npm run check"]},
                ],
            }),
        )
        return gate.inspect_project(self.project)

    def test_gate_always_on_without_top_level_paths(self):
        workflow = gate.render_workflow(self.configured_contract())
        self.assertIn("name: ShipGlows required gate", workflow)
        self.assertIn("    runs-on: blacksmith-4vcpu-ubuntu-2404", workflow)
        self.assertIn('"on":\n  push:', workflow)
        self.assertIn("  pull_request:", workflow)
        self.assertIn("  workflow_dispatch:", workflow)
        self.assertNotRegex(workflow, r"(?m)^  paths(?:-ignore)?:")

    def test_path_selectivity_stays_inside_always_running_job(self):
        contract = self.configured_contract()
        workflow = gate.render_workflow(contract)
        self.assertIn("steps.impact.outputs['app'] == 'true'", workflow)
        self.assertIn("steps.impact.outputs['site'] == 'false'", workflow)
        self.assertIn("No site impact; lane intentionally skipped.", workflow)
        self.assertEqual({"app": False, "site": True}, gate.classify_changed_paths(contract, ["site/src/page.ts"]))
        self.assertEqual({"app": True, "site": True}, gate.classify_changed_paths(contract, [gate.WORKFLOW_RELATIVE.as_posix()]))

    def test_generate_then_audit_is_compliant(self):
        self.configured_contract()
        result = gate.main(["generate", "--project", str(self.project)])
        self.assertEqual(0, result)
        audit = gate.audit_project(self.project)
        self.assertTrue(audit["compliant"], audit["findings"])

    def test_audit_reports_drift(self):
        contract = self.configured_contract()
        path = self.write(str(gate.WORKFLOW_RELATIVE), gate.render_workflow(contract) + "# drift\n")
        self.assertTrue(path.exists())
        result = gate.audit_project(self.project)
        self.assertFalse(result["compliant"])
        self.assertIn("workflow drift: regenerate the canonical workflow", result["findings"])

    def test_audit_names_top_level_path_filter_deadlock(self):
        self.configured_contract()
        self.write(str(gate.WORKFLOW_RELATIVE), 'name: bad\n"on":\n  paths:\n    - app/**\n')
        result = gate.audit_project(self.project)
        self.assertIn("top-level path filter can deadlock the required status", result["findings"])

    def test_detects_node_and_flutter_lanes(self):
        self.write("site/package.json", json.dumps({"scripts": {"check": "astro check", "test:unit": "node --test", "build": "astro build"}}))
        self.write("site/pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
        self.write(".node-version", "24\n")
        self.write("app/pubspec.yaml", "name: app\n")
        self.write("app/test/example_test.dart", "void main() {}\n")
        contract = gate.inspect_project(self.project)
        self.assertEqual(["app-flutter", "site-node"], sorted(lane.id for lane in contract.lanes))
        self.assertEqual(gate.DEFAULT_RUNNER, contract.runner)
        app_lane = next(lane for lane in contract.lanes if lane.id == "app-flutter")
        site = next(lane for lane in contract.lanes if lane.id == "site-node")
        self.assertEqual(("corepack enable && pnpm install --frozen-lockfile", "pnpm run check", "pnpm run test:unit", "pnpm run build"), site.commands)
        self.assertEqual("24", site.node_version)
        self.assertEqual("stable", app_lane.flutter_version)
        self.assertNotIn("dart analyze", app_lane.commands)
        self.assertIn('node-version: "24"', gate.render_workflow(contract))
        self.assertIn(f"    runs-on: {gate.DEFAULT_RUNNER}", gate.render_workflow(contract))

    def test_flutter_lane_with_plugins_adds_dart_analyze(self):
        self.write("app/pubspec.yaml", "name: app\n")
        self.write("app/analysis_options.yaml", "plugins:\n  shipglows_design_lints:\n    path: ../lints\n")
        self.write("app/test/example_test.dart", "void main() {}\n")
        contract = gate.inspect_project(self.project)
        app_lane = next(lane for lane in contract.lanes if lane.id == "app-flutter")
        self.assertIn("dart analyze", app_lane.commands)

    def test_detects_node_version_from_package_engines(self):
        self.write("package.json", json.dumps({"engines": {"node": ">=24.0.0 <25"}, "scripts": {"test": "node --test"}}))
        self.write("package-lock.json", "{}")
        contract = gate.inspect_project(self.project)
        self.assertEqual(">=24.0.0 <25", contract.lanes[0].node_version)
        self.assertIn('node-version: ">=24.0.0 <25"', gate.render_workflow(contract))

    def test_rendered_flutter_lane_uses_explicit_flutter_version(self):
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "production_branch": "main",
                "lanes": [
                    {"id": "app", "runtime": "flutter", "flutter_version": "3.47.1", "root": "app", "paths": ["app/**"], "commands": ["flutter analyze", "flutter test"]},
                ],
            }),
        )
        contract = gate.inspect_project(self.project)
        self.assertEqual("3.47.1", contract.lanes[0].flutter_version)
        self.assertIn('flutter-version: "3.47.1"', gate.render_workflow(contract))

    def test_project_can_select_a_blacksmith_runner(self):
        config = {
            "runner": "blacksmith-2vcpu-ubuntu-2404",
            "lanes": [
                {"id": "app", "runtime": "flutter", "root": "app", "paths": ["app/**"], "commands": ["flutter test"]},
            ],
        }
        self.write(".shipglows/required-gate.json", json.dumps(config))
        contract = gate.inspect_project(self.project)
        self.assertEqual("blacksmith-2vcpu-ubuntu-2404", contract.runner)
        self.assertIn("    runs-on: blacksmith-2vcpu-ubuntu-2404", gate.render_workflow(contract))

    def test_non_blacksmith_runner_is_rejected(self):
        config = {
            "runner": "ubuntu-latest",
            "lanes": [
                {"id": "app", "runtime": "flutter", "root": "app", "paths": ["app/**"], "commands": ["flutter test"]},
            ],
        }
        self.write(".shipglows/required-gate.json", json.dumps(config))
        with self.assertRaisesRegex(gate.GateError, "must be a Blacksmith runner"):
            gate.inspect_project(self.project)

    def test_rejects_node_lane_without_declared_version(self):
        self.write("package.json", json.dumps({"scripts": {"test": "node --test"}}))
        self.write("package-lock.json", "{}")
        with self.assertRaisesRegex(gate.GateError, "declare Node"):
            gate.inspect_project(self.project)

    def test_reads_declared_production_branch(self):
        self.write("CLAUDE.md", "## ShipGlows Delivery Policy\n\n- production_branch: stable\n")
        self.write("package.json", json.dumps({"engines": {"node": "24"}, "scripts": {"check": "node --check index.js"}}))
        self.write("package-lock.json", "{}")
        self.assertEqual("stable", gate.inspect_project(self.project).production_branch)

    def test_unsafe_custom_command_is_rejected(self):
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({"lanes": [{"id": "bad", "runtime": "shell", "paths": ["**"], "commands": ["firebase deploy"]}]}),
        )
        with self.assertRaisesRegex(gate.GateError, "forbidden command"):
            gate.inspect_project(self.project)

    def test_ruleset_plan_preserves_rules_and_requires_proven_check(self):
        contract = self.configured_contract()
        workflow = gate.render_workflow(contract)
        self.write(str(gate.WORKFLOW_RELATIVE), workflow)
        ruleset = {"id": 42, "name": "main", "target": "branch", "enforcement": "active", "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}}, "rules": [{"type": "required_signatures"}]}
        remote = {"encoding": "base64", "content": base64.b64encode(workflow.encode()).decode()}
        with mock.patch.object(gate, "gh_api", side_effect=[remote, {"check_runs": [{"name": gate.REQUIRED_CHECK, "conclusion": "success"}]}, ruleset]):
            plan = gate.build_ruleset_plan(self.project, "owner/repo", 42)
        types = {rule["type"] for rule in plan["payload"]["rules"]}
        self.assertTrue({"required_signatures", "deletion", "non_fast_forward", "pull_request", "required_status_checks"}.issubset(types))

    def test_ruleset_plan_fails_before_protecting_unproven_check(self):
        contract = self.configured_contract()
        workflow = gate.render_workflow(contract)
        self.write(str(gate.WORKFLOW_RELATIVE), workflow)
        remote = {"encoding": "base64", "content": base64.b64encode(workflow.encode()).decode()}
        with mock.patch.object(gate, "gh_api", side_effect=[remote, {"check_runs": []}]):
            with self.assertRaisesRegex(gate.GateError, "No successful"):
                gate.build_ruleset_plan(self.project, "owner/repo", 42)

    def test_ruleset_plan_rejects_remote_workflow_drift(self):
        contract = self.configured_contract()
        workflow = gate.render_workflow(contract)
        self.write(str(gate.WORKFLOW_RELATIVE), workflow)
        remote = {"encoding": "base64", "content": base64.b64encode((workflow + "# drift\n").encode()).decode()}
        with mock.patch.object(gate, "gh_api", return_value=remote):
            with self.assertRaisesRegex(gate.GateError, "does not match"):
                gate.build_ruleset_plan(self.project, "owner/repo", 42)

    def test_ruleset_plan_rejects_wrong_branch_scope(self):
        contract = self.configured_contract()
        workflow = gate.render_workflow(contract)
        self.write(str(gate.WORKFLOW_RELATIVE), workflow)
        remote = {"encoding": "base64", "content": base64.b64encode(workflow.encode()).decode()}
        checks = {"check_runs": [{"name": gate.REQUIRED_CHECK, "conclusion": "success"}]}
        ruleset = {"name": "release", "target": "branch", "conditions": {"ref_name": {"include": ["refs/heads/release"]}}, "rules": []}
        with mock.patch.object(gate, "gh_api", side_effect=[remote, checks, ruleset]):
            with self.assertRaisesRegex(gate.GateError, "does not target production branch"):
                gate.build_ruleset_plan(self.project, "owner/repo", 42)

    def test_apply_requires_exact_confirmation(self):
        with mock.patch.object(gate, "build_ruleset_plan", return_value={"payload": {}}), mock.patch.object(gate, "gh_api") as api, contextlib.redirect_stderr(io.StringIO()):
            result = gate.main(["ruleset-apply", "--project", str(self.project), "--repository", "owner/repo", "--ruleset-id", "42", "--confirm", "no"])
        self.assertEqual(2, result)
        api.assert_not_called()

    def manual_contract(self) -> gate.ProjectContract:
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "production_branch": "main",
                "trigger": "manual",
                "lanes": [{"id": "site", "runtime": "shell", "root": "site", "paths": ["site/**"], "commands": ["npm run check"]}],
            }),
        )
        return gate.inspect_project(self.project)

    def test_auto_trigger_is_the_default(self):
        contract = self.configured_contract()
        self.assertEqual("auto", contract.trigger)
        self.assertIn("  pull_request:", gate.render_workflow(contract))

    def test_manual_trigger_renders_dispatch_only(self):
        contract = self.manual_contract()
        workflow = gate.render_workflow(contract)
        self.assertEqual("manual", contract.trigger)
        self.assertIn('"on":\n  workflow_dispatch:\n', workflow)
        self.assertNotRegex(workflow, r"(?m)^  (push|pull_request):")
        self.assertIn("name: ShipGlows required gate", workflow)

    def test_manual_generate_then_audit_is_compliant(self):
        self.manual_contract()
        self.assertEqual(0, gate.main(["generate", "--project", str(self.project)]))
        audit = gate.audit_project(self.project)
        self.assertTrue(audit["compliant"], audit["findings"])
        self.assertEqual("manual", audit["trigger"])

    def test_auto_to_manual_regeneration_removes_automatic_triggers(self):
        self.configured_contract()
        self.assertEqual(0, gate.main(["generate", "--project", str(self.project)]))
        self.manual_contract()
        self.assertEqual(0, gate.main(["generate", "--project", str(self.project)]))
        self.assertNotRegex((self.project / gate.WORKFLOW_RELATIVE).read_text(encoding="utf-8"), r"(?m)^  (push|pull_request):")

    def test_invalid_trigger_is_rejected(self):
        self.write(".shipglows/required-gate.json", json.dumps({"trigger": "nightly", "lanes": [{"id": "site", "runtime": "shell", "paths": ["**"], "commands": ["npm test"]}]}))
        with self.assertRaisesRegex(gate.GateError, "Invalid gate trigger"):
            gate.inspect_project(self.project)

    def test_manual_gate_cannot_be_ruleset_protected(self):
        contract = self.manual_contract()
        self.write(str(gate.WORKFLOW_RELATIVE), gate.render_workflow(contract))
        with mock.patch.object(gate, "gh_api") as api:
            with self.assertRaisesRegex(gate.GateError, "Manual gate cannot be a required status check"):
                gate.build_ruleset_plan(self.project, "owner/repo", 42)
        api.assert_not_called()

    def test_manual_audit_flags_remote_ruleset_still_requiring_the_check(self):
        self.manual_contract()
        self.write(str(gate.WORKFLOW_RELATIVE), gate.render_workflow(gate.inspect_project(self.project)))
        ruleset = {"rules": [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": gate.REQUIRED_CHECK}]}}]}
        argv = ["audit", "--project", str(self.project), "--repository", "owner/repo", "--ruleset-id", "42", "--format", "json"]
        with mock.patch.object(gate, "gh_api", return_value=ruleset) as api, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(1, gate.main(argv))
        api.assert_called_once_with("owner/repo", "rulesets/42")
        self.assertIn("still requires", json.loads(out.getvalue())["findings"][0])

    def test_manual_audit_passes_when_remote_ruleset_has_no_gate_check(self):
        self.manual_contract()
        self.write(str(gate.WORKFLOW_RELATIVE), gate.render_workflow(gate.inspect_project(self.project)))
        with mock.patch.object(gate, "gh_api", return_value={"rules": []}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, gate.main(["audit", "--project", str(self.project), "--repository", "owner/repo", "--ruleset-id", "42"]))

    def test_auto_audit_never_calls_the_remote_ruleset(self):
        self.configured_contract()
        self.write(str(gate.WORKFLOW_RELATIVE), gate.render_workflow(gate.inspect_project(self.project)))
        with mock.patch.object(gate, "gh_api") as api, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, gate.main(["audit", "--project", str(self.project), "--repository", "owner/repo", "--ruleset-id", "42"]))
        api.assert_not_called()

    def test_owner_surfaces_share_the_canonical_policy(self):
        root = Path(__file__).resolve().parents[1]
        delivery = (root / "skills/references/project-delivery-policy.md").read_text(encoding="utf-8")
        bootstrap = (root / "skills/305-sg-init/references/bootstrap-entrypoint-and-dev-mode.md").read_text(encoding="utf-8")
        hygiene = (root / "skills/010-sg-technical/references/github-hygiene-playbook.md").read_text(encoding="utf-8")
        verification = (root / "skills/103-sg-verify/references/verification-ci.md").read_text(encoding="utf-8")
        for surface in (delivery, bootstrap, hygiene, verification):
            self.assertIn("managed-project-ci-policy.md", surface)
            self.assertIn(gate.REQUIRED_CHECK, surface)
        self.assertIn("install plus prove", delivery)
        self.assertIn("ruleset-plan", hygiene)
        self.assertIn("no-impact", verification)

    def test_check_pins_disabled_by_default_without_sibling_engines(self):
        contract = self.configured_contract()
        self.assertFalse(contract.check_pins)
        workflow = gate.render_workflow(contract)
        self.assertNotIn("Check shared engine pins and lockfiles", workflow)
        self.assertFalse(gate.audit_project(self.project)["check_pins"])

    def test_check_pins_emitted_and_executable_when_engines_present(self):
        import re
        import subprocess
        import sys
        import textwrap

        self.write(
            "site/package.json",
            json.dumps({
                "engines": {"node": "24"},
                "packageManager": "pnpm@10.0.0",
                "scripts": {"check": "astro check"},
                "dependencies": {"@shipglows/astro-content": "link:../../shipglows-astro-engine/packages/content"},
            }),
        )
        self.write("site/pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
        self.write("site/engine-refs", f"astro-engine {'a' * 40}\n")
        contract = gate.inspect_project(self.project)
        self.assertTrue(contract.check_pins)
        workflow = gate.render_workflow(contract)
        self.assertIn("Check shared engine pins and lockfiles", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertTrue(gate.audit_project(self.project)["check_pins"])

        # Execute the exact generated inline Python snippet on compliant and broken fixtures
        marker = "      - name: Check shared engine pins and lockfiles\n        shell: bash\n        run: |\n          python - <<'PY'\n"
        start = workflow.index(marker) + len(marker)
        end = workflow.index("\n          PY\n", start)
        snippet = textwrap.dedent(workflow[start:end])

        ok_proc = subprocess.run([sys.executable, "-c", snippet], cwd=self.project, capture_output=True, text=True)
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr + ok_proc.stdout)

        # Break engine-refs and add duplicate lockfile
        self.write("site/engine-refs", "astro-engine main\n")
        self.write("site/package-lock.json", "{}\n")
        bad_proc = subprocess.run([sys.executable, "-c", snippet], cwd=self.project, capture_output=True, text=True)
        self.assertNotEqual(bad_proc.returncode, 0)
        self.assertIn("invalid SHA", bad_proc.stderr)
        self.assertIn("multiple lockfiles", bad_proc.stderr)

        # Explicit check_pins=false override in required-gate.json
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "check_pins": False,
                "lanes": [{"id": "site", "runtime": "node", "node_version": "24", "root": "site", "paths": ["site/**"], "commands": ["pnpm run check"]}],
            }),
        )
        self.assertFalse(gate.inspect_project(self.project).check_pins)

    def test_allow_github_hosted_runner_opt_in(self):
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "runner": "ubuntu-latest",
                "allow_github_hosted_runner": True,
                "lanes": [{"id": "web", "runtime": "node", "node_version": "24", "root": ".", "paths": ["**"], "commands": ["npm test"]}],
            }),
        )
        contract = gate.inspect_project(self.project)
        self.assertEqual("ubuntu-latest", contract.runner)
        workflow = gate.render_workflow(contract)
        self.assertIn("    runs-on: ubuntu-latest", workflow)
        self.assertIn(f"actions/setup-node@{gate.SETUP_NODE_PIN}", workflow)

        # Arbitrary non-GitHub-hosted label stays rejected even with opt-in
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "runner": "self-hosted-custom",
                "allow_github_hosted_runner": True,
                "lanes": [{"id": "web", "runtime": "shell", "paths": ["**"], "commands": ["true"]}],
            }),
        )
        with self.assertRaisesRegex(gate.GateError, "must be a Blacksmith runner"):
            gate.inspect_project(self.project)

        # Non-boolean flag rejected
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "runner": "ubuntu-latest",
                "allow_github_hosted_runner": "yes",
                "lanes": [{"id": "web", "runtime": "shell", "paths": ["**"], "commands": ["true"]}],
            }),
        )
        with self.assertRaisesRegex(gate.GateError, "allow_github_hosted_runner must be a boolean"):
            gate.inspect_project(self.project)

    def test_engine_setup_renders_scoped_deploy_keys_and_validates(self):
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "lanes": [
                    {
                        "id": "app-flutter",
                        "runtime": "flutter",
                        "flutter_version": "3.47.1",
                        "root": "app",
                        "paths": ["app/**"],
                        "commands": ["flutter pub get", "flutter test"],
                        "engine_setup": {
                            "name": "Provide shared engines for app-flutter",
                            "command": "bash ./scripts/configure-private-dependencies.sh",
                            "working_directory": "app",
                            "deploy_keys": ["ENGINE_DEPLOY_KEY_APP_ENGINE", "ENGINE_DEPLOY_KEY_ASTRO_ENGINE"],
                            "security_ok_comments": {
                                "ENGINE_DEPLOY_KEY_ASTRO_ENGINE": "# sg-security-ok: [fp:57184fbbf6c2] step-scoped deploy key"
                            },
                        },
                    }
                ],
            }),
        )
        contract = gate.inspect_project(self.project)
        workflow = gate.render_workflow(contract)
        self.assertIn("      - name: Provide shared engines for app-flutter\n", workflow)
        self.assertIn('        working-directory: "app"\n', workflow)
        self.assertIn("          ENGINE_DEPLOY_KEY_APP_ENGINE: ${{ secrets.ENGINE_DEPLOY_KEY_APP_ENGINE }}\n", workflow)
        self.assertIn("          # sg-security-ok: [fp:57184fbbf6c2] step-scoped deploy key\n", workflow)
        self.assertIn("          ENGINE_DEPLOY_KEY_ASTRO_ENGINE: ${{ secrets.ENGINE_DEPLOY_KEY_ASTRO_ENGINE }}\n", workflow)
        self.assertLess(workflow.index("Set up Flutter for app-flutter"), workflow.index("Provide shared engines for app-flutter"))
        self.assertLess(workflow.index("Provide shared engines for app-flutter"), workflow.index("Run app-flutter"))

        # Reject non-ENGINE_DEPLOY_KEY_* secret names
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "lanes": [
                    {
                        "id": "app",
                        "runtime": "shell",
                        "paths": ["**"],
                        "commands": ["true"],
                        "engine_setup": {
                            "command": "bash ./scripts/setup.sh",
                            "deploy_keys": ["STRIPE_SECRET_KEY"],
                        },
                    }
                ],
            }),
        )
        with self.assertRaisesRegex(gate.GateError, "ENGINE_DEPLOY_KEY_"):
            gate.inspect_project(self.project)

        # Reject forbidden commands in engine_setup
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "lanes": [
                    {
                        "id": "app",
                        "runtime": "shell",
                        "paths": ["**"],
                        "commands": ["true"],
                        "engine_setup": {
                            "command": "firebase deploy",
                            "deploy_keys": ["ENGINE_DEPLOY_KEY_APP_ENGINE"],
                        },
                    }
                ],
            }),
        )
        with self.assertRaisesRegex(gate.GateError, "forbidden command"):
            gate.inspect_project(self.project)

        # Reject malformed security_ok_comments
        self.write(
            ".shipglows/required-gate.json",
            json.dumps({
                "lanes": [
                    {
                        "id": "app",
                        "runtime": "shell",
                        "paths": ["**"],
                        "commands": ["true"],
                        "engine_setup": {
                            "command": "bash ./scripts/setup.sh",
                            "deploy_keys": ["ENGINE_DEPLOY_KEY_APP_ENGINE"],
                            "security_ok_comments": {"ENGINE_DEPLOY_KEY_APP_ENGINE": "# invalid comment"},
                        },
                    }
                ],
            }),
        )
        with self.assertRaisesRegex(gate.GateError, "sg-security-ok"):
            gate.inspect_project(self.project)


if __name__ == "__main__":
    unittest.main()
