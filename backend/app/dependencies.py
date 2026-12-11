"""FastAPI auth dependencies: session, CSRF and role guards."""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status

from app.services import auth_service


@dataclass
class AuthContext:
    user: dict
    session: dict


def get_auth_context(request: Request) -> AuthContext:
    raw_token = request.cookies.get(auth_service.SESSION_COOKIE, "")
    resolved = auth_service.resolve_session(raw_token)
    if resolved is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue.",
            headers={"WWW-Authenticate": "Cookie"},
        )
    return AuthContext(user=resolved["user"], session=resolved["session"])


def get_current_user(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return ctx.user


def verify_csrf(request: Request, ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
    header = request.headers.get("X-CSRF-Token", "")
    expected = ctx.session.get("csrf_token", "")
    if not header or not expected or not secrets.compare_digest(header, expected):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")
    return ctx


def require_role(*roles: str):
    def guard(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if roles and ctx.user["role"] not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission for this action.")
        return ctx

    return guard
