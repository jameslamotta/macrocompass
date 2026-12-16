"use client";

import { useCallback, useEffect, useState } from "react";
import { Landmark, Layers, Minus, Plus, TrendingUp } from "lucide-react";
import { BacktestPanel } from "@/components/BacktestPanel";
import { EuphoriaSellPanel } from "@/components/EuphoriaSellPanel";
import { GlobalContextPanel } from "@/components/GlobalContextPanel";
import { HeaderBar } from "@/components/HeaderBar";
import { MacroBriefingCard } from "@/components/MacroBriefingCard";
import { ModuleScoreStrip } from "@/components/ModuleScoreStrip";
import { PlaybookBanner } from "@/components/PlaybookBanner";
import { StrategyMatrixPanel } from "@/components/StrategyMatrixPanel";
import { TacticalRadarPanel } from "@/components/TacticalRadarPanel";
import { CyclicalsDefensivesModule } from "@/components/modules/CyclicalsDefensivesModule";
import { EconomicGrowthModule } from "@/components/modules/EconomicGrowthModule";
import { InflationModule } from "@/components/modules/InflationModule";
import { LiquidityModule } from "@/components/modules/LiquidityModule";
import { MarketBreadthModule } from "@/components/modules/MarketBreadthModule";
import { PriceOfRiskModule } from "@/components/modules/PriceOfRiskModule";
import { RealRatesModule } from "@/components/modules/RealRatesModule";
import { TechExtensionModule } from "@/components/modules/TechExtensionModule";
import { VolatilityModule } from "@/components/modules/VolatilityModule";
import { fetchBacktest, fetchDashboard, fetchEuphoria, triggerRefresh } from "@/lib/api";
import type {
  AnyModuleData,
  BacktestPayload,
  DashboardPayload,
  EuphoriaPayload,
} from "@/lib/types";

type ModuleFilter = "all" | "macro" | "market";

function renderModule(mod: AnyModuleData) {
  switch (mod.id) {
    case "liquidity":
      return <LiquidityModule key={mod.id} data={mod} />;
    case "real_rates":
      return <RealRatesModule key={mod.id} data={mod} />;
    case "economic_growth":
      return <EconomicGrowthModule key={mod.id} data={mod} />;
    case "inflation":
      return <InflationModule key={mod.id} data={mod} />;
    case "price_of_risk":
      return <PriceOfRiskModule key={mod.id} data={mod} />;
    case "tech_extension":
      return <TechExtensionModule key={mod.id} data={mod} />;
    case "market_breadth":
      return <MarketBreadthModule key={mod.id} data={mod} />;
    case "volatility":
      return <VolatilityModule key={mod.id} data={mod} />;
    case "cyclicals_defensives":
      return <CyclicalsDefensivesModule key={mod.id} data={mod} />;
  }
}

export default function MacroCompassPage() {
  const [dashboard, setDashboard] = useState<DashboardPayload | null>(null);
  const [backtest, setBacktest] = useState<BacktestPayload | null>(null);
  const [euphoria, setEuphoria] = useState<EuphoriaPayload | null>(null);
  const [ticker, setTicker] = useState<"QQQ" | "SMH" | "SPY">("QQQ");
  const [filter, setFilter] = useState<ModuleFilter>("all");
  const [section2Open, setSection2Open] = useState(false);
  const [section3Open, setSection3Open] = useState(false);
  const [loading, setLoading] = useState(true);
  const [btLoading, setBtLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const expandForHash = useCallback((rawHash: string) => {
    const id = rawHash.replace(/^#/, "");
    if (!id) return false;
    const isSec2 =
      id === "section-2-indicators" ||
      id === "section-macro" ||
      id === "section-mercado" ||
      id === "global-context-panel" ||
      id === "backtest-section" ||
      id.startsWith("module-");
    const isSec3 = id === "section-3-euphoria" || id === "top-risk-panel";
    if (!isSec2 && !isSec3) return false;
    if (isSec2) {
      setSection2Open(true);
      if (id.startsWith("module-")) setFilter("all");
    }
    if (isSec3) {
      setSection3Open(true);
    }
    window.setTimeout(() => {
      document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 80);
    return true;
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    let rafId: number | null = null;
    if (window.location.hash) {
      rafId = window.requestAnimationFrame(() => {
        expandForHash(window.location.hash);
      });
    }
    const onDocClick = (ev: MouseEvent) => {
      const target = ev.target as HTMLElement | null;
      const anchor = target?.closest("a[href^='#']") as HTMLAnchorElement | null;
      if (!anchor) return;
      const href = anchor.getAttribute("href");
      if (href && expandForHash(href)) {
        ev.preventDefault();
        window.history.replaceState(null, "", href);
      }
    };
    const onHashChange = () => expandForHash(window.location.hash);
    document.addEventListener("click", onDocClick);
    window.addEventListener("hashchange", onHashChange);
    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      document.removeEventListener("click", onDocClick);
      window.removeEventListener("hashchange", onHashChange);
    };
  }, [expandForHash]);

  const loadAll = useCallback(async (selectedTicker: "QQQ" | "SMH" | "SPY") => {
    try {
      const [dashData, btData] = await Promise.all([
        fetchDashboard(),
        fetchBacktest(selectedTicker, 10),
      ]);
      setError(null);
      setDashboard(dashData);
      setBacktest(btData);
      fetchEuphoria().then(setEuphoria).catch(() => setEuphoria(null));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error cargando datos macro.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [dashData, btData] = await Promise.all([
          fetchDashboard(),
          fetchBacktest("QQQ", 10),
        ]);
        if (!active) return;
        setError(null);
        setDashboard(dashData);
        setBacktest(btData);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Error cargando datos macro.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    fetchEuphoria()
      .then((eu) => {
        if (active) setEuphoria(eu);
      })
      .catch(() => {
        if (active) setEuphoria(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSelectTicker = async (nextTicker: "QQQ" | "SMH" | "SPY") => {
    setTicker(nextTicker);
    setBtLoading(true);
    try {
      const btData = await fetchBacktest(nextTicker, 10);
      setBacktest(btData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error cargando backtest.");
    } finally {
      setBtLoading(false);
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      await triggerRefresh();
      await loadAll(ticker);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error actualizando datos.");
    } finally {
      setRefreshing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-white px-6 text-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-[#E5E7EB] border-t-[#2573C2]" />
        <p className="mt-4 text-sm font-medium text-[#111827]">
          Cargando MacroCompass...
        </p>
        <p className="mt-1 text-xs text-[#6B7280]">
          Sincronizando indicadores macroeconómicos, activos de mercado y análisis histórico
        </p>
      </div>
    );
  }

  if (error && !dashboard) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-white px-6 text-center">
        <div className="max-w-md rounded-2xl border border-[#FECACA] bg-[#FEF2F2] p-6">
          <h2 className="text-base font-bold text-[#991B1B]">
            No se pudo conectar con el motor de datos
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#7F1D1D]">{error}</p>
          <button
            type="button"
            onClick={() => {
              setLoading(true);
              loadAll(ticker);
            }}
            className="mt-4 cursor-pointer rounded-lg bg-[#111827] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F2937]"
          >
            Reintentar conexión
          </button>
        </div>
      </div>
    );
  }

  if (!dashboard) return null;

  const macroModules = dashboard.modules.filter((m) => m.category !== "market");
  const marketModules = dashboard.modules.filter((m) => m.category === "market");
  const macroWeightPct = dashboard.summary.macro_weight_pct ?? 70;
  const marketWeightPct = dashboard.summary.market_weight_pct ?? 30;
  const capMax = dashboard.summary.zone_thresholds?.capitulation_max ?? 25;
  const euphMin = dashboard.summary.zone_thresholds?.euphoria_min ?? 76;

  return (
    <div className="min-h-screen bg-white text-[#111827]">
      <HeaderBar
        asOfDate={dashboard.as_of_date}
        metadata={dashboard.metadata}
        refreshing={refreshing}
        onRefresh={handleRefresh}
        macroWeightPct={macroWeightPct}
        marketWeightPct={marketWeightPct}
        capMax={capMax}
        euphMin={euphMin}
      />

      <main className="mx-auto max-w-[1260px] space-y-8 px-4 py-6 sm:px-6 lg:px-8">
        {error && (
          <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-2.5 text-xs font-medium text-[#92400E]">
            Aviso: {error}
          </div>
        )}

        {/* ================================================================
            SECCIÓN 1 · VISIÓN GENERAL, ESTRATEGIA, TÁCTICA Y RESUMEN
           ================================================================ */}
        <section
          id="section-1-overview"
          aria-label="Sección 1 · Visión General, Estrategia y Táctica"
          className="scroll-mt-24 space-y-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#BFDBFE] bg-gradient-to-r from-[#EFF6FF] to-[#F8FAFC] px-4 py-3.5">
            <div className="flex items-center gap-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#162C4E] text-xs font-extrabold text-white shadow-2xs">
                1
              </span>
              <div>
                <div className="text-[10.5px] font-bold tracking-[0.08em] text-[#1D4ED8] uppercase">
                  Sección 1 · Lectura Ejecutiva
                </div>
                <h2 className="text-[16px] font-bold tracking-tight text-[#162C4E]">
                  Visión General, Táctica, Estrategia, Mapa de Posicionamiento y Resumen
                </h2>
                <p className="text-[12px] text-[#3B5984]">
                  Diagnóstico del ciclo, confirmación de suelos/techos, sesgos por clase de activo, pulso industrial Cobre/Oro y tablero por módulo
                </p>
              </div>
            </div>
            <span className="rounded-lg bg-white px-3 py-1 text-xs font-extrabold text-[#162C4E] ring-1 ring-[#BFDBFE] tabular-nums">
              Score {dashboard.summary.growth_macro_score?.toFixed(1) ?? "N/D"} / 100 · {dashboard.summary.regime.label}
            </span>
          </div>

          {dashboard.summary.daily_briefing && (
            <MacroBriefingCard
              asOfDate={dashboard.as_of_date}
              briefing={dashboard.summary.daily_briefing}
            />
          )}

          <PlaybookBanner summary={dashboard.summary} euphoria={euphoria} />

          {dashboard.summary.tactical_radar && (
            <TacticalRadarPanel
              score={dashboard.summary.growth_macro_score}
              capMax={capMax}
              euphMin={euphMin}
              radar={dashboard.summary.tactical_radar}
            />
          )}

          {(dashboard.summary.macro_quadrant ||
            (dashboard.summary.asset_allocation_biases &&
              dashboard.summary.asset_allocation_biases.length > 0)) && (
            <StrategyMatrixPanel
              quadrant={dashboard.summary.macro_quadrant}
              biases={dashboard.summary.asset_allocation_biases}
              globalContext={dashboard.summary.global_context}
            />
          )}

          <ModuleScoreStrip
            modules={dashboard.modules}
            macroSubscore={dashboard.summary.macro_subscore}
            marketSubscore={dashboard.summary.market_subscore}
            macroWeightPct={macroWeightPct}
            marketWeightPct={marketWeightPct}
            topMovers1m={dashboard.summary.top_movers_1m}
          />
        </section>

        {/* ================================================================
            SECCIÓN 2 · INDICADORES MACRO, MERCADO Y BACKTEST HISTÓRICO
           ================================================================ */}
        <section
          id="section-2-indicators"
          aria-label="Sección 2 · Indicadores Macro, Mercado & Posicionamiento y Backtest Histórico"
          className="scroll-mt-24 space-y-5 border-t-2 border-[#E2E8F0] pt-6"
        >
          <button
            id="toggle-section-2"
            type="button"
            onClick={() => setSection2Open((prev) => !prev)}
            aria-expanded={section2Open}
            aria-controls="section-2-content"
            className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-3 rounded-xl border border-[#CBD5E1] bg-gradient-to-r from-[#F8FAFC] to-[#F1F5F9] px-4 py-3.5 text-left transition hover:border-[#94A3B8] hover:from-[#F1F5F9] hover:to-[#E2E8F0]"
          >
            <div className="flex items-center gap-3">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#1E293B] text-xs font-extrabold text-white shadow-2xs">
                2
              </span>
              <div>
                <div className="text-[10.5px] font-bold tracking-[0.08em] text-[#475569] uppercase">
                  Sección 2 · Motor de Señales y Evidencia Histórica
                </div>
                <h2 className="text-[16px] font-bold tracking-tight text-[#0F172A]">
                  Indicadores Macro ({macroWeightPct}%), Mercado &amp; Posicionamiento ({marketWeightPct}%), Contexto Global y Backtest 10A
                </h2>
                <p className="text-[12px] text-[#475569]">
                  Desglose de los 9 módulos puntuados (M1–M9), Cobre/Oro, Dólar (UUP), referencia EUR/USD y validación histórica sobre QQQ, SMH y SPY
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs font-bold tabular-nums">
              {dashboard.summary.macro_subscore !== null && dashboard.summary.macro_subscore !== undefined && (
                <span className="rounded-lg bg-white px-2.5 py-1 text-[#162C4E] ring-1 ring-[#BFDBFE]">
                  Macro: {dashboard.summary.macro_subscore.toFixed(1)}
                </span>
              )}
              {dashboard.summary.market_subscore !== null && dashboard.summary.market_subscore !== undefined && (
                <span className="rounded-lg bg-white px-2.5 py-1 text-[#334155] ring-1 ring-[#CBD5E1]">
                  Mercado: {dashboard.summary.market_subscore.toFixed(1)}
                </span>
              )}
              <span
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold shadow-2xs transition ${
                  section2Open
                    ? "bg-white text-[#1E293B] ring-1 ring-[#94A3B8]"
                    : "bg-[#1E293B] text-white"
                }`}
              >
                {section2Open ? <Minus className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
                {section2Open ? "Minimizar" : "Desplegar"}
              </span>
            </div>
          </button>

          {section2Open && (
            <div id="section-2-content" className="space-y-5">
              {/* Barra de filtro interactivo por bloque (Macro vs Mercado) */}
              <div
                id="module-filter-bar"
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EAECF0] bg-[#FAFBFD] px-4 py-2.5"
              >
                <span className="text-xs font-semibold text-[#4B5563]">
                  Filtrar módulos de la Sección 2:
                </span>
                <div
                  className="inline-flex flex-wrap items-center gap-1.5"
                  role="group"
                  aria-label="Filtro de bloques de indicadores"
                >
                  <button
                    id="filter-all"
                    type="button"
                    onClick={() => setFilter("all")}
                    className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      filter === "all"
                        ? "bg-[#111827] text-white shadow-xs"
                        : "bg-white text-[#4B5563] ring-1 ring-[#E5E7EB] hover:bg-[#F3F4F6]"
                    }`}
                  >
                    <Layers className="h-3.5 w-3.5" />
                    Todos ({dashboard.modules.length})
                  </button>
                  <button
                    id="filter-macro"
                    type="button"
                    onClick={() => setFilter("macro")}
                    className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      filter === "macro"
                        ? "bg-[#162C4E] text-white shadow-xs"
                        : "bg-white text-[#1E40AF] ring-1 ring-[#BFDBFE] hover:bg-[#EFF6FF]"
                    }`}
                  >
                    <Landmark className="h-3.5 w-3.5" />
                    Solo Macro ({macroModules.length} · {macroWeightPct}%)
                  </button>
                  <button
                    id="filter-market"
                    type="button"
                    onClick={() => setFilter("market")}
                    className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      filter === "market"
                        ? "bg-[#334155] text-white shadow-xs"
                        : "bg-white text-[#374151] ring-1 ring-[#D1D5DB] hover:bg-[#F3F4F6]"
                    }`}
                  >
                    <TrendingUp className="h-3.5 w-3.5" />
                    Solo Mercado &amp; Posicionamiento ({marketModules.length} · {marketWeightPct}%)
                  </button>
                </div>
              </div>

              {/* Bloque 2A: Indicadores Macroeconómicos (70%) */}
              {(filter === "all" || filter === "macro") && (
                <div id="section-macro" className="scroll-mt-24 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#BFDBFE] bg-[#EFF6FF]/65 px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#162C4E] text-white">
                        <Landmark className="h-4 w-4" />
                      </span>
                      <div>
                        <h3 className="text-[14px] font-bold tracking-tight text-[#162C4E]">
                          2A · Indicadores Macroeconómicos ({macroWeightPct}%)
                        </h3>
                        <p className="text-[12px] text-[#3B5984]">
                          Política monetaria, liquidez de la Fed, crecimiento real, empleo, inflación y salud del crédito corporativo
                        </p>
                      </div>
                    </div>
                    {dashboard.summary.macro_subscore !== null && dashboard.summary.macro_subscore !== undefined && (
                      <span className="rounded-lg bg-white px-3 py-1 text-xs font-extrabold text-[#162C4E] ring-1 ring-[#BFDBFE] tabular-nums">
                        Score Macro: {dashboard.summary.macro_subscore.toFixed(1)} / 100
                      </span>
                    )}
                  </div>

                  <div className="space-y-4">
                    {macroModules.map((mod) => renderModule(mod))}
                  </div>
                </div>
              )}

              {/* Bloque 2B: Mercado & Posicionamiento (30%) */}
              {(filter === "all" || filter === "market") && (
                <div id="section-mercado" className="scroll-mt-24 space-y-4 pt-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#D1D5DB] bg-[#F3F4F6]/80 px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#334155] text-white">
                        <TrendingUp className="h-4 w-4" />
                      </span>
                      <div>
                        <h3 className="text-[14px] font-bold tracking-tight text-[#1E293B]">
                          2B · Mercado &amp; Posicionamiento ({marketWeightPct}%)
                        </h3>
                        <p className="text-[12px] text-[#475569]">
                          Sobreextensión en tecnología y semiconductores, amplitud bursátil, volatilidad y rotación entre activos
                        </p>
                      </div>
                    </div>
                    {dashboard.summary.market_subscore !== null && dashboard.summary.market_subscore !== undefined && (
                      <span className="rounded-lg bg-white px-3 py-1 text-xs font-extrabold text-[#1E293B] ring-1 ring-[#CBD5E1] tabular-nums">
                        Score Mercado &amp; Posicionamiento: {dashboard.summary.market_subscore.toFixed(1)} / 100
                      </span>
                    )}
                  </div>

                  <div className="space-y-4">
                    {marketModules.map((mod) => renderModule(mod))}
                  </div>
                </div>
              )}

              {/* Contexto Global Diario: Cobre/Oro, Dólar UUP y ref. EUR/USD (informativo · peso 0% en el Score) */}
              {dashboard.summary.global_context && (
                <GlobalContextPanel data={dashboard.summary.global_context} />
              )}

              {/* Backtest Histórico de Alertas (10 años) */}
              <BacktestPanel
                data={backtest}
                ticker={ticker}
                loading={btLoading}
                onSelectTicker={handleSelectTicker}
              />
            </div>
          )}
        </section>

        {/* ================================================================
            SECCIÓN 3 · VENTA EN EUFORIA Y RECOMPRA · BIG TECH Y SEMICONDUCTORES
           ================================================================ */}
        <EuphoriaSellPanel
          data={euphoria}
          isOpen={section3Open}
          onToggle={() => setSection3Open((prev) => !prev)}
        />

        <footer className="border-t border-[#E6E8EC] pt-5 pb-8 text-[11.5px] text-[#7B8494]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>
              MacroCompass · {macroWeightPct}% Macro / {marketWeightPct}% Mercado &amp; Posicionamiento · Escala 0–100 · Pesos en{" "}
              <code className="rounded bg-[#F3F4F6] px-1 py-0.5 font-mono text-[11px] text-[#374151]">
                config/weights.yaml
              </code>
            </span>
            <span>
              Datos: FRED (St. Louis Fed) y Yahoo Finance · Herramienta analítica, no constituye asesoramiento financiero.
            </span>
          </div>
        </footer>
      </main>
    </div>
  );
}
