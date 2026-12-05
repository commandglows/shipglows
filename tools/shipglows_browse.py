#!/usr/bin/env python3
"""Drive a real browser through agent-browser with ShipGlows safety defaults.

`shipglows-browse` forwards every argument to the `agent-browser` CLI
(`open`, `snapshot`, `click @e2`, `fill`, `screenshot`, `batch`, `a11y`, ...)
after applying defaults that suit an agent reading untrusted web pages:

- an isolated, throwaway session (`shipglows` unless --session or
  AGENT_BROWSER_SESSION names another), so no cookies leak between tasks;
- page output wrapped in content-boundary markers and capped in length;
- no attachment to a personal browser or persistent cloud profile: --profile,
  --auto-connect, --cdp, --state, and KERNEL_PROFILE_NAME are refused unless
  SHIPGLOWS_BROWSE_ALLOW_PERSONAL=1;
- optional Kernel cloud browser mode via `-p kernel` / `--provider kernel` or
  `SHIPGLOWS_BROWSE_PROVIDER=kernel|auto` (with `KERNEL_API_KEY` from Doppler
  `dotfiles/dev`, defaulting to headless=true, stealth=false, timeout=300s).

Extensions are not tested here: use `s extension-lab`. Passwords belong in the
agent-browser auth vault (`auth save` / `auth login`), never in a prompt.
"""

from __future__ import annotations

from collections.abc import Mapping
import os
import shutil
import subprocess
import sys

BINARY = "agent-browser"
DEFAULT_SESSION = "shipglows"
DEFAULT_MAX_OUTPUT = "50000"
PERSONAL_ENV = "SHIPGLOWS_BROWSE_ALLOW_PERSONAL"
PERSONAL_FLAGS = ("--profile", "--auto-connect", "--cdp", "--state")
PROVIDER_ENV = "SHIPGLOWS_BROWSE_PROVIDER"
AGENT_PROVIDER_ENV = "AGENT_BROWSER_PROVIDER"
KERNEL_PROVIDER = "kernel"
KERNEL_API_KEY_ENV = "KERNEL_API_KEY"
KERNEL_PROFILE_ENV = "KERNEL_PROFILE_NAME"
KERNEL_PROFILE_SAVE_ENV = "KERNEL_PROFILE_SAVE_CHANGES"
KERNEL_HEADLESS_ENV = "KERNEL_HEADLESS"
KERNEL_STEALTH_ENV = "KERNEL_STEALTH"
KERNEL_TIMEOUT_ENV = "KERNEL_TIMEOUT_SECONDS"
DEFAULT_KERNEL_TIMEOUT_SECONDS = "300"
DEFAULT_KERNEL_HEADLESS = "true"
DEFAULT_KERNEL_STEALTH = "false"
EXIT_USAGE = 2
EXIT_MISSING = 127


def personal_flag(argv: list[str]) -> str | None:
    """The first argument that attaches to a personal browser profile or session, if any."""
    for arg in argv:
        for flag in PERSONAL_FLAGS:
            if arg == flag or arg.startswith(flag + "="):
                return flag
    return None


def extract_provider_flag(argv: list[str]) -> str | None:
    """Return the normalized provider from `-p`/`--provider` before `--`, if any."""
    provider: str | None = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            break
        if arg in ("-p", "--provider"):
            if i + 1 < len(argv):
                val = argv[i + 1].strip().lower()
                provider = val or None
                i += 2
                continue
            break
        if arg.startswith("-p=") or arg.startswith("--provider="):
            val = arg.split("=", 1)[1].strip().lower()
            provider = val or None
        i += 1
    return provider


def strip_local_provider_flag(argv: list[str]) -> list[str]:
    """Remove `-p local` / `--provider local` before `--` so `agent-browser` uses local Chromium."""
    cleaned: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            cleaned.extend(argv[i:])
            break
        if arg in ("-p", "--provider") and i + 1 < len(argv) and argv[i + 1].strip().lower() == "local":
            i += 2
            continue
        if (arg.startswith("-p=") or arg.startswith("--provider=")) and arg.split("=", 1)[1].strip().lower() == "local":
            i += 1
            continue
        cleaned.append(arg)
        i += 1
    return cleaned


def is_meta_command(argv: list[str]) -> bool:
    """True when `argv` is empty or asks for help/version before `--`."""
    if not argv:
        return True
    for arg in argv:
        if arg == "--":
            break
        if arg in ("-h", "--help", "-V", "--version"):
            return True
    return False


def resolve_provider(argv: list[str], environ: Mapping[str, str]) -> str | None:
    """Resolve the active browser provider (`None` means local Chromium)."""
    flag_val = extract_provider_flag(argv)
    if flag_val is not None:
        raw = flag_val
        source = "flag"
    else:
        agent_val = environ.get(AGENT_PROVIDER_ENV, "").strip().lower()
        if agent_val:
            raw = agent_val
            source = AGENT_PROVIDER_ENV
        else:
            ship_val = environ.get(PROVIDER_ENV, "").strip().lower()
            if not ship_val:
                return None
            raw = ship_val
            source = PROVIDER_ENV
    if raw in ("", "local"):
        return None
    if raw == "auto" and source == PROVIDER_ENV:
        return KERNEL_PROVIDER if environ.get(KERNEL_API_KEY_ENV, "").strip() else None
    return raw


def personal_env_var(environ: Mapping[str, str], provider: str | None) -> str | None:
    """Return `KERNEL_PROFILE_NAME` when Kernel mode would attach a persistent cloud profile."""
    if provider == KERNEL_PROVIDER and environ.get(KERNEL_PROFILE_ENV, "").strip():
        return KERNEL_PROFILE_ENV
    return None


def validate_kernel_timeout(environ: Mapping[str, str]) -> str | None:
    """Return an error message when `KERNEL_TIMEOUT_SECONDS` is set to a non-positive or non-integer value."""
    raw = environ.get(KERNEL_TIMEOUT_ENV, "").strip()
    if not raw:
        return None
    try:
        seconds = int(raw)
    except ValueError:
        return f"{KERNEL_TIMEOUT_ENV} must be a positive integer number of seconds."
    if seconds < 1:
        return f"{KERNEL_TIMEOUT_ENV} must be a positive integer number of seconds."
    return None


def _setdefault_nonblank(env: dict[str, str], key: str, default: str) -> None:
    if not env.get(key, "").strip():
        env[key] = default


def build_environment(environ: Mapping[str, str], argv: list[str] | None = None) -> dict[str, str]:
    env = dict(environ)
    _setdefault_nonblank(env, "AGENT_BROWSER_SESSION", DEFAULT_SESSION)
    _setdefault_nonblank(env, "AGENT_BROWSER_CONTENT_BOUNDARIES", "1")
    _setdefault_nonblank(env, "AGENT_BROWSER_MAX_OUTPUT", DEFAULT_MAX_OUTPUT)

    args = list(argv or [])
    flag_provider = extract_provider_flag(args)
    provider = resolve_provider(args, env)
    if provider is None:
        if env.get(AGENT_PROVIDER_ENV, "").strip().lower() == "local" or flag_provider == "local":
            env.pop(AGENT_PROVIDER_ENV, None)
    elif flag_provider is None:
        env[AGENT_PROVIDER_ENV] = provider

    if provider == KERNEL_PROVIDER:
        _setdefault_nonblank(env, KERNEL_TIMEOUT_ENV, DEFAULT_KERNEL_TIMEOUT_SECONDS)
        _setdefault_nonblank(env, KERNEL_HEADLESS_ENV, DEFAULT_KERNEL_HEADLESS)
        _setdefault_nonblank(env, KERNEL_STEALTH_ENV, DEFAULT_KERNEL_STEALTH)
    return env


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    flag = personal_flag(argv)
    if flag and os.environ.get(PERSONAL_ENV) != "1":
        print(f"shipglows-browse: {flag} attaches to a personal browser and is refused; "
              f"set {PERSONAL_ENV}=1 for a deliberate exception.", file=sys.stderr)
        return EXIT_USAGE
    provider = resolve_provider(argv, os.environ)
    forwarded_argv = strip_local_provider_flag(argv)
    env_flag = personal_env_var(os.environ, provider)
    if env_flag and os.environ.get(PERSONAL_ENV) != "1":
        print(f"shipglows-browse: {env_flag} attaches to a persistent cloud profile and is refused; "
              f"set {PERSONAL_ENV}=1 for a deliberate exception.", file=sys.stderr)
        return EXIT_USAGE
    if provider == KERNEL_PROVIDER:
        timeout_error = validate_kernel_timeout(os.environ)
        if timeout_error:
            print(f"shipglows-browse: {timeout_error}", file=sys.stderr)
            return EXIT_USAGE
        if not is_meta_command(forwarded_argv) and not os.environ.get(KERNEL_API_KEY_ENV, "").strip():
            print(
                f"shipglows-browse: {KERNEL_API_KEY_ENV} is required for Kernel cloud browser mode; "
                "run via `doppler run --project dotfiles --config dev -- shipglows-browse ...` "
                "or pass `--provider local`.",
                file=sys.stderr,
            )
            return EXIT_USAGE
    binary = shutil.which(BINARY)
    if not binary:
        if provider == KERNEL_PROVIDER:
            print("shipglows-browse: agent-browser is not installed; run `npm i -g agent-browser` "
                  "(no local Chrome download required for Kernel cloud mode).", file=sys.stderr)
        else:
            print("shipglows-browse: agent-browser is not installed; run `npm i -g agent-browser && agent-browser install`.",
                  file=sys.stderr)
        return EXIT_MISSING
    return subprocess.call([binary, *forwarded_argv], env=build_environment(os.environ, argv))


if __name__ == "__main__":
    raise SystemExit(main())
