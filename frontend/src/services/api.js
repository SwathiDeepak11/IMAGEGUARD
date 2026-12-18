import axios from 'axios';

// In development Vite proxies /api to the FastAPI backend (see vite.config.js).
// Set VITE_API_URL only if the backend is hosted somewhere else.
const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

export const http = axios.create({ baseURL: `${BASE}/api`, timeout: 120000 });

/** Backend returns site-relative URLs (/api/...). Prefix them when an absolute API URL is configured. */
export const assetUrl = (url) => (!url ? url : /^https?:/i.test(url) ? url : `${BASE}${url}`);

/** Turn any axios / network error into a short message that is safe to show. */
export function errorMessage(err) {
  if (err?.response) {
    const data = err.response.data;
    if (typeof data?.detail === 'string') return data.detail;
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) return data.detail[0].msg;
    return `The server returned an error (${err.response.status}).`;
  }
  if (err?.code === 'ECONNABORTED') return 'The request timed out. Please try again.';
  if (err?.request) return 'Cannot reach the IMAGEGUARD AI backend. Make sure it is running on port 8000.';
  return err?.message || 'Something went wrong.';
}

export const api = {
  health: () => http.get('/health').then((r) => r.data),
  info: () => http.get('/info').then((r) => r.data),
  upload: (file, onProgress) => {
    const form = new FormData();
    form.append('file', file);
    return http
      .post('/upload', form, {
        onUploadProgress: (e) => onProgress && e.total && onProgress(Math.round((e.loaded / e.total) * 100)),
      })
      .then((r) => r.data);
  },
  analyze: (id, analysisType, threshold) =>
    http.post(`/analyze/${id}`, { analysis_type: analysisType, threshold: threshold ?? null }).then((r) => r.data),
  status: (id) => http.get(`/investigations/${id}/status`).then((r) => r.data),
  investigation: (id) => http.get(`/investigations/${id}`).then((r) => r.data),
  history: (params) => http.get('/investigations', { params }).then((r) => r.data),
  remove: (id) => http.delete(`/investigations/${id}`).then((r) => r.data),
  clearAll: () => http.delete('/investigations', { params: { confirm: true } }).then((r) => r.data),
  dashboard: () => http.get('/stats/dashboard').then((r) => r.data),
  demos: () => http.get('/demos').then((r) => r.data),
  generateDemos: (force = false) => http.post('/demos/generate', null, { params: { force } }).then((r) => r.data),
  analyzeDemo: (id, body) => http.post(`/demos/${id}/analyze`, body).then((r) => r.data),
  regenerateReport: (id) => http.post(`/investigations/${id}/report`).then((r) => r.data),
};
