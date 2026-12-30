"""Terminal chat:  python -m jarvis.cli"""
from __future__ import annotations

import sys

from . import config
from .llm import ConfigError, Jarvis


def main() -> int:
    print(f"{config.APP_NAME} {config.VERSION}  (provider={config.PROVIDER}, model={config.MODEL})")
    print("Type your message. /reset clears this session, /quit exits.\n")
    try:
        jarvis = Jarvis()
    except ConfigError as exc:
        print(f"Not configured: {exc}", file=sys.stderr)
        return 2

    session = "cli"
    while True:
        try:
            text = input("you  > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            continue
        if text in ("/quit", "/exit"):
            return 0
        if text == "/reset":
            jarvis.memory.clear_session(session)
            print("(session cleared)\n")
            continue
        try:
            print(f"jarvis> {jarvis.chat(text, session_id=session)}\n")
        except Exception as exc:  # provider/auth errors must be visible
            print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
