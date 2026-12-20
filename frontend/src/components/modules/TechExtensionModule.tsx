"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard } from "@/components/ChartCard";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES, formatSigned } from "@/lib/api";
import type { TechExtensionModuleData } from "@/lib/types";

export function TechExtensionModule({ data }: { data: TechExtensionModuleData }) {
  const { kpis, series } = data;
  const zoom = useChartZoom(series, ["3M", "6M", "1A", "2A", "Todo"], "Todo");
  const lastPoint = zoom.visibleData[zoom.visibleData.length - 1];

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
      kpis={
        <div className="flex flex-wrap items-baseline gap-x-8 gap-y-2 rounded-xl bg-[#F5F6F8] px-4 py-3">
          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              QQQ vs SMA 200
            </div>
            <div
              className={`text-[26px] leading-tight font-bold tabular-nums ${
                (kpis.qqq_dist_sma200_pct ?? 0) > 16
                  ? "text-[#B91C1C]"
                  : (kpis.qqq_dist_sma200_pct ?? 0) < -10
                  ? "text-[#15803D]"
                  : "text-[#111827]"
              }`}
            >
              {formatSigned(kpis.qqq_dist_sma200_pct, "%", 1)}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              SMH (Semis) vs SMA 200
            </div>
            <div
              className={`text-[26px] leading-tight font-bold tabular-nums ${
                (kpis.smh_dist_sma200_pct ?? 0) > 25
                  ? "text-[#B91C1C]"
                  : (kpis.smh_dist_sma200_pct ?? 0) < -15
                  ? "text-[#15803D]"
                  : "text-[#111827]"
              }`}
            >
              {formatSigned(kpis.smh_dist_sma200_pct, "%", 1)}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              {kpis.iwf_iwd_5y_pct != null
                ? "IWF / IWD (Growth vs Value · P5A)"
                : "IWF / IWD (Growth vs Value · 2A)"}
            </div>
            <div
              className={`text-[26px] leading-tight font-bold tabular-nums ${
                (kpis.iwf_iwd_5y_pct ?? kpis.iwf_iwd_2y_minmax ?? 50) >= 80
                  ? "text-[#B91C1C]"
                  : (kpis.iwf_iwd_5y_pct ?? kpis.iwf_iwd_2y_minmax ?? 50) < 25
                  ? "text-[#15803D]"
                  : "text-[#111827]"
              }`}
            >
              {(kpis.iwf_iwd_5y_pct ?? kpis.iwf_iwd_2y_minmax) !== null
                ? `${(kpis.iwf_iwd_5y_pct ?? kpis.iwf_iwd_2y_minmax)!.toFixed(0)} / 100`
                : "N/D"}
            </div>
          </div>

          {kpis.qqq_rsi14 != null && (
            <div>
              <div className="text-[11px] font-medium text-[#6B7280]">
                QQQ RSI (14d)
              </div>
              <div
                className={`text-[22px] leading-tight font-bold tabular-nums ${
                  kpis.qqq_rsi14 >= 70
                    ? "text-[#B91C1C]"
                    : kpis.qqq_rsi14 <= 32
                    ? "text-[#15803D]"
                    : "text-[#111827]"
                }`}
              >
                {kpis.qqq_rsi14.toFixed(1)}
              </div>
            </div>
          )}

          <div className="ml-auto hidden text-right text-[11px] text-[#6B7280] sm:block">
            <div>Euforia: QQQ &gt; +16% · SMH &gt; +25% · Growth &gt; 85</div>
            <div>Capitulación: QQQ &lt; -10% · SMH &lt; -15%</div>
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
        {/* Izquierda: QQQ y SMH % sobre SMA 200 */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>Distancia porcentual respecto a SMA 200 (%)</span>
            <span className="flex items-center gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#2573C2]" /> QQQ
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-0.5 w-3 bg-[#0F766E]" /> SMH
              </span>
            </span>
          </div>
          <div className="h-[220px] w-full cursor-crosshair">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="tech-ext-sync"
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceArea y1={16} y2={60} fill="#DC2626" fillOpacity={0.075} />
                <ReferenceArea y1={-40} y2={-10} fill="#16A34A" fillOpacity={0.08} />
                <ReferenceLine y={16} stroke="#DC2626" strokeOpacity={0.35} strokeDasharray="3 3" />
                <ReferenceLine y={0} stroke="#CBD5E1" />
                <ReferenceLine y={-10} stroke="#16A34A" strokeOpacity={0.4} strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  ticks={zoom.ticks}
                  tickFormatter={zoom.tickFormatter}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  width={48}
                  domain={[-35, 45]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  tickFormatter={(v) => `${Math.round(Number(v))}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value, name) => {
                    const num = Number(value);
                    return [
                      `${num >= 0 ? "+" : ""}${num.toFixed(1)}%`,
                      name === "qqq_dist" ? "QQQ vs SMA200" : "SMH vs SMA200",
                    ];
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="qqq_dist"
                  stroke="#2573C2"
                  strokeWidth={1.7}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="smh_dist"
                  stroke="#0F766E"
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

        {/* Derecha: IWF/IWD 0-100 con bandas roja >80 y verde <25 */}
        <div>
          <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11.5px] text-[#6B7280]">
            <span>Ratio Growth / Value (IWF / IWD) · rango móvil 2 años (0–100)</span>
            <span className="text-[11px] text-[#B91C1C]">alerta tech &gt; 90</span>
          </div>
          <div className="relative h-[220px] w-full cursor-crosshair">
            <span className="pointer-events-none absolute top-2.5 left-12 z-10 text-[10px] font-medium text-[#B91C1C]/80">
              rojo = growth estirado (&gt;80)
            </span>
            <span className="pointer-events-none absolute right-10 bottom-8 z-10 text-[10px] font-medium text-[#15803D]/85">
              verde = lavado (&lt;25)
            </span>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={zoom.visibleData}
                syncId="tech-ext-sync"
                margin={{ top: 8, right: 38, left: 0, bottom: 0 }}
                {...zoom.dragHandlers}
              >
                <CartesianGrid stroke="#EFEFEF" vertical={false} />
                <ReferenceArea y1={80} y2={100} fill="#DC2626" fillOpacity={0.08} />
                <ReferenceArea y1={0} y2={25} fill="#16A34A" fillOpacity={0.09} />
                <XAxis
                  dataKey="date"
                  ticks={zoom.ticks}
                  tickFormatter={zoom.tickFormatter}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  width={38}
                  domain={[0, 100]}
                  ticks={[0, 25, 50, 80, 100]}
                  tick={{ fill: "#8B929E", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  labelFormatter={(l) => formatDateES(String(l))}
                  formatter={(value) => [`${Number(value).toFixed(0)} / 100`, "IWF/IWD (2A)"]}
                />
                <Line
                  type="monotone"
                  dataKey="iwf_iwd_0_100"
                  stroke="#2573C2"
                  strokeWidth={1.65}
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
                {lastPoint && lastPoint.iwf_iwd_0_100 !== null && (
                  <ReferenceDot
                    x={lastPoint.date}
                    y={lastPoint.iwf_iwd_0_100}
                    r={4}
                    fill="#111827"
                    stroke="#FFFFFF"
                    strokeWidth={1.5}
                    label={{
                      value: `${lastPoint.iwf_iwd_0_100.toFixed(0)}`,
                      position: "right",
                      fill: "#111827",
                      fontSize: 12,
                      fontWeight: 700,
                    }}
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
