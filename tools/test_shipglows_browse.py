from __future__ import annotations

import io
import os
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

import tools.shipglows_browse as browse  # noqa: E402  (adds tools/ to sys.path)


class BrowseGuardTests(unittest.TestCase):
    def test_personal_browser_flags_are_detected(self):
        for argv in (["--profile", "Default", "open", "x"], ["--auto-connect", "snapshot"], ["--cdp=9222", "open", "x"],
                     ["--state", "auth.json", "open", "x"]):
            self.assertIsNotNone(browse.personal_flag(argv), argv)
        self.assertIsNone(browse.personal_flag(["open", "https://example.com", "--session", "work"]))

    def test_personal_flag_is_refused_without_opt_in(self):
        with patch.dict(os.environ, {browse.PERSONAL_ENV: ""}), patch.object(browse.subprocess, "call") as call, \
                redirect_stderr(io.StringIO()):
            self.assertEqual(browse.main(["--auto-connect", "snapshot"]), browse.EXIT_USAGE)
        call.assert_not_called()

    def test_safe_defaults_never_override_the_caller(self):
        env = browse.build_environment({"AGENT_BROWSER_SESSION": "mine", "AGENT_BROWSER_MAX_OUTPUT": "10"})
        self.assertEqual(env["AGENT_BROWSER_SESSION"], "mine")
        self.assertEqual(env["AGENT_BROWSER_MAX_OUTPUT"], "10")
        self.assertEqual(env["AGENT_BROWSER_CONTENT_BOUNDARIES"], "1")
        self.assertEqual(browse.build_environment({})["AGENT_BROWSER_SESSION"], browse.DEFAULT_SESSION)

    def test_missing_cli_reports_install_command(self):
        err = io.StringIO()
        with patch.object(browse.shutil, "which", return_value=None), redirect_stderr(err):
            self.assertEqual(browse.main(["snapshot"]), browse.EXIT_MISSING)
        self.assertIn("npm i -g agent-browser", err.getvalue())

    def test_forwards_arguments_with_defaults(self):
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(browse.shutil, "which", return_value="/bin/agent-browser"), \
                patch.object(browse.subprocess, "call", return_value=0) as call:
            self.assertEqual(browse.main(["open", "https://example.com"]), 0)
        self.assertEqual(call.call_args.args[0], ["/bin/agent-browser", "open", "https://example.com"])
        self.assertEqual(call.call_args.kwargs["env"]["AGENT_BROWSER_CONTENT_BOUNDARIES"], "1")


class KernelProviderTests(unittest.TestCase):
    def test_explicit_kernel_selection_and_precedence(self):
        self.assertEqual(browse.resolve_provider(["-p", "kernel", "open", "x"], {}), "kernel")
        self.assertEqual(browse.resolve_provider(["--provider=Kernel", "open", "x"], {}), "kernel")
        self.assertEqual(browse.resolve_provider(["open", "x"], {browse.PROVIDER_ENV: "kernel"}), "kernel")
        self.assertEqual(browse.resolve_provider(["open", "x"], {browse.AGENT_PROVIDER_ENV: "kernel"}), "kernel")
        # Precedence: CLI flag > AGENT_BROWSER_PROVIDER > SHIPGLOWS_BROWSE_PROVIDER
        self.assertEqual(
            browse.resolve_provider(
                ["open", "x"],
                {browse.PROVIDER_ENV: "kernel", browse.AGENT_PROVIDER_ENV: "browserbase"},
            ),
            "browserbase",
        )
        self.assertEqual(
            browse.resolve_provider(
                ["--provider", "kernel", "open", "x"],
                {browse.PROVIDER_ENV: "local", browse.AGENT_PROVIDER_ENV: "browserbase"},
            ),
            "kernel",
        )
        # Flags after `--` are ignored.
        self.assertIsNone(browse.resolve_provider(["open", "x", "--", "-p", "kernel"], {}))

    def test_shipglows_browse_provider_propagates_to_child_env(self):
        with patch.dict(os.environ, {browse.PROVIDER_ENV: "kernel", browse.KERNEL_API_KEY_ENV: "k-secret"}, clear=True), \
                patch.object(browse.shutil, "which", return_value="/bin/agent-browser"), \
                patch.object(browse.subprocess, "call", return_value=0) as call:
            self.assertEqual(browse.main(["open", "https://example.com"]), 0)
        env = call.call_args.kwargs["env"]
        self.assertEqual(env[browse.AGENT_PROVIDER_ENV], "kernel")
        self.assertEqual(env[browse.KERNEL_TIMEOUT_ENV], browse.DEFAULT_KERNEL_TIMEOUT_SECONDS)
        self.assertEqual(env[browse.KERNEL_HEADLESS_ENV], browse.DEFAULT_KERNEL_HEADLESS)
        self.assertEqual(env[browse.KERNEL_STEALTH_ENV], browse.DEFAULT_KERNEL_STEALTH)

    def test_auto_provider_uses_kernel_only_when_key_present(self):
        self.assertIsNone(browse.resolve_provider(["open", "x"], {browse.PROVIDER_ENV: "auto"}))
        self.assertIsNone(browse.resolve_provider(["open", "x"], {browse.PROVIDER_ENV: "auto", browse.KERNEL_API_KEY_ENV: "  "}))
        self.assertEqual(
            browse.resolve_provider(["open", "x"], {browse.PROVIDER_ENV: "auto", browse.KERNEL_API_KEY_ENV: "k-secret"}),
            "kernel",
        )
        env_with_key = browse.build_environment({browse.PROVIDER_ENV: "auto", browse.KERNEL_API_KEY_ENV: "k-secret"})
        self.assertEqual(env_with_key[browse.AGENT_PROVIDER_ENV], "kernel")
        env_without_key = browse.build_environment({browse.PROVIDER_ENV: "auto"})
        self.assertNotIn(browse.AGENT_PROVIDER_ENV, env_without_key)

    def test_local_flag_overrides_cloud_env_and_is_stripped(self):
        for flag_args in (["-p", "local"], ["--provider=LOCAL"]):
            with patch.dict(
                os.environ,
                {browse.PROVIDER_ENV: "kernel", browse.AGENT_PROVIDER_ENV: "kernel", browse.KERNEL_API_KEY_ENV: "k"},
                clear=True,
            ), patch.object(browse.shutil, "which", return_value="/bin/agent-browser"), \
                    patch.object(browse.subprocess, "call", return_value=0) as call:
                self.assertEqual(browse.main([*flag_args, "open", "https://example.com"]), 0)
            self.assertEqual(call.call_args.args[0], ["/bin/agent-browser", "open", "https://example.com"])
            self.assertNotIn(browse.AGENT_PROVIDER_ENV, call.call_args.kwargs["env"])
            self.assertNotIn(browse.KERNEL_TIMEOUT_ENV, call.call_args.kwargs["env"])

    def test_kernel_fails_fast_without_api_key(self):
        err = io.StringIO()
        with patch.dict(os.environ, {browse.PROVIDER_ENV: "kernel", browse.KERNEL_API_KEY_ENV: "  "}, clear=True), \
                patch.object(browse.subprocess, "call") as call, \
                redirect_stderr(err):
            self.assertEqual(browse.main(["open", "https://example.com"]), browse.EXIT_USAGE)
        call.assert_not_called()
        self.assertIn(browse.KERNEL_API_KEY_ENV, err.getvalue())
        self.assertIn("doppler", err.getvalue().lower())

    def test_meta_commands_succeed_in_kernel_mode_without_api_key(self):
        for args in (["-p", "kernel", "--help"], ["--provider=kernel", "--version"]):
            with patch.dict(os.environ, {}, clear=True), \
                    patch.object(browse.shutil, "which", return_value="/bin/agent-browser"), \
                    patch.object(browse.subprocess, "call", return_value=0) as call:
                self.assertEqual(browse.main(args), 0)
            call.assert_called_once()

    def test_kernel_profile_name_requires_personal_opt_in(self):
        err = io.StringIO()
        base_env = {
            browse.PROVIDER_ENV: "kernel",
            browse.KERNEL_API_KEY_ENV: "k-secret",
            browse.KERNEL_PROFILE_ENV: "my-personal-profile",
        }
        with patch.dict(os.environ, base_env, clear=True), \
                patch.object(browse.subprocess, "call") as call, \
                redirect_stderr(err):
            self.assertEqual(browse.main(["open", "https://example.com"]), browse.EXIT_USAGE)
        call.assert_not_called()
        self.assertIn(browse.KERNEL_PROFILE_ENV, err.getvalue())
        self.assertIn(browse.PERSONAL_ENV, err.getvalue())

        with patch.dict(os.environ, {**base_env, browse.PERSONAL_ENV: "1"}, clear=True), \
                patch.object(browse.shutil, "which", return_value="/bin/agent-browser"), \
                patch.object(browse.subprocess, "call", return_value=0) as call:
            self.assertEqual(browse.main(["open", "https://example.com"]), 0)
        self.assertEqual(call.call_args.kwargs["env"][browse.KERNEL_PROFILE_ENV], "my-personal-profile")

    def test_kernel_defaults_respect_explicit_overrides_and_validate_timeout(self):
        env = browse.build_environment(
            {
                browse.KERNEL_API_KEY_ENV: "k-secret",
                browse.KERNEL_TIMEOUT_ENV: "120",
                browse.KERNEL_HEADLESS_ENV: "false",
                browse.KERNEL_STEALTH_ENV: "true",
            },
            ["-p", "kernel", "open", "https://example.com"],
        )
        self.assertEqual(env[browse.KERNEL_TIMEOUT_ENV], "120")
        self.assertEqual(env[browse.KERNEL_HEADLESS_ENV], "false")
        self.assertEqual(env[browse.KERNEL_STEALTH_ENV], "true")

        for bad_timeout in ("0", "-10", "abc", "12.5"):
            err = io.StringIO()
            with patch.dict(
                os.environ,
                {browse.PROVIDER_ENV: "kernel", browse.KERNEL_API_KEY_ENV: "k", browse.KERNEL_TIMEOUT_ENV: bad_timeout},
                clear=True,
            ), patch.object(browse.subprocess, "call") as call, redirect_stderr(err):
                self.assertEqual(browse.main(["open", "https://example.com"]), browse.EXIT_USAGE)
            call.assert_not_called()
            self.assertIn(browse.KERNEL_TIMEOUT_ENV, err.getvalue())

    def test_missing_cli_in_kernel_mode_omits_local_chrome_requirement(self):
        err = io.StringIO()
        with patch.dict(os.environ, {browse.PROVIDER_ENV: "kernel", browse.KERNEL_API_KEY_ENV: "k"}, clear=True), \
                patch.object(browse.shutil, "which", return_value=None), \
                redirect_stderr(err):
            self.assertEqual(browse.main(["open", "https://example.com"]), browse.EXIT_MISSING)
        self.assertIn("npm i -g agent-browser", err.getvalue())
        self.assertNotIn("&& agent-browser install", err.getvalue())
        self.assertIn("Kernel", err.getvalue())


if __name__ == "__main__":
    unittest.main()
