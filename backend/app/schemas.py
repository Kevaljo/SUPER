from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Language = Literal["hi", "gu", "en"]


class FrequencyInfo(BaseModel):
    code: str = ""
    meaning: str = ""
    times_per_day: int | None = None


class Medication(BaseModel):
    name: str
    form: str = ""
    dosage: str = ""
    frequency_code: str = ""
    frequency_meaning: str = ""
    timings: list[str] = Field(default_factory=list)  # AC / PC / empty
    duration: str = ""
    purpose: str = ""
    schedule: list[str] = Field(default_factory=list)  # morning/afternoon/night/as_needed
    before_food: bool | None = None
    after_food: bool | None = None
    recognized: bool = False
    needs_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    raw_line: str = ""


class Section(BaseModel):
    text: str = ""
    items: list[str] = Field(default_factory=list)


class ParsedDraft(BaseModel):
    medications: list[Medication] = Field(default_factory=list)
    lifestyle_and_precautions: Section = Field(default_factory=Section)
    follow_up: Section = Field(default_factory=Section)
    unrecognized_lines: list[str] = Field(default_factory=list)
    redactions: dict[str, int] = Field(default_factory=dict)
    review_required: bool = False


class ExtractResponse(BaseModel):
    filename: str
    pages: int
    raw_text: str
    anonymized_text: str
    draft: ParsedDraft
    warnings: list[str] = Field(default_factory=list)


class GenerateGuideRequest(BaseModel):
    title_label: str = ""
    medications: list[Medication] = Field(default_factory=list)
    lifestyle_and_precautions: Section = Field(default_factory=Section)
    follow_up: Section = Field(default_factory=Section)
    unrecognized_lines: list[str] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=lambda: ["hi"])
    pii_anonymized: bool = False
    consent_obtained: bool = False


class GuideMedicine(BaseModel):
    name: str
    dosage: str
    purpose: str
    schedule_text: str
    schedule: list[str]
    before_food: bool | None = None
    after_food: bool | None = None
    needs_review: bool = False


class GuideLanguageBlock(BaseModel):
    language: Language
    greeting: str
    listen_all_label: str
    medicines: list[GuideMedicine]
    precautions_title: str
    precautions: list[str]
    follow_up_title: str
    follow_up: list[str]
    audio_url: str
    audio_engine: str


class GenerateGuideResponse(BaseModel):
    guide_id: str
    share_url: str
    share_path: str = ""
    qr_code: str
    expires_at: str
    languages: list[Language]
    status: str = "published"


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)
    hospital_name: str = Field(default="", max_length=160)
    default_language: Language = "hi"


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdate(BaseModel):
    full_name: str | None = None
    hospital_name: str | None = None
    department: str | None = None
    default_language: Language | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class CustomTermCreate(BaseModel):
    term_key: str = Field(min_length=2, max_length=80)
    generic_name: str = Field(min_length=2, max_length=120)
    plain_description: str = Field(default="", max_length=300)


class AdminUserUpdate(BaseModel):
    role: Literal["staff", "doctor", "admin"] | None = None
    hospital_name: str | None = None
    department: str | None = None
    is_active: bool | None = None


class GuideResponse(BaseModel):
    guide_id: str
    created_at: str
    expires_at: str
    languages: dict[str, GuideLanguageBlock]
    safety_notice: str
    warnings: list[str] = Field(default_factory=list)
