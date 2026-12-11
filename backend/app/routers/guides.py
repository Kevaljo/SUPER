"""Staff guide pipeline (authenticated) and public patient capability routes."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from app.config import get_settings
from app.dependencies import AuthContext, get_auth_context, verify_csrf
from app.schemas import ExtractResponse, GenerateGuideRequest, GenerateGuideResponse, GuideResponse
from app.services import (
    auth_service,
    guide_service,
    medicine_catalog,
    ocr_service,
    parser_service,
    pdf_service,
    qr_service,
    simplifier_service,
    storage_service,
    user_service,
)

logger = logging.getLogger("samajh")
router = APIRouter(prefix="/api", tags=["guides"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _custom_terms(user_id: str) -> list[dict]:
    return user_service.list_custom_terms(user_id)


@router.post("/extract", response_model=ExtractResponse)
async def extract(
    request: Request,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(verify_csrf),
) -> ExtractResponse:
    """OCR -> PII redaction -> clinical segmentation, for nurse verification."""
    data = await file.read()
    settings = get_settings()
    limit = settings.max_upload_mb * 1024 * 1024
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB.")
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        raw_text, pages, warnings = ocr_service.extract_text(file.filename or "upload", data)
    except ocr_service.UnsupportedFileType as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except ocr_service.OCRUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - corrupted PDFs surface many exception types
        logger.exception("OCR failed for %s", file.filename)
        raise HTTPException(status_code=422, detail=f"Could not read the document: {exc}") from exc

    anonymized, redactions = parser_service.redact_pii(raw_text)
    terms = _custom_terms(ctx.user["id"])
    draft = parser_service.segment(
        anonymized, lambda line: simplifier_service.parse_medication(line, terms)
    )
    draft.redactions = redactions

    if not draft.medications:
        warnings.append("No medication lines were recognised. Please correct the text manually.")

    auth_service.log_audit(ctx.user["id"], "EXTRACT_DOC", ip_address=_client_ip(request))
    return ExtractResponse(
        filename=file.filename or "upload",
        pages=pages,
        raw_text=raw_text,
        anonymized_text=anonymized,
        draft=draft,
        warnings=warnings,
    )


@router.get("/medicines/suggest")
def suggest_medicines(q: str = "", ctx: AuthContext = Depends(get_auth_context)) -> dict:
    """Well-known generic and Indian brand names for the staff verification screen."""
    return {"suggestions": medicine_catalog.suggest(q)}


@router.post("/generate-guide", response_model=GenerateGuideResponse)
def generate_guide(
    payload: GenerateGuideRequest, request: Request, ctx: AuthContext = Depends(verify_csrf)
) -> GenerateGuideResponse:
    if not payload.consent_obtained or not payload.pii_anonymized:
        raise HTTPException(
            status_code=400,
            detail="DPDPA 2023: patient consent and PII anonymization must both be confirmed.",
        )
    if not payload.languages:
        raise HTTPException(status_code=400, detail="Select at least one output language.")
    # The patient switches script at the bedside, so every guide ships all three.
    # The staff selection is the language the guide opens in, not the only one.
    opening = [code for code in payload.languages if code in ("hi", "gu", "en")] or ["hi"]
    payload.languages = opening + [code for code in ("hi", "gu", "en") if code not in opening]
    if not payload.medications:
        raise HTTPException(status_code=400, detail="At least one verified medication is required.")

    blocked = [m.name for m in payload.medications if not m.dosage]
    if blocked:
        raise HTTPException(
            status_code=422,
            detail=f"Dosage missing for: {', '.join(blocked)}. Fix before publishing.",
        )

    simplifier_service.recompute_review(
        type(
            "Draft",
            (),
            {
                "medications": payload.medications,
                "unrecognized_lines": payload.unrecognized_lines,
                "review_required": False,
            },
        )()
    )

    guide_id, _payload, expires = guide_service.build_guide(
        payload,
        owner_user_id=ctx.user["id"],
        title_label=payload.title_label,
        hospital_name=ctx.user.get("hospital_name", ""),
    )
    url = guide_service.share_url(guide_id)
    auth_service.log_audit(
        ctx.user["id"], "PUBLISH_GUIDE", resource_id=guide_id, ip_address=_client_ip(request)
    )
    return GenerateGuideResponse(
        guide_id=guide_id,
        share_url=url,
        qr_code=qr_service.data_uri(url),
        expires_at=storage_service.iso(expires),
        languages=payload.languages,
        share_path=f"/guide/{guide_id}",
        status="published",
    )


@router.delete("/guides/{guide_id}")
def revoke_guide(guide_id: str, request: Request, ctx: AuthContext = Depends(verify_csrf)) -> dict:
    record = storage_service.get_guide_record(guide_id)
    if record is None or record["owner_user_id"] != ctx.user["id"]:
        raise HTTPException(status_code=404, detail="Guide not found.")
    storage_service.revoke_guide(guide_id)
    auth_service.log_audit(
        ctx.user["id"], "REVOKE_GUIDE", resource_id=guide_id, ip_address=_client_ip(request)
    )
    return {"status": "revoked", "guide_id": guide_id}


@router.get("/guides/{guide_id}", response_model=GuideResponse)
def get_guide(guide_id: str) -> GuideResponse:
    payload = storage_service.load_guide(guide_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="This guide link is invalid or has expired.")
    return GuideResponse(**payload)


@router.get("/audio/{guide_id}/{filename}")
def get_audio(guide_id: str, filename: str) -> FileResponse:
    path = storage_service.audio_file(guide_id, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Audio not found.")
    media_type = "audio/mpeg" if path.suffix == ".mp3" else "audio/wav"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=3600"})


@router.get("/guides/{guide_id}/pdf")
def get_guide_pdf(guide_id: str, lang: str = "en") -> FileResponse:
    """Printable PDF of the guide, rendered in the patient's own script."""
    payload = storage_service.load_guide(guide_id)
    record = storage_service.get_guide_record(guide_id)
    if payload is None or record is None:
        raise HTTPException(status_code=404, detail="This guide link is invalid or has expired.")
    languages = payload["languages"]
    block = languages.get(lang) or languages.get("en") or next(iter(languages.values()))
    try:
        pdf_path = pdf_service.build_guide_pdf(
            guide_id,
            block,
            payload["safety_notice"],
            hospital_name=payload.get("hospital_name", ""),
            target_dir=storage_service.pdf_dir(record["owner_user_id"], guide_id),
        )
    except RuntimeError as exc:
        logger.error("PDF generation failed for %s: %s", guide_id, exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"samajh-{guide_id}-{block.get('language', 'en')}.pdf",
    )
