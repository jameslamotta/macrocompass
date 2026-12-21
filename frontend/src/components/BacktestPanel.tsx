"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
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
import { ConceptText } from "@/components/ConceptText";
import { InfoTooltip } from "@/components/InfoTooltip";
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
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "5A", "Todo"], "5A");

  const macroW = data?.macro_weight_pct ?? 65;
  const marketW = data?.market_weight_pct ?? 35;
  const capMax = data?.thresholds?.capitulation_max ?? 25;
  const euphMin = data?.thresholds?.euphoria_min ?? 76;
  const activeStats =
    (zoom.activePreset && data?.window_stats?.[zoom.activePreset]) || data?.stats;
  const visibleStart = zoom.visibleData[0]?.date;
  const visibleEnd = zoom.visibleData[zoom.visibleData.length - 1]?.date;
  const allEpisodes = data?.episodes ?? [];
  const windowEpisodes = allEpisodes.filter(
    (e) =>
      !visibleStart ||
      !visibleEnd ||
      (e.start_date >= visibleStart && e.start_date <= visibleEnd)
  );
  const filteredEpisodes =
    epFilter === "all"
      ? windowEpisodes
      : windowEpisodes.filter((e) => e.type === epFilter);
  const activeWindowLabel =
    zoom.activePreset && zoom.activePreset !== "Todo"
      ? zoom.activePreset
      : zoom.isZoomed
      ? "Selección"
      : "10 años";

  return (
    <section
      id="backtest-section"
      className="scroll-mt-24 sm:scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 sm:gap-4">
        <div className="min-w-0">
          <h2 className="text-[17px] sm:text-[19px] font-bold tracking-[-0.02em] text-slate-900 dark:text-slate-50">
            Histórico MacroCompass alerts
          </h2>
          <p className="mt-0.5 text-[12px] text-slate-500 dark:text-slate-400">
            Señales causales evaluadas al cierre del día siguiente (t+1)
            {data?.signal_reference_ticker && data.signal_reference_ticker !== ticker
              ? ` · ancladas a ${data.signal_reference_ticker}`
              : ""}
            .
          </p>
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
                className={`cursor-pointer rounded-lg px-2.5 sm:px-3 py-1 text-xs font-semibold transition ${
                  ticker === item.id
                    ? "bg-white text-slate-900 shadow-2xs dark:bg-slate-800 dark:text-slate-50"
                    : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                }`}
              >
                <span className="sm:hidden">{item.id}</span>
                <span className="hidden sm:inline">{item.label}</span>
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
      {data && activeStats && (
        <div className="mt-4 grid grid-cols-1 gap-2.5 sm:gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/60 px-3.5 py-3 sm:px-4 dark:border-emerald-900/60 dark:bg-emerald-950/35">
            <div className="text-[11px] font-bold text-emerald-700 dark:text-emerald-400">
              Compras Confirmadas (&lt; {capMax} + giro / V)
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {fmtEpisodes(activeStats.green_zone.episodes)}
              <span className="ml-1.5 text-xs font-normal text-slate-500 dark:text-slate-400">
                ({activeStats.green_zone.days} ses.)
              </span>
            </div>
            {activeStats.green_zone.cap_episodes != null &&
              activeStats.green_zone.tac_episodes != null && (
                <div className="mt-0.5 text-[10.5px] font-medium text-emerald-800/85 tabular-nums dark:text-emerald-300/85">
                  {activeStats.green_zone.cap_episodes} cap. + {activeStats.green_zone.tac_episodes} táct. V
                </div>
              )}
            <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              <span className="whitespace-nowrap">
                +3M: <strong>{formatSigned(activeStats.green_zone.avg_fwd_3m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +6M: <strong>{formatSigned(activeStats.green_zone.avg_fwd_6m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +1A: <strong>{formatSigned(activeStats.green_zone.avg_fwd_1y_pct ?? null, "%")}</strong>
              </span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              <span className="whitespace-nowrap">
                Acierto 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.green_zone.dir_hit_3m_pct != null
                    ? `${activeStats.green_zone.dir_hit_3m_pct.toFixed(0)}%`
                    : "N/D"}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                FP 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.green_zone.false_pos_3m_pct != null
                    ? `${activeStats.green_zone.false_pos_3m_pct.toFixed(0)}%`
                    : "N/D"}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                DD 3M:{" "}
                <strong className="text-red-700 dark:text-red-400">
                  {activeStats.green_zone.avg_max_dd_3m_pct != null
                    ? `${activeStats.green_zone.avg_max_dd_3m_pct.toFixed(1)}%`
                    : "N/D"}
                </strong>
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-red-200/80 bg-red-50/60 px-3.5 py-3 sm:px-4 dark:border-red-900/60 dark:bg-red-950/35">
            <div className="text-[11px] font-bold text-red-700 dark:text-red-400">
              Euforia Confirmada (≥ {euphMin} o Macro ≥ 80 + giro)
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {fmtEpisodes(activeStats.red_zone.episodes)}
              <span className="ml-1.5 text-xs font-normal text-slate-500 dark:text-slate-400">
                ({activeStats.red_zone.days} ses.)
              </span>
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              <span className="whitespace-nowrap">
                +3M: <strong>{formatSigned(activeStats.red_zone.avg_fwd_3m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +6M: <strong>{formatSigned(activeStats.red_zone.avg_fwd_6m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +1A: <strong>{formatSigned(activeStats.red_zone.avg_fwd_1y_pct ?? null, "%")}</strong>
              </span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              <span className="whitespace-nowrap">
                Acierto 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.red_zone.dir_hit_3m_pct != null
                    ? `${activeStats.red_zone.dir_hit_3m_pct.toFixed(0)}%`
                    : "N/D"}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                FP 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.red_zone.false_pos_3m_pct != null
                    ? `${activeStats.red_zone.false_pos_3m_pct.toFixed(0)}%`
                    : "N/D"}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                DD 3M:{" "}
                <strong className="text-red-700 dark:text-red-400">
                  {activeStats.red_zone.avg_max_dd_3m_pct != null
                    ? `${activeStats.red_zone.avg_max_dd_3m_pct.toFixed(1)}%`
                    : "N/D"}
                </strong>
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-amber-200/80 bg-amber-50/60 px-3.5 py-3 sm:px-4 dark:border-amber-900/60 dark:bg-amber-950/35">
            <div className="text-[11px] font-bold text-amber-800 dark:text-amber-300">
              Alerta Temprana Tech
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {fmtEpisodes(activeStats.tech_early_warning.episodes)}
              <span className="ml-1.5 text-xs font-normal text-slate-500 dark:text-slate-400">
                ({activeStats.tech_early_warning.days} ses.)
              </span>
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              <span className="whitespace-nowrap">
                +3M: <strong>{formatSigned(activeStats.tech_early_warning.avg_fwd_3m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +6M: <strong>{formatSigned(activeStats.tech_early_warning.avg_fwd_6m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +1A: <strong>{formatSigned(activeStats.tech_early_warning.avg_fwd_1y_pct ?? null, "%")}</strong>
              </span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              <span className="whitespace-nowrap">
                Acierto 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.tech_early_warning.dir_hit_3m_pct != null
                    ? `${activeStats.tech_early_warning.dir_hit_3m_pct.toFixed(0)}%`
                    : "N/D"}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                FP 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.tech_early_warning.false_pos_3m_pct != null
                    ? `${activeStats.tech_early_warning.false_pos_3m_pct.toFixed(0)}%`
                    : "N/D"}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                DD 3M:{" "}
                <strong className="text-red-700 dark:text-red-400">
                  {activeStats.tech_early_warning.avg_max_dd_3m_pct != null
                    ? `${activeStats.tech_early_warning.avg_max_dd_3m_pct.toFixed(1)}%`
                    : "N/D"}
                </strong>
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50/80 px-3.5 py-3 sm:px-4 dark:border-slate-800 dark:bg-slate-950/50">
            <div className="flex items-center justify-between gap-2 text-[11px] font-bold text-slate-600 dark:text-slate-400">
              <span>Base Histórica ({ticker} · {activeWindowLabel})</span>
              {zoom.activePreset && (
                <span className="rounded border border-slate-200 bg-white px-1.5 py-0.2 text-[10px] font-semibold text-slate-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
                  {zoom.activePreset}
                </span>
              )}
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900 tabular-nums dark:text-slate-50">
              {(visibleStart ?? data.start_date).slice(0, 4)}–{(visibleEnd ?? data.end_date).slice(0, 4)}
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11.5px] text-slate-700 tabular-nums dark:text-slate-300">
              <span className="whitespace-nowrap">
                +3M: <strong>{formatSigned(activeStats.baseline.avg_fwd_3m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +6M: <strong>{formatSigned(activeStats.baseline.avg_fwd_6m_pct, "%")}</strong>
              </span>
              <span className="whitespace-nowrap">
                +1A: <strong>{formatSigned(activeStats.baseline.avg_fwd_1y_pct ?? null, "%")}</strong>
              </span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-400">
              <span className="whitespace-nowrap">
                Pos. 6M/1A:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.baseline.hit_rate_6m_pct != null
                    ? `${activeStats.baseline.hit_rate_6m_pct.toFixed(0)}%`
                    : "N/D"}
                  {activeStats.baseline.hit_rate_1y_pct != null
                    ? `/${activeStats.baseline.hit_rate_1y_pct.toFixed(0)}%`
                    : ""}
                </strong>
              </span>
              <span className="whitespace-nowrap">
                DD 3M:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {activeStats.baseline.avg_max_dd_3m_pct != null
                    ? `${activeStats.baseline.avg_max_dd_3m_pct.toFixed(1)}%`
                    : "N/D"}
                </strong>
              </span>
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
                    <span className="h-2 w-2 rounded-full bg-red-600" /> Euforia confirmada
                  </span>
                  <span className="inline-flex items-center gap-1 text-amber-700 dark:text-amber-400">
                    <span className="h-2 w-2 rounded-full bg-amber-600" /> Alerta Tech
                  </span>
                  <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                    <span className="h-2 w-2 rounded-full bg-emerald-600" /> Compras confirmadas (Cap. / V)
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
                      wrapperStyle={{ zIndex: 25, pointerEvents: "none" }}
                      content={({ active, label, payload }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        const pt = payload[0]?.payload as
                          | {
                              price?: number | null;
                              red_marker?: number | null;
                              amber_marker?: number | null;
                              green_marker?: number | null;
                              signal_subtype?: string | null;
                              signal_label?: string | null;
                              score?: number | null;
                              macro_score?: number | null;
                              off_extreme_zone?: boolean;
                              score_disclaimer?: string | null;
                            }
                          | undefined;
                        if (!pt || pt.price == null) return null;
                        const tooltipDisclaimer =
                          pt.score_disclaimer ??
                          (pt.score != null && pt.red_marker != null && pt.score < euphMin
                            ? `Aviso: score (${Number(pt.score).toFixed(1)}) bajo Euforia (≥${euphMin}); venta confirmada tras giro de techo.`
                            : pt.score != null && pt.green_marker != null && pt.score >= capMax
                            ? `Aviso: score (${Number(pt.score).toFixed(1)}) fuera de Capitulación (<${capMax}); compra por giro confirmado o lavado táctico en V.`
                            : pt.score != null && pt.amber_marker != null && pt.score < euphMin
                            ? `Aviso: score (${Number(pt.score).toFixed(1)}) bajo Euforia (≥${euphMin}); pre-aviso por extensión tech.`
                            : null);
                        return (
                          <div className="max-w-[270px] rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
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
                                ● {pt.signal_label || "Euforia Confirmada"}
                              </div>
                            )}
                            {pt.amber_marker != null && (
                              <div className="mt-1 font-semibold text-amber-700 dark:text-amber-400">
                                ● {pt.signal_label || "Alerta Temprana Tech"}
                              </div>
                            )}
                            {pt.green_marker != null && (
                              <div className="mt-1 font-semibold text-emerald-700 dark:text-emerald-400">
                                ● {pt.signal_label || "Capitulación / Lavado en V"}
                              </div>
                            )}
                            {tooltipDisclaimer && (
                              <div className="mt-1.5 border-t border-slate-100 pt-1 text-[10.5px] leading-snug text-slate-600 dark:border-slate-800 dark:text-slate-300">
                                ℹ {tooltipDisclaimer}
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
                <span>
                  MacroCompass Score compuesto (0–100) vs. Macro ({macroW}%) y Mercado ({marketW}%)
                </span>
                <span className="flex flex-wrap items-center gap-3 text-[11px]">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-blue-600" /> Compuesto
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 border-t border-dashed border-sky-500" /> Macro {macroW}%
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 border-t border-dotted border-slate-400" /> Mercado {marketW}%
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
                      wrapperStyle={{ zIndex: 25, pointerEvents: "none" }}
                      content={({ active, label, payload }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        const pt = payload[0]?.payload as
                          | {
                              score?: number | null;
                              macro_score?: number | null;
                              market_score?: number | null;
                            }
                          | undefined;
                        if (!pt) return null;
                        return (
                          <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
                            <div className="font-semibold text-slate-900 dark:text-slate-100">
                              {formatDateES(String(label ?? ""))}
                            </div>
                            {pt.score != null && (
                              <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                                <span className="text-slate-500 dark:text-slate-400">Compuesto</span>
                                <span className="font-bold text-blue-600 dark:text-blue-400">
                                  {Number(pt.score).toFixed(1)} / 100
                                </span>
                              </div>
                            )}
                            {pt.macro_score != null && (
                              <div className="flex items-center justify-between gap-4 tabular-nums">
                                <span className="text-slate-500 dark:text-slate-400">Macro ({macroW}%)</span>
                                <span className="font-semibold text-sky-600 dark:text-sky-400">
                                  {Number(pt.macro_score).toFixed(1)}
                                </span>
                              </div>
                            )}
                            {pt.market_score != null && (
                              <div className="flex items-center justify-between gap-4 tabular-nums">
                                <span className="text-slate-500 dark:text-slate-400">Mercado ({marketW}%)</span>
                                <span className="font-semibold text-slate-700 dark:text-slate-200">
                                  {Number(pt.market_score).toFixed(1)}
                                </span>
                              </div>
                            )}
                          </div>
                        );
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
                    Episodios históricos detallados ({windowEpisodes.length}
                    {zoom.isZoomed && windowEpisodes.length !== allEpisodes.length
                      ? ` de ${allEpisodes.length}`
                      : ""}
                    )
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
                          { id: "all", label: `Todos (${windowEpisodes.length})` },
                          {
                            id: "green",
                            label: `Compras (${windowEpisodes.filter((e) => e.type === "green").length})`,
                          },
                          {
                            id: "red",
                            label: `Euforia (${windowEpisodes.filter((e) => e.type === "red").length})`,
                          },
                          {
                            id: "amber",
                            label: `Alerta Tech (${windowEpisodes.filter((e) => e.type === "amber").length})`,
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

                  <div className="mb-2.5 flex items-start gap-2 rounded-lg border border-slate-200/80 bg-white/85 px-3 py-2 text-[11px] leading-snug text-slate-600 dark:border-slate-800 dark:bg-slate-900/75 dark:text-slate-300">
                    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
                    <span>
                      <strong className="font-semibold text-slate-800 dark:text-slate-100">
                        Aviso sobre el Score al disparo:
                      </strong>{" "}
                      las señales confirmadas esperan giro de precio y confirmación técnica, por lo que pueden
                      activarse cuando el score ya ha salido de Capitulación (&lt;{capMax}) o Euforia (≥{euphMin}),
                      o por <ConceptText text="lavado táctico en V" showIcon /> / sobrecalentamiento macro extremo (Macro ≥80). Los episodios marcados
                      con <span className="font-semibold text-slate-800 dark:text-slate-100">Fuera de zona</span>{" "}
                      detallan el motivo al pasar el ratón o pulsar en el icono de información.
                    </span>
                  </div>

                  {filteredEpisodes.length === 0 ? (
                    <div className="rounded-lg bg-white px-3 py-4 text-center text-xs text-slate-500 dark:bg-slate-900 dark:text-slate-400">
                      No hay episodios registrados para este filtro en la ventana seleccionada.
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
                            const epOffZone =
                              ep.off_extreme_zone ??
                              (ep.entry_score !== null &&
                                ((ep.type === "red" && ep.entry_score < euphMin) ||
                                  (ep.type === "green" && ep.entry_score >= capMax) ||
                                  (ep.type === "amber" && ep.entry_score < euphMin)));
                            const epDisclaimer =
                              ep.score_disclaimer ??
                              (epOffZone && ep.entry_score !== null
                                ? ep.type === "red"
                                  ? `Aviso: score (${ep.entry_score.toFixed(1)}) bajo Euforia (≥${euphMin}); venta confirmada tras giro de techo o Macro ≥80.`
                                  : ep.type === "green"
                                  ? `Aviso: score (${ep.entry_score.toFixed(1)}) fuera de Capitulación (<${capMax}); compra por giro confirmado o lavado táctico en V.`
                                  : `Aviso: score (${ep.entry_score.toFixed(1)}) bajo Euforia (≥${euphMin}); alerta temprana por extensión tech.`
                                : null);
                            return (
                              <tr
                                key={ep.id}
                                className="hover:bg-slate-50/80 dark:hover:bg-slate-800/50"
                              >
                                <td className="px-3 py-2">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <span
                                      className={`inline-flex rounded-full border px-2 py-0.5 text-[10.5px] font-semibold ${badgeCls}`}
                                    >
                                      {ep.type_label}
                                    </span>
                                    {epOffZone && epDisclaimer && (
                                      <InfoTooltip
                                        title={ep.score_disclaimer_short || "Score fuera de zona extrema"}
                                        content={epDisclaimer}
                                        ariaLabel={`Aviso sobre score en ${ep.type_label} del ${formatDateES(ep.start_date)}`}
                                        className="inline-flex cursor-help items-center gap-0.5 rounded-full border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[9.5px] font-semibold text-slate-600 transition hover:bg-slate-200/80 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                                      >
                                        <Info className="h-2.5 w-2.5 shrink-0 text-blue-600 dark:text-blue-400" />
                                        <span>Fuera de zona</span>
                                      </InfoTooltip>
                                    )}
                                  </div>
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

          <CollapsibleLegend
            id="legend-backtest"
            count={7}
            description="Significado de ejecución causal t+1, señales fuera de zona, Acierto 3M, FP 3M, Max DD 3M y escala logarítmica."
          >
            <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 text-[12px] leading-snug text-slate-600 sm:grid-cols-2 lg:grid-cols-3 dark:text-slate-300">
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Causal t+1 (sin look-ahead):{" "}
                </dt>
                <dd className="inline">cada señal usa solo datos ya publicados y entra al cierre de t+1.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Señal fuera de zona (&lt;{capMax} / ≥{euphMin}):{" "}
                </dt>
                <dd className="inline">
                  las alertas confirmadas esperan giro técnico (por eso el score puede haber salido ya de Capitulación o Euforia), o reflejan <ConceptText text="lavado táctico en V" showIcon /> / sobrecalentamiento macro ≥80.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Retorno +3M / +6M / +1A:{" "}
                </dt>
                <dd className="inline">
                  rentabilidad media del activo 3, 6 y 12 meses (por inicio de episodio) tras t+1.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Acierto 3M y FP 3M:{" "}
                </dt>
                <dd className="inline">
                  % de episodios con dirección correcta a 3M (&gt;0% en compras; ≤0% en ventas/alerta) y falsos positivos a 3M.
                </dd>
              </div>
              <div>
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  Max DD 3M:{" "}
                </dt>
                <dd className="inline">
                  caída máxima sufrida desde la entrada en t+1 durante los 3 meses siguientes.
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
