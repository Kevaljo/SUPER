"""Accounts, server-side sessions, CSRF binding, audit trail and rate limits."""

from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time
import uuid
from collections import defaultdict
from datetime import timedelta

from argon2 import PasswordHasher

from app import db
from app.config import get_settings

SESSION_COOKIE = "samajh_session"
CSRF_COOKIE = "samajh_csrf"
SESSION_ACTIONS = {
    "LOGIN",
    "LOGOUT",
    "REGISTER",
    "EXTRACT_DOC",
    "PUBLISH_GUIDE",
    "REVOKE_GUIDE",
    "UPDATE_SETTINGS",
    "PASSWORD_CHANGE",
    "ADMIN_UPDATE_USER",
}

_hasher = PasswordHasher()
_email_pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_rate_lock = threading.Lock()
_rate_buckets: dict[str, list[float]] = defaultdict(list)

_SESSION_SELECT = """
SELECT s.id AS session_id, s.csrf_token, s.user_agent, s.ip_address,
       s.created_at AS session_created_at, s.last_seen_at, s.expires_at, s.revoked_at,
       u.id AS user_id, u.email, u.full_name, u.role, u.hospital_name, u.department,
       u.default_language, u.is_active, u.created_at AS user_created_at, u.updated_at
FROM sessions s
JOIN users u ON u.id = s.user_id
WHERE s.token_hash = ?
"""


def normalise_email(email: str) -> str:
    return email.strip().lower()


def email_problem(email: str) -> str | None:
    if not _email_pattern.match(normalise_email(email)):
        return "Enter a valid email address."
    return None


def password_problem(password: str) -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return bool(_hasher.verify(password_hash, password))
    except Exception:  # argon2 raises several verification-specific types
        return False


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def public_user(row) -> dict:
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "hospital_name": row["hospital_name"] or "",
        "department": row["department"] or "",
        "default_language": row["default_language"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_user(full_name: str, email: str, password: str, hospital_name: str, default_language: str) -> dict:
    now = db.iso()
    user_id = str(uuid.uuid4())
    role = "admin" if normalise_email(email) in get_settings().admin_email_list else "staff"
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO users (id, email, password_hash, full_name, role, hospital_name, department, "
            "default_language, is_active, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, '', ?, 1, ?, ?)",
            (
                user_id,
                normalise_email(email),
                hash_password(password),
                full_name.strip(),
                role,
                hospital_name.strip(),
                default_language,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return public_user(row)


def find_user_by_email(email: str):
    with db.connect() as conn:
        return conn.execute("SELECT * FROM users WHERE email = ?", (normalise_email(email),)).fetchone()


def create_session(user_id: str, user_agent: str, ip_address: str) -> tuple[str, dict]:
    settings = get_settings()
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    session_id = str(uuid.uuid4())
    now = db.utcnow()
    expires = now + timedelta(hours=settings.session_ttl_hours)
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO sessions (id, token_hash, csrf_token, user_id, user_agent, ip_address, "
            "created_at, last_seen_at, expires_at, revoked_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)",
            (
                session_id,
                _token_hash(raw_token),
                csrf_token,
                user_id,
                user_agent[:300],
                ip_address[:64],
                db.iso(now),
                db.iso(now),
                db.iso(expires),
            ),
        )
    return raw_token, {
        "id": session_id,
        "csrf_token": csrf_token,
        "expires_at": db.iso(expires),
    }


def resolve_session(raw_token: str) -> dict | None:
    """Return {"session": ..., "user": ...} or None, sliding expiry forward."""
    if not raw_token:
        return None
    now = db.utcnow()
    with db.connect() as conn:
        row = conn.execute(_SESSION_SELECT, (_token_hash(raw_token),)).fetchone()
        if row is None or row["revoked_at"] or not row["is_active"]:
            return None
        if db.parse_iso(row["expires_at"]) <= now:
            return None
        expires = now + timedelta(hours=get_settings().session_ttl_hours)
        conn.execute(
            "UPDATE sessions SET last_seen_at = ?, expires_at = ? WHERE id = ?",
            (db.iso(now), db.iso(expires), row["session_id"]),
        )
    return {
        "session": {
            "id": row["session_id"],
            "csrf_token": row["csrf_token"],
            "user_agent": row["user_agent"] or "",
            "ip_address": row["ip_address"] or "",
            "created_at": row["session_created_at"],
            "last_seen_at": db.iso(now),
            "expires_at": db.iso(expires),
        },
        "user": {
            "id": row["user_id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "role": row["role"],
            "hospital_name": row["hospital_name"] or "",
            "department": row["department"] or "",
            "default_language": row["default_language"],
            "is_active": True,
            "created_at": row["user_created_at"],
            "updated_at": row["updated_at"],
        },
    }


def revoke_session(session_id: str, user_id: str) -> bool:
    with db.connect() as conn:
        cursor = conn.execute(
            "UPDATE sessions SET revoked_at = ? WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
            (db.iso(), session_id, user_id),
        )
        return cursor.rowcount > 0


def revoke_sessions(user_id: str, keep_session_id: str | None = None) -> int:
    now = db.iso()
    with db.connect() as conn:
        if keep_session_id:
            cursor = conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND id != ? AND revoked_at IS NULL",
                (now, user_id, keep_session_id),
            )
        else:
            cursor = conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                (now, user_id),
            )
        return cursor.rowcount


def list_sessions(user_id: str, current_session_id: str) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, user_agent, ip_address, created_at, last_seen_at, expires_at "
            "FROM sessions WHERE user_id = ? AND revoked_at IS NULL AND expires_at > ? "
            "ORDER BY last_seen_at DESC",
            (user_id, db.iso()),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "user_agent": row["user_agent"] or "Unknown device",
            "ip_address": row["ip_address"] or "",
            "created_at": row["created_at"],
            "last_seen_at": row["last_seen_at"],
            "expires_at": row["expires_at"],
            "is_current": row["id"] == current_session_id,
        }
        for row in rows
    ]


def log_audit(user_id: str, action: str, resource_id: str = "", ip_address: str = "") -> None:
    if action not in SESSION_ACTIONS:
        action = "UPDATE_SETTINGS"
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO audit_logs (id, user_id, action, resource_id, ip_address, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), user_id, action, resource_id[:120], ip_address[:64], db.iso()),
        )


def check_rate_limit(key: str, limit: int | None = None, window_seconds: int = 900) -> None:
    """Sliding-window limiter; raises HTTP 429 when the bucket is full."""
    from fastapi import HTTPException

    allowed = limit or get_settings().auth_rate_limit_attempts
    now = time.time()
    with _rate_lock:
        bucket = [stamp for stamp in _rate_buckets[key] if now - stamp < window_seconds]
        if len(bucket) >= allowed:
            _rate_buckets[key] = bucket
            raise HTTPException(
                status_code=429,
                detail="Too many attempts. Please wait 15 minutes and try again.",
            )
        bucket.append(now)
        _rate_buckets[key] = bucket
