import { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import ThemeToggle from './ThemeToggle.jsx';

const LINKS = [
  { to: '/', label: 'New Guide', end: true },
  { to: '/my-guides', label: 'My Guides' },
  { to: '/dictionary', label: 'My Dictionary' },
  { to: '/settings', label: 'Settings & Sessions' },
];

const LINK_CLASS = ({ isActive }) =>
  `rounded-lg px-3 py-2 text-sm font-bold transition ${
    isActive ? 'bg-clinical text-white' : 'text-ink-soft hover:bg-clinical-soft'
  }`;

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const links = user?.role === 'admin' ? [...LINKS, { to: '/admin', label: 'Admin' }] : LINKS;

  const signOut = async () => {
    setBusy(true);
    try {
      await logout();
      navigate('/login', { replace: true });
    } finally {
      setBusy(false);
    }
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
        <div className="flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-clinical text-lg font-extrabold text-white">
            S
          </span>
          <div>
            <p className="font-extrabold leading-tight text-ink">
              SAMAJH <span className="font-deva text-clinical">(समझ)</span>
            </p>
            <p className="text-xs font-semibold text-slate-500">
              {user?.hospital_name || 'Hospital Discharge Desk'}
            </p>
          </div>
        </div>

        <nav className="hidden items-center gap-1 md:flex" aria-label="Workspace">
          {links.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.end} className={LINK_CLASS}>
              {link.label}
            </NavLink>
          ))}
        </nav>

        <div className="hidden items-center gap-3 md:flex">
          <ThemeToggle />
          <div className="text-right">
            <p className="text-sm font-bold leading-tight text-ink">{user?.full_name}</p>
            <span className="rounded-full bg-saffron-soft px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider text-saffron-dark">
              {user?.role}
            </span>
          </div>
          <button type="button" onClick={signOut} disabled={busy} className="btn-secondary px-3 py-1.5 text-xs">
            {busy ? 'Signing out…' : 'Sign Out'}
          </button>
        </div>

        <div className="flex items-center gap-2 md:hidden">
          <ThemeToggle />
          <button
            type="button"
            className="rounded-lg border-2 border-slate-300 px-3 py-2 text-sm font-bold"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
          >
            Menu
          </button>
        </div>
      </div>

      {open && (
        <nav className="space-y-1 border-t border-slate-200 px-4 py-3 md:hidden" aria-label="Workspace">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={LINK_CLASS}
              onClick={() => setOpen(false)}
            >
              <span className="block">{link.label}</span>
            </NavLink>
          ))}
          <div className="flex items-center justify-between pt-2">
            <div>
              <p className="text-sm font-bold text-ink">{user?.full_name}</p>
              <p className="text-xs font-semibold text-slate-500">{user?.role}</p>
            </div>
            <button type="button" onClick={signOut} disabled={busy} className="btn-secondary px-3 py-1.5 text-xs">
              Sign Out
            </button>
          </div>
        </nav>
      )}
    </header>
  );
}
