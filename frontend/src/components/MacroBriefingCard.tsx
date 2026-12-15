"use client";

import { Activity, Compass, ExternalLink, History, Sparkles } from "lucide-react";
import { formatDateES, formatSigned } from "@/lib/api";
import type { DailyBriefing } from "@/lib/types";

interface MacroBriefingCardProps {
  asOfDate: string;
  briefing: DailyBriefing;
}

function shiftPillClass(tone: string): string {
  switch (tone) {
    case "green":
      return "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]";
    case "red":
      return "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]";
    case "amber":
      return "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]";
    case "teal":
      return "border-[#99F6E4] bg-[#F0FDFA] text-[#0F766E]";
    default:
      return "border-[#E2E8F0] bg-[#F8FAFC] text-[#334155]";
  }
}

export function MacroBriefingCard({
  asOfDate,
  briefing,
}: MacroBriefingCardProps) {
  const pills = briefing.context_pills ?? [];
  const isGemini = briefing.source === "gemini";
  const analog = briefing.historical_analog;
  const shifts = briefing.recent_shifts?.highlights ?? [];
  const hasCatalyst = Boolean(briefing.market_catalyst || briefing.watch_next);
  const sources = briefing.sources ?? [];

  return (
    <section
      id="macro-briefing-card"
      aria-label="Resumen ejecutivo y tendencias de contexto"
      className="rounded-2xl border border-[#DCE4EE] bg-gradient-to-b from-[#F8FAFD] to-white px-5 py-5 sm:px-6 sm:py-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#162C4E] text-white">
            <Compass className="h-3.5 w-3.5" />
          </span>
          <span className="text-[11px] font-bold tracking-[0.08em] text-[#162C4E] uppercase">
            Lectura del Escenario · Contexto y Tendencias
          </span>
          {isGemini ? (
            <span
              className="inline-flex items-center gap-1 rounded-full border border-[#DDD6FE] bg-[#F5F3FF] px-2 py-0.5 text-[10.5px] font-semibold text-[#5B21B6]"
              title={
                briefing.grounded
                  ? "Síntesis diaria generada con Gemini 4 Hydrogen sobre datos verificados + contexto web"
                  : "Síntesis diaria generada con Gemini 4 Hydrogen sobre datos verificados del modelo"
              }
            >
              <Sparkles className="h-3 w-3" />
              {briefing.model_label || "Gemini 4 Hydrogen"}
            </span>
          ) : (
            <span
              className="inline-flex items-center rounded-full border border-[#E2E8F0] bg-white px-2 py-0.5 text-[10.5px] font-medium text-[#64748B]"
              title="Lectura cuantitativa determinista sobre los datos del modelo"
            >
              Motor cuantitativo
            </span>
          )}
        </div>
        <span className="text-[11.5px] font-medium text-[#64748B] tabular-nums">
          Al cierre del {formatDateES(asOfDate)}
        </span>
      </div>

      <h2 className="mt-2.5 text-[18px] leading-snug font-bold tracking-[-0.02em] text-[#111827]">
        {briefing.headline}
      </h2>

      {pills.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {pills.map((pill) => (
            <div
              key={pill.label}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1 text-[11.5px]"
            >
              <span className="font-medium text-[#64748B]">{pill.label}:</span>
              <span className="font-semibold text-[#111827]">{pill.value}</span>
            </div>
          ))}
        </div>
      )}

      <div className="mt-3.5 space-y-2.5 text-[14px] leading-[1.65] text-[#334155]">
        {briefing.paragraphs.map((paragraph, idx) => (
          <p key={idx}>{paragraph}</p>
        ))}
      </div>

      {/* Catalizador de mercado y próxima cita (enriquecido con Gemini 4 Hydrogen + Grounding) */}
      {hasCatalyst && (
        <div
          id="briefing-catalyst-box"
          className="mt-3.5 rounded-xl border border-[#E9D5FF] bg-[#FAF5FF]/70 px-4 py-2.5 text-[12.5px] leading-snug text-[#3B0764]"
        >
          {briefing.market_catalyst && (
            <p>
              <strong className="font-bold text-[#5B21B6]">Catalizador de mercado:</strong>{" "}
              {briefing.market_catalyst}
            </p>
          )}
          {briefing.watch_next && (
            <p className={briefing.market_catalyst ? "mt-1" : ""}>
              <strong className="font-bold text-[#5B21B6]">Qué vigilar ahora:</strong>{" "}
              {briefing.watch_next}
            </p>
          )}
          {sources.length > 0 && (
            <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-[#6D28D9]">
              <span className="font-semibold">Fuentes:</span>
              {sources.slice(0, 3).map((src) => (
                <a
                  key={src.url}
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded bg-white/80 px-1.5 py-0.5 font-medium ring-1 ring-[#DDD6FE] hover:underline"
                >
                  <span className="max-w-[200px] truncate">{src.title}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                </a>
              ))}
            </div>
          )}
        </div>
      )}

      {briefing.tactical_brief && briefing.tactical_brief.length > 0 && (
        <div className="mt-4 grid grid-cols-1 gap-2.5 border-t border-[#E6EDF5] pt-3.5 md:grid-cols-3">
          {briefing.tactical_brief.map((item) => (
            <div
              key={item.label}
              className="rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5"
            >
              <div className="text-[10.5px] font-bold tracking-[0.06em] text-[#162C4E] uppercase">
                {item.label}
              </div>
              <p className="mt-1 text-[12px] leading-snug text-[#334155]">
                {item.text}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Análogo histórico 10A + Cambios recientes (1D / 5D) — siempre calculados en Python 100% causal */}
      {(analog || shifts.length > 0) && (
        <div
          id="briefing-analog-shifts"
          className="mt-3.5 grid grid-cols-1 gap-2.5 border-t border-[#E6EDF5] pt-3.5 lg:grid-cols-12"
        >
          {analog && (
            <div className="rounded-xl border border-[#DCE4EE] bg-[#F8FAFD] px-3.5 py-2.5 lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.06em] text-[#162C4E] uppercase">
                  <History className="h-3.5 w-3.5 text-[#2573C2]" />
                  Análogo histórico más cercano (10A)
                </span>
                <span className="rounded-full bg-white px-2 py-0.5 text-[10.5px] font-bold text-[#162C4E] ring-1 ring-[#CBD5E1] tabular-nums">
                  {analog.date_es} · Similitud {analog.similarity_pct}% · Score {analog.analog_score?.toFixed(1) ?? "N/D"}
                </span>
              </div>
              <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-[#334155] tabular-nums">
                {(analog.qqq_fwd_3m_pct !== null || analog.qqq_fwd_6m_pct !== null || analog.qqq_fwd_1y_pct !== null) && (
                  <span>
                    <strong className="text-[#111827]">QQQ tras esa fecha:</strong>{" "}
                    +3M <strong>{formatSigned(analog.qqq_fwd_3m_pct, "%")}</strong> · +6M{" "}
                    <strong>{formatSigned(analog.qqq_fwd_6m_pct, "%")}</strong> · +1A{" "}
                    <strong>{formatSigned(analog.qqq_fwd_1y_pct, "%")}</strong>
                  </span>
                )}
                {(analog.smh_fwd_3m_pct !== null || analog.smh_fwd_6m_pct !== null || analog.smh_fwd_1y_pct !== null) && (
                  <span>
                    <strong className="text-[#111827]">SMH:</strong>{" "}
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
              className={`rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 ${
                analog ? "lg:col-span-5" : "lg:col-span-12"
              }`}
            >
              <div className="flex items-center gap-1.5 text-[10.5px] font-bold tracking-[0.06em] text-[#475569] uppercase">
                <Activity className="h-3.5 w-3.5 text-[#2573C2]" />
                Pulso reciente (últimas 5 sesiones)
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
    </section>
  );
}
