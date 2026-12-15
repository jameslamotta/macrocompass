"use client";

import { useCallback, useEffect, useState } from "react";
import { Landmark, Layers, TrendingUp } from "lucide-react";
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
  const [loading, setLoading] = useState(true);
  const [btLoading, setBtLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

      <main className="mx-auto max-w-[1260px] space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        {error && (
          <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-2.5 text-xs font-medium text-[#92400E]">
            Aviso: {error}
          </div>
        )}

        {dashboard.summary.daily_briefing && (
          <MacroBriefingCard
            asOfDate={dashboard.as_of_date}
            briefing={dashboard.summary.daily_briefing}
          />
        )}

        <PlaybookBanner summary={dashboard.summary} />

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

        {/* Barra de filtro interactivo por categoría (Macro vs Mercado) */}
        <div
          id="module-filter-bar"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EAECF0] bg-[#FAFBFD] px-4 py-2.5"
        >
          <span className="text-xs font-semibold text-[#4B5563]">
            Filtrar secciones por bloque:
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

        {/* Sección I: Bloque Macro (70%) */}
        {(filter === "all" || filter === "macro") && (
          <div id="section-macro" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#BFDBFE] bg-[#EFF6FF]/65 px-4 py-3">
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#162C4E] text-white">
                  <Landmark className="h-4 w-4" />
                </span>
                <div>
                  <h2 className="text-[14px] font-bold tracking-tight text-[#162C4E]">
                    Sección I · Indicadores Macroeconómicos ({macroWeightPct}%)
                  </h2>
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

        {/* Sección II: Bloque Mercado & Posicionamiento (30%) */}
        {(filter === "all" || filter === "market") && (
          <div id="section-mercado" className="space-y-4 pt-2">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#D1D5DB] bg-[#F3F4F6]/80 px-4 py-3">
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#334155] text-white">
                  <TrendingUp className="h-4 w-4" />
                </span>
                <div>
                  <h2 className="text-[14px] font-bold tracking-tight text-[#1E293B]">
                    Sección II · Mercado &amp; Posicionamiento ({marketWeightPct}%)
                  </h2>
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

        {/* Sección III: Venta en Euforia · Mag7 y Semiconductores */}
        {filter === "all" && <EuphoriaSellPanel data={euphoria} />}

        {/* Contexto Global Diario (informativo · peso 0% en el Score) */}
        {dashboard.summary.global_context && (
          <GlobalContextPanel data={dashboard.summary.global_context} />
        )}

        {/* Backtest Histórico 10 años */}
        <BacktestPanel
          data={backtest}
          ticker={ticker}
          loading={btLoading}
          onSelectTicker={handleSelectTicker}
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
