"use client";

import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  Compass,
  Globe,
  Minus,
  PieChart,
} from "lucide-react";
import { ConceptText } from "@/components/ConceptText";
import { formatSigned } from "@/lib/api";
import { NO_HIKE_WALL } from "@/lib/concepts";
import type { AssetBias, GlobalContext, MacroQuadrant } from "@/lib/types";

interface StrategyMatrixPanelProps {
  quadrant?: MacroQuadrant;
  biases?: AssetBias[];
  globalContext?: GlobalContext | null;
}

const QUADRANTS = [
  {
    key: "stagflation",
    title: "Estanflación",
    subtitle: "Crecimiento ↓ · Inflación ↑",
    shortSubtitle: "Crec. ↓ · Infl. ↑",
    activeClass:
      "border-red-200 bg-red-50 text-red-900 ring-1 ring-red-300 dark:border-red-800/80 dark:bg-red-950/55 dark:text-red-200 dark:ring-red-700/70",
  },
  {
    key: "reflation",
    title: "Reflación",
    subtitle: "Crecimiento ↑ · Inflación ↑",
    shortSubtitle: "Crec. ↑ · Infl. ↑",
    activeClass:
      "border-amber-200 bg-amber-50 text-amber-900 ring-1 ring-amber-300 dark:border-amber-800/80 dark:bg-amber-950/55 dark:text-amber-200 dark:ring-amber-700/70",
  },
  {
    key: "disinflation",
    title: "Desinflación / Enfriamiento",
    subtitle: "Crecimiento ↓ · Inflación ↓",
    shortSubtitle: "Crec. ↓ · Infl. ↓",
    activeClass:
      "border-teal-200 bg-teal-50 text-teal-900 ring-1 ring-teal-300 dark:border-teal-800/80 dark:bg-teal-950/55 dark:text-teal-200 dark:ring-teal-700/70",
  },
  {
    key: "goldilocks",
    title: "Goldilocks",
    subtitle: "Crecimiento ↑ · Inflación ↓",
    shortSubtitle: "Crec. ↑ · Infl. ↓",
    activeClass:
      "border-emerald-200 bg-emerald-50 text-emerald-900 ring-1 ring-emerald-300 dark:border-emerald-800/80 dark:bg-emerald-950/55 dark:text-emerald-200 dark:ring-emerald-700/70",
  },
];

function stanceClasses(stance: string): { badge: string; icon: React.ReactNode } {
  switch (stance) {
    case "sobreponderar":
      return {
        badge:
          "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300",
        icon: <ArrowUpRight className="h-3.5 w-3.5" />,
      };
    case "infraponderar":
      return {
        badge:
          "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300",
        icon: <ArrowDownRight className="h-3.5 w-3.5" />,
      };
    default:
      return {
        badge:
          "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
        icon: <Minus className="h-3.5 w-3.5" />,
      };
  }
}

function lensBoxClass(tone?: string): string {
  switch (tone) {
    case "red":
      return "border-red-200 bg-red-50/75 text-red-900 dark:border-red-800/70 dark:bg-red-950/45 dark:text-red-200";
    case "amber":
      return "border-amber-200 bg-amber-50/75 text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/45 dark:text-amber-200";
    case "green":
      return "border-emerald-200 bg-emerald-50/75 text-emerald-950 dark:border-emerald-800/70 dark:bg-emerald-950/45 dark:text-emerald-200";
    default:
      return "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300";
  }
}

export function StrategyMatrixPanel({
  quadrant,
  biases = [],
  globalContext,
}: StrategyMatrixPanelProps) {
  if (!quadrant && biases.length === 0) return null;

  const hasWeights = biases.some((b) => b.target_weight_pct !== undefined);
  const totalTarget = hasWeights
    ? biases.reduce((acc, b) => acc + (b.target_weight_pct ?? 0), 0)
    : 100;
  const netDelta = hasWeights
    ? biases.reduce((acc, b) => acc + (b.delta_pct ?? 0), 0)
    : 0;

  const posNow = quadrant?.position;
  const posPrev = quadrant?.position_3m;
  const xNow = posNow ? ((posNow.x + 2) / 4) * 100 : null;
  const yNow = posNow ? ((2 - posNow.y) / 4) * 100 : null;
  const xPrev = posPrev ? ((posPrev.x + 2) / 4) * 100 : null;
  const yPrev = posPrev ? ((2 - posPrev.y) / 4) * 100 : null;
  const showTrajectory =
    xNow !== null &&
    yNow !== null &&
    xPrev !== null &&
    yPrev !== null &&
    Math.hypot(xNow - xPrev, yNow - yPrev) >= 2.0;

  return (
    <section
      id="strategy-matrix-panel"
      aria-label="Estrategia: Matriz macro 3D con Cobre y presupuesto balanceado de cartera"
      className="scroll-mt-24 sm:scroll-mt-28 grid grid-cols-1 gap-4 lg:grid-cols-12"
    >
      {/* Izquierda: Cuadrante Macro 3D (Crecimiento + Cobre × Inflación + 3er Eje Financiero) */}
      {quadrant && (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] lg:col-span-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-white dark:bg-blue-600">
                <Compass className="h-3.5 w-3.5" />
              </span>
              <span className="text-[11px] font-bold tracking-[0.07em] text-slate-700 uppercase dark:text-slate-300">
                {quadrant.wei != null
                  ? "Estrategia · Cuadrante 3D (WEI + Cobre)"
                  : "Estrategia · Cuadrante 3D (con Cobre)"}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {quadrant.confidence && (
                <span
                  title={quadrant.confidence.text}
                  className={`rounded-md border px-2 py-0.5 text-[10.5px] font-bold ${
                    quadrant.confidence.key === "alta"
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                      : quadrant.confidence.key === "media"
                      ? "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
                      : "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
                  }`}
                >
                  {quadrant.confidence.label}
                </span>
              )}
              <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100">
                <ConceptText text={quadrant.label} showIcon includeQuadrants />
              </span>
            </div>
          </div>

          {/* Matriz visual 2x2 con vector de trayectoria 3M */}
          <div className="mt-3.5">
            <div className="mb-1 flex items-center justify-between gap-2 text-[10px] font-semibold text-slate-500 uppercase dark:text-slate-400">
              <span>
                <span className="sm:hidden">← Crec. débil</span>
                <span className="hidden sm:inline">← Crecimiento débil</span>
              </span>
              <span>Inflación ↑↓</span>
              <span>
                <span className="sm:hidden">Crec. sólido →</span>
                <span className="hidden sm:inline">Crecimiento sólido →</span>
              </span>
            </div>
            <div className="relative grid grid-cols-2 gap-2">
              {QUADRANTS.map((q, idx) => {
                const isActive = quadrant.key === q.key;
                const isTopRow = idx < 2;
                return (
                  <div
                    key={q.key}
                    className={`flex min-h-[96px] flex-col rounded-xl border px-3 py-2.5 transition ${
                      isTopRow ? "justify-start" : "justify-end"
                    } ${
                      isActive
                        ? q.activeClass
                        : "border-slate-200/80 bg-slate-50/70 text-slate-500 opacity-75 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-[12px] font-bold leading-tight">
                        <ConceptText text={q.title} showIcon includeQuadrants />
                      </span>
                      {isActive && (
                        <span className="rounded-full bg-current/15 px-1.5 py-0.5 text-[9.5px] font-extrabold uppercase">
                          Actual
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 text-[10.5px] opacity-85">
                      <span className="sm:hidden">{q.shortSubtitle}</span>
                      <span className="hidden sm:inline">{q.subtitle}</span>
                    </div>
                  </div>
                );
              })}

              {/* Overlay SVG de trayectoria 3M -> Hoy */}
              {showTrajectory && xNow !== null && yNow !== null && xPrev !== null && yPrev !== null && (
                <svg
                  viewBox="0 0 100 100"
                  preserveAspectRatio="none"
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 h-full w-full overflow-visible"
                >
                  <defs>
                    <marker
                      id="quad-arrow"
                      viewBox="0 0 8 8"
                      refX="6"
                      refY="4"
                      markerWidth="5"
                      markerHeight="5"
                      orient="auto-start-reverse"
                    >
                      <path d="M 0 1 L 7 4 L 0 7 z" fill="#2563EB" />
                    </marker>
                  </defs>
                  <line
                    x1={xPrev}
                    y1={yPrev}
                    x2={xNow}
                    y2={yNow}
                    stroke="#2563EB"
                    strokeWidth="1.25"
                    strokeDasharray="2.5 1.8"
                    strokeOpacity="0.85"
                    markerEnd="url(#quad-arrow)"
                  />
                  <circle
                    cx={xPrev}
                    cy={yPrev}
                    r="2.1"
                    fill="#94A3B8"
                    stroke="#FFFFFF"
                    strokeWidth="0.7"
                  />
                </svg>
              )}

              {xNow !== null && yNow !== null && posNow && (
                <span
                  aria-label={`Posición actual: crecimiento ${posNow.x.toFixed(2)}, inflación ${posNow.y.toFixed(2)}`}
                  title={`Hoy: Crecimiento ${posNow.x >= 0 ? "+" : ""}${posNow.x.toFixed(2)} · Inflación ${posNow.y >= 0 ? "+" : ""}${posNow.y.toFixed(2)}${
                    posPrev
                      ? ` | Hace 3M: (${posPrev.x >= 0 ? "+" : ""}${posPrev.x.toFixed(2)}, ${posPrev.y >= 0 ? "+" : ""}${posPrev.y.toFixed(2)})`
                      : ""
                  }`}
                  className="pointer-events-auto absolute h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-blue-600 shadow-[0_0_0_2px_rgba(37,99,235,0.35)] dark:border-slate-900 dark:bg-blue-400"
                  style={{
                    left: `${xNow}%`,
                    top: `${yNow}%`,
                  }}
                />
              )}
            </div>

            {posNow && (
              <div className="mt-1.5 flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 text-[10px] text-slate-500 tabular-nums dark:text-slate-400">
                <span>
                  Crecimiento{" "}
                  <strong className="text-slate-700 dark:text-slate-200">
                    {posNow.x >= 0 ? "+" : ""}
                    {posNow.x.toFixed(2)}
                  </strong>
                  {quadrant.growth_monthly_axis != null && quadrant.copper_axis != null && (
                    <span>
                      {" "}
                      (Mensual {quadrant.growth_monthly_axis >= 0 ? "+" : ""}
                      {quadrant.growth_monthly_axis.toFixed(2)}
                      {quadrant.wei_axis != null && (
                        <>
                          {" · "}WEI {quadrant.wei_axis >= 0 ? "+" : ""}
                          {quadrant.wei_axis.toFixed(2)}
                        </>
                      )}{" "}
                      · Cobre {quadrant.copper_axis >= 0 ? "+" : ""}
                      {quadrant.copper_axis.toFixed(2)})
                    </span>
                  )}{" "}
                  · Inflación{" "}
                  <strong className="text-slate-700 dark:text-slate-200">
                    {posNow.y >= 0 ? "+" : ""}
                    {posNow.y.toFixed(2)}
                  </strong>
                </span>
                {showTrajectory && (
                  <span className="inline-flex items-center gap-1 text-blue-700 dark:text-blue-400">
                    ● 3M → Hoy
                  </span>
                )}
              </div>
            )}
          </div>

          {/* 3er Eje: Lente de Condiciones Financieras (Crédito M5 + Cobre/Oro + Dólar) */}
          {quadrant.financial_lens && (
            <div
              id="quadrant-financial-lens"
              className={`mt-3 rounded-xl border px-3 py-2.5 text-[11.5px] leading-snug ${lensBoxClass(
                quadrant.financial_lens.tone
              )}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-1.5">
                <span className="inline-flex items-center gap-1.5 font-bold">
                  {quadrant.financial_lens.stress_active ? (
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  ) : (
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                  )}
                  {quadrant.financial_lens.label}
                </span>
              </div>
              <div className="mt-0.5 font-mono text-[10.5px] opacity-85 tabular-nums">
                {quadrant.financial_lens.metrics}
              </div>
              <p className="mt-1 opacity-95">
                <ConceptText
                  text={quadrant.financial_lens.note}
                  excludeIds={NO_HIKE_WALL}
                  includeQuadrants
                />
              </p>
            </div>
          )}

          <p className="mt-2.5 text-[12px] leading-relaxed text-slate-600 dark:text-slate-300">
            <ConceptText text={quadrant.summary} excludeIds={NO_HIKE_WALL} includeQuadrants />
          </p>

          {quadrant.frontier?.active && quadrant.frontier.text && (
            <div className="mt-2.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11.5px] leading-snug text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200">
              <strong>
                En la frontera{" "}
                <ConceptText
                  text={quadrant.frontier.label}
                  excludeIds={NO_HIKE_WALL}
                  includeQuadrants
                />
                :
              </strong>{" "}
              <ConceptText
                text={quadrant.frontier.text}
                excludeIds={NO_HIKE_WALL}
                includeQuadrants
              />
            </div>
          )}
          {quadrant.drift && (
            <div className="mt-2 rounded-lg border border-slate-200/80 bg-slate-50 px-3 py-2 text-[11.5px] leading-snug text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300">
              <strong className="text-slate-900 dark:text-slate-100">
                Deriva 3M →{" "}
                <ConceptText
                  text={
                    quadrant.drift.consolidating
                      ? `${quadrant.label} (se consolida)`
                      : quadrant.drift.toward_label
                  }
                  excludeIds={NO_HIKE_WALL}
                  includeQuadrants
                />
                :
              </strong>{" "}
              <ConceptText
                text={quadrant.drift.text}
                excludeIds={NO_HIKE_WALL}
                includeQuadrants
              />
            </div>
          )}

          <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 text-[11.5px] dark:border-slate-800">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-emerald-700 dark:text-emerald-400">
                Favorecidos hoy:
              </span>
              <span className="text-slate-700 dark:text-slate-300">
                {quadrant.leaders.join(" · ")}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-red-700 dark:text-red-400">
                Vulnerables hoy:
              </span>
              <span className="text-slate-600 dark:text-slate-400">
                {quadrant.laggards.join(" · ")}
              </span>
            </div>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-lg bg-slate-50 px-3 py-1.5 text-[10.5px] text-slate-500 tabular-nums dark:bg-slate-950/60 dark:text-slate-400">
            <span>
              <strong className="text-slate-700 dark:text-slate-200">
                {quadrant.wei != null ? "Crecimiento + WEI + Cobre:" : "Crecimiento + Cobre:"}
              </strong>{" "}
              {quadrant.growth_metrics}
            </span>
            <span>
              <strong className="text-slate-700 dark:text-slate-200">Inflación:</strong>{" "}
              {quadrant.inflation_metrics}
            </span>
          </div>
        </div>
      )}

      {/* Derecha: Presupuesto Estratégico de Cartera Balanceado (Delta neto 0%) */}
      {biases.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-slate-700 text-white dark:bg-slate-700">
                <PieChart className="h-3.5 w-3.5" />
              </span>
              <span className="text-[11px] font-bold tracking-[0.07em] text-slate-700 uppercase dark:text-slate-300">
                Presupuesto Estratégico de Cartera
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] tabular-nums">
              {hasWeights && (
                <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-bold text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300">
                  Suma {totalTarget}% · Δ neto {netDelta >= 0 ? `+${netDelta}` : netDelta}%
                </span>
              )}
              <span className="hidden text-[11px] text-slate-500 sm:inline dark:text-slate-400">
                Señales tácticas + Cuadrante 3D
              </span>
            </div>
          </div>

          <div className="mt-3.5 divide-y divide-slate-100 dark:divide-slate-800">
            {biases.map((row) => {
              const st = stanceClasses(row.stance);
              const deltaVal = row.delta_pct ?? 0;
              return (
                <div
                  key={row.id}
                  className="flex flex-col gap-1.5 py-3 first:pt-0 last:pb-0 sm:grid sm:grid-cols-12 sm:items-center sm:gap-3 sm:py-2.5"
                >
                  <div className="flex items-start justify-between gap-2 sm:contents">
                    <div className="min-w-0 sm:col-span-4">
                      <div className="text-[13px] font-bold text-slate-900 dark:text-slate-100">
                        {row.asset}
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 font-mono text-[10.5px] text-slate-500 dark:text-slate-400">
                        <span>{row.tickers}</span>
                        {row.base_weight_pct !== undefined && (
                          <span className="text-slate-400 dark:text-slate-500">
                            · base {row.base_weight_pct}%
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="shrink-0 text-right sm:col-span-3 sm:text-left">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${st.badge}`}
                      >
                        {st.icon}
                        {row.stance_label}
                      </span>
                      {row.target_weight_pct !== undefined && (
                        <div className="mt-1 font-mono text-[10.5px] font-semibold text-slate-700 tabular-nums dark:text-slate-300">
                          Obj. {row.target_weight_pct}%{" "}
                          <span
                            className={
                              deltaVal > 0
                                ? "text-emerald-700 dark:text-emerald-400"
                                : deltaVal < 0
                                ? "text-red-700 dark:text-red-400"
                                : "text-slate-400 dark:text-slate-500"
                            }
                          >
                            ({deltaVal === 0 ? "en base" : `${deltaVal > 0 ? "+" : ""}${deltaVal}%`})
                          </span>
                        </div>
                      )}
                      {row.adjusted_by && (
                        <span className="mt-0.5 block text-[10px] font-semibold text-blue-700 dark:text-blue-400">
                          ↻{" "}
                          <ConceptText
                            text={row.adjusted_by}
                            showIcon
                            excludeIds={NO_HIKE_WALL}
                            includeQuadrants
                          />
                        </span>
                      )}
                    </div>
                  </div>
                  <p className="text-[12px] leading-snug text-slate-600 sm:col-span-5 dark:text-slate-300">
                    <ConceptText
                      text={row.rationale}
                      excludeIds={NO_HIKE_WALL}
                      includeQuadrants
                    />
                  </p>
                </div>
              );
            })}
          </div>

          {globalContext?.copper_gold_signal && (
            <div className="mt-3.5 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-2.5 dark:border-slate-800 dark:bg-slate-950/50">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-bold tracking-wide text-slate-700 uppercase dark:text-slate-300">
                    Pulso Industrial · Cobre / Oro (CPER/GLD)
                  </span>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${
                      globalContext.copper_gold_signal.tone === "red"
                        ? "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
                        : globalContext.copper_gold_signal.tone === "amber"
                        ? "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
                        : globalContext.copper_gold_signal.tone === "green"
                        ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                        : "border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
                    }`}
                  >
                    {globalContext.copper_gold_signal.label}
                  </span>
                </div>
                <a
                  href="#global-context-panel"
                  className="text-[11px] font-semibold text-blue-700 tabular-nums hover:underline dark:text-blue-400"
                >
                  Cobre/Oro {formatSigned(globalContext.kpis.copper_gold_roc_3m_pct, "%", 1)} 3M
                  {globalContext.kpis.copper_gold_dist_sma200_pct != null &&
                    ` (${formatSigned(globalContext.kpis.copper_gold_dist_sma200_pct, "%", 1)} vs SMA200)`}{" "}
                  · P{globalContext.kpis.copper_gold_2y_pct?.toFixed(0) ?? "—"} →
                </a>
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-300">
                {globalContext.kpis.cper_roc_3m_pct != null &&
                  globalContext.kpis.gld_roc_3m_pct != null && (
                    <span>
                      <strong className="text-slate-900 dark:text-slate-100">Desglose 3M:</strong>{" "}
                      Cobre (CPER){" "}
                      <strong>{formatSigned(globalContext.kpis.cper_roc_3m_pct, "%", 1)}</strong> vs
                      Oro (GLD){" "}
                      <strong>{formatSigned(globalContext.kpis.gld_roc_3m_pct, "%", 1)}</strong>
                    </span>
                  )}
                {globalContext.copper_gold_signal.driver_label && (
                  <span className="text-slate-500 dark:text-slate-400">
                    · {globalContext.copper_gold_signal.driver_label}
                  </span>
                )}
              </div>
              {globalContext.copper_gold_signal.action_note && (
                <p className="mt-1 text-[11.5px] leading-snug text-slate-600 dark:text-slate-300">
                  {globalContext.copper_gold_signal.action_note}
                </p>
              )}
              {globalContext.eurusd_signal &&
                globalContext.eurusd_signal.hedging_stance !== "neutral" && (
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/70 pt-2 text-[11px] text-slate-600 dark:border-slate-800 dark:text-slate-300">
                    <span className="inline-flex items-center gap-1.5">
                      <Globe className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
                      <strong className="text-slate-800 dark:text-slate-100">
                        Lente divisa EUR:
                      </strong>{" "}
                      {globalContext.eurusd_signal.summary}{" "}
                      <span className="font-semibold text-amber-800 dark:text-amber-300">
                        ({globalContext.eurusd_signal.label})
                      </span>
                    </span>
                  </div>
                )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
