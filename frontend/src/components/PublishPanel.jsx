import { useState } from 'react';
import { Link } from 'react-router-dom';
import { generateGuide } from '../api/client.js';

export default function PublishPanel({
  draft,
  languages,
  consent,
  piiAnonymized,
  canPublish,
  published,
  onPublished,
  onBusy,
  onError,
  busy,
  titleLabel = '',
}) {
  const [copied, setCopied] = useState(false);

  const publish = async () => {
    onError('');
    onBusy(true);
    try {
      const res = await generateGuide({
        title_label: titleLabel || '',
        medications: draft.medications.map((m) => ({
          name: m.name,
          form: m.form || '',
          dosage: m.dosage,
          frequency_code: m.frequency_code,
          frequency_meaning: m.frequency_meaning || '',
          timings: m.timings || [],
          duration: m.duration || '',
          purpose: m.purpose || '',
          schedule: m.schedule || [],
          before_food: m.before_food,
          after_food: m.after_food,
          recognized: m.recognized,
          needs_review: m.needs_review,
          review_reasons: m.review_reasons || [],
          raw_line: m.raw_line || '',
        })),
        lifestyle_and_precautions: draft.lifestyle_and_precautions,
        follow_up: draft.follow_up,
        unrecognized_lines: draft.unrecognized_lines || [],
        languages,
        pii_anonymized: piiAnonymized,
        consent_obtained: consent,
      });
      onPublished(res);
    } catch (err) {
      onError(err.message || 'Could not publish the guide.');
    } finally {
      onBusy(false);
    }
  };

  const displayLink = published
    ? published.share_url.startsWith('http://localhost')
      ? published.share_path || published.share_url
      : published.share_url
    : '';

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(displayLink);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="mt-4">
      <button type="button" className="btn-primary w-full text-lg" disabled={!canPublish || busy} onClick={publish} aria-busy={busy}>
        {busy ? 'Generating text + audio…' : 'Publish Patient Guide'}
      </button>

      {published && (
        <div className="mt-5 space-y-4">
          <div className="rounded-xl border border-clinical/30 bg-clinical-soft/40 p-4">
            <p className="text-xs font-extrabold uppercase tracking-wider text-clinical-dark">Secure patient link (expires in 24h)</p>
            <div className="mt-2 flex gap-2">
              <code className="flex-1 break-all rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-clinical-dark">
                {displayLink}
              </code>
              <button type="button" onClick={copy} className="btn-secondary px-3 py-1 text-xs">
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
            <p className="mt-1 text-[11px] font-semibold text-slate-500">
              Guide ID {published.guide_id} · expires {new Date(published.expires_at).toLocaleString()}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <img src={published.qr_code} alt="QR code linking to the patient guide" className="h-32 w-32 rounded-lg border border-slate-200 bg-white p-1" />
            <div className="space-y-2">
              <Link to={`/guide/${published.guide_id}`} className="btn-primary text-sm">
                Open Patient View
              </Link>
              <span className="flex items-center gap-2 rounded-lg border border-dashed border-slate-300 px-3 py-2 text-xs font-bold text-slate-500" aria-disabled="true">
                WhatsApp Cloud API — Phase 2
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
