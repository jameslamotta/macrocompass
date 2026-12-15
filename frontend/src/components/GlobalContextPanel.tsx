"use client";

import { BookOpen, Globe } from "lucide-react";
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
      return "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]";
    case "amber":
      return "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]";
    case "red":
      return "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]";
    default:
      return "border-[#E5E7EB] bg-[#F3F4F6] text-[#374151]";
  }
}

export function GlobalContextPanel({ data }: { data: GlobalContext }) {
  const { kpis, dollar_signal, eurusd_signal, copper_gold_signal, narrative, series } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");
  const hasEurUsd = kpis.eurusd_price !== null && kpis.eurusd_price !== undefined;

  return (
    <section
      id="global-context-panel"
      aria-label="Contexto global diario: Euro/Dólar, Dólar estadounidense y ratio Cobre sobre Oro"
      className="scroll-mt-24 rounded-2xl border border-[#E6E8EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#0F766E] text-white">
              <Globe className="h-3.5 w-3.5" />
            </span>
            <span className="text-[11px] font-bold tracking-[0.07em] text-[#0F766E] uppercase">
              Contexto Global Diario · Divisas y Ciclo (sin peso en el Score)
            </span>
            <span className="rounded-md bg-[#F8FAFC] px-2 py-0.5 text-[10.5px] font-medium text-[#64748B] ring-1 ring-[#E2E8F0]">
              Frecuencia: Diario
            </span>
          </div>
          <h3 className="text-[18px] font-bold tracking-[-0.02em] text-[#111827]">
            Euro / Dólar (EUR/USD), Índice Dólar (UUP) y Cobre / Oro (CPER / GLD)
          </h3>
          <p className="text-[12.5px] text-[#64748B]">
            Señal cambiaria para inversor en euros (cobertura vs. sin cubrir), pulso diario de liquidez dólar y demanda industrial frente a refugio
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {eurusd_signal && (
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${signalPill(
                eurusd_signal.tone
              )}`}
            >
              {eurusd_signal.label}
            </span>
          )}
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${signalPill(
              dollar_signal.tone
            )}`}
          >
            {dollar_signal.label}
          </span>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${signalPill(
              copper_gold_signal.tone
            )}`}
          >
            {copper_gold_signal.label}
          </span>
        </div>
      </div>

      {/* KPIs */}
      <div className="mt-3.5 grid grid-cols-1 gap-3 rounded-xl bg-[#F5F6F8] px-4 py-3 md:grid-cols-3">
        {hasEurUsd && (
          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Euro / Dólar (EUR/USD · 3M: {formatSigned(kpis.eurusd_roc_3m_pct, "%", 1)})
            </div>
            <div className="text-[22px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.eurusd_price!.toFixed(4)}
              <span className="ml-2 text-xs font-medium text-[#6B7280]">
                (vs SMA200: {formatSigned(kpis.eurusd_dist_sma200_pct, "%", 1)} · P{kpis.eurusd_2y_pct?.toFixed(0) ?? "—"})
              </span>
            </div>
            {(kpis.qqq_eur_roc_3m_pct != null || kpis.smh_eur_roc_3m_pct != null) && (
              <div className="mt-1 text-[11px] text-[#475569] tabular-nums">
                Impacto 3M en EUR: QQQ{" "}
                <strong>{formatSigned(kpis.qqq_eur_roc_3m_pct, "%", 1)}</strong>{" "}
                <span className="text-[#64748B]">(USD {formatSigned(kpis.qqq_roc_3m_pct, "%", 1)})</span> · SMH{" "}
                <strong>{formatSigned(kpis.smh_eur_roc_3m_pct, "%", 1)}</strong>
              </div>
            )}
          </div>
        )}

        <div>
          <div className="text-[11px] font-medium text-[#6B7280]">
            Dólar EE. UU. (UUP · 3M)
          </div>
          <div className="text-[22px] leading-tight font-bold text-[#111827] tabular-nums">
            {formatSigned(kpis.uup_roc_3m_pct, "%", 1)}
            <span className="ml-2 text-xs font-medium text-[#6B7280]">
              (vs SMA 200: {formatSigned(kpis.uup_dist_sma200_pct, "%", 1)} · P{kpis.uup_2y_pct?.toFixed(0) ?? "—"})
            </span>
          </div>
        </div>

        <div>
          <div className="text-[11px] font-medium text-[#6B7280]">
            Ratio Cobre / Oro (CPER/GLD · 3M)
          </div>
          <div className="text-[22px] leading-tight font-bold text-[#111827] tabular-nums">
            {formatSigned(kpis.copper_gold_roc_3m_pct, "%", 1)}
            <span className="ml-2 text-xs font-medium text-[#6B7280]">
              (Percentil 2A: P{kpis.copper_gold_2y_pct?.toFixed(0) ?? "—"})
            </span>
          </div>
        </div>
      </div>

      {/* Recomendación táctica de cobertura EUR/USD */}
      {eurusd_signal && (
        <div className="mt-3 rounded-xl border border-[#DCE4EE] bg-[#F8FAFD] px-4 py-2.5 text-[12.5px] leading-snug text-[#1E293B]">
          <strong className="text-[#162C4E]">Guía de divisa (EUR/USD): </strong>
          {eurusd_signal.action_note}
        </div>
      )}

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

          <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-[11.5px] text-[#6B7280]">
            <span>Evolución comparada (inicio de periodo = 100 · 5 años)</span>
            <span className="flex flex-wrap items-center gap-3 text-[11px]">
              {hasEurUsd && (
                <span className="inline-flex items-center gap-1">
                  <span className="h-0.5 w-3 bg-[#0D9488]" /> EUR/USD
                </span>
              )}
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#1E3A5F]" /> Dólar (UUP)
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#D97706]" /> Cobre / Oro (CPER/GLD)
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
                <ReferenceLine y={100} stroke="#CBD5E1" strokeDasharray="3 3" />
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
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const labels: Record<string, string> = {
                      eurusd_base100: "EUR/USD (base 100)",
                      uup_base100: "Dólar UUP (base 100)",
                      copper_gold_base100: "Cobre/Oro (base 100)",
                    };
                    return [Number(value).toFixed(1), labels[String(name)] || String(name)];
                  }}
                />
                {hasEurUsd && (
                  <Line
                    type="monotone"
                    dataKey="eurusd_base100"
                    stroke="#0D9488"
                    strokeWidth={1.7}
                    dot={false}
                    isAnimationActive={false}
                    connectNulls
                  />
                )}
                <Line
                  type="monotone"
                  dataKey="uup_base100"
                  stroke="#1E3A5F"
                  strokeWidth={1.6}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="copper_gold_base100"
                  stroke="#D97706"
                  strokeWidth={1.6}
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
      )}

      {/* Lectura */}
      <div className="mt-3.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 text-[13px] leading-relaxed text-[#1F2937]">
        {narrative}
      </div>

      {/* Leyenda */}
      <div className="mt-2.5 rounded-xl border border-[#EEF0F4] bg-white px-4 py-2.5">
        <div className="mb-1.5 flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.06em] text-[#64748B] uppercase">
          <BookOpen className="h-3.5 w-3.5 text-[#64748B]" />
          <span>Leyenda de siglas y términos</span>
        </div>
        <dl className="grid grid-cols-1 gap-x-6 gap-y-1 text-[12px] leading-snug text-[#4B5563] sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="inline font-semibold text-[#111827]">EUR/USD: </dt>
            <dd className="inline">Dólares por 1 euro; percentil bajo = dólar caro (valorar cobertura EUR en compras nuevas).</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-[#111827]">UUP: </dt>
            <dd className="inline">ETF del índice Dólar EE. UU.; subidas rápidas endurecen la liquidez global.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-[#111827]">CPER / GLD: </dt>
            <dd className="inline">Ratio cobre industrial / oro refugio; termómetro diario del ciclo global.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-[#111827]">Base 100: </dt>
            <dd className="inline">Las tres series arrancan en 100 hace 5 años para comparar su dirección relativa.</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
