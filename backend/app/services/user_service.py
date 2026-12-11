"""Per-user profile, password, custom dictionary and audit queries."""

from __future__ import annotations

import sqlite3
import uuid

from fastapi import HTTPException

from app import db
from app.services import auth_service

PROFILE_FIELDS = ("full_name", "hospital_name", "department", "default_language")


def get_user(user_id: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return auth_service.public_user(row) if row else None


def update_profile(user_id: str, changes: dict) -> dict:
    updates = {key: value for key, value in changes.items() if key in PROFILE_FIELDS and value is not None}
    if not updates:
        return get_user(user_id) or {}
    if "full_name" in updates:
        updates["full_name"] = updates["full_name"].strip()
        if len(updates["full_name"]) < 2:
            raise HTTPException(status_code=400, detail="Full name is too short.")
    for key in ("hospital_name", "department"):
        if key in updates:
            updates[key] = (updates[key] or "").strip()
    if updates.get("default_language") not in ("hi", "gu", "en") and "default_language" in updates:
        raise HTTPException(status_code=400, detail="Unsupported default language.")
    assignment = ", ".join(f"{key} = ?" for key in updates)
    values = list(updates.values()) + [db.iso(), user_id]
    with db.connect() as conn:
        conn.execute(f"UPDATE users SET {assignment}, updated_at = ? WHERE id = ?", values)
    return get_user(user_id) or {}


def change_password(user_id: str, current_password: str, new_password: str, keep_session_id: str) -> None:
    with db.connect() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None or not auth_service.verify_password(row["password_hash"], current_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    problem = auth_service.password_problem(new_password)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    with db.connect() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (auth_service.hash_password(new_password), db.iso(), user_id),
        )
    auth_service.revoke_sessions(user_id, keep_session_id=keep_session_id)


def list_custom_terms(user_id: str) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, term_key, generic_name, plain_description, created_at "
            "FROM user_custom_terms WHERE user_id = ? ORDER BY term_key",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def add_custom_term(user_id: str, term_key: str, generic_name: str, plain_description: str) -> dict:
    term_id = str(uuid.uuid4())
    record = {
        "id": term_id,
        "term_key": term_key.strip().lower(),
        "generic_name": generic_name.strip(),
        "plain_description": (plain_description or "").strip(),
        "created_at": db.iso(),
    }
    try:
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO user_custom_terms (id, user_id, term_key, generic_name, plain_description, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (term_id, user_id, record["term_key"], record["generic_name"], record["plain_description"], record["created_at"]),
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="That term already exists in your dictionary.") from exc
    return record


def delete_custom_term(user_id: str, term_id: str) -> bool:
    with db.connect() as conn:
        cursor = conn.execute(
            "DELETE FROM user_custom_terms WHERE id = ? AND user_id = ?", (term_id, user_id)
        )
        return cursor.rowcount > 0


def list_audit_logs(user_id: str, limit: int = 50) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, action, resource_id, ip_address, created_at FROM audit_logs "
            "WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]
