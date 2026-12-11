"""Ephemeral, per-user guide storage: metadata in SQLite, payloads on disk.

Every guide lives under runtime/users/{owner_id}/guides/{guide_id}/ and is
deleted with its audio and PDF when the TTL elapses or the owner revokes it.
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from app import db
from app.config import RUNTIME_DIR, get_settings

logger = logging.getLogger(__name__)
USERS_DIR = RUNTIME_DIR / "users"
GUIDE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
AUDIO_FILE_PATTERN = re.compile(r"^[A-Za-z0-9_-]+\.(mp3|wav)$")


def iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def init_storage() -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    USERS_DIR.mkdir(parents=True, exist_ok=True)
    purge_expired()


def guide_dir(owner_user_id: str, guide_id: str) -> Path:
    return USERS_DIR / owner_user_id / "guides" / guide_id


def audio_dir(owner_user_id: str, guide_id: str) -> Path:
    return guide_dir(owner_user_id, guide_id) / "audio"


def pdf_dir(owner_user_id: str, guide_id: str) -> Path:
    return guide_dir(owner_user_id, guide_id) / "pdf"


def new_guide_id() -> str:
    """High-entropy, unguessable patient capability token."""
    return secrets.token_urlsafe(18)


def save_guide(
    guide_id: str,
    owner_user_id: str,
    payload: dict,
    title_label: str = "",
    languages: list[str] | None = None,
) -> float:
    created = time.time()
    expires = created + get_settings().guide_ttl_hours * 3600
    payload["created_at"] = iso(created)
    payload["expires_at"] = iso(expires)
    directory = guide_dir(owner_user_id, guide_id)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "guide.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )
    language_codes = ",".join(languages or list(payload.get("languages", {}).keys()))
    with db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO guides "
            "(guide_id, owner_user_id, title_label, languages, created_at, expires_at, revoked_at) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL)",
            (
                guide_id,
                owner_user_id,
                (title_label or "").strip()[:80],
                language_codes,
                created,
                expires,
            ),
        )
    return expires


def get_guide_record(guide_id: str) -> dict | None:
    if not GUIDE_ID_PATTERN.match(guide_id or ""):
        return None
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM guides WHERE guide_id = ?", (guide_id,)).fetchone()
    return dict(row) if row else None


def load_guide(guide_id: str) -> dict | None:
    purge_expired()
    record = get_guide_record(guide_id)
    if record is None or record["revoked_at"] or not record["owner_user_id"]:
        return None
    if record["expires_at"] < time.time():
        return None
    path = guide_dir(record["owner_user_id"], guide_id) / "guide.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def audio_file(guide_id: str, filename: str) -> Path | None:
    if not AUDIO_FILE_PATTERN.match(filename or ""):
        return None
    record = get_guide_record(guide_id)
    if record is None or record["revoked_at"] or record["expires_at"] < time.time():
        return None
    path = audio_dir(record["owner_user_id"], guide_id) / filename
    return path if path.exists() else None


def list_user_guides(user_id: str) -> list[dict]:
    now = time.time()
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT guide_id, title_label, languages, created_at, expires_at FROM guides "
            "WHERE owner_user_id = ? AND revoked_at IS NULL AND expires_at > ? "
            "ORDER BY created_at DESC",
            (user_id, now),
        ).fetchall()
    return [
        {
            "guide_id": row["guide_id"],
            "title_label": row["title_label"] or "Untitled discharge",
            "languages": [code for code in (row["languages"] or "").split(",") if code],
            "created_at": iso(row["created_at"]),
            "expires_at": iso(row["expires_at"]),
            "remaining_seconds": max(0, int(row["expires_at"] - now)),
            "status": "active",
        }
        for row in rows
    ]


def delete_guide_files(owner_user_id: str, guide_id: str) -> None:
    shutil.rmtree(guide_dir(owner_user_id, guide_id), ignore_errors=True)


def revoke_guide(guide_id: str) -> None:
    record = get_guide_record(guide_id)
    if record is None:
        return
    with db.connect() as conn:
        conn.execute("UPDATE guides SET revoked_at = ? WHERE guide_id = ?", (db.iso(), guide_id))
    if record["owner_user_id"]:
        delete_guide_files(record["owner_user_id"], guide_id)


def purge_expired() -> int:
    """Delete every expired guide with its audio and PDF."""
    now = time.time()
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT guide_id, owner_user_id FROM guides WHERE expires_at < ?", (now,)
        ).fetchall()
        for row in rows:
            conn.execute("DELETE FROM guides WHERE guide_id = ?", (row["guide_id"],))
    for row in rows:
        if row["owner_user_id"]:
            delete_guide_files(row["owner_user_id"], row["guide_id"])
    if rows:
        logger.info("Purged %s expired guide(s).", len(rows))
    return len(rows)
