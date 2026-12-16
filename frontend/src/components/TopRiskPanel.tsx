"use client";

import { CheckCircle2, Circle, Info, TrendingDown } from "lucide-react";
import { CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDateES, formatSigned } from "@/lib/api";
import type { TopRiskPayload } from "@/lib/types";

const TONE: Record<string, { badge: string; bar: string; text: string }> = {
  slate: { badge: "border-[#E5E7EB] bg-[#F3F4F6] text-[#374151]", bar: "#94A3B8", text: "text-[#475569]" },
  teal: { badge: "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59]", bar: "#0D9488", text: "text-[#115E59]" },
  amber: { badge: "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]", bar: "#D97706", text: "text-[#92400E]" },
  red: { badge: "border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]", bar: "#DC2626", text: "text-[#991B1B]" },
};

function pct(v: number | null | undefined, digits = 0): string {
  return v === null || v === undefined ? "N/D" : `${v.toFixed(digits)}%`;
}

export function TopRiskPanel({ data }: { data: TopRiskPayload }) {
  const tone = TONE[data.level_tone] ?? TONE.slate;
  const score = data.score ?? 0;
  const counted = data.checklist.filter((c) => !c.informative);
  const informative = data.checklist.filter((c) => c.informative);
  const bt = data.backtest;

  return (
    <div id="top-risk-panel" className="mt-4 rounded-2xl border border-[#DDD6FE] bg-gradient-to-br from-[#FAF5FF] via-white to-white p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-3xl">
          <div className="flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.08em] text-[#7C3AED] uppercase">
            <TrendingDown className="h-3.5 w-3.5" /> Riesgo de techo tecnológico · mercado
          </div>
          <h3 className="mt-0.5 text-[14.5px] font-bold text-[#1E1B4B]">Top Risk Score · amplitud, volatilidad y confirmación</h3>
          <p className="mt-1 text-[12px] leading-snug text-[#334155]">{data.text}</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="text-right">
            <div id="top-risk-score" className="text-[30px] leading-none font-extrabold tabular-nums text-[#111827]">
              {data.score !== null ? data.score.toFixed(0) : "N/D"}
              <span className="text-[13px] font-semibold text-[#94A3B8]"> / 100</span>
            </div>
            <div className="mt-1 text-[10.5px] text-[#64748B] tabular-nums">Δ 1S {formatSigned(data.delta_1w, "", 0)} pts</div>
          </div>
          <span id="top-risk-level" className={`rounded-lg border px-2.5 py-1 text-xs font-bold ${tone.badge}`}>
            {data.level_label}
          </span>
        </div>
      </div>

      {/* Escala */}
      <div className="mt-3">
        <div className="relative h-2.5 overflow-hidden rounded-full bg-[#F1F5F9]">
          {data.levels.map((lv, i) => {
            const next = data.levels[i + 1]?.min ?? 100;
            return (
              <div
                key={lv.key}
                className="absolute top-0 h-full opacity-30"
                style={{ left: `${lv.min}%`, width: `${next - lv.min}%`, background: (TONE[lv.tone] ?? TONE.slate).bar }}
              />
            );
          })}
          <div className="absolute top-0 h-full w-1 -translate-x-1/2 rounded bg-[#111827]" style={{ left: `${Math.min(99.5, Math.max(0.5, score))}%` }} />
        </div>
        <div className="mt-1 flex justify-between text-[10px] text-[#64748B] tabular-nums">
          {data.levels.map((lv) => (
            <span key={lv.key} style={{ marginLeft: lv.min === 0 ? 0 : undefined }}>
              {lv.label} {lv.min > 0 ? `≥ ${lv.min}` : ""}
            </span>
          ))}
        </div>
        <div className="mt-1.5 flex flex-wrap gap-1.5 text-[10.5px]">
          <span className={`rounded-full border px-2 py-0.5 font-bold ${data.gate_active ? "border-[#FED7AA] bg-[#FFF7ED] text-[#9A3412]" : "border-[#E5E7EB] bg-[#F8FAFC] text-[#64748B]"}`}>
            Puerta macro por Top Risk (≥ {data.gate_threshold}): {data.gate_active ? "activa" : "inactiva"}
          </span>
          <span className="rounded-full border border-[#E5E7EB] bg-[#F8FAFC] px-2 py-0.5 font-bold text-[#64748B]">
            Fase: {data.phase === "correction" ? "corrección" : "tendencia alcista"}
            {data.qqq_dd_pct !== null ? ` · QQQ ${formatSigned(data.qqq_dd_pct, "%", 1)} vs máx. 52S` : ""}
          </span>
          <span className="rounded-full border border-[#E5E7EB] bg-[#F8FAFC] px-2 py-0.5 font-bold text-[#64748B]">
            Relevancia ×{data.relevance_factor?.toFixed(2) ?? "N/D"}
          </span>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
        {/* Componentes */}
        <div className="rounded-xl border border-[#EDF0F3] bg-white p-3.5">
          <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">Componentes del score</div>
          <div className="mt-2 space-y-2">
            {data.components.map((c) => (
              <div key={c.key} className="text-[11.5px]">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#111827]">
                    {c.label} <span className="font-normal text-[#94A3B8]">({Math.round(c.weight * 100)}%)</span>
                  </span>
                  <span className="font-bold tabular-nums text-[#111827]">{c.score !== null ? c.score.toFixed(0) : "N/D"}</span>
                </div>
                <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-[#F1F5F9]">
                  <div className="h-full rounded-full bg-[#7C3AED]" style={{ width: `${Math.min(100, Math.max(0, c.score ?? 0))}%` }} />
                </div>
                <div className="mt-0.5 text-[10.5px] text-[#64748B]">{c.reading}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Checklist de mercado */}
        <div className="rounded-xl border border-[#EDF0F3] bg-white p-3.5">
          <div className="flex items-center justify-between gap-2">
            <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">Checklist de techo de mercado</div>
            <span id="top-risk-triggered" className="rounded-md bg-[#F8FAFC] px-2 py-0.5 text-[11px] font-bold tabular-nums text-[#475569] ring-1 ring-[#E2E8F0]">
              {data.triggered} de {data.total} señales
            </span>
          </div>
          <ul className="mt-2 space-y-1.5 text-[12px]">
            {counted.map((c) => (
              <li key={c.key} className="flex items-start gap-2">
                {c.triggered ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" /> : <Circle className="mt-0.5 h-4 w-4 shrink-0 text-[#CBD5E1]" />}
                <span>
                  <span className="font-semibold">{c.label}</span>
                  <span className="block text-[10.5px] text-[#64748B]">{c.reading}</span>
                </span>
              </li>
            ))}
          </ul>
          {informative.length > 0 && (
            <ul className="mt-2 space-y-1 border-t border-dashed border-[#E2E8F0] pt-2 text-[11.5px] text-[#64748B]">
              {informative.map((c) => (
                <li key={c.key} className="flex items-start gap-2">
                  {c.triggered ? <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D97706]" /> : <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#E2E8F0]" />}
                  <span>
                    {c.label}
                    <span className="block text-[10.5px]">{c.reading}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
        {/* Serie histórica */}
        <div className="rounded-xl border border-[#EDF0F3] bg-white p-3.5">
          <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">Evolución 5 años · Top Risk vs QQQ</div>
          <div className="mt-2 h-[170px]" id="top-risk-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data.series} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
                <CartesianGrid stroke="#F1F5F9" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#94A3B8" }} tickFormatter={(v: string) => v.slice(0, 7)} minTickGap={42} />
                <YAxis yAxisId="r" domain={[0, 100]} tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis yAxisId="q" orientation="right" hide domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{ fontSize: 11, borderRadius: 8 }}
                  labelFormatter={(v) => formatDateES(String(v))}
                  formatter={(v, n) => [typeof v === "number" ? v.toFixed(n === "QQQ" ? 0 : 0) : String(v), String(n)]}
                />
                {data.levels
                  .filter((l) => l.min > 0)
                  .map((l) => (
                    <ReferenceLine key={l.key} yAxisId="r" y={l.min} stroke={(TONE[l.tone] ?? TONE.slate).bar} strokeDasharray="3 3" strokeOpacity={0.6} />
                  ))}
                <Line yAxisId="q" type="monotone" dataKey="qqq" name="QQQ" stroke="#CBD5E1" strokeWidth={1.5} dot={false} isAnimationActive={false} />
                <Line yAxisId="r" type="monotone" dataKey="top_risk" name="Top Risk" stroke="#7C3AED" strokeWidth={2} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Backtest */}
        <div className="rounded-xl border border-[#EDF0F3] bg-white p-3.5">
          <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">
            Backtest {bt.reference} con el índice cerca de máximos{bt.since ? ` · desde ${bt.since.slice(0, 4)}` : ""}
          </div>
          <table id="top-risk-backtest" className="mt-2 w-full text-[11.5px] tabular-nums">
            <thead>
              <tr className="text-left text-[10px] text-[#64748B] uppercase">
                <th className="py-1 pr-2">Top Risk</th>
                <th className="py-1 pr-2 text-right">Días</th>
                <th className="py-1 pr-2 text-right">Caída máx. 3M</th>
                <th className="py-1 pr-2 text-right">Rent. 3M</th>
                <th className="py-1 text-right">P(caída ≥ 10%)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              <tr className="text-[#64748B]">
                <td className="py-1 pr-2">Referencia (todos)</td>
                <td className="py-1 pr-2 text-right">{bt.days}</td>
                <td className="py-1 pr-2 text-right">{pct(bt.baseline_avg_dd_3m_pct, 1)}</td>
                <td className="py-1 pr-2 text-right">{pct(bt.baseline_avg_ret_3m_pct, 1)}</td>
                <td className="py-1 text-right">{pct(bt.baseline_prob_dd10_pct)}</td>
              </tr>
              {bt.by_level.map((r) => (
                <tr key={r.threshold}>
                  <td className="py-1 pr-2 font-semibold">{r.label}</td>
                  <td className="py-1 pr-2 text-right">{r.days}</td>
                  <td className="py-1 pr-2 text-right font-semibold text-[#B91C1C]">{pct(r.avg_dd_3m_pct, 1)}</td>
                  <td className="py-1 pr-2 text-right">{pct(r.avg_ret_3m_pct, 1)}</td>
                  <td className="py-1 text-right font-bold">{pct(r.prob_dd10_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 flex items-start gap-1.5 text-[10.5px] leading-snug text-[#64748B]">
            <Info className="mt-0.5 h-3 w-3 shrink-0" />
            {data.methodology}
          </p>
        </div>
      </div>
    </div>
  );
}
