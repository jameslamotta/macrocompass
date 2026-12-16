"use client";

import { useState } from "react";
import {
  Activity,
  ChevronDown,
  ChevronUp,
  Compass,
  ExternalLink,
  History,
  Sparkles,
} from "lucide-react";
import { formatDateES, formatSigned } from "@/lib/api";
import type { DailyBriefing } from "@/lib/types";

interface MacroBriefingCardProps {
  asOfDate: string;
  briefing: DailyBriefing;
}

function shiftPillClass(tone: string): string {
  switch (tone) {
    case "green":
      return "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300";
    case "red":
      return "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300";
    case "amber":
      return "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300";
    case "teal":
      return "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300";
    default:
      return "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-300";
  }
}

export function MacroBriefingCard({
  asOfDate,
  briefing,
}: MacroBriefingCardProps) {
  const [notesOpen, setNotesOpen] = useState(false);
  const [fullTextOpen, setFullTextOpen] = useState(false);

  const isGemini = briefing.source === "gemini";
  const analog = briefing.historical_analog;
  const shifts = briefing.recent_shifts?.highlights ?? [];
  const hasCatalyst = Boolean(briefing.market_catalyst || briefing.watch_next);
  const sources = briefing.sources ?? [];
  const tacticalBrief = briefing.tactical_brief ?? [];
  const hasExtraParagraphs = briefing.paragraphs.length > 2;
  const visibleParagraphs =
    fullTextOpen || !hasExtraParagraphs
      ? briefing.paragraphs
      : briefing.paragraphs.slice(0, 2);

  return (
    <section
      id="macro-briefing-card"
      aria-label="Resumen ejecutivo y tendencias de contexto"
      className="rounded-2xl border border-slate-200 bg-white px-5 py-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] sm:px-6 dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Cabecera */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-slate-900 text-white dark:bg-blue-600">
            <Compass className="h-3.5 w-3.5" />
          </span>
          <span className="text-[11px] font-bold tracking-[0.08em] text-slate-700 uppercase dark:text-slate-300">
            Contexto y Tendencias
          </span>
          {isGemini ? (
            <span
              className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[10.5px] font-semibold text-blue-700 dark:border-blue-800/80 dark:bg-blue-950/60 dark:text-blue-300"
              title={
                briefing.grounded
                  ? "Síntesis diaria generada con Gemini sobre datos verificados y contexto web"
                  : "Síntesis diaria generada con Gemini sobre datos verificados del modelo"
              }
            >
              <Sparkles className="h-3 w-3" />
              {briefing.model_label || "Gemini"}
            </span>
          ) : (
            <span
              className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[10.5px] font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              title="Lectura cuantitativa determinista sobre los datos del modelo"
            >
              Motor cuantitativo
            </span>
          )}
        </div>
        <span className="text-[11.5px] font-medium text-slate-500 tabular-nums dark:text-slate-400">
          Al cierre del {formatDateES(asOfDate)}
        </span>
      </div>

      {/* Titular + Narrativa principal */}
      <h2 className="mt-3 text-[18px] leading-snug font-bold tracking-[-0.02em] text-slate-900 sm:text-[19px] dark:text-slate-50">
        {briefing.headline}
      </h2>

      <div className="mt-2.5 space-y-2 text-[14px] leading-[1.65] text-slate-600 dark:text-slate-300">
        {visibleParagraphs.map((paragraph, idx) => (
          <p key={idx}>{paragraph}</p>
        ))}
        {hasExtraParagraphs && (
          <button
            type="button"
            onClick={() => setFullTextOpen((v) => !v)}
            className="inline-flex cursor-pointer items-center gap-1 text-[12px] font-semibold text-blue-700 hover:underline dark:text-blue-400"
          >
            {fullTextOpen ? (
              <>
                <ChevronUp className="h-3.5 w-3.5" />
                Mostrar resumen breve
              </>
            ) : (
              <>
                <ChevronDown className="h-3.5 w-3.5" />
                Leer análisis completo (+{briefing.paragraphs.length - 2}{" "}
                {briefing.paragraphs.length - 2 === 1 ? "párrafo" : "párrafos"})
              </>
            )}
          </button>
        )}
      </div>

      {/* Catalizador de mercado y próxima cita */}
      {hasCatalyst && (
        <div
          id="briefing-catalyst-box"
          className="mt-3.5 rounded-xl border border-blue-200/80 bg-blue-50/50 px-4 py-3 text-[12.5px] leading-relaxed text-slate-700 dark:border-blue-900/60 dark:bg-blue-950/30 dark:text-slate-200"
        >
          {briefing.market_catalyst && (
            <p>
              <strong className="font-semibold text-blue-900 dark:text-blue-300">
                Catalizador:
              </strong>{" "}
              {briefing.market_catalyst}
            </p>
          )}
          {briefing.watch_next && (
            <p className={briefing.market_catalyst ? "mt-1" : ""}>
              <strong className="font-semibold text-blue-900 dark:text-blue-300">
                Qué vigilar:
              </strong>{" "}
              {briefing.watch_next}
            </p>
          )}
          {sources.length > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-blue-700 dark:text-blue-300">
              <span className="font-semibold text-slate-500 dark:text-slate-400">Fuentes:</span>
              {sources.slice(0, 3).map((src) => (
                <a
                  key={src.url}
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-md border border-blue-200/80 bg-white/90 px-2 py-0.5 font-medium transition hover:border-blue-400 hover:underline dark:border-blue-800/70 dark:bg-slate-900/80 dark:hover:border-blue-500"
                >
                  <span className="max-w-[190px] truncate">{src.title}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                </a>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Franja compacta: Análogo histórico 10A + Pulso 5 sesiones */}
      {(analog || shifts.length > 0) && (
        <div
          id="briefing-analog-shifts"
          className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-100 pt-3.5 lg:grid-cols-12 dark:border-slate-800"
        >
          {analog && (
            <div className="flex flex-col justify-center rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-2.5 lg:col-span-7 dark:border-slate-800 dark:bg-slate-950/50">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
                  <History className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
                  Análogo histórico (10A)
                </span>
                <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[10.5px] font-semibold text-slate-700 tabular-nums dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
                  {analog.date_es} · Similitud {analog.similarity_pct}% · Score{" "}
                  {analog.analog_score?.toFixed(1) ?? "N/D"}
                </span>
              </div>
              <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-slate-600 tabular-nums dark:text-slate-300">
                {(analog.qqq_fwd_3m_pct !== null ||
                  analog.qqq_fwd_6m_pct !== null ||
                  analog.qqq_fwd_1y_pct !== null) && (
                  <span>
                    <strong className="text-slate-900 dark:text-slate-100">QQQ después:</strong>{" "}
                    +3M <strong>{formatSigned(analog.qqq_fwd_3m_pct, "%")}</strong> · +6M{" "}
                    <strong>{formatSigned(analog.qqq_fwd_6m_pct, "%")}</strong> · +1A{" "}
                    <strong>{formatSigned(analog.qqq_fwd_1y_pct, "%")}</strong>
                  </span>
                )}
                {(analog.smh_fwd_3m_pct !== null ||
                  analog.smh_fwd_6m_pct !== null ||
                  analog.smh_fwd_1y_pct !== null) && (
                  <span>
                    <strong className="text-slate-900 dark:text-slate-100">SMH:</strong>{" "}
                    +3M <strong>{formatSigned(analog.smh_fwd_3m_pct, "%")}</strong> · +6M{" "}
                    <strong>{formatSigned(analog.smh_fwd_6m_pct, "%")}</strong> · +1A{" "}
                    <strong>{formatSigned(analog.smh_fwd_1y_pct, "%")}</strong>
                  </span>
                )}
              </div>
            </div>
          )}

          {shifts.length > 0 && (
            <div
              className={`flex flex-col justify-center rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-2.5 dark:border-slate-800 dark:bg-slate-950/50 ${
                analog ? "lg:col-span-5" : "lg:col-span-12"
              }`}
            >
              <div className="flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.06em] text-slate-600 uppercase dark:text-slate-400">
                <Activity className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
                Pulso reciente (5 sesiones)
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1.5 tabular-nums">
                {shifts.map((sh) => (
                  <span
                    key={sh.label}
                    className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold ${shiftPillClass(
                      sh.tone
                    )}`}
                  >
                    <span className="opacity-80">{sh.label}:</span>
                    <span>{sh.value}</span>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Desplegable discreto para las 3 claves tácticas extra, evitando sobrecarga inicial */}
      {tacticalBrief.length > 0 && (
        <div className="mt-3.5 border-t border-slate-100 pt-3 dark:border-slate-800">
          <button
            type="button"
            onClick={() => setNotesOpen((v) => !v)}
            aria-expanded={notesOpen}
            className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/60 px-3.5 py-2 text-left transition hover:border-blue-300 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-950/40 dark:hover:border-blue-500/50 dark:hover:bg-slate-800/70"
          >
            <div className="min-w-0">
              <span className="text-[11.5px] font-semibold text-slate-800 dark:text-slate-200">
                Claves rápidas del día ({tacticalBrief.length})
              </span>
              <span className="ml-2 text-[11.5px] text-slate-500 dark:text-slate-400">
                Resumen breve de régimen, riesgos y sesgo sugerido.
              </span>
            </div>
            <span className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
              {notesOpen ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Minimizar
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Desplegar
                </>
              )}
            </span>
          </button>

          {notesOpen && (
            <div className="mt-2.5 grid grid-cols-1 gap-2.5 md:grid-cols-3">
              {tacticalBrief.map((item) => (
                <div
                  key={item.label}
                  className="rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 dark:border-slate-800 dark:bg-slate-950/50"
                >
                  <div className="text-[10.5px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
                    {item.label}
                  </div>
                  <p className="mt-1 text-[12px] leading-relaxed text-slate-600 dark:text-slate-300">
                    {item.text}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

