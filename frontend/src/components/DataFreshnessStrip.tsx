"use client";

import { AlertTriangle, CheckCircle2, Clock, Sparkles } from "lucide-react";
import type { DashboardMetadata, DataQualityGroup } from "@/lib/types";

interface DataFreshnessStripProps {
  metadata?: DashboardMetadata | null;
  asOfDate?: string | null;
}

function statusDotClass(status: string): string {
  switch (status) {
    case "fresh":
      return "bg-emerald-500";
    case "t_minus_1":
      return "bg-blue-500";
    case "weekly":
      return "bg-teal-500";
    case "lagged":
      return "bg-amber-500";
    default:
      return "bg-slate-400";
  }
}

function statusSurfaceClass(status: string): string {
  switch (status) {
    case "lagged":
      return "border-amber-200/80 bg-amber-50/45 dark:border-amber-800/60 dark:bg-amber-950/25";
    default:
      return "border-slate-200/80 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/50";
  }
}

function statusTextClass(status: string): string {
  switch (status) {
    case "fresh":
      return "text-emerald-700 dark:text-emerald-300";
    case "t_minus_1":
      return "text-blue-700 dark:text-blue-300";
    case "weekly":
      return "text-teal-700 dark:text-teal-300";
    case "lagged":
      return "text-amber-800 dark:text-amber-300";
    default:
      return "text-slate-700 dark:text-slate-200";
  }
}

export function DataFreshnessStrip({ metadata, asOfDate }: DataFreshnessStripProps) {
  const dq = metadata?.data_quality;
  const groups: DataQualityGroup[] = dq?.groups ?? [];
  if (!dq || groups.length === 0) return null;

  const afterClose = dq.fetched_after_ny_close;
  const unlocked = dq.live_unlocked_series ?? [];
  const effectiveDate = dq.as_of_date || asOfDate || null;

  return (
    <div
      id="data-freshness-strip"
      aria-label="Frescura real de datos por bloque"
      className="rounded-2xl border border-slate-200/80 bg-white px-4 py-3 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold tracking-[0.07em] text-slate-700 uppercase dark:text-slate-300">
            <Clock className="h-3.5 w-3.5 text-slate-400 dark:text-slate-500" />
            Frescura de datos
          </span>
          {effectiveDate && (
            <span className="text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
              Sesión ref. {effectiveDate}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          {afterClose === false && (
            <span
              className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 font-semibold text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-200"
              title="Los datos se descargaron antes de las 16:15 ET de la sesión de referencia; pueden variar al cierre oficial."
            >
              <AlertTriangle className="h-3 w-3 shrink-0 text-amber-600 dark:text-amber-400" />
              Instantánea intradía (previa al cierre NY 16:15 ET)
            </span>
          )}
          {afterClose === true && (
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200/80 bg-emerald-50/70 px-2.5 py-0.5 font-medium text-emerald-800 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-300">
              <CheckCircle2 className="h-3 w-3 shrink-0 text-emerald-600 dark:text-emerald-400" />
              Cierre oficial NY
            </span>
          )}
          {unlocked.length > 0 && (
            <span
              className="inline-flex items-center gap-1 rounded-full border border-blue-200/80 bg-blue-50/80 px-2.5 py-0.5 font-semibold text-blue-800 dark:border-blue-800/60 dark:bg-blue-950/45 dark:text-blue-300"
              title="Observaciones ya publicadas en FRED incluidas solo en la lectura actual, sin alterar los retardos causales del Backtest 10A."
            >
              <Sparkles className="h-3 w-3 shrink-0 text-blue-600 dark:text-blue-400" />
              Desbloqueados en vivo: {unlocked.join(", ")}
            </span>
          )}
        </div>
      </div>

      <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {groups.map((grp) => (
          <div
            key={grp.id}
            title={grp.detail}
            className={`rounded-xl border px-3 py-2 text-[11.5px] ${statusSurfaceClass(grp.status)}`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-200">
                <span className={`h-2 w-2 shrink-0 rounded-full ${statusDotClass(grp.status)}`} />
                {grp.label}
              </span>
              {grp.lag_days != null && (
                <span className="font-mono text-[10px] text-slate-500 tabular-nums dark:text-slate-400">
                  {grp.lag_days === 0 ? "hoy" : `−${grp.lag_days}d`}
                </span>
              )}
            </div>
            <div className={`mt-1 truncate font-mono text-[11px] font-semibold tabular-nums ${statusTextClass(grp.status)}`}>
              {grp.period_label}
            </div>
            {grp.caveat && (
              <div className="mt-0.5 text-[10px] leading-snug text-slate-500 dark:text-slate-400">
                {grp.caveat}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
