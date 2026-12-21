"use client";

import { useState } from "react";
import {
  Activity,
  ChevronDown,
  ChevronUp,
  Compass,
  ExternalLink,
  Sparkles,
} from "lucide-react";
import { ConceptText } from "@/components/ConceptText";
import { formatDateES } from "@/lib/api";
import { NO_HIKE_WALL, textContainsConcept } from "@/lib/concepts";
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

function pulseCircleClass(tone?: string): string {
  switch (tone) {
    case "green":
      return "border-emerald-300 bg-emerald-50 text-emerald-700 ring-2 ring-emerald-100/80 dark:border-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300 dark:ring-emerald-900/40";
    case "red":
      return "border-red-300 bg-red-50 text-red-700 ring-2 ring-red-100/80 dark:border-red-700 dark:bg-red-950/70 dark:text-red-300 dark:ring-red-900/40";
    case "amber":
      return "border-amber-300 bg-amber-50 text-amber-800 ring-2 ring-amber-100/80 dark:border-amber-700 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-900/40";
    default:
      return "border-blue-200 bg-blue-50/70 text-blue-700 ring-2 ring-slate-100 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-300 dark:ring-slate-800/60";
  }
}

export function MacroBriefingCard({
  asOfDate,
  briefing,
}: MacroBriefingCardProps) {
  const [notesOpen, setNotesOpen] = useState(false);
  const [fullTextOpen, setFullTextOpen] = useState(false);

  const isGemini = briefing.source === "gemini";
  const shifts5d =
    briefing.recent_shifts?.highlights_5d ??
    briefing.recent_shifts?.highlights ??
    [];
  const shifts20d = briefing.recent_shifts?.highlights_20d ?? [];
  const tone5d = briefing.recent_shifts?.tone_5d ?? "slate";
  const tone20d = briefing.recent_shifts?.tone_20d ?? "slate";
  const hasShifts = shifts5d.length > 0 || shifts20d.length > 0;
  const hasCatalyst = Boolean(briefing.market_catalyst || briefing.watch_next);
  const sources = briefing.sources ?? [];
  const tacticalBrief = briefing.tactical_brief ?? [];
  const hasExtraParagraphs = briefing.paragraphs.length > 2;
  const visibleParagraphs =
    fullTextOpen || !hasExtraParagraphs
      ? briefing.paragraphs
      : briefing.paragraphs.slice(0, 2);

  // Mostrar el tooltip de "Muro de Subidas" una sola vez en todo el bloque de Contexto (en su primera aparición visible).
  const firstHikeWallSlot = (() => {
    if (textContainsConcept(briefing.headline, "hike_wall")) return "headline";
    for (let i = 0; i < visibleParagraphs.length; i += 1) {
      if (textContainsConcept(visibleParagraphs[i], "hike_wall")) return `p-${i}`;
    }
    if (textContainsConcept(briefing.market_catalyst, "hike_wall")) return "catalyst";
    if (textContainsConcept(briefing.watch_next, "hike_wall")) return "watch";
    for (let i = 0; i < tacticalBrief.length; i += 1) {
      if (
        textContainsConcept(tacticalBrief[i].label, "hike_wall") ||
        textContainsConcept(tacticalBrief[i].text, "hike_wall")
      ) {
        return `tb-${i}`;
      }
    }
    return null;
  })();

  const hikeWallProps = (slot: string) =>
    firstHikeWallSlot === slot
      ? { onceIds: NO_HIKE_WALL }
      : { excludeIds: NO_HIKE_WALL };

  return (
    <section
      id="macro-briefing-card"
      aria-label="Resumen ejecutivo y tendencias de contexto"
      className="rounded-2xl border border-slate-200 bg-white px-4 py-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)] sm:px-6 sm:py-5 dark:border-slate-800 dark:bg-slate-900"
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
      <h2 className="mt-3 text-[17px] leading-snug font-bold tracking-[-0.02em] text-slate-900 sm:text-[19px] dark:text-slate-50">
        <ConceptText text={briefing.headline} {...hikeWallProps("headline")} />
      </h2>

      <div className="mt-2.5 space-y-2 text-[13.5px] leading-[1.65] text-slate-600 sm:text-[14px] dark:text-slate-300">
        {visibleParagraphs.map((paragraph, idx) => (
          <p key={idx}>
            <ConceptText text={paragraph} {...hikeWallProps(`p-${idx}`)} />
          </p>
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
          className="mt-3.5 rounded-xl border border-blue-200/80 bg-blue-50/50 px-3.5 py-3 text-[12.5px] leading-relaxed text-slate-700 sm:px-4 dark:border-blue-900/60 dark:bg-blue-950/30 dark:text-slate-200"
        >
          {briefing.market_catalyst && (
            <p>
              <strong className="font-semibold text-blue-900 dark:text-blue-300">
                Catalizador:
              </strong>{" "}
              <ConceptText text={briefing.market_catalyst} {...hikeWallProps("catalyst")} />
            </p>
          )}
          {briefing.watch_next && (
            <p className={briefing.market_catalyst ? "mt-1" : ""}>
              <strong className="font-semibold text-blue-900 dark:text-blue-300">
                Qué vigilar:
              </strong>{" "}
              <ConceptText text={briefing.watch_next} {...hikeWallProps("watch")} />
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
                  <span className="max-w-[170px] truncate sm:max-w-[190px]">{src.title}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                </a>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Pulso reciente separado: Últimas 5 sesiones vs Últimas 20 sesiones */}
      {hasShifts && (
        <div
          id="briefing-recent-pulse"
          className="mt-4 border-t border-slate-100 pt-3.5 dark:border-slate-800"
        >
          <div className="mb-2.5 flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.07em] text-slate-500 uppercase dark:text-slate-400">
            <Activity className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
            Pulso reciente (5 vs 20 sesiones)
          </div>

          <div
            className={`grid grid-cols-1 gap-2.5 sm:gap-3 ${
              shifts5d.length > 0 && shifts20d.length > 0 ? "md:grid-cols-2" : ""
            }`}
          >
            {shifts5d.length > 0 && (
              <div
                id="pulse-5-sessions"
                className="flex items-start gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/50"
              >
                <div
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border text-[11px] font-extrabold tracking-tight tabular-nums ${pulseCircleClass(
                    tone5d
                  )}`}
                >
                  5S
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-[11px] font-bold tracking-[0.04em] text-slate-800 uppercase dark:text-slate-200">
                      Últimas 5 sesiones
                    </span>
                    <span className="text-[10.5px] text-slate-500 dark:text-slate-400">
                      ~1 semana
                    </span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-1.5 tabular-nums">
                    {shifts5d.map((sh) => (
                      <span
                        key={`5d-${sh.label}`}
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
              </div>
            )}

            {shifts20d.length > 0 && (
              <div
                id="pulse-20-sessions"
                className="flex items-start gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/50"
              >
                <div
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border text-[11px] font-extrabold tracking-tight tabular-nums ${pulseCircleClass(
                    tone20d
                  )}`}
                >
                  20S
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-[11px] font-bold tracking-[0.04em] text-slate-800 uppercase dark:text-slate-200">
                      Últimas 20 sesiones
                    </span>
                    <span className="text-[10.5px] text-slate-500 dark:text-slate-400">
                      ~1 mes
                    </span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-1.5 tabular-nums">
                    {shifts20d.map((sh) => (
                      <span
                        key={`20d-${sh.label}`}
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
              </div>
            )}
          </div>
        </div>
      )}

      {/* Desplegable discreto para las 3 claves tácticas extra */}
      {tacticalBrief.length > 0 && (
        <div className="mt-3.5 border-t border-slate-100 pt-3 dark:border-slate-800">
          <button
            type="button"
            onClick={() => setNotesOpen((v) => !v)}
            aria-expanded={notesOpen}
            className="flex w-full cursor-pointer items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/60 px-3.5 py-2 text-left transition hover:border-blue-300 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-950/40 dark:hover:border-blue-500/50 dark:hover:bg-slate-800/70"
          >
            <div className="min-w-0">
              <span className="text-[11.5px] font-semibold text-slate-800 dark:text-slate-200">
                Claves rápidas del día ({tacticalBrief.length})
              </span>
              <span className="ml-2 hidden text-[11.5px] text-slate-500 sm:inline dark:text-slate-400">
                Régimen, riesgos y sesgo sugerido.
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
              {tacticalBrief.map((item, idx) => {
                const labelHasHw = textContainsConcept(item.label, "hike_wall");
                const isSlot = firstHikeWallSlot === `tb-${idx}`;
                return (
                  <div
                    key={item.label}
                    className="rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 dark:border-slate-800 dark:bg-slate-950/50"
                  >
                    <div className="text-[10.5px] font-bold tracking-[0.06em] text-slate-700 uppercase dark:text-slate-300">
                      <ConceptText
                        text={item.label}
                        showIcon
                        {...(isSlot && labelHasHw
                          ? { onceIds: NO_HIKE_WALL }
                          : { excludeIds: NO_HIKE_WALL })}
                      />
                    </div>
                    <p className="mt-1 text-[12px] leading-relaxed text-slate-600 dark:text-slate-300">
                      <ConceptText
                        text={item.text}
                        {...(isSlot && !labelHasHw
                          ? { onceIds: NO_HIKE_WALL }
                          : { excludeIds: NO_HIKE_WALL })}
                      />
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

