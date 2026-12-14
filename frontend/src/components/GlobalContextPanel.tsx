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
  const { kpis, dollar_signal, copper_gold_signal, narrative, series } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");

  return (
    <section
      id="global-context-panel"
      aria-label="Contexto global diario: Dólar estadounidense y ratio Cobre sobre Oro"
      className="rounded-2xl border border-[#E6E8EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#0F766E] text-white">
              <Globe className="h-3.5 w-3.5" />
            </span>
            <span className="text-[11px] font-bold tracking-[0.07em] text-[#0F766E] uppercase">
              Contexto Global Diario · Informativo (sin peso en el Score)
            </span>
            <span className="rounded-md bg-[#F8FAFC] px-2 py-0.5 text-[10.5px] font-medium text-[#64748B] ring-1 ring-[#E2E8F0]">
              Frecuencia: Diario
            </span>
          </div>
          <h3 className="text-[18px] font-bold tracking-[-0.02em] text-[#111827]">
            Dólar EE. UU. (UUP) y Termómetro Cíclico Cobre / Oro (CPER / GLD)
          </h3>
          <p className="text-[12.5px] text-[#64748B]">
            Pulso diario de liquidez global (dólar) y apetito industrial frente a refugio (cobre/oro), sin el retardo de los datos macro mensuales
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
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
      <div className="mt-3.5 flex flex-wrap items-baseline gap-x-8 gap-y-2 rounded-xl bg-[#F5F6F8] px-4 py-3">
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

          <div className="mb-1 flex items-center justify-between text-[11.5px] text-[#6B7280]">
            <span>Evolución comparada (inicio de periodo = 100 · 5 años)</span>
            <span className="flex items-center gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#1E3A5F]" /> Dólar (UUP)
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#D97706]" /> Cobre / Oro (CPER/GLD)
              </span>
            </span>
          </div>

          <div className="h-[200px] w-full cursor-crosshair select-none">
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
                  formatter={(value, name) => [
                    Number(value).toFixed(1),
                    name === "uup_base100" ? "Dólar UUP (base 100)" : "Cobre/Oro (base 100)",
                  ]}
                />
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
        <dl className="grid grid-cols-1 gap-x-6 gap-y-1 text-[12px] leading-snug text-[#4B5563] sm:grid-cols-3">
          <div>
            <dt className="inline font-semibold text-[#111827]">UUP: </dt>
            <dd className="inline">ETF del índice Dólar EE. UU.; subidas rápidas endurecen la liquidez global.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-[#111827]">CPER / GLD: </dt>
            <dd className="inline">Ratio entre cobre industrial (CPER) y oro refugio (GLD); termómetro diario del ciclo global.</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-[#111827]">Base 100: </dt>
            <dd className="inline">Ambas series arrancan en 100 hace 5 años para comparar su dirección relativa.</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
