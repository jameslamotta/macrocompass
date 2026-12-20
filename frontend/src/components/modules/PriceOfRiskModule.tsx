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
import type { CreditSpreadCard, PriceOfRiskModuleData } from "@/lib/types";

function SpreadMiniCard({
  card,
}: {
  card: CreditSpreadCard;
}) {
  const zoom = useChartZoom(card.series, ["3M", "6M", "1A", "Todo"], "Todo");
  const statusLevel = card.status.level;
  const dotColor =
    statusLevel === "buy"
      ? "bg-[#DC2626]"
      : statusLevel === "watch"
      ? "bg-[#D97706]"
      : statusLevel === "tight"
      ? "bg-[#2573C2]"
      : "bg-[#16A34A]";

  const statusTextColor =
    statusLevel === "buy"
      ? "text-[#B91C1C]"
      : statusLevel === "watch"
      ? "text-[#B45309]"
      : statusLevel === "tight"
      ? "text-[#1D4ED8]"
      : "text-[#15803D]";

  return (
    <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-950/60">
      <div className="flex items-center gap-2">
        <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${dotColor}`} />
        <h3 className="truncate text-[13px] font-bold text-[#111827]">{card.label}</h3>
      </div>

      <div className="mt-2 flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
        <span className="text-[26px] leading-none font-extrabold tracking-tight text-[#111827] tabular-nums">
          {card.value_bp !== null ? `${card.value_bp.toFixed(0)} bp` : "N/D"}
        </span>
        <span className="text-[11px] text-[#6B7280] tabular-nums">
          {formatSigned(card.chg_1m_bp, " bp", 0)} 1M ·{" "}
          {formatSigned(card.chg_3m_bp, " bp", 0)} 3M · P
          {card.percentile !== null ? `${card.percentile.toFixed(0)}%` : "N/D"}
        </span>
      </div>

      <div className={`mt-1 text-[12px] font-bold ${statusTextColor}`}>
        {card.status.text}
      </div>

      <div className="mt-2.5">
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
      </div>

      <div className="flex items-center justify-between text-[10px] text-[#8B929E]">
        <span>mediana: {card.median_bp?.toFixed(0) ?? "—"} bp</span>
        <span className="text-[#15803D]">
          alerta &gt; {card.buy_threshold_bp.toFixed(0)} bp
        </span>
      </div>

      <div className="mt-1 h-[105px] w-full cursor-crosshair select-none">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart
            data={zoom.visibleData}
            margin={{ top: 6, right: 8, left: 0, bottom: 2 }}
            {...zoom.dragHandlers}
          >
            <CartesianGrid stroke="#E7E9EE" vertical={false} />
            <XAxis
              dataKey="date"
              ticks={zoom.ticks}
              tickFormatter={zoom.tickFormatter}
              tick={{ fill: "#8B929E", fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              width={36}
              domain={["auto", "auto"]}
              tick={{ fill: "#8B929E", fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              tickCount={3}
            />
            {card.median_bp !== null && (
              <ReferenceLine y={card.median_bp} stroke="#9CA3AF" strokeWidth={1.1} />
            )}
            <ReferenceLine
              y={card.buy_threshold_bp}
              stroke="#16A34A"
              strokeDasharray="3 3"
              strokeOpacity={0.55}
            />
            <Tooltip
              labelFormatter={(l) => formatDateES(String(l))}
              formatter={(value) => [`${Number(value).toFixed(0)} bp`, "OAS"]}
            />
            <Line
              type="monotone"
              dataKey="value_bp"
              stroke="#2573C2"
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
  );
}

export function PriceOfRiskModule({ data }: { data: PriceOfRiskModuleData }) {
  const stressSeries = data.stress_series ?? [];
  const stressZoom = useChartZoom(stressSeries, ["3M", "6M", "1A", "2A", "Todo"], "Todo");
  const kpis = data.kpis;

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
      freshness={data.freshness}
      interpretation={data.interpretation}
      sectionAnalysis={data.section_analysis}
      sentimentExplanation={data.sentiment_explanation}
      badge={
        data.priority_buy_alert ? (
          <span className="rounded-full border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-bold text-[#15803D]">
            🟢 Alerta Prioritaria de Estrés Crediticio
          </span>
        ) : data.credit_alert_tier === "watch" && data.watch_triggers && data.watch_triggers.length > 0 ? (
          <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-[11px] font-bold text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/50 dark:text-amber-300">
            Vigilancia aislada de crédito
          </span>
        ) : undefined
      }
    >
      {data.is_limited_csv_window && (
        <div className="mb-3 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2 text-[11.5px] leading-snug text-[#92400E]">
          <strong className="font-semibold">Nota de ventana histórica ({data.window_label}):</strong>{" "}
          los percentiles y medianas de HY/BBB/CCC OAS comparan contra los últimos 3 años (sin los shocks de 2020 ni 2022). Contrasta siempre con{" "}
          <strong>Moody&apos;s Baa−10Y</strong>, <strong>STLFSI4</strong> y <strong>HYG/IEF</strong> abajo, que sí cubren el ciclo completo de 5–10 años.
        </div>
      )}

      {/* Fila 1: 3 tarjetas OAS (HY, BBB y CCC Distressed) */}
      <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3">
        <SpreadMiniCard card={data.hy} />
        <SpreadMiniCard card={data.bbb} />
        {data.ccc && <SpreadMiniCard card={data.ccc} />}
      </div>

      {/* Fila 2: Estrés Financiero (STLFSI4) + Encuesta Bancaria (SLOOS) + Apetito por Crédito */}
      {stressSeries.length > 0 && (
        <div className="mt-5 rounded-xl border border-[#EAECF0] bg-[#FAFBFD] p-4">
          <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
            <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1 text-xs">
              <span className="font-bold text-[#111827]">
                Estrés Sistémico, Crédito Bancario y Apetito por Riesgo (5 años)
              </span>
              {kpis && (
                <>
                  {kpis.baa10y_bp != null && (
                    <span className="text-[#4B5563] tabular-nums">
                      Moody&apos;s Baa−10Y (10A):{" "}
                      <strong className="text-[#111827]">
                        {kpis.baa10y_bp.toFixed(0)} pb
                      </strong>
                      {kpis.baa10y_pct_10y != null && (
                        <span className="ml-1 text-[11px] text-[#6B7280]">
                          · P{kpis.baa10y_pct_10y.toFixed(0)}
                        </span>
                      )}
                    </span>
                  )}
                  {kpis.ccc_hy_spread_bp != null && (
                    <span className="text-[#4B5563] tabular-nums">
                      Dispersión CCC−HY:{" "}
                      <strong className={kpis.ccc_hy_spread_bp >= 850 ? "text-[#B45309]" : "text-[#111827]"}>
                        {kpis.ccc_hy_spread_bp.toFixed(0)} pb
                      </strong>
                    </span>
                  )}
                  <span className="text-[#4B5563] tabular-nums">
                    STLFSI4:{" "}
                    <strong className="text-[#111827]">
                      {formatSigned(kpis.stlfsi4, "", 2)}
                    </strong>
                  </span>
                  <span className="text-[#4B5563] tabular-nums">
                    SLOOS Bancos C&amp;I:{" "}
                    <strong className="text-[#111827]">
                      {formatSigned(kpis.sloos_ci, "%", 1)}
                    </strong>
                  </span>
                  <span className="text-[#4B5563] tabular-nums">
                    HYG/IEF:{" "}
                    <strong className="text-[#111827]">
                      {kpis.hyg_ief_2y_minmax !== null ? `${kpis.hyg_ief_2y_minmax.toFixed(0)}/100` : "N/D"}
                    </strong>
                  </span>
                  <span className="text-[#4B5563] tabular-nums">
                    EMB/IEF:{" "}
                    <strong className="text-[#111827]">
                      {kpis.emb_ief_2y_minmax !== null ? `${kpis.emb_ief_2y_minmax.toFixed(0)}/100` : "N/D"}
                    </strong>
                  </span>
                </>
              )}
            </div>
          </div>

          <ChartZoomToolbar
            presets={stressZoom.presets}
            activePreset={stressZoom.activePreset}
            isZoomed={stressZoom.isZoomed}
            rangeLabel={stressZoom.rangeLabel}
            onSelectPreset={stressZoom.selectPreset}
            onZoomIn={stressZoom.zoomIn}
            onZoomOut={stressZoom.zoomOut}
            onReset={stressZoom.resetZoom}
            compact
          />

          <div className="grid grid-cols-1 gap-4 select-none lg:grid-cols-2">
            {/* Izquierda: STLFSI4 + SLOOS C&I */}
            <div>
              <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11px] text-[#6B7280]">
                <span>Estrés Financiero (STLFSI4) y Encuesta Bancaria SLOOS (% · eje der.)</span>
                <span className="flex items-center gap-2.5">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-[#2573C2]" /> STLFSI4
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-[#D97706]" /> SLOOS %
                  </span>
                </span>
              </div>
              <div className="h-[185px] w-full cursor-crosshair">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={stressZoom.visibleData}
                    syncId="credit-stress-sync"
                    margin={{ top: 6, right: 8, left: 0, bottom: 0 }}
                    {...stressZoom.dragHandlers}
                  >
                    <CartesianGrid stroke="#EFEFEF" vertical={false} />
                    <ReferenceLine yAxisId="left" y={0} stroke="#CBD5E1" strokeDasharray="3 3" />
                    <ReferenceLine yAxisId="left" y={1.5} stroke="#16A34A" strokeOpacity={0.55} strokeDasharray="3 3" />
                    <XAxis
                      dataKey="date"
                      ticks={stressZoom.ticks}
                      tickFormatter={stressZoom.tickFormatter}
                      tick={{ fill: "#8B929E", fontSize: 10.5 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      yAxisId="left"
                      width={38}
                      domain={["auto", "auto"]}
                      tick={{ fill: "#8B929E", fontSize: 10.5 }}
                      tickFormatter={(v) => Number(v).toFixed(1)}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      yAxisId="right"
                      orientation="right"
                      width={40}
                      domain={["auto", "auto"]}
                      tick={{ fill: "#B45309", fontSize: 10.5 }}
                      tickFormatter={(v) => `${Number(v).toFixed(0)}%`}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      labelFormatter={(l) => formatDateES(String(l))}
                      formatter={(value, name) => {
                        const num = Number(value);
                        if (name === "stlfsi4") return [num.toFixed(2), "STLFSI4"];
                        return [`${num >= 0 ? "+" : ""}${num.toFixed(1)}%`, "SLOOS C&I"];
                      }}
                    />
                    <Line
                      yAxisId="left"
                      type="monotone"
                      dataKey="stlfsi4"
                      stroke="#2573C2"
                      strokeWidth={1.65}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="right"
                      type="stepAfter"
                      dataKey="sloos_ci"
                      stroke="#D97706"
                      strokeWidth={1.35}
                      dot={false}
                      isAnimationActive={false}
                    />
                    {stressZoom.refAreaLeft && stressZoom.refAreaRight && (
                      <ReferenceArea
                        yAxisId="left"
                        x1={stressZoom.refAreaLeft}
                        x2={stressZoom.refAreaRight}
                        fill="#2573C2"
                        fillOpacity={0.14}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Derecha: Apetito por Crédito vs. Bonos del Tesoro (HYG/IEF y EMB/IEF 0-100 2A) */}
            <div>
              <div className="mb-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11px] text-[#6B7280]">
                <span>Apetito por Crédito vs. Bonos del Tesoro (rango 2A · 0–100)</span>
                <span className="flex items-center gap-2.5">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-[#1E3A5F]" /> HYG/IEF
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-0.5 w-3 bg-[#0F766E]" /> EMB/IEF
                  </span>
                </span>
              </div>
              <div className="h-[185px] w-full cursor-crosshair">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={stressZoom.visibleData}
                    syncId="credit-stress-sync"
                    margin={{ top: 6, right: 8, left: 0, bottom: 0 }}
                    {...stressZoom.dragHandlers}
                  >
                    <CartesianGrid stroke="#EFEFEF" vertical={false} />
                    <ReferenceArea y1={80} y2={100} fill="#DC2626" fillOpacity={0.075} />
                    <ReferenceArea y1={0} y2={25} fill="#16A34A" fillOpacity={0.085} />
                    <XAxis
                      dataKey="date"
                      ticks={stressZoom.ticks}
                      tickFormatter={stressZoom.tickFormatter}
                      tick={{ fill: "#8B929E", fontSize: 10.5 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      width={34}
                      domain={[0, 100]}
                      ticks={[0, 25, 50, 80, 100]}
                      tick={{ fill: "#8B929E", fontSize: 10.5 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      labelFormatter={(l) => formatDateES(String(l))}
                      formatter={(value, name) => [
                        `${Number(value).toFixed(0)} / 100`,
                        name === "hyg_ief" ? "HYG / IEF (US HY vs Treasuries)" : "EMB / IEF (Deuda EM vs Treasuries)",
                      ]}
                    />
                    <Line
                      type="monotone"
                      dataKey="hyg_ief"
                      stroke="#1E3A5F"
                      strokeWidth={1.6}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="emb_ief"
                      stroke="#0F766E"
                      strokeWidth={1.45}
                      dot={false}
                      isAnimationActive={false}
                    />
                    {stressZoom.refAreaLeft && stressZoom.refAreaRight && (
                      <ReferenceArea
                        x1={stressZoom.refAreaLeft}
                        x2={stressZoom.refAreaRight}
                        fill="#2573C2"
                        fillOpacity={0.14}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}
    </ChartCard>
  );
}
