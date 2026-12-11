import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { pdfUrl, revokeGuide, user as userApi } from '../api/client.js';

const LANG_LABELS = { hi: 'हिन्दी', gu: 'ગુજરાતી', en: 'English' };

function remainingText(seconds) {
  if (seconds <= 0) return 'Expired';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}h ${String(m).padStart(2, '0')}m`;
  return `${m}m ${String(Math.floor(seconds % 60)).padStart(2, '0')}s`;
}

export default function MyGuidesPage() {
  const [guides, setGuides] = useState(null);
  const [error, setError] = useState('');
  const [now, setNow] = useState(Date.now());
  const [fetchedAt, setFetchedAt] = useState(0);
  const [copiedId, setCopiedId] = useState('');
  const [qrFor, setQrFor] = useState(null);
  const [busyId, setBusyId] = useState('');

  const load = useCallback(async () => {
    try {
      const data = await userApi.guides();
      setGuides(data.guides);
      setFetchedAt(Date.now());
      setError('');
    } catch (err) {
      setGuides([]);
      setError(err.message || 'Could not load your guides.');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const liveRemaining = useMemo(() => {
    const drift = fetchedAt ? (now - fetchedAt) / 1000 : 0;
    return (guide) => Math.max(0, Math.floor(guide.remaining_seconds - drift));
  }, [now, fetchedAt]);

  const copy = async (guide) => {
    const link = guide.share_url.startsWith('http://localhost')
      ? guide.share_path || guide.share_url
      : guide.share_url;
    try {
      await navigator.clipboard.writeText(link);
      setCopiedId(guide.guide_id);
      setTimeout(() => setCopiedId(''), 2000);
    } catch {
      setError('Could not copy the link. Copy it manually from the QR window.');
    }
  };

  const revoke = async (guide) => {
    if (!window.confirm('Expire this patient link now? The files are deleted immediately.')) return;
    setBusyId(guide.guide_id);
    try {
      await revokeGuide(guide.guide_id);
      setGuides((prev) => prev.filter((g) => g.guide_id !== guide.guide_id));
      setQrFor(null);
    } catch (err) {
      setError(err.message || 'Could not revoke this guide.');
    } finally {
      setBusyId('');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-ink">My Guides</h1>
          <p className="mt-1 text-sm text-slate-600">
            Only guides you published appear here. Every link expires after 24 hours.
          </p>
        </div>
        <Link to="/" className="btn-primary text-sm">
          New Guide
        </Link>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-700">
          {error}
        </p>
      )}

      {guides === null && <p className="animate-pulse text-sm font-bold text-clinical">Loading your guides…</p>}

      {guides && guides.length === 0 && (
        <div className="card text-center">
          <p className="font-bold text-ink">No active guides</p>
          <p className="mt-1 text-sm text-slate-600">Publish a discharge summary to create your first patient link.</p>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {guides?.map((guide) => {
          const remaining = liveRemaining(guide);
          const expired = remaining <= 0;
          return (
            <article key={guide.guide_id} className="card space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="font-extrabold text-ink">{guide.title_label}</h2>
                  <p className="text-xs font-semibold text-slate-500">Guide {guide.guide_id}</p>
                </div>
                <span
                  className={`shrink-0 rounded-full px-3 py-1 text-xs font-bold ${
                    expired ? 'bg-slate-200 text-slate-600' : 'bg-clinical-soft text-clinical-dark'
                  }`}
                >
                  {expired ? 'Expired' : `${remainingText(remaining)} left`}
                </span>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {guide.languages.map((code) => (
                  <span key={code} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-bold text-ink-soft">
                    {LANG_LABELS[code] || code}
                  </span>
                ))}
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                <Link to={`/guide/${guide.guide_id}`} className="btn-primary px-3 py-1.5 text-xs">
                  Open
                </Link>
                <button type="button" className="btn-secondary px-3 py-1.5 text-xs" onClick={() => setQrFor(guide)}>
                  View QR / Copy Link
                </button>
                <a
                  className="btn-secondary px-3 py-1.5 text-xs"
                  href={pdfUrl(guide.guide_id, guide.languages[0])}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download A4 PDF
                </a>
                <button
                  type="button"
                  className="rounded-lg border-2 border-red-200 px-3 py-1.5 text-xs font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                  onClick={() => revoke(guide)}
                  disabled={busyId === guide.guide_id}
                >
                  {busyId === guide.guide_id ? 'Deleting…' : 'Revoke & Delete Now'}
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {qrFor && (
        <div
          className="fixed inset-0 z-40 grid place-items-center bg-slate-900/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Patient link and QR code"
          onClick={() => setQrFor(null)}
        >
          <div className="w-full max-w-sm space-y-3 rounded-2xl bg-white p-5" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-lg font-extrabold text-ink">{qrFor.title_label}</h2>
            <img src={qrFor.qr_code} alt="QR code for this patient guide" className="mx-auto h-52 w-52" />
            <code className="block break-all rounded-lg bg-slate-50 px-3 py-2 text-xs font-semibold text-clinical-dark">
              {qrFor.share_url}
            </code>
            <div className="flex gap-2">
              <button type="button" className="btn-primary flex-1 text-sm" onClick={() => copy(qrFor)}>
                {copiedId === qrFor.guide_id ? 'Copied' : 'Copy Link'}
              </button>
              <button type="button" className="btn-secondary text-sm" onClick={() => setQrFor(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
