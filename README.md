# SAMAJH (समझ) — Hospital Discharge Instruction Simplification

Staff upload a printed or scanned discharge summary. The server runs OCR, redacts personal
details, splits the summary into medications, precautions and follow-up, simplifies the wording,
translates it into Hindi / Gujarati / English, generates spoken audio and a printable PDF, and
publishes a 24-hour link (with a QR code) that the patient opens on their own phone.

SAMAJH never diagnoses or prescribes. No generative model writes clinical text: the wording comes
from fixed templates, and translation only changes the language.

---
.
## Contents

1. [How it works](#how-it-works)
2. [Repository layout](#repository-layout)
3. [Prerequisites](#prerequisites)
4. [Install Tesseract OCR](#install-tesseract-ocr)
5. [Run locally (development)](#run-locally-development)
6. [Run with Docker (production)](#run-with-docker-production)
7. [First login and creating an admin](#first-login-and-creating-an-admin)
8. [Configuration reference](#configuration-reference)
9. [HTTP API](#http-api)
10. [Frontend routes](#frontend-routes)
11. [BHASHINI (optional, for Indic voice quality)](#bhashini-optional-for-indic-voice-quality)
12. [Testing](#testing)
13. [Privacy and safety](#privacy-and-safety)
14. [Troubleshooting](#troubleshooting)
15. [Known limitations](#known-limitations)

---

## How it works

```
upload ──► OCR ──► PII redaction ──► segmentation ──► simplifier ──► staff review
                                                                            │
                          patient link with QR ◄── PDF ◄── audio ◄── translation
```

| Stage | What happens | Where |
| --- | --- | --- |
| Extract | Digital-text PDFs are read from their text layer; images and scans go through PyMuPDF render → OpenCV cleanup → Tesseract (two passes, `eng+hin+guj` then `hin+guj`). | `app/services/ocr_service.py` |
| Redact | Names, phone, address, UHID/IPD, Aadhaar and e-mail are stripped by regex **before** anything else touches the text. | `app/services/parser_service.py` |
| Segment | The document is split into medications, precautions ("lifestyle") and follow-up. | `app/services/parser_service.py` |
| Simplify | Abbreviations (`BD`, `TDS`, `PC`, ...) and dosages are parsed by a rule engine against the medicine dictionary. Anything it cannot parse is flagged amber for the nurse. | `app/services/simplifier_service.py` |
| Review | The nurse fixes flags, picks the priority language, and confirms anonymisation + consent. | `frontend/src/components/VerificationBoard.jsx` |
| Translate + speak | All three languages are always generated. Translation: BHASHINI → deep-translator. Speech: BHASHINI → edge-tts → gTTS → espeak. | `app/services/language_service.py` |
| Publish | Guide JSON, MP3s and a QR code are written to the runtime volume behind a random id; a link valid for `GUIDE_TTL_HOURS` is returned. | `app/services/storage_service.py`, `app/services/guide_service.py` |
| Patient view | Language toggle, audio playback, schedule cards, PDF download. No login needed — the link is the credential. | `frontend/src/pages/PatientGuide.jsx` |

Accounts, sessions and roles are handled by `app/services/auth_service.py` (Argon2id password
hashing, HttpOnly session cookie + CSRF token). Everything is stored in one SQLite file.

## Repository layout

```
SUPER/
├── docker-compose.yml           backend + frontend containers (nginx in front)
├── .env.example                 values docker-compose reads for deployment
├── backend/
│   ├── main.py                  FastAPI app, CORS, lifespan (init db, purge, promote admins)
│   ├── Dockerfile               production image (includes Tesseract en/hi/gu data)
│   ├── requirements.txt
│   ├── .env.example
│   └── app/
│       ├── config.py            every setting, read from backend/.env
│       ├── db.py                SQLite schema + migrations (WAL mode)
│       ├── dependencies.py      auth/CSRF dependencies
│       ├── schemas.py           Pydantic request/response models
│       ├── routers/             auth, users, guides, admin
│       ├── services/            ocr, parser, simplifier, language, guide, pdf, qr,
│       │                        storage, summary, admin, user, medicine_catalog, templates
│       ├── data/
│       │   ├── medical_dictionary.json   174 medicines + abbreviations/timings/forms
│       │   └── fonts/                    NotoSans, NotoSansDevanagari, NotoSansGujarati
│       └── runtime/             (created at run time) SQLite db, guide JSON, MP3s
├── backend/tests/               pytest suite
├── backend/docs/                notes (e.g. postgres-migration.md)
└── frontend/
    ├── Dockerfile               build the React app, serve it with nginx
    ├── nginx.conf               proxies /api to the backend, SPA fallback
    ├── .env.example
    └── src/
        ├── App.jsx              routes
        ├── api/client.js        fetch wrapper, CSRF header, 401 handling
        ├── context/AuthContext.jsx
        ├── pages/               Login, Register, StaffDashboard, PatientGuide, MyGuides,
        │                        MyDictionary, Settings, Admin, NotFound
        └── components/          Navbar, ProtectedRoute, VerificationBoard, PublishPanel,
                                 AudioButton, SafetyBanner, ThemeToggle, ThankYouCard
```

`index.html`, `styles.css` and `app.js` at the repository root are an older static pitch page.
They are not part of the application — the real app is `backend/` + `frontend/`.

## Prerequisites

| Tool | Version | Needed for |
| --- | --- | --- |
| Python | 3.10+ (tested 3.12) | backend |
| Node.js | 18+ (tested 24) | frontend |
| Tesseract OCR | 5.x | scanned PDFs and images only |

A PDF with a text layer (most hospital-printed PDFs) is read without Tesseract. Without it,
image and scanned uploads return HTTP 503 with a clear message.

## Install Tesseract OCR

- **Windows**: install the [UB-Mannheim build](https://github.com/UB-Mannheim/tesseract/wiki), then
  either add `C:\Program Files\Tesseract-OCR` to `PATH` or set `TESSERACT_CMD` in `backend/.env`.
- **macOS**: `brew install tesseract tesseract-lang`
- **Ubuntu/Debian**: `sudo apt install tesseract-ocr tesseract-ocr-hin tesseract-ocr-guj`
- **Docker**: nothing to do — the backend image already installs them.

The default install ships `eng` only. Hindi and Gujarati pages OCR as garbage without the extra
language data. Verify with `tesseract --version` and `tesseract --list-langs`.

## Run locally (development)

**Backend**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
Copy-Item .env.example .env           # macOS/Linux: cp .env.example .env
uvicorn main:app --reload --port 8000
```

`requirements.txt` pins the `en_core_web_sm` spaCy model as a direct wheel URL, so no separate
`spacy download` step is needed.

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/health

**Frontend**

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to port 8000 (`frontend/vite.config.js:8-13`), so
there is no CORS setup in development. Leave `VITE_API_BASE` blank so the app calls the same origin.

**End-to-end surface check without Tesseract:** POST any text-layer PDF to `/api/extract` from the
docs page, or upload it in the UI. Images always need Tesseract.

## Run with Docker (local / compose)

From the repository root:

```sh
cp .env.example .env      # Windows: Copy-Item .env.example .env
# edit .env — at minimum PUBLIC_BASE_URL, CORS_ORIGINS and ADMIN_EMAILS
docker compose up -d --build
```

## Deploy to production (OCI + Jenkins + rootless Podman)

Production does **not** use compose. Jenkins runs `Jenkinsfile`, which builds both images,
pushes them to Docker Hub and deploys them on the `super-network` Podman network. The full
runbook — gateway, secrets, volume protection, verification commands, troubleshooting — is
in [`backend/docs/podman-deployment.md`](backend/docs/podman-deployment.md).

Key differences from compose:

- nginx resolves `backend` via the Podman gateway `10.89.0.1`, not Docker's `127.0.0.11`
  (`frontend/nginx.conf:8`). Override at build time with `--build-arg PODMAN_DNS=...`.
- The backend port 8000 is **not published**; only nginx on 8080 is public.
- Settings come from the Jenkins `samajh-env` secret file; the Docker Hub token from the
  `dockerhub-token` credential. Nothing secret is committed.

### Compose notes

- App: `http://<server>:8080` (change the host port with `FRONTEND_PORT`)
- The frontend container serves the built React app **and** proxies `/api` to the backend
  (`frontend/nginx.conf:6-15`), so the page and the API share one origin and the session cookie works.
- The backend port is published on `127.0.0.1` only. nginx is the single public door.
- Data (SQLite, guide JSON, audio) lives in the `backend-runtime` Docker volume. **This volume starts
  empty on a fresh install**, so there are no accounts until you register one (see below).

For HTTPS or a domain, put a TLS terminator in front of port 8080 (Caddy, Traefik, or a host nginx
with a certificate). Then set:

- `PUBLIC_BASE_URL=https://samajh.example.com` and the same value in `CORS_ORIGINS`
- `COOKIE_SECURE=true` (a `Secure` cookie is silently dropped over plain `http://`)
- keep `TRUST_FORWARDED_FOR=true` and make sure the proxy sends `X-Forwarded-For` and
  `X-Forwarded-Proto`.

## First login and creating an admin

**Nothing is seeded.** On a fresh database the only way in is to register.

1. Set `ADMIN_EMAILS=you@hospital.org` (in `backend/.env`, or `.env` for Docker).
2. Start the app, open `/register`, and create that account. The email is matched against
   `ADMIN_EMAILS`, so it is created with the `admin` role. (An existing matching account is also
   promoted on every start — `app/services/admin_service.py:16`.)
3. Sign in, open **Admin** in the navbar (`/admin`).

Admins can change a user's role (`staff`, `doctor`, `admin`), reassign hospital and department,
and deactivate an account — which revokes its sessions immediately. Guardrails: you cannot change
your own role or deactivate yourself, and the last active admin cannot be removed. Every change is
audited as `ADMIN_UPDATE_USER`.

**Forgotten password:** there is no email reset and no way for an admin to set another user's
password (`AdminUserUpdate` in `backend/app/schemas.py:133` accepts only role, hospital, department
and active state). A signed-in user changes their own password at `/settings`, which requires the
current password. If every admin password is lost, register a new account, set its email in
`ADMIN_EMAILS`, restart the backend, and promote it — the old accounts remain but are unreachable.

## Configuration reference

### `backend/.env` (local development)

| Variable | Default | Meaning |
| --- | --- | --- |
| `TESSERACT_CMD` | auto | Full path to `tesseract.exe` on Windows |
| `OCR_LANGUAGES` | `eng+hin+guj` | First-pass Tesseract languages |
| `OCR_INDIAN_LANGUAGES` | `hin+guj` | Second pass for Indic-only scans |
| `MAX_UPLOAD_MB` | `15` | Upload size cap |
| `MAX_PDF_PAGES` | `5` | PDF page cap |
| `GUIDE_TTL_HOURS` | `24` | How long a patient link lives |
| `SESSION_TTL_HOURS` | `24` | Staff session length |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated browser origins allowed to call the API |
| `PUBLIC_BASE_URL` | `http://localhost:5173` | Base for the patient share link / QR |
| `ADMIN_EMAILS` | empty | Comma-separated emails given the admin role |
| `COOKIE_SECURE` | `false` | `true` only when served over HTTPS |
| `TRUST_FORWARDED_FOR` | `false` | `true` behind a reverse proxy, so rate limits and audit IPs use the real client |
| `AUTH_RATE_LIMIT_ATTEMPTS` | `10` | Login/register attempts per IP per 15 minutes |
| `SAMAJH_RUNTIME_DIR` | `app/runtime` | Where the database, guides and audio are written |
| `BHASHINI_*` | empty | See the BHASHINI section |

### `frontend/.env`

| Variable | Default | Meaning |
| --- | --- | --- |
| `VITE_API_BASE` | empty | API origin. Leave blank when the app and API share an origin (Vite proxy / nginx) |
| `VITE_API_PROXY` | `http://localhost:8000` | Dev-only proxy target |

### Root `.env` (docker compose)

Same names as the backend, plus `FRONTEND_PORT` (default `8080`). See `.env.example`.

## HTTP API

All endpoints are under `/api`. Everything except `/api/health` and the public patient routes needs
a session cookie; mutating requests also need the `X-CSRF-Token` header (the value of the
`samajh_csrf` cookie, read automatically by `frontend/src/api/client.js`).

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/health` | none | Status, BHASHINI on/off, TTLs |
| POST | `/api/auth/register` | none | Create an account (body: full name, email, password, hospital, default language) |
| POST | `/api/auth/login` | none | Sign in; sets `samajh_session` (HttpOnly) + `samajh_csrf` |
| POST | `/api/auth/logout` | session + CSRF | End this session |
| POST | `/api/auth/logout-all` | session + CSRF | End every session for the user |
| GET | `/api/auth/me` | session | Current user |
| GET | `/api/auth/sessions` | session | List active sessions |
| DELETE | `/api/auth/sessions/{id}` | session + CSRF | Revoke one session |
| GET/PATCH | `/api/user/profile` | session | Read / update profile |
| POST | `/api/user/change-password` | session + CSRF | Change password |
| GET/POST | `/api/user/custom-terms` | session | Personal terminology corrections |
| DELETE | `/api/user/custom-terms/{id}` | session + CSRF | Remove one |
| GET | `/api/user/guides` | session | Guides published by this user |
| GET | `/api/user/audit-logs` | session | This user's audit trail |
| POST | `/api/extract` | session | Upload a discharge summary → redacted, segmented candidate |
| GET | `/api/medicines/suggest?q=` | session | Autocomplete from the 174-medicine catalog |
| POST | `/api/generate-guide` | session + CSRF | Publish a guide (all three languages) |
| DELETE | `/api/guides/{id}` | session + CSRF | Delete a guide |
| GET | `/api/guides/{id}` | none | Public patient guide (the link is the credential) |
| GET | `/api/audio/{guide_id}/{file}` | none | Public MP3 |
| GET | `/api/guides/{id}/pdf` | none | Public printable PDF |
| GET | `/api/admin/stats` | admin | Dashboard counts |
| GET | `/api/admin/users` | admin | Every user |
| PATCH | `/api/admin/users/{id}` | admin + CSRF | Role / hospital / active state |

Routes are declared in `backend/app/routers/` (`auth.py`, `users.py`, `guides.py`, `admin.py`).

## Frontend routes

| Route | Access | Page |
| --- | --- | --- |
| `/login`, `/register` | public | Sign in / create account |
| `/` | signed in | Upload → verify → publish |
| `/my-guides` | signed in | Previously published guides |
| `/dictionary` | signed in | Personal term corrections |
| `/settings` | signed in | Profile, password, sessions |
| `/admin` | admin | Users and roles |
| `/guide/:id` | public | Patient view |
| `*` | public | Not found |

## BHASHINI (optional, for Indic voice quality)

Fill `BHASHINI_USER_ID`, `BHASHINI_API_KEY`, `BHASHINI_PIPELINE_ID` (and optionally
`BHASHINI_TTS_PIPELINE_ID`) to route translation and speech through the national ULCA endpoint.
The response key names (`translatedText`, `audioContent`) are configurable because they depend on
your ULCA pipeline.

Without keys, translation uses `deep-translator` and speech uses `edge-tts`, then `gTTS`, then
`espeak`. If BHASHINI fails or returns text in the wrong script, the backend falls back
automatically.

Gujarati is spoken 16% slower than default and Hindi 10% slower
(`EDGE_RATE` in `app/services/language_service.py`), because the neural voices run fast by default.

## Testing

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

The suite covers registration, cookies, sessions, CSRF enforcement, per-user isolation, admin
guardrails and rate limiting. It monkeypatches translation and TTS, so it needs no network keys.
Tests use a temporary runtime directory and never touch your real database.

The frontend has no test runner; verify it with `npm run build`.

## Privacy and safety

- PII (names, phone, address, UHID/IPD, Aadhaar, e-mail) is regex-redacted before segmentation or
  translation.
- Guides live in the runtime directory (SQLite index + JSON + MP3) and are deleted after
  `GUIDE_TTL_HOURS` (default 24 h).
- A medicine or line the rule engine cannot parse is flagged amber and blocks publishing until a
  dosage is supplied.
- No generative model writes clinical text. Templates carry the fixed schedule wording; translation
  only converts language.
- Passwords are hashed with Argon2id; sessions are HttpOnly cookies backed by rows in SQLite and
  revoked on deactivation.

## Troubleshooting

**Login page does not work after deploying.** Check in this order:

1. **No account exists.** A fresh database has no users, and nothing is seeded. Register first.
   Confirm with `curl -i -X POST http://<server>:8080/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"a@b.c\",\"password\":\"x\"}"` —
   `401` means the API works and the account does not exist.
2. **CORS.** If the reply above is fine but the browser console shows a CORS error, the browser's
   origin is missing from `CORS_ORIGINS`. It must be exactly `scheme://host:port`.
3. **Bounced back to `/login` after signing in.** The `SameSite=Lax` session cookie was not stored:
   the page and API are on different origins. Reach the app through nginx (port 8080), not the
   backend port directly.
4. **`429 Too many attempts`.** Rate limit: 10 per IP per 15 minutes. Behind a proxy this needs
   `TRUST_FORWARDED_FOR=true` and `--proxy-headers` (both set for Docker) so one person's failures
   do not block the whole hospital.
5. **`404` or the HTML page returned for `/api/...`.** You are not going through the nginx frontend
   container. Run `docker compose up -d --build` from the repository root.

**Uploads return 503.** Tesseract (or its `hin`/`guj` data) is missing. See
[Install Tesseract OCR](#install-tesseract-ocr).

**PDF download fails.** `backend/app/data/fonts/*.ttf` must exist; the PDF route raises without them.

**Audio is silent in a browser.** Some desktop browsers have no regional voice for
`speechSynthesis` fallback; the MP3 from the server is the primary path. Check that
`/api/audio/...` returns 200 for the guide.

**OCR text is garbled on Gujarati pages.** Install `guj.traineddata` and confirm
`OCR_LANGUAGES=eng+hin+guj`. Handwritten or poor scans also produce unusable text — re-scan or let
the nurse correct it during verification.

## Known limitations

- English clinical prose is converted into fixed schedule templates; free-text paragraphs are
  translated verbatim (extractively shortened when long).
- `deep-translator` throttles at roughly 5 requests/second; the backend retries and, if still
  unavailable, publishes English with an explicit warning rather than guessing.
- `edge-tts` is blocked by Microsoft for some datacenter IPs; `gTTS` is the next fallback.
- SQLite suits a single-instance deployment. Running several backend replicas is not supported as
  written; see `backend/docs/postgres-migration.md` for the plan (nothing implemented yet).
- Existing guides keep their original audio. Changing voice or pace only affects guides published
  afterwards.
