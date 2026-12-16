"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CollapsibleLegend } from "@/components/CollapsibleLegend";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES, formatSigned } from "@/lib/api";
import type { BacktestPayload } from "@/lib/types";

interface BacktestPanelProps {
  data: BacktestPayload | null;
  ticker: "QQQ" | "SMH" | "SPY";
  loading: boolean;
  onSelectTicker: (ticker: "QQQ" | "SMH" | "SPY") => void;
}

const TICKERS: Array<{ id: "QQQ" | "SMH" | "SPY"; label: string }> = [
  { id: "QQQ", label: "QQQ · Nasdaq 100" },
  { id: "SMH", label: "SMH · Semiconductores" },
  { id: "SPY", label: "SPY · S&P 500" },
];

function SignalDot({
  cx,
  cy,
  fill,
  r = 3.3,
  payload,
  field,
}: {
  cx?: number;
  cy?: number;
  fill: string;
  r?: number;
  payload?: Record<string, unknown>;
  field: "red_marker" | "amber_marker" | "green_marker";
}) {
  const val = payload ? payload[field] : null;
  if (
    val === null ||
    val === undefined ||
    cx === undefined ||
    cy === undefined ||
    Number.isNaN(cx) ||
    Number.isNaN(cy)
  ) {
    return null;
  }
  return (
    <circle
      cx={cx}
      cy={cy}
      r={r}
      fill={fill}
      stroke="#FFFFFF"
      strokeWidth={0.9}
    />
  );
}

function fmtEpisodes(n: number): string {
  return n === 1 ? "1 episodio" : `${n} episodios`;
}

export function BacktestPanel({
  data,
  ticker,
  loading,
  onSelectTicker,
}: BacktestPanelProps) {
  const [logScale, setLogScale] = useState(true);
  const [showEpisodes, setShowEpisodes] = useState(false);
  const [epFilter, setEpFilter] = useState<"all" | "green" | "red" | "amber">("all");
  const series = data?.series ?? [];
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "5A", "Todo"], "Todo");

  const capMax = data?.thresholds?.capitulation_max ?? 25;
  const euphMin = data?.thresholds?.euphoria_min ?? 76;
  const allEpisodes = data?.episodes ?? [];
  const filteredEpisodes =
    epFilter === "all" ? allEpisodes : allEpisodes.filter((e) => e.type === epFilter);

  return (
    <section
      id="backtest-section"
      className="scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 className="text-[19px] font-bold tracking-[-0.02em] text-slate-900 dark:text-slate-50">
              Backtest Histórico (10 años) · Señales Macro vs. {ticker}
            </h2>
            <span className="text-[12px] text-slate-500 dark:text-slate-400">
              cálculo causal (sin look-ahead) · rojo = Euforia confirmada (giro) · ámbar = Alerta Tech (valoración/extensión) · verde = Capitulación/suelo confirmado
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            className="inline-flex rounded-xl border border-slate-200 bg-slate-100/80 p-0.5 dark:border-slate-700 dark:bg-slate-950"
            role="group"
            aria-label="Selector de activo para backtest"
          >
            {TICKERS.map((item) => (
              <button
                key={item.id}
                id={`btn-backtest-${item.id.toLowerCase()}`}
                type="button"
                onClick={() => onSelectTicker(item.id)}
                className={`cursor-pointer rounded-lg px-3 py-1 text-xs font-semibold transition ${
                  ticker === item.id
                    ? "bg-white text-slate-900 shadow-2xs dark:bg-slate-800 dark:text-slate-50"
                    : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <button
            id="btn-backtest-scale"
            type="button"
            onClick={() => setLogScale((v) => !v)}
            className="cursor-pointer rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            Escala: {logScale ? "Log" : "Lineal"}
          </button>
        </div>
      </div>

      {/* Tarjetas de estadísticas descriptivas de señales */}
      {data && (
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/60 px-4 py-3 dark:border-emerald-900/60 dark:bg-emerald-950/35">
            <div className="text-[11px] font-bold text-emerald-700 dark:text-emerald-400">
              Compras Confirmadas (&lt; {capMax} + giro / V)
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {fmtEpisodes(data.stats.green_zone.episodes)}
              <span className="ml-1.5 text-xs font-normal text-slate-500 dark:text-slate-400">
                ({data.stats.green_zone.days} ses.)
              </span>
            </div>
            <div className="mt-1 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              +3M: <strong>{formatSigned(data.stats.green_zone.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.green_zone.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.green_zone.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              Pos. 6M/1A:{" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {data.stats.green_zone.hit_rate_6m_pct != null
                  ? `${data.stats.green_zone.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.green_zone.hit_rate_1y_pct != null
                  ? `/${data.stats.green_zone.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-red-700 dark:text-red-400">
                {data.stats.green_zone.avg_max_dd_3m_pct != null
                  ? `${data.stats.green_zone.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>

          <div className="rounded-xl border border-red-200/80 bg-red-50/60 px-4 py-3 dark:border-red-900/60 dark:bg-red-950/35">
            <div className="text-[11px] font-bold text-red-700 dark:text-red-400">
              Euforia Confirmada (≥ {euphMin} + giro)
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {fmtEpisodes(data.stats.red_zone.episodes)}
              <span className="ml-1.5 text-xs font-normal text-slate-500 dark:text-slate-400">
                ({data.stats.red_zone.days} ses.)
              </span>
            </div>
            <div className="mt-1 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              +3M: <strong>{formatSigned(data.stats.red_zone.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.red_zone.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.red_zone.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              Pos. 6M/1A:{" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {data.stats.red_zone.hit_rate_6m_pct != null
                  ? `${data.stats.red_zone.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.red_zone.hit_rate_1y_pct != null
                  ? `/${data.stats.red_zone.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-red-700 dark:text-red-400">
                {data.stats.red_zone.avg_max_dd_3m_pct != null
                  ? `${data.stats.red_zone.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>

          <div className="rounded-xl border border-amber-200/80 bg-amber-50/60 px-4 py-3 dark:border-amber-900/60 dark:bg-amber-950/35">
            <div className="text-[11px] font-bold text-amber-800 dark:text-amber-300">
              Alerta Temprana Tech (Extensión / ERP)
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {fmtEpisodes(data.stats.tech_early_warning.episodes)}
              <span className="ml-1.5 text-xs font-normal text-slate-500 dark:text-slate-400">
                ({data.stats.tech_early_warning.days} ses.)
              </span>
            </div>
            <div className="mt-1 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              +3M: <strong>{formatSigned(data.stats.tech_early_warning.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.tech_early_warning.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.tech_early_warning.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              Pos. 6M/1A:{" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {data.stats.tech_early_warning.hit_rate_6m_pct != null
                  ? `${data.stats.tech_early_warning.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.tech_early_warning.hit_rate_1y_pct != null
                  ? `/${data.stats.tech_early_warning.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-red-700 dark:text-red-400">
                {data.stats.tech_early_warning.avg_max_dd_3m_pct != null
                  ? `${data.stats.tech_early_warning.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50/80 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/50">
            <div className="text-[11px] font-bold text-slate-600 dark:text-slate-400">
              Base Histórica ({ticker} · 10 años)
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {data.start_date.slice(0, 4)}–{data.end_date.slice(0, 4)}
            </div>
            <div className="mt-1 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              +3M: <strong>{formatSigned(data.stats.baseline.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.baseline.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.baseline.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              Pos. 6M/1A:{" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {data.stats.baseline.hit_rate_6m_pct != null
                  ? `${data.stats.baseline.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.baseline.hit_rate_1y_pct != null
                  ? `/${data.stats.baseline.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {data.stats.baseline.avg_max_dd_3m_pct != null
                  ? `${data.stats.baseline.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>
        </div>
      )}

      {/* Gráficos sincronizados con zoom interactivo */}
      {loading || !data ? (
        <div className="mt-5 flex h-[430px] items-center justify-center rounded-xl bg-slate-50 text-sm text-slate-500 dark:bg-slate-950/60 dark:text-slate-400">
          Cargando serie histórica de {ticker}...
        </div>
      ) : (
        <div className="mt-5">
          <ChartZoomToolbar
            presets={zoom.presets}
            activePreset={zoom.activePreset}
            isZoomed={zoom.isZoomed}
            rangeLabel={zoom.rangeLabel}
            onSelectPreset={zoom.selectPreset}
            onZoomIn={zoom.zoomIn}
            onZoomOut={zoom.zoomOut}
            onReset={zoom.resetZoom}
          />

          <div className="space-y-3 select-none">
            <div>
              <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-[12px] text-slate-500 dark:text-slate-400">
                <span>
                  Precio ajustado de{" "}
                  <strong className="text-slate-900 dark:text-slate-100">{ticker}</strong> (USD) con
                  marcadores de régimen extremo
                </span>
                <span className="flex flex-wrap items-center gap-3 text-[11px]">
                  <span className="inline-flex items-center gap-1 text-red-700 dark:text-red-400">
                    <span className="h-2 w-2 rounded-full bg-red-600" /> Euforia (≥ {euphMin})
                  </span>
                  <span className="inline-flex items-center gap-1 text-amber-700 dark:text-amber-400">
                    <span className="h-2 w-2 rounded-full bg-amber-600" /> Alerta Tech
                  </span>
                  <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                    <span className="h-2 w-2 rounded-full bg-emerald-600" /> Capitulación (&lt;{" "}
                    {capMax})
                  </span>
                </span>
              </div>

              <div className="h-[265px] w-full cursor-crosshair">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart
                    data={zoom.visibleData}
                    syncId="backtest-sync"
                    margin={{ top: 10, right: 18, left: 4, bottom: 0 }}
                    {...zoom.dragHandlers}
                  >
                    <CartesianGrid stroke="#EFEFEF" vertical={false} />
                    <XAxis
                      dataKey="date"
                      ticks={zoom.ticks}
                      tickFormatter={zoom.tickFormatter}
                      tick={{ fill: "#8B929E", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      width={52}
                      scale={logScale ? "log" : "linear"}
                      domain={["auto", "auto"]}
                      tick={{ fill: "#8B929E", fontSize: 11 }}
                      tickFormatter={(v) => `$${Number(v).toFixed(0)}`}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      content={({ active, label, payload }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        const pt = payload[0]?.payload as
                          | {
                              price?: number | null;
                              red_marker?: number | null;
                              amber_marker?: number | null;
                              green_marker?: number | null;
                              score?: number | null;
                            }
                          | undefined;
                        if (!pt || pt.price == null) return null;
                        return (
                          <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
                            <div className="font-semibold text-slate-900 dark:text-slate-100">
                              {formatDateES(String(label ?? ""))}
                            </div>
                            <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                              <span className="text-slate-500 dark:text-slate-400">{ticker}</span>
                              <span className="font-bold text-slate-900 dark:text-slate-100">
                                ${Number(pt.price).toFixed(2)}
                              </span>
                            </div>
                            {pt.score != null && (
                              <div className="flex items-center justify-between gap-4 tabular-nums">
                                <span className="text-slate-500 dark:text-slate-400">Score</span>
                                <span className="font-semibold text-blue-600 dark:text-blue-400">
                                  {Number(pt.score).toFixed(1)} / 100
                                </span>
                              </div>
                            )}
                            {pt.red_marker != null && (
                              <div className="mt-1 font-semibold text-red-700 dark:text-red-400">
                                ● Euforia (Score ≥ {euphMin})
                              </div>
                            )}
                            {pt.amber_marker != null && (
                              <div className="mt-1 font-semibold text-amber-700 dark:text-amber-400">
                                ● Alerta Tech (Táctica)
                              </div>
                            )}
                            {pt.green_marker != null && (
                              <div className="mt-1 font-semibold text-emerald-700 dark:text-emerald-400">
                                ● Capitulación (Score &lt; {capMax})
                              </div>
                            )}
                          </div>
                        );
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="price"
                      stroke="#1F2937"
                      strokeWidth={1.6}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Scatter
                      dataKey="amber_marker"
                      fill="#D97706"
                      shape={<SignalDot fill="#D97706" r={3.2} field="amber_marker" />}
                      isAnimationActive={false}
                    />
                    <Scatter
                      dataKey="red_marker"
                      fill="#DC2626"
                      shape={<SignalDot fill="#DC2626" r={4.0} field="red_marker" />}
                      isAnimationActive={false}
                    />
                    <Scatter
                      dataKey="green_marker"
                      fill="#16A34A"
                      shape={<SignalDot fill="#16A34A" r={4.0} field="green_marker" />}
                      isAnimationActive={false}
                    />
                    {zoom.refAreaLeft && zoom.refAreaRight && (
                      <ReferenceArea
                        x1={zoom.refAreaLeft}
                        x2={zoom.refAreaRight}
                        fill="#2563EB"
                        fillOpacity={0.14}
                      />
                    )}
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div>
              <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-[12px] text-slate-500 dark:text-slate-400">
                <span>MacroCompass Score compuesto (0–100) vs. Macro (70%) y Mercado (30%)</span>
                <span className="flex flex-wrap items-center gap-3 text-[11px]">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-blue-600" /> Compuesto
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 border-t border-dashed border-sky-500" /> Macro 70%
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 border-t border-dotted border-slate-400" /> Mercado 30%
                  </span>
                  <span className="text-red-700 dark:text-red-400">≥ {euphMin}</span>
                  <span className="text-emerald-700 dark:text-emerald-400">&lt; {capMax}</span>
                </span>
              </div>
              <div className="h-[205px] w-full cursor-crosshair">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={zoom.visibleData}
                    syncId="backtest-sync"
                    margin={{ top: 8, right: 18, left: 4, bottom: 0 }}
                    {...zoom.dragHandlers}
                  >
                    <CartesianGrid stroke="#EFEFEF" vertical={false} />
                    <ReferenceArea y1={euphMin} y2={100} fill="#DC2626" fillOpacity={0.085} />
                    <ReferenceArea y1={0} y2={capMax} fill="#16A34A" fillOpacity={0.095} />
                    <XAxis
                      dataKey="date"
                      ticks={zoom.ticks}
                      tickFormatter={zoom.tickFormatter}
                      tick={{ fill: "#8B929E", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      width={52}
                      domain={[0, 100]}
                      ticks={[0, capMax, 50, euphMin, 100]}
                      tick={{ fill: "#8B929E", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      labelFormatter={(l) => formatDateES(String(l))}
                      formatter={(value, name) => {
                        const labels: Record<string, string> = {
                          score: "MacroCompass Score",
                          macro_score: "Score Macro (70%)",
                          market_score: "Score Mercado (30%)",
                        };
                        return [`${Number(value).toFixed(1)} / 100`, labels[String(name)] || String(name)];
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="market_score"
                      stroke="#94A3B8"
                      strokeWidth={1.1}
                      strokeDasharray="2 3"
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="macro_score"
                      stroke="#0EA5E9"
                      strokeWidth={1.3}
                      strokeDasharray="4 3"
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="score"
                      stroke="#2563EB"
                      strokeWidth={1.9}
                      dot={false}
                      isAnimationActive={false}
                    />
                    {zoom.refAreaLeft && zoom.refAreaRight && (
                      <ReferenceArea
                        x1={zoom.refAreaLeft}
                        x2={zoom.refAreaRight}
                        fill="#2563EB"
                        fillOpacity={0.14}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Tabla desplegable de episodios históricos */}
          {allEpisodes.length > 0 && (
            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/50 dark:border-slate-800 dark:bg-slate-950/50">
              <button
                id="btn-toggle-episodes"
                type="button"
                onClick={() => setShowEpisodes((v) => !v)}
                aria-expanded={showEpisodes}
                className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-slate-100/70 dark:hover:bg-slate-800/60"
              >
                <div className="min-w-0 flex-1">
                  <div className="text-[12.5px] font-bold text-slate-900 dark:text-slate-100">
                    Episodios históricos detallados ({allEpisodes.length})
                  </div>
                  <p className="mt-0.5 text-[11.5px] text-slate-500 dark:text-slate-400">
                    Desglose fecha a fecha de cada señal en {ticker}: duración en sesiones, Max DD 3M y retorno posterior.
                  </p>
                </div>
                <span
                  className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                    showEpisodes
                      ? "border border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/70 dark:text-blue-300"
                      : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  }`}
                >
                  {showEpisodes ? (
                    <>
                      <ChevronUp className="h-3.5 w-3.5" />
                      Minimizar
                    </>
                  ) : (
                    <>
                      <ChevronDown className="h-3.5 w-3.5" />
                      Desplegar
                    </>
                  )}
                </span>
              </button>

              {showEpisodes && (
                <div className="border-t border-slate-200/80 px-4 py-3.5 dark:border-slate-800">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <div
                      className="inline-flex flex-wrap items-center gap-1.5"
                      role="group"
                      aria-label="Filtrar episodios históricos por tipo"
                    >
                      {(
                        [
                          { id: "all", label: `Todos (${allEpisodes.length})` },
                          {
                            id: "green",
                            label: `Capitulación (${allEpisodes.filter((e) => e.type === "green").length})`,
                          },
                          {
                            id: "red",
                            label: `Euforia (${allEpisodes.filter((e) => e.type === "red").length})`,
                          },
                          {
                            id: "amber",
                            label: `Alerta Tech (${allEpisodes.filter((e) => e.type === "amber").length})`,
                          },
                        ] as const
                      ).map((tab) => (
                        <button
                          key={tab.id}
                          type="button"
                          onClick={() => setEpFilter(tab.id)}
                          className={`cursor-pointer rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                            epFilter === tab.id
                              ? "bg-slate-900 text-white dark:bg-blue-600"
                              : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">
                      Del episodio más reciente al más antiguo
                    </span>
                  </div>

                  {filteredEpisodes.length === 0 ? (
                    <div className="rounded-lg bg-white px-3 py-4 text-center text-xs text-slate-500 dark:bg-slate-900 dark:text-slate-400">
                      No hay episodios registrados para este filtro en la ventana de 10 años.
                    </div>
                  ) : (
                    <div className="max-h-[340px] overflow-auto rounded-lg border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                      <table className="w-full min-w-[760px] border-collapse text-left text-[12px]">
                        <thead className="sticky top-0 bg-slate-50 text-[10.5px] font-semibold tracking-[0.04em] text-slate-500 uppercase dark:bg-slate-950 dark:text-slate-400">
                          <tr className="border-b border-slate-200 dark:border-slate-800">
                            <th className="px-3 py-2">Señal</th>
                            <th className="px-3 py-2">Inicio</th>
                            <th className="px-3 py-2">Fin</th>
                            <th className="px-3 py-2 text-right">Ses.</th>
                            <th className="px-3 py-2 text-right">Score</th>
                            <th className="px-3 py-2 text-right">Precio {ticker}</th>
                            <th className="px-3 py-2 text-right">Max DD 3M</th>
                            <th className="px-3 py-2 text-right">Ret. +3M</th>
                            <th className="px-3 py-2 text-right">Ret. +6M</th>
                            <th className="px-3 py-2 text-right">Ret. +1A</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                          {filteredEpisodes.map((ep) => {
                            const badgeCls =
                              ep.type === "green"
                                ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                                : ep.type === "red"
                                ? "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
                                : "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300";
                            return (
                              <tr
                                key={ep.id}
                                className="hover:bg-slate-50/80 dark:hover:bg-slate-800/50"
                              >
                                <td className="px-3 py-2">
                                  <span
                                    className={`inline-flex rounded-full border px-2 py-0.5 text-[10.5px] font-semibold ${badgeCls}`}
                                  >
                                    {ep.type_label}
                                  </span>
                                </td>
                                <td className="px-3 py-2 text-slate-900 dark:text-slate-100">
                                  {formatDateES(ep.start_date)}
                                </td>
                                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">
                                  {formatDateES(ep.end_date)}
                                </td>
                                <td className="px-3 py-2 text-right text-slate-600 dark:text-slate-300">
                                  {ep.sessions}
                                </td>
                                <td className="px-3 py-2 text-right font-semibold text-slate-900 dark:text-slate-100">
                                  {ep.entry_score !== null ? ep.entry_score.toFixed(1) : "—"}
                                </td>
                                <td className="px-3 py-2 text-right text-slate-700 dark:text-slate-200">
                                  {ep.entry_price !== null ? `$${ep.entry_price.toFixed(2)}` : "—"}
                                </td>
                                <td className="px-3 py-2 text-right font-semibold text-red-700 dark:text-red-400">
                                  {ep.max_dd_3m_pct !== null
                                    ? `${ep.max_dd_3m_pct.toFixed(1)}%`
                                    : "—"}
                                </td>
                                <td
                                  className={`px-3 py-2 text-right font-semibold ${
                                    ep.fwd_3m_pct === null
                                      ? "text-slate-400 dark:text-slate-500"
                                      : ep.fwd_3m_pct >= 0
                                      ? "text-emerald-700 dark:text-emerald-400"
                                      : "text-red-700 dark:text-red-400"
                                  }`}
                                >
                                  {ep.fwd_3m_pct !== null
                                    ? formatSigned(ep.fwd_3m_pct, "%", 1)
                                    : "En curso"}
                                </td>
                                <td
                                  className={`px-3 py-2 text-right font-semibold ${
                                    ep.fwd_6m_pct === null
                                      ? "text-slate-400 dark:text-slate-500"
                                      : ep.fwd_6m_pct >= 0
                                      ? "text-emerald-700 dark:text-emerald-400"
                                      : "text-red-700 dark:text-red-400"
                                  }`}
                                >
                                  {ep.fwd_6m_pct !== null
                                    ? formatSigned(ep.fwd_6m_pct, "%", 1)
                                    : "En curso"}
                                </td>
                                <td
                                  className={`px-3 py-2 text-right font-semibold ${
                                    ep.fwd_1y_pct === null || ep.fwd_1y_pct === undefined
                                      ? "text-slate-400 dark:text-slate-500"
                                      : ep.fwd_1y_pct >= 0
                                      ? "text-emerald-700 dark:text-emerald-400"
                                      : "text-red-700 dark:text-red-400"
                                  }`}
                                >
                                  {ep.fwd_1y_pct !== null && ep.fwd_1y_pct !== undefined
                                    ? formatSigned(ep.fwd_1y_pct, "%", 1)
                                    : "En curso"}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-3 text-[13px] leading-relaxed text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300">
            <strong className="font-semibold text-slate-900 dark:text-slate-100">
              Cómo leer el backtest:
            </strong>{" "}
            compara el comportamiento histórico de {ticker} con las señales generadas en tiempo real por el score 0–100 (70% Macro / 30% Mercado). Históricamente, las zonas de capitulación (&lt; {capMax}) han precedido retornos medios más altos a 3, 6 y 12 meses (+1A), mientras que las zonas de euforia (≥ {euphMin}) y las alertas tech suelen concentrar fases de mayor riesgo.
          </div>

          <CollapsibleLegend
            id="legend-backtest"
            count={6}
            description="Significado de look-ahead bias, retornos futuros, Hit Rate, Max DD 3M y escala logarítmica."
          >
            <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 text-[12px] leading-snug text-slate-600 sm:grid-cols-2 lg:grid-cols-3 dark:text-slate-300">
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Sin look-ahead bias:{" "}
                </dt>
                <dd className="inline">cada fecha usa solo datos ya publicados ese día.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Retorno +3M / +6M / +1A:{" "}
                </dt>
                <dd className="inline">
                  rentabilidad media del activo 3, 6 y 12 meses (252 sesiones) después de la señal.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Pos. 6M/1A (Hit Rate):{" "}
                </dt>
                <dd className="inline">
                  porcentaje de señales cuyo retorno a 6 meses y a 1 año fue superior a 0%.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Max DD 3M:{" "}
                </dt>
                <dd className="inline">
                  caída máxima sufrida desde el precio de señal durante los 3 meses siguientes.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Escala Log:{" "}
                </dt>
                <dd className="inline">
                  cambios porcentuales iguales ocupan la misma distancia vertical.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  QQQ · SMH · SPY:{" "}
                </dt>
                <dd className="inline">Nasdaq-100, Semiconductores y S&amp;P 500.</dd>
              </div>
            </dl>
          </CollapsibleLegend>
        </div>
      )}
    </section>
  );
}
