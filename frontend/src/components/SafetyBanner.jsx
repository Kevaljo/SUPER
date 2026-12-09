const SAFETY =
  'SAMAJH assists and educates only. It strictly DOES NOT diagnose or prescribe. Contact your doctor if symptoms worsen.';

export default function SafetyBanner({ text = SAFETY, sticky = false }) {
  return (
    <div
      role="note"
      className={`rounded-xl bg-ink p-4 text-[13px] leading-relaxed text-slate-200 ${sticky ? 'sticky bottom-0' : ''}`}
    >
      <strong className="mb-1 block text-[11px] font-extrabold uppercase tracking-widest text-red-300">
        Medical Safety Notice
      </strong>
      {text}
    </div>
  );
}
