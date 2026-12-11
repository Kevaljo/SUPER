# SAMAJH (समझ) — Hospital Discharge Instruction Simplification
Test automatic Jenkins deployment
A working full-stack MVP: staff upload a printed discharge summary, the server runs real
OCR, strips PII, segments the summary, applies a rule-based simplifier, translates and
synthesises regional audio, and publishes a 24-hour patient link with a real QR code.

```
SUPER/
├── backend/                 FastAPI (Python 3.10+)
│   ├── main.py              REST API: /api/extract, /api/generate-guide, /api/guides/{id}, /api/audio/{id}/{file}, /api/guides/{id}/pdf
│   ├── requirements.txt
│   ├── .env.example
│   └── app/
│       ├── config.py        Settings (.env)
│       ├── schemas.py       Pydantic models shared by both routes
│       ├── data/medical_dictionary.json   36 medicines + OD/BD/TDS/QID/HS/AC/PC/SOS...
│       └── services/
│           ├── ocr_service.py        PyMuPDF page render → OpenCV preprocess → Tesseract (+ digital-text fast path)
│           ├── parser_service.py     DPDPA PII redaction + segmentation into medications / precautions / follow-up
│           ├── simplifier_service.py Rule-based abbreviation & dosage parsing, review flags (no generative model)
│           ├── language_service.py   BHASHINI ULCA client → deep-translator fallback; TTS: BHASHINI → edge-tts → gTTS → espeak
│           ├── templates.py          Hindi / Gujarati / English schedule sentence templates
│           ├── summary_service.py    Extractive sentence reduction for long prose
│           ├── guide_service.py      Guide assembly + audio generation per language
│           ├── pdf_service.py        Printable A4 guide PDF in the patient's script (bundled Noto fonts)
│           └── storage_service.py    SQLite index + JSON on disk, 24h TTL purge
└── frontend/                React 18 + Vite + Tailwind
    └── src/
        ├── pages/StaffDashboard.jsx   "/"      upload → verify → language + consent → publish
        ├── pages/PatientGuide.jsx     "/guide/:id"   language toggle, real MP3 playback, schedule cards
        ├── components/                AudioButton, VerificationBoard, PublishPanel, SafetyBanner
        └── api/client.js              typed API wrapper
```

`index.html`, `styles.css`, `app.js` at the repo root are the earlier static pitch page; the
real application is in `backend/` and `frontend/`.

## Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| Python | 3.10+ | tested on 3.12 |
| Node.js | 18+ | tested on 24 |
| Tesseract OCR | 5.x | required for scanned PDFs and images |

> The demo PDF above carries a digital text layer, so un-scanned "printed" PDFs are read
> directly from the PDF text layer (higher fidelity than OCR). Images and scanned PDFs go
> through the OpenCV + Tesseract path. Without Tesseract installed those uploads return
> HTTP 503 with a clear message.

## 1. Install Tesseract OCR
Test automatic Jenkins deployment
- **Windows**: install the UB-Mannheim build
  (https://github.com/UB-Mannheim/tesseract/wiki), then either add
  `C:\Program Files\Tesseract-OCR` to `PATH` or set `TESSERACT_CMD` in `backend/.env`.
- **macOS**: `brew install tesseract`
- **Ubuntu/Debian**: `sudo apt install tesseract-ocr`
- **Docker**: use the `tesseract-ocr` image or add `RUN apt-get install -y tesseract-ocr` to your Dockerfile.

Verify: `tesseract --version`

The default install ships `eng` only. Hindi/Gujarati pages come through garbled without the
extra language data, so add it too (`backend/.env` sets `OCR_LANGUAGES=eng+hin+guj`):

- **Windows**: download [`hin.traineddata`](https://github.com/tesseract-ocr/tessdata_best/raw/main/hin.traineddata)
  and [`guj.traineddata`](https://github.com/tesseract-ocr/tessdata_best/raw/main/guj.traineddata)
  into the `tessdata` folder inside your Tesseract install.
- **macOS**: `brew install tesseract-lang`
- **Ubuntu/Debian**: `sudo apt install tesseract-ocr-hin tesseract-ocr-guj`

## 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
Copy-Item .env.example .env            # macOS/Linux: cp .env.example .env
uvicorn main:app --reload --port 8000
```

`requirements.txt` also pins the `en_core_web_sm` spaCy model as a direct wheel URL, so a plain
`pip install -r requirements.txt` installs it — no separate `spacy download` step needed.
Set `TESSERACT_CMD` in `.env` to the full path of `tesseract.exe` on Windows.

API docs: http://localhost:8000/docs — health check: http://localhost:8000/api/health

## 3. Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://localhost:5173 . Vite proxies `/api` to port 8000, so no CORS setup is needed
in development. Then: drop a discharge summary → check the amber review flags → tick both
consent boxes → **Publish Patient Guide** → scan the QR or click **Open Patient View**.

## Run with Docker

From the repository root, build and start both production images:

```sh
docker compose up --build
```

Open the app at http://localhost:8080 and the API docs at http://localhost:8000/docs.
The frontend image serves the built React app and proxies `/api` requests to the backend
container. The backend image includes Tesseract with English, Hindi, and Gujarati language
data. Generated guides and audio are stored in the `backend-runtime` Docker volume.

Set `CORS_ORIGINS` and `PUBLIC_BASE_URL` in the environment or a root `.env` file when
deploying behind a different host. BHASHINI credentials can likewise be supplied to the
backend container as environment variables.

## 4. Try the whole pipeline without a Tesseract install

1. Open http://localhost:8000/docs and call `POST /api/extract` with any sample PDF, or
2. Upload a text-layer PDF in the UI (most hospital-printed PDFs have one).
3. Images (`.png/.jpg/.jpeg`) always need Tesseract.

## Enabling BHASHINI

Fill `BHASHINI_USER_ID`, `BHASHINI_API_KEY`, `BHASHINI_PIPELINE_ID` (and optionally
`BHASHINI_TTS_PIPELINE_ID`) in `backend/.env`. Translation and TTS then go through the
national ULCA inference endpoint. The output key names (`translatedText`, `audioContent`)
are configurable because they depend on the pipeline configured in your ULCA account.
If BHASHINI fails or its response fails the Devanagari/Gujarati script check, the backend
falls back to `deep-translator` + `edge-tts`/`gTTS` automatically — no keys required.

## Admin panel

Accounts with the admin role can open `/admin` to manage every user, hospital assignment and role.

1. Set the admin email in `backend/.env`:

   ```
   ADMIN_EMAILS=you@hospital.org
   ```

2. Restart the backend (or register with that email). Matching accounts are promoted on every start.
3. Sign in and open **Admin** in the navbar.

Admins can promote a user to `doctor` or `admin`, reassign the hospital and department that appear on PDF headers, and deactivate an account — which revokes its sessions immediately. Two guardrails are enforced server-side: you cannot change your own role or deactivate yourself, and the last active admin cannot be removed. Every change is written to the audit trail as `ADMIN_UPDATE_USER`.

Endpoints: `GET /api/admin/stats`, `GET /api/admin/users`, `PATCH /api/admin/users/{id}` — all admin-only, mutations also require `X-CSRF-Token`.

## Medicine suggestions

`GET /api/medicines/suggest?q=dolo` (signed-in staff) returns well-known generic and Indian brand names with a plain-language purpose, used as autocomplete on the nurse verification screen. The catalog is the `medicines` block of `backend/app/data/medical_dictionary.json`; a brand that is not listed is simply not suggested, and nothing is ever guessed.

## Privacy and safety

- PII (names, phone, address, UHID/IPD, Aadhaar, e-mail) is regex-redacted in `parser_service.py` *before* segmentation or translation.
- Guides live in `backend/runtime/` (SQLite index + JSON + MP3) and are deleted after `GUIDE_TTL_HOURS` (default 24h) on every request.
- Dosages are parsed by a rule engine against `medical_dictionary.json`; a medicine or line that cannot be parsed is flagged in amber for nurse review and cannot be published without a dosage.
- No generative model writes clinical text. The templates in `templates.py` carry the fixed schedule wording; translation only converts language.
- SAMAJH never diagnoses or prescribes.

## Known limitations

- English clinical prose is simplified into fixed schedule templates; free-text clinical paragraphs are translated verbatim (extractively reduced when long).
- The free translation endpoint (deep-translator) throttles at ~5 requests/second; the backend retries and, if still unavailable, publishes the English text with an explicit warning rather than guessing.
- edge-tts is blocked by Microsoft for some datacenter/tester IP ranges; gTTS is bundled as the next fallback.

## Deploying for shared use

The patient link is built from `PUBLIC_BASE_URL` (backend `.env`) and the frontend calls the API
at `VITE_API_BASE` (`frontend/.env`). Both default to localhost, so a shared deployment must set
them to real hosts:

```ini
# backend/.env
PUBLIC_BASE_URL=https://your-app.example.com
CORS_ORIGINS=https://your-app.example.com
```

```ini
# frontend/.env
VITE_API_BASE=https://api.your-app.example.com
```

The backend serves generated guides from local SQLite + disk (`backend/app/runtime/`), so it needs
a persistent volume. A hosted instance also needs Tesseract with `eng`, `hin` and `guj` data
installed in the image, plus `backend/app/data/fonts/*.ttf` — the PDF route fails without those fonts.
