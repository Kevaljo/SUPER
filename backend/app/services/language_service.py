"""Regional translation and speech synthesis.

Primary path: BHASHINI ULCA (configured through .env).
Fallback path: deep-translator (Google) for text and edge-tts / gTTS for audio,
so the app produces real Hindi/Gujarati MP3s without any API keys.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

from app.config import get_settings
from app.services import templates

logger = logging.getLogger(__name__)

DEEPL_TRANSLATOR_CODE = {"hi": "hi", "gu": "gu", "en": "en"}
EDGE_VOICES = {
    "hi": "hi-IN-SwaraNeural",
    "gu": "gu-IN-DhwaniNeural",
    "en": "en-IN-NeerjaNeural",
}
# Elderly and low-literacy listeners need a slower, clearer pace than the default.
# Gujarati is spoken more slowly than Hindi here: listeners reported it was harder to follow.
EDGE_RATE = {"hi": "-10%", "gu": "-16%", "en": "-8%"}
BHASHINI_SOURCE_LANG = "en"
BHASHINI_TGT_LANG = {"hi": "hi", "gu": "gu", "en": "en"}
BHASHINI_TTS_LANG = {"hi": "hi", "gu": "gu", "en": "en"}
GTTS_LANG = {"hi": "hi", "gu": "gu", "en": "en"}

CJK_AND_OTHER = re.compile(r"[\u4e00-\u9fff\uac00-\ud7af\u3040-\u30ff]")
EXPECTED_SCRIPT = {"hi": re.compile(r"[\u0900-\u097F]"), "gu": re.compile(r"[\u0A80-\u0AFF]")}


class BhashiniError(RuntimeError):
    pass


class BhashiniClient:
    """Minimal ULCA pipeline client (translation + TTS)."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def enabled(self) -> bool:
        return self.settings.bhashini_enabled

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": self.settings.bhashini_api_key,
            "userID": self.settings.bhashini_user_id,
            "Content-Type": "application/json",
        }

    def _post(self, body: dict, timeout: float = 30.0) -> dict:
        try:
            response = httpx.post(
                self.settings.bhashini_inference_url,
                json=body,
                headers=self._headers(),
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise BhashiniError(f"BHASHINI request failed: {exc}") from exc

    def translate(self, texts: list[str], target: str) -> list[str]:
        if not texts:
            return []
        body = {
            "pipelineTasks": [
                {
                    "taskType": "translation",
                    "config": {
                        "language": {
                            "sourceLanguage": BHASHINI_SOURCE_LANG,
                            "targetLanguage": BHASHINI_TGT_LANG[target],
                        },
                        "serviceId": self.settings.bhashini_pipeline_id,
                    },
                }
            ],
            "inputData": {"input": [{"source": t} for t in texts]},
        }
        payload = self._post(body)
        try:
            outputs = payload["pipelineResponse"][0]["output"]
        except (KeyError, IndexError, TypeError) as exc:
            raise BhashiniError("Unexpected BHASHINI translation response shape.") from exc
        results = [out.get(self.settings.bhashini_translation_output_key, "") for out in outputs]
        if len(results) != len(texts) or not all(results):
            raise BhashiniError("BHASHINI returned an incomplete translation.")
        return results

    def tts(self, text: str, lang: str) -> bytes:
        body = {
            "pipelineTasks": [
                {
                    "taskType": "tts",
                    "config": {
                        "language": {"sourceLanguage": BHASHINI_TTS_LANG[lang]},
                        "serviceId": self.settings.bhashini_tts_pipeline_id
                        or self.settings.bhashini_pipeline_id,
                    },
                }
            ],
            "inputData": {"input": [{"source": text}]},
        }
        payload = self._post(body, timeout=60.0)
        try:
            encoded = payload["pipelineResponse"][0]["audio"][0][
                self.settings.bhashini_tts_output_key
            ]
        except (KeyError, IndexError, TypeError) as exc:
            raise BhashiniError("Unexpected BHASHINI TTS response shape.") from exc
        return base64.b64decode(encoded)


_bhashini = BhashiniClient()


def _script_ok(lang: str, text: str) -> bool:
    if lang == "en":
        return not CJK_AND_OTHER.search(text)
    pattern = EXPECTED_SCRIPT[lang]
    # Untranslated PII placeholders (e.g. [REDACTED_PHONE]) stay Latin by design;
    # counting their letters would fail an otherwise correct translation.
    letters = [ch for ch in REDACTION_PLACEHOLDER.sub("", text) if ch.isalpha()]
    if not letters:
        return True  # nothing translatable left, e.g. "500mg"
    native = sum(1 for ch in letters if pattern.match(ch))
    return native / len(letters) > 0.5


REDACTION_PLACEHOLDER = re.compile(r"\[[A-Z_]+\]")


def translate_texts(texts: list[str], lang: str) -> tuple[list[str], str]:
    """Translate English -> Hindi/Gujarati. Returns (texts, engine).

    The result is spot-checked for the target script; a provider that returns
    English or unrelated scripts is rejected and the next provider is tried.
    Raises TranslationUnavailable if every provider fails.
    """
    if lang == "en":
        return texts, "template-en"
    if _bhashini.enabled:
        try:
            result = _bhashini.translate(texts, lang)
            if all(_script_ok(lang, r) for r in result):
                return result, "bhashini"
            logger.warning("BHASHINI output failed the script check; using deep-translator.")
        except BhashiniError as exc:
            logger.warning("%s; falling back to deep-translator.", exc)

    from deep_translator import GoogleTranslator

    translator = GoogleTranslator(source="en", target=DEEPL_TRANSLATOR_CODE[lang])
    out: list[str] = []
    for text in texts:
        pieces = [p for p in _chunks(text) if p.strip()]
        translated = [_gtx_translate(piece, lang) for piece in pieces]
        if any(part is None for part in translated):
            out.append(_translate_with_retry(translator, " ".join(pieces)))
        else:
            out.append(" ".join(translated))
    if texts and not all(_script_ok(lang, r) for r in out if r.strip()):
        raise TranslationUnavailable("deep-translator returned text in the wrong script.")
    return out, "google-translate (gtx)"


GTX_URL = "https://translate.googleapis.com/translate_a/single"
_gtx_failures = {"count": 0}


def _gtx_translate(text: str, lang: str) -> str | None:
    """Translate one piece via Google's public gtx endpoint (JSON, no HTML scraping)."""
    if not text.strip():
        return ""
    if _gtx_failures["count"] >= 3:
        return None
    params = {"client": "gtx", "sl": "en", "tl": DEEPL_TRANSLATOR_CODE[lang], "dt": "t", "q": text}
    try:
        response = httpx.get(GTX_URL, params=params, timeout=20.0)
        response.raise_for_status()
        segments = response.json()[0]
        return "".join(segment[0] for segment in segments if segment and segment[0])
    except (httpx.HTTPError, ValueError, TypeError, IndexError) as exc:
        _gtx_failures["count"] += 1
        logger.warning("gtx translation failed: %s", exc)
        return None


MAX_TRANSLATE_CHARS = 450
CHUNK_SPLIT = re.compile(r"(?<=[.;])\s+")


class TranslationUnavailable(RuntimeError):
    """Raised when no translation provider returned a usable translation."""


def _chunks(text: str) -> list[str]:
    if len(text) <= MAX_TRANSLATE_CHARS:
        return [text]
    parts, current = [], ""
    for piece in CHUNK_SPLIT.split(text):
        candidate = f"{current} {piece}".strip()
        if len(candidate) > MAX_TRANSLATE_CHARS and current:
            parts.append(current)
            current = piece
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


def _translate_with_retry(translator, text: str, attempts: int = 3) -> str:
    """Google's free endpoint throttles at ~5 req/s; back off briefly instead of failing."""
    from deep_translator.exceptions import TooManyRequests

    last_error = ""
    for attempt in range(attempts):
        try:
            return translator.translate(text) if text.strip() else ""
        except TooManyRequests:
            time.sleep(1.2 * (attempt + 1))
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            break
    raise TranslationUnavailable(f"deep-translator failed for {text[:30]!r}: {last_error or 'rate limited'}")


def build_medicine_sentences(medications: list, lang: str) -> list[str]:
    return [templates.medicine_sentence(med, lang) for med in medications]


def speakable_intro(lang: str) -> str:
    return templates.heading(lang, "greeting")


def _edge_tts(text: str, lang: str, target: Path) -> None:
    """edge-tts is aiohttp-based; run it in a short-lived child process so it
    works identically inside FastAPI's event loop and in a plain thread."""
    import edge_tts

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_save_edge(text, lang, target))
        return

    script = (
        "import asyncio, sys\n"
        "import edge_tts\n"
        "async def run():\n"
        "    c = edge_tts.Communicate(sys.argv[1], sys.argv[2], rate=sys.argv[4])\n"
        "    await c.save(sys.argv[3])\n"
        "asyncio.run(run())\n"
    )
    workdir = Path(__file__).resolve().parents[2]
    subprocess.run(
        [sys.executable, "-c", script, text, EDGE_VOICES[lang], str(target), EDGE_RATE[lang]],
        cwd=str(workdir),
        check=True,
        timeout=90,
    )


async def _save_edge(text: str, lang: str, target: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(text, EDGE_VOICES[lang], rate=EDGE_RATE[lang]).save(str(target))


def _gtts(text: str, lang: str, target: Path) -> None:
    from gtts import gTTS

    gTTS(text=text, lang=GTTS_LANG[lang]).save(str(target))


def _speech_ready(text: str) -> str:
    """Strip list bullets and markdown so the voice reads sentences, not symbols."""
    cleaned = re.sub(r"[\u2022*_#]+", " ", text)
    cleaned = re.sub(r"\s*\n+\s*", ". ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip()


def synthesise_audio(text: str, lang: str, target: Path) -> str:
    """Write a real MP3 at `target` and return the engine name."""
    target.parent.mkdir(parents=True, exist_ok=True)
    text = _speech_ready(text)
    if _bhashini.enabled:
        try:
            audio = _bhashini.tts(text, lang)
            target.write_bytes(audio)
            return "bhashini"
        except BhashiniError as exc:
            logger.warning("%s; falling back to edge-tts.", exc)

    try:
        _edge_tts(text, lang, target)
        if target.exists() and target.stat().st_size > 0:
            return "edge-tts"
    except Exception as exc:  # noqa: BLE001 - network/voice errors vary by platform
        logger.warning("edge-tts failed (%s); trying gTTS.", exc)

    try:
        _gtts(text, lang, target)
        return "gtts"
    except Exception as exc:  # noqa: BLE001
        logger.warning("gTTS failed (%s); using offline espeak fallback.", exc)

    return _espeak(text, lang, target)


def _espeak(text: str, lang: str, target: Path) -> str:
    """Last-resort offline WAV via espeak-ng (written with an .mp3 name for a single content type)."""
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if not espeak:
        raise RuntimeError(f"All TTS engines failed for '{lang}': no network TTS and espeak-ng is not installed.")
    voice = {"hi": "hi", "gu": "gu", "en": "en"}[lang]
    subprocess.run([espeak, "-v", voice, "-w", str(target), text], check=True, timeout=60)
    return "espeak-ng (offline, WAV)"
