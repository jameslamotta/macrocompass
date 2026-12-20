"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard } from "@/components/ChartCard";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES } from "@/lib/api";
import type { CyclicalsModuleData } from "@/lib/types";

function pctTone(v: number | null | undefined): string {
  if (v === null || v === undefined) return "text-[#111827]";
  if (v >= 80) return "text-[#B91C1C]";
  if (v <= 25) return "text-[#15803D]";
  return "text-[#111827]";
}

export function CyclicalsDefensivesModule({
  data,
}: {
  data: CyclicalsModuleData;
}) {
  const { kpis, series } = data;
  const zoom = useChartZoom(series, ["6M", "1A", "2A", "5A", "10A", "Todo"], "Todo");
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
        <div className="flex flex-wrap items-baseline gap-x-7 gap-y-2 rounded-xl bg-[#F5F6F8] px-4 py-3">
          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              Cíclicos / Defensivos (P3A · MA5)
            </div>
            <div className={`text-[24px] leading-tight font-bold tabular-nums ${pctTone(kpis.ma5_0_100)}`}>
              {kpis.ma5_0_100 !== null ? `${kpis.ma5_0_100.toFixed(0)} / 100` : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              {kpis.spy_ief_3m_score != null
                ? "Bolsa vs. Bonos (SPY/IEF · 3M)"
                : "Bolsa vs. Bonos (SPY/TLT · P2A)"}
            </div>
            <div
              className={`text-[20px] leading-tight font-bold tabular-nums ${pctTone(
                kpis.spy_ief_3m_score ?? kpis.spy_tlt_2y_pct
              )}`}
            >
              {kpis.spy_ief_3m_score != null
                ? `${kpis.spy_ief_3m_score.toFixed(0)} / 100`
                : kpis.spy_tlt_2y_pct !== null && kpis.spy_tlt_2y_pct !== undefined
                ? `${kpis.spy_tlt_2y_pct.toFixed(0)}%`
                : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              {kpis.iwm_spy_3y_pct != null
                ? "Small vs. Large (IWM/SPY · P3A)"
                : "Tech vs. Consumo Básico (XLK/XLP · P2A)"}
            </div>
            <div
              className={`text-[20px] leading-tight font-bold tabular-nums ${pctTone(
                kpis.iwm_spy_3y_pct ?? kpis.xlk_xlp_2y_pct
              )}`}
            >
              {kpis.iwm_spy_3y_pct != null
                ? `${kpis.iwm_spy_3y_pct.toFixed(0)}%`
                : kpis.xlk_xlp_2y_pct !== null
                ? `${kpis.xlk_xlp_2y_pct.toFixed(0)}%`
                : "N/D"}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-medium text-[#6B7280]">
              {kpis.eem_spy_3y_pct != null
                ? "Emergentes vs. EE. UU. (EEM/SPY · P3A)"
                : "Emergentes vs. EE. UU. (EEM/SPY · P2A)"}
            </div>
            <div
              className={`text-[20px] leading-tight font-bold tabular-nums ${pctTone(
                kpis.eem_spy_3y_pct ?? kpis.eem_spy_2y_pct
              )}`}
            >
              {(kpis.eem_spy_3y_pct ?? kpis.eem_spy_2y_pct) != null
                ? `${(kpis.eem_spy_3y_pct ?? kpis.eem_spy_2y_pct)!.toFixed(0)}%`
                : "N/D"}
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

      {/* Gráfico editorial fiel a la captura "Cyclicals Against Defensives" con bandas 25 / 80 y zoom */}
      <div className="relative h-[265px] w-full cursor-crosshair select-none">
        <span className="pointer-events-none absolute top-2.5 left-11 z-10 text-[10.5px] font-medium text-[#B91C1C]/80">
          rojo (&gt;80) = estirado, recortar cíclicos hacia defensivos
        </span>
        <span className="pointer-events-none absolute right-14 bottom-8 z-10 text-[10.5px] font-medium text-[#15803D]/85">
          verde (&lt;25) = lavado, comprar cíclicos
        </span>

        <ResponsiveContainer width="100%" height="100%">
          <LineChart
            data={zoom.visibleData}
            margin={{ top: 8, right: 44, left: 0, bottom: 0 }}
            {...zoom.dragHandlers}
          >
            <CartesianGrid stroke="#EFEFEF" vertical={false} />
            <ReferenceArea y1={80} y2={100} fill="#DC2626" fillOpacity={0.08} />
            <ReferenceArea y1={0} y2={25} fill="#16A34A" fillOpacity={0.095} />
            <XAxis
              dataKey="date"
              ticks={zoom.ticks}
              tickFormatter={zoom.tickFormatter}
              tick={{ fill: "#8B929E", fontSize: 11 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              width={34}
              domain={[0, 100]}
              ticks={[0, 25, 50, 80, 100]}
              tick={{ fill: "#8B929E", fontSize: 11 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              labelFormatter={(l) => formatDateES(String(l))}
              formatter={(value, name) => {
                if (name === "ma5") return [`${Number(value).toFixed(0)} / 100`, "Cíclicos / Defensivos (MA5)"];
                if (name === "spy_tlt_pct") return [`${Number(value).toFixed(0)}%`, "SPY / TLT (P2A)"];
                if (name === "eem_spy_pct") return [`${Number(value).toFixed(0)}%`, "EEM / SPY (P2A)"];
                return [`${Number(value).toFixed(0)}%`, "XLK / XLP (P2A)"];
              }}
            />
            <Line
              type="monotone"
              dataKey="ma5"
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
            {lastPoint && lastPoint.ma5 !== null && (
              <ReferenceDot
                x={lastPoint.date}
                y={lastPoint.ma5}
                r={4.2}
                fill="#111827"
                stroke="#FFFFFF"
                strokeWidth={1.5}
                label={{
                  value: `${lastPoint.ma5.toFixed(0)}`,
                  position: "right",
                  fill: "#111827",
                  fontSize: 12.5,
                  fontWeight: 700,
                }}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}
