from __future__ import annotations

import base64
import io
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import AUDIO_DIR, get_settings
from app.schemas import (
    ExtractResponse,
    GenerateGuideRequest,
    GenerateGuideResponse,
    GuideResponse,
)
from app.services import parser_service, simplifier_service
from app.services import guide_service, ocr_service, pdf_service, storage_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("samajh")


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage_service.init_storage()
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _qr_data_uri(text: str) -> str:
    import qrcode

    qr = qrcode.QRCode(box_size=6, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(text)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "bhashini": settings.bhashini_enabled,
        "guide_ttl_hours": settings.guide_ttl_hours,
    }


@app.post("/api/extract", response_model=ExtractResponse)
async def extract(file: UploadFile = File(...)) -> ExtractResponse:
    """OCR -> PII redaction -> clinical segmentation, returned for nurse verification."""
    data = await file.read()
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
    draft = parser_service.segment(anonymized, simplifier_service.parse_medication)

    if not draft.medications:
        warnings.append("No medication lines were recognised. Please correct the text manually.")

    return ExtractResponse(
        filename=file.filename or "upload",
        pages=pages,
        raw_text=raw_text,
        anonymized_text=anonymized,
        draft=draft,
        warnings=warnings,
    )


@app.post("/api/generate-guide", response_model=GenerateGuideResponse)
def generate_guide(request: GenerateGuideRequest) -> GenerateGuideResponse:
    if not request.consent_obtained or not request.pii_anonymized:
        raise HTTPException(
            status_code=400,
            detail="DPDPA 2023: patient consent and PII anonymization must both be confirmed.",
        )
    if not request.languages:
        raise HTTPException(status_code=400, detail="Select at least one output language.")
    if not request.medications:
        raise HTTPException(status_code=400, detail="At least one verified medication is required.")

    blocked = [m.name for m in request.medications if not m.dosage]
    if blocked:
        raise HTTPException(
            status_code=422,
            detail=f"Dosage missing for: {', '.join(blocked)}. Fix before publishing.",
        )

    simplifier_service.recompute_review(
        type("Draft", (), {"medications": request.medications, "unrecognized_lines": request.unrecognized_lines, "review_required": False})()
    )

    guide_id, _payload, expires = guide_service.build_guide(request)
    url = guide_service.share_url(guide_id)
    return GenerateGuideResponse(
        guide_id=guide_id,
        share_url=url,
        qr_code=_qr_data_uri(url),
        expires_at=storage_service.iso(expires),
        languages=request.languages,
        share_path=f"/guide/{guide_id}",
        status="published",
    )


@app.get("/api/guides/{guide_id}", response_model=GuideResponse)
def get_guide(guide_id: str) -> GuideResponse:
    payload = storage_service.load_guide(guide_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="This guide link is invalid or has expired.")
    return GuideResponse(**payload)


@app.get("/api/audio/{guide_id}/{filename}")
def get_audio(guide_id: str, filename: str) -> FileResponse:
    if not guide_id.isalnum() or "/" in filename or "\\" in filename or not filename.endswith((".mp3", ".wav")):
        raise HTTPException(status_code=404, detail="Audio not found.")
    if storage_service.load_guide(guide_id) is None:
        raise HTTPException(status_code=404, detail="This guide link is invalid or has expired.")
    path = AUDIO_DIR / guide_id / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Audio not found.")
    media_type = "audio/mpeg" if filename.endswith(".mp3") else "audio/wav"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/guides/{guide_id}/pdf")
def get_guide_pdf(guide_id: str, lang: str = "en") -> FileResponse:
    """Printable PDF of the guide, rendered in the patient's own script."""
    payload = storage_service.load_guide(guide_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="This guide link is invalid or has expired.")
    languages = payload["languages"]
    block = languages.get(lang) or languages.get("en") or next(iter(languages.values()))
    try:
        pdf_path = pdf_service.build_guide_pdf(guide_id, block, payload["safety_notice"])
    except RuntimeError as exc:
        logger.error("PDF generation failed for %s: %s", guide_id, exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"samajh-{guide_id}-{block.get('language', 'en')}.pdf",
    )
