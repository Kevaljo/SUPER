"""Registration, login, logout and session management."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.config import get_settings
from app.dependencies import AuthContext, get_auth_context, verify_csrf
from app.schemas import LoginRequest, RegisterRequest
from app.services import auth_service
from app.services.auth_service import CSRF_COOKIE, SESSION_COOKIE

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    forwarded = ""
    if get_settings().trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else ""


def _set_cookies(response: Response, raw_token: str, csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        SESSION_COOKIE,
        raw_token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        max_age=max_age,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def _clear_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(SESSION_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")


@router.post("/register")
def register(payload: RegisterRequest, request: Request, response: Response) -> dict:
    ip = _client_ip(request)
    auth_service.check_rate_limit(f"register:{ip}")
    problem = auth_service.email_problem(payload.email)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    if auth_service.find_user_by_email(payload.email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    password_issue = auth_service.password_problem(payload.password)
    if password_issue:
        raise HTTPException(status_code=400, detail=password_issue)
    try:
        user = auth_service.create_user(
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            hospital_name=payload.hospital_name,
            default_language=payload.default_language,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from exc

    raw_token, session = auth_service.create_session(
        user["id"], request.headers.get("user-agent", ""), ip
    )
    _set_cookies(response, raw_token, session["csrf_token"])
    auth_service.log_audit(user["id"], "REGISTER", ip_address=ip)
    return {"user": user, "csrf_token": session["csrf_token"]}


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response) -> dict:
    ip = _client_ip(request)
    auth_service.check_rate_limit(f"login:{ip}")
    row = auth_service.find_user_by_email(payload.email)
    if row is None or not row["is_active"] or not auth_service.verify_password(
        row["password_hash"], payload.password
    ):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    user = auth_service.public_user(row)
    raw_token, session = auth_service.create_session(
        user["id"], request.headers.get("user-agent", ""), ip
    )
    _set_cookies(response, raw_token, session["csrf_token"])
    auth_service.log_audit(user["id"], "LOGIN", ip_address=ip)
    return {"user": user, "csrf_token": session["csrf_token"]}


@router.post("/logout")
def logout(response: Response, ctx: AuthContext = Depends(verify_csrf)) -> dict:
    auth_service.revoke_session(ctx.session["id"], ctx.user["id"])
    auth_service.log_audit(ctx.user["id"], "LOGOUT", ip_address=ctx.session.get("ip_address", ""))
    _clear_cookies(response)
    return {"status": "signed_out"}


@router.post("/logout-all")
def logout_all(response: Response, ctx: AuthContext = Depends(verify_csrf)) -> dict:
    revoked = auth_service.revoke_sessions(ctx.user["id"])
    auth_service.log_audit(ctx.user["id"], "LOGOUT", ip_address=ctx.session.get("ip_address", ""))
    _clear_cookies(response)
    return {"status": "signed_out", "revoked": revoked}


@router.get("/me")
def me(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"user": ctx.user, "csrf_token": ctx.session["csrf_token"], "session_id": ctx.session["id"]}


@router.get("/sessions")
def sessions(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {
        "sessions": auth_service.list_sessions(ctx.user["id"], ctx.session["id"]),
        "current_session_id": ctx.session["id"],
    }


@router.delete("/sessions/{session_id}")
def revoke(session_id: str, ctx: AuthContext = Depends(verify_csrf)) -> dict:
    if not auth_service.revoke_session(session_id, ctx.user["id"]):
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "revoked", "session_id": session_id}
