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
import type { InflationModuleData } from "@/lib/types";

export function InflationModule({ data }: { data: InflationModuleData }) {
  const { kpis, series } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");

  const isHot =
    (kpis.core_pce_yoy_pct ?? 0) >= 2.8 || (kpis.t5yie ?? 0) >= 2.6;
  const isCool =
    (kpis.core_pce_yoy_pct ?? 9) <= 2.1 && (kpis.t5yie ?? 9) <= 2.2;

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
        isHot ? (
          <span className="rounded-full border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-0.5 text-[11px] font-semibold text-[#B91C1C]">
            Presión Inflacionaria (&gt; 2.8%)
          </span>
        ) : isCool ? (
          <span className="rounded-full border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-semibold text-[#15803D]">
            Desinflación en Objetivo
          </span>
        ) : undefined
      }
      kpis={
        <div className="flex flex-wrap items-baseline gap-x-7 gap-y-2 rounded-xl bg-[#F5F6F8] px-4 py-3">
          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Core PCE (YoY · Fed)
            </div>
            <div
              className={`text-[24px] leading-tight font-bold tabular-nums ${
                (kpis.core_pce_yoy_pct ?? 2) >= 2.8
                  ? "text-[#B91C1C]"
                  : (kpis.core_pce_yoy_pct ?? 2) <= 2.1
                  ? "text-[#15803D]"
                  : "text-[#111827]"
              }`}
            >
              {kpis.core_pce_yoy_pct !== null ? `${kpis.core_pce_yoy_pct.toFixed(2)}%` : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Core PCE (3M anual.)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.core_pce_3m_ann_pct !== null ? `${kpis.core_pce_3m_ann_pct.toFixed(2)}%` : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Core CPI (YoY)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.core_cpi_yoy_pct !== null ? `${kpis.core_cpi_yoy_pct.toFixed(2)}%` : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Breakeven 5A (T5YIE)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.t5yie !== null ? `${kpis.t5yie.toFixed(2)}%` : "N/D"}
              <span className="ml-1.5 text-[11px] font-normal text-[#6B7280]">
                ({formatSigned(kpis.t5yie_chg_3m_bp, " pb", 0)} 3M)
              </span>
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              5Y5Y Forward (T5YIFR)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.t5yifr !== null ? `${kpis.t5yifr.toFixed(2)}%` : "N/D"}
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
        {/* Izquierda: Core PCE YoY, Core PCE 3M anual. y Core CPI YoY vs Objetivo Fed 2.0% */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>Inflación subyacente (% YoY) vs. objetivo Fed (2.0%)</span>
            <span className="flex items-center gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#2573C2]" /> Core PCE
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#9CA3AF]" /> Core CPI
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#D97706]" /> PCE 3M
              </span>
            </span>
          </div>
          <div className="h-[215px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="inflation-sync"
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceArea y1={2.8} y2={8} fill="#DC2626" fillOpacity={0.07} />
                <ReferenceArea y1={0} y2={2.0} fill="#16A34A" fillOpacity={0.07} />
                <ReferenceLine y={2.0} stroke="#16A34A" strokeOpacity={0.55} strokeDasharray="3 3" />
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
                  domain={[0.5, "auto"]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => `${Number(v).toFixed(1)}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const labels: Record<string, string> = {
                      core_pce_yoy: "Core PCE YoY",
                      core_cpi_yoy: "Core CPI YoY",
                      core_pce_3m_ann: "Core PCE 3M anual.",
                    };
                    return [`${Number(value).toFixed(2)}%`, labels[String(name)] || String(name)];
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="core_pce_yoy"
                  stroke="#2573C2"
                  strokeWidth={1.8}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="core_cpi_yoy"
                  stroke="#9CA3AF"
                  strokeWidth={1.35}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="core_pce_3m_ann"
                  stroke="#D97706"
                  strokeWidth={1.2}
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

        {/* Derecha: Expectativas diarias de inflación implícita (T5YIE y T5YIFR) */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>Expectativas de mercado diarias: Breakevens 5A y 5Y5Y Forward (%)</span>
            <span className="flex items-center gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#1E3A5F]" /> T5YIE (5A)
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#0F766E]" /> T5YIFR (5Y5Y)
              </span>
            </span>
          </div>
          <div className="h-[215px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="inflation-sync"
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceArea y1={2.6} y2={4.2} fill="#DC2626" fillOpacity={0.075} />
                <ReferenceArea y1={0.8} y2={1.8} fill="#16A34A" fillOpacity={0.075} />
                <ReferenceLine y={2.0} stroke="#CBD5E1" strokeDasharray="3 3" />
                <ReferenceLine y={2.6} stroke="#DC2626" strokeOpacity={0.35} strokeDasharray="3 3" />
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
                  domain={[1.0, 3.8]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => `${Number(v).toFixed(1)}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => [
                    `${Number(value).toFixed(2)}%`,
                    name === "t5yie" ? "Breakeven 5A (T5YIE)" : "5Y5Y Forward (T5YIFR)",
                  ]}
                />
                <Line
                  type="monotone"
                  dataKey="t5yie"
                  stroke="#1E3A5F"
                  strokeWidth={1.65}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="t5yifr"
                  stroke="#0F766E"
                  strokeWidth={1.4}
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
