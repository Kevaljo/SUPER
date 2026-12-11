"""Security contract: accounts, CSRF, sessions and strict per-user isolation."""

from __future__ import annotations

import os
import tempfile
import uuid

os.environ["SAMAJH_RUNTIME_DIR"] = tempfile.mkdtemp(prefix="samajh-tests-")
os.environ["AUTH_RATE_LIMIT_ATTEMPTS"] = "1000"

import pytest
from fastapi.testclient import TestClient

from app.services import language_service, simplifier_service
from main import app

PASSWORD = "StrongPass123"


@pytest.fixture(autouse=True)
def offline_language(monkeypatch):
    """Deterministic pipeline: no network translation or TTS during tests."""
    monkeypatch.setattr(language_service, "translate_texts", lambda texts, lang: (texts, "test"))

    def fake_audio(text, lang, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"ID3-test-audio")
        return "test"

    monkeypatch.setattr(language_service, "synthesise_audio", fake_audio)


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, label: str) -> tuple[dict, str]:
    email = f"{label.lower()}-{uuid.uuid4().hex[:10]}@hospital.test"
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": f"Nurse {label}",
            "email": email,
            "password": PASSWORD,
            "hospital_name": f"{label} Hospital",
            "default_language": "hi",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    return body["user"], body["csrf_token"]


def guide_payload() -> dict:
    return {
        "title_label": "Ward 3 - Bed 12",
        "medications": [
            {
                "name": "Metformin",
                "dosage": "500mg",
                "frequency_code": "BD",
                "schedule": ["morning", "night"],
                "after_food": True,
            }
        ],
        "lifestyle_and_precautions": {"text": "", "items": ["Avoid heavy lifting."]},
        "follow_up": {"text": "", "items": ["Review after 14 days."]},
        "languages": ["en"],
        "pii_anonymized": True,
        "consent_obtained": True,
    }


def publish(client: TestClient, csrf: str) -> dict:
    response = client.post(
        "/api/generate-guide", json=guide_payload(), headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_register_sets_httponly_cookie(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Nurse Asha",
            "email": f"asha-{uuid.uuid4().hex[:8]}@hospital.test",
            "password": PASSWORD,
            "hospital_name": "Civil Hospital",
            "default_language": "hi",
        },
    )
    assert response.status_code == 200
    cookie_header = response.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie_header
    assert client.cookies.get("samajh_session")
    assert client.get("/api/auth/me").status_code == 200


def test_login_rate_limit_uses_forwarded_ip_when_trusted(client: TestClient, monkeypatch) -> None:
    """Behind nginx every request shares the proxy's address; without this, one client's
    failed logins would rate-limit the whole hospital."""
    from app.config import get_settings

    contact = {"email": "nobody@hospital.test", "password": "WrongPass123"}
    settings = get_settings()

    monkeypatch.setattr(settings, "trust_forwarded_for", False)
    codes = {
        client.post("/api/auth/login", json=contact, headers={"X-Forwarded-For": ip}).status_code
        for ip in ("203.0.113.7", "198.51.100.9")
    }
    assert codes == {401}

    monkeypatch.setattr(settings, "trust_forwarded_for", True)
    monkeypatch.setattr(settings, "auth_rate_limit_attempts", 1)
    first = client.post("/api/auth/login", json=contact, headers={"X-Forwarded-For": "203.0.113.7"})
    same_ip = client.post("/api/auth/login", json=contact, headers={"X-Forwarded-For": "203.0.113.7"})
    other_ip = client.post("/api/auth/login", json=contact, headers={"X-Forwarded-For": "198.51.100.9"})
    assert first.status_code == 401
    assert same_ip.status_code == 429
    assert other_ip.status_code == 401


def test_csrf_required_on_mutation(client: TestClient) -> None:
    _, _csrf = register(client, "csrfa")
    response = client.post("/api/generate-guide", json=guide_payload())
    assert response.status_code == 403


def test_user_b_cannot_list_or_delete_user_a_guide(client: TestClient) -> None:
    _, csrf_a = register(client, "alice")
    guide = publish(client, csrf_a)

    _, csrf_b = register(client, "bob")
    listed = client.get("/api/user/guides")
    assert listed.status_code == 200
    ids = [item["guide_id"] for item in listed.json()["guides"]]
    assert guide["guide_id"] not in ids

    deleted = client.delete(
        f"/api/guides/{guide['guide_id']}", headers={"X-CSRF-Token": csrf_b}
    )
    assert deleted.status_code == 404


def test_custom_terms_are_isolated(client: TestClient) -> None:
    _, csrf_a = register(client, "carol")
    response = client.post(
        "/api/user/custom-terms",
        json={"term_key": "zymoflam", "generic_name": "Metformin", "plain_description": "to control blood sugar"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert response.status_code == 200
    terms_a = client.get("/api/user/custom-terms").json()["terms"]
    assert len(terms_a) == 1

    _, _csrf_b = register(client, "dave")
    assert client.get("/api/user/custom-terms").json()["terms"] == []

    line = "Tab. Zymoflam 500mg OD PC"
    assert simplifier_service.parse_medication(line, terms_a).recognized is True
    assert simplifier_service.parse_medication(line, []).recognized is False


def test_public_guide_survives_without_cookie_then_404_after_revoke(client: TestClient) -> None:
    _, csrf_a = register(client, "erin")
    guide = publish(client, csrf_a)

    with TestClient(app) as anonymous:
        public = anonymous.get(f"/api/guides/{guide['guide_id']}")
        assert public.status_code == 200
        assert public.json()["guide_id"] == guide["guide_id"]

    revoked = client.delete(
        f"/api/guides/{guide['guide_id']}", headers={"X-CSRF-Token": csrf_a}
    )
    assert revoked.status_code == 200
    assert client.get(f"/api/guides/{guide['guide_id']}").status_code == 404


def test_revoking_session_invalidates_cookie(client: TestClient) -> None:
    _, csrf = register(client, "frank")
    listing = client.get("/api/auth/sessions").json()
    current = listing["current_session_id"]
    revoked = client.delete(f"/api/auth/sessions/{current}", headers={"X-CSRF-Token": csrf})
    assert revoked.status_code == 200
    assert client.get("/api/auth/me").status_code == 401
