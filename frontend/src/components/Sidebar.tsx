import React from "react";
import { LayoutDashboard, Database, Target, BarChart3, FileOutput, ShieldCheck, AlertCircle } from "lucide-react";
import { SessionData } from "../types";
const NAV = [
  { id: "dashboard", label: "Executive Dashboard", icon: LayoutDashboard },
  { id: "profiling", label: "1 — Data Profiling", icon: Database },
  { id: "scope", label: "2 — Scope & Ask", icon: Target },
  { id: "analytics", label: "3 — Risk Analytics", icon: BarChart3 },
  { id: "reporting", label: "4 — Reporting & Exports", icon: FileOutput },
  { id: "audit", label: "5 — Audit & Validation", icon: ShieldCheck },
];
export const Sidebar: React.FC<{ activePage: string; onSelect: (p: string) => void; session: SessionData | null }> = ({ activePage, onSelect, session }) => {
  const pending: string[] = [];
  if (session && !session.approvals.scope_approved) pending.push("Scope Approval");
  if (session && session.metrics && !session.approvals.judgement_reviewed) pending.push("Judgement Review");
  return (
    <aside className="w-64 bg-white border-r border-slate-200 flex flex-col justify-between p-4 shrink-0">
      <div>
        <div className="flex items-center gap-2 mb-6 px-2">
          <span className="inline-block w-3 h-7 bg-[#FFE600] rounded-sm" />
          <div>
            <div className="text-sm font-bold text-[#0A2540]">Risk Sales Agent</div>
            <div className="text-[11px] text-slate-500">Revenue Assurance</div>
          </div>
        </div>
        <nav className="space-y-1">
          {NAV.map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.id} onClick={() => onSelect(item.id)} className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium ${activePage === item.id ? "bg-[#0A2540] text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                <Icon className="w-4 h-4" />{item.label}
              </button>
            );
          })}
        </nav>
      </div>
      <div className="border-t border-slate-200 pt-4 text-xs space-y-2">
        <div className="font-semibold text-slate-700 uppercase">Agent Status</div>
        <div className="flex justify-between text-slate-600"><span>Session</span><span className={session ? "text-[#0E9F6E] font-medium" : "text-slate-400"}>{session ? "Active" : "Idle"}</span></div>
        {pending.length > 0 && (
          <div className="mt-2 p-2.5 rounded-md bg-amber-50 border border-amber-200 text-amber-800">
            <div className="flex items-center gap-1 font-semibold mb-1"><AlertCircle className="w-3.5 h-3.5" /> Pending Approvals</div>
            {pending.map((p) => <div key={p}>• {p}</div>)}
          </div>
        )}
      </div>
    </aside>
  );
};
