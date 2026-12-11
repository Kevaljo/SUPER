"""Authenticated workspace: profile, password, dictionary, guides, audit."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.dependencies import AuthContext, get_auth_context, verify_csrf
from app.schemas import ChangePasswordRequest, CustomTermCreate, ProfileUpdate
from app.services import auth_service, guide_service, qr_service, storage_service, user_service

router = APIRouter(prefix="/api/user", tags=["user"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


@router.get("/profile")
def profile(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"user": ctx.user}


@router.patch("/profile")
def patch_profile(
    payload: ProfileUpdate, request: Request, ctx: AuthContext = Depends(verify_csrf)
) -> dict:
    user = user_service.update_profile(ctx.user["id"], payload.model_dump(exclude_unset=True))
    auth_service.log_audit(ctx.user["id"], "UPDATE_SETTINGS", ip_address=_client_ip(request))
    return {"user": user}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest, request: Request, ctx: AuthContext = Depends(verify_csrf)
) -> dict:
    user_service.change_password(
        ctx.user["id"], payload.current_password, payload.new_password, ctx.session["id"]
    )
    auth_service.log_audit(ctx.user["id"], "PASSWORD_CHANGE", ip_address=_client_ip(request))
    return {"status": "password_changed"}


@router.get("/custom-terms")
def custom_terms(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"terms": user_service.list_custom_terms(ctx.user["id"])}


@router.post("/custom-terms")
def add_custom_term(
    payload: CustomTermCreate, ctx: AuthContext = Depends(verify_csrf)
) -> dict:
    return {"term": user_service.add_custom_term(ctx.user["id"], payload.term_key, payload.generic_name, payload.plain_description)}


@router.delete("/custom-terms/{term_id}")
def delete_custom_term(term_id: str, ctx: AuthContext = Depends(verify_csrf)) -> dict:
    if not user_service.delete_custom_term(ctx.user["id"], term_id):
        raise HTTPException(status_code=404, detail="Term not found.")
    return {"status": "deleted", "id": term_id}


@router.get("/guides")
def my_guides(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    items = storage_service.list_user_guides(ctx.user["id"])
    for item in items:
        share_url = guide_service.share_url(item["guide_id"])
        item["share_url"] = share_url
        item["share_path"] = f"/guide/{item['guide_id']}"
        item["qr_code"] = qr_service.data_uri(share_url)
    return {"guides": items}


@router.get("/audit-logs")
def audit_logs(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    return {"logs": user_service.list_audit_logs(ctx.user["id"])}
