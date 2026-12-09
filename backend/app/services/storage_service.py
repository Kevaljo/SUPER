"""Ephemeral guide storage: JSON on disk + SQLite index, 24-hour TTL purge."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import AUDIO_DIR, RUNTIME_DIR, get_settings

logger = logging.getLogger(__name__)
DB_PATH = RUNTIME_DIR / "guides.sqlite3"
GUIDES_DIR = RUNTIME_DIR / "guides"
_lock = threading.Lock()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS guides ("
        "guide_id TEXT PRIMARY KEY, created_at REAL NOT NULL, expires_at REAL NOT NULL)"
    )
    return conn


def iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def init_storage() -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    GUIDES_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.commit()
    purge_expired()


def new_guide_id() -> str:
    return uuid.uuid4().hex[:16]


def save_guide(guide_id: str, payload: dict) -> float:
    created = time.time()
    expires = created + get_settings().guide_ttl_hours * 3600
    payload["created_at"] = iso(created)
    payload["expires_at"] = iso(expires)
    with _lock:
        (GUIDES_DIR / f"{guide_id}.json").write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        with _connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO guides (guide_id, created_at, expires_at) VALUES (?, ?, ?)",
                (guide_id, created, expires),
            )
            conn.commit()
    return expires


def load_guide(guide_id: str) -> dict | None:
    if not guide_id.isalnum():
        return None
    purge_expired()
    with _lock:
        with _connect() as conn:
            row = conn.execute(
                "SELECT expires_at FROM guides WHERE guide_id = ?", (guide_id,)
            ).fetchone()
    if not row:
        return None
    path = GUIDES_DIR / f"{guide_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _remove_guide_files(guide_id: str) -> None:
    (GUIDES_DIR / f"{guide_id}.json").unlink(missing_ok=True)
    audio_dir = AUDIO_DIR / guide_id
    if audio_dir.exists():
        shutil.rmtree(audio_dir, ignore_errors=True)


def purge_expired() -> int:
    """Delete every guide and its audio older than the TTL."""
    if not DB_PATH.exists():
        return 0
    now = time.time()
    with _lock:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT guide_id FROM guides WHERE expires_at < ?", (now,)
            ).fetchall()
            for (guide_id,) in rows:
                conn.execute("DELETE FROM guides WHERE guide_id = ?", (guide_id,))
                _remove_guide_files(guide_id)
            conn.commit()
    if rows:
        logger.info("Purged %s expired guide(s).", len(rows))
    return len(rows)
