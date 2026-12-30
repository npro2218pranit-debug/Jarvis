"""Small thread-safe TTL caches.

Ask "weather in Pune" three times in a row and the API is hit once. Errors are
never cached, so a failed lookup is retried next time.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable


class TTLCache:
    """Bounded key -> value store where entries expire after `ttl` seconds."""

    def __init__(self, ttl: float = 300.0, maxsize: int = 256) -> None:
        self.ttl = ttl
        self.maxsize = maxsize
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Any | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self.misses += 1
                return None
            stored_at, value = entry
            if time.monotonic() - stored_at > self.ttl:
                del self._data[key]
                self.misses += 1
                return None
            self.hits += 1
            return value

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            if len(self._data) >= self.maxsize:
                oldest = min(self._data, key=lambda k: self._data[k][0])
                del self._data[oldest]
            self._data[key] = (time.monotonic(), value)

    def get_or_set(self, key: str, factory: Callable[[], Any]) -> Any:
        """Return the cached value, or compute, store and return it."""
        hit = self.get(key)
        if hit is not None:
            return hit
        value = factory()
        self.set(key, value)
        return value

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self.hits = 0
            self.misses = 0

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"size": len(self._data), "hits": self.hits, "misses": self.misses}


# weather changes slowly, city coordinates basically never
GEOCODE = TTLCache(ttl=24 * 3600, maxsize=512)
WEATHER = TTLCache(ttl=10 * 60, maxsize=256)
SEARCH = TTLCache(ttl=5 * 60, maxsize=128)


def clear_all() -> None:
    for c in (GEOCODE, WEATHER, SEARCH):
        c.clear()
