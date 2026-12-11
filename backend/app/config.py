import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
DATA_DIR = BASE_DIR / "data"
RUNTIME_DIR = Path(os.environ.get("SAMAJH_RUNTIME_DIR") or (BASE_DIR / "runtime"))
AUDIO_DIR = RUNTIME_DIR / "audio"
DB_PATH = RUNTIME_DIR / "samajh.db"


class Settings(BaseSettings):
    # backend/.env (not backend/app/.env) sits next to requirements.txt; cwd is not relied on.
    model_config = SettingsConfigDict(env_file=str(PROJECT_DIR / ".env"), extra="ignore")

    app_name: str = "SAMAJH API"
    guide_ttl_hours: int = 24
    session_ttl_hours: int = 24
    cookie_secure: bool = False
    """Set COOKIE_SECURE=true when the app is served over HTTPS."""
    auth_rate_limit_attempts: int = 10
    """Sliding-window limit per IP for login/register (window is 15 minutes)."""
    max_upload_mb: int = 15
    max_pdf_pages: int = 5
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    trust_forwarded_for: bool = False
    """Set TRUST_FORWARDED_FOR=true when a reverse proxy (nginx) sits in front, so the
    X-Forwarded-For header, not the proxy's socket address, identifies the client.
    Leave false when the port is exposed directly, or clients can spoof their IP."""
    ocr_languages: str = "eng+hin+guj"
    """Tesseract language set for the first OCR pass (tessdata names, '+'-joined)."""
    ocr_indian_languages: str = "hin+guj"
    """Second pass used when the first returns no text (Indic-only document)."""
    tesseract_cmd: str = ""
    """Absolute path to tesseract.exe on Windows, e.g. C:\\Program Files\\Tesseract-OCR\\tesseract.exe"""

    public_base_url: str = "http://localhost:5173"
    """Used when building the share_url returned to the staff portal."""

    admin_emails: str = ""
    """Comma-separated accounts promoted to the admin role on startup."""

    # BHASHINI ULCA (optional). Leave blank to use the open-source fallback.
    bhashini_user_id: str = ""
    bhashini_api_key: str = ""
    bhashini_pipeline_id: str = ""
    bhashini_tts_pipeline_id: str = ""
    bhashini_inference_url: str = "https://dhruva-api.bhashini.gov.in/services/inference/pipeline"
    # Response key holding the translated text from the user's configured pipeline
    bhashini_translation_output_key: str = "translatedText"
    # Response key holding base64 audio from the user's configured TTS pipeline
    bhashini_tts_output_key: str = "audioContent"

    @property
    def bhashini_enabled(self) -> bool:
        return bool(self.bhashini_user_id and self.bhashini_api_key and self.bhashini_pipeline_id)

    @property
    def admin_email_list(self) -> list[str]:
        return [e.strip().lower() for e in self.admin_emails.split(",") if e.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
