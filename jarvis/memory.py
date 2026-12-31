"""SQLite storage: chat history, notes, and long-term facts about the user."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL UNIQUE,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Memory:
    """Thread-safe wrapper around one SQLite file (FastAPI + bots share it)."""

    def __init__(self, path: str | None = None) -> None:
        self.path = str(path or config.DB_PATH)
        self._lock = threading.Lock()
        # bumped on every write that changes the model's context, so callers
        # can cache the system prompt and know when it went stale
        self.revision = 0
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def _exec(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            cur = self._conn.execute(sql, params)
            rows = cur.fetchall()
            self._conn.commit()
            return rows

    # --- chat history ----------------------------------------------------
    def add_message(self, session_id: str, role: str, content: str) -> None:
        self._exec(
            "INSERT INTO messages (session_id, role, content, created_at) VALUES (?,?,?,?)",
            (session_id, role, content, _now()),
        )

    def history(self, session_id: str, limit: int = 20) -> list[dict[str, str]]:
        rows = self._exec(
            "SELECT role, content FROM messages WHERE session_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        )
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def clear_session(self, session_id: str) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            self._conn.commit()
            return cur.rowcount

    # --- notes -----------------------------------------------------------
    def add_note(self, title: str, body: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO notes (title, body, created_at) VALUES (?,?,?)",
                (title, body, _now()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_notes(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._exec(
            "SELECT id, title, body, created_at FROM notes ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(r) for r in rows]

    def search_notes(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        like = f"%{query}%"
        rows = self._exec(
            "SELECT id, title, body, created_at FROM notes "
            "WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC LIMIT ?",
            (like, like, limit),
        )
        return [dict(r) for r in rows]

    def delete_note(self, note_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # --- stats (for the UI) ----------------------------------------------
    def stats(self) -> dict[str, Any]:
        counts = {}
        for table in ("messages", "notes", "facts"):
            row = self._exec(f"SELECT COUNT(*) AS c FROM {table}")
            counts[table] = row[0]["c"] if row else 0
        activity = [
            {"day": r["day"], "count": r["c"]}
            for r in self._exec(
                "SELECT substr(created_at,1,10) AS day, COUNT(*) AS c FROM messages "
                "GROUP BY day ORDER BY day DESC LIMIT 14"
            )
        ]
        activity.reverse()
        try:
            size_kb = round(Path(self.path).stat().st_size / 1024, 1)
        except OSError:
            size_kb = 0.0
        return {
            "counts": counts,
            "activity": activity,
            "db_size_kb": size_kb,
            "path": self.path,
        }

    # --- long-term facts -------------------------------------------------
    def remember(self, topic: str, detail: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO facts (topic, detail, created_at) VALUES (?,?,?) "
                "ON CONFLICT(topic) DO UPDATE SET detail = excluded.detail, "
                "created_at = excluded.created_at",
                (topic.strip().lower(), detail.strip(), _now()),
            )
            self._conn.commit()
            self.revision += 1

    def seed_facts(self, facts: list[tuple[str, str]]) -> int:
        """Insert facts that do not exist yet. Returns how many were added."""
        added = 0
        for topic, detail in facts:
            key = topic.strip().lower()
            existing = self.recall(key, limit=1)
            if not existing:
                self.remember(key, detail)
                added += 1
            elif existing[0]["detail"] != detail and existing[0]["topic"] == key:
                # built-in facts get refreshed when the app updates them
                self.remember(key, detail)
                added += 1
        return added

    def recall(self, query: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        if query:
            like = f"%{query}%"
            rows = self._exec(
                "SELECT id, topic, detail, created_at FROM facts "
                "WHERE topic LIKE ? OR detail LIKE ? ORDER BY id DESC LIMIT ?",
                (like, like, limit),
            )
        else:
            rows = self._exec(
                "SELECT id, topic, detail, created_at FROM facts ORDER BY id DESC LIMIT ?",
                (limit,),
            )
        return [dict(r) for r in rows]

    def forget(self, topic: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM facts WHERE topic = ?", (topic.strip().lower(),)
            )
            self._conn.commit()
            self.revision += 1
            return cur.rowcount > 0
