const API_BASE = import.meta.env.VITE_API_BASE || '';

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function handle(res) {
  if (res.ok) return res.json();
  let detail = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail ?? body);
  } catch {
    /* non-JSON error body */
  }
  throw new ApiError(detail, res.status, detail);
}

export async function extractSummary(file) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API_BASE}/api/extract`, { method: 'POST', body: form });
  return handle(res);
}

export async function generateGuide(payload) {
  const res = await fetch(`${API_BASE}/api/generate-guide`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handle(res);
}

export async function getGuide(id) {
  const res = await fetch(`${API_BASE}/api/guides/${encodeURIComponent(id)}`);
  return handle(res);
}

export function audioUrl(path) {
  if (!path) return '';
  return path.startsWith('http') ? path : `${API_BASE}${path}`;
}

export function pdfUrl(id) {
  return `${API_BASE}/api/guides/${encodeURIComponent(id)}/pdf`;
}
