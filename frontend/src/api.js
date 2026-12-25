const BASE = import.meta.env.VITE_API_URL || ''

/** An API failure. `status` is the HTTP status, or 0 when the server could not be reached. */
export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(path, { method = 'GET', body, form } = {}) {
  const headers = {}
  let payload
  if (form) payload = form
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(BASE + path, { method, headers, body: payload })
  } catch {
    throw new ApiError('Cannot reach the API. Is the backend running on port 8000?', 0)
  }
  if (!res.ok) {
    let detail = res.statusText || `HTTP ${res.status}`
    try {
      const data = await res.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch { /* non-JSON error body */ }
    // A session that ended (or never existed): tell the app so it can show the login page.
    if (res.status === 401 && !path.startsWith('/api/auth/')) window.dispatchEvent(new Event('auth:expired'))
    throw new ApiError(detail, res.status)
  }
  return res.json()
}

const qs = (params = {}) => {
  const q = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => v !== undefined && v !== '' && v !== null && q.set(k, v))
  const s = q.toString()
  return s ? `?${s}` : ''
}

export const api = {
  me: () => request('/api/auth/me'),
  login: (email, password) => request('/api/auth/login', { method: 'POST', body: { email, password } }),
  register: (name, email, password) => request('/api/auth/register', { method: 'POST', body: { name, email, password } }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  health: () => request('/api/health'),
  rules: () => request('/api/rules'),
  invoices: (params) => request(`/api/invoices${qs(params)}`),
  queue: (params) => request(`/api/review-queue${qs(params)}`),
  invoice: (id) => request(`/api/invoices/${id}`),
  audit: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/api/invoices/audit', { method: 'POST', form })
  },
  batch: (files) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    return request('/api/batches', { method: 'POST', form })
  },
  batches: () => request('/api/batches'),
  review: (id, action, note) => request(`/api/invoices/${id}/review`, { method: 'POST', body: { action, note } }),
  correct: (id, updates, note, reason, confirmed) => request(`/api/invoices/${id}/corrections`, { method: 'POST', body: { updates, note, reason, confirmed } }),
  vendors: () => request('/api/vendors'),
  vendor: (key) => request(`/api/vendors/${encodeURIComponent(key)}`),
  anomalies: () => request('/api/vendors/anomalies'),
  history: (params) => request(`/api/history${qs(params)}`),
  samples: () => request('/api/samples'),
  loadSamples: () => request('/api/samples/load', { method: 'POST' }),
  evaluation: () => request('/api/evaluation'),
  chat: (question, invoice_id) => request('/api/chat', { method: 'POST', body: { question, invoice_id } }),
}

export const csvUrl = {
  exceptions: (unresolvedOnly) => `${BASE}/api/reports/exceptions.csv${unresolvedOnly ? '?unresolved_only=true' : ''}`,
  batch: (id) => `${BASE}/api/batches/${id}/report.csv`,
}
