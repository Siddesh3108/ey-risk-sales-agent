import React, { useState } from "react";
import { Sidebar } from "./components/Sidebar";
import { RiskCharts } from "./components/RiskCharts";
import { JudgementTable } from "./components/JudgementTable";
import { startSession, overrideMapping, approveScope, reviewJudgement, fetchEmailDraft, getExportUrl } from "./api";
import { SessionData } from "./types";

export default function App() {
  const [activePage, setActivePage] = useState("dashboard");
  const [session, setSession] = useState<SessionData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [entityLabel, setEntityLabel] = useState("Company A");
  const [brief, setBrief] = useState("");
  const [salesFile, setSalesFile] = useState<File | null>(null);
  const [policyFile, setPolicyFile] = useState<File | null>(null);
  const [selectedScope, setSelectedScope] = useState("full");
  const [dataVerified, setDataVerified] = useState(false);
  const [emailDraft, setEmailDraft] = useState<{ subject: string; body: string } | null>(null);

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!salesFile) { setError("Please upload a sales CSV or XLSX file."); return; }
    setLoading(true); setError(null);
    try {
      const s = await startSession(entityLabel, brief, salesFile, policyFile);
      setSession(s); setActivePage("profiling");
    } catch (err: any) { setError(err.message || "Failed to start session"); } finally { setLoading(false); }
  };

  const handleVerifyData = async () => {
    if (!session) return;
    setLoading(true);
    try { const s = await overrideMapping(session.session_id, session.profile.schema_mapping, dataVerified); setSession(s); setActivePage("scope"); } finally { setLoading(false); }
  };

  const handleApproveScope = async () => {
    if (!session) return;
    setLoading(true);
    try { const s = await approveScope(session.session_id, selectedScope); setSession(s); setActivePage("analytics"); } finally { setLoading(false); }
  };

  const handleReviewJudgement = async () => {
    if (!session) return;
    setLoading(true);
    try {
      const s = await reviewJudgement(session.session_id);
      setSession(s);
      setEmailDraft(await fetchEmailDraft(s.session_id));
      setActivePage("reporting");
    } finally { setLoading(false); }
  };

  return (
    <div className="min-h-screen flex bg-[#F8F9FA]">
      <Sidebar activePage={activePage} onSelect={setActivePage} session={session} />
      <main className="flex-1 p-6 max-w-6xl mx-auto space-y-6">
        {error && <div className="p-3 bg-red-50 border border-red-200 text-[#E02424] rounded-lg text-sm">{error}</div>}
        {activePage === "dashboard" && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div><h1 className="text-2xl font-bold text-[#0A2540]">Executive Risk Dashboard</h1><p className="text-sm text-slate-600">Upload any sales CSV/XLSX to run the anonymized multi-agent review.</p></div>
              {session?.judgement && <span className="px-3 py-1 rounded-full bg-[#FFE600] text-[#1A1A2E] text-xs font-bold">POSTURE: {session.judgement.overall_posture}</span>}
            </div>
            <form onSubmit={handleStart} className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div><label className="block text-xs font-semibold text-slate-700 mb-1">1. Entity Label</label><input value={entityLabel} onChange={(e) => setEntityLabel(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" /></div>
                <div><label className="block text-xs font-semibold text-slate-700 mb-1">2. Sales Data File (CSV/XLSX) + Optional PDF</label><div className="flex gap-2"><input type="file" accept=".csv,.xlsx,.xls" onChange={(e) => setSalesFile(e.target.files?.[0] || null)} className="text-xs" required /><input type="file" accept=".pdf" onChange={(e) => setPolicyFile(e.target.files?.[0] || null)} className="text-xs" /></div></div>
              </div>
              <div><label className="block text-xs font-semibold text-slate-700 mb-1">3. Manager / Engagement Brief</label><textarea rows={3} value={brief} onChange={(e) => setBrief(e.target.value)} placeholder="Describe scope, materiality threshold (e.g., 5%), and focus areas for your uploaded CSV..." className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" required /></div>
              <button type="submit" disabled={loading} className="px-5 py-2.5 bg-[#1E3A8A] text-white rounded-lg text-sm font-semibold">{loading ? "Running Agents..." : "Start Risk Review"}</button>
            </form>
            {session?.metrics && (
              <>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="bg-white p-4 rounded-xl border border-slate-200"><div className="text-xs text-slate-500">Gross Sales</div><div className="text-xl font-bold text-[#0A2540]">{session.profile.currency} {session.metrics.kpis.gross_sales.toLocaleString()}</div></div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200"><div className="text-xs text-slate-500">Revenue at Risk</div><div className="text-xl font-bold text-[#E02424]">{session.profile.currency} {session.metrics.kpis.revenue_at_risk.toLocaleString()}</div></div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200"><div className="text-xs text-slate-500">Anomalies Flagged</div><div className="text-xl font-bold text-amber-600">{session.metrics.kpis.anomaly_count}</div></div>
                  <div className="bg-white p-4 rounded-xl border border-slate-200"><div className="text-xs text-slate-500">Control Pass Rate</div><div className="text-xl font-bold text-[#0E9F6E]">{session.metrics.kpis.control_pass_rate}%</div></div>
                </div>
                <RiskCharts trend={session.metrics.trend} customers={session.metrics.concentrations.customers} />
              </>
            )}
          </div>
        )}
        {activePage === "profiling" && session && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-[#0A2540]">1 — Data Profiling & Ingestion</h2>
            <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2 text-sm">
              <div>Rows: <b>{session.profile.row_count}</b> | Currency: <b>{session.profile.currency}</b> | Duplicate IDs: <b>{session.profile.duplicate_order_ids}</b></div>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-xs pt-2">
                {Object.entries(session.profile.schema_mapping).map(([k, v]) => (
                  <div key={k} className="p-2 bg-slate-50 rounded border border-slate-200"><b>{k}:</b> {v || "MISSING"}</div>
                ))}
              </div>
              <label className="flex items-center gap-2 pt-3"><input type="checkbox" checked={dataVerified} onChange={(e) => setDataVerified(e.target.checked)} />I verify column mapping and period coverage.</label>
              <button onClick={handleVerifyData} className="mt-2 px-4 py-2 bg-[#1E3A8A] text-white rounded-lg text-sm font-semibold">Save & Continue to Scope</button>
            </div>
          </div>
        )}
        {activePage === "scope" && session && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-[#0A2540]">2 — Scope & Engagement Ask</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {session.scope.options.map((opt) => (
                <div key={opt.id} onClick={() => setSelectedScope(opt.id)} className={`cursor-pointer p-4 rounded-xl border bg-white ${selectedScope === opt.id ? "border-[#1E3A8A] ring-2 ring-[#1E3A8A]/20" : "border-slate-200"}`}>
                  <div className="font-semibold">{opt.title}</div><div className="text-xs text-[#0E9F6E] mt-2">+ {opt.pros}</div><div className="text-xs text-slate-500 mt-1">- {opt.cons}</div>
                </div>
              ))}
            </div>
            <button onClick={handleApproveScope} disabled={loading} className="px-5 py-2.5 bg-[#1E3A8A] text-white rounded-lg text-sm font-semibold">{loading ? "Running Analytics..." : "Approve Scope & Run Analytics"}</button>
          </div>
        )}
        {activePage === "analytics" && session?.metrics && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-[#0A2540]">3 — Sales Risk Analytics & Judgement</h2>
            <JudgementTable rows={session.metrics.judgement_table} />
            <button onClick={handleReviewJudgement} className="px-4 py-2 bg-[#0E9F6E] text-white rounded-lg text-sm font-semibold">Confirm Judgement Review & Unlock Exports</button>
          </div>
        )}
        {activePage === "reporting" && session && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-[#0A2540]">4 — Stakeholder Reporting & Exports</h2>
            {!session.approvals.judgement_reviewed ? (
              <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl text-sm text-amber-800">Blocked until Risk Judgement Table is reviewed on Page 3.</div>
            ) : (
              <>
                <div className="flex gap-3">
                  <a href={getExportUrl(session.session_id, "xlsx")} className="px-4 py-2 bg-[#1E3A8A] text-white rounded-lg text-sm font-semibold">Download Audit Workbook (.xlsx)</a>
                  <a href={getExportUrl(session.session_id, "csv")} className="px-4 py-2 bg-white border border-slate-300 rounded-lg text-sm font-semibold">Download Exception Pack (.csv)</a>
                </div>
                {emailDraft && (
                  <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2">
                    <input value={emailDraft.subject} onChange={(e) => setEmailDraft({ ...emailDraft, subject: e.target.value })} className="w-full border border-slate-300 rounded px-3 py-1.5 text-sm font-semibold" />
                    <textarea rows={10} value={emailDraft.body} onChange={(e) => setEmailDraft({ ...emailDraft, body: e.target.value })} className="w-full border border-slate-300 rounded px-3 py-2 text-sm font-mono" />
                  </div>
                )}
              </>
            )}
          </div>
        )}
        {activePage === "audit" && session && (
          <div className="space-y-4">
            <h2 className="text-xl font-bold text-[#0A2540]">5 — Audit Trail & Control Validation</h2>
            <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-1 text-xs font-mono">
              {session.audit_log.map((l, i) => <div key={i}>[{l.agent}] {l.detail}</div>)}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
