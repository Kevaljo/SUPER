import { useCallback, useEffect, useState } from 'react';
import { user as userApi } from '../api/client.js';

const EMPTY = { term_key: '', generic_name: '', plain_description: '' };

export default function MyDictionaryPage() {
  const [terms, setTerms] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await userApi.terms();
      setTerms(data.terms);
    } catch (err) {
      setTerms([]);
      setError(err.message || 'Could not load your dictionary.');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const update = (key) => (event) => setForm((prev) => ({ ...prev, [key]: event.target.value }));

  const add = async (event) => {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const data = await userApi.addTerm({
        term_key: form.term_key.trim(),
        generic_name: form.generic_name.trim(),
        plain_description: form.plain_description.trim(),
      });
      setTerms((prev) => [...(prev || []), data.term].sort((a, b) => a.term_key.localeCompare(b.term_key)));
      setForm(EMPTY);
    } catch (err) {
      setError(err.message || 'Could not save this term.');
    } finally {
      setBusy(false);
    }
  };

  const remove = async (id) => {
    setError('');
    try {
      await userApi.deleteTerm(id);
      setTerms((prev) => prev.filter((t) => t.id !== id));
    } catch (err) {
      setError(err.message || 'Could not delete this term.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-ink">My Dictionary</h1>
        <p className="mt-1 text-sm text-slate-600">
          Private shorthand for your hospital — local brand names and clinic abbreviations. These apply only to
          documents you process and never change the shared medical dictionary.
        </p>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-700">
          {error}
        </p>
      )}

      <form onSubmit={add} className="card space-y-3">
        <h2 className="text-lg font-extrabold text-ink">Add a term</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="term_key">
              Term as written
            </label>
            <input
              id="term_key"
              className="input"
              required
              minLength={2}
              maxLength={80}
              placeholder="e.g. Glycomet"
              value={form.term_key}
              onChange={update('term_key')}
            />
          </div>
          <div>
            <label className="label" htmlFor="generic_name">
              Generic name
            </label>
            <input
              id="generic_name"
              className="input"
              required
              minLength={2}
              maxLength={120}
              placeholder="e.g. Metformin"
              value={form.generic_name}
              onChange={update('generic_name')}
            />
          </div>
        </div>
        <div>
          <label className="label" htmlFor="plain_description">
            Plain-language purpose (optional)
          </label>
          <input
            id="plain_description"
            className="input"
            maxLength={300}
            placeholder="e.g. Controls blood sugar"
            value={form.plain_description}
            onChange={update('plain_description')}
          />
        </div>
        <button type="submit" className="btn-primary text-sm" disabled={busy}>
          {busy ? 'Saving…' : 'Add term'}
        </button>
      </form>

      {terms === null && <p className="animate-pulse text-sm font-bold text-clinical">Loading dictionary…</p>}

      {terms && terms.length === 0 && (
        <p className="card text-sm text-slate-600">No custom terms yet. The shared dictionary still applies.</p>
      )}

      {terms && terms.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-2">Term</th>
                <th className="px-4 py-2">Generic</th>
                <th className="px-4 py-2">Purpose</th>
                <th className="px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {terms.map((term) => (
                <tr key={term.id} className="border-t border-slate-100">
                  <td className="px-4 py-2 font-bold text-ink">{term.term_key}</td>
                  <td className="px-4 py-2 text-ink-soft">{term.generic_name}</td>
                  <td className="px-4 py-2 text-slate-600">{term.plain_description || '—'}</td>
                  <td className="px-4 py-2 text-right">
                    <button
                      type="button"
                      onClick={() => remove(term.id)}
                      className="text-xs font-bold text-red-700 underline"
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
