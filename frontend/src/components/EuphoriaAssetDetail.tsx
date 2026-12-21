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
import { ConceptText } from "@/components/ConceptText";
import { ChartZoomToolbar, useChartZoom } from "@/components/useChartZoom";
import { formatDateES, formatSigned } from "@/lib/api";
import type { EuphoriaAsset, EuphoriaSeriesPoint } from "@/lib/types";

export const LEVEL_STYLES: Record<string, { badge: string; cell: string; dot: string }> = {
  rebuy: {
    badge:
      "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300",
    cell: "bg-emerald-50 dark:bg-emerald-950/50",
    dot: "#16A34A",
  },
  hold: {
    badge:
      "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
    cell: "bg-slate-50 dark:bg-slate-900",
    dot: "#94A3B8",
  },
  watch: {
    badge:
      "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300",
    cell: "bg-teal-50 dark:bg-teal-950/50",
    dot: "#0D9488",
  },
  trim1: {
    badge:
      "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300",
    cell: "bg-amber-50 dark:bg-amber-950/50",
    dot: "#D97706",
  },
  trim2: {
    badge:
      "border-orange-200 bg-orange-50 text-orange-800 dark:border-orange-800/70 dark:bg-orange-950/60 dark:text-orange-300",
    cell: "bg-orange-50 dark:bg-orange-950/50",
    dot: "#EA580C",
  },
  sell: {
    badge:
      "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300",
    cell: "bg-red-50 dark:bg-red-950/50",
    dot: "#DC2626",
  },
};

const SIGNAL_DOT_COLOR: Record<string, string> = {
  trim1: "#D97706",
  trim2: "#EA580C",
  sell: "#DC2626",
  rebuy: "#16A34A",
};

const SIGNAL_LABELS: Record<string, { label: string; className: string }> = {
  trim1: {
    label: "Recorte 1 (10%)",
    className: "text-amber-700 dark:text-amber-400",
  },
  trim2: {
    label: "Recorte 2 (+15%)",
    className: "text-orange-700 dark:text-orange-400",
  },
  sell: {
    label: "Venta táctica (+20%)",
    className: "text-red-700 dark:text-red-400",
  },
  rebuy: {
    label: "Zona recompra",
    className: "text-emerald-700 dark:text-emerald-400",
  },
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

  const levelRows: Array<{
    key: string;
    label: string;
    price: number | null | undefined;
    dist?: number | null;
    note: string;
  }> = [
    {
      key: "sell",
      label: "Venta táctica (+20%)",
      price: pl.sell,
      dist: pl.sell_dist_pct,
      note: `P97 hist. extensión · Score ≥ ${thSell.toFixed(0)}`,
    },
    {
      key: "trim2",
      label: "Recorte 2 (+15%)",
      price: pl.trim2,
      dist: pl.trim2_dist_pct,
      note: `P92 hist. extensión · Score ≥ ${thTrim2.toFixed(0)}`,
    },
    {
      key: "trim1",
      label: "Recorte 1 (10%)",
      price: pl.trim1,
      dist: pl.trim1_dist_pct,
      note: `P85 hist. extensión · Score ≥ ${thTrim1.toFixed(0)}`,
    },
    {
      key: "stop",
      label: "Stop dinámico (chandelier)",
      price: asset.kpis.chandelier_stop,
      note: "Máx. 22 sesiones − 3,6–4,2 × rango medio (según perfil)",
    },
    ...(pl.sma50
      ? [
          {
            key: "sma50",
            label: "Recompra táctica (SMA50)",
            price: pl.sma50,
            note: "Si Euphoria < 48 tras recorte",
          },
        ]
      : []),
    {
      key: "rebuy",
      label: "Zona de recompra (SMA200)",
      price: pl.rebuy,
      note: "Tendencia de fondo / recompra principal",
    },
  ];

  return (
    <div
      id="euphoria-asset-detail"
      className="mt-4 rounded-2xl border border-slate-200 bg-slate-50/50 p-3.5 sm:p-5 dark:border-slate-800 dark:bg-slate-950/50"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[16px] font-bold text-slate-900 dark:text-slate-50">
              {asset.ticker} · {asset.name}
            </h3>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${style.badge}`}>
              {asset.level_label}
            </span>
            {prof && (
              <span
                id="asset-profile-badge"
                className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700 tabular-nums dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300"
              >
                {prof.label} · R1 ≥ {thTrim1.toFixed(0)} · R2 ≥ {thTrim2.toFixed(0)} · Venta ≥{" "}
                {thSell.toFixed(0)}
              </span>
            )}
            {asset.armed && (
              <span className="rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-[11px] font-bold text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300">
                Venta táctica ARMADA
              </span>
            )}
            {asset.holding_rocket && (
              <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-bold text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300">
                Inercia vertical sin grietas
              </span>
            )}
          </div>
          <p className="mt-1 max-w-3xl text-[12.5px] leading-relaxed text-slate-600 dark:text-slate-300">
            <strong className="text-slate-900 dark:text-slate-100">Acción sugerida:</strong>{" "}
            <ConceptText text={asset.action} excludeIds={["hike_wall"]} />
          </p>
        </div>
        <div className="text-left sm:text-right tabular-nums">
          <div className="text-[22px] font-extrabold text-slate-900 dark:text-slate-50">
            {asset.euphoria_score !== null ? asset.euphoria_score.toFixed(1) : "N/D"}
            <span className="text-[12px] font-semibold text-slate-500 dark:text-slate-400">
              {" "}
              / 100
            </span>
          </div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400">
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
          {
            l: "Stop chandelier",
            v: `${fmtPrice(asset.kpis.chandelier_stop)} (${fmtPct(asset.kpis.stop_dist_pct)})`,
          },
          { l: "Desde máx. 52s", v: fmtPct(asset.kpis.drawdown_52w_pct) },
        ].map((k, idx) => (
          <div
            key={k.l}
            className={`rounded-xl border border-slate-200/80 bg-white px-2.5 py-2 dark:border-slate-800 dark:bg-slate-900 ${
              idx === 6 ? "col-span-2 sm:col-span-2 lg:col-span-1" : ""
            }`}
          >
            <div className="text-[10px] font-semibold text-slate-500 uppercase dark:text-slate-400">
              <ConceptText text={k.l} showIcon />
            </div>
            <div className="mt-0.5 text-[12.5px] font-bold text-slate-900 tabular-nums dark:text-slate-100">
              {k.v}
            </div>
          </div>
        ))}
      </div>

      {/* Gráficos */}
      {asset.series.length > 2 && (
        <div className="mt-4 rounded-xl border border-slate-200/80 bg-white p-3 sm:p-4 dark:border-slate-800 dark:bg-slate-900">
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
            <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-slate-500 dark:text-slate-400">
              <span>
                Precio de{" "}
                <strong className="text-slate-900 dark:text-slate-100">{asset.ticker}</strong>,
                SMA200, <ConceptText text="stop chandelier" /> y señales activadas
              </span>
              <span className="flex flex-wrap items-center gap-3 text-[11px]">
                <span className="inline-flex items-center gap-1 text-sky-600 dark:text-sky-400">
                  <span className="inline-block h-0.5 w-3 border-t border-dashed border-sky-500" />{" "}
                  <ConceptText text="Stop chandelier" showIcon />
                </span>
                <span className="inline-flex items-center gap-1 text-amber-700 dark:text-amber-400">
                  <span className="inline-block h-2 w-2 rounded-full bg-amber-600" /> R1
                </span>
                <span className="inline-flex items-center gap-1 text-orange-700 dark:text-orange-400">
                  <span className="inline-block h-2 w-2 rounded-full bg-orange-600" /> R2
                </span>
                <span className="inline-flex items-center gap-1 text-red-700 dark:text-red-400">
                  <span className="inline-block h-2 w-2 rounded-full bg-red-600" /> Venta
                </span>
                <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400">
                  <span className="inline-block h-2 w-2 rounded-full bg-emerald-600" /> Recompra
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
                  <XAxis
                    dataKey="date"
                    ticks={zoom.ticks}
                    tickFormatter={zoom.tickFormatter}
                    tick={{ fill: "#8B929E", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    width={56}
                    domain={["auto", "auto"]}
                    tick={{ fill: "#8B929E", fontSize: 11 }}
                    tickFormatter={(v) => `$${Number(v).toFixed(0)}`}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    wrapperStyle={{ zIndex: 25, pointerEvents: "none" }}
                    content={({ active, label, payload }) => {
                      if (!active || !payload || payload.length === 0) return null;
                      const pt = payload[0]?.payload as EuphoriaSeriesPoint | undefined;
                      if (!pt || pt.price == null) return null;
                      const sig = pt.level ? SIGNAL_LABELS[pt.level] : undefined;
                      return (
                        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
                          <div className="font-semibold text-slate-900 dark:text-slate-100">
                            {formatDateES(String(label ?? ""))}
                          </div>
                          <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                            <span className="text-slate-500 dark:text-slate-400">
                              {asset.ticker}
                            </span>
                            <span className="font-bold text-slate-900 dark:text-slate-100">
                              {fmtPrice(pt.price)}
                            </span>
                          </div>
                          {pt.sma200 != null && (
                            <div className="flex items-center justify-between gap-4 tabular-nums">
                              <span className="text-slate-500 dark:text-slate-400">SMA200</span>
                              <span className="font-medium text-slate-700 dark:text-slate-300">
                                {fmtPrice(pt.sma200)}
                              </span>
                            </div>
                          )}
                          {pt.chandelier_stop != null && (
                            <div className="flex items-center justify-between gap-4 tabular-nums">
                              <span className="text-slate-500 dark:text-slate-400">
                                Stop chandelier
                              </span>
                              <span className="font-semibold text-sky-600 dark:text-sky-400">
                                {fmtPrice(pt.chandelier_stop)}
                              </span>
                            </div>
                          )}
                          {sig && (
                            <div className={`mt-1 font-semibold ${sig.className}`}>
                              ● {sig.label}
                            </div>
                          )}
                        </div>
                      );
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="sma200"
                    stroke="#94A3B8"
                    strokeWidth={1.2}
                    strokeDasharray="4 3"
                    dot={false}
                    isAnimationActive={false}
                    connectNulls
                  />
                  <Line
                    type="monotone"
                    dataKey="chandelier_stop"
                    stroke="#0EA5E9"
                    strokeWidth={1.25}
                    strokeDasharray="3 3"
                    strokeOpacity={0.85}
                    dot={false}
                    isAnimationActive={false}
                    connectNulls
                  />
                  <Line
                    type="monotone"
                    dataKey="price"
                    stroke="#1F2937"
                    strokeWidth={1.6}
                    dot={(dotProps: {
                      cx?: number;
                      cy?: number;
                      index?: number;
                      payload?: EuphoriaSeriesPoint;
                    }) => {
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
                    <ReferenceArea
                      x1={zoom.refAreaLeft}
                      x2={zoom.refAreaRight}
                      fill="#2563EB"
                      fillOpacity={0.14}
                    />
                  )}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 text-[12px] text-slate-500 tabular-nums dark:text-slate-400">
              <span>
                Euphoria Score (0–100) con bandas calibradas para{" "}
                {prof?.label.toLowerCase() ?? "el activo"}
              </span>
              <span className="flex flex-wrap gap-3 text-[11px]">
                <span className="text-emerald-700 dark:text-emerald-400">≤22 Recompra</span>
                <span className="text-teal-700 dark:text-teal-400">
                  {thWatch.toFixed(0)} Vigilar
                </span>
                <span className="text-amber-700 dark:text-amber-400">
                  {thTrim1.toFixed(0)} Recorte 1
                </span>
                <span className="text-orange-700 dark:text-orange-400">
                  {thTrim2.toFixed(0)} Recorte 2
                </span>
                <span className="text-red-700 dark:text-red-400">
                  {thSell.toFixed(0)} Venta táctica
                </span>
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
                  <XAxis
                    dataKey="date"
                    ticks={zoom.ticks}
                    tickFormatter={zoom.tickFormatter}
                    tick={{ fill: "#8B929E", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    width={56}
                    domain={[0, 100]}
                    ticks={[
                      0,
                      22,
                      Math.round(thWatch),
                      Math.round(thTrim1),
                      Math.round(thTrim2),
                      Math.round(thSell),
                      100,
                    ]}
                    tick={{ fill: "#8B929E", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    wrapperStyle={{ zIndex: 25, pointerEvents: "none" }}
                    content={({ active, label, payload }) => {
                      if (!active || !payload || payload.length === 0) return null;
                      const pt = payload[0]?.payload as EuphoriaSeriesPoint | undefined;
                      if (!pt) return null;
                      const sig = pt.level ? SIGNAL_LABELS[pt.level] : undefined;
                      return (
                        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md dark:border-slate-700 dark:bg-slate-900">
                          <div className="font-semibold text-slate-900 dark:text-slate-100">
                            {formatDateES(String(label ?? ""))}
                          </div>
                          <div className="mt-1 flex items-center justify-between gap-4 tabular-nums">
                            <span className="text-slate-500 dark:text-slate-400">
                              Euphoria Score
                            </span>
                            <span className="font-bold text-blue-600 dark:text-blue-400">
                              {pt.euphoria != null ? `${pt.euphoria.toFixed(1)} / 100` : "Sin datos"}
                            </span>
                          </div>
                          {sig && (
                            <div className={`mt-1 font-semibold ${sig.className}`}>
                              ● {sig.label}
                            </div>
                          )}
                        </div>
                      );
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="euphoria"
                    stroke="#2563EB"
                    strokeWidth={1.85}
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
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Niveles de precio */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
            Niveles de precio orientativos
          </div>
          <table className="mt-2 w-full text-[12px] tabular-nums">
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {levelRows.map((r) => {
                const detailText = `${
                  r.dist !== undefined && r.dist !== null ? `SMA200 ${fmtPct(r.dist, 0)} · ` : ""
                }${r.note}`;
                return (
                  <tr key={r.key}>
                    <td className="py-1.5 pr-2 font-semibold text-slate-900 dark:text-slate-100">
                      <div>
                        <ConceptText text={r.label} showIcon />
                      </div>
                      <div className="mt-0.5 text-[10.5px] font-normal text-slate-500 sm:hidden dark:text-slate-400">
                        {detailText}
                      </div>
                    </td>
                    <td className="whitespace-nowrap py-1.5 pr-0 sm:pr-2 text-right align-top sm:align-middle font-bold text-slate-900 dark:text-slate-100">
                      {fmtPrice(r.price ?? null)}
                    </td>
                    <td className="hidden py-1.5 text-right text-[11px] text-slate-500 sm:table-cell dark:text-slate-400">
                      {detailText}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="mt-2 text-[11px] leading-snug text-slate-500 dark:text-slate-400">
            Los precios de recorte se recalculan cada día sobre la SMA200 actual y los cuantiles causales de 10 años del activo. El núcleo del {corePct}% no se vende por euforia.
          </p>
        </div>

        {/* Confirmación */}
        <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
              Checklist de confirmación de techo (venta táctica)
            </div>
            {asset.confirmation.total ? (
              <span
                id="asset-top-signals"
                className={`rounded-md border px-2 py-0.5 text-[11px] font-bold tabular-nums ${
                  asset.confirmation.confirmed
                    ? "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
                    : "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                }`}
              >
                {asset.confirmation.count ?? 0} de {asset.confirmation.total} señales · mín.{" "}
                {asset.confirmation.needed ?? 3}
              </span>
            ) : null}
          </div>
          <ul className="mt-2 space-y-1.5 text-[12px] text-slate-800 dark:text-slate-200">
            <li className="flex items-start gap-2">
              {(asset.euphoria_score ?? 0) >= thSell ||
              Boolean(asset.armed) ||
              asset.level === "sell" ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 text-red-600 dark:text-red-400" />
              ) : (
                <Circle className="mt-0.5 h-4 w-4 text-slate-300 dark:text-slate-600" />
              )}
              <span>
                Euphoria Score ≥ {thSell.toFixed(0)} o ventana armada (30 ses.){" "}
                <span className="text-slate-500 dark:text-slate-400">
                  (actual {asset.euphoria_score?.toFixed(1) ?? "N/D"}
                  {asset.armed ? " · ARMADA" : ""})
                </span>
              </span>
            </li>
            {(asset.confirmation.signals ?? []).map((sg) => (
              <li key={sg.key} className="flex items-start gap-2">
                {sg.active ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 text-red-600 dark:text-red-400" />
                ) : (
                  <Circle className="mt-0.5 h-4 w-4 text-slate-300 dark:text-slate-600" />
                )}
                <span>
                  <ConceptText text={sg.label} />
                  {sg.key === "sma20" && (
                    <span className="text-slate-500 dark:text-slate-400">
                      {" "}
                      (≥ 4 de las últimas 5 sesiones bajo SMA20 {fmtPrice(asset.confirmation.sma20)})
                    </span>
                  )}
                  {sg.key === "stop" && (
                    <span className="text-slate-500 dark:text-slate-400">
                      {" "}
                      (stop {fmtPrice(asset.kpis.chandelier_stop)})
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-2 flex items-start gap-1.5 text-[11.5px] leading-snug text-slate-600 dark:text-slate-300">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
            <span>
              <ConceptText text={asset.confirmation.text} excludeIds={["hike_wall"]} /> La venta táctica exige haber alcanzado
              Score ≥ {thSell.toFixed(0)} en las últimas 30 sesiones y confirmar al menos{" "}
              {asset.confirmation.needed ?? 3} de las {asset.confirmation.total ?? 6} señales.
            </span>
          </p>
          <div className="mt-3 border-t border-slate-100 pt-2.5 dark:border-slate-800">
            <div className="text-[11px] font-bold text-slate-700 uppercase dark:text-slate-300">
              Componentes del Score
            </div>
            <div className="mt-1.5 space-y-1.5">
              {asset.components.map((c) => (
                <div key={c.key} className="text-[11.5px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      {c.label}{" "}
                      <span className="font-normal text-slate-400 dark:text-slate-500">
                        ({Math.round(c.weight * 100)}%)
                      </span>
                    </span>
                    <span className="font-bold tabular-nums text-slate-900 dark:text-slate-100">
                      {c.score !== null ? c.score.toFixed(0) : "N/D"}
                    </span>
                  </div>
                  <div className="mt-0.5 h-1.5 w-full rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className="h-1.5 rounded-full bg-blue-600 dark:bg-blue-500"
                      style={{ width: `${Math.max(0, Math.min(100, c.score ?? 0))}%` }}
                    />
                  </div>
                  <div className="mt-0.5 text-[10.5px] text-slate-500 dark:text-slate-400">
                    {c.reading}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Backtest por umbral */}
      <div className="mt-4 rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
            ¿Qué pasó tras cada señal? · {asset.ticker} · últimos {bt.years} años
          </div>
          <div className="text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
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
              <tr className="text-left text-[10.5px] text-slate-500 uppercase dark:text-slate-400">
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
            <tbody className="divide-y divide-slate-100 text-slate-800 dark:divide-slate-800 dark:text-slate-200">
              {bt.by_threshold.map((r) => (
                <tr key={`${r.kind ?? "sell"}-${r.level_label}`}>
                  <td className="py-1.5 pr-2 font-semibold text-slate-900 dark:text-slate-100">
                    ≥ {r.threshold} · {r.level_label}
                  </td>
                  <td className="py-1.5 pr-2 text-right">{r.episodes}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(r.avg_1m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(r.avg_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold">{fmtPct(r.avg_6m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold">{fmtPct(r.avg_1y_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">
                    {r.pct_positive_6m !== null ? `${r.pct_positive_6m}%` : "N/D"}
                    {r.pct_positive_1y !== undefined && r.pct_positive_1y !== null
                      ? ` / ${r.pct_positive_1y}%`
                      : ""}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-red-700 dark:text-red-400">
                    {fmtPct(r.avg_max_dd_3m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-emerald-700 dark:text-emerald-400">
                    {fmtPct(r.avg_extra_upside_6m_pct)}
                  </td>
                  <td className="py-1.5 text-right">{r.median_days_to_peak ?? "N/D"}</td>
                </tr>
              ))}
              {bt.confirmed_sell_stats && bt.confirmed_sell_stats.episodes > 0 && (
                <tr className="bg-red-50/60 dark:bg-red-950/35">
                  <td className="py-1.5 pr-2 font-semibold text-red-800 dark:text-red-300">
                    {bt.confirmed_sell_stats.level_label}
                  </td>
                  <td className="py-1.5 pr-2 text-right">{bt.confirmed_sell_stats.episodes}</td>
                  <td className="py-1.5 pr-2 text-right">
                    {fmtPct(bt.confirmed_sell_stats.avg_1m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right">
                    {fmtPct(bt.confirmed_sell_stats.avg_3m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right font-bold text-red-800 dark:text-red-300">
                    {fmtPct(bt.confirmed_sell_stats.avg_6m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right font-bold">
                    {fmtPct(bt.confirmed_sell_stats.avg_1y_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right">
                    {bt.confirmed_sell_stats.pct_positive_6m !== null
                      ? `${bt.confirmed_sell_stats.pct_positive_6m}%`
                      : "N/D"}
                    {bt.confirmed_sell_stats.pct_positive_1y !== undefined &&
                    bt.confirmed_sell_stats.pct_positive_1y !== null
                      ? ` / ${bt.confirmed_sell_stats.pct_positive_1y}%`
                      : ""}
                  </td>
                  <td className="py-1.5 pr-2 text-right font-semibold text-red-700 dark:text-red-400">
                    {fmtPct(bt.confirmed_sell_stats.avg_max_dd_3m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-emerald-700 dark:text-emerald-400">
                    {fmtPct(bt.confirmed_sell_stats.avg_extra_upside_6m_pct)}
                  </td>
                  <td className="py-1.5 text-right">
                    {bt.confirmed_sell_stats.median_days_to_peak ?? "N/D"}
                  </td>
                </tr>
              )}
              {bt.rebuy_stats && (
                <tr className="bg-emerald-50/60 dark:bg-emerald-950/35">
                  <td className="py-1.5 pr-2 font-semibold text-emerald-800 dark:text-emerald-300">
                    {bt.rebuy_stats.level_label}
                  </td>
                  <td className="py-1.5 pr-2 text-right">{bt.rebuy_stats.episodes}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(bt.rebuy_stats.avg_1m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right">{fmtPct(bt.rebuy_stats.avg_3m_pct)}</td>
                  <td className="py-1.5 pr-2 text-right font-bold text-emerald-800 dark:text-emerald-300">
                    {fmtPct(bt.rebuy_stats.avg_6m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right font-bold text-emerald-800 dark:text-emerald-300">
                    {fmtPct(bt.rebuy_stats.avg_1y_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right">
                    {bt.rebuy_stats.pct_positive_6m !== null
                      ? `${bt.rebuy_stats.pct_positive_6m}%`
                      : "N/D"}
                    {bt.rebuy_stats.pct_positive_1y !== undefined &&
                    bt.rebuy_stats.pct_positive_1y !== null
                      ? ` / ${bt.rebuy_stats.pct_positive_1y}%`
                      : ""}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-red-700 dark:text-red-400">
                    {fmtPct(bt.rebuy_stats.avg_max_dd_3m_pct)}
                  </td>
                  <td className="py-1.5 pr-2 text-right text-emerald-700 dark:text-emerald-400">
                    {fmtPct(bt.rebuy_stats.avg_extra_upside_6m_pct)}
                  </td>
                  <td className="py-1.5 text-right">{bt.rebuy_stats.median_days_to_peak ?? "N/D"}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-[11px] leading-snug text-slate-500 dark:text-slate-400">
          Un episodio empieza el primer día en que el Score cruza el umbral calibrado del activo tras 12 sesiones fuera. «Subida extra hasta techo» mide cuánto más subió antes de su máximo de los 6 meses siguientes. La fila roja evalúa la Venta táctica confirmada con ventana armada y ≥ {asset.confirmation.needed ?? 3} señales; la fila verde, la Zona de Recompra (≤ 22).
        </p>
      </div>

      {/* Comparativa estrategia */}
      {cmp && (
        <div className="mt-4 rounded-xl border border-blue-200/80 bg-blue-50/40 p-3.5 dark:border-blue-900/60 dark:bg-blue-950/25">
          <div className="text-[11px] font-bold tracking-[0.06em] text-blue-800 uppercase dark:text-blue-300">
            Escalera conservadora vs. comprar y mantener · {cmp.years} años
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2 text-[12px] sm:grid-cols-4 lg:grid-cols-7 tabular-nums">
            <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                CAGR escalera
              </div>
              <div className="font-bold text-slate-900 dark:text-slate-100">
                {fmtPct(cmp.ladder_cagr_pct)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                CAGR mantener
              </div>
              <div className="font-bold text-slate-900 dark:text-slate-100">
                {fmtPct(cmp.hold_cagr_pct)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                Caída máx. esc.
              </div>
              <div className="font-bold text-red-700 dark:text-red-400">
                {fmtPct(cmp.ladder_max_dd_pct)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                Caída máx. mant.
              </div>
              <div className="font-bold text-red-700 dark:text-red-400">
                {fmtPct(cmp.hold_max_dd_pct)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                Sharpe escalera
              </div>
              <div className="font-bold text-blue-700 dark:text-blue-400">
                {cmp.ladder_sharpe != null ? cmp.ladder_sharpe.toFixed(2) : "N/D"}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                Sharpe mantener
              </div>
              <div className="font-bold text-slate-900 dark:text-slate-100">
                {cmp.hold_sharpe != null ? cmp.hold_sharpe.toFixed(2) : "N/D"}
              </div>
            </div>
            <div className="col-span-2 rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 sm:col-span-2 lg:col-span-1 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-[10px] text-slate-500 uppercase dark:text-slate-400">
                Operaciones
              </div>
              <div className="font-bold text-slate-900 dark:text-slate-100">{cmp.trades}</div>
            </div>
          </div>
          {cmp.verdict && (
            <p className="mt-2 text-[12px] leading-snug text-slate-800 dark:text-slate-200">
              <ConceptText text={cmp.verdict} excludeIds={["hike_wall"]} />
            </p>
          )}
          <p className="mt-1 text-[10.5px] text-slate-500 dark:text-slate-400">
            Simulación: vende 10/15/20% de la posición inicial del ciclo al cierre de t+1, remunera la caja al tipo monetario EFFR y recompra cuando el precio vuelve a la SMA200, digiere en la SMA50 con Euphoria &lt; 48 o el Score MacroCompass cae bajo 30. Sin comisiones ni impuestos.
          </p>
        </div>
      )}
    </div>
  );
}

