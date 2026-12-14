"use client";

import { ArrowRight, Landmark, TrendingUp } from "lucide-react";
import type { AnyModuleData } from "@/lib/types";

interface ModuleScoreStripProps {
  modules: AnyModuleData[];
  macroSubscore?: number | null;
  marketSubscore?: number | null;
  macroWeightPct?: number;
  marketWeightPct?: number;
}

const SHORT_NAMES: Record<string, string> = {
  liquidity: "Liquidez Neta Fed y NFCI",
  real_rates: "Política Monetaria y Tipos Reales",
  economic_growth: "Crecimiento Económico y Empleo",
  inflation: "Inflación (Core PCE) y Expectativas",
  price_of_risk: "Estrés Crediticio y Financiero",
  tech_extension: "Sobreextensión Tech, Semis y Growth",
  market_breadth: "Amplitud US y Global BofA",
  volatility: "Volatilidad Nasdaq y Curva VIX",
  cyclicals_defensives: "Rotación Cíclicos vs. Defensivos",
};

const PILLAR_ES: Record<string, string> = {
  Policy: "Política monetaria",
  Profits: "Economía real",
  "Credit & Stress": "Crédito y riesgo",
  Positioning: "Posicionamiento",
};

export function scoreColorClasses(score: number | null): string {
  if (score === null) return "bg-[#F3F4F6] text-[#6B7280]";
  if (score >= 76) return "bg-[#FEF2F2] text-[#B91C1C]";
  if (score >= 65) return "bg-[#FFFBEB] text-[#B45309]";
  if (score < 25) return "bg-[#ECFDF5] text-[#15803D]";
  if (score < 40) return "bg-[#F0FDFA] text-[#0F766E]";
  return "bg-[#F3F4F6] text-[#374151]";
}

function sentimentBadge(tone?: string): string {
  switch (tone) {
    case "green":
      return "bg-[#DCFCE7] text-[#166534]";
    case "teal":
      return "bg-[#CCFBF1] text-[#115E59]";
    case "amber":
      return "bg-[#FEF3C7] text-[#92400E]";
    case "red":
      return "bg-[#FEE2E2] text-[#991B1B]";
    default:
      return "bg-[#F1F5F9] text-[#475569]";
  }
}

function ComponentTable({
  title,
  weightPct,
  subscore,
  icon,
  headerBg,
  modules,
}: {
  title: string;
  weightPct: number;
  subscore?: number | null;
  icon: React.ReactNode;
  headerBg: string;
  modules: AnyModuleData[];
}) {
  return (
    <div className="overflow-hidden rounded-xl border border-[#E6E8EC] bg-white">
      <div className={`flex items-center justify-between px-4 py-2.5 text-white ${headerBg}`}>
        <div className="flex items-center gap-2 text-xs font-bold tracking-wide uppercase">
          {icon}
          <span>{title}</span>
        </div>
        <div className="flex items-center gap-2 text-xs tabular-nums">
          <span className="rounded bg-white/15 px-1.5 py-0.5 font-semibold">
            Peso {weightPct}%
          </span>
          {subscore !== null && subscore !== undefined && (
            <span className="font-extrabold">{subscore.toFixed(1)} / 100</span>
          )}
        </div>
      </div>

      <table className="w-full border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-[#EDF0F3] bg-[#F8FAFC] text-[10.5px] font-semibold tracking-wide text-[#64748B] uppercase">
            <th className="py-2 pr-2 pl-4">Sección</th>
            <th className="hidden py-2 px-2 sm:table-cell">Dimensión</th>
            <th className="py-2 px-2 text-right">Peso</th>
            <th className="py-2 px-2 text-right">Score</th>
            <th className="py-2 pr-4 pl-2 text-right">Estado</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#F1F5F9]">
          {modules.map((m) => (
            <tr
              key={m.id}
              className="group transition hover:bg-[#F8FAFC]"
            >
              <td className="py-2.5 pr-2 pl-4">
                <a
                  href={`#module-${m.id}`}
                  className="flex items-center gap-2 font-semibold text-[#111827] group-hover:text-[#2573C2]"
                >
                  <span className="w-5 shrink-0 font-mono text-[11px] font-medium text-[#94A3B8]">
                    M{m.number}
                  </span>
                  <span className="truncate">{SHORT_NAMES[m.id] || m.title}</span>
                </a>
              </td>
              <td className="hidden py-2.5 px-2 text-[11px] text-[#64748B] sm:table-cell">
                {m.pillar_label || (m.pillar_3p ? PILLAR_ES[m.pillar_3p] || m.pillar_3p : "—")}
              </td>
              <td className="py-2.5 px-2 text-right font-medium text-[#64748B] tabular-nums">
                {Math.round(m.weight * 100)}%
              </td>
              <td className="py-2.5 px-2 text-right font-bold text-[#111827] tabular-nums">
                {m.score !== null ? m.score.toFixed(0) : "N/D"}
              </td>
              <td className="py-2.5 pr-4 pl-2 text-right">
                <span
                  className={`inline-block min-w-[74px] rounded-md px-2 py-0.5 text-center text-[10.5px] font-bold ${sentimentBadge(
                    m.sentiment?.tone
                  )}`}
                >
                  {m.sentiment?.label || "Neutral"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ModuleScoreStrip({
  modules,
  macroSubscore,
  marketSubscore,
  macroWeightPct = 70,
  marketWeightPct = 30,
}: ModuleScoreStripProps) {
  const macroModules = modules.filter((m) => m.category !== "market");
  const marketModules = modules.filter((m) => m.category === "market");

  return (
    <nav
      id="components-summary-table"
      aria-label="Tabla resumen de indicadores Macro y Mercado"
      className="space-y-2.5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-baseline gap-2">
          <h2 className="text-[13px] font-bold tracking-wide text-[#111827] uppercase">
            Resumen por Sección · Macro vs. Mercado &amp; Posicionamiento (Score 0–100)
          </h2>
          <span className="text-[11.5px] text-[#6B7280]">
            clic en cualquier fila para ir al detalle
          </span>
        </div>
        <a
          href="#backtest-section"
          className="inline-flex items-center gap-1 rounded-full border border-[#DBEAFE] bg-[#F8FAFF] px-3 py-1 text-[11.5px] font-semibold text-[#1D4ED8] transition hover:border-[#93C5FD]"
        >
          Backtest Histórico 10A (QQQ · SMH · SPY)
          <ArrowRight className="h-3.5 w-3.5" />
        </a>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ComponentTable
          title="Bloque Macro"
          weightPct={macroWeightPct}
          subscore={macroSubscore}
          icon={<Landmark className="h-3.5 w-3.5" />}
          headerBg="bg-[#162C4E]"
          modules={macroModules}
        />

        <ComponentTable
          title="Bloque Mercado & Posicionamiento"
          weightPct={marketWeightPct}
          subscore={marketSubscore}
          icon={<TrendingUp className="h-3.5 w-3.5" />}
          headerBg="bg-[#334155]"
          modules={marketModules}
        />
      </div>
    </nav>
  );
}
