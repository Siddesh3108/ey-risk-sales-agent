import { SessionData } from "./types";
const BASE = (import.meta.env?.VITE_API_BASE as string) || "/api";
export async function startSession(entityLabel: string, brief: string, salesFile: File, policyFile?: File | null): Promise<SessionData> {
  const fd = new FormData();
  fd.append("entity_label", entityLabel); fd.append("brief", brief); fd.append("sales_file", salesFile);
  if (policyFile) fd.append("policy_file", policyFile);
  const res = await fetch(`${BASE}/session/start`, { method: "POST", body: fd });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
export async function overrideMapping(sessionId: string, overrides: Record<string, string | null>, dataVerified: boolean): Promise<SessionData> {
  const res = await fetch(`${BASE}/session/${sessionId}/profiling/override`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ overrides, data_verified: dataVerified }) });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
export async function approveScope(sessionId: string, selectedScope: string): Promise<SessionData> {
  const res = await fetch(`${BASE}/session/${sessionId}/scope/approve`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ selected_scope: selectedScope }) });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
export async function reviewJudgement(sessionId: string): Promise<SessionData> {
  const res = await fetch(`${BASE}/session/${sessionId}/judgement/review`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
export async function fetchEmailDraft(sessionId: string): Promise<{ subject: string; body: string }> {
  const res = await fetch(`${BASE}/session/${sessionId}/report/email`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
export const getExportUrl = (sessionId: string, type: "xlsx" | "csv") => `${BASE}/session/${sessionId}/export/${type}`;
