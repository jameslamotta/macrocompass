"use client";

import { Globe } from "lucide-react";
import { CollapsibleLegend } from "@/components/CollapsibleLegend";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES, formatSigned } from "@/lib/api";
import type { GlobalContext } from "@/lib/types";

function signalPill(tone: string): string {
  switch (tone) {
    case "green":
      return "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300";
    case "amber":
      return "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300";
    case "red":
      return "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300";
    default:
      return "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300";
  }
}

export function GlobalContextPanel({ data }: { data: GlobalContext }) {
  const { kpis, dollar_signal, eurusd_signal, copper_gold_signal, narrative, series } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");
  const hasEurUsd = kpis.eurusd_price !== null && kpis.eurusd_price !== undefined;

  return (
    <section
      id="global-context-panel"
      aria-label="Contexto global diario: Ratio Cobre sobre Oro, Dólar estadounidense y referencia EUR/USD"
      className="scroll-mt-24 sm:scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-teal-600 text-white">
              <Globe className="h-3.5 w-3.5" />
            </span>
            <span className="text-[11px] font-bold tracking-[0.07em] text-teal-700 uppercase dark:text-teal-400">
              Contexto Global Diario · Ciclo Industrial y Dólar
            </span>
          </div>
          <h3 className="text-[17px] sm:text-[18px] font-bold tracking-[-0.02em] text-slate-900 dark:text-slate-50">
            Cobre / Oro (CPER / GLD) y Dólar EE. UU. (UUP)
          </h3>
          <p className="text-[12.5px] text-slate-500 dark:text-slate-400">
            Termómetro diario adelantado de crecimiento industrial y capex (frente a oro refugio), más presión de liquidez global vía dólar
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${signalPill(
              copper_gold_signal.tone
            )}`}
          >
            {copper_gold_signal.label}
          </span>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${signalPill(
              dollar_signal.tone
            )}`}
          >
            {dollar_signal.label}
          </span>
        </div>
      </div>

      {/* KPIs principales: Cobre/Oro y Dólar UUP */}
      <div className="mt-3.5 grid grid-cols-1 gap-4 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-3 sm:px-4 md:grid-cols-2 dark:border-slate-800 dark:bg-slate-950/50">
        <div>
          <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Ratio Cobre / Oro (CPER/GLD · 3M)
          </div>
          <div className="text-[20px] sm:text-[22px] leading-tight font-bold text-slate-900 tabular-nums dark:text-slate-50">
            {formatSigned(kpis.copper_gold_roc_3m_pct, "%", 1)}
            <span className="ml-2 text-xs font-medium text-slate-500 dark:text-slate-400">
              (
              {kpis.copper_gold_dist_sma200_pct != null
                ? `vs SMA200: ${formatSigned(kpis.copper_gold_dist_sma200_pct, "%", 1)} · `
                : ""}
              P{kpis.copper_gold_2y_pct?.toFixed(0) ?? "—"} de 2A)
            </span>
          </div>
          {kpis.cper_roc_3m_pct != null && kpis.gld_roc_3m_pct != null && (
            <div className="mt-1 text-[11.5px] text-slate-600 tabular-nums dark:text-slate-300">
              Desglose 3M: Cobre (CPER){" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {formatSigned(kpis.cper_roc_3m_pct, "%", 1)}
              </strong>{" "}
              vs Oro (GLD){" "}
              <strong className="text-slate-900 dark:text-slate-100">
                {formatSigned(kpis.gld_roc_3m_pct, "%", 1)}
              </strong>
              {copper_gold_signal.driver_label ? ` · ${copper_gold_signal.driver_label}` : ""}
            </div>
          )}
        </div>

        <div>
          <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Dólar EE. UU. (UUP · 3M)
          </div>
          <div className="text-[20px] sm:text-[22px] leading-tight font-bold text-slate-900 tabular-nums dark:text-slate-50">
            {formatSigned(kpis.uup_roc_3m_pct, "%", 1)}
            <span className="ml-2 text-xs font-medium text-slate-500 dark:text-slate-400">
              (vs SMA 200: {formatSigned(kpis.uup_dist_sma200_pct, "%", 1)} · P
              {kpis.uup_2y_pct?.toFixed(0) ?? "—"} de 2A)
            </span>
          </div>
          <div className="mt-1 text-[11.5px] text-slate-600 dark:text-slate-300">
            Impacta en liquidez global y beneficios exteriores de megacaps USA
          </div>
        </div>
      </div>

      {/* Gráfico base 100 */}
      {series.length > 0 && (
        <div className="mt-4">
          <ChartZoomToolbar
            presets={zoom.presets}
            activePreset={zoom.activePreset}
            isZoomed={zoom.isZoomed}
            rangeLabel={zoom.rangeLabel}
            onSelectPreset={zoom.selectPreset}
            onZoomIn={zoom.zoomIn}
            onZoomOut={zoom.zoomOut}
            onReset={zoom.resetZoom}
            compact
          />

          <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-[11.5px] text-slate-500 dark:text-slate-400">
            <span>Evolución comparada (inicio de periodo = 100 · 5 años)</span>
            <span className="flex flex-wrap items-center gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-amber-600" /> Cobre / Oro (CPER/GLD)
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-blue-600" /> Dólar (UUP)
              </span>
            </span>
          </div>

          <div className="h-[205px] w-full cursor-crosshair select-none">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                margin={{ top: 8, right: 16, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceLine y={100} stroke="#94A3B8" strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  ticks={zoom.ticks}
                  tickFormatter={zoom.tickFormatter}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  width={44}
                  domain={["auto", "auto"]}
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
                          copper_gold_base100?: number | null;
                          uup_base100?: number | null;
                        }
                      | undefined;
                    if (!pt) return null;
                    return (
                      <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
                        <div className="font-semibold text-slate-900 dark:text-slate-100">
                          {formatDateES(String(label ?? ""))}
                        </div>
                        {pt.copper_gold_base100 != null && (
                          <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                            <span className="text-slate-500 dark:text-slate-400">
                              Cobre/Oro (base 100)
                            </span>
                            <span className="font-bold text-amber-600 dark:text-amber-400">
                              {Number(pt.copper_gold_base100).toFixed(1)}
                            </span>
                          </div>
                        )}
                        {pt.uup_base100 != null && (
                          <div className="flex items-center justify-between gap-4 tabular-nums">
                            <span className="text-slate-500 dark:text-slate-400">
                              Dólar UUP (base 100)
                            </span>
                            <span className="font-semibold text-blue-600 dark:text-blue-400">
                              {Number(pt.uup_base100).toFixed(1)}
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="copper_gold_base100"
                  stroke="#D97706"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="uup_base100"
                  stroke="#2563EB"
                  strokeWidth={1.7}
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
      )}

      {/* Lectura Cobre/Oro y Dólar */}
      <div className="mt-3.5 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-3 text-[13px] leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300">
        {narrative}
      </div>

      {/* Referencia secundaria compacta EUR/USD (solo Sección 2) */}
      {hasEurUsd && (
        <div
          id="eurusd-reference-strip"
          className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-white px-3.5 py-2 text-[11.5px] text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
        >
          <div className="flex flex-wrap items-center gap-2 tabular-nums">
            <span className="font-bold tracking-wide text-slate-500 uppercase dark:text-slate-400">
              Ref. EUR/USD
            </span>
            <strong className="text-slate-900 dark:text-slate-100">
              {kpis.eurusd_price!.toFixed(4)}
            </strong>
            <span>
              (3M: {formatSigned(kpis.eurusd_roc_3m_pct, "%", 1)} · vs SMA200:{" "}
              {formatSigned(kpis.eurusd_dist_sma200_pct, "%", 1)} · P
              {kpis.eurusd_2y_pct?.toFixed(0) ?? "—"})
            </span>
            {eurusd_signal && (
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-semibold ${signalPill(
                  eurusd_signal.tone
                )}`}
              >
                {eurusd_signal.label}
              </span>
            )}
          </div>
          {kpis.qqq_eur_roc_3m_pct != null && kpis.smh_eur_roc_3m_pct != null && (
            <span className="text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
              3M en EUR: QQQ{" "}
              <strong className="text-slate-800 dark:text-slate-200">
                {formatSigned(kpis.qqq_eur_roc_3m_pct, "%", 1)}
              </strong>{" "}
              · SMH{" "}
              <strong className="text-slate-800 dark:text-slate-200">
                {formatSigned(kpis.smh_eur_roc_3m_pct, "%", 1)}
              </strong>
            </span>
          )}
        </div>
      )}

      {/* Leyenda (minimizada por defecto) */}
      <CollapsibleLegend
        id="legend-global-context"
        count={4}
        description="Significado del ratio Cobre/Oro, Dólar UUP y referencia EUR/USD."
      >
        <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 text-[12px] leading-snug text-slate-600 sm:grid-cols-2 lg:grid-cols-4 dark:text-slate-300">
          <div>
            <dt className="inline font-semibold text-slate-900 dark:text-slate-100">CPER / GLD: </dt>
            <dd className="inline">Ratio cobre industrial / oro refugio; adelanta el ciclo industrial y el capex físico 1–3 meses antes que M3.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-slate-900 dark:text-slate-100">Cobre vs Oro (3M): </dt>
            <dd className="inline">Distingue enfriamiento industrial real (cobre cae + oro sube) de demanda de oro refugio/geopolítica.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-slate-900 dark:text-slate-100">UUP: </dt>
            <dd className="inline">ETF del índice Dólar EE. UU.; subidas rápidas endurecen la liquidez global y presionan beneficios tech exteriores.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-slate-900 dark:text-slate-100">Ref. EUR/USD: </dt>
            <dd className="inline">Referencia cambiaria discreta (solo Sección 2) para consultar si el dólar está históricamente caro o barato.</dd>
          </div>
        </dl>
      </CollapsibleLegend>
    </section>
  );
}
