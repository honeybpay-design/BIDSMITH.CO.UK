// Production data layer for the hand-off package: talks only to the BidSmith API (FastAPI).
// Base URL comes from VITE_API_URL (public value, set in .env). Nothing is hard-coded.
//
// Routes used (see README-HANDOFF.md):
//   GET  /v1/opportunities            POST /v1/bids   GET /v1/bids   PATCH|DELETE /v1/bids/{id}
//   GET  /v1/me                       GET  /v1/auth/login   POST /v1/auth/logout
//   proposed: /v1/team-members (CRUD), POST /v1/early-access
const API = String(import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
// Empty base means same-origin FastAPI; no preview fallback.
export const usingApi = true;

class ApiError extends Error {
  constructor(status, body) {
    super(`API request failed (${status})`);
    this.status = status;
    this.body = body;
  }
}

async function request(path, { method = "GET", body } = {}) {
  const res = await fetch(`${API}${path}`, {
    method,
    credentials: "include",
    headers: {
      Accept: "application/json",
      "X-Correlation-Id": globalThis.crypto?.randomUUID?.() || String(Date.now()),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

const items = (r) => (Array.isArray(r) ? r : r?.items ?? []);
let apiUser = null;

export const auth = {
  usingApi,
  current: () => apiUser,
  async restore() {
    try { apiUser = await request("/v1/me"); } catch { apiUser = null; }
    return apiUser;
  },
  startSignIn() {
    window.location.href = `${API}/v1/auth/login?intent=signin`;
  },
  startSignUp(organisation = "") {
    const query = new URLSearchParams({ intent: "signup" });
    if (organisation.trim()) query.set("organisation", organisation.trim().slice(0, 150));
    window.location.href = `${API}/v1/auth/login?${query.toString()}`;
  },
  async signOut() {
    await request("/v1/auth/logout", { method: "POST" });
    apiUser = null;
  },
};

const resource = (path) => ({
  list: async () => items(await request(path)),
  create: (data) => request(path, { method: "POST", body: data }),
  update: (id, data) => request(`${path}/${encodeURIComponent(id)}`, { method: "PATCH", body: data }),
  remove: (id) => request(`${path}/${encodeURIComponent(id)}`, { method: "DELETE" }),
});

export const bids = resource("/v1/bids");
export const team = resource("/v1/team-members");

export const opportunities = {
  async list(query = "", offset = 0, limit = 25) { return request("/v1/opportunities?" + new URLSearchParams({ q: query, offset: String(offset), limit: String(limit) })); },
};

export const earlyAccess = {
  submit: (values) => request("/v1/early-access", { method: "POST", body: values }),
};

export const profile = {
  async update(data) { apiUser = await request("/v1/me", { method: "PATCH", body: data }); return apiUser; },
};

export const priceAlerts = {
  submit: (values) => request("/v1/price-alerts", { method: "POST", body: values }),
};

export const billing = {
  subscription: () => request("/v1/billing/subscription"),
  checkout: (priceId) => request("/v1/billing/checkout", { method: "POST", body: { price_id: priceId } }),
  portal: () => request("/v1/billing/portal", { method: "POST", body: {} }),
};

export const trust = {
  readTender: (title, text) => request("/v1/tender-reading", { method: "POST", body: { title, text } }),
  matrices: () => request("/v1/compliance-matrix"),
  patchRow: (mid, rowId, data) => request(`/v1/compliance-matrix/${mid}/rows/${rowId}`, { method: "PATCH", body: data }),
  scan: (name, text) => request("/v1/document-scan", { method: "POST", body: { name, text } }),
  addEvidence: (title, text) => request("/v1/evidence", { method: "POST", body: { title, text } }),
  evidence: () => request("/v1/evidence"),
  makeDraft: (question) => request("/v1/drafts", { method: "POST", body: { question } }),
  drafts: () => request("/v1/drafts"),
  makeReview: (draft_id, reviewer_name) => request("/v1/reviews", { method: "POST", body: { draft_id, reviewer_name } }),
  reviews: () => request("/v1/reviews"),
  decide: (rid, decision, reviewer_name) => request(`/v1/reviews/${rid}/decision`, { method: "POST", body: { decision, reviewer_name } }),
  alerts: () => request("/v1/compliance-alerts"),
  auditTrail: () => request("/v1/audit-trail"),
};

export const bidTools = {
  list: () => request("/v1/bid-tools"),
  create: (title, filename, text) => request("/v1/bid-tools", { method: "POST", body: { title, filename, text } }),
  patch: (id, data) => request(`/v1/bid-tools/${encodeURIComponent(id)}`, { method: "PATCH", body: data }),
};
