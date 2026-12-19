"use client";

import type { ReactNode } from "react";
import { Clock, History, TrendingUp } from "lucide-react";
import { CollapsibleLegend } from "@/components/CollapsibleLegend";
import { formatDateES } from "@/lib/api";
import { MODULE_GLOSSARY, type GlossaryEntry } from "@/lib/glossary";
import type { BofASentiment, ModuleFreshness, SectionAnalysis } from "@/lib/types";
import { scoreColorClasses } from "./ModuleScoreStrip";

const PILLAR_ES: Record<string, string> = {
  Policy: "Política monetaria",
  Profits: "Economía real",
  "Credit & Stress": "Crédito y riesgo",
  Positioning: "Posicionamiento",
};

interface ChartCardProps {
  id: string;
  number: number;
  title: string;
  subtitle: string;
  weight: number;
  score: number | null;
  category?: "macro" | "market";
  categoryLabel?: string;
  pillar3p?: string;
  pillarLabel?: string;
  sentiment?: BofASentiment;
  freshness?: ModuleFreshness;
  interpretation: string;
  sectionAnalysis?: SectionAnalysis;
  glossary?: GlossaryEntry[];
  badge?: ReactNode;
  kpis?: ReactNode;
  children: ReactNode;
}

export function ChartCard({
  id,
  number,
  title,
  subtitle,
  weight,
  score,
  category = "macro",
  categoryLabel,
  pillar3p,
  pillarLabel,
  sentiment,
  freshness,
  interpretation,
  sectionAnalysis,
  glossary,
  badge,
  kpis,
  children,
}: ChartCardProps) {
  const isMacro = category === "macro";
  const catText =
    categoryLabel && !categoryLabel.toLowerCase().includes("bofa")
      ? categoryLabel
      : isMacro
      ? "Macro"
      : "Mercado & Posicionamiento";
  const dimensionText =
    pillarLabel || (pillar3p ? PILLAR_ES[pillar3p] || pillar3p : undefined);
  const analysisText = sectionAnalysis?.paragraph || interpretation;
  const legendItems = glossary ?? MODULE_GLOSSARY[id] ?? [];

  return (
    <section
      id={`module-${id}`}
      className="scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Cabecera editorial: bloque Macro/Mercado + dimensión + frescura + título + score/100 */}
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[10.5px] font-bold tracking-wide uppercase ${
                isMacro
                  ? "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300"
                  : "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              }`}
            >
              {catText}
            </span>
            {dimensionText && (
              <span className="inline-flex items-center rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10.5px] font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-300">
                {dimensionText}
              </span>
            )}
            <span className="text-[11px] font-medium text-slate-500 tabular-nums dark:text-slate-400">
              M{number} · Peso {Math.round(weight * 100)}%
            </span>
            {freshness && (
              <span
                title={freshness.lag_note}
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10.5px] font-medium ${
                  freshness.stale_warning
                    ? "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/50 dark:text-amber-300"
                    : "border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-300"
                }`}
              >
                <Clock
                  className={`h-3 w-3 ${
                    freshness.stale_warning
                      ? "text-amber-600 dark:text-amber-400"
                      : "text-slate-400 dark:text-slate-500"
                  }`}
                />
                {freshness.frequency}
                {freshness.observation_period ? (
                  <span className="font-mono tabular-nums opacity-90">
                    · {freshness.observation_period}
                  </span>
                ) : (
                  freshness.frequency.includes("Mensual") &&
                  freshness.last_update_date && (
                    <span className="tabular-nums opacity-80">
                      · últ. cambio {formatDateES(freshness.last_update_date)}
                    </span>
                  )
                )}
              </span>
            )}
          </div>

          <h3 className="text-[18px] leading-snug font-bold tracking-[-0.02em] text-slate-900 dark:text-slate-50">
            {title}
          </h3>
          <p className="text-[12.5px] leading-relaxed text-slate-500 dark:text-slate-400">
            {subtitle}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-0.5">
          {badge}
          <span
            className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-bold tabular-nums ${scoreColorClasses(
              score
            )}`}
            title="Puntuación de la sección en escala 0–100 (0 = Capitulación, 100 = Euforia)"
          >
            <span>{score !== null ? `${score.toFixed(0)} / 100` : "N/D"}</span>
            {sentiment?.label && (
              <span className="font-semibold opacity-85">· {sentiment.label}</span>
            )}
          </span>
        </div>
      </div>

      {/* Fila opcional de KPIs grandes en negrita */}
      {kpis && <div className="mt-3.5">{kpis}</div>}

      {/* Área de gráfico */}
      <div className="mt-4">{children}</div>

      {/* Bloque explicativo: situación actual, tendencia y comparativa vs. histórico */}
      <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-3.5 dark:border-slate-800 dark:bg-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
            Situación, tendencia y contexto histórico
          </span>
          {sectionAnalysis && (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              {sectionAnalysis.trend_label && sectionAnalysis.trend_label !== "Sin datos" && (
                <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-0.5 font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
                  <TrendingUp className="h-3 w-3 text-blue-600 dark:text-blue-400" />
                  Tendencia: {sectionAnalysis.trend_label}
                </span>
              )}
              {sectionAnalysis.history_label && sectionAnalysis.history_label !== "Sin historial" && (
                <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-0.5 font-semibold text-slate-700 tabular-nums dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
                  <History className="h-3 w-3 text-slate-500 dark:text-slate-400" />
                  Histórico: {sectionAnalysis.history_label}
                </span>
              )}
            </div>
          )}
        </div>
        <p className="mt-2 text-[13.5px] leading-[1.6] text-slate-700 dark:text-slate-300">
          {analysisText}
        </p>
      </div>

      {/* Leyenda clara de siglas y términos técnicos de la sección (minimizada por defecto) */}
      {legendItems.length > 0 && (
        <CollapsibleLegend
          id={`legend-${id}`}
          count={legendItems.length}
          description={`Definición rápida de siglas, series y referencias de ${title}.`}
        >
          <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 text-[12px] leading-snug text-slate-600 sm:grid-cols-2 lg:grid-cols-3 dark:text-slate-300">
            {legendItems.map((entry) => (
              <div key={entry.term} className="flex flex-col sm:block">
                <dt className="inline font-semibold text-slate-900 dark:text-slate-100">
                  {entry.term}:{" "}
                </dt>
                <dd className="inline">{entry.meaning}</dd>
              </div>
            ))}
          </dl>
        </CollapsibleLegend>
      )}
    </section>
  );
}
