"use client";

import { useSyncExternalStore } from "react";
import { Compass, Moon, RefreshCw, Sun } from "lucide-react";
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

const THEME_EVENT = "macrocompass-theme-change";

function subscribeTheme(callback: () => void) {
  window.addEventListener(THEME_EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(THEME_EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

function getThemeSnapshot(): boolean {
  return document.documentElement.classList.contains("dark");
}

function getServerThemeSnapshot(): boolean {
  return false;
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
  const dark = useSyncExternalStore(
    subscribeTheme,
    getThemeSnapshot,
    getServerThemeSnapshot
  );

  const toggleTheme = () => {
    const next = !dark;
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("macrocompass-theme", next ? "dark" : "light");
    } catch {
      // ignore storage errors
    }
    window.dispatchEvent(new Event(THEME_EVENT));
  };

  const isApiMode = metadata.fred_source_mode === "fred_api";

  const shortDate = (() => {
    const es = formatDateES(asOfDate);
    const parts = es.split("/");
    return parts.length === 3 ? `${parts[0]}/${parts[1]}` : es;
  })();

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/90 bg-white/95 backdrop-blur-md transition-colors dark:border-slate-800 dark:bg-[#0B1120]/95">
      <div className="mx-auto flex max-w-[1260px] items-center justify-between gap-2 px-3 py-2 sm:gap-3 sm:px-6 sm:py-3 lg:px-8">
        <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-white shadow-xs sm:h-9 sm:w-9 dark:bg-blue-600">
            <Compass className="h-4 w-4 sm:h-5 sm:w-5" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-2">
              <h1 className="truncate text-[16px] font-bold tracking-[-0.025em] text-slate-900 sm:text-[18px] dark:text-slate-50">
                MacroCompass
              </h1>
              <span className="hidden text-xs font-medium text-slate-500 md:inline dark:text-slate-400">
                {macroWeightPct}% Macro · {marketWeightPct}% Mercado · &lt;{capMax} Compra · ≥{euphMin} Euforia
              </span>
            </div>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1.5 text-xs sm:gap-2">
          <span
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-700 tabular-nums sm:px-3 sm:py-1.5 dark:border-slate-700/80 dark:bg-slate-900 dark:text-slate-300"
            title={
              isApiMode
                ? `Cierre ${formatDateES(asOfDate)} · FRED API + Yahoo Finance`
                : `Cierre ${formatDateES(asOfDate)} · FRED público + Yahoo Finance`
            }
          >
            <span
              className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                isApiMode ? "bg-emerald-500" : "bg-blue-500"
              }`}
            />
            <span className="sm:hidden">{shortDate}</span>
            <span className="hidden sm:inline">Cierre {formatDateES(asOfDate)}</span>
          </span>

          <button
            id="btn-refresh-data"
            type="button"
            onClick={() => {
              if (IS_STATIC_MODE) {
                const url = new URL(window.location.href);
                url.searchParams.set("v", String(Date.now()));
                window.location.replace(url.toString());
              } else {
                onRefresh();
              }
            }}
            disabled={refreshing}
            aria-label={refreshing ? "Actualizando datos" : "Actualizar datos"}
            title={
              IS_STATIC_MODE
                ? "Recargar versión más reciente evitando la caché del navegador"
                : "Actualizar datos desde FRED y Yahoo Finance"
            }
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 font-semibold text-slate-800 transition hover:border-blue-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 sm:px-3 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:border-blue-500/50 dark:hover:bg-slate-800"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
            />
            <span className="hidden sm:inline">
              {refreshing ? "Actualizando..." : "Actualizar"}
            </span>
          </button>

          <button
            id="btn-theme-toggle"
            type="button"
            onClick={toggleTheme}
            aria-label={dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            title={dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 font-semibold text-slate-700 shadow-2xs transition hover:border-blue-300 hover:bg-slate-50 sm:px-3 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-blue-500/50 dark:hover:bg-slate-800"
          >
            {dark ? (
              <>
                <Sun className="h-3.5 w-3.5 text-amber-400" />
                <span className="hidden sm:inline">Modo claro</span>
              </>
            ) : (
              <>
                <Moon className="h-3.5 w-3.5 text-slate-600" />
                <span className="hidden sm:inline">Modo oscuro</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Navegación rápida en una sola línea (deslizable en móvil) */}
      <nav
        aria-label="Navegación entre secciones principales"
        className="border-t border-slate-100 bg-slate-50/80 dark:border-slate-800/80 dark:bg-slate-950/60"
      >
        <div className="no-scrollbar mx-auto flex max-w-[1260px] flex-nowrap items-center gap-1 overflow-x-auto px-3 py-1.5 text-[11.5px] whitespace-nowrap sm:gap-1.5 sm:px-6 lg:px-8">
          <a
            href="#hero-overview"
            className="shrink-0 rounded-lg px-2.5 py-1 font-semibold text-slate-600 transition hover:bg-white hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            <span className="sm:hidden">Resumen</span>
            <span className="hidden sm:inline">Temperatura y Contexto</span>
          </a>
          <a
            href="#backtest-section"
            className="shrink-0 rounded-lg px-2.5 py-1 font-semibold text-slate-600 transition hover:bg-white hover:text-blue-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            Backtest 10A
          </a>
          <span className="shrink-0 text-slate-300 dark:text-slate-700">·</span>
          <a
            href="#section-1-overview"
            className="shrink-0 rounded-lg px-2.5 py-1 font-semibold text-slate-700 transition hover:bg-white hover:text-blue-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            <span className="sm:hidden">1. Táctica</span>
            <span className="hidden sm:inline">1. Táctica y Estrategia</span>
          </a>
          <a
            href="#section-2-indicators"
            className="shrink-0 rounded-lg px-2.5 py-1 font-semibold text-slate-700 transition hover:bg-white hover:text-blue-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            <span className="sm:hidden">2. Indicadores</span>
            <span className="hidden sm:inline">2. Indicadores Macro y Mercado</span>
          </a>
          <a
            href="#section-3-euphoria"
            className="shrink-0 rounded-lg px-2.5 py-1 font-semibold text-slate-700 transition hover:bg-white hover:text-blue-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            <span className="sm:hidden">3. Euforia Tech</span>
            <span className="hidden sm:inline">3. Venta en Euforia · Tech</span>
          </a>
        </div>
      </nav>
    </header>
  );
}
