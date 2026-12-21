"use client";

import type { ReactNode } from "react";
import { Compass, History, TrendingUp } from "lucide-react";
import { CollapsibleLegend } from "@/components/CollapsibleLegend";
import { ConceptText } from "@/components/ConceptText";
import { NO_HIKE_WALL } from "@/lib/concepts";
import { MODULE_GLOSSARY, type GlossaryEntry } from "@/lib/glossary";
import type {
  BofASentiment,
  ModuleFreshness,
  SectionAnalysis,
  SentimentExplanation,
} from "@/lib/types";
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
  sentimentExplanation?: SentimentExplanation;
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
  interpretation,
  sectionAnalysis,
  sentimentExplanation,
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
  const whyText = sentimentExplanation?.why_it_matters?.trim() ?? "";
  const fearText = sentimentExplanation?.fear_signal?.trim() ?? "";
  const greedText = sentimentExplanation?.greed_signal?.trim() ?? "";
  const hasSentimentBlock = Boolean(whyText || fearText || greedText);

  return (
    <section
      id={`module-${id}`}
      className="scroll-mt-24 sm:scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Cabecera editorial: bloque Macro/Mercado + dimensión + título + score/100 */}
      <div className="flex flex-col gap-2.5 sm:flex-row sm:items-start sm:justify-between sm:gap-x-4">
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
          </div>

          <h3 className="text-[17px] sm:text-[18px] leading-snug font-bold tracking-[-0.02em] text-slate-900 dark:text-slate-50">
            {title}
          </h3>
          <p className="text-[12.5px] leading-relaxed text-slate-500 dark:text-slate-400">
            <ConceptText text={subtitle} excludeIds={NO_HIKE_WALL} />
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2 sm:pt-0.5">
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
          <ConceptText text={analysisText} excludeIds={NO_HIKE_WALL} />
        </p>
      </div>

      {/* Bloque pedagógico: por qué importa este indicador para el sentimiento del mercado */}
      {hasSentimentBlock && (
        <div
          id={`sentiment-why-${id}`}
          className="mt-3 rounded-xl border border-blue-200/75 bg-blue-50/45 px-4 py-3.5 dark:border-blue-900/60 dark:bg-blue-950/25"
        >
          <div className="flex items-center gap-1.5">
            <Compass className="h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
            <span className="text-[11px] font-bold tracking-[0.06em] text-blue-900 uppercase dark:text-blue-200">
              ¿Por qué importa para el sentimiento del mercado?
            </span>
          </div>
          {whyText && (
            <p className="mt-1.5 text-[13px] leading-[1.6] text-slate-700 dark:text-slate-300">
              <ConceptText text={whyText} excludeIds={NO_HIKE_WALL} />
            </p>
          )}
          {(fearText || greedText) && (
            <div className="mt-2.5 grid grid-cols-1 gap-2 text-[11.5px] leading-snug sm:grid-cols-2">
              {fearText && (
                <div className="rounded-lg border border-emerald-200/80 bg-emerald-50/60 px-3 py-2 text-slate-700 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-slate-300">
                  <span className="block text-[10.5px] font-bold tracking-wide text-emerald-800 uppercase dark:text-emerald-300">
                    Score bajo · Miedo / Estímulo
                  </span>
                  <span className="mt-0.5 block">
                    <ConceptText text={fearText} excludeIds={NO_HIKE_WALL} />
                  </span>
                </div>
              )}
              {greedText && (
                <div className="rounded-lg border border-red-200/75 bg-red-50/55 px-3 py-2 text-slate-700 dark:border-red-900/60 dark:bg-red-950/25 dark:text-slate-300">
                  <span className="block text-[10.5px] font-bold tracking-wide text-red-800 uppercase dark:text-red-300">
                    Score alto · Apetito / Tensión
                  </span>
                  <span className="mt-0.5 block">
                    <ConceptText text={greedText} excludeIds={NO_HIKE_WALL} />
                  </span>
                </div>
              )}
            </div>
          )}
        </div>
      )}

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
