"""Single entry point. This is what the `jarvis` command runs.

    jarvis              start the web UI (default)
    jarvis cli          chat in this terminal
    jarvis voice        talk out loud
    jarvis demo         sample mode, no API key
    jarvis bot          Telegram bot
    jarvis check        run the offline self-test
    jarvis --version

If JARVIS_ACCESS_CODE is set in .env, you must type that code before anything
starts. It is a speed bump for someone poking at your laptop, not real security:
anyone who can read your files can read the code and bypass this.
"""
from __future__ import annotations

import argparse
import getpass
import hmac
import runpy
import sys
from pathlib import Path

from . import config

COMMANDS = {
    "web": "start the web UI (default)",
    "cli": "chat in this terminal",
    "voice": "talk out loud (needs a mic)",
    "voice-agent": "always-listening agent with a wake word",
    "demo": "sample mode, no API key needed",
    "bot": "Telegram bot",
    "doctor": "explain why it will not start",
    "check": "run the offline self-test",
}


def _unlock() -> bool:
    """Ask for the access code, if one is configured. True = go ahead."""
    expected = config.ACCESS_CODE
    if not expected:
        return True
    print(f"{config.APP_NAME} is locked. Enter the access code to start.")
    for attempt in range(1, 4):
        try:
            if sys.stdin.isatty():
                entered = getpass.getpass("code> ")
            else:
                entered = input("code> ")      # piped input: no echo control anyway
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if hmac.compare_digest(entered.strip(), expected):
            print("unlocked.\n")
            return True
        print(f"wrong code ({attempt}/3)")
    print("too many attempts.")
    return False


def _run_check() -> int:
    root = Path(config.ROOT) / "tests"
    suites = [root / "smoke.py", root / "test_core.py"]
    if not any(s.exists() for s in suites):
        print("No test files found (this happens with a non-editable install).")
        return 2
    worst = 0
    for suite in suites:
        if not suite.exists():
            continue
        print(f"--- {suite.name} ---")
        try:
            runpy.run_path(str(suite), run_name="__main__")
        except SystemExit as exc:
            worst = max(worst, int(exc.code or 0))
    return worst


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="jarvis",
        description=f"{config.APP_NAME} {config.VERSION} — your local AI assistant.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="commands:\n"
        + "\n".join(f"  {name:<8} {desc}" for name, desc in COMMANDS.items()),
    )
    parser.add_argument("command", nargs="?", default="web",
                        choices=list(COMMANDS), help="what to start (default: web)")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    parser.add_argument("--no-browser", action="store_true",
                        help="web mode: do not open a browser window")
    args = parser.parse_args(argv)

    if args.version:
        print(f"{config.APP_NAME} {config.VERSION}")
        return 0

    if args.no_browser:
        config.OPEN_BROWSER = False

    if not _unlock():
        return 1

    problems = config.check_config()
    if problems and args.command not in ("demo", "check", "doctor"):
        print("Configuration problem:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("Edit .env (copy .env.example if you have not yet), or run: jarvis demo",
              file=sys.stderr)
        return 2

    try:
        if args.command == "web":
            from .server import main as run
        elif args.command == "cli":
            from .cli import main as run
        elif args.command == "voice":
            from .voice_loop import main as run
        elif args.command == "voice-agent":
            from .voice_agent import main as run
        elif args.command == "demo":
            from .demo import main as run
        elif args.command == "bot":
            from .telegram_bot import main as run
        elif args.command == "doctor":
            from .doctor import main as run
        else:
            return _run_check()
        return run() or 0
    except KeyboardInterrupt:
        print("\nstopped")
        return 0
    except ImportError as exc:
        print(f"Missing dependency: {exc}", file=sys.stderr)
        print("Run the installer again (install.bat / install.sh), or:", file=sys.stderr)
        print("  pip install -r requirements.txt", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
