"use client";

import { useCallback, useEffect, useState } from "react";
import { Info, Landmark, Layers, TrendingUp } from "lucide-react";
import { BacktestPanel } from "@/components/BacktestPanel";
import { CollapsibleSection } from "@/components/CollapsibleSection";
import { EuphoriaSellPanel } from "@/components/EuphoriaSellPanel";
import { GlobalContextPanel } from "@/components/GlobalContextPanel";
import { HeaderBar } from "@/components/HeaderBar";
import { InfoTooltip } from "@/components/InfoTooltip";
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
import { CONCEPTS, getConceptFromText } from "@/lib/concepts";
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
  const [section1Open, setSection1Open] = useState(false);
  const [section2Open, setSection2Open] = useState(false);
  const [section3Open, setSection3Open] = useState(false);
  const [loading, setLoading] = useState(true);
  const [btLoading, setBtLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const expandForHash = useCallback((rawHash: string) => {
    const id = rawHash.replace(/^#/, "");
    if (!id) return false;
    const isHero =
      id === "hero-overview" ||
      id === "macro-briefing-card" ||
      id === "playbook-banner" ||
      id === "backtest-section";
    const isSec1 =
      id === "section-1-overview" ||
      id === "tactical-radar-panel" ||
      id === "strategy-matrix-panel" ||
      id === "components-summary-table";
    const isSec2 =
      id === "section-2-indicators" ||
      id === "section-macro" ||
      id === "section-mercado" ||
      id === "global-context-panel" ||
      id.startsWith("module-");
    const isSec3 = id === "section-3-euphoria" || id === "top-risk-panel";

    if (!isHero && !isSec1 && !isSec2 && !isSec3) return false;
    if (isSec1) {
      setSection1Open(true);
    }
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
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-6 text-center dark:bg-slate-950">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-200 border-t-blue-600 dark:border-slate-800 dark:border-t-blue-400" />
        <p className="mt-4 text-sm font-semibold text-slate-900 dark:text-slate-100">
          Cargando MacroCompass...
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Sincronizando indicadores macroeconómicos, activos de mercado y análisis histórico
        </p>
      </div>
    );
  }

  if (error && !dashboard) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-6 text-center dark:bg-slate-950">
        <div className="max-w-md rounded-2xl border border-red-200 bg-red-50 p-6 dark:border-red-900/70 dark:bg-red-950/40">
          <h2 className="text-base font-bold text-red-900 dark:text-red-200">
            No se pudo conectar con el motor de datos
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-red-700 dark:text-red-300">
            {error}
          </p>
          <button
            type="button"
            onClick={() => {
              setLoading(true);
              loadAll(ticker);
            }}
            className="mt-4 cursor-pointer rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-600 dark:bg-blue-600 dark:hover:bg-blue-500"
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
  const macroWeightPct = dashboard.summary.macro_weight_pct ?? 65;
  const marketWeightPct = dashboard.summary.market_weight_pct ?? 35;
  const capMax = dashboard.summary.zone_thresholds?.capitulation_max ?? 25;
  const euphMin = dashboard.summary.zone_thresholds?.euphoria_min ?? 76;
  const activeCanaries = dashboard.summary.tactical_radar?.top_canaries?.relevant
    ? (dashboard.summary.tactical_radar.top_canaries.active_count ?? 0)
    : 0;
  const sec1Verdict = dashboard.summary.tactical_radar?.decision_verdict;
  const sec1VerdictConcept = getConceptFromText(sec1Verdict?.action_label);
  const sec1QuadrantConcept = getConceptFromText(dashboard.summary.macro_quadrant?.label);
  const sec1Description = sec1VerdictConcept
    ? `Veredicto del día, plan por tramos y estrategia. ${sec1VerdictConcept.label}: ${sec1VerdictConcept.oneLiner}`
    : "Veredicto del día, condiciones de giro, plan por tramos, cuadrante macro y pesos de cartera.";
  const sec1VerdictToneClass =
    sec1Verdict?.tone === "green"
      ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
      : sec1Verdict?.tone === "red"
      ? "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
      : sec1Verdict?.tone === "amber"
      ? "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
      : sec1Verdict?.tone === "teal"
      ? "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300"
      : "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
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

      <main className="mx-auto max-w-[1260px] space-y-5 px-3 py-4 sm:space-y-6 sm:px-6 sm:py-6 lg:px-8">
        {error && (
          <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/50 dark:text-amber-200">
            Aviso: {error}
          </div>
        )}

        {/* ================================================================
            BLOQUE SUPERIOR SIEMPRE VISIBLE · TEMPERATURA, CONTEXTO Y BACKTEST 10A
           ================================================================ */}
        <section
          id="hero-overview"
          aria-label="Temperatura del mercado, contexto diario y backtest histórico 10A"
          className="scroll-mt-24 sm:scroll-mt-28 space-y-4"
        >
          <PlaybookBanner summary={dashboard.summary} euphoria={euphoria} />

          {dashboard.summary.daily_briefing && (
            <MacroBriefingCard
              asOfDate={dashboard.as_of_date}
              briefing={dashboard.summary.daily_briefing}
            />
          )}

          {/* Backtest Histórico de Alertas (10 años) */}
          <BacktestPanel
            data={backtest}
            ticker={ticker}
            loading={btLoading}
            onSelectTicker={handleSelectTicker}
          />
        </section>

        {/* ================================================================
            SECCIÓN 1 · TÁCTICA, ESTRATEGIA Y RESUMEN (DESPLEGABLE · MINIMIZADA POR DEFECTO)
           ================================================================ */}
        <CollapsibleSection
          id="section-1-overview"
          toggleId="toggle-section-1"
          contentId="section-1-content"
          sectionNumber={1}
          eyebrow="Sección 1 · Ejecución y Posicionamiento"
          title="Táctica, Estrategia y Resumen de Módulos"
          description={sec1Description}
          isOpen={section1Open}
          onToggle={() => setSection1Open((prev) => !prev)}
          badges={
            <>
              {sec1Verdict &&
                (sec1VerdictConcept &&
                !(section1Open && sec1VerdictConcept.id === "hike_wall") ? (
                  <InfoTooltip
                    as="span"
                    title={sec1VerdictConcept.title}
                    content={sec1VerdictConcept.short}
                    ariaLabel={`${sec1VerdictConcept.title} ${sec1VerdictConcept.oneLiner}`}
                    className={`inline-flex cursor-help items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-bold ${sec1VerdictToneClass}`}
                  >
                    <span>{sec1Verdict.action_label}</span>
                    <Info className="h-3 w-3 shrink-0 opacity-75" />
                  </InfoTooltip>
                ) : (
                  <span
                    className={`rounded-lg border px-2.5 py-1 text-xs font-bold ${sec1VerdictToneClass}`}
                  >
                    {sec1Verdict.action_label}
                  </span>
                ))}
              {dashboard.summary.macro_quadrant &&
                (sec1QuadrantConcept ? (
                  <InfoTooltip
                    as="span"
                    title={sec1QuadrantConcept.title}
                    content={sec1QuadrantConcept.short}
                    ariaLabel={`${sec1QuadrantConcept.title} ${sec1QuadrantConcept.oneLiner}`}
                    className="inline-flex cursor-help items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <span>{dashboard.summary.macro_quadrant.label}</span>
                    <Info className="h-3 w-3 shrink-0 opacity-75" />
                  </InfoTooltip>
                ) : (
                  <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                    {dashboard.summary.macro_quadrant.label}
                  </span>
                ))}
              {activeCanaries > 0 && (
                <InfoTooltip
                  as="span"
                  title={CONCEPTS.top_canaries.title}
                  content={CONCEPTS.top_canaries.short}
                  ariaLabel={`${CONCEPTS.top_canaries.title} ${CONCEPTS.top_canaries.oneLiner}`}
                  className="inline-flex cursor-help items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800 tabular-nums dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
                >
                  <span>
                    {activeCanaries} canario{activeCanaries === 1 ? "" : "s"}
                  </span>
                  <Info className="h-3 w-3 shrink-0 opacity-75" />
                </InfoTooltip>
              )}
            </>
          }
        >
          {dashboard.summary.tactical_radar && (
            <TacticalRadarPanel
              score={dashboard.summary.growth_macro_score}
              capMax={capMax}
              euphMin={euphMin}
              radar={dashboard.summary.tactical_radar}
              globalContext={dashboard.summary.global_context}
              euphoria={euphoria}
              historicalAnalog={dashboard.summary.daily_briefing?.historical_analog}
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
        </CollapsibleSection>

        {/* ================================================================
            SECCIÓN 2 · INDICADORES MACRO, MERCADO Y CONTEXTO GLOBAL
           ================================================================ */}
        <CollapsibleSection
          id="section-2-indicators"
          toggleId="toggle-section-2"
          contentId="section-2-content"
          sectionNumber={2}
          eyebrow="Sección 2 · Motor de Señales"
          title={`Indicadores Macro (${macroWeightPct}%) y Mercado (${marketWeightPct}%)`}
          description="Gráficos de los 9 indicadores (M1–M9), por qué influye cada uno en el sentimiento, Cobre/Oro, Dólar (UUP) y EUR/USD."
          isOpen={section2Open}
          onToggle={() => setSection2Open((prev) => !prev)}
          badges={
            <>
              {dashboard.summary.macro_subscore !== null &&
                dashboard.summary.macro_subscore !== undefined && (
                  <span className="rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-bold text-blue-800 tabular-nums dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300">
                    Macro {dashboard.summary.macro_subscore.toFixed(1)}
                  </span>
                )}
              {dashboard.summary.market_subscore !== null &&
                dashboard.summary.market_subscore !== undefined && (
                  <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-bold text-slate-700 tabular-nums dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                    Mercado {dashboard.summary.market_subscore.toFixed(1)}
                  </span>
                )}
            </>
          }
        >
          {/* Barra de filtro interactivo por bloque (Macro vs Mercado) */}
          <div
            id="module-filter-bar"
            className="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 sm:px-4 dark:border-slate-800 dark:bg-slate-900"
          >
            <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
              Filtrar módulos:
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
                    ? "bg-slate-900 text-white shadow-xs dark:bg-blue-600"
                    : "border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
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
                    ? "bg-blue-600 text-white shadow-xs"
                    : "border border-blue-200 bg-blue-50/60 text-blue-700 hover:bg-blue-100/70 dark:border-blue-800/70 dark:bg-blue-950/40 dark:text-blue-300 dark:hover:bg-blue-900/50"
                }`}
              >
                <Landmark className="h-3.5 w-3.5" />
                Macro ({macroModules.length} · {macroWeightPct}%)
              </button>
              <button
                id="filter-market"
                type="button"
                onClick={() => setFilter("market")}
                className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  filter === "market"
                    ? "bg-slate-800 text-white shadow-xs dark:bg-slate-200 dark:text-slate-900"
                    : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                }`}
              >
                <TrendingUp className="h-3.5 w-3.5" />
                Mercado ({marketModules.length} · {marketWeightPct}%)
              </button>
            </div>
          </div>

          <div className="mc-dark-compat space-y-5">
            {/* Bloque 2A: Indicadores Macroeconómicos */}
            {(filter === "all" || filter === "macro") && (
              <div id="section-macro" className="scroll-mt-24 sm:scroll-mt-28 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-200/80 bg-blue-50/50 px-3.5 py-3 sm:px-4 dark:border-blue-900/60 dark:bg-blue-950/30">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue-600 text-white">
                      <Landmark className="h-4 w-4" />
                    </span>
                    <div>
                      <h3 className="text-[14px] font-bold tracking-tight text-slate-900 dark:text-slate-50">
                        2A · Indicadores Macroeconómicos ({macroWeightPct}%)
                      </h3>
                      <p className="text-[12px] text-slate-600 dark:text-slate-400">
                        Política monetaria, liquidez de la Fed, crecimiento real, empleo, inflación y salud del crédito corporativo
                      </p>
                    </div>
                  </div>
                  {dashboard.summary.macro_subscore !== null &&
                    dashboard.summary.macro_subscore !== undefined && (
                      <span className="rounded-lg border border-blue-200 bg-white px-3 py-1 text-xs font-bold text-blue-800 tabular-nums dark:border-blue-800/70 dark:bg-slate-900 dark:text-blue-300">
                        Score Macro: {dashboard.summary.macro_subscore.toFixed(1)} / 100
                      </span>
                    )}
                </div>

                <div className="space-y-4">
                  {macroModules.map((mod) => renderModule(mod))}
                </div>
              </div>
            )}

            {/* Bloque 2B: Mercado & Posicionamiento */}
            {(filter === "all" || filter === "market") && (
              <div id="section-mercado" className="scroll-mt-24 sm:scroll-mt-28 space-y-4 pt-1">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-100/70 px-3.5 py-3 sm:px-4 dark:border-slate-800 dark:bg-slate-900">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-700 text-white dark:bg-slate-700">
                      <TrendingUp className="h-4 w-4" />
                    </span>
                    <div>
                      <h3 className="text-[14px] font-bold tracking-tight text-slate-900 dark:text-slate-50">
                        2B · Mercado &amp; Posicionamiento ({marketWeightPct}%)
                      </h3>
                      <p className="text-[12px] text-slate-600 dark:text-slate-400">
                        Sobreextensión en tecnología y semiconductores, amplitud bursátil, volatilidad y rotación sectorial
                      </p>
                    </div>
                  </div>
                  {dashboard.summary.market_subscore !== null &&
                    dashboard.summary.market_subscore !== undefined && (
                      <span className="rounded-lg border border-slate-200 bg-white px-3 py-1 text-xs font-bold text-slate-800 tabular-nums dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                        Score Mercado: {dashboard.summary.market_subscore.toFixed(1)} / 100
                      </span>
                    )}
                </div>

                <div className="space-y-4">
                  {marketModules.map((mod) => renderModule(mod))}
                </div>
              </div>
            )}

            {/* Contexto Global Diario */}
            {dashboard.summary.global_context && (
              <GlobalContextPanel data={dashboard.summary.global_context} />
            )}
          </div>
        </CollapsibleSection>

        {/* ================================================================
            SECCIÓN 3 · VENTA EN EUFORIA Y RECOMPRA · BIG TECH Y SEMICONDUCTORES
           ================================================================ */}
        <EuphoriaSellPanel
          data={euphoria}
          isOpen={section3Open}
          onToggle={() => setSection3Open((prev) => !prev)}
        />

        <footer className="border-t border-slate-200 pt-5 pb-8 text-[11.5px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>
              MacroCompass · {macroWeightPct}% Macro / {marketWeightPct}% Mercado · Escala 0–100
            </span>
            <span>
              Datos: FRED y Yahoo Finance · Uso informativo, no constituye asesoramiento financiero.
            </span>
          </div>
        </footer>
      </main>
    </div>
  );
}

