"use client";

import { CheckCircle2, Circle, ShieldAlert } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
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
import type { EuphoriaAsset, EuphoriaSeriesPoint } from "@/lib/types";

export const LEVEL_STYLES: Record<string, { badge: string; cell: string; dot: string }> = {
  rebuy: { badge: "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]", cell: "bg-[#ECFDF5]", dot: "#16A34A" },
  hold: { badge: "border-[#E5E7EB] bg-[#F3F4F6] text-[#374151]", cell: "bg-[#F8FAFC]", dot: "#94A3B8" },
  watch: { badge: "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59]", cell: "bg-[#F0FDFA]", dot: "#0D9488" },
  trim1: { badge: "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]", cell: "bg-[#FFFBEB]", dot: "#D97706" },
  trim2: { badge: "border-[#FED7AA] bg-[#FFF7ED] text-[#9A3412]", cell: "bg-[#FFF7ED]", dot: "#EA580C" },
  sell: { badge: "border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]", cell: "bg-[#FEF2F2]", dot: "#DC2626" },
};

const SIGNAL_DOT_COLOR: Record<string, string> = {
  trim1: "#D97706",
  trim2: "#EA580C",
  sell: "#DC2626",
  rebuy: "#16A34A",
};

function fmtPrice(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/D";
  return v >= 1000 ? `$${v.toFixed(0)}` : `$${v.toFixed(2)}`;
}

function fmtPct(v: number | null | undefined, digits = 1): string {
  return formatSigned(v ?? null, "%", digits);
}

interface Props {
  asset: EuphoriaAsset;
  corePct: number;
}

export function EuphoriaAssetDetail({ asset, corePct }: Props) {
  const zoom = useChartZoom(asset.series, ["6M", "1A", "2A", "Todo"], "2A");
  const style = LEVEL_STYLES[asset.level ?? "hold"] ?? LEVEL_STYLES.hold;
  const pl = asset.price_levels;
  const cmp = asset.strategy_comparison;
  const bt = asset.backtest;
  const prof = asset.asset_profile;
  const thWatch = prof?.thresholds.watch ?? 65;
  const thTrim1 = prof?.thresholds.trim1 ?? 75;
  const thTrim2 = prof?.thresholds.trim2 ?? 85;
  const thSell = prof?.thresholds.sell ?? 90;

  const levelRows: Array<{ key: string; label: string; price: number | null | undefined; dist?: number | null; note: string }> = [
    { key: "sell", label: "Venta táctica (+20%)", price: pl.sell, dist: pl.sell_dist_pct, note: `P97 hist. extensión · Score ≥ ${thSell.toFixed(0)}` },
    { key: "trim2", label: "Recorte 2 (+15%)", price: pl.trim2, dist: pl.trim2_dist_pct, note: `P92 hist. extensión · Score ≥ ${thTrim2.toFixed(0)}` },
    { key: "trim1", label: "Recorte 1 (10%)", price: pl.trim1, dist: pl.trim1_dist_pct, note: `P85 hist. extensión · Score ≥ ${thTrim1.toFixed(0)}` },
    { key: "stop", label: "Stop dinámico (chandelier)", price: asset.kpis.chandelier_stop, note: "Máx. 22 sesiones − 3 × rango medio" },
    ...(pl.sma50 ? [{ key: "sma50", label: "Recompra táctica (SMA50)", price: pl.sma50, note: "Si Euphoria < 48 tras recorte" }] : []),
    { key: "rebuy", label: "Zona de recompra (SMA200)", price: pl.rebuy, note: "Tendencia de fondo / recompra principal" },
  ];

  return (
    <div id="euphoria-asset-detail" className="mt-4 rounded-2xl border border-[#E6E8EC] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[16px] font-bold text-[#111827]">
              {asset.ticker} · {asset.name}
            </h3>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${style.badge}`}>
              {asset.level_label}
            </span>
            {prof && (
              <span
                id="asset-profile-badge"
                className="rounded-full border border-[#DDD6FE] bg-[#FAF5FF] px-2.5 py-0.5 text-[11px] font-semibold text-[#5B21B6] tabular-nums"
              >
                {prof.label} · R1 ≥ {thTrim1.toFixed(0)} · R2 ≥ {thTrim2.toFixed(0)} · Venta ≥ {thSell.toFixed(0)}
              </span>
            )}
            {asset.armed && (
              <span className="rounded-full border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-0.5 text-[11px] font-bold text-[#991B1B]">
                🎯 Venta táctica ARMADA
              </span>
            )}
            {asset.holding_rocket && (
              <span className="rounded-full border border-[#C7D2FE] bg-[#EEF2FF] px-2.5 py-0.5 text-[11px] font-bold text-[#3730A3]">
                🚀 Inercia vertical sin grietas
              </span>
            )}
          </div>
          <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-[#334155]">
            <strong>Acción sugerida:</strong> {asset.action}
          </p>
        </div>
        <div className="text-right tabular-nums">
          <div className="text-[22px] font-extrabold text-[#111827]">
            {asset.euphoria_score !== null ? asset.euphoria_score.toFixed(1) : "N/D"}
            <span className="text-[12px] font-semibold text-[#64748B]"> / 100</span>
          </div>
          <div className="text-[11px] text-[#64748B]">
            Euphoria Score · Δ 1M {formatSigned(asset.euphoria_1m_delta, "", 1)}
          </div>
        </div>
      </div>

      {/* KPIs */}
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
        {[
          { l: "Precio", v: fmtPrice(asset.price) },
          { l: "vs SMA200", v: fmtPct(asset.kpis.dist_sma200_pct) },
          {
            l: "RSI 14S / 14D",
            v:
              asset.kpis.rsi14_weekly != null
                ? `${asset.kpis.rsi14_weekly.toFixed(0)} / ${asset.kpis.rsi14?.toFixed(0) ?? "N/D"}`
                : asset.kpis.rsi14 !== null
                ? asset.kpis.rsi14.toFixed(0)
                : "N/D",
          },
          { l: "ROC 6M", v: fmtPct(asset.kpis.roc126_pct) },
          { l: `vs ${asset.kpis.benchmark}`, v: fmtPct(asset.kpis.rs_vs_bench_pct) },
          { l: "Stop chandelier", v: `${fmtPrice(asset.kpis.chandelier_stop)} (${fmtPct(asset.kpis.stop_dist_pct)})` },
          { l: "Desde máx. 52s", v: fmtPct(asset.kpis.drawdown_52w_pct) },
        ].map((k) => (
          <div key={k.l} className="rounded-lg bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[10px] font-semibold text-[#64748B] uppercase">{k.l}</div>
            <div className="text-[12.5px] font-bold text-[#111827] tabular-nums">{k.v}</div>
          </div>
        ))}
      </div>

      {/* Gráficos */}
      {asset.series.length > 2 && (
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
          />
          <div className="space-y-2 select-none">
            <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-[#6B7280]">
              <span>
                Precio de <strong className="text-[#111827]">{asset.ticker}</strong>, SMA200, stop chandelier y señales activadas
              </span>
              <span className="flex flex-wrap items-center gap-3 text-[11px]">
                <span className="inline-flex items-center gap-1 text-[#7C3AED]">
                  <span className="inline-block h-0.5 w-3 border-t border-dashed border-[#A855F7]" /> Stop chandelier
                </span>
                <span className="inline-flex items-center gap-1 text-[#92400E]">
                  <span className="inline-block h-2 w-2 rounded-full bg-[#D97706]" /> R1
                </span>
                <span className="inline-flex items-center gap-1 text-[#9A3412]">
                  <span className="inline-block h-2 w-2 rounded-full bg-[#EA580C]" /> R2
                </span>
                <span className="inline-flex items-center gap-1 text-[#991B1B]">
                  <span className="inline-block h-2 w-2 rounded-full bg-[#DC2626]" /> Venta
                </span>
                <span className="inline-flex items-center gap-1 text-[#15803D]">
                  <span className="inline-block h-2 w-2 rounded-full bg-[#16A34A]" /> Recompra
                </span>
              </span>
            </div>
            <div className="h-[230px] w-full cursor-crosshair">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart
                  data={zoom.visibleData}
                  syncId={`euph-${asset.ticker}`}
                  margin={{ top: 8, right: 18, left: 4, bottom: 0 }}
                  {...zoom.dragHandlers}
                >
                  <CartesianGrid stroke="#EFEFEF" vertical={false} />
                  <XAxis dataKey="date" ticks={zoom.ticks} tickFormatter={zoom.tickFormatter} tick={{ fill: "#8B929E", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis width={56} domain={["auto", "auto"]} tick={{ fill: "#8B929E", fontSize: 11 }} tickFormatter={(v) => `$${Number(v).toFixed(0)}`} axisLine={false} tickLine={false} />
                  <Tooltip
                    labelFormatter={(l) => formatDateES(String(l))}
                    formatter={(value, name) => [
                      `$${Number(value).toFixed(2)}`,
                      name === "price" ? asset.ticker : name === "chandelier_stop" ? "Stop chandelier" : "SMA200",
                    ]}
                  />
                  <Line type="monotone" dataKey="sma200" stroke="#94A3B8" strokeWidth={1.2} strokeDasharray="4 3" dot={false} isAnimationActive={false} connectNulls />
                  <Line type="monotone" dataKey="chandelier_stop" stroke="#A855F7" strokeWidth={1.15} strokeDasharray="3 3" strokeOpacity={0.75} dot={false} isAnimationActive={false} connectNulls />
                  <Line
                    type="monotone"
                    dataKey="price"
                    stroke="#1F2937"
                    strokeWidth={1.6}
                    dot={(dotProps: { cx?: number; cy?: number; index?: number; payload?: EuphoriaSeriesPoint }) => {
                      const { cx, cy, index, payload } = dotProps;
                      const lvl = payload?.level ?? "";
                      const fill = SIGNAL_DOT_COLOR[lvl];
                      if (!fill || cx === undefined || cy === undefined) {
                        return <g key={`empty-${index ?? 0}`} />;
                      }
                      return (
                        <circle
                          key={`sig-${payload?.date ?? index ?? 0}`}
                          cx={cx}
                          cy={cy}
                          r={lvl === "sell" ? 4.2 : 3.1}
                          fill={fill}
                          stroke="#FFFFFF"
                          strokeWidth={1.1}
                        />
                      );
                    }}
                    isAnimationActive={false}
                  />
                  {zoom.refAreaLeft && zoom.refAreaRight && (
                    <ReferenceArea x1={zoom.refAreaLeft} x2={zoom.refAreaRight} fill="#2573C2" fillOpacity={0.14} />
                  )}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-[#6B7280] tabular-nums">
              <span>Euphoria Score (0–100) con bandas calibradas para {prof?.label.toLowerCase() ?? "el activo"}</span>
              <span className="flex flex-wrap gap-3 text-[11px]">
                <span className="text-[#15803D]">≤22 Recompra</span>
                <span className="text-[#0D9488]">{thWatch.toFixed(0)} Vigilar</span>
                <span className="text-[#D97706]">{thTrim1.toFixed(0)} Recorte 1</span>
                <span className="text-[#EA580C]">{thTrim2.toFixed(0)} Recorte 2</span>
                <span className="text-[#DC2626]">{thSell.toFixed(0)} Venta táctica</span>
              </span>
            </div>
            <div className="h-[160px] w-full cursor-crosshair">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={zoom.visibleData}
                  syncId={`euph-${asset.ticker}`}
                  margin={{ top: 6, right: 18, left: 4, bottom: 0 }}
                  {...zoom.dragHandlers}
                >
                  <CartesianGrid stroke="#EFEFEF" vertical={false} />
                  <ReferenceArea y1={0} y2={22} fill="#16A34A" fillOpacity={0.07} />
                  <ReferenceArea y1={thWatch} y2={thTrim1} fill="#0D9488" fillOpacity={0.06} />
                  <ReferenceArea y1={thTrim1} y2={thTrim2} fill="#D97706" fillOpacity={0.08} />
                  <ReferenceArea y1={thTrim2} y2={thSell} fill="#EA580C" fillOpacity={0.09} />
                  <ReferenceArea y1={thSell} y2={100} fill="#DC2626" fillOpacity={0.1} />
                  <ReferenceLine y={thTrim1} stroke="#D97706" strokeDasharray="3 3" />
                  <XAxis dataKey="date" ticks={zoom.ticks} tickFormatter={zoom.tickFormatter} tick={{ fill: "#8B929E", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis width={56} domain={[0, 100]} ticks={[0, 22, Math.round(thWatch), Math.round(thTrim1), Math.round(thTrim2), Math.round(thSell), 100]} tick={{ fill: "#8B929E", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    labelFormatter={(l) => formatDateES(String(l))}
                    formatter={(value) => [`${Number(value).toFixed(1)} / 100`, "Euphoria Score"]}
                  />
                  <Line type="monotone" dataKey="euphoria" stroke="#7C3AED" strokeWidth={1.7} dot={false} isAnimationActive={false} />
                  {zoom.refAreaLeft && zoom.refAreaRight && (
                    <ReferenceArea x1={zoom.refAreaLeft} x2={zoom.refAreaRight} fill="#2573C2" fillOpacity={0.14} />
                  )}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Niveles de precio */}
        <div className="rounded-xl border border-[#EDF0F3] p-3.5">
          <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">Niveles de precio orientativos</div>
          <table className="mt-2 w-full text-[12px] tabular-nums">
            <tbody className="divide-y divide-[#F1F5F9]">
              {levelRows.map((r) => (
                <tr key={r.key}>
                  <td className="py-1.5 pr-2 font-semibold text-[#111827]">{r.label}</td>
                  <td className="py-1.5 pr-2 text-right font-bold text-[#111827]">{fmtPrice(r.price ?? null)}</td>
                  <td className="py-1.5 text-right text-[11px] text-[#64748B]">
                    {r.dist !== undefined && r.dist !== null ? `SMA200 ${fmtPct(r.dist, 0)} · ` : ""}
                    {r.note}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-[11px] leading-snug text-[#64748B]">
            Los precios de recorte se recalculan cada día sobre la SMA200 actual y los cuantiles causales de 10 años del activo.
            El núcleo del {corePct}% no se vende por euforia.
          </p>
        </div>

        {/* Confirmación */}
        <div className="rounded-xl border border-[#EDF0F3] p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">Checklist de confirmación de techo (venta táctica)</div>
            {asset.confirmation.total ? (
              <span
                id="asset-top-signals"
                className={`rounded-md px-2 py-0.5 text-[11px] font-bold tabular-nums ring-1 ${
                  asset.confirmation.confirmed ? "bg-[#FEF2F2] text-[#991B1B] ring-[#FECACA]" : "bg-[#F8FAFC] text-[#475569] ring-[#E2E8F0]"
                }`}
              >
                {asset.confirmation.count ?? 0} de {asset.confirmation.total} señales · mín. {asset.confirmation.needed ?? 3}
              </span>
            ) : null}
          </div>
          <ul className="mt-2 space-y-1.5 text-[12px]">
            <li className="flex items-start gap-2">
              {(asset.euphoria_score ?? 0) >= thSell || Boolean(asset.armed) || asset.level === "sell" ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 text-[#DC2626]" />
              ) : (
                <Circle className="mt-0.5 h-4 w-4 text-[#CBD5E1]" />
              )}
              <span>
                Euphoria Score ≥ {thSell.toFixed(0)} o ventana armada (30 ses.){" "}
                <span className="text-[#64748B]">
                  (actual {asset.euphoria_score?.toFixed(1) ?? "N/D"}
                  {asset.armed ? " · ARMADA" : ""})
                </span>
              </span>
            </li>
            {(asset.confirmation.signals ?? []).map((sg) => (
              <li key={sg.key} className="flex items-start gap-2">
                {sg.active ? <CheckCircle2 className="mt-0.5 h-4 w-4 text-[#DC2626]" /> : <Circle className="mt-0.5 h-4 w-4 text-[#CBD5E1]" />}
                <span>
                  {sg.label}
                  {sg.key === "sma20" && <span className="text-[#64748B]"> (≥ 3 de las últimas 5 sesiones bajo SMA20 {fmtPrice(asset.confirmation.sma20)})</span>}
                  {sg.key === "stop" && <span className="text-[#64748B]"> (stop {fmtPrice(asset.kpis.chandelier_stop)})</span>}
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-2 flex items-start gap-1.5 text-[11.5px] leading-snug text-[#475569]">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#7C3AED]" />
            {asset.confirmation.text} La venta táctica exige haber alcanzado Score ≥ {thSell.toFixed(0)} en las últimas 30 sesiones y confirmar al menos {asset.confirmation.needed ?? 3} de las {asset.confirmation.total ?? 6} señales.
          </p>
          <div className="mt-3 border-t border-[#F1F5F9] pt-2">
            <div className="text-[11px] font-bold text-[#1E293B] uppercase">Componentes del Score</div>
            <div className="mt-1.5 space-y-1.5">
              {asset.components.map((c) => (
                <div key={c.key} className="text-[11.5px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[#111827]">
                      {c.label} <span className="font-normal text-[#94A3B8]">({Math.round(c.weight * 100)}%)</span>
                    </span>
                    <span className="font-bold tabular-nums text-[#111827]">{c.score !== null ? c.score.toFixed(0) : "N/D"}</span>
                  </div>
                  <div className="mt-0.5 h-1.5 w-full rounded-full bg-[#F1F5F9]">
                    <div className="h-1.5 rounded-full bg-[#7C3AED]" style={{ width: `${Math.max(0, Math.min(100, c.score ?? 0))}%` }} />
                  </div>
                  <div className="mt-0.5 text-[10.5px] text-[#64748B]">{c.reading}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Backtest por umbral */}
      <div className="mt-4 rounded-xl border border-[#EDF0F3] p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">
            ¿Qué pasó tras cada señal? · {asset.ticker} · últimos {bt.years} años
          </div>
          <div className="text-[11px] text-[#64748B] tabular-nums">
            Referencia (cualquier día): {fmtPct(bt.baseline_avg_6m_pct)} a 6M
            {bt.baseline_avg_1y_pct !== undefined && bt.baseline_avg_1y_pct !== null
              ? ` · ${fmtPct(bt.baseline_avg_1y_pct)} a 1A`
              : ""}{" "}
            · {bt.baseline_pct_positive_6m ?? "N/D"}% pos. 6M
            {bt.baseline_pct_positive_1y !== undefined && bt.baseline_pct_positive_1y !== null
              ? ` / ${bt.baseline_pct_positive_1y}% 1A`
              : ""}
          </div>
        </div>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[680px] text-[12px] tabular-nums">
            <thead>
              <tr className="text-left text-[10.5px] text-[#64748B] uppercase">
                <th className="py-1 pr-2">Señal</th>
                <th className="py-1 pr-2 text-right">Episodios</th>
                <th className="py-1 pr-2 text-right">1M</th>
                <th className="py-1 pr-2 text-right">3M</th>
                <th className="py-1 pr-2 text-right">6M</th>
                <th className="py-1 pr-2 text-right">1A</th>
                <th className="py-1 pr-2 text-right">% pos. 6M/1A</th>
                <th className="py-1 pr-2 text-right">Caída máx. 3M</th>
                <th className="py-1 pr-2 text-right">Subida extra hasta techo</th>
                <th className="py-1 text-right">Días al techo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              {bt.by_threshold.map((r) => (
                <tr key={`${r.kind ?? "sell"}-${r.level_label}`}>
                  <td className="py-1.5 pr-2 font-semibold text-[#111827]">≥ {r.threshold} · {r.level_label}</td>
                  <td className="py-1.5 pr-2 text-right">{r.episodes}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(r.avg_1m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(r.avg_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold">{fmtPct(r.avg_6m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold">{fmtPct(r.avg_1y_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">
                    {r.pct_positive_6m !== null ? `${r.pct_positive_6m}%` : "N/D"}
                    {r.pct_positive_1y !== undefined && r.pct_positive_1y !== null ? ` / ${r.pct_positive_1y}%` : ""}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-[#B91C1C]">{fmtPct(r.avg_max_dd_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right text-[#15803D]">{fmtPct(r.avg_extra_upside_6m_pct)}</td>
                  <td className="py-1.5 text-right">{r.median_days_to_peak ?? "N/D"}</td>
                </tr>
              ))}
              {bt.confirmed_sell_stats && bt.confirmed_sell_stats.episodes > 0 && (
                <tr className="bg-[#FEF2F2]/60">
                  <td className="py-1.5 pr-2 font-semibold text-[#991B1B]">{bt.confirmed_sell_stats.level_label}</td>
                  <td className="py-1.5 pr-2 text-right">{bt.confirmed_sell_stats.episodes}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(bt.confirmed_sell_stats.avg_1m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(bt.confirmed_sell_stats.avg_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold text-[#991B1B]">{fmtPct(bt.confirmed_sell_stats.avg_6m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold">{fmtPct(bt.confirmed_sell_stats.avg_1y_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">
                    {bt.confirmed_sell_stats.pct_positive_6m !== null ? `${bt.confirmed_sell_stats.pct_positive_6m}%` : "N/D"}
                    {bt.confirmed_sell_stats.pct_positive_1y !== undefined && bt.confirmed_sell_stats.pct_positive_1y !== null
                      ? ` / ${bt.confirmed_sell_stats.pct_positive_1y}%`
                      : ""}
                  </td>
                  <td className="py-1.5 pr-2 text-right font-semibold text-[#B91C1C]">{fmtPct(bt.confirmed_sell_stats.avg_max_dd_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right text-[#15803D]">{fmtPct(bt.confirmed_sell_stats.avg_extra_upside_6m_pct)}</td>
                  <td className="py-1.5 text-right">{bt.confirmed_sell_stats.median_days_to_peak ?? "N/D"}</td>
                </tr>
              )}
              {bt.rebuy_stats && (
                <tr className="bg-[#ECFDF5]/60">
                  <td className="py-1.5 pr-2 font-semibold text-[#15803D]">{bt.rebuy_stats.level_label}</td>
                  <td className="py-1.5 pr-2 text-right">{bt.rebuy_stats.episodes}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(bt.rebuy_stats.avg_1m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(bt.rebuy_stats.avg_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold text-[#15803D]">{fmtPct(bt.rebuy_stats.avg_6m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold text-[#15803D]">{fmtPct(bt.rebuy_stats.avg_1y_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">
                    {bt.rebuy_stats.pct_positive_6m !== null ? `${bt.rebuy_stats.pct_positive_6m}%` : "N/D"}
                    {bt.rebuy_stats.pct_positive_1y !== undefined && bt.rebuy_stats.pct_positive_1y !== null
                      ? ` / ${bt.rebuy_stats.pct_positive_1y}%`
                      : ""}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-[#B91C1C]">{fmtPct(bt.rebuy_stats.avg_max_dd_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right text-[#15803D]">{fmtPct(bt.rebuy_stats.avg_extra_upside_6m_pct)}</td>
                  <td className="py-1.5 text-right">{bt.rebuy_stats.median_days_to_peak ?? "N/D"}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-[11px] leading-snug text-[#64748B]">
          Un episodio empieza el primer día en que el Score cruza el umbral calibrado del activo tras 12 sesiones fuera. «Subida extra hasta techo»
          mide cuánto más subió antes de su máximo de los 6 meses siguientes (coste de vender pronto). La fila roja evalúa la Venta táctica ya
          confirmada con ventana armada y ≥ {asset.confirmation.needed ?? 3} señales; la fila verde, la Zona de Recompra (≤ 22).
        </p>
      </div>

      {/* Comparativa estrategia */}
      {cmp && (
        <div className="mt-4 rounded-xl border border-[#EDE9FE] bg-[#FAF5FF] p-3.5">
          <div className="text-[11px] font-bold tracking-[0.06em] text-[#5B21B6] uppercase">
            Escalera conservadora vs. comprar y mantener · {cmp.years} años
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2 text-[12px] sm:grid-cols-4 lg:grid-cols-7 tabular-nums">
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">CAGR escalera</div><div className="font-bold">{fmtPct(cmp.ladder_cagr_pct)}</div></div>
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">CAGR mantener</div><div className="font-bold">{fmtPct(cmp.hold_cagr_pct)}</div></div>
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">Caída máx. esc.</div><div className="font-bold text-[#B91C1C]">{fmtPct(cmp.ladder_max_dd_pct)}</div></div>
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">Caída máx. mant.</div><div className="font-bold text-[#B91C1C]">{fmtPct(cmp.hold_max_dd_pct)}</div></div>
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">Sharpe escalera</div><div className="font-bold text-[#5B21B6]">{cmp.ladder_sharpe != null ? cmp.ladder_sharpe.toFixed(2) : "N/D"}</div></div>
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">Sharpe mantener</div><div className="font-bold">{cmp.hold_sharpe != null ? cmp.hold_sharpe.toFixed(2) : "N/D"}</div></div>
            <div className="rounded-lg bg-white px-2.5 py-1.5"><div className="text-[10px] text-[#64748B] uppercase">Operaciones</div><div className="font-bold">{cmp.trades}</div></div>
          </div>
          {cmp.verdict && <p className="mt-2 text-[12px] leading-snug text-[#4C1D95]">{cmp.verdict}</p>}
          <p className="mt-1 text-[10.5px] text-[#7C3AED]/80">
            Simulación: vende 10/15/20% de la posición inicial del ciclo al cierre de t+1, remunera la caja al tipo monetario EFFR y recompra cuando
            el precio vuelve a la SMA200, digiere en la SMA50 con Euphoria &lt; 48 o el Score MacroCompass cae bajo 30. Sin comisiones ni impuestos.
          </p>
        </div>
      )}
    </div>
  );
}
