const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const API_BASE = rawBaseUrl
  ? (rawBaseUrl.endsWith('/api') ? rawBaseUrl : `${rawBaseUrl}/api`)
  : '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (res.status === 204) return null;

  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }

  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  health: () => request('/health'),
  listSamples: () => request('/samples'),
  listShipments: () => request('/shipments'),
  createShipment: (payload) =>
    request('/shipments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteShipment: (shipmentId) =>
    request(`/shipments/${shipmentId}`, { method: 'DELETE' }),
  getInvestigation: (shipmentId) =>
    request(`/shipments/${shipmentId}/investigation`),
  recalculate: (shipmentId) =>
    request(`/shipments/${shipmentId}/recalculate`, { method: 'POST' }),
  resetDemo: () =>
    request('/shipments/demo/reset', { method: 'POST' }),

  extractUpload: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return request('/documents/extract', {
      method: 'POST',
      body: formData,
    });
  },
  extractSample: (sampleName) =>
    request(`/samples/${encodeURIComponent(sampleName)}/extract`, {
      method: 'POST',
    }),
  previewClassification: (payload) =>
    request('/documents/preview-classification', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  addDocument: (shipmentId, payload) =>
    request(`/shipments/${shipmentId}/documents`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateDocument: (docId, payload) =>
    request(`/documents/${docId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteDocument: (docId) =>
    request(`/documents/${docId}`, { method: 'DELETE' }),
};
