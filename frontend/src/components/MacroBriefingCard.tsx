"use client";

import { Compass } from "lucide-react";
import { formatDateES } from "@/lib/api";
import type { DailyBriefing } from "@/lib/types";

interface MacroBriefingCardProps {
  asOfDate: string;
  briefing: DailyBriefing;
}

export function MacroBriefingCard({
  asOfDate,
  briefing,
}: MacroBriefingCardProps) {
  const pills = briefing.context_pills ?? [];

  return (
    <section
      id="macro-briefing-card"
      aria-label="Resumen ejecutivo y tendencias de contexto"
      className="rounded-2xl border border-[#DCE4EE] bg-gradient-to-b from-[#F8FAFD] to-white px-5 py-5 sm:px-6 sm:py-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#162C4E] text-white">
            <Compass className="h-3.5 w-3.5" />
          </span>
          <span className="text-[11px] font-bold tracking-[0.08em] text-[#162C4E] uppercase">
            Lectura del Escenario · Contexto y Tendencias
          </span>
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
    </section>
  );
}
