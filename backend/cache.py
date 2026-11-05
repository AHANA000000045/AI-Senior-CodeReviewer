from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any

_DB_PATH = Path(os.getenv("REVIEW_CACHE_PATH", Path(__file__).resolve().parent.parent / ".review_cache.sqlite"))
_LOCK = threading.Lock()


def make_key(*parts: Any) -> str:
    payload = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS reviews (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    return conn


def get(key: str) -> dict[str, Any] | None:
    try:
        with _LOCK, _connect() as conn:
            row = conn.execute("SELECT value FROM reviews WHERE key = ?", (key,)).fetchone()
    except sqlite3.Error:
        return None
    return json.loads(row[0]) if row else None


def put(key: str, value: dict[str, Any]) -> None:
    try:
        with _LOCK, _connect() as conn:
            conn.execute("INSERT OR REPLACE INTO reviews (key, value) VALUES (?, ?)", (key, json.dumps(value)))
    except sqlite3.Error:
        pass


def is_cacheable(ai_review: dict[str, Any]) -> bool:
    """Only cache real, parsed AI answers, never failures or unparsed text."""
    return ai_review.get("available", True) is not False and "raw_review" not in ai_review
