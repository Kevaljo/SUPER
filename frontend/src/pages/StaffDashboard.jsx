import { useMemo, useState } from 'react';
import { extractSummary } from '../api/client.js';
import PublishPanel from '../components/PublishPanel.jsx';
import VerificationBoard from '../components/VerificationBoard.jsx';

const ACCEPT = '.pdf,.png,.jpg,.jpeg';
const ALLOWED = ['application/pdf', 'image/png', 'image/jpeg'];

export default function StaffDashboard() {
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [draft, setDraft] = useState(null);
  const [languages, setLanguages] = useState(['hi']);
  const [piiAnonymized, setPiiAnonymized] = useState(false);
  const [consent, setConsent] = useState(false);
  const [published, setPublished] = useState(null);
  const [dragging, setDragging] = useState(false);

  const reviewCount = useMemo(
    () => (draft ? draft.medications.filter((m) => m.needs_review).length : 0),
    [draft]
  );

  const onFiles = async (picked) => {
    const chosen = picked?.[0];
    if (!chosen) return;
    if (!ALLOWED.includes(chosen.type) && !/\.(pdf|png|jpe?g)$/i.test(chosen.name)) {
      setError('Only PDF, PNG or JPG discharge summaries can be processed.');
      return;
    }
    setError('');
    setPublished(null);
    setResult(null);
    setDraft(null);
    setFile(chosen);
    setBusy('extract');
    try {
      const data = await extractSummary(chosen);
      setResult(data);
      setDraft({
        ...data.draft,
        medications: data.draft.medications.map((m) => ({ ...m })),
      });
    } catch (err) {
      setError(err.message || 'Extraction failed.');
    } finally {
      setBusy('');
    }
  };

  const toggleLanguage = (code) => {
    setLanguages((prev) => {
      if (prev.includes(code)) return prev.length === 1 ? prev : prev.filter((l) => l !== code);
      return [...prev, code].sort();
    });
  };

  const canPublish =
    draft &&
    draft.medications.length > 0 &&
    draft.medications.every((m) => m.name.trim() && m.dosage.trim()) &&
    piiAnonymized &&
    consent;

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-clinical text-lg font-extrabold text-white">
              S
            </span>
            <div>
              <p className="font-extrabold leading-tight text-ink">
                SAMAJH <span className="font-deva text-clinical">(समझ)</span>
              </p>
              <p className="text-xs font-semibold text-slate-500">Hospital Discharge Desk</p>
            </div>
          </div>
          <span className="hidden rounded-full bg-clinical-soft px-3 py-1 text-xs font-bold text-clinical-dark sm:inline">
            DPDPA 2023 aligned · 24h ephemeral links
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
        <section className="grid gap-6 lg:grid-cols-[1fr_1.15fr]">
          <div className="card">
            <h1 className="text-xl font-extrabold">1. Upload discharge summary</h1>
            <p className="mt-1 text-sm text-slate-600">
              Printed / computer-generated summaries only (MVP). The file is processed on the server by OpenCV +
              Tesseract OCR, then anonymized.
            </p>

            <label
              htmlFor="file-input"
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                onFiles(e.dataTransfer.files);
              }}
              className={`mt-4 flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-4 py-10 text-center transition ${
                dragging ? 'border-clinical bg-clinical-soft' : 'border-slate-300 bg-paper hover:border-clinical'
              }`}
            >
              <svg viewBox="0 0 24 24" width="36" height="36" className="text-clinical" aria-hidden="true">
                <path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                <path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
              </svg>
              <span className="font-bold">{busy === 'extract' ? 'Processing on server…' : 'Drop PDF / JPG / PNG here'}</span>
              <span className="text-sm text-slate-500">or click to browse · max 15 MB</span>
              <input
                id="file-input"
                type="file"
                accept={ACCEPT}
                className="sr-only"
                disabled={busy === 'extract'}
                onChange={(e) => onFiles(e.target.files)}
              />
            </label>

            {file && (
              <p className="mt-3 text-sm font-semibold text-slate-600">
                {file.name} · {Math.max(1, Math.round(file.size / 1024))} KB
              </p>
            )}
            {busy === 'extract' && (
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-200">
                <div className="h-full w-1/2 animate-pulse rounded-full bg-clinical" />
              </div>
            )}
            {error && (
              <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-700">
                {error}
              </p>
            )}

            {result && (
              <div className="mt-5">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  OCR text ({result.pages} page{result.pages === 1 ? '' : 's'})
                </p>
                <pre className="mt-1 max-h-60 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-[12.5px] leading-relaxed text-ink-soft">
                  {result.anonymized_text}
                </pre>
                <div className="mt-2 flex flex-wrap gap-2 text-xs font-semibold">
                  {Object.entries(result.draft.redactions).map(([k, v]) => (
                    <span key={k} className="rounded-full bg-clinical-soft px-2 py-0.5 text-clinical-dark">
                      {v} {k} redacted
                    </span>
                  ))}
                </div>
                {result.warnings.map((w) => (
                  <p key={w} className="mt-2 text-xs font-semibold text-saffron-dark">
                    ⚠ {w}
                  </p>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-xl font-extrabold">2. Nurse verification</h2>
                <p className="mt-1 text-sm text-slate-600">
                  Dosages are parsed by rule-based dictionaries — edit anything amber before publishing.
                </p>
              </div>
              {draft && (
                <span
                  className={`shrink-0 rounded-full px-3 py-1 text-xs font-bold ${
                    reviewCount ? 'bg-saffron-soft text-saffron-dark' : 'bg-clinical-soft text-clinical-dark'
                  }`}
                >
                  {reviewCount ? `${reviewCount} to review` : 'All verified'}
                </span>
              )}
            </div>

            {!draft && <p className="mt-6 text-sm text-slate-500">Upload a summary to see the parsed draft.</p>}
            {draft && <VerificationBoard draft={draft} onChange={setDraft} />}
          </div>
        </section>

        {draft && (
          <section className="grid gap-6 lg:grid-cols-2">
            <div className="card">
              <h2 className="text-xl font-extrabold">3. Language & consent</h2>
              <fieldset className="mt-4">
                <legend className="label">Patient languages</legend>
                <div className="flex flex-wrap gap-2">
                  {[
                    ['hi', 'हिन्दी · Hindi'],
                    ['gu', 'ગુજરાતી · Gujarati'],
                  ].map(([code, label]) => (
                    <label
                      key={code}
                      className={`cursor-pointer rounded-full border-2 px-4 py-2 text-sm font-bold ${
                        languages.includes(code)
                          ? 'border-clinical bg-clinical text-white'
                          : 'border-slate-300 bg-white text-ink-soft'
                      }`}
                    >
                      <input
                        type="checkbox"
                        className="sr-only"
                        checked={languages.includes(code)}
                        onChange={() => toggleLanguage(code)}
                      />
                      {label}
                    </label>
                  ))}
                </div>
              </fieldset>

              <fieldset className="mt-5 rounded-xl bg-slate-50 p-4">
                <legend className="px-1 text-xs font-extrabold uppercase tracking-wider text-clinical-dark">
                  DPDPA 2023 — mandatory
                </legend>
                <label className="flex cursor-pointer items-start gap-3 py-1.5 text-sm font-semibold text-ink-soft">
                  <input type="checkbox" className="mt-0.5 h-5 w-5 accent-clinical" checked={piiAnonymized} onChange={(e) => setPiiAnonymized(e.target.checked)} />
                  Patient PII anonymized on this server (zero long-term clinical retention)
                </label>
                <label className="flex cursor-pointer items-start gap-3 py-1.5 text-sm font-semibold text-ink-soft">
                  <input type="checkbox" className="mt-0.5 h-5 w-5 accent-clinical" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
                  Explicit patient consent obtained for a translated guide
                </label>
              </fieldset>
            </div>

            <div className="card">
              <h2 className="text-xl font-extrabold">4. Publish</h2>
              <p className="mt-1 text-sm text-slate-600">
                Generates real Hindi/Gujarati text and server-rendered MP3 audio, then a 24-hour expiring link.
              </p>
              <PublishPanel
                draft={draft}
                languages={languages}
                consent={consent}
                piiAnonymized={piiAnonymized}
                canPublish={canPublish}
                published={published}
                onPublished={setPublished}
                onBusy={(v) => setBusy(v ? 'publish' : '')}
                onError={setError}
                busy={busy === 'publish'}
              />
              {!canPublish && (
                <p className="mt-3 text-xs font-semibold text-saffron-dark">
                  To publish: every medicine needs a name and dosage, and both consent boxes must be ticked.
                </p>
              )}
            </div>
          </section>
        )}
      </main>

      <footer className="border-t border-slate-200 py-6 text-center text-xs font-semibold text-slate-500">
        SAMAJH is a patient-education tool. It does not diagnose or prescribe.
      </footer>
    </div>
  );
}
