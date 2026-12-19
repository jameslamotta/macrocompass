"use client";

import { Landmark, TrendingDown, TrendingUp } from "lucide-react";
import { formatSigned } from "@/lib/api";
import type { AnyModuleData, TopMovers1M } from "@/lib/types";

interface ModuleScoreStripProps {
  modules: AnyModuleData[];
  macroSubscore?: number | null;
  marketSubscore?: number | null;
  macroWeightPct?: number;
  marketWeightPct?: number;
  topMovers1m?: TopMovers1M;
}

const SHORT_NAMES: Record<string, string> = {
  liquidity: "Liquidez Neta Fed y NFCI",
  real_rates: "Política Monetaria y Tipos Reales",
  economic_growth: "Crecimiento Económico y Empleo",
  inflation: "Inflación (Core PCE) y Expectativas",
  price_of_risk: "Estrés Crediticio y Financiero",
  tech_extension: "Sobreextensión Tech, Semis y Growth",
  market_breadth: "Amplitud US y Global",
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
  if (score === null) {
    return "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400";
  }
  if (score >= 76) {
    return "bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300";
  }
  if (score >= 65) {
    return "bg-amber-50 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300";
  }
  if (score < 25) {
    return "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300";
  }
  if (score < 40) {
    return "bg-teal-50 text-teal-700 dark:bg-teal-950/60 dark:text-teal-300";
  }
  return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";
}

function sentimentBadge(tone?: string): string {
  switch (tone) {
    case "green":
      return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300";
    case "teal":
      return "bg-teal-100 text-teal-800 dark:bg-teal-950/70 dark:text-teal-300";
    case "amber":
      return "bg-amber-100 text-amber-900 dark:bg-amber-950/70 dark:text-amber-300";
    case "red":
      return "bg-red-100 text-red-800 dark:bg-red-950/70 dark:text-red-300";
    default:
      return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";
  }
}

function ComponentTable({
  title,
  weightPct,
  subscore,
  icon,
  accentClass,
  modules,
}: {
  title: string;
  weightPct: number;
  subscore?: number | null;
  icon: React.ReactNode;
  accentClass: string;
  modules: AnyModuleData[];
}) {
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-200/80 bg-slate-50/90 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/60">
        <div className="flex items-center gap-2 text-xs font-bold tracking-wide text-slate-800 uppercase dark:text-slate-100">
          <span
            className={`flex h-6 w-6 items-center justify-center rounded-lg text-white ${accentClass}`}
          >
            {icon}
          </span>
          <span>{title}</span>
        </div>
        <div className="flex items-center gap-2 text-xs tabular-nums">
          <span className="rounded-md border border-slate-200 bg-white px-2 py-0.5 font-semibold text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
            Peso {weightPct}%
          </span>
          {subscore !== null && subscore !== undefined && (
            <span className="font-extrabold text-slate-900 dark:text-slate-50">
              {subscore.toFixed(1)} / 100
            </span>
          )}
        </div>
      </div>

      <table className="w-full border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-slate-100 bg-slate-50/50 text-[10.5px] font-semibold tracking-wide text-slate-500 uppercase dark:border-slate-800 dark:bg-slate-950/40 dark:text-slate-400">
            <th className="py-2 pr-2 pl-4">Módulo</th>
            <th className="hidden py-2 px-2 sm:table-cell">Dato</th>
            <th className="hidden py-2 px-2 md:table-cell">Aporte</th>
            <th className="py-2 px-2 text-right">Δ 1M</th>
            <th className="py-2 px-2 text-right">Score</th>
            <th className="py-2 pr-4 pl-2 text-right">Estado</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {modules.map((m) => {
            const delta = m.score_1m_delta;
            const contrib =
              m.weighted_contribution ??
              (m.score !== null ? Math.round(m.score * m.weight * 10) / 10 : null);
            const maxContrib = Math.round(m.weight * 100);
            const barPct =
              contrib !== null && maxContrib > 0
                ? Math.max(0, Math.min(100, (contrib / maxContrib) * 100))
                : 0;
            const deltaColor =
              delta === null || delta === undefined || Math.abs(delta) < 1.5
                ? "text-slate-500 dark:text-slate-400"
                : delta > 0
                ? "text-amber-700 dark:text-amber-400"
                : "text-teal-700 dark:text-teal-400";

            const datoLabel = m.freshness?.observation_period || m.freshness?.frequency || "—";
            const isStale = Boolean(m.freshness?.stale_warning);

            return (
              <tr
                key={m.id}
                className="group transition hover:bg-slate-50/80 dark:hover:bg-slate-800/50"
              >
                <td className="py-2.5 pr-2 pl-4">
                  <a
                    href={`#module-${m.id}`}
                    className="flex items-center gap-2 font-semibold text-slate-900 group-hover:text-blue-700 dark:text-slate-100 dark:group-hover:text-blue-400"
                    title={
                      m.pillar_label ||
                      (m.pillar_3p ? PILLAR_ES[m.pillar_3p] || m.pillar_3p : undefined)
                    }
                  >
                    <span className="w-5 shrink-0 font-mono text-[11px] font-medium text-slate-400 dark:text-slate-500">
                      M{m.number}
                    </span>
                    <span className="truncate">{SHORT_NAMES[m.id] || m.title}</span>
                  </a>
                </td>
                <td
                  className="hidden max-w-[140px] py-2.5 px-2 sm:table-cell"
                  title={m.freshness?.lag_note}
                >
                  <span
                    className={`inline-flex max-w-full items-center gap-1 truncate font-mono text-[10.5px] tabular-nums ${
                      isStale
                        ? "font-semibold text-amber-700 dark:text-amber-400"
                        : "text-slate-500 dark:text-slate-400"
                    }`}
                  >
                    {isStale && (
                      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                    )}
                    <span className="truncate">{datoLabel}</span>
                  </span>
                </td>
                <td
                  className="hidden py-2.5 px-2 md:table-cell"
                  title={
                    m.expz_contribution !== null && m.expz_contribution !== undefined
                      ? `Aporte ExpZ vs neutral 50: ${formatSigned(m.expz_contribution, " pts", 2)}`
                      : undefined
                  }
                >
                  <div className="flex items-center gap-2 tabular-nums">
                    <div className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                      <div
                        className="h-full rounded-full bg-blue-600 dark:bg-blue-500"
                        style={{ width: `${barPct}%` }}
                      />
                    </div>
                    <span className="text-[10.5px] font-medium text-slate-500 dark:text-slate-400">
                      {contrib !== null ? `${contrib.toFixed(1)}` : "—"}/{maxContrib}
                    </span>
                  </div>
                </td>
                <td className={`py-2.5 px-2 text-right font-semibold tabular-nums ${deltaColor}`}>
                  {delta !== null && delta !== undefined ? formatSigned(delta, "", 0) : "—"}
                </td>
                <td className="py-2.5 px-2 text-right font-bold text-slate-900 tabular-nums dark:text-slate-50">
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
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function ModuleScoreStrip({
  modules,
  macroSubscore,
  marketSubscore,
  macroWeightPct = 65,
  marketWeightPct = 35,
  topMovers1m,
}: ModuleScoreStripProps) {
  const macroModules = modules.filter((m) => m.category !== "market");
  const marketModules = modules.filter((m) => m.category === "market");
  const hasMovers =
    topMovers1m && (topMovers1m.rising.length > 0 || topMovers1m.falling.length > 0);

  return (
    <nav
      id="components-summary-table"
      aria-label="Tabla resumen de indicadores Macro y Mercado"
      className="scroll-mt-28 space-y-3"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex flex-wrap items-baseline gap-2">
          <h3 className="text-[12.5px] font-bold tracking-wide text-slate-900 uppercase dark:text-slate-100">
            Resumen por Módulo · Macro vs. Mercado (0–100)
          </h3>
          <span className="text-[11.5px] text-slate-500 dark:text-slate-400">
            clic en cualquier fila para abrir su gráfico en Sección 2
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ComponentTable
          title="Bloque Macro"
          weightPct={macroWeightPct}
          subscore={macroSubscore}
          icon={<Landmark className="h-3.5 w-3.5" />}
          accentClass="bg-blue-600"
          modules={macroModules}
        />

        <ComponentTable
          title="Bloque Mercado & Posicionamiento"
          weightPct={marketWeightPct}
          subscore={marketSubscore}
          icon={<TrendingUp className="h-3.5 w-3.5" />}
          accentClass="bg-slate-700"
          modules={marketModules}
        />
      </div>

      {hasMovers && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-[11.5px] dark:border-slate-800 dark:bg-slate-900">
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            Qué ha movido el Score en 1M{" "}
            <span className="font-normal text-slate-500 dark:text-slate-400">
              (impacto ponderado)
            </span>
            :
          </span>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 tabular-nums">
            {topMovers1m.rising.length > 0 && (
              <span className="inline-flex flex-wrap items-center gap-1.5 text-amber-800 dark:text-amber-300">
                <TrendingUp className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                <strong>Calientan:</strong>
                {topMovers1m.rising.map((mv) => (
                  <a
                    key={mv.id}
                    href={`#module-${mv.id}`}
                    title={`Impacto ponderado en el Score: ${formatSigned(mv.weighted_impact_1m, " pts", 1)}`}
                    className="rounded-md border border-amber-200 bg-amber-50 px-1.5 py-0.5 font-semibold hover:underline dark:border-amber-800/70 dark:bg-amber-950/60"
                  >
                    M{mv.number} {SHORT_NAMES[mv.id]?.split(" ")[0] ?? mv.title} (
                    {formatSigned(mv.delta_1m, "", 0)} ·{" "}
                    {formatSigned(mv.weighted_impact_1m, " pts", 1)})
                  </a>
                ))}
              </span>
            )}
            {topMovers1m.falling.length > 0 && (
              <span className="inline-flex flex-wrap items-center gap-1.5 text-teal-700 dark:text-teal-300">
                <TrendingDown className="h-3.5 w-3.5 shrink-0 text-teal-600 dark:text-teal-400" />
                <strong>Enfrían:</strong>
                {topMovers1m.falling.map((mv) => (
                  <a
                    key={mv.id}
                    href={`#module-${mv.id}`}
                    title={`Impacto ponderado en el Score: ${formatSigned(mv.weighted_impact_1m, " pts", 1)}`}
                    className="rounded-md border border-teal-200 bg-teal-50 px-1.5 py-0.5 font-semibold hover:underline dark:border-teal-800/70 dark:bg-teal-950/60"
                  >
                    M{mv.number} {SHORT_NAMES[mv.id]?.split(" ")[0] ?? mv.title} (
                    {formatSigned(mv.delta_1m, "", 0)} ·{" "}
                    {formatSigned(mv.weighted_impact_1m, " pts", 1)})
                  </a>
                ))}
              </span>
            )}
          </div>
        </div>
      )}
    </nav>
  );
}

