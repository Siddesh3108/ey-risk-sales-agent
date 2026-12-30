import React from "react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
export const RiskCharts: React.FC<{ trend: { period: string; sales: number }[]; customers: { name: string; sales: number; share: number }[] }> = ({ trend, customers }) => (
  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
    <div className="bg-white p-4 rounded-xl border border-slate-200">
      <h3 className="text-sm font-semibold text-[#0A2540] mb-3">Sales Trend by Period</h3>
      <div className="h-60">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={trend}><CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" /><XAxis dataKey="period" tick={{ fontSize: 11 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="sales" fill="#1E3A8A" radius={[4, 4, 0, 0]} /></BarChart>
        </ResponsiveContainer>
      </div>
    </div>
    <div className="bg-white p-4 rounded-xl border border-slate-200">
      <h3 className="text-sm font-semibold text-[#0A2540] mb-3">Top Customer Concentration</h3>
      <div className="h-60">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={customers} layout="vertical"><CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" /><XAxis type="number" tick={{ fontSize: 11 }} /><YAxis dataKey="name" type="category" width={90} tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="sales" fill="#0E9F6E" radius={[0, 4, 4, 0]} /></BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  </div>
);
