"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, Circle, TrendingDown } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ConceptText } from "@/components/ConceptText";
import { formatDateES, formatSigned } from "@/lib/api";
import type { TopRiskPayload } from "@/lib/types";

const TONE: Record<string, { badge: string; bar: string; text: string }> = {
  slate: {
    badge:
      "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200",
    bar: "#94A3B8",
    text: "text-slate-600 dark:text-slate-400",
  },
  teal: {
    badge:
      "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300",
    bar: "#0D9488",
    text: "text-teal-700 dark:text-teal-300",
  },
  amber: {
    badge:
      "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300",
    bar: "#D97706",
    text: "text-amber-800 dark:text-amber-300",
  },
  red: {
    badge:
      "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300",
    bar: "#DC2626",
    text: "text-red-700 dark:text-red-300",
  },
};

function pct(v: number | null | undefined, digits = 0): string {
  return v === null || v === undefined ? "N/D" : `${v.toFixed(digits)}%`;
}

function fmtLead(sessions: number | null | undefined): string {
  if (sessions === null || sessions === undefined) return "Sin aviso";
  if (sessions < 0) return `${Math.abs(sessions)} ses. antes`;
  if (sessions === 0) return "En el pico (0s)";
  return `+${sessions} ses. tras pico`;
}

export function TopRiskPanel({ data }: { data: TopRiskPayload }) {
  const [realTopsOpen, setRealTopsOpen] = useState(false);

  const tone = TONE[data.level_tone] ?? TONE.slate;
  const score = data.score ?? 0;
  const counted = data.checklist.filter((c) => !c.informative);
  const informative = data.checklist.filter((c) => c.informative);
  const volInfo = informative.filter((c) => c.group !== "macro_brake");
  const macroBrakes = informative.filter((c) => c.group === "macro_brake");
  const brakesActive = data.macro_brakes_active ?? macroBrakes.filter((c) => c.triggered).length;
  const brakesTotal = data.macro_brakes_total ?? macroBrakes.length;
  const bt = data.backtest;
  const rt = data.real_tops_backtest;

  return (
    <div
      id="top-risk-panel"
      className="mt-4 scroll-mt-24 sm:scroll-mt-28 rounded-2xl border border-slate-200 bg-slate-50/70 p-3.5 sm:p-4 dark:border-slate-800 dark:bg-slate-950/50"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-3xl">
          <div className="flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.08em] text-blue-700 uppercase dark:text-blue-400">
            <TrendingDown className="h-3.5 w-3.5" /> Riesgo de techo tecnológico · mercado
          </div>
          <h3 className="mt-0.5 text-[14.5px] font-bold text-slate-900 dark:text-slate-50">
            <ConceptText text="Top Risk Score" showIcon /> · amplitud, volatilidad y confirmación
          </h3>
          <p className="mt-1 text-[12px] leading-snug text-slate-600 dark:text-slate-300">
            <ConceptText text={data.text} />
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <div className="text-right">
            <div
              id="top-risk-score"
              className="text-[30px] leading-none font-extrabold tabular-nums text-slate-900 dark:text-slate-50"
            >
              {data.score !== null ? data.score.toFixed(0) : "N/D"}
              <span className="text-[13px] font-semibold text-slate-400 dark:text-slate-500">
                {" "}
                / 100
              </span>
            </div>
            <div className="mt-1 text-[10.5px] text-slate-500 tabular-nums dark:text-slate-400">
              Δ 1S {formatSigned(data.delta_1w, "", 0)} pts
            </div>
          </div>
          <span
            id="top-risk-level"
            className={`rounded-lg border px-2.5 py-1 text-xs font-bold ${tone.badge}`}
          >
            {data.level_label}
          </span>
        </div>
      </div>

      {/* Escala */}
      <div className="mt-3">
        <div className="relative h-2.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
          {data.levels.map((lv, i) => {
            const next = data.levels[i + 1]?.min ?? 100;
            return (
              <div
                key={lv.key}
                className="absolute top-0 h-full opacity-35"
                style={{
                  left: `${lv.min}%`,
                  width: `${next - lv.min}%`,
                  background: (TONE[lv.tone] ?? TONE.slate).bar,
                }}
              />
            );
          })}
          <div
            className="absolute top-0 h-full w-1 -translate-x-1/2 rounded bg-slate-900 dark:bg-blue-400"
            style={{ left: `${Math.min(99.5, Math.max(0.5, score))}%` }}
          />
        </div>
        <div className="mt-1 flex flex-wrap justify-between gap-x-2 gap-y-0.5 text-[10px] text-slate-500 tabular-nums dark:text-slate-400">
          {data.levels.map((lv) => (
            <span key={lv.key} style={{ marginLeft: lv.min === 0 ? 0 : undefined }}>
              {lv.label} {lv.min > 0 ? `≥ ${lv.min}` : ""}
            </span>
          ))}
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5 text-[10.5px]">
          <span
            className={`rounded-full border px-2 py-0.5 font-bold ${
              data.gate_active
                ? "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
                : "border-slate-200 bg-white text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400"
            }`}
          >
            Puerta macro por Top Risk (≥ {data.gate_threshold}):{" "}
            {data.gate_active ? "activa" : "inactiva"}
          </span>
          <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 font-semibold text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
            Fase: {data.phase === "correction" ? "corrección" : "tendencia alcista"}
            {data.qqq_dd_pct !== null
              ? ` · QQQ ${formatSigned(data.qqq_dd_pct, "%", 1)} vs máx. 52S`
              : ""}
          </span>
          <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 font-semibold text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
            Relevancia ×{data.relevance_factor?.toFixed(2) ?? "N/D"}
            {data.heat_peak !== null ? ` · calor máx. 3M ${data.heat_peak.toFixed(0)}` : ""}
          </span>
          {brakesTotal > 0 && (
            <span
              className={`rounded-full border px-2 py-0.5 font-bold ${
                brakesActive >= 2
                  ? "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
                  : "border-slate-200 bg-white text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
              }`}
            >
              Frenos macro/crédito: {brakesActive}/{brakesTotal} (peso 0%)
            </span>
          )}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
        {/* Componentes */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
            Componentes del score
          </div>
          <div className="mt-2 space-y-2">
            {data.components.map((c) => (
              <div key={c.key} className="text-[11.5px]">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900 dark:text-slate-100">
                    {c.label}{" "}
                    <span className="font-normal text-slate-400 dark:text-slate-500">
                      ({Math.round(c.weight * 100)}%)
                    </span>
                  </span>
                  <span className="font-bold tabular-nums text-slate-900 dark:text-slate-100">
                    {c.score !== null ? c.score.toFixed(0) : "N/D"}
                  </span>
                </div>
                <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className="h-full rounded-full bg-blue-600 dark:bg-blue-500"
                    style={{ width: `${Math.min(100, Math.max(0, c.score ?? 0))}%` }}
                  />
                </div>
                <div className="mt-0.5 text-[10.5px] text-slate-500 dark:text-slate-400">
                  {c.reading}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Checklist de mercado */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between gap-2">
            <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
              Checklist de techo de mercado
            </div>
            <span
              id="top-risk-triggered"
              className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-bold tabular-nums text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              {data.triggered} de {data.total} señales
            </span>
          </div>
          <ul className="mt-2 space-y-1.5 text-[12px] text-slate-800 dark:text-slate-200">
            {counted.map((c) => (
              <li key={c.key} className="flex items-start gap-2">
                {c.triggered ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-red-600 dark:text-red-400" />
                ) : (
                  <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300 dark:text-slate-600" />
                )}
                <span>
                  <span className="font-semibold">{c.label}</span>
                  <span className="block text-[10.5px] text-slate-500 dark:text-slate-400">
                    {c.reading}
                  </span>
                </span>
              </li>
            ))}
          </ul>
          {volInfo.length > 0 && (
            <ul className="mt-2 space-y-1 border-t border-dashed border-slate-200 pt-2 text-[11.5px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
              {volInfo.map((c) => (
                <li key={c.key} className="flex items-start gap-2">
                  {c.triggered ? (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                  ) : (
                    <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-700" />
                  )}
                  <span>
                    {c.label}
                    <span className="block text-[10.5px]">{c.reading}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
          {macroBrakes.length > 0 && (
            <div className="mt-2.5 border-t border-dashed border-slate-200 pt-2 dark:border-slate-800">
              <div className="flex items-center justify-between gap-2 text-[10px] font-bold tracking-[0.05em] text-slate-600 uppercase dark:text-slate-400">
                <span>Frenos de crédito, tipos, liquidez y ciclo</span>
                <span className="tabular-nums text-slate-500 dark:text-slate-400">
                  {brakesActive}/{brakesTotal} · peso 0%
                </span>
              </div>
              <ul className="mt-1.5 space-y-1 text-[11.5px] text-slate-600 dark:text-slate-300">
                {macroBrakes.map((c) => (
                  <li key={c.key} className="flex items-start gap-2">
                    {c.triggered ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                    ) : (
                      <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-700" />
                    )}
                    <span>
                      <span
                        className={
                          c.triggered
                            ? "font-semibold text-amber-800 dark:text-amber-300"
                            : ""
                        }
                      >
                        {c.label.replace(" (informativo)", "")}
                      </span>
                      <span className="block text-[10.5px] text-slate-500 dark:text-slate-400">
                        {c.reading}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
        {/* Serie histórica */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
            Evolución 5 años · Top Risk vs QQQ
          </div>
          <div className="mt-2 h-[170px]" id="top-risk-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data.series} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
                <CartesianGrid stroke="#E2E8F0" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 10, fill: "#94A3B8" }}
                  tickFormatter={(v: string) => v.slice(0, 7)}
                  minTickGap={42}
                />
                <YAxis yAxisId="r" domain={[0, 100]} tick={{ fontSize: 10, fill: "#94A3B8" }} />
                <YAxis yAxisId="q" orientation="right" hide domain={["auto", "auto"]} />
                <Tooltip
                  wrapperStyle={{ zIndex: 25, pointerEvents: "none" }}
                  content={({ active, label, payload }) => {
                    if (!active || !payload || payload.length === 0) return null;
                    const pt = payload[0]?.payload as
                      | {
                          top_risk?: number | null;
                          qqq?: number | null;
                          breadth?: number | null;
                        }
                      | undefined;
                    if (!pt) return null;
                    return (
                      <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
                        <div className="font-semibold text-slate-900 dark:text-slate-100">
                          {formatDateES(String(label ?? ""))}
                        </div>
                        <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                          <span className="text-slate-500 dark:text-slate-400">Top Risk</span>
                          <span className="font-bold text-blue-600 dark:text-blue-400">
                            {pt.top_risk != null ? `${pt.top_risk.toFixed(0)} / 100` : "N/D"}
                          </span>
                        </div>
                        <div className="flex items-center justify-between gap-4 tabular-nums">
                          <span className="text-slate-500 dark:text-slate-400">QQQ</span>
                          <span className="font-semibold text-slate-900 dark:text-slate-100">
                            {pt.qqq != null ? `$${pt.qqq.toFixed(2)}` : "N/D"}
                          </span>
                        </div>
                        {pt.breadth != null && (
                          <div className="flex items-center justify-between gap-4 tabular-nums">
                            <span className="text-slate-500 dark:text-slate-400">
                              Amplitud &gt; SMA50
                            </span>
                            <span className="font-medium text-slate-700 dark:text-slate-300">
                              {pt.breadth.toFixed(0)}%
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  }}
                />
                {data.levels
                  .filter((l) => l.min > 0)
                  .map((l) => (
                    <ReferenceLine
                      key={l.key}
                      yAxisId="r"
                      y={l.min}
                      stroke={(TONE[l.tone] ?? TONE.slate).bar}
                      strokeDasharray="3 3"
                      strokeOpacity={0.6}
                    />
                  ))}
                <Line
                  yAxisId="q"
                  type="monotone"
                  dataKey="qqq"
                  name="QQQ"
                  stroke="#94A3B8"
                  strokeWidth={1.4}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="r"
                  type="monotone"
                  dataKey="top_risk"
                  name="Top Risk"
                  stroke="#2563EB"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Backtest */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
            Backtest {bt.reference} cerca de máximos{bt.since ? ` · desde ${bt.since.slice(0, 4)}` : ""}
          </div>
          <div className="mt-2 overflow-x-auto">
            <table id="top-risk-backtest" className="w-full min-w-[420px] text-[11.5px] tabular-nums">
              <thead>
                <tr className="text-left text-[10px] text-slate-500 uppercase dark:text-slate-400">
                  <th className="py-1 pr-2">Top Risk</th>
                  <th className="py-1 pr-2 text-right">Días</th>
                  <th className="py-1 pr-2 text-right">Caída máx. 3M</th>
                  <th className="py-1 pr-2 text-right">Rent. 3M</th>
                  <th className="py-1 text-right">P(caída ≥ 10%)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                <tr className="text-slate-500 dark:text-slate-400">
                  <td className="py-1 pr-2">Referencia (todos)</td>
                  <td className="py-1 pr-2 text-right">{bt.days}</td>
                  <td className="py-1 pr-2 text-right">{pct(bt.baseline_avg_dd_3m_pct, 1)}</td>
                  <td className="py-1 pr-2 text-right">{pct(bt.baseline_avg_ret_3m_pct, 1)}</td>
                  <td className="py-1 text-right">{pct(bt.baseline_prob_dd10_pct)}</td>
                </tr>
                {bt.by_level.map((r) => (
                  <tr key={r.threshold} className="text-slate-800 dark:text-slate-200">
                    <td className="py-1 pr-2 font-semibold">{r.label}</td>
                    <td className="py-1 pr-2 text-right">{r.days}</td>
                    <td className="py-1 pr-2 text-right font-semibold text-red-700 dark:text-red-400">
                      {pct(r.avg_dd_3m_pct, 1)}
                    </td>
                    <td className="py-1 pr-2 text-right">{pct(r.avg_ret_3m_pct, 1)}</td>
                    <td className="py-1 text-right font-bold">{pct(r.prob_dd10_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Backtest de techos reales (desplegable con resumen y descripción visible antes de desplegar) */}
      {rt && rt.peaks.length > 0 && (
        <div className="mt-3 rounded-xl border border-slate-200/80 bg-white dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setRealTopsOpen((v) => !v)}
            aria-expanded={realTopsOpen}
            className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-2.5 p-3.5 text-left transition hover:bg-slate-50/80 dark:hover:bg-slate-800/50"
          >
            <div className="min-w-0 flex-1">
              <div className="text-[11px] font-bold tracking-[0.06em] text-slate-800 uppercase dark:text-slate-200">
                Backtest de techos tecnológicos reales ({rt.reference} · caídas ≥{" "}
                {Math.abs(rt.min_drawdown_pct).toFixed(0)}%)
              </div>
              <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                Estudio evento a evento: con cuántas sesiones avisó Top Risk ≥ {data.gate_threshold}, caída evitada y falsas alarmas.
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5 text-[10.5px] tabular-nums">
                <span className="rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 font-bold text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300">
                  Detectados: {rt.summary.detected_peaks}/{rt.summary.total_peaks} (
                  {pct(rt.summary.detection_rate_pct)})
                </span>
                <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  Mediana aviso: {fmtLead(rt.summary.median_lead_sessions)}
                </span>
                <span className="rounded-md border border-red-200 bg-red-50 px-2 py-0.5 font-bold text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300">
                  Caída tras señal: {pct(rt.summary.avg_avoided_dd_pct, 1)}
                </span>
                <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-bold text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300">
                  Precisión: {rt.summary.true_warnings}/{rt.summary.warning_episodes} (
                  {pct(rt.summary.precision_pct)})
                  {rt.summary.false_alarms > 0 && rt.summary.false_alarm_opp_cost_3m_pct !== null
                    ? ` · coste falsa alarma 3M ${formatSigned(
                        rt.summary.false_alarm_opp_cost_3m_pct,
                        "%",
                        1
                      )}`
                    : ""}
                </span>
              </div>
            </div>
            <span
              className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                realTopsOpen
                  ? "border border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/70 dark:text-blue-300"
                  : "border border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              }`}
            >
              {realTopsOpen ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Minimizar
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Ver {rt.peaks.length} techos
                </>
              )}
            </span>
          </button>

          {realTopsOpen && (
            <div className="overflow-x-auto border-t border-slate-200/80 p-3.5 dark:border-slate-800">
              <table
                id="real-tops-backtest"
                className="w-full min-w-[660px] text-[11.5px] tabular-nums"
              >
                <thead>
                  <tr className="text-left text-[10px] text-slate-500 uppercase dark:text-slate-400">
                    <th className="py-1 pr-2">Techo ({rt.reference})</th>
                    <th className="py-1 pr-2 text-right">Desplome hasta suelo</th>
                    <th className="py-1 pr-2 text-right">Top Risk máx.</th>
                    <th className="py-1 pr-2 text-right">Aviso ≥ {data.gate_threshold}</th>
                    <th className="py-1 pr-2 text-right">QQQ al avisar</th>
                    <th className="py-1 pr-2 text-right">Caída restante evitada</th>
                    <th className="py-1 pr-2 text-right">Cesta en recorte</th>
                    <th className="py-1 text-right">Frenos macro</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {rt.peaks.map((pk) => (
                    <tr key={pk.peak_date} className="text-slate-800 dark:text-slate-200">
                      <td className="py-1.5 pr-2 font-semibold text-slate-900 dark:text-slate-100">
                        {formatDateES(pk.peak_date)}
                        {pk.peak_price !== null ? (
                          <span className="ml-1 font-normal text-slate-500 dark:text-slate-400">
                            (${pk.peak_price.toFixed(0)})
                          </span>
                        ) : null}
                      </td>
                      <td className="py-1.5 pr-2 text-right font-bold text-red-700 dark:text-red-400">
                        {formatSigned(pk.max_dd_pct, "%", 1)}
                        <span className="ml-1 font-normal text-[10.5px] text-slate-500 dark:text-slate-400">
                          ({pk.sessions_to_trough}s)
                        </span>
                      </td>
                      <td className="py-1.5 pr-2 text-right font-bold text-blue-700 dark:text-blue-400">
                        {pk.max_top_risk_window !== null ? pk.max_top_risk_window.toFixed(0) : "N/D"}
                        {pk.top_risk_at_peak !== null ? (
                          <span className="ml-1 font-normal text-[10.5px] text-slate-500 dark:text-slate-400">
                            (pico {pk.top_risk_at_peak.toFixed(0)})
                          </span>
                        ) : null}
                      </td>
                      <td className="py-1.5 pr-2 text-right">
                        {pk.detected ? (
                          <span className="font-semibold text-slate-900 dark:text-slate-100">
                            {fmtLead(pk.lead_sessions)}
                          </span>
                        ) : pk.prewarned ? (
                          <span className="text-amber-700 dark:text-amber-300">
                            Pre-aviso ≥35 ({fmtLead(pk.prewarn_lead_sessions)})
                          </span>
                        ) : (
                          <span className="text-slate-400 dark:text-slate-500">No detectado</span>
                        )}
                      </td>
                      <td className="py-1.5 pr-2 text-right text-slate-600 dark:text-slate-300">
                        {pk.qqq_change_at_signal_pct !== null
                          ? formatSigned(pk.qqq_change_at_signal_pct, "%", 1)
                          : "—"}
                      </td>
                      <td className="py-1.5 pr-2 text-right font-semibold text-emerald-700 dark:text-emerald-400">
                        {pk.avoided_dd_pct !== null
                          ? formatSigned(pk.avoided_dd_pct, "%", 1)
                          : "—"}
                      </td>
                      <td className="py-1.5 pr-2 text-right">
                        {pk.assets_in_trim_pct !== null
                          ? `${pk.assets_in_trim_pct.toFixed(0)}%`
                          : "N/D"}
                      </td>
                      <td className="py-1.5 text-right text-slate-500 dark:text-slate-400">
                        {pk.macro_brakes_active}/4
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

