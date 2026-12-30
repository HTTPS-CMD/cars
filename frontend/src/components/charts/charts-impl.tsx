"use client";

import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { EmptyState } from "@/components/shared/page";
import { formatCompactToman, formatNumber, formatToman, jShort } from "@/lib/format";

const PALETTE = ["#1D4ED8", "#EA580C", "#0F766E", "#7C3AED", "#BE123C", "#CA8A04", "#475569"];

function TooltipBox({ active, payload, label, money, labelFmt }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border bg-card px-3 py-2 text-xs shadow-lift" dir="rtl">
      <p className="mb-1 font-semibold">{labelFmt ? labelFmt(label) : label}</p>
      {payload.map((p: any) => (
        <p key={p.dataKey} className="tabular-nums">
          <span className="ml-1 inline-block h-2 w-2 rounded-full" style={{ background: p.color }} />
          {p.name}: {money ? formatToman(p.value) : formatNumber(p.value)}
        </p>
      ))}
    </div>
  );
}

export function TrendChart({ data, money = true, name = "مقدار", height = 240, dateKey = "date", valueKey = "value" }:
  { data: any[]; money?: boolean; name?: string; height?: number; dateKey?: string; valueKey?: string }) {
  if (!data?.length || data.every((d) => !d[valueKey])) return <EmptyState title="هنوز داده‌ای برای نمودار ثبت نشده" />;
  return (
    <div style={{ height }} className="w-full" role="img" aria-label={`نمودار ${name}`}>
      <ResponsiveContainer>
        <AreaChart data={data} margin={{ top: 8, right: 4, left: 4, bottom: 0 }}>
          <defs>
            <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#1D4ED8" stopOpacity={0.22} />
              <stop offset="100%" stopColor="#1D4ED8" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
          <XAxis dataKey={dateKey} tickFormatter={(d) => (String(d).length === 10 ? jShort(d) : String(d))} tick={{ fontSize: 11, fill: "#64748B" }} reversed minTickGap={24} axisLine={false} tickLine={false} />
          <YAxis orientation="right" tickFormatter={(v) => (money ? formatCompactToman(v) : formatNumber(v))} tick={{ fontSize: 11, fill: "#64748B" }} width={72} axisLine={false} tickLine={false} />
          <Tooltip content={<TooltipBox money={money} labelFmt={(d: string) => (String(d).length === 10 ? jShort(d) : d)} />} />
          <Area type="monotone" dataKey={valueKey} name={name} stroke="#1D4ED8" strokeWidth={2} fill="url(#trendFill)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function BarList({ data, labelKey = "label", valueKey = "value", money = true, height = 260 }:
  { data: any[]; labelKey?: string; valueKey?: string; money?: boolean; height?: number }) {
  if (!data?.length) return <EmptyState title="داده‌ای موجود نیست" />;
  return (
    <div style={{ height }} className="w-full" role="img" aria-label="نمودار میله‌ای">
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 8, left: 8, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
          <XAxis type="number" reversed tickFormatter={(v) => (money ? formatCompactToman(v) : formatNumber(v))} tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
          <YAxis type="category" dataKey={labelKey} orientation="right" width={120} tick={{ fontSize: 11, fill: "#334155" }} axisLine={false} tickLine={false} />
          <Tooltip content={<TooltipBox money={money} />} cursor={{ fill: "#F1F5F9" }} />
          <Bar dataKey={valueKey} name="مقدار" radius={[4, 0, 0, 4]} fill="#1D4ED8" barSize={16} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Donut({ data, labelKey = "label", valueKey = "value", height = 220 }: { data: any[]; labelKey?: string; valueKey?: string; height?: number }) {
  const rows = (data ?? []).filter((d) => d[valueKey] > 0);
  if (!rows.length) return <EmptyState title="داده‌ای موجود نیست" />;
  const total = rows.reduce((s, r) => s + r[valueKey], 0);
  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row">
      <div style={{ height, width: height }} role="img" aria-label="نمودار دایره‌ای">
        <ResponsiveContainer>
          <PieChart>
            <Pie data={rows} dataKey={valueKey} nameKey={labelKey} innerRadius="62%" outerRadius="95%" paddingAngle={2} stroke="none">
              {rows.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
            </Pie>
            <Tooltip content={<TooltipBox money={false} />} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <ul className="w-full space-y-1.5 text-sm">
        {rows.map((r, i) => (
          <li key={r[labelKey]} className="flex items-center justify-between gap-3">
            <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: PALETTE[i % PALETTE.length] }} />{r[labelKey]}</span>
            <span className="tabular-nums text-muted-foreground">{formatNumber(r[valueKey])} ({formatNumber(Math.round((r[valueKey] * 100) / total))}٪)</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
