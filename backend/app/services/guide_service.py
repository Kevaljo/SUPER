"""Guide assembly: verified structured data -> per-language guide + real audio."""

from __future__ import annotations

import logging

from app.config import get_settings
from app.schemas import (
    GenerateGuideRequest,
    GuideLanguageBlock,
    GuideMedicine,
    Language,
)
from app.services import language_service, storage_service, summary_service, templates

logger = logging.getLogger(__name__)

SAFETY_NOTICE = (
    "SAMAJH assists and educates only. It strictly DOES NOT diagnose or prescribe. "
    "Contact your doctor if symptoms worsen."
)
BULLET_PREFIX = "\u2022 "


def _clean_items(items: list[str]) -> list[str]:
    cleaned = [item.strip() for item in items if item and item.strip()]
    if len(cleaned) > summary_service.MAX_SENTENCES:
        cleaned = summary_service.condense(". ".join(cleaned))
    return cleaned


def _translate_block(texts: list[str], lang: str) -> tuple[list[str], str]:
    """Batch size 1 for free providers: Google throttles parallel requests."""
    if not texts:
        return [], "template"
    return language_service.translate_texts(texts, lang)


def build_guide(
    request: GenerateGuideRequest,
    owner_user_id: str,
    title_label: str = "",
    hospital_name: str = "",
) -> tuple[str, dict, float]:
    guide_id = storage_service.new_guide_id()
    medicines = request.medications
    precautions = _clean_items(request.lifestyle_and_precautions.items)
    follow_up = _clean_items(request.follow_up.items)
    audio_root = storage_service.audio_dir(owner_user_id, guide_id)
    audio_root.mkdir(parents=True, exist_ok=True)

    languages: dict[str, GuideLanguageBlock] = {}
    warnings: list[str] = []
    for lang in dict.fromkeys(request.languages):
        block, block_warnings = _build_language_block(
            guide_id, audio_root, lang, medicines, precautions, follow_up
        )
        languages[lang] = block
        warnings.extend(block_warnings)

    payload = {
        "guide_id": guide_id,
        "hospital_name": hospital_name,
        "languages": {code: block.model_dump() for code, block in languages.items()},
        "safety_notice": SAFETY_NOTICE,
        "warnings": warnings,
    }
    expires = storage_service.save_guide(
        guide_id,
        owner_user_id,
        payload,
        title_label=title_label,
        languages=list(languages),
    )
    return guide_id, payload, expires


def _build_language_block(
    guide_id: str,
    audio_root,
    lang: Language,
    medicines: list,
    precautions: list[str],
    follow_up: list[str],
) -> tuple[GuideLanguageBlock, list[str]]:
    warnings: list[str] = []
    t = templates.TEMPLATES[lang]
    schedule_texts = [templates.medicine_sentence(med, lang) for med in medicines]

    purpose_texts = [
        templates.TEMPLATES[lang]["purpose"].format(purpose=med.purpose) if med.purpose else ""
        for med in medicines
    ]

    translated_precautions, engine = _safe_translate(precautions, lang)
    translated_followup, followup_engine = _safe_translate(follow_up, lang)

    if lang == "en":
        purposes = [p.replace("This medicine helps ", "").rstrip(".") for p in purpose_texts]
    else:
        purposes, _ = _safe_translate([p for p in purpose_texts if p], lang)
        purpose_iter = iter(purposes)
        purposes = [next(purpose_iter) if p else "" for p in purpose_texts]

    if "unavailable" in engine or "unavailable" in followup_engine:
        warnings.append(
            f"{lang.upper()} text kept in English: the translation provider was unreachable. "
            "Audio will also be English. Add BHASHINI keys or retry later."
        )

    guide_medicines = [
        GuideMedicine(
            name=med.name,
            dosage=med.dosage,
            purpose=purpose,
            schedule_text=schedule_texts[index],
            schedule=med.schedule,
            before_food=med.before_food,
            after_food=med.after_food,
            needs_review=med.needs_review,
        )
        for index, (med, purpose) in enumerate(zip(medicines, purposes))
    ]

    speech_lang = lang
    speech_parts = schedule_texts + translated_precautions + translated_followup
    if "unavailable" in engine:
        speech_lang = "en"
        speech_parts = [templates.medicine_sentence(med, "en") for med in medicines]
        speech_parts += precautions + follow_up
    audio_filename = f"{speech_lang}.mp3"
    audio_engine = "not_generated"
    if speech_parts:
        target = audio_root / audio_filename
        try:
            # Each segment must end with a full stop, otherwise the engine runs
            # sentences together and older listeners lose the boundaries.
            speech_text = " ".join(
                part.strip() if part.strip()[-1:] in "।.!" else part.strip() + "."
                for part in speech_parts
                if part.strip()
            )
            audio_engine = language_service.synthesise_audio(speech_text, speech_lang, target)
        except RuntimeError as exc:
            logger.error("Audio generation failed for %s: %s", lang, exc)
            audio_filename = ""
            warnings.append(f"{lang.upper()} audio could not be generated on this server (no TTS engine reachable).")

    return GuideLanguageBlock(
        language=lang,
        greeting=t["greeting"],
        listen_all_label=t["listen_all"],
        medicines=guide_medicines,
        precautions_title=t["precautions_title"],
        precautions=[BULLET_PREFIX + p for p in translated_precautions],
        follow_up_title=t["follow_up_title"],
        follow_up=[BULLET_PREFIX + p for p in translated_followup],
        audio_url=(
            f"/api/audio/{guide_id}/{audio_filename}" if audio_filename else ""
        ),
        audio_engine=audio_engine,
    ), warnings


def _safe_translate(texts: list[str], lang: str) -> tuple[list[str], str]:
    """Never fail a guide because a free translation API throttled."""
    if lang == "en" or not texts:
        return texts, "template"
    try:
        return _translate_block(texts, lang)
    except language_service.TranslationUnavailable as exc:
        logger.warning("Translation unavailable: %s", exc)
        return texts, "unavailable (original English kept)"


def share_url(guide_id: str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/guide/{guide_id}"
