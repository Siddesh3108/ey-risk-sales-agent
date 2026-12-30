import React from "react";
interface Row { control: string; current: string; prior: string; variance: string; rating: string; evidence: string; }
const badgeClass = (rating: string) => rating === "HIGH" ? "bg-red-100 text-[#E02424] border-red-200" : rating === "MEDIUM" ? "bg-amber-100 text-amber-800 border-amber-200" : "bg-emerald-100 text-[#0E9F6E] border-emerald-200";
export const JudgementTable: React.FC<{ rows: Row[] }> = ({ rows }) => (
  <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
    <table className="w-full text-sm text-left">
      <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-600">
        <tr><th className="px-4 py-3">Control / Factor</th><th className="px-4 py-3">Current</th><th className="px-4 py-3">Prior</th><th className="px-4 py-3">Variance</th><th className="px-4 py-3">Rating</th><th className="px-4 py-3">Evidence & Source</th></tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((r) => (
          <tr key={r.control} className="hover:bg-slate-50">
            <td className="px-4 py-3 font-medium">{r.control}</td>
            <td className="px-4 py-3">{r.current}</td>
            <td className="px-4 py-3 text-slate-500">{r.prior}</td>
            <td className="px-4 py-3">{r.variance}</td>
            <td className="px-4 py-3"><span className={`px-2 py-0.5 rounded-full text-xs font-semibold border ${badgeClass(r.rating)}`}>{r.rating}</span></td>
            <td className="px-4 py-3 font-mono text-xs text-slate-500">{r.evidence}</td>
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);
