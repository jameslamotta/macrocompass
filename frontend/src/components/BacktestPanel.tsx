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
      className="scroll-mt-20 border-t-2 border-[#111827] pt-7 pb-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 className="text-[20px] font-bold tracking-[-0.02em] text-[#111827]">
              Backtest Histórico (10 años) · Señales Macro vs. {ticker}
            </h2>
            <span className="text-[12.5px] text-[#7B8494]">
              cálculo estrictamente causal (sin look-ahead bias) · rojo = Euforia (Score ≥ {euphMin}) · ámbar = Alerta Tech · verde = Capitulación (Score &lt; {capMax})
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            className="inline-flex rounded-lg border border-[#E5E7EB] bg-[#F5F6F8] p-0.5"
            role="group"
            aria-label="Selector de activo para backtest"
          >
            {TICKERS.map((item) => (
              <button
                key={item.id}
                id={`btn-backtest-${item.id.toLowerCase()}`}
                type="button"
                onClick={() => onSelectTicker(item.id)}
                className={`cursor-pointer rounded-md px-3 py-1 text-xs font-semibold transition ${
                  ticker === item.id
                    ? "bg-white text-[#111827] shadow-xs"
                    : "text-[#6B7280] hover:text-[#111827]"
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
            className="cursor-pointer rounded-lg border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs font-medium text-[#374151] transition hover:bg-[#F9FAFB]"
          >
            Escala: {logScale ? "Log" : "Lineal"}
          </button>
        </div>
      </div>

      {/* Tarjetas de estadísticas descriptivas de señales (incluye Hit Rate y Max Drawdown 3M) */}
      {data && (
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl bg-[#ECFDF5]/70 px-4 py-3">
            <div className="text-[11px] font-semibold text-[#15803D]">
              🟢 Zona Capitulación (&lt; {capMax})
            </div>
            <div className="mt-1 text-xl font-bold text-[#111827] tabular-nums">
              {fmtEpisodes(data.stats.green_zone.episodes)}
              <span className="ml-1.5 text-xs font-normal text-[#6B7280]">
                ({data.stats.green_zone.days} ses.)
              </span>
            </div>
            <div className="mt-1 text-[11.5px] text-[#374151] tabular-nums">
              +3M: <strong>{formatSigned(data.stats.green_zone.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.green_zone.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.green_zone.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-[#4B5563] tabular-nums">
              Pos. 6M/1A:{" "}
              <strong>
                {data.stats.green_zone.hit_rate_6m_pct != null
                  ? `${data.stats.green_zone.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.green_zone.hit_rate_1y_pct != null
                  ? `/${data.stats.green_zone.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-[#B91C1C]">
                {data.stats.green_zone.avg_max_dd_3m_pct != null
                  ? `${data.stats.green_zone.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>

          <div className="rounded-xl bg-[#FEF2F2]/80 px-4 py-3">
            <div className="text-[11px] font-semibold text-[#B91C1C]">
              🔴 Zona Euforia (Score ≥ {euphMin})
            </div>
            <div className="mt-1 text-xl font-bold text-[#111827] tabular-nums">
              {fmtEpisodes(data.stats.red_zone.episodes)}
              <span className="ml-1.5 text-xs font-normal text-[#6B7280]">
                ({data.stats.red_zone.days} ses.)
              </span>
            </div>
            <div className="mt-1 text-[11.5px] text-[#374151] tabular-nums">
              +3M: <strong>{formatSigned(data.stats.red_zone.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.red_zone.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.red_zone.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-[#4B5563] tabular-nums">
              Pos. 6M/1A:{" "}
              <strong>
                {data.stats.red_zone.hit_rate_6m_pct != null
                  ? `${data.stats.red_zone.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.red_zone.hit_rate_1y_pct != null
                  ? `/${data.stats.red_zone.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-[#B91C1C]">
                {data.stats.red_zone.avg_max_dd_3m_pct != null
                  ? `${data.stats.red_zone.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>

          <div className="rounded-xl bg-[#FFFBEB]/80 px-4 py-3">
            <div className="text-[11px] font-semibold text-[#B45309]">
              ⚠️ Alerta Temprana Tech
            </div>
            <div className="mt-1 text-xl font-bold text-[#111827] tabular-nums">
              {fmtEpisodes(data.stats.tech_early_warning.episodes)}
              <span className="ml-1.5 text-xs font-normal text-[#6B7280]">
                ({data.stats.tech_early_warning.days} ses.)
              </span>
            </div>
            <div className="mt-1 text-[11.5px] text-[#374151] tabular-nums">
              +3M: <strong>{formatSigned(data.stats.tech_early_warning.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.tech_early_warning.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.tech_early_warning.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-[#4B5563] tabular-nums">
              Pos. 6M/1A:{" "}
              <strong>
                {data.stats.tech_early_warning.hit_rate_6m_pct != null
                  ? `${data.stats.tech_early_warning.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.tech_early_warning.hit_rate_1y_pct != null
                  ? `/${data.stats.tech_early_warning.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong className="text-[#B91C1C]">
                {data.stats.tech_early_warning.avg_max_dd_3m_pct != null
                  ? `${data.stats.tech_early_warning.avg_max_dd_3m_pct.toFixed(1)}%`
                  : "N/D"}
              </strong>
            </div>
          </div>

          <div className="rounded-xl bg-[#F4F5F7] px-4 py-3">
            <div className="text-[11px] font-semibold text-[#4B5563]">
              Base Histórica ({ticker} · 10 años)
            </div>
            <div className="mt-1 text-xl font-bold text-[#111827] tabular-nums">
              {data.start_date.slice(0, 4)}–{data.end_date.slice(0, 4)}
            </div>
            <div className="mt-1 text-[11.5px] text-[#374151] tabular-nums">
              +3M: <strong>{formatSigned(data.stats.baseline.avg_fwd_3m_pct, "%")}</strong>{" "}
              · +6M: <strong>{formatSigned(data.stats.baseline.avg_fwd_6m_pct, "%")}</strong>{" "}
              · +1A: <strong>{formatSigned(data.stats.baseline.avg_fwd_1y_pct ?? null, "%")}</strong>
            </div>
            <div className="mt-0.5 text-[11px] text-[#4B5563] tabular-nums">
              Pos. 6M/1A:{" "}
              <strong>
                {data.stats.baseline.hit_rate_6m_pct != null
                  ? `${data.stats.baseline.hit_rate_6m_pct.toFixed(0)}%`
                  : "N/D"}
                {data.stats.baseline.hit_rate_1y_pct != null
                  ? `/${data.stats.baseline.hit_rate_1y_pct.toFixed(0)}%`
                  : ""}
              </strong>{" "}
              · DD 3M:{" "}
              <strong>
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
        <div className="mt-5 flex h-[430px] items-center justify-center rounded-xl bg-[#F8F9FA] text-sm text-[#6B7280]">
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
              <div className="mb-1 flex items-center justify-between text-[12px] text-[#6B7280]">
                <span>
                  Precio ajustado de <strong className="text-[#111827]">{ticker}</strong> (USD) con marcadores de régimen extremo
                </span>
                <span className="flex flex-wrap items-center gap-3 text-[11px]">
                  <span className="inline-flex items-center gap-1 text-[#B91C1C]">
                    <span className="h-2 w-2 rounded-full bg-[#DC2626]" /> Euforia (≥ {euphMin})
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#B45309]">
                    <span className="h-2 w-2 rounded-full bg-[#D97706]" /> Alerta Tech
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#15803D]">
                    <span className="h-2 w-2 rounded-full bg-[#16A34A]" /> Capitulación (&lt; {capMax})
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
                          <div className="rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs shadow-md">
                            <div className="font-semibold text-[#111827]">
                              {formatDateES(String(label ?? ""))}
                            </div>
                            <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                              <span className="text-[#4B5563]">{ticker}</span>
                              <span className="font-bold text-[#111827]">
                                ${Number(pt.price).toFixed(2)}
                              </span>
                            </div>
                            {pt.score != null && (
                              <div className="flex items-center justify-between gap-4 tabular-nums">
                                <span className="text-[#4B5563]">Score</span>
                                <span className="font-semibold text-[#2573C2]">
                                  {Number(pt.score).toFixed(1)} / 100
                                </span>
                              </div>
                            )}
                            {pt.red_marker != null && (
                              <div className="mt-1 font-semibold text-[#B91C1C]">
                                ● Euforia (Score ≥ {euphMin})
                              </div>
                            )}
                            {pt.amber_marker != null && (
                              <div className="mt-1 font-semibold text-[#B45309]">
                                ● Alerta Tech (Táctica)
                              </div>
                            )}
                            {pt.green_marker != null && (
                              <div className="mt-1 font-semibold text-[#15803D]">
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
                        fill="#2573C2"
                        fillOpacity={0.14}
                      />
                    )}
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div>
              <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-[12px] text-[#6B7280]">
                <span>MacroCompass Score compuesto (0–100) vs. Macro (70%) y Mercado &amp; Posicionamiento (30%)</span>
                <span className="flex flex-wrap items-center gap-3 text-[11px]">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-[#2573C2]" /> Compuesto
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 border-t border-dashed border-[#1E3A5F]" /> Macro 70%
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 border-t border-dotted border-[#94A3B8]" /> Mercado &amp; Posicionamiento 30%
                  </span>
                  <span className="text-[#B91C1C]">≥ {euphMin}</span>
                  <span className="text-[#15803D]">&lt; {capMax}</span>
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
                          market_score: "Score Mercado & Posicionamiento (30%)",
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
                      stroke="#1E3A5F"
                      strokeWidth={1.25}
                      strokeDasharray="4 3"
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="score"
                      stroke="#2573C2"
                      strokeWidth={1.85}
                      dot={false}
                      isAnimationActive={false}
                    />
                    {zoom.refAreaLeft && zoom.refAreaRight && (
                      <ReferenceArea
                        x1={zoom.refAreaLeft}
                        x2={zoom.refAreaRight}
                        fill="#2573C2"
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
            <div className="mt-4 rounded-xl border border-[#E6E8EC] bg-white">
              <button
                id="btn-toggle-episodes"
                type="button"
                onClick={() => setShowEpisodes((v) => !v)}
                className="flex w-full cursor-pointer items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-[#F9FAFB]"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[13px] font-bold text-[#111827]">
                    Episodios históricos detallados ({allEpisodes.length})
                  </span>
                  <span className="text-[11.5px] text-[#6B7280]">
                    Desglose fecha a fecha de cada señal en {ticker} (duración, Max DD 3M y retorno posterior)
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 rounded-md border border-[#E5E7EB] bg-[#F8FAFC] px-2.5 py-1 text-[11px] font-semibold text-[#374151]">
                  {showEpisodes ? (
                    <>
                      Ocultar tabla <ChevronUp className="h-3.5 w-3.5" />
                    </>
                  ) : (
                    <>
                      Ver episodios <ChevronDown className="h-3.5 w-3.5" />
                    </>
                  )}
                </span>
              </button>

              {showEpisodes && (
                <div className="border-t border-[#EAECF0] px-4 py-3.5">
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
                          className={`cursor-pointer rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                            epFilter === tab.id
                              ? "bg-[#111827] text-white"
                              : "bg-[#F3F4F6] text-[#4B5563] hover:bg-[#E5E7EB]"
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>
                    <span className="text-[11px] text-[#6B7280]">
                      Ordenado del episodio más reciente al más antiguo
                    </span>
                  </div>

                  {filteredEpisodes.length === 0 ? (
                    <div className="rounded-lg bg-[#F9FAFB] px-3 py-4 text-center text-xs text-[#6B7280]">
                      No hay episodios registrados para este filtro en la ventana de 10 años.
                    </div>
                  ) : (
                    <div className="max-h-[340px] overflow-auto rounded-lg border border-[#EEF0F4]">
                      <table className="w-full min-w-[760px] border-collapse text-left text-[12px]">
                        <thead className="sticky top-0 bg-[#F8FAFC] text-[10.5px] font-semibold tracking-[0.04em] text-[#64748B] uppercase">
                          <tr className="border-b border-[#E5E7EB]">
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
                        <tbody className="divide-y divide-[#F1F5F9] tabular-nums">
                          {filteredEpisodes.map((ep) => {
                            const badgeCls =
                              ep.type === "green"
                                ? "bg-[#ECFDF5] text-[#15803D] border-[#BBF7D0]"
                                : ep.type === "red"
                                ? "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]"
                                : "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]";
                            return (
                              <tr key={ep.id} className="hover:bg-[#FAFBFD]">
                                <td className="px-3 py-2">
                                  <span
                                    className={`inline-flex rounded-full border px-2 py-0.5 text-[10.5px] font-semibold ${badgeCls}`}
                                  >
                                    {ep.type_label}
                                  </span>
                                </td>
                                <td className="px-3 py-2 text-[#111827]">
                                  {formatDateES(ep.start_date)}
                                </td>
                                <td className="px-3 py-2 text-[#4B5563]">
                                  {formatDateES(ep.end_date)}
                                </td>
                                <td className="px-3 py-2 text-right text-[#4B5563]">
                                  {ep.sessions}
                                </td>
                                <td className="px-3 py-2 text-right font-semibold text-[#111827]">
                                  {ep.entry_score !== null ? ep.entry_score.toFixed(1) : "—"}
                                </td>
                                <td className="px-3 py-2 text-right text-[#374151]">
                                  {ep.entry_price !== null ? `$${ep.entry_price.toFixed(2)}` : "—"}
                                </td>
                                <td className="px-3 py-2 text-right font-semibold text-[#B91C1C]">
                                  {ep.max_dd_3m_pct !== null
                                    ? `${ep.max_dd_3m_pct.toFixed(1)}%`
                                    : "—"}
                                </td>
                                <td
                                  className={`px-3 py-2 text-right font-semibold ${
                                    ep.fwd_3m_pct === null
                                      ? "text-[#9CA3AF]"
                                      : ep.fwd_3m_pct >= 0
                                      ? "text-[#15803D]"
                                      : "text-[#B91C1C]"
                                  }`}
                                >
                                  {ep.fwd_3m_pct !== null
                                    ? formatSigned(ep.fwd_3m_pct, "%", 1)
                                    : "En curso"}
                                </td>
                                <td
                                  className={`px-3 py-2 text-right font-semibold ${
                                    ep.fwd_6m_pct === null
                                      ? "text-[#9CA3AF]"
                                      : ep.fwd_6m_pct >= 0
                                      ? "text-[#15803D]"
                                      : "text-[#B91C1C]"
                                  }`}
                                >
                                  {ep.fwd_6m_pct !== null
                                    ? formatSigned(ep.fwd_6m_pct, "%", 1)
                                    : "En curso"}
                                </td>
                                <td
                                  className={`px-3 py-2 text-right font-semibold ${
                                    ep.fwd_1y_pct === null || ep.fwd_1y_pct === undefined
                                      ? "text-[#9CA3AF]"
                                      : ep.fwd_1y_pct >= 0
                                      ? "text-[#15803D]"
                                      : "text-[#B91C1C]"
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

          <div className="mt-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 text-[13px] leading-relaxed text-[#334155]">
            <strong className="font-semibold text-[#111827]">Cómo leer el backtest:</strong>{" "}
            compara el comportamiento histórico de {ticker} con las señales generadas en tiempo real por el score 0–100 (70% Macro / 30% Mercado &amp; Posicionamiento). Históricamente, las zonas de capitulación (&lt; {capMax}) han precedido retornos medios más altos a 3, 6 y 12 meses (+1A) que la media general, mientras que las zonas de euforia (≥ {euphMin}) y las alertas tech suelen concentrar fases de mayor riesgo y menor rentabilidad esperada.
          </div>

          <CollapsibleLegend id="legend-backtest" count={6}>
            <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 text-[12px] leading-snug text-[#4B5563] sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <dt className="inline font-semibold text-[#111827]">Sin look-ahead bias: </dt>
                <dd className="inline">cada fecha usa solo datos ya publicados ese día.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-[#111827]">Retorno +3M / +6M / +1A: </dt>
                <dd className="inline">rentabilidad media del activo 3, 6 y 12 meses (252 sesiones) después de la señal.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-[#111827]">Pos. 6M/1A (Hit Rate): </dt>
                <dd className="inline">porcentaje de señales cuyo retorno a 6 meses y a 1 año fue superior a 0%.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-[#111827]">Max DD 3M: </dt>
                <dd className="inline">caída máxima sufrida desde el precio de señal durante los 3 meses siguientes.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-[#111827]">Escala Log: </dt>
                <dd className="inline">cambios porcentuales iguales ocupan la misma distancia vertical.</dd>
              </div>
              <div>
                <dt className="inline font-semibold text-[#111827]">QQQ · SMH · SPY: </dt>
                <dd className="inline">Nasdaq-100, Semiconductores y S&amp;P 500.</dd>
              </div>
            </dl>
          </CollapsibleLegend>
        </div>
      )}
    </section>
  );
}
