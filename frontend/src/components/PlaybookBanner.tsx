"use client";

import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Circle,
  Flame,
  Info,
  Landmark,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { BofAGauge } from "@/components/BofAGauge";
import { ConceptText } from "@/components/ConceptText";
import { InfoTooltip } from "@/components/InfoTooltip";
import { formatSigned } from "@/lib/api";
import { CONCEPTS } from "@/lib/concepts";
import type { DashboardSummary, EuphoriaPayload } from "@/lib/types";

interface PlaybookBannerProps {
  summary: DashboardSummary;
  euphoria?: EuphoriaPayload | null;
}

const REGIME_STYLES: Record<
  string,
  { badge: string; accent: string; scoreColor: string; barBg: string }
> = {
  red: {
    badge:
      "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300",
    accent: "bg-red-600 dark:bg-red-400",
    scoreColor: "text-red-700 dark:text-red-400",
    barBg:
      "border-red-200/80 bg-red-50/50 dark:border-red-900/60 dark:bg-red-950/30",
  },
  amber: {
    badge:
      "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300",
    accent: "bg-amber-600 dark:bg-amber-400",
    scoreColor: "text-amber-700 dark:text-amber-400",
    barBg:
      "border-amber-200/80 bg-amber-50/50 dark:border-amber-900/60 dark:bg-amber-950/30",
  },
  slate: {
    badge:
      "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200",
    accent: "bg-slate-500 dark:bg-slate-400",
    scoreColor: "text-slate-900 dark:text-slate-50",
    barBg:
      "border-slate-200 bg-slate-50/80 dark:border-slate-800 dark:bg-slate-950/50",
  },
  teal: {
    badge:
      "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300",
    accent: "bg-teal-600 dark:bg-teal-400",
    scoreColor: "text-teal-700 dark:text-teal-400",
    barBg:
      "border-teal-200/80 bg-teal-50/50 dark:border-teal-900/60 dark:bg-teal-950/30",
  },
  green: {
    badge:
      "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300",
    accent: "bg-emerald-600 dark:bg-emerald-400",
    scoreColor: "text-emerald-700 dark:text-emerald-400",
    barBg:
      "border-emerald-200/80 bg-emerald-50/60 dark:border-emerald-900/60 dark:bg-emerald-950/30",
  },
};

function sentimentPillClasses(tone?: string): string {
  switch (tone) {
    case "green":
      return "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300";
    case "teal":
      return "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300";
    case "amber":
      return "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300";
    case "red":
      return "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300";
    default:
      return "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300";
  }
}

function topRiskBadgeClasses(score?: number | null): string {
  if (score === null || score === undefined) {
    return "bg-slate-700 text-white dark:bg-slate-700 dark:text-slate-100";
  }
  if (score >= 65) return "bg-red-600 text-white";
  if (score >= 50) return "bg-amber-600 text-white";
  if (score >= 35) return "bg-blue-600 text-white";
  return "bg-emerald-600 text-white";
}

function simpleTacticalGuide(summary: DashboardSummary): {
  phaseLabel: string;
  text: string;
} {
  const score = summary.growth_macro_score;
  const phaseKey = summary.tactical_radar?.signal_phase?.key;
  const trapActive = Boolean(summary.tactical_radar?.goldilocks_trap?.active);
  const ewActive = Boolean(summary.early_warning_tech?.active);
  const hikeWall = Boolean(summary.tactical_radar?.v4_gates?.hike_wall);

  const phaseNames: Record<string, string> = {
    turning_up: "Giro al alza confirmado",
    falling_knife: "Caída aún sin suelo",
    stabilizing: "Frenando la caída",
    v_washout_buy: "Rebote tras corrección rápida",
    post_cap_impulse: "Arranque de nuevo ciclo",
    rolling_over: "Perdiendo fuerza en zona alta",
    accelerating: "Euforia con subida fuerte",
    approaching_euphoria: "Entrando en calentamiento",
    cooling_from_warm: "Tomando respiro en altura",
    approaching_capitulation: "Acercándose a zona de compra",
    recovering_from_fear: "Calmando el nerviosismo",
    goldilocks_trap: "Bolsa caliente con economía normal",
    neutral_drift: "Equilibrio",
  };

  const phaseLabel =
    (phaseKey && phaseNames[phaseKey]) || summary.regime.label || "Equilibrio";

  if (trapActive && score < 65) {
    return {
      phaseLabel: "Bolsa caliente con economía normal",
      text: "Aunque la economía general está tranquila, la bolsa tecnológica está muy recalentada. Mientras sigamos en esta fase, evitar compras por FOMO e ir recogiendo parte de las ganancias en las posiciones más estiradas.",
    };
  }
  if (ewActive && score < 76) {
    return {
      phaseLabel,
      text: "Aviso temprano de exceso en tecnología. Mientras sigamos en esta fase de precios exigentes, evitar compras por FOMO y asegurar beneficios parciales en las posiciones que más han subido.",
    };
  }
  if (hikeWall && score < 76 && !ewActive) {
    return {
      phaseLabel: "Muro de Subidas",
      text: "Pausa táctica en compras agresivas mientras tipos e inflación sigan restrictivos bajo la SMA200. No perseguir rebotes; mantener caja y esperar alivio monetario o nuevo retroceso.",
    };
  }
  if (phaseKey === "falling_knife") {
    return {
      phaseLabel,
      text: "Estamos en zona de buenos precios, pero el mercado sigue cayendo con fuerza. Empezar solo con una primera compra pequeña y espaciar las siguientes hasta que la caída pierda velocidad.",
    };
  }
  if (phaseKey === "post_cap_impulse") {
    return {
      phaseLabel,
      text: "Aunque el termómetro está alto, venimos de un suelo reciente y es normal al arrancar un ciclo alcista. Mantener posiciones protegiendo ganancias sin vender demasiado pronto.",
    };
  }
  if (phaseKey === "rolling_over") {
    return {
      phaseLabel,
      text: "El mercado empieza a perder impulso tras marcar niveles de euforia. Mientras estemos en esta fase de desgaste, prohibido comprar por FOMO y prioridad a recoger beneficios parciales en las posiciones más disparadas.",
    };
  }
  if (phaseKey === "accelerating") {
    return {
      phaseLabel,
      text: "Mercado en fase de euforia pero subiendo aún con mucha fuerza. No comprar por FOMO; mantener lo que sube subiendo el nivel de salida y esperar señales de agotamiento antes de vender.",
    };
  }

  // Fallback limpio por régimen (también libre de jerga técnica incluso con JSON estático previo)
  const cleanByRegime: Record<string, string> = {
    euforia_extrema:
      "Prohibido comprar por FOMO tras subidas verticales. Mientras estemos en fase de euforia, proteger beneficios subiendo el nivel de salida e ir vendiendo entre un 15% y un 30% de las posiciones más disparadas cuando pierdan fuerza.",
    calentamiento:
      "Mercado exigente y con poco margen de subida fácil. Mientras estemos en fase de calentamiento, evitar compras por FOMO, mantener lo que sigue subiendo bien y vigilar las posiciones más estiradas por si toca recoger ganancias.",
    neutral:
      "Mercado en fase de equilibrio. Mantener la cartera principal invertida con normalidad y hacer solo compras puntuales en empresas de convicción sin prisa.",
    miedo_estres:
      "No vender por miedo en las caídas. Mientras estemos en fase de corrección y nerviosismo, ir preparando liquidez para comprar buenos negocios de forma escalonada si el mercado sigue abaratándose.",
    capitulacion:
      "Oportunidad histórica de compra a buenos precios. Invertir la liquidez poco a poco en 3 o 4 compras; mientras estemos en fase de enfriamiento económico o de inflación alta, espaciar las compras varias semanas.",
  };

  return {
    phaseLabel,
    text: cleanByRegime[summary.regime.key] || summary.regime.playbook,
  };
}

export function PlaybookBanner({ summary, euphoria }: PlaybookBannerProps) {
  const {
    growth_macro_score,
    score_1w_delta,
    score_1m_delta,
    macro_subscore,
    macro_weight_pct = 65,
    macro_sentiment,
    market_subscore,
    market_weight_pct = 35,
    market_sentiment,
    macro_market_divergence,
    historical_anchors = [],
    regime,
    early_warning_tech,
    credit_priority_buy,
    zone_thresholds,
  } = summary;

  const [ewExpanded, setEwExpanded] = useState(false);

  const style = REGIME_STYLES[regime.color] || REGIME_STYLES.slate;
  const capMax = zone_thresholds?.capitulation_max ?? 25;
  const euphMin = zone_thresholds?.euphoria_min ?? 76;
  const hasDivergence =
    macro_market_divergence !== null &&
    macro_market_divergence !== undefined &&
    Math.abs(macro_market_divergence) >= 12;

  const guide = simpleTacticalGuide(summary);
  const monetaryHeadwindActive = Boolean(
    summary.tactical_radar?.monetary_headwind?.active
  );
  const hikeWallActive = Boolean(
    summary.tactical_radar?.v4_gates?.hike_wall
  );

  const trimTotal =
    euphoria?.summary.trim_count ??
    ((euphoria?.summary.counts.trim1 ?? 0) +
      (euphoria?.summary.counts.trim2 ?? 0) +
      (euphoria?.summary.counts.sell ?? 0));
  const rebuyTotal =
    euphoria?.summary.rebuy_count ?? euphoria?.summary.counts.rebuy ?? 0;

  return (
    <section
      id="playbook-banner"
      aria-label="Termómetro MacroCompass sobre 100, desglose Macro vs Mercado y guía táctica"
      className="rounded-2xl border border-slate-200 bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)] sm:p-6 dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Fila superior: Velocímetro 0–100 + Score & Sub-Scores + Playbook */}
      <div className="grid grid-cols-1 gap-4 sm:gap-5 lg:grid-cols-12 lg:items-center">
        {/* Columna izquierda: Velocímetro Semicircular 0–100 */}
        <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-3.5 lg:col-span-4 dark:border-slate-800 dark:bg-slate-950/60">
          <div className="mb-1 flex w-full items-center justify-between px-1">
            <span className="text-[10.5px] font-bold tracking-[0.07em] text-slate-500 uppercase dark:text-slate-400">
              Temperatura del Mercado
            </span>
            <span className="text-[10.5px] font-medium text-slate-400 dark:text-slate-500">
              Escala 0–100
            </span>
          </div>
          <BofAGauge
            score={growth_macro_score}
            capMax={capMax}
            euphMin={euphMin}
            anchors={historical_anchors}
          />
        </div>

        {/* Columna central: Score principal + Desglose paralelo Macro vs Mercado */}
        <div className="lg:col-span-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold tracking-[0.08em] text-slate-500 uppercase dark:text-slate-400">
              Puntuación Global
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.badge}`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${style.accent}`} />
              {regime.label}
            </span>
          </div>

          <div className="mt-1.5 flex items-baseline gap-2.5">
            <span
              id="macro-score-value"
              className={`text-[42px] leading-none font-extrabold tracking-[-0.04em] tabular-nums sm:text-[44px] ${style.scoreColor}`}
            >
              {growth_macro_score.toFixed(1)}
            </span>
            <span className="text-base font-medium text-slate-400 tabular-nums dark:text-slate-500">
              / 100
            </span>
            <div className="ml-auto flex items-center gap-2.5 text-xs font-medium text-slate-500 tabular-nums dark:text-slate-400">
              <span title="Cambio frente a hace 1 semana">
                1S: {formatSigned(score_1w_delta, "", 1)}
              </span>
              <span title="Cambio frente a hace 1 mes">
                1M: {formatSigned(score_1m_delta, "", 1)}
              </span>
            </div>
          </div>

          <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            0 capitulación · 50 neutral · 100 euforia
          </p>

          {/* Dos sub-scores independientes: Macro vs Mercado */}
          <div className="mt-3.5 grid grid-cols-2 gap-2.5">
            <div
              id="subscore-macro"
              className="rounded-xl border border-blue-200/80 bg-blue-50/35 p-3 dark:border-blue-900/60 dark:bg-blue-950/25"
            >
              <div className="flex items-center justify-between gap-1 text-[10.5px] font-bold tracking-wide text-blue-700 uppercase dark:text-blue-400">
                <span className="inline-flex items-center gap-1">
                  <Landmark className="h-3 w-3 shrink-0" />
                  <span>Macro</span>
                </span>
                <span className="shrink-0 tabular-nums">{macro_weight_pct}%</span>
              </div>
              <div className="mt-1.5 flex items-baseline justify-between gap-1">
                <span className="text-[22px] leading-none font-extrabold text-slate-900 tabular-nums dark:text-slate-50">
                  {macro_subscore !== null && macro_subscore !== undefined
                    ? macro_subscore.toFixed(1)
                    : "N/D"}
                </span>
                {macro_sentiment && (
                  <span
                    className={`rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${sentimentPillClasses(
                      macro_sentiment.tone
                    )}`}
                  >
                    {macro_sentiment.label}
                  </span>
                )}
              </div>
              <div className="mt-1 text-[10px] leading-snug text-slate-500 dark:text-slate-400">
                Liquidez, tipos, ciclo, inflación y crédito
              </div>
            </div>

            <div
              id="subscore-market"
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/50"
            >
              <div className="flex items-center justify-between gap-1 text-[10.5px] font-bold tracking-wide text-slate-600 uppercase dark:text-slate-300">
                <span className="inline-flex items-center gap-1">
                  <TrendingUp className="h-3 w-3 shrink-0" />
                  <span>Mercado</span>
                </span>
                <span className="shrink-0 tabular-nums">{market_weight_pct}%</span>
              </div>
              <div className="mt-1.5 flex items-baseline justify-between gap-1">
                <span className="text-[22px] leading-none font-extrabold text-slate-900 tabular-nums dark:text-slate-50">
                  {market_subscore !== null && market_subscore !== undefined
                    ? market_subscore.toFixed(1)
                    : "N/D"}
                </span>
                {market_sentiment && (
                  <span
                    className={`rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${sentimentPillClasses(
                      market_sentiment.tone
                    )}`}
                  >
                    {market_sentiment.label}
                  </span>
                )}
              </div>
              <div className="mt-1 text-[10px] leading-snug text-slate-500 dark:text-slate-400">
                Técnicos, amplitud, volatilidad y rotación
              </div>
            </div>
          </div>

          {hasDivergence &&
            macro_market_divergence !== null &&
            macro_market_divergence !== undefined && (
              <div className="mt-2.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-300">
                <strong className="font-semibold text-slate-900 dark:text-slate-100">
                  Divergencia {formatSigned(macro_market_divergence, " pts", 1)}:
                </strong>{" "}
                <ConceptText
                  text={
                    macro_market_divergence < 0
                      ? hikeWallActive || monetaryHeadwindActive
                        ? "la bolsa sufre presión por tipos/inflación restrictivos (Macro alto = freno monetario, no complacencia)."
                        : "el mercado descuenta más miedo que los datos macro."
                      : "el mercado cotiza más optimista que el fondo macro."
                  }
                />
              </div>
            )}
        </div>

        {/* Columna derecha: Guía táctica sencilla basada en la fase actual */}
        <div className="lg:col-span-4">
          <div className={`rounded-xl border p-4 sm:p-5 ${style.barBg}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-bold tracking-[0.08em] text-slate-600 uppercase dark:text-slate-300">
                Guía táctica activa
              </span>
              {!(hikeWallActive && guide.phaseLabel === "Muro de Subidas") && (
                <span className="rounded-full border border-slate-200/90 bg-white/85 px-2.5 py-0.5 text-[10.5px] font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-900/80 dark:text-slate-200">
                  Fase:{" "}
                  <ConceptText
                    text={guide.phaseLabel}
                    showIcon
                    excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
                  />
                </span>
              )}
            </div>
            {summary.active_signal_state &&
              summary.active_signal_state.signal !== "none" && (
                <div className="mt-2 space-y-1.5">
                  <span
                    id="canonical-signal-badge"
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                      (
                        REGIME_STYLES[summary.active_signal_state.tone] ||
                        REGIME_STYLES.slate
                      ).badge
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        (
                          REGIME_STYLES[summary.active_signal_state.tone] ||
                          REGIME_STYLES.slate
                        ).accent
                      }`}
                    />
                    <ConceptText
                      text={summary.active_signal_state.label}
                      showIcon
                      excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
                    />
                  </span>
                  {summary.active_signal_state.off_extreme_zone &&
                    summary.active_signal_state.score_disclaimer && (
                      <div
                        id="signal-off-zone-disclaimer"
                        className="flex items-start gap-1.5 rounded-lg border border-slate-200/90 bg-white/85 px-2.5 py-1.5 text-[11px] leading-snug text-slate-700 dark:border-slate-700/80 dark:bg-slate-900/80 dark:text-slate-200"
                      >
                        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
                        <span>
                          <ConceptText
                            text={summary.active_signal_state.score_disclaimer}
                            excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
                          />
                        </span>
                      </div>
                    )}
                </div>
              )}
            <p
              id="playbook-text"
              className="mt-2.5 text-[13.5px] leading-relaxed font-semibold text-slate-900 sm:text-[14px] dark:text-slate-50"
            >
              <ConceptText
                text={guide.text}
                excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
              />
            </p>
            {(regime.sahm_caution || monetaryHeadwindActive || hikeWallActive || credit_priority_buy) && (
              <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-slate-900/10 pt-2.5 dark:border-white/10">
                {regime.sahm_caution && (
                  <InfoTooltip
                    title={CONCEPTS.sahm_rule.title}
                    content={CONCEPTS.sahm_rule.short}
                    ariaLabel={`${CONCEPTS.sahm_rule.title} ${CONCEPTS.sahm_rule.oneLiner}`}
                    className="inline-flex cursor-help items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-[11px] font-semibold text-red-700 transition hover:border-red-300 dark:border-red-800/70 dark:bg-red-950/70 dark:text-red-300"
                  >
                    <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
                    <span>Enfriamiento económico (Sahm): espaciar compras</span>
                    <Info className="h-3 w-3 shrink-0 opacity-75" />
                  </InfoTooltip>
                )}
                {hikeWallActive && (
                  <InfoTooltip
                    title={CONCEPTS.hike_wall.title}
                    content={CONCEPTS.hike_wall.short}
                    ariaLabel={`${CONCEPTS.hike_wall.title} ${CONCEPTS.hike_wall.oneLiner}`}
                    className="inline-flex cursor-help items-center gap-1 rounded-full border border-amber-300 bg-amber-100/90 px-2.5 py-0.5 text-[11px] font-bold text-amber-900 transition hover:border-amber-400 dark:border-amber-700 dark:bg-amber-950/80 dark:text-amber-200"
                  >
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                    <span id="hike-wall-banner-badge">Muro de Subidas activo · pausa táctica</span>
                    <Info className="h-3 w-3 shrink-0 opacity-75" />
                  </InfoTooltip>
                )}
                {monetaryHeadwindActive && !hikeWallActive && (
                  <InfoTooltip
                    title={CONCEPTS.monetary_headwind.title}
                    content={CONCEPTS.monetary_headwind.short}
                    ariaLabel={`${CONCEPTS.monetary_headwind.title} ${CONCEPTS.monetary_headwind.oneLiner}`}
                    className="inline-flex cursor-help items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 transition hover:border-amber-300 dark:border-amber-800/70 dark:bg-amber-950/70 dark:text-amber-300"
                  >
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                    <span>Freno monetario: espaciar compras</span>
                    <Info className="h-3 w-3 shrink-0 opacity-75" />
                  </InfoTooltip>
                )}
                {credit_priority_buy && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/70 dark:text-emerald-300">
                    Tensión financiera alta: compra gradual
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Aviso de Trampa Goldilocks (solo visible cuando está activo) */}
      {summary.tactical_radar?.goldilocks_trap?.active && (
        <div
          id="goldilocks-trap-banner"
          className={`mt-4 rounded-xl border px-4 py-3 text-xs ${
            summary.tactical_radar.goldilocks_trap.severity === "high"
              ? "border-red-300 bg-red-50/80 dark:border-red-800/70 dark:bg-red-950/40"
              : "border-amber-300 bg-amber-50/80 dark:border-amber-800/70 dark:bg-amber-950/40"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <InfoTooltip
                title={CONCEPTS.goldilocks_trap.title}
                content={CONCEPTS.goldilocks_trap.short}
                ariaLabel={`${CONCEPTS.goldilocks_trap.title} ${CONCEPTS.goldilocks_trap.oneLiner}`}
                className={`inline-flex cursor-help items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold text-white ${
                  summary.tactical_radar.goldilocks_trap.severity === "high"
                    ? "bg-red-600"
                    : "bg-amber-600"
                }`}
              >
                <AlertTriangle className="h-3 w-3 shrink-0" />
                <span>{summary.tactical_radar.goldilocks_trap.label}</span>
                <Info className="h-3 w-3 shrink-0 opacity-85" />
              </InfoTooltip>
              {summary.tactical_radar.goldilocks_trap.market_subscore !== null &&
                summary.tactical_radar.goldilocks_trap.macro_subscore !== null && (
                  <span className="font-semibold text-amber-900 tabular-nums dark:text-amber-200">
                    Mercado{" "}
                    {summary.tactical_radar.goldilocks_trap.market_subscore.toFixed(1)} vs Macro{" "}
                    {summary.tactical_radar.goldilocks_trap.macro_subscore.toFixed(1)}
                    {summary.tactical_radar.goldilocks_trap.divergence_pts !== null
                      ? ` (${formatSigned(summary.tactical_radar.goldilocks_trap.divergence_pts, " pts", 1)})`
                      : ""}
                  </span>
                )}
            </div>
            <a
              href="#section-3-euphoria"
              className="font-bold text-blue-700 hover:underline dark:text-blue-400"
            >
              Revisar en Sección 3 →
            </a>
          </div>
          <p className="mt-1.5 leading-snug text-slate-800 dark:text-slate-200">
            <ConceptText
              text={summary.tactical_radar.goldilocks_trap.summary}
              excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
            />{" "}
            <strong>
              <ConceptText
                text={summary.tactical_radar.goldilocks_trap.action}
                excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
              />
            </strong>
          </p>
        </div>
      )}

      {/* Franja inferior compacta: Alerta Temprana Tech (plegable) + Resumen Top Risk Tech */}
      <div className="mt-4 space-y-2.5 border-t border-slate-100 pt-4 dark:border-slate-800">
        <div
          id="early-warning-panel"
          className={`rounded-xl border transition-colors ${
            early_warning_tech.active
              ? "border-amber-300 bg-amber-50/70 dark:border-amber-800/70 dark:bg-amber-950/35"
              : "border-slate-200 bg-slate-50/60 dark:border-slate-800 dark:bg-slate-950/40"
          }`}
        >
          <button
            type="button"
            onClick={() => setEwExpanded((v) => !v)}
            aria-expanded={ewExpanded}
            className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-left sm:px-4"
          >
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              {early_warning_tech.active ? (
                <InfoTooltip
                  as="span"
                  title={CONCEPTS.early_warning_tech.title}
                  content={CONCEPTS.early_warning_tech.short}
                  ariaLabel={CONCEPTS.early_warning_tech.oneLiner}
                  className="inline-flex cursor-help items-center gap-1.5 rounded-full bg-amber-600 px-2.5 py-0.5 text-[11px] font-bold text-white"
                >
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  <span>{early_warning_tech.badge_label}</span>
                  <Info className="h-3 w-3 shrink-0 opacity-85" />
                </InfoTooltip>
              ) : (
                <InfoTooltip
                  as="span"
                  title={CONCEPTS.early_warning_tech.title}
                  content={CONCEPTS.early_warning_tech.short}
                  ariaLabel={CONCEPTS.early_warning_tech.oneLiner}
                  className="inline-flex cursor-help items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                >
                  <span>Alerta Temprana Tech</span>
                  <Info className="h-3 w-3 shrink-0 opacity-70" />
                </InfoTooltip>
              )}
              <span
                className={`text-xs font-medium tabular-nums ${
                  early_warning_tech.active
                    ? "text-amber-900 dark:text-amber-200"
                    : "text-slate-600 dark:text-slate-300"
                }`}
              >
                {early_warning_tech.conditions_met}/4 condiciones activas (dispara con ≥{" "}
                {early_warning_tech.required})
                {early_warning_tech.min_score !== undefined &&
                  early_warning_tech.conditions_met >= early_warning_tech.required &&
                  early_warning_tech.regime_gate_met === false &&
                  (early_warning_tech.cycle_mature === false
                    ? " · filtrada por rebote post-suelo"
                    : " · filtrada por régimen")}
              </span>
            </div>

            <span className="ml-auto inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 transition hover:border-blue-400 sm:ml-0 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
              {ewExpanded ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Minimizar
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Ver condiciones
                </>
              )}
            </span>
          </button>

          {ewExpanded && (
            <div className="border-t border-slate-200/70 px-3.5 py-3 sm:px-4 dark:border-slate-800">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {early_warning_tech.conditions.map((cond) => (
                  <div
                    key={cond.id}
                    className={`flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${
                      cond.met
                        ? "border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-200"
                        : "border-slate-200/80 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                    }`}
                  >
                    {cond.met ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                    ) : (
                      <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                    )}
                    <div className="min-w-0">
                      <div className="font-semibold leading-snug">{cond.label}</div>
                      <div className="mt-0.5 text-[11px] opacity-80 tabular-nums">
                        {cond.reading}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-2 text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
                Activación (persistencia {early_warning_tech.persist_days ?? 2} ses.): frenazo bajo tensión
                (Score ≥ 74 · Mercado ≥ 68 · QQQ ≥ +11,5%), extensión parabólica (QQQ ≥ +19% con shock
                macro o Mercado ≥ 80 y Score ≥ {early_warning_tech.min_score ?? 70}) o triple grieta en
                euforia (Score ≥ 75).
              </div>
            </div>
          )}
        </div>

        {/* Franja ejecutiva de Riesgo de Techo Tech (Sección 3) */}
        {euphoria && (
          <div
            id="euphoria-overview-strip"
            className="rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-xs sm:px-4 dark:border-slate-800 dark:bg-slate-950/50"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
                <InfoTooltip
                  title={CONCEPTS.top_risk.title}
                  content={CONCEPTS.top_risk.short}
                  ariaLabel={`${CONCEPTS.top_risk.title} ${CONCEPTS.top_risk.oneLiner}`}
                  className={`inline-flex cursor-help items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold tabular-nums ${topRiskBadgeClasses(
                    euphoria.top_risk?.score
                  )}`}
                >
                  <Flame className="h-3 w-3 shrink-0" />
                  <span>
                    Top Risk Tech:{" "}
                    {euphoria.top_risk?.score !== null && euphoria.top_risk?.score !== undefined
                      ? `${euphoria.top_risk.score.toFixed(0)}/100 · ${euphoria.top_risk.level_label}`
                      : "N/D"}
                  </span>
                  <Info className="h-3 w-3 shrink-0 opacity-85" />
                </InfoTooltip>
                {trimTotal > 0 && (
                  <span className="rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-bold text-red-700 tabular-nums dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300">
                    {trimTotal} en recorte/venta
                  </span>
                )}
                {(euphoria.summary.armed_count ?? 0) > 0 && (
                  <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-bold text-amber-800 tabular-nums dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300">
                    {euphoria.summary.armed_count} venta armada
                  </span>
                )}
                {rebuyTotal > 0 && (
                  <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-bold text-emerald-700 tabular-nums dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300">
                    {rebuyTotal} en zona recompra
                  </span>
                )}
                {(euphoria.top_risk?.macro_brakes_active ?? 0) > 0 && (
                  <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-600 tabular-nums dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
                    Frenos macro {euphoria.top_risk?.macro_brakes_active}/
                    {euphoria.top_risk?.macro_brakes_total ?? 4}
                  </span>
                )}
              </div>
              <a
                href="#section-3-euphoria"
                className="shrink-0 font-bold text-blue-700 hover:underline dark:text-blue-400"
              >
                Ver Sección 3 →
              </a>
            </div>
            <p className="mt-1.5 text-[11.5px] leading-snug text-slate-600 dark:text-slate-300">
              <ConceptText
                text={euphoria.summary.headline}
                excludeIds={hikeWallActive ? ["hike_wall"] : undefined}
              />
            </p>
          </div>
        )}
      </div>
    </section>
  );
}

