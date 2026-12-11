import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getGuide, pdfUrl } from '../api/client.js';
import AudioButton from '../components/AudioButton.jsx';
import SafetyBanner from '../components/SafetyBanner.jsx';
import ThankYouCard from '../components/ThankYouCard.jsx';
import ThemeToggle from '../components/ThemeToggle.jsx';
import { LANGUAGE_TABS, SLOT_META, foodLabel, langAttr, langFont } from '../lib/format.js';

export default function PatientGuide() {
  const { id } = useParams();
  const [guide, setGuide] = useState(null);
  const [error, setError] = useState(null);
  const [lang, setLang] = useState('hi');

  useEffect(() => {
    let alive = true;
    getGuide(id)
      .then((data) => {
        if (!alive) return;
        setGuide(data);
        const available = Object.keys(data.languages);
        setLang(available.includes('hi') ? 'hi' : available[0]);
      })
      .catch((err) => alive && setError(err.message || 'Could not load this guide.'));
    return () => {
      alive = false;
    };
  }, [id]);

  const available = useMemo(() => (guide ? Object.keys(guide.languages) : []), [guide]);

  if (error) {
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6 text-center">
        <p className="text-5xl" aria-hidden="true">⌛</p>
        <h1 className="text-2xl font-extrabold">This link has expired or is invalid</h1>
        <p className="text-ink-soft">{error}</p>
        <p className="text-sm font-semibold text-slate-500">
          Ask your hospital discharge desk for a new SAMAJH guide. Guides are deleted after 24 hours to protect privacy.
        </p>
        <Link to="/" className="btn-secondary mx-auto">Staff portal</Link>
      </main>
    );
  }

  if (!guide) {
    return (
      <main className="grid min-h-screen place-items-center">
        <p className="animate-pulse text-lg font-bold text-clinical">Loading your guide…</p>
      </main>
    );
  }

  const block = guide.languages[lang];
  const font = langFont(lang);
  const attr = langAttr(lang);
  const speechText = [...block.medicines.map((m) => m.schedule_text), ...block.precautions, ...block.follow_up].join('. ');

  return (
    <div className={`mx-auto min-h-screen max-w-md bg-paper pb-28 ${font}`}>
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 px-4 pb-3 pt-4 backdrop-blur dark:border-slate-700 dark:bg-slate-900/95">
        <div className="flex items-center justify-between">
          <span className="w-11" aria-hidden="true" />
          <p className="text-center text-lg font-extrabold text-clinical">SAMAJH <span className="font-deva">(समझ)</span></p>
          <ThemeToggle />
        </div>
        <p className="text-center text-sm font-semibold text-slate-500" lang={attr}>{block.greeting}</p>

        <div className="mt-3 grid grid-cols-3 gap-1 rounded-xl bg-slate-100 p-1" role="group" aria-label="Choose language">
          {LANGUAGE_TABS.map((tab) => {
            const enabled = available.includes(tab.code);
            return (
              <button
                key={tab.code}
                type="button"
                lang={tab.code === 'hi' ? 'hi' : tab.code === 'gu' ? 'gu' : 'en'}
                disabled={!enabled}
                onClick={() => setLang(tab.code)}
                className={`min-h-[44px] rounded-lg text-sm font-bold disabled:opacity-40 ${
                  lang === tab.code ? 'bg-clinical text-white' : 'text-ink-soft'
                }`}
                aria-pressed={lang === tab.code}
                title={enabled ? undefined : 'Not available for this guide'}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </header>

      <main className="space-y-4 px-4 pt-4">
        <AudioButton
          src={block.audio_url}
          fallbackText={speechText}
          lang={lang}
          label={block.listen_all_label}
        />

        <section className="space-y-3" aria-label="Medicines">
          {block.medicines.map((med, index) => {
            const food = foodLabel(med, lang);
            return (
              <article key={`${med.name}-${index}`} lang={attr} className="rounded-2xl border border-slate-200 border-l-4 border-l-clinical bg-white p-4 shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <h2 className="text-lg font-extrabold text-ink">
                    💊 {med.name} {med.dosage && <span className="text-clinical-dark">{med.dosage}</span>}
                  </h2>
                  <AudioButton compact src={block.audio_url} fallbackText={med.schedule_text} lang={lang} label={`Listen: ${med.name}`} />
                </div>
                <p className="mt-1 text-[17px] font-semibold leading-relaxed text-ink">{med.schedule_text}</p>
                {med.purpose && <p className="mt-1 text-sm text-slate-600">{med.purpose}</p>}
                <div className="mt-2 flex flex-wrap gap-2" lang="en">
                  {med.schedule.map((slot) => {
                    const meta = SLOT_META[slot] || { icon: '•', en: slot };
                    return (
                      <span key={slot} className="inline-flex items-center gap-1 rounded-full border border-saffron/40 bg-saffron-soft px-3 py-1 text-sm font-bold text-saffron-dark">
                        <span aria-hidden="true">{meta.icon}</span> {meta.en}
                      </span>
                    );
                  })}
                  {food && (
                    <span className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-sm font-bold ${med.before_food ? 'border-indigo-200 bg-indigo-50 text-indigo-800' : 'border-emerald-200 bg-emerald-50 text-emerald-800'}`}>
                      <span aria-hidden="true">{food.icon}</span> {food.text}
                    </span>
                  )}
                </div>
              </article>
            );
          })}
        </section>

        {(block.precautions.length > 0 || block.follow_up.length > 0) && (
          <section lang={attr} className="rounded-2xl border border-saffron/30 bg-saffron-soft/60 p-4">
            {block.precautions.length > 0 && (
              <>
                <h2 className="flex items-center gap-2 text-base font-extrabold text-saffron-dark">📋 {block.precautions_title}</h2>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-[16px] font-semibold leading-relaxed text-ink">
                  {block.precautions.map((item) => (
                    <li key={item}>{item.replace(/^•\s*/, '')}</li>
                  ))}
                </ul>
              </>
            )}
            {block.follow_up.length > 0 && (
              <>
                <h2 className="mt-4 flex items-center gap-2 text-base font-extrabold text-saffron-dark">📅 {block.follow_up_title}</h2>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-[16px] font-semibold leading-relaxed text-ink">
                  {block.follow_up.map((item) => (
                    <li key={item}>{item.replace(/^•\s*/, '')}</li>
                  ))}
                </ul>
              </>
            )}
          </section>
        )}

        <a href={pdfUrl(guide.guide_id)} className="btn-secondary w-full text-sm" target="_blank" rel="noreferrer">
          Download printable PDF
        </a>

        {guide.warnings?.length > 0 && (
          <ul className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-semibold text-amber-900">
            {guide.warnings.map((w) => (
              <li key={w}>⚠ {w}</li>
            ))}
          </ul>
        )}

        <ThankYouCard lang={lang} />

        <SafetyBanner text={guide.safety_notice} />
      </main>
    </div>
  );
}
