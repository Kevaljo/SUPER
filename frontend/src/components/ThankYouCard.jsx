const COPY = {
  hi: {
    font: 'font-deva',
    title: 'धन्यवाद!',
    body: 'आपकी सेवा में हमें खुशी हुई। अपना ध्यान रखें और दवाइयाँ समय पर लें।',
    again: 'फिर से पढ़ें',
    close: 'यह पर्श बंद करें',
  },
  gu: {
    font: 'font-guj',
    title: 'આભાર!',
    body: 'તમારી સેવામાં અમને આનંદ થયો. તમારું ધ્યાન રાખો અને દવાઓ સમયસર લો.',
    again: 'ફરી વાંચો',
    close: 'આ પાનું બંધ કરો',
  },
  en: {
    font: 'font-sans',
    title: 'Thank you',
    body: 'It was our privilege to care for you. Take care, and take your medicines on time.',
    again: 'Read again',
    close: 'Close this page',
  },
};

export default function ThankYouCard({ lang }) {
  const copy = COPY[lang] || COPY.en;

  return (
    <section
      lang={lang}
      aria-labelledby="thanks-title"
      className={`rounded-2xl border-2 border-clinical/40 bg-clinical-soft/60 p-5 text-center ${copy.font}`}
    >
      <svg viewBox="0 0 24 24" width="44" height="44" className="mx-auto text-clinical" aria-hidden="true">
        <circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="M7.5 12.5l3 3 6-6.5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>

      <h2 id="thanks-title" className="mt-2 text-2xl font-extrabold text-clinical-dark">
        {copy.title}
      </h2>
      <p className="mt-2 text-[17px] font-semibold leading-relaxed text-ink">{copy.body}</p>

      <div className="mt-4 flex flex-col gap-2">
        <button
          type="button"
          className="btn-secondary text-sm"
          onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
        >
          {copy.again}
        </button>
        <button type="button" className="btn-secondary text-sm" onClick={() => window.close()}>
          {copy.close}
        </button>
      </div>
    </section>
  );
}
