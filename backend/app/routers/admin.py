"""Admin-only platform management: accounts, roles and hospitals."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.dependencies import AuthContext, require_role, verify_csrf
from app.schemas import AdminUserUpdate
from app.services import admin_service, auth_service

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def admin_write(
    request: Request, ctx: AuthContext = Depends(require_role("admin"))
) -> AuthContext:
    """Admin role plus a valid CSRF token for every mutating call."""
    verify_csrf(request, ctx)
    return ctx


@router.get("/stats")
def stats(ctx: AuthContext = Depends(require_role("admin"))) -> dict:
    return admin_service.stats()


@router.get("/users")
def list_users(ctx: AuthContext = Depends(require_role("admin"))) -> dict:
    return {"users": admin_service.list_users()}


@router.patch("/users/{user_id}")
def update_user(
    user_id: str, payload: AdminUserUpdate, request: Request, ctx: AuthContext = Depends(admin_write)
) -> dict:
    user = admin_service.update_user(user_id, payload.model_dump(exclude_unset=True), ctx.user["id"])
    auth_service.log_audit(
        ctx.user["id"], "ADMIN_UPDATE_USER", resource_id=user_id, ip_address=_client_ip(request)
    )
    return {"user": user}
