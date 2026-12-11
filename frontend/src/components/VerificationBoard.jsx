import { useState } from 'react';
import { suggestMedicines } from '../api/client.js';

const CODE_OPTIONS = ['', 'OD', 'BD', 'TDS', 'QID', 'HS', 'SOS'];
const SLOT_LABELS = {
  morning: 'Morning',
  afternoon: 'Afternoon',
  evening: 'Evening',
  night: 'Night',
  as_needed: 'As needed',
  weekly: 'Weekly',
  alternate_days: 'Alt days',
};

export default function VerificationBoard({ draft, onChange }) {
  const [suggestions, setSuggestions] = useState([]);

  const loadSuggestions = async (value) => {
    if (!value || value.trim().length < 2) {
      setSuggestions([]);
      return;
    }
    try {
      const data = await suggestMedicines(value.trim());
      setSuggestions(data.suggestions || []);
    } catch {
      setSuggestions([]);
    }
  };
  const updateMed = (index, patch) => {
    const medications = draft.medications.map((med, i) => (i === index ? { ...med, ...patch } : med));
    onChange({ ...draft, medications });
  };

  const removeMed = (index) =>
    onChange({ ...draft, medications: draft.medications.filter((_, i) => i !== index) });

  const addMed = () =>
    onChange({
      ...draft,
      medications: [
        ...draft.medications,
        {
          name: '',
          dosage: '',
          frequency_code: '',
          schedule: [],
          before_food: null,
          after_food: null,
          duration: '',
          recognized: false,
          needs_review: true,
          review_reasons: ['Added manually — confirm with the discharge slip.'],
          raw_line: '',
        },
      ],
    });

  const updateSection = (key, value) =>
    onChange({ ...draft, [key]: { ...draft[key], items: value.split('\n') } });

  if (!draft.medications.length && !draft.lifestyle_and_precautions.items.length) {
    return <p className="mt-6 text-sm font-semibold text-saffron-dark">No medication lines were recognised. Add them manually below.</p>;
  }

  return (
    <div className="mt-4 space-y-3">
      {draft.medications.map((med, index) => {
        const flagged = med.needs_review;
        return (
          <div
            key={index}
            className={`rounded-xl border-2 p-3 ${flagged ? 'border-saffron bg-saffron-soft/40' : 'border-clinical/30 bg-clinical-soft/30'}`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className={`rounded-full px-2 py-0.5 text-[11px] font-extrabold uppercase ${flagged ? 'bg-saffron text-white' : 'bg-clinical text-white'}`}>
                {flagged ? 'Review' : 'Verified'}
              </span>
              <button type="button" onClick={() => removeMed(index)} className="text-xs font-bold text-red-700 underline">
                Remove
              </button>
            </div>

            {med.raw_line && (
              <p className="mt-1 truncate font-mono text-[11px] text-slate-500" title={med.raw_line}>
                OCR: {med.raw_line}
              </p>
            )}

            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              <div className="col-span-2">
                <label className="label" htmlFor={`name-${index}`}>Medicine</label>
                <input
                  id={`name-${index}`}
                  className="input"
                  value={med.name}
                  placeholder="Start typing, e.g. dolo"
                  onChange={(e) => {
                    updateMed(index, { name: e.target.value });
                    loadSuggestions(e.target.value);
                  }}
                />
                {suggestions.length > 0 && (
                  <ul className="mt-1 max-h-44 overflow-auto rounded-lg border border-clinical/40 bg-white p-1 shadow-sm dark:bg-slate-800">
                    {suggestions.map((item) => (
                      <li key={item.key}>
                        <button
                          type="button"
                          className="w-full rounded px-2 py-1.5 text-left hover:bg-clinical-soft dark:hover:bg-slate-700"
                          onClick={() => {
                            updateMed(index, { name: item.display, purpose: item.purpose });
                            setSuggestions([]);
                          }}
                        >
                          <span className="block text-sm font-bold text-ink dark:text-slate-100">{item.display}</span>
                          <span className="block text-[11px] font-semibold text-slate-500">{item.purpose}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <label className="label" htmlFor={`dose-${index}`}>Dosage</label>
                <input id={`dose-${index}`} className={`input ${!med.dosage ? 'border-red-400' : ''}`} value={med.dosage} onChange={(e) => updateMed(index, { dosage: e.target.value })} />
              </div>
              <div>
                <label className="label" htmlFor={`freq-${index}`}>Frequency</label>
                <select
                  id={`freq-${index}`}
                  className="input"
                  value={med.frequency_code}
                  onChange={(e) => updateMed(index, { frequency_code: e.target.value })}
                >
                  {CODE_OPTIONS.map((code) => (
                    <option key={code || 'none'} value={code}>{code || '— select —'}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-3 text-xs font-semibold text-ink-soft">
              <label className="flex items-center gap-1.5">
                <input type="checkbox" className="h-4 w-4 accent-clinical" checked={Boolean(med.before_food)} onChange={(e) => updateMed(index, { before_food: e.target.checked ? true : null, after_food: e.target.checked ? null : med.after_food })} />
                Before food
              </label>
              <label className="flex items-center gap-1.5">
                <input type="checkbox" className="h-4 w-4 accent-clinical" checked={Boolean(med.after_food)} onChange={(e) => updateMed(index, { after_food: e.target.checked ? true : null, before_food: e.target.checked ? null : med.before_food })} />
                After food
              </label>
              <span className="flex flex-wrap gap-1">
                {med.schedule.map((slot) => (
                  <span key={slot} className="rounded bg-white px-1.5 py-0.5 text-[11px] text-clinical-dark">
                    {SLOT_LABELS[slot] || slot}
                  </span>
                ))}
              </span>
            </div>

            {flagged && med.review_reasons.length > 0 && (
              <ul className="mt-2 list-disc pl-5 text-xs font-semibold text-saffron-dark">
                {med.review_reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            )}
          </div>
        );
      })}

      <button type="button" onClick={addMed} className="btn-secondary w-full text-sm">
        + Add medicine manually
      </button>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="precautions">Precautions (one per line)</label>
          <textarea id="precautions" className="input min-h-[92px]" value={draft.lifestyle_and_precautions.items.join('\n')} onChange={(e) => updateSection('lifestyle_and_precautions', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="followup">Follow-up (one per line)</label>
          <textarea id="followup" className="input min-h-[92px]" value={draft.follow_up.items.join('\n')} onChange={(e) => updateSection('follow_up', e.target.value)} />
        </div>
      </div>

      {draft.unrecognized_lines.length > 0 && (
        <div className="rounded-lg border border-saffron/50 bg-saffron-soft/50 p-3">
          <p className="text-xs font-extrabold uppercase tracking-wider text-saffron-dark">Unrecognised lines</p>
          <ul className="mt-1 list-disc pl-5 text-xs font-semibold text-ink-soft">
            {draft.unrecognized_lines.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
