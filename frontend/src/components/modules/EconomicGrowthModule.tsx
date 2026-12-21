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
import { ConceptText } from "@/components/ConceptText";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES, formatSigned } from "@/lib/api";
import type { EconomicGrowthModuleData } from "@/lib/types";

export function EconomicGrowthModule({ data }: { data: EconomicGrowthModuleData }) {
  const { kpis, series } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");

  const isRecession = (kpis.sahm ?? 0) >= 0.5 || (kpis.cfnai ?? 0) <= -0.7;
  const isBoom = (kpis.cfnai ?? 0) >= 0.5;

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
        isRecession ? (
          <span className="rounded-full border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-semibold text-[#15803D]">
            Contracción / Riesgo Recesión
          </span>
        ) : isBoom ? (
          <span className="rounded-full border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-0.5 text-[11px] font-semibold text-[#B91C1C]">
            Expansión Caliente
          </span>
        ) : undefined
      }
      kpis={
        <div className="flex flex-wrap items-baseline gap-x-7 gap-y-2 rounded-xl bg-[#F5F6F8] px-4 py-3">
          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Chicago Fed CFNAI-MA3
            </div>
            <div
              className={`text-[24px] leading-tight font-bold tabular-nums ${
                (kpis.cfnai ?? 0) <= -0.7
                  ? "text-[#15803D]"
                  : (kpis.cfnai ?? 0) >= 0.5
                  ? "text-[#B91C1C]"
                  : "text-[#111827]"
              }`}
            >
              {formatSigned(kpis.cfnai, "", 2)}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Prod. Industrial (YoY)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {formatSigned(kpis.indpro_yoy_pct, "%", 1)}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Permisos Vivienda (YoY)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {formatSigned(kpis.permit_yoy_pct, "%", 1)}
            </div>
          </div>

          {kpis.wei != null && (
            <div>
              <div className="text-[11px] font-medium text-[#6B7280]">
                Actividad Semanal (WEI)
              </div>
              <div
                className={`text-[20px] leading-tight font-bold tabular-nums ${
                  kpis.wei < 0 ? "text-[#15803D]" : "text-[#111827]"
                }`}
              >
                {formatSigned(kpis.wei, "%", 2)}
                {kpis.wei_4w_ma != null && (
                  <span className="ml-1.5 text-[11px] font-normal text-[#6B7280]">
                    (4S {formatSigned(kpis.wei_4w_ma, "%", 2)})
                  </span>
                )}
              </div>
            </div>
          )}

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Paro Semanal (ICSA 4S)
            </div>
            <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
              {kpis.icsa_4w_k !== null ? `${kpis.icsa_4w_k.toFixed(0)}k` : "N/D"}
              <span className="ml-1.5 text-[11px] font-normal text-[#6B7280]">
                ({kpis.icsa_yoy_pct != null ? `${formatSigned(kpis.icsa_yoy_pct, "%", 1)} YoY` : `${formatSigned(kpis.icsa_vs_52w_min_pct, "%", 0)} vs mín. 52S`})
              </span>
            </div>
          </div>

          {kpis.ccsa_4w_k != null && (
            <div>
              <div className="text-[11px] font-medium text-[#6B7280]">
                Paro Continuado (CCSA 4S)
              </div>
              <div className="text-[20px] leading-tight font-bold text-[#111827] tabular-nums">
                {`${kpis.ccsa_4w_k.toFixed(0)}k`}
                {kpis.ccsa_yoy_pct != null && (
                  <span className="ml-1.5 text-[11px] font-normal text-[#6B7280]">
                    ({formatSigned(kpis.ccsa_yoy_pct, "%", 1)} YoY)
                  </span>
                )}
              </div>
            </div>
          )}

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              <ConceptText text="Regla de Sahm" showIcon />
            </div>
            <div
              className={`text-[20px] leading-tight font-bold tabular-nums ${
                (kpis.sahm ?? 0) >= 0.5 ? "text-[#B91C1C]" : "text-[#15803D]"
              }`}
            >
              {kpis.sahm !== null ? kpis.sahm.toFixed(2) : "N/D"}
              <span className="ml-1 text-[11px] font-normal text-[#6B7280]">
                (≥ 0.50)
              </span>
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
        {/* Izquierda: CFNAI-MA3 y Regla de Sahm */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>
              <ConceptText text="Actividad Chicago Fed (CFNAI-MA3) y Regla de Sahm (eje der.)" />
            </span>
            <span className="flex items-center gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#2573C2]" /> CFNAI
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#D97706]" /> Sahm
              </span>
            </span>
          </div>
          <div className="h-[215px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="growth-sync"
                margin={{ top: 8, right: 8, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceArea yAxisId="left" y1={0.5} y2={2.5} fill="#DC2626" fillOpacity={0.07} />
                <ReferenceArea yAxisId="left" y1={-3.5} y2={-0.7} fill="#16A34A" fillOpacity={0.08} />
                <ReferenceLine yAxisId="left" y={0} stroke="#CBD5E1" strokeDasharray="3 3" />
                <ReferenceLine yAxisId="left" y={-0.7} stroke="#16A34A" strokeOpacity={0.45} strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  ticks={zoom.ticks}
                  tickFormatter={zoom.tickFormatter}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="left"
                  width={42}
                  domain={[-1.5, 1.5]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => Number(v).toFixed(1)}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  width={36}
                  domain={[-0.2, 1.0]}
                  tick={{ fill: "#B45309", fontSize: 10.5 }}
                  tickFormatter={(v) => Number(v).toFixed(1)}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const num = Number(value);
                    if (name === "cfnai") return [num.toFixed(2), "CFNAI-MA3"];
                    return [num.toFixed(2), "Regla de Sahm"];
                  }}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="cfnai"
                  stroke="#2573C2"
                  strokeWidth={1.7}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="sahm"
                  stroke="#D97706"
                  strokeWidth={1.35}
                  dot={false}
                  isAnimationActive={false}
                />
                {zoom.refAreaLeft && zoom.refAreaRight && (
                  <ReferenceArea
                    yAxisId="left"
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

        {/* Derecha: Producción Industrial YoY (%), WEI semanal (%) y Peticiones de Paro 4S (miles) */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>INDPRO (% YoY), WEI semanal (%) y Paro ICSA 4S (eje der.)</span>
            <span className="flex flex-wrap items-center gap-2.5 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#1E3A5F]" /> INDPRO
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#7C3AED]" /> WEI
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#0F766E]" /> ICSA 4S
              </span>
            </span>
          </div>
          <div className="h-[215px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="growth-sync"
                margin={{ top: 8, right: 8, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceLine yAxisId="left" y={0} stroke="#CBD5E1" strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  ticks={zoom.ticks}
                  tickFormatter={zoom.tickFormatter}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="left"
                  width={44}
                  domain={["auto", "auto"]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => `${Number(v).toFixed(0)}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  width={44}
                  domain={["auto", "auto"]}
                  tick={{ fill: "#0F766E", fontSize: 10.5 }}
                  tickFormatter={(v) => `${Number(v).toFixed(0)}k`}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const num = Number(value);
                    if (name === "indpro_yoy") return [`${num >= 0 ? "+" : ""}${num.toFixed(1)}%`, "INDPRO YoY"];
                    if (name === "wei") return [`${num >= 0 ? "+" : ""}${num.toFixed(2)}%`, "WEI semanal"];
                    return [`${num.toFixed(0)}k`, "Paro ICSA 4S"];
                  }}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="indpro_yoy"
                  stroke="#1E3A5F"
                  strokeWidth={1.65}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="wei"
                  stroke="#7C3AED"
                  strokeWidth={1.35}
                  dot={false}
                  connectNulls
                  isAnimationActive={false}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="icsa_4w_k"
                  stroke="#0F766E"
                  strokeWidth={1.45}
                  dot={false}
                  isAnimationActive={false}
                />
                {zoom.refAreaLeft && zoom.refAreaRight && (
                  <ReferenceArea
                    yAxisId="left"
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
