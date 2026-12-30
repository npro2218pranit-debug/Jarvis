"""Connectors: optional places Jarvis can read from.

A connector reports honestly whether it works on this machine, so the model can
say "GitHub is not connected" instead of pretending. Everything here runs
locally; nothing needs an OAuth round trip.

The only connector with real actions today is `files`, which is jailed to one
folder (JARVIS_FILES_DIR, default ~/JarvisFiles).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import config

TEXT_SUFFIXES = {
    ".txt", ".md", ".markdown", ".csv", ".json", ".log", ".py", ".js", ".ts", ".html",
    ".css", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".rst", ".sql", ".sh",
}
MAX_FILE_BYTES = 2_000_000


@dataclass
class Connector:
    name: str
    what: str
    actions: list[str]
    check: Callable[[], tuple[bool, str]] = field(default=lambda: (True, ""))


def files_root() -> Path:
    root = Path(os.path.expanduser(config.FILES_DIR))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _files_check() -> tuple[bool, str]:
    try:
        return True, str(files_root())
    except OSError as exc:
        return False, f"cannot use {config.FILES_DIR}: {exc}"


def _web_check() -> tuple[bool, str]:
    if config.TAVILY_API_KEY:
        return True, "Tavily API"
    return True, "DuckDuckGo (no key; may rate-limit)"


def _github_check() -> tuple[bool, str]:
    if os.getenv("GITHUB_TOKEN"):
        return True, "GITHUB_TOKEN present"
    return False, "set GITHUB_TOKEN to enable"


def _calendar_check() -> tuple[bool, str]:
    if os.getenv("JARVIS_ICS_URL"):
        return True, "JARVIS_ICS_URL set"
    return False, "set JARVIS_ICS_URL to a calendar .ics link"


CONNECTORS: list[Connector] = [
    Connector("files", "search and read text files in your Jarvis folder",
              ["search", "read"], _files_check),
    Connector("web", "live web search and page reading", ["search", "fetch"], _web_check),
    Connector("github", "repositories, issues, pull requests", ["read"], _github_check),
    Connector("calendar", "your calendar, read-only via an .ics link", ["read"], _calendar_check),
]


def list_connectors() -> dict[str, Any]:
    out = []
    for c in CONNECTORS:
        try:
            available, detail = c.check()
        except Exception as exc:                     # a broken check must not break the list
            available, detail = False, f"{type(exc).__name__}: {exc}"
        out.append(
            {
                "name": c.name,
                "what": c.what,
                "available": available,
                "detail": detail,
                "actions": c.actions,
            }
        )
    return {"connectors": out}


# --- the files connector ---------------------------------------------------
def _safe_path(relative: str) -> Path:
    """Resolve inside the root, refusing anything that escapes it."""
    root = files_root().resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise ValueError("path is outside the Jarvis folder")
    return target


def files_search(query: str, limit: int = 10) -> dict[str, Any]:
    query = (query or "").strip()
    if not query:
        return {"error": "give me something to search for"}
    needle = query.lower()
    limit = max(1, min(int(limit), 40))
    root = files_root()
    hits: list[dict[str, Any]] = []

    for path in sorted(root.rglob("*")):
        if len(hits) >= limit:
            break
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            if needle in path.name.lower():
                hits.append({"file": str(path.relative_to(root)), "line": None,
                             "snippet": "(file name matches)"})
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if needle in line.lower():
                hits.append(
                    {
                        "file": str(path.relative_to(root)),
                        "line": number,
                        "snippet": line.strip()[:200],
                    }
                )
                break
    return {"query": query, "root": str(root), "count": len(hits), "hits": hits}


def files_read(relative: str, max_chars: int = 6000) -> dict[str, Any]:
    try:
        path = _safe_path(relative)
    except ValueError as exc:
        return {"error": str(exc)}
    if not path.exists() or not path.is_file():
        return {"error": f"no such file in the Jarvis folder: {relative}"}
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return {"error": f"{path.suffix or 'that file type'} is not a text file I can read"}
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return {"error": "file is too large to read"}
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}
    limit = max(200, min(int(max_chars), 20000))
    return {
        "file": str(path.relative_to(files_root().resolve())),
        "chars": len(text),
        "text": text[:limit],
        "truncated": len(text) > limit,
    }
