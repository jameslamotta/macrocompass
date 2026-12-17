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

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/90 bg-white/90 backdrop-blur-md transition-colors dark:border-slate-800 dark:bg-[#0B1120]/90">
      <div className="mx-auto flex max-w-[1260px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-white shadow-xs dark:bg-blue-600">
            <Compass className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-baseline gap-2">
              <h1 className="text-[18px] font-bold tracking-[-0.025em] text-slate-900 dark:text-slate-50">
                MacroCompass
              </h1>
              <span className="hidden text-xs font-medium text-slate-500 sm:inline dark:text-slate-400">
                {macroWeightPct}% Macro · {marketWeightPct}% Mercado · &lt;{capMax} Compra · ≥{euphMin} Euforia
              </span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 font-medium text-slate-700 tabular-nums dark:border-slate-700/80 dark:bg-slate-900 dark:text-slate-300"
            title={
              isApiMode
                ? "Datos sincronizados vía FRED API + Yahoo Finance"
                : "Datos sincronizados vía FRED público + Yahoo Finance"
            }
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isApiMode ? "bg-emerald-500" : "bg-blue-500"
              }`}
            />
            Cierre {formatDateES(asOfDate)}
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
            title={
              IS_STATIC_MODE
                ? "Recargar versión más reciente evitando la caché del navegador"
                : "Actualizar datos desde FRED y Yahoo Finance"
            }
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 font-semibold text-slate-800 transition hover:border-blue-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:border-blue-500/50 dark:hover:bg-slate-800"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
            />
            {refreshing ? "Actualizando..." : "Actualizar"}
          </button>

          <button
            id="btn-theme-toggle"
            type="button"
            onClick={toggleTheme}
            aria-label={dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            title={dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 font-semibold text-slate-700 shadow-2xs transition hover:border-blue-300 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:border-blue-500/50 dark:hover:bg-slate-800"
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

      {/* Navegación rápida armonizada */}
      <nav
        aria-label="Navegación entre secciones principales"
        className="border-t border-slate-100 bg-slate-50/80 dark:border-slate-800/80 dark:bg-slate-950/60"
      >
        <div className="mx-auto flex max-w-[1260px] flex-wrap items-center gap-1.5 px-4 py-1.5 text-[11.5px] sm:px-6 lg:px-8">
          <a
            href="#hero-overview"
            className="rounded-lg px-2.5 py-1 font-semibold text-slate-600 transition hover:bg-white hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            Temperatura y Contexto
          </a>
          <a
            href="#backtest-section"
            className="rounded-lg px-2.5 py-1 font-semibold text-slate-600 transition hover:bg-white hover:text-blue-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            Backtest 10A
          </a>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <a
            href="#section-1-overview"
            className="rounded-lg px-2.5 py-1 font-semibold text-slate-700 transition hover:bg-white hover:text-blue-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            1. Táctica y Estrategia
          </a>
          <a
            href="#section-2-indicators"
            className="rounded-lg px-2.5 py-1 font-semibold text-slate-700 transition hover:bg-white hover:text-blue-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            2. Indicadores Macro y Mercado
          </a>
          <a
            href="#section-3-euphoria"
            className="rounded-lg px-2.5 py-1 font-semibold text-slate-700 transition hover:bg-white hover:text-blue-700 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-blue-400"
          >
            3. Venta en Euforia · Tech
          </a>
        </div>
      </nav>
    </header>
  );
}
