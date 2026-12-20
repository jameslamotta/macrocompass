"use client";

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
import { ChartCard } from "@/components/ChartCard";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES, formatSigned } from "@/lib/api";
import type { RealRatesModuleData } from "@/lib/types";

export function RealRatesModule({ data }: { data: RealRatesModuleData }) {
  const { kpis, series, cycle_label, policy_stance } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");

  const cycleBadgeClass =
    cycle_label === "Alerta Recesión"
      ? "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]"
      : cycle_label === "Presión de Tipos"
      ? "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]"
      : "bg-[#ECFDF5] text-[#15803D] border-[#BBF7D0]";

  const shock3mHot = (kpis.dfii10_chg_3m_bp ?? 0) >= 35;
  const shock1mHot = (kpis.dfii10_chg_1m_bp ?? 0) >= 35;
  const policyHawkish = (kpis.policy_spread_bp ?? 0) >= 40;
  const policyDovish = (kpis.policy_spread_bp ?? 0) <= -40;

  return (
    <ChartCard
      id={data.id}
      number={data.number}
      title={data.title}
      subtitle={data.subtitle}
      weight={data.weight}
      score={data.score}
      category={data.category}
      categoryLabel={data.category_label}
      pillar3p={data.pillar_3p}
      pillarLabel={data.pillar_label}
      sentiment={data.sentiment}
      interpretation={data.interpretation}
      sectionAnalysis={data.section_analysis}
      sentimentExplanation={data.sentiment_explanation}
      freshness={data.freshness}
      badge={
        <span
          className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${cycleBadgeClass}`}
        >
          {policy_stance ? `Fed: ${policy_stance}` : `Ciclo: ${cycle_label}`}
        </span>
      }
      kpis={
        <div className="flex flex-wrap items-baseline gap-x-7 gap-y-2 rounded-xl bg-[#F5F6F8] px-4 py-3">
          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Tipo Real 10A (DFII10)
            </div>
            <div className="text-[24px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.dfii10 !== null ? `${kpis.dfii10.toFixed(2)}%` : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Δ DFII10 (1M / 3M)
            </div>
            <div className="flex items-baseline gap-2 text-[19px] leading-tight font-bold tabular-nums">
              <span className={shock1mHot ? "text-[#B91C1C]" : "text-[#111827]"}>
                {formatSigned(kpis.dfii10_chg_1m_bp, " pb", 0)}
                <span className="ml-1 text-[11px] font-normal text-[#6B7280]">
                  1M
                </span>
              </span>
              <span className="text-[#CBD5E1]">·</span>
              <span className={shock3mHot ? "text-[#B91C1C]" : "text-[#111827]"}>
                {formatSigned(kpis.dfii10_chg_3m_bp, " pb", 0)}
                <span className="ml-1 text-[11px] font-normal text-[#6B7280]">
                  3M
                </span>
              </span>
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Sesgo Fed (DGS2 − EFFR)
            </div>
            <div
              className={`text-[20px] leading-tight font-bold tabular-nums ${
                policyHawkish
                  ? "text-[#B91C1C]"
                  : policyDovish
                  ? "text-[#15803D]"
                  : "text-[#111827]"
              }`}
            >
              {formatSigned(kpis.policy_spread_bp, " pb", 0)}
              {kpis.dgs2 !== null && kpis.effr !== null && (
                <span className="ml-1.5 text-[11px] font-normal text-[#6B7280]">
                  (2A {kpis.dgs2.toFixed(2)}% vs EFFR {kpis.effr.toFixed(2)}%)
                </span>
              )}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Curva 10Y-2Y (T10Y2Y)
            </div>
            <div
              className={`text-[20px] leading-tight font-bold tabular-nums ${
                (kpis.t10y2y ?? 0) < 0 ? "text-[#B45309]" : "text-[#111827]"
              }`}
            >
              {formatSigned(kpis.t10y2y, "%", 2)}
            </div>
          </div>
        </div>
      }
    >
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

      <div className="grid grid-cols-1 gap-4 select-none lg:grid-cols-2">
        {/* Izquierda: Nivel DFII10, EFFR, DGS2 y Curva 10Y-2Y */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>Tipo Real 10A (DFII10), Fed Funds (EFFR) y Treasury 2A (%)</span>
            <span className="flex items-center gap-2.5 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#2573C2]" /> DFII10
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#0F766E]" /> DGS2
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#9CA3AF]" /> EFFR
              </span>
            </span>
          </div>
          <div className="h-[215px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="rates-sync"
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceLine y={0} stroke="#CBD5E1" strokeDasharray="3 3" />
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
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => `${Number(v).toFixed(1)}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const labels: Record<string, string> = {
                      dfii10: "DFII10 (Real 10A)",
                      dgs2: "Treasury 2A (DGS2)",
                      effr: "Fed Funds (EFFR)",
                    };
                    return [`${Number(value).toFixed(2)}%`, labels[String(name)] || String(name)];
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="dfii10"
                  stroke="#2573C2"
                  strokeWidth={1.75}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="dgs2"
                  stroke="#0F766E"
                  strokeWidth={1.45}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="effr"
                  stroke="#9CA3AF"
                  strokeWidth={1.35}
                  strokeDasharray="3 2"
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

        {/* Derecha: Presión monetaria en pb — Δ 3M DFII10 y Sesgo Fed (DGS2 - EFFR) */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>Presión monetaria (pb): Sesgo Fed (DGS2−EFFR) y Δ 3M DFII10</span>
            <span className="flex items-center gap-2.5 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#1E3A5F]" /> Δ3M DFII10
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#D97706]" /> DGS2−EFFR
              </span>
            </span>
          </div>
          <div className="h-[215px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="rates-sync"
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceArea y1={40} y2={240} fill="#DC2626" fillOpacity={0.075} />
                <ReferenceArea y1={-200} y2={-40} fill="#16A34A" fillOpacity={0.075} />
                <ReferenceLine y={40} stroke="#DC2626" strokeOpacity={0.35} strokeDasharray="3 3" />
                <ReferenceLine y={0} stroke="#CBD5E1" />
                <ReferenceLine y={-40} stroke="#16A34A" strokeOpacity={0.35} strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  ticks={zoom.ticks}
                  tickFormatter={zoom.tickFormatter}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  width={50}
                  domain={["auto", "auto"]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => `${v} bp`}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const num = Number(value);
                    return [
                      `${num >= 0 ? "+" : ""}${num.toFixed(0)} pb`,
                      name === "chg_3m_bp" ? "Δ 3M DFII10" : "Sesgo Fed (DGS2−EFFR)",
                    ];
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="chg_3m_bp"
                  stroke="#1E3A5F"
                  strokeWidth={1.6}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="policy_spread_bp"
                  stroke="#D97706"
                  strokeWidth={1.45}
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
    </ChartCard>
  );
}
