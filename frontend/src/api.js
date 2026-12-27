// SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
// Fetch wrapper for backend REST CRUD endpoints (/api/surveys) and LangGraph Agent endpoints (/agent/query).
const BASE = import.meta.env.VITE_API_BASE || "/api";
const AGENT_BASE = import.meta.env.VITE_AGENT_BASE || "/agent";

async function parseError(res) {
  let msg = `${res.status} ${res.statusText}`; try { const body = await res.json(); if (Array.isArray(body.detail)) { msg = body.detail.map((d) => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join("; "); } else if (body.detail) { msg = body.detail; } } catch { /* non-JSON error */ } return msg; }  async function request(path, options = {}) { const res = await fetch(`${BASE}${path}`, { headers: { "Content-Type": "application/json" }, ...options, }); if (!res.ok) throw new Error(await parseError(res)); return res.status === 204 ? null : res.json(); }  export const listSurveys = () => request("/surveys"); export const createSurvey = (data) => request("/surveys", { method: "POST", body: JSON.stringify(data) }); export const updateSurvey = (id, data) => request(`/surveys/${id}`, { method: "PUT", body: JSON.stringify(data) });
export const deleteSurvey = (id) => request(`/surveys/${id}`, { method: "DELETE" });  export async function sendAgentQuery(message, sessionId) { const res = await fetch(`${AGENT_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function resetAgentSession(sessionId) {
  const res = await fetch(`${AGENT_BASE}/reset/${encodeURIComponent(sessionId)}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}