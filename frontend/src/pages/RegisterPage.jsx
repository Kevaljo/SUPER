import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';

const LANGUAGES = [
  ['hi', 'हिन्दी · Hindi'],
  ['gu', 'ગુજરાતી · Gujarati'],
];

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm: '',
    hospital_name: '',
    default_language: 'hi',
  });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const update = (key) => (event) => setForm((prev) => ({ ...prev, [key]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    if (form.password !== form.confirm) {
      setError('Passwords do not match.');
      return;
    }
    setBusy(true);
    try {
      await register({
        full_name: form.full_name,
        email: form.email,
        password: form.password,
        hospital_name: form.hospital_name,
        default_language: form.default_language,
      });
      navigate('/', { replace: true });
    } catch (err) {
      setError(err.message || 'Could not create the account.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col justify-center px-4 py-10">
      <div className="mb-6 text-center">
        <p className="text-2xl font-extrabold text-ink">
          SAMAJH <span className="font-deva text-clinical">(समझ)</span>
        </p>
        <p className="text-sm font-semibold text-slate-500">Create your hospital workspace</p>
      </div>

      <form onSubmit={submit} className="card space-y-4">
        <h1 className="text-xl font-extrabold">Create an account</h1>

        {error && (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-700">
            {error}
          </p>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="full_name">Full name</label>
            <input id="full_name" className="input" required minLength={2} value={form.full_name} onChange={update('full_name')} />
          </div>
          <div>
            <label className="label" htmlFor="email">Work email</label>
            <input id="email" type="email" className="input" autoComplete="username" required value={form.email} onChange={update('email')} />
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <input id="password" type="password" className="input" autoComplete="new-password" required minLength={8} value={form.password} onChange={update('password')} />
            <p className="mt-1 text-[11px] font-semibold text-slate-500">At least 8 characters, with a letter and a number.</p>
          </div>
          <div>
            <label className="label" htmlFor="confirm">Confirm password</label>
            <input id="confirm" type="password" className="input" autoComplete="new-password" required value={form.confirm} onChange={update('confirm')} />
          </div>
          <div>
            <label className="label" htmlFor="hospital_name">Hospital / clinic name</label>
            <input id="hospital_name" className="input" value={form.hospital_name} onChange={update('hospital_name')} />
          </div>
          <fieldset>
            <legend className="label">Default patient language</legend>
            <div className="flex flex-wrap gap-2">
              {LANGUAGES.map(([code, label]) => (
                <label
                  key={code}
                  className={`cursor-pointer rounded-full border-2 px-4 py-2 text-sm font-bold ${
                    form.default_language === code
                      ? 'border-clinical bg-clinical text-white'
                      : 'border-slate-300 bg-white text-ink-soft'
                  }`}
                >
                  <input
                    type="radio"
                    name="default_language"
                    className="sr-only"
                    checked={form.default_language === code}
                    onChange={() => setForm((prev) => ({ ...prev, default_language: code }))}
                  />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <button type="submit" className="btn-primary w-full" disabled={busy}>
          {busy ? 'Creating account…' : 'Create account'}
        </button>

        <p className="text-center text-sm font-semibold text-slate-600">
          Already registered?{' '}
          <Link to="/login" className="text-clinical underline">
            Sign in
          </Link>
        </p>
      </form>
    </main>
  );
}
