import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { admin as adminApi } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';

const ROLES = ['staff', 'doctor', 'admin'];

function Card({ label, value }) {
  return (
    <div className="card">
      <p className="text-xs font-extrabold uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-extrabold text-clinical">{value}</p>
    </div>
  );
}

export default function AdminPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [rows, setRows] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busyId, setBusyId] = useState('');

  const load = useCallback(async () => {
    try {
      const [statsData, usersData] = await Promise.all([adminApi.stats(), adminApi.users()]);
      setStats(statsData);
      setRows(usersData.users);
      setError('');
    } catch (err) {
      setRows([]);
      setError(err.message || 'Could not load the admin data.');
    }
  }, []);

  useEffect(() => {
    if (user?.role === 'admin') load();
  }, [load, user?.role]);

  if (user?.role !== 'admin') {
    return (
      <div className="card text-center">
        <h1 className="text-xl font-extrabold text-ink">Administrators only</h1>
        <p className="mt-1 text-sm text-slate-600">Your account does not have the admin role.</p>
        <Link to="/" className="btn-secondary mx-auto mt-4">Back to New Guide</Link>
      </div>
    );
  }

  const draftFor = (row) =>
    drafts[row.id] || {
      role: row.role,
      hospital_name: row.hospital_name || '',
      department: row.department || '',
      is_active: Boolean(row.is_active),
    };

  const patch = (row, changes) =>
    setDrafts((prev) => ({ ...prev, [row.id]: { ...draftFor(row), ...changes } }));

  const save = async (row) => {
    const draft = draftFor(row);
    setBusyId(row.id);
    setError('');
    setNotice('');
    try {
      const data = await adminApi.updateUser(row.id, draft);
      setRows((prev) => prev.map((item) => (item.id === row.id ? { ...item, ...data.user } : item)));
      setDrafts((prev) => {
        const next = { ...prev };
        delete next[row.id];
        return next;
      });
      setNotice(`Saved ${data.user.email}.`);
      const fresh = await adminApi.stats();
      setStats(fresh);
    } catch (err) {
      setError(err.message || 'Could not save this account.');
    } finally {
      setBusyId('');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-ink">Admin panel</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage staff accounts, roles and hospital assignments across the platform.
        </p>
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

      {stats && (
        <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Card label="Accounts" value={stats.users} />
          <Card label="Active" value={stats.active_users} />
          <Card label="Admins" value={stats.admins} />
          <Card label="Hospitals" value={stats.hospitals} />
          <Card label="Live guides" value={stats.active_guides} />
        </section>
      )}

      {rows === null && <p className="animate-pulse text-sm font-bold text-clinical">Loading accounts…</p>}

      {rows && rows.length === 0 && <p className="card text-sm text-slate-600">No accounts found.</p>}

      {rows && rows.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
          <table className="w-full min-w-[860px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500 dark:bg-slate-900">
              <tr>
                <th className="px-4 py-2">Account</th>
                <th className="px-4 py-2">Hospital</th>
                <th className="px-4 py-2">Department</th>
                <th className="px-4 py-2">Role</th>
                <th className="px-4 py-2">Active</th>
                <th className="px-4 py-2">Guides</th>
                <th className="px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const draft = draftFor(row);
                return (
                  <tr key={row.id} className="border-t border-slate-100 dark:border-slate-700">
                    <td className="px-4 py-2">
                      <p className="font-bold text-ink dark:text-slate-100">{row.full_name}</p>
                      <p className="text-xs text-slate-500">{row.email}</p>
                    </td>
                    <td className="px-4 py-2">
                      <input
                        className="input py-1 text-xs"
                        value={draft.hospital_name}
                        placeholder="Hospital"
                        onChange={(e) => patch(row, { hospital_name: e.target.value })}
                      />
                    </td>
                    <td className="px-4 py-2">
                      <input
                        className="input py-1 text-xs"
                        value={draft.department}
                        placeholder="Department"
                        onChange={(e) => patch(row, { department: e.target.value })}
                      />
                    </td>
                    <td className="px-4 py-2">
                      <select
                        className="input py-1 text-xs"
                        value={draft.role}
                        disabled={row.id === user.id}
                        onChange={(e) => patch(row, { role: e.target.value })}
                      >
                        {ROLES.map((role) => (
                          <option key={role} value={role}>{role}</option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-2">
                      <input
                        type="checkbox"
                        className="h-5 w-5 accent-clinical"
                        checked={draft.is_active}
                        disabled={row.id === user.id}
                        aria-label={`Active: ${row.email}`}
                        onChange={(e) => patch(row, { is_active: e.target.checked })}
                      />
                    </td>
                    <td className="px-4 py-2 text-xs font-semibold text-slate-600">
                      {row.active_guides} live / {row.total_guides} total
                    </td>
                    <td className="px-4 py-2 text-right">
                      <button
                        type="button"
                        className="btn-primary px-3 py-1.5 text-xs"
                        disabled={busyId === row.id}
                        onClick={() => save(row)}
                      >
                        {busyId === row.id ? 'Saving…' : 'Save'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <p className="text-xs font-semibold text-slate-500">
        Deactivating an account signs it out everywhere and blocks new sign-ins. Its published guides stay live
        until their 24-hour expiry.
      </p>
    </div>
  );
}
