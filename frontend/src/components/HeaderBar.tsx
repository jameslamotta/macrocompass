"use client";

import { Compass, RefreshCw } from "lucide-react";
import { IS_STATIC_MODE, formatDateES } from "@/lib/api";
import type { DashboardMetadata } from "@/lib/types";

interface HeaderBarProps {
  asOfDate: string;
  metadata: DashboardMetadata;
  refreshing: boolean;
  onRefresh: () => void;
  macroWeightPct?: number;
  marketWeightPct?: number;
  capMax?: number;
  euphMin?: number;
}

export function HeaderBar({
  asOfDate,
  metadata,
  refreshing,
  onRefresh,
  macroWeightPct = 70,
  marketWeightPct = 30,
  capMax = 25,
  euphMin = 76,
}: HeaderBarProps) {
  const isApiMode = metadata.fred_source_mode === "fred_api";

  return (
    <header className="sticky top-0 z-30 border-b border-[#E6E8EC] bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-[1260px] flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#111827] text-white">
            <Compass className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-baseline gap-2">
              <h1 className="text-[19px] font-bold tracking-[-0.025em] text-[#111827]">
                MacroCompass
              </h1>
              <span className="text-xs font-semibold tracking-wide text-[#2573C2]">
                Macro · Mercado &amp; Posicionamiento
              </span>
            </div>
            <p className="text-[12px] text-[#6B7280]">
              {macroWeightPct}% Macro · {marketWeightPct}% Mercado &amp; Posicionamiento · Escala 0–100 (&lt;{capMax} Capitulación · ≥{euphMin} Euforia)
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
              isApiMode
                ? "bg-[#ECFDF5] text-[#15803D]"
                : "bg-[#F3F4F6] text-[#4B5563]"
            }`}
            title={
              isApiMode
                ? "Conectado con FRED_API_KEY (historial completo)"
                : "Modo sin clave: CSV público de FRED (añade FRED_API_KEY para historial 10Y en crédito)"
            }
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isApiMode ? "bg-[#16A34A]" : "bg-[#2573C2]"
              }`}
            />
            {isApiMode ? "FRED API" : "FRED CSV público"}
          </span>

          <span className="rounded-full bg-[#F5F6F8] px-2.5 py-1 font-medium text-[#374151] tabular-nums">
            Cierre: {formatDateES(asOfDate)}
          </span>

          {IS_STATIC_MODE ? (
            <span className="rounded-full bg-[#EFF6FF] px-2.5 py-1 font-medium text-[#1D4ED8]">
              Auto · Cierre NY
            </span>
          ) : (
            <button
              id="btn-refresh-data"
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#D1D5DB] bg-white px-3 py-1.5 font-medium text-[#111827] transition hover:bg-[#F9FAFB] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
              />
              {refreshing ? "Actualizando..." : "Actualizar"}
            </button>
          )}
        </div>
      </div>

      {/* Navegación rápida entre las 3 secciones principales */}
      <nav
        aria-label="Navegación entre secciones principales"
        className="border-t border-[#F1F5F9] bg-[#FAFBFD]/90"
      >
        <div className="mx-auto flex max-w-[1260px] flex-wrap items-center gap-2 px-4 py-1.5 text-[11.5px] sm:px-6 lg:px-8">
          <span className="font-semibold text-[#64748B]">Ir a:</span>
          <a
            href="#section-1-overview"
            className="rounded-md bg-white px-2.5 py-0.5 font-semibold text-[#162C4E] ring-1 ring-[#DCE4EE] transition hover:bg-[#EFF6FF]"
          >
            1. Visión General, Estrategia y Táctica
          </a>
          <a
            href="#section-2-indicators"
            className="rounded-md bg-white px-2.5 py-0.5 font-semibold text-[#1E293B] ring-1 ring-[#E2E8F0] transition hover:bg-[#F3F4F6]"
          >
            2. Indicadores Macro, Mercado y Backtest
          </a>
          <a
            href="#section-3-euphoria"
            className="rounded-md bg-white px-2.5 py-0.5 font-semibold text-[#5B21B6] ring-1 ring-[#E9D5FF] transition hover:bg-[#FAF5FF]"
          >
            3. Venta en Euforia · Mag7 y Semis
          </a>
        </div>
      </nav>
    </header>
  );
}
