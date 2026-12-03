"use client";

import { Newspaper } from "lucide-react";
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
  return (
    <section
      id="macro-briefing-card"
      aria-label="Resumen macro del día y contexto financiero global"
      className="rounded-2xl border border-[#E6E8EC] bg-white px-5 py-4 sm:px-6 sm:py-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#F3F4F6] text-[#2573C2]">
            <Newspaper className="h-3.5 w-3.5" />
          </span>
          <span className="text-[11px] font-semibold tracking-[0.08em] text-[#4B5563] uppercase">
            Pulso Macro del Día · Contexto Financiero Global
          </span>
        </div>
        <span className="text-[11.5px] font-medium text-[#7B8494] tabular-nums">
          Actualizado al cierre del {formatDateES(asOfDate)}
        </span>
      </div>

      <h2 className="mt-2 text-[16px] leading-snug font-bold tracking-[-0.015em] text-[#111827]">
        {briefing.headline}
      </h2>

      <div className="mt-2.5 space-y-2 text-[13.5px] leading-relaxed text-[#374151]">
        {briefing.paragraphs.map((paragraph, idx) => (
          <p key={idx}>{paragraph}</p>
        ))}
      </div>
    </section>
  );
}
