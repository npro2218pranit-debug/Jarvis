"""`jarvis doctor` — say why the app will not start, in plain words.

    jarvis doctor
"""
from __future__ import annotations

import importlib
import socket
import sys
from pathlib import Path

from . import config

OK = "  ok   "
BAD = "  FAIL "


def _port_free(host: str, port: int) -> tuple[bool, str]:
    """True if we can bind. Also tells us whether something already answers."""
    probe_host = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((probe_host, port))
            return True, "free"
        except OSError as exc:
            busy = exc.errno in (98, 48, 10048) or "in use" in str(exc).lower()
            return False, "in use" if busy else f"{type(exc).__name__}: {exc}"


def main() -> int:
    fails: list[str] = []
    print(f"{config.APP_NAME} {config.VERSION} — doctor\n")

    # python
    v = sys.version_info
    if v >= (3, 10):
        print(f"{OK}Python {v.major}.{v.minor}.{v.micro}")
    else:
        print(f"{BAD}Python {v.major}.{v.minor} is too old (need 3.10+)")
        fails.append("python")

    # dependencies
    missing = []
    for mod, pip_name in [
        ("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("openai", "openai"),
        ("requests", "requests"), ("bs4", "beautifulsoup4"), ("dotenv", "python-dotenv"),
        ("multipart", "python-multipart"),
    ]:
        try:
            importlib.import_module(mod)
        except Exception:
            missing.append(pip_name)
    if missing:
        print(f"{BAD}missing packages: {', '.join(missing)}")
        print("         fix: pip install -r requirements.txt")
        fails.append("deps")
    else:
        print(f"{OK}required packages installed")

    for mod, extra in [("sounddevice", "voice input/output"), ("soundfile", "voice playback")]:
        try:
            importlib.import_module(mod)
            print(f"{OK}{mod} ({extra})")
        except Exception:
            print(f"  warn {mod} not installed — {extra} will not work "
                  f"(text chat is unaffected)")

    # .env
    env_file = Path(config.ROOT) / ".env"
    if env_file.exists():
        print(f"{OK}.env found")
    else:
        print(f"{BAD}.env not found in {config.ROOT}")
        print("         fix: copy .env.example to .env and paste your key")
        fails.append("env")

    # provider key
    problems = config.check_config()
    if problems:
        for p in problems:
            print(f"{BAD}{p}")
        fails.append("key")
    else:
        print(f"{OK}provider '{config.PROVIDER}' with model '{config.MODEL}'")

    # web assets + storage
    page = Path(__file__).resolve().parent / "web" / "index.html"
    print(f"{OK}web page present" if page.exists() else f"{BAD}web/index.html is missing")
    if not page.exists():
        fails.append("web")

    try:
        probe = config.DATA_DIR / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print(f"{OK}data folder writable ({config.DATA_DIR})")
    except Exception as exc:
        print(f"{BAD}cannot write to {config.DATA_DIR}: {type(exc).__name__}: {exc}")
        fails.append("data")

    # port
    port_busy = False
    free, why = _port_free(config.SERVER_HOST, config.SERVER_PORT)
    host = "127.0.0.1" if config.SERVER_HOST in ("0.0.0.0", "::", "") else config.SERVER_HOST
    url = f"http://{host}:{config.SERVER_PORT}"
    if free:
        print(f"{OK}port {config.SERVER_PORT} free — {url} will work once you start it")
    else:
        port_busy = True
        print(f"  warn port {config.SERVER_PORT} is {why}.")
        print(f"         Either {config.APP_NAME} is already running at {url} "
              f"(try opening it), or another program holds the port.")
        print(f"         fix: close the other window, or set JARVIS_PORT=8001 in .env")

    print()
    if fails:
        print("Not ready. Fix the FAIL lines above, then run: jarvis")
        return 1
    if port_busy:
        print(f"Config is fine, but the port is taken. Try opening {url} in your browser -")
        print("if the Jarvis page loads, it is already running and you are done.")
        return 0
    print(f"Everything checks out. Start it with:  jarvis")
    print(f"Then open:  {url}   (the server opens it for you)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
