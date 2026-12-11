const API_BASE = import.meta.env.VITE_API_BASE || '';

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

const PUBLIC_PATHS = ['/login', '/register'];

let csrfToken = '';
let onUnauthorized = null;

export function setCsrfToken(token) {
  csrfToken = token || '';
}

export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

export function isPublicLocation() {
  return PUBLIC_PATHS.includes(window.location.pathname) || window.location.pathname.startsWith('/guide/');
}

function readCsrfCookie() {
  const match = document.cookie.match(/(?:^|;\s*)samajh_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : '';
}

async function handle(res) {
  if (res.status === 204) return null;
  let body = null;
  const text = await res.text();
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null;
    }
  }
  if (res.ok) return body;
  if (res.status === 401 && onUnauthorized && !isPublicLocation()) {
    onUnauthorized();
  }
  const raw = body?.detail;
  const detail = typeof raw === 'string' ? raw : raw ? JSON.stringify(raw) : `Request failed (${res.status})`;
  throw new ApiError(detail, res.status, detail);
}

export async function request(path, { method = 'GET', body, form } = {}) {
  const headers = {};
  if (method !== 'GET' && method !== 'HEAD') {
    headers['X-CSRF-Token'] = csrfToken || readCsrfCookie();
  }
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: payload,
    credentials: 'include',
  });
  return handle(res);
}

export const auth = {
  register: (data) => request('/api/auth/register', { method: 'POST', body: data }),
  login: (data) => request('/api/auth/login', { method: 'POST', body: data }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  logoutAll: () => request('/api/auth/logout-all', { method: 'POST' }),
  me: () => request('/api/auth/me'),
  sessions: () => request('/api/auth/sessions'),
  revokeSession: (id) => request(`/api/auth/sessions/${encodeURIComponent(id)}`, { method: 'DELETE' }),
};

export const user = {
  updateProfile: (data) => request('/api/user/profile', { method: 'PATCH', body: data }),
  changePassword: (data) => request('/api/user/change-password', { method: 'POST', body: data }),
  terms: () => request('/api/user/custom-terms'),
  addTerm: (data) => request('/api/user/custom-terms', { method: 'POST', body: data }),
  deleteTerm: (id) => request(`/api/user/custom-terms/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  guides: () => request('/api/user/guides'),
  auditLogs: () => request('/api/user/audit-logs'),
};

export const admin = {
  stats: () => request('/api/admin/stats'),
  users: () => request('/api/admin/users'),
  updateUser: (id, data) =>
    request(`/api/admin/users/${encodeURIComponent(id)}`, { method: 'PATCH', body: data }),
};

export async function extractSummary(file) {
  const form = new FormData();
  form.append('file', file);
  return request('/api/extract', { method: 'POST', form });
}

export function suggestMedicines(q) {
  return request(`/api/medicines/suggest?q=${encodeURIComponent(q || '')}`);
}

export function generateGuide(payload) {
  return request('/api/generate-guide', { method: 'POST', body: payload });
}

export function revokeGuide(id) {
  return request(`/api/guides/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export function getGuide(id) {
  return request(`/api/guides/${encodeURIComponent(id)}`);
}

export function audioUrl(path) {
  if (!path) return '';
  return path.startsWith('http') ? path : `${API_BASE}${path}`;
}

export function pdfUrl(id, lang) {
  const suffix = lang ? `?lang=${encodeURIComponent(lang)}` : '';
  return `${API_BASE}/api/guides/${encodeURIComponent(id)}/pdf${suffix}`;
}
