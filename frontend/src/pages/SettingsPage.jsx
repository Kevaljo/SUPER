import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { auth, user as userApi } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';

const TABS = [
  ['profile', 'Profile & Workspace'],
  ['security', 'Security & Password'],
  ['sessions', 'Active Sessions'],
  ['activity', 'Activity Log'],
];

const LANGUAGES = [
  ['hi', 'हिन्दी · Hindi'],
  ['gu', 'ગુજરાતી · Gujarati'],
  ['en', 'English'],
];

function when(value) {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function deviceLabel(agent = '') {
  if (/Edg\//.test(agent)) return 'Microsoft Edge';
  if (/Chrome\//.test(agent)) return 'Chrome';
  if (/Firefox\//.test(agent)) return 'Firefox';
  if (/Safari\//.test(agent)) return 'Safari';
  if (/curl|python|httpx/i.test(agent)) return 'API client';
  return agent ? agent.slice(0, 60) : 'Unknown device';
}

export default function SettingsPage() {
  const { user, patchUser, clearSession } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState('profile');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const [profile, setProfile] = useState({
    full_name: user?.full_name || '',
    hospital_name: user?.hospital_name || '',
    department: user?.department || '',
    default_language: user?.default_language || 'hi',
  });
  const [profileBusy, setProfileBusy] = useState(false);

  const [passwords, setPasswords] = useState({ current: '', next: '', confirm: '' });
  const [passwordBusy, setPasswordBusy] = useState(false);

  const [sessions, setSessions] = useState(null);
  const [currentSessionId, setCurrentSessionId] = useState('');
  const [logs, setLogs] = useState(null);

  const loadSessions = useCallback(async () => {
    try {
      const data = await auth.sessions();
      setSessions(data.sessions);
      setCurrentSessionId(data.current_session_id);
    } catch (err) {
      setSessions([]);
      setError(err.message || 'Could not load sessions.');
    }
  }, []);

  const loadLogs = useCallback(async () => {
    try {
      const data = await userApi.auditLogs();
      setLogs(data.logs);
    } catch (err) {
      setLogs([]);
      setError(err.message || 'Could not load activity.');
    }
  }, []);

  useEffect(() => {
    loadSessions();
    loadLogs();
  }, [loadSessions, loadLogs]);

  const saveProfile = async (event) => {
    event.preventDefault();
    setError('');
    setNotice('');
    setProfileBusy(true);
    try {
      const data = await userApi.updateProfile({
        full_name: profile.full_name.trim(),
        hospital_name: profile.hospital_name.trim(),
        department: profile.department.trim(),
        default_language: profile.default_language,
      });
      patchUser(data.user);
      setNotice('Workspace settings saved.');
    } catch (err) {
      setError(err.message || 'Could not save your profile.');
    } finally {
      setProfileBusy(false);
    }
  };

  const savePassword = async (event) => {
    event.preventDefault();
    setError('');
    setNotice('');
    if (passwords.next.length < 8) {
      setError('New password must be at least 8 characters.');
      return;
    }
    if (passwords.next !== passwords.confirm) {
      setError('New password and confirmation do not match.');
      return;
    }
    setPasswordBusy(true);
    try {
      await userApi.changePassword({ current_password: passwords.current, new_password: passwords.next });
      setPasswords({ current: '', next: '', confirm: '' });
      setNotice('Password changed. Other devices were signed out.');
      loadSessions();
    } catch (err) {
      setError(err.message || 'Could not change your password.');
    } finally {
      setPasswordBusy(false);
    }
  };

  const revokeSession = async (id) => {
    setError('');
    setNotice('');
    try {
      await auth.revokeSession(id);
      setSessions((prev) => prev.filter((s) => s.id !== id));
      setNotice('Session revoked.');
      if (id === currentSessionId) {
        clearSession();
        navigate('/login', { replace: true });
      }
    } catch (err) {
      setError(err.message || 'Could not revoke that session.');
    }
  };

  const signOutEverywhere = async () => {
    if (!window.confirm('Sign out of every device, including this one?')) return;
    try {
      await auth.logoutAll();
    } finally {
      clearSession();
      navigate('/login', { replace: true });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-ink">Settings & Sessions</h1>
        <p className="mt-1 text-sm text-slate-600">{user?.email}</p>
      </div>

      {notice && (
        <p role="status" className="rounded-lg border border-clinical/30 bg-clinical-soft px-3 py-2 text-sm font-semibold text-clinical-dark">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-700">
          {error}
        </p>
      )}

      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Settings sections">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => {
              setTab(id);
              setError('');
              setNotice('');
            }}
            className={`rounded-full px-4 py-2 text-sm font-bold transition ${
              tab === id ? 'bg-clinical text-white' : 'bg-white text-ink-soft ring-1 ring-slate-200 hover:bg-clinical-soft'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'profile' && (
        <form onSubmit={saveProfile} className="card space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="full_name">Full name</label>
              <input
                id="full_name"
                className="input"
                required
                minLength={2}
                value={profile.full_name}
                onChange={(e) => setProfile((p) => ({ ...p, full_name: e.target.value }))}
              />
            </div>
            <div>
              <label className="label" htmlFor="hospital_name">Hospital / clinic</label>
              <input
                id="hospital_name"
                className="input"
                placeholder="Shown on generated PDF headers"
                value={profile.hospital_name}
                onChange={(e) => setProfile((p) => ({ ...p, hospital_name: e.target.value }))}
              />
            </div>
            <div>
              <label className="label" htmlFor="department">Department</label>
              <input
                id="department"
                className="input"
                value={profile.department}
                onChange={(e) => setProfile((p) => ({ ...p, department: e.target.value }))}
              />
            </div>
            <div>
              <label className="label" htmlFor="default_language">Default patient language</label>
              <select
                id="default_language"
                className="input"
                value={profile.default_language}
                onChange={(e) => setProfile((p) => ({ ...p, default_language: e.target.value }))}
              >
                {LANGUAGES.map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <button type="submit" className="btn-primary text-sm" disabled={profileBusy}>
            {profileBusy ? 'Saving…' : 'Save changes'}
          </button>
        </form>
      )}

      {tab === 'security' && (
        <form onSubmit={savePassword} className="card space-y-4">
          <div>
            <label className="label" htmlFor="current_password">Current password</label>
            <input
              id="current_password"
              type="password"
              className="input"
              required
              autoComplete="current-password"
              value={passwords.current}
              onChange={(e) => setPasswords((p) => ({ ...p, current: e.target.value }))}
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="new_password">New password</label>
              <input
                id="new_password"
                type="password"
                className="input"
                required
                minLength={8}
                autoComplete="new-password"
                value={passwords.next}
                onChange={(e) => setPasswords((p) => ({ ...p, next: e.target.value }))}
              />
            </div>
            <div>
              <label className="label" htmlFor="confirm_password">Confirm new password</label>
              <input
                id="confirm_password"
                type="password"
                className="input"
                required
                minLength={8}
                autoComplete="new-password"
                value={passwords.confirm}
                onChange={(e) => setPasswords((p) => ({ ...p, confirm: e.target.value }))}
              />
            </div>
          </div>
          <button type="submit" className="btn-primary text-sm" disabled={passwordBusy}>
            {passwordBusy ? 'Updating…' : 'Change password'}
          </button>
        </form>
      )}

      {tab === 'sessions' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-600">Every browser signed in to this account.</p>
            <button type="button" className="btn-secondary text-xs" onClick={signOutEverywhere}>
              Log Out All Other Devices
            </button>
          </div>

          {sessions === null && <p className="animate-pulse text-sm font-bold text-clinical">Loading sessions…</p>}

          <div className="space-y-3">
            {sessions?.map((session) => (
              <article key={session.id} className="card flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-bold text-ink">
                    {deviceLabel(session.user_agent)}{' '}
                    {session.is_current && (
                      <span className="ml-1 rounded-full bg-clinical-soft px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider text-clinical-dark">
                        Current session
                      </span>
                    )}
                  </p>
                  <p className="text-xs font-semibold text-slate-500">
                    IP {session.ip_address || 'unknown'} · last active {when(session.last_seen_at)}
                  </p>
                  <p className="text-xs text-slate-400">Started {when(session.created_at)}</p>
                </div>
                <button
                  type="button"
                  className="rounded-lg border-2 border-red-200 px-3 py-1.5 text-xs font-bold text-red-700 transition hover:bg-red-50"
                  onClick={() => revokeSession(session.id)}
                >
                  Revoke
                </button>
              </article>
            ))}
          </div>
        </div>
      )}

      {tab === 'activity' && (
        <div className="space-y-3">
          <p className="text-sm text-slate-600">Account actions only — never patient content.</p>
          {logs === null && <p className="animate-pulse text-sm font-bold text-clinical">Loading activity…</p>}
          {logs && logs.length === 0 && <p className="card text-sm text-slate-600">No activity recorded yet.</p>}
          {logs && logs.length > 0 && (
            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-2">Action</th>
                    <th className="px-4 py-2">Resource</th>
                    <th className="px-4 py-2">IP</th>
                    <th className="px-4 py-2">When</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((entry) => (
                    <tr key={entry.id} className="border-t border-slate-100">
                      <td className="px-4 py-2 font-bold text-ink">{entry.action}</td>
                      <td className="px-4 py-2 font-mono text-xs text-slate-600">{entry.resource_id || '—'}</td>
                      <td className="px-4 py-2 text-slate-600">{entry.ip_address || '—'}</td>
                      <td className="px-4 py-2 text-slate-600">{when(entry.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
