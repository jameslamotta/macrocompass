"use client";

import { ArrowDownRight, ArrowUpRight, Compass, Minus, PieChart } from "lucide-react";
import { formatSigned } from "@/lib/api";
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
    activeClass: "border-[#FECACA] bg-[#FEF2F2] text-[#991B1B] ring-1 ring-[#FCA5A5]",
  },
  {
    key: "reflation",
    title: "Reflación",
    subtitle: "Crecimiento ↑ · Inflación ↑",
    activeClass: "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E] ring-1 ring-[#FCD34D]",
  },
  {
    key: "disinflation",
    title: "Desinflación / Enfriamiento",
    subtitle: "Crecimiento ↓ · Inflación ↓",
    activeClass: "border-[#99F6E4] bg-[#F0FDFA] text-[#115E59] ring-1 ring-[#5EEAD4]",
  },
  {
    key: "goldilocks",
    title: "Goldilocks",
    subtitle: "Crecimiento ↑ · Inflación ↓",
    activeClass: "border-[#BBF7D0] bg-[#ECFDF5] text-[#166534] ring-1 ring-[#86EFAC]",
  },
];

function stanceClasses(stance: string): { badge: string; icon: React.ReactNode } {
  switch (stance) {
    case "sobreponderar":
      return {
        badge: "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]",
        icon: <ArrowUpRight className="h-3.5 w-3.5" />,
      };
    case "infraponderar":
      return {
        badge: "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]",
        icon: <ArrowDownRight className="h-3.5 w-3.5" />,
      };
    default:
      return {
        badge: "border-[#E5E7EB] bg-[#F3F4F6] text-[#374151]",
        icon: <Minus className="h-3.5 w-3.5" />,
      };
  }
}

export function StrategyMatrixPanel({
  quadrant,
  biases = [],
  globalContext,
}: StrategyMatrixPanelProps) {
  if (!quadrant && biases.length === 0) return null;

  return (
    <section
      id="strategy-matrix-panel"
      aria-label="Estrategia: Matriz de 4 regímenes macro y mapa de sesgos por clase de activo"
      className="grid grid-cols-1 gap-4 lg:grid-cols-12"
    >
      {/* Izquierda: Cuadrante Macro (Crecimiento × Inflación) */}
      {quadrant && (
        <div className="rounded-2xl border border-[#E6E8EC] bg-white p-5 lg:col-span-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#162C4E] text-white">
                <Compass className="h-3.5 w-3.5" />
              </span>
              <span className="text-[11px] font-bold tracking-[0.07em] text-[#162C4E] uppercase">
                Estrategia · Régimen Macro (4 Cuadrantes)
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {quadrant.confidence && (
                <span
                  title={quadrant.confidence.text}
                  className={`rounded-md border px-2 py-0.5 text-[10.5px] font-bold ${
                    quadrant.confidence.key === "alta"
                      ? "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]"
                      : quadrant.confidence.key === "media"
                        ? "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]"
                        : "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]"
                  }`}
                >
                  {quadrant.confidence.label}
                </span>
              )}
              <span className="rounded-md bg-[#F3F4F6] px-2 py-0.5 text-[11px] font-bold text-[#111827]">
                {quadrant.label}
              </span>
            </div>
          </div>

          {/* Matriz visual 2x2 */}
          <div className="mt-3.5">
            <div className="mb-1 flex items-center justify-between text-[10px] font-semibold text-[#64748B] uppercase">
              <span>← Crecimiento débil</span>
              <span>Inflación ↑ arriba · ↓ abajo</span>
              <span>Crecimiento sólido →</span>
            </div>
            <div className="relative grid grid-cols-2 gap-2">
              {QUADRANTS.map((q) => {
                const isActive = quadrant.key === q.key;
                return (
                  <div
                    key={q.key}
                    className={`rounded-xl border px-3 py-2.5 transition ${
                      isActive
                        ? q.activeClass
                        : "border-[#EDF0F3] bg-[#FAFBFD] text-[#64748B] opacity-70"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-[12px] font-bold leading-tight">
                        {q.title}
                      </span>
                      {isActive && (
                        <span className="rounded-full bg-current/15 px-1.5 py-0.5 text-[9.5px] font-extrabold uppercase">
                          Actual
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 text-[10.5px] opacity-85">
                      {q.subtitle}
                    </div>
                  </div>
                );
              })}
              {quadrant.position && (
                <span
                  aria-label={`Posición actual: crecimiento ${quadrant.position.x.toFixed(2)}, inflación ${quadrant.position.y.toFixed(2)}`}
                  title={`Eje Crecimiento ${quadrant.position.x >= 0 ? "+" : ""}${quadrant.position.x.toFixed(2)} · Eje Inflación ${quadrant.position.y >= 0 ? "+" : ""}${quadrant.position.y.toFixed(2)} (escala −2 a +2)`}
                  className="pointer-events-auto absolute h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-[#162C4E] shadow-[0_0_0_2px_rgba(22,44,78,0.35)]"
                  style={{
                    left: `${((quadrant.position.x + 2) / 4) * 100}%`,
                    top: `${((2 - quadrant.position.y) / 4) * 100}%`,
                  }}
                />
              )}
            </div>
            {quadrant.position && (
              <div className="mt-1 text-[10px] text-[#64748B] tabular-nums">
                ● Posición continua: Crecimiento {quadrant.position.x >= 0 ? "+" : ""}
                {quadrant.position.x.toFixed(2)} · Inflación {quadrant.position.y >= 0 ? "+" : ""}
                {quadrant.position.y.toFixed(2)} (escala −2 a +2; cuanto más cerca del centro, más frágil la clasificación)
              </div>
            )}
          </div>

          <p className="mt-3 text-[12.5px] leading-relaxed text-[#334155]">
            {quadrant.summary}
          </p>

          {quadrant.frontier?.active && quadrant.frontier.text && (
            <div className="mt-2.5 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-[11.5px] leading-snug text-[#92400E]">
              <strong>En la frontera {quadrant.frontier.label}:</strong> {quadrant.frontier.text}
            </div>
          )}
          {quadrant.drift && (
            <div className="mt-2 rounded-lg bg-[#F8FAFC] px-3 py-2 text-[11.5px] leading-snug text-[#334155]">
              <strong>Deriva 3M → {quadrant.drift.consolidating ? `${quadrant.label} (se consolida)` : quadrant.drift.toward_label}:</strong>{" "}
              {quadrant.drift.text}
            </div>
          )}

          <div className="mt-3 space-y-1.5 border-t border-[#F1F5F9] pt-2.5 text-[11.5px]">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-[#15803D]">Suelen liderar:</span>
              <span className="text-[#374151]">{quadrant.leaders.join(" · ")}</span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-semibold text-[#B91C1C]">Suelen sufrir:</span>
              <span className="text-[#4B5563]">{quadrant.laggards.join(" · ")}</span>
            </div>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-lg bg-[#F8FAFC] px-3 py-1.5 text-[10.5px] text-[#64748B] tabular-nums">
            <span>
              <strong className="text-[#334155]">Crecimiento:</strong> {quadrant.growth_metrics}
            </span>
            <span>
              <strong className="text-[#334155]">Inflación:</strong> {quadrant.inflation_metrics}
            </span>
          </div>
        </div>
      )}

      {/* Derecha: Mapa de Sesgos Estratégicos por Clase de Activo */}
      {biases.length > 0 && (
        <div className="rounded-2xl border border-[#E6E8EC] bg-white p-5 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#334155] text-white">
                <PieChart className="h-3.5 w-3.5" />
              </span>
              <span className="text-[11px] font-bold tracking-[0.07em] text-[#1E293B] uppercase">
                Mapa de Posicionamiento Estratégico (Sesgos de Cartera)
              </span>
            </div>
            <span className="text-[11px] text-[#64748B]">
              Cruce de Score 0–100 + Cuadrante Macro
            </span>
          </div>

          <div className="mt-3.5 divide-y divide-[#F1F5F9]">
            {biases.map((row) => {
              const st = stanceClasses(row.stance);
              return (
                <div
                  key={row.id}
                  className="grid grid-cols-1 gap-1.5 py-2.5 first:pt-0 last:pb-0 sm:grid-cols-12 sm:items-center sm:gap-3"
                >
                  <div className="sm:col-span-4">
                    <div className="text-[13px] font-bold text-[#111827]">
                      {row.asset}
                    </div>
                    <div className="font-mono text-[10.5px] text-[#64748B]">
                      {row.tickers}
                    </div>
                  </div>
                  <div className="sm:col-span-3">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${st.badge}`}
                    >
                      {st.icon}
                      {row.stance_label}
                    </span>
                    {row.adjusted_by && (
                      <span className="mt-1 block text-[10px] font-semibold text-[#7C3AED]">
                        ↻ Ajustado por: {row.adjusted_by}
                      </span>
                    )}
                  </div>
                  <p className="text-[12px] leading-snug text-[#4B5563] sm:col-span-5">
                    {row.rationale}
                  </p>
                </div>
              );
            })}
          </div>

          {globalContext?.copper_gold_signal && (
            <div className="mt-3.5 rounded-xl border border-[#DCE4EE] bg-[#F8FAFD] px-3.5 py-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-bold tracking-wide text-[#162C4E] uppercase">
                    Pulso Industrial Adelantado · Cobre / Oro (CPER/GLD)
                  </span>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${
                      globalContext.copper_gold_signal.tone === "red"
                        ? "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]"
                        : globalContext.copper_gold_signal.tone === "amber"
                        ? "border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]"
                        : globalContext.copper_gold_signal.tone === "green"
                        ? "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]"
                        : "border-[#E5E7EB] bg-white text-[#374151]"
                    }`}
                  >
                    {globalContext.copper_gold_signal.label}
                  </span>
                </div>
                <a
                  href="#global-context-panel"
                  className="text-[11px] font-semibold text-[#2573C2] tabular-nums hover:underline"
                >
                  Cobre/Oro {formatSigned(globalContext.kpis.copper_gold_roc_3m_pct, "%", 1)} 3M
                  {globalContext.kpis.copper_gold_dist_sma200_pct != null &&
                    ` (${formatSigned(globalContext.kpis.copper_gold_dist_sma200_pct, "%", 1)} vs SMA200)`}{" "}
                  · P{globalContext.kpis.copper_gold_2y_pct?.toFixed(0) ?? "—"} →
                </a>
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-[#475569] tabular-nums">
                {globalContext.kpis.cper_roc_3m_pct != null && globalContext.kpis.gld_roc_3m_pct != null && (
                  <span>
                    <strong className="text-[#111827]">Desglose 3M:</strong> Cobre (CPER){" "}
                    <strong>{formatSigned(globalContext.kpis.cper_roc_3m_pct, "%", 1)}</strong> vs Oro (GLD){" "}
                    <strong>{formatSigned(globalContext.kpis.gld_roc_3m_pct, "%", 1)}</strong>
                  </span>
                )}
                {globalContext.copper_gold_signal.driver_label && (
                  <span className="text-[#64748B]">· {globalContext.copper_gold_signal.driver_label}</span>
                )}
              </div>
              {globalContext.copper_gold_signal.action_note && (
                <p className="mt-1 text-[11.5px] leading-snug text-[#334155]">
                  {globalContext.copper_gold_signal.action_note}
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
