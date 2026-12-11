"""Platform administration: accounts, roles, hospitals and counters."""

from __future__ import annotations

import time

from fastapi import HTTPException

from app import db
from app.config import get_settings

VALID_ROLES = ("staff", "doctor", "admin")
EDITABLE = ("role", "hospital_name", "department", "is_active")


def sync_configured_admins() -> int:
    """Promote any account listed in ADMIN_EMAILS. Safe to call on every boot."""
    emails = get_settings().admin_email_list
    if not emails:
        return 0
    placeholders = ",".join("?" for _ in emails)
    with db.connect() as conn:
        cursor = conn.execute(
            f"UPDATE users SET role = 'admin', updated_at = ? "
            f"WHERE lower(email) IN ({placeholders}) AND role != 'admin'",
            [db.iso(), *emails],
        )
        return cursor.rowcount


def get_user(user_id: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT id, email, full_name, role, hospital_name, department, default_language, "
            "is_active, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def list_users() -> list[dict]:
    now = time.time()
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.email, u.full_name, u.role, u.hospital_name, u.department,
                   u.default_language, u.is_active, u.created_at,
                   (SELECT COUNT(*) FROM guides g WHERE g.owner_user_id = u.id
                      AND g.revoked_at IS NULL AND g.expires_at > ?) AS active_guides,
                   (SELECT COUNT(*) FROM guides g WHERE g.owner_user_id = u.id) AS total_guides,
                   (SELECT MAX(last_seen_at) FROM sessions s WHERE s.user_id = u.id) AS last_seen_at
            FROM users u
            ORDER BY u.created_at DESC
            """,
            (now,),
        ).fetchall()
    return [dict(row) for row in rows]


def stats() -> dict:
    now = time.time()
    with db.connect() as conn:
        users = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        active = conn.execute("SELECT COUNT(*) AS n FROM users WHERE is_active = 1").fetchone()["n"]
        admins = conn.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'").fetchone()["n"]
        guides = conn.execute(
            "SELECT COUNT(*) AS n FROM guides WHERE revoked_at IS NULL AND expires_at > ?", (now,)
        ).fetchone()["n"]
        hospitals = conn.execute(
            "SELECT COUNT(DISTINCT hospital_name) AS n FROM users "
            "WHERE hospital_name IS NOT NULL AND hospital_name != ''"
        ).fetchone()["n"]
    return {
        "users": users,
        "active_users": active,
        "admins": admins,
        "active_guides": guides,
        "hospitals": hospitals,
    }


def update_user(target_id: str, changes: dict, actor_id: str) -> dict:
    updates = {key: value for key, value in changes.items() if key in EDITABLE and value is not None}
    if not updates:
        user = get_user(target_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")
        return user
    if "role" in updates and updates["role"] not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Unsupported role.")
    if target_id == actor_id and ("role" in updates or updates.get("is_active") is False):
        raise HTTPException(
            status_code=400, detail="You cannot change your own role or deactivate yourself."
        )
    for key in ("hospital_name", "department"):
        if key in updates:
            updates[key] = (updates[key] or "").strip()
    if "is_active" in updates:
        updates["is_active"] = 1 if updates["is_active"] else 0
    if updates.get("role") not in (None, "admin") or updates.get("is_active") == 0:
        _guard_last_admin(target_id)
    assignment = ", ".join(f"{key} = ?" for key in updates)
    with db.connect() as conn:
        conn.execute(
            f"UPDATE users SET {assignment}, updated_at = ? WHERE id = ?",
            [*updates.values(), db.iso(), target_id],
        )
    user = get_user(target_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if updates.get("is_active") == 0:
        _revoke_sessions(target_id)
    return user


def _guard_last_admin(target_id: str) -> None:
    with db.connect() as conn:
        row = conn.execute("SELECT role FROM users WHERE id = ?", (target_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if row["role"] != "admin":
            return
        admins = conn.execute(
            "SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND is_active = 1"
        ).fetchone()["n"]
    if admins <= 1:
        raise HTTPException(status_code=400, detail="At least one active admin must remain.")


def _revoke_sessions(user_id: str) -> None:
    with db.connect() as conn:
        conn.execute(
            "UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
            (db.iso(), user_id),
        )
