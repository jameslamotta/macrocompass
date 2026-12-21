"use client";

import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Circle,
  Crosshair,
  Flame,
  Globe,
  History,
  Info,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { ConceptText } from "@/components/ConceptText";
import { InfoTooltip } from "@/components/InfoTooltip";
import { formatSigned } from "@/lib/api";
import {
  CONCEPTS,
  NO_HIKE_WALL,
  QUADRANT_CONCEPT_IDS,
  getConceptFromText,
  textContainsConcept,
} from "@/lib/concepts";
import type {
  EuphoriaPayload,
  GlobalContext,
  HistoricalAnalog,
  TacticalRadar,
} from "@/lib/types";

interface TacticalRadarPanelProps {
  score: number;
  capMax?: number;
  euphMin?: number;
  radar: TacticalRadar;
  globalContext?: GlobalContext | null;
  euphoria?: EuphoriaPayload | null;
  historicalAnalog?: HistoricalAnalog | null;
}

function toneBadgeClass(tone: string): string {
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

function verdictSurfaceClass(tone: string): string {
  switch (tone) {
    case "green":
      return "border-emerald-200/90 bg-emerald-50/55 dark:border-emerald-800/70 dark:bg-emerald-950/30";
    case "teal":
      return "border-teal-200/90 bg-teal-50/50 dark:border-teal-800/70 dark:bg-teal-950/25";
    case "amber":
      return "border-amber-200/90 bg-amber-50/55 dark:border-amber-800/70 dark:bg-amber-950/30";
    case "red":
      return "border-red-200/90 bg-red-50/55 dark:border-red-800/70 dark:bg-red-950/30";
    default:
      return "border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/50";
  }
}

export function TacticalRadarPanel({
  score,
  capMax = 25,
  euphMin = 76,
  radar,
  globalContext,
  euphoria,
  historicalAnalog,
}: TacticalRadarPanelProps) {
  const {
    consecutive_days_in_regime,
    score_5d_delta,
    score_1m_delta,
    signal_phase,
    decision_verdict,
    v4_gates,
    monetary_headwind,
    top_canaries,
    top_confirmation,
    proximity,
    tranche_plan,
    bottom_confirmation,
    key_levels,
    equity_exposure_guide,
  } = radar;

  const clampedScore = Math.max(0, Math.min(100, score));
  const eurSig = globalContext?.eurusd_signal;
  const eurSpot = globalContext?.kpis?.eurusd_price;
  const creditTriggers = proximity.credit_triggers ?? [];

  // Puente accionable con Sección 3 (activos en recompra en miedo; recortes/armados en calor)
  const isBuyMode = tranche_plan.mode === "buy" || score < 40;
  const rebuyAssets = (euphoria?.assets ?? []).filter((a) => a.level === "rebuy");
  const sellAssets = (euphoria?.assets ?? []).filter(
    (a) =>
      a.level === "trim1" ||
      a.level === "trim2" ||
      a.level === "sell" ||
      Boolean(a.confirmation?.confirmed)
  );
  const oversoldTop = euphoria?.summary?.most_oversold ?? [];
  const hasSec3Bridge = Boolean(
    euphoria &&
      (isBuyMode
        ? rebuyAssets.length > 0 || oversoldTop.length > 0
        : sellAssets.length > 0 || (euphoria.summary.top?.length ?? 0) > 0)
  );

  const topActionLabel = decision_verdict?.action_label ?? signal_phase.label;
  // Mostrar el tooltip de "Muro de Subidas" una sola vez en la primera parte de la Sección 1.
  const actionLabelHasHikeWall = textContainsConcept(topActionLabel, "hike_wall");
  const firstHikeWallBlocker = !actionLabelHasHikeWall
    ? decision_verdict?.blockers.find((blk) => getConceptFromText(blk)?.id === "hike_wall")
    : undefined;

  return (
    <section
      id="tactical-radar-panel"
      aria-label="Centro táctico: veredicto operativo, puertas de confirmación, plan por tramos y niveles de ejecución"
      className="scroll-mt-24 sm:scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Cabecera compacta + métricas de momentum */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-blue-600 text-white">
            <Crosshair className="h-3.5 w-3.5" />
          </span>
          <span className="text-[11px] font-bold tracking-[0.07em] text-slate-700 uppercase dark:text-slate-300">
            Táctica · Veredicto y Confirmación
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${toneBadgeClass(
              decision_verdict?.tone ?? signal_phase.tone
            )}`}
          >
            <Activity className="h-3 w-3" />
            <ConceptText
              text={topActionLabel}
              showIcon
              onceIds={NO_HIKE_WALL}
            />
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-slate-600 tabular-nums dark:text-slate-300">
          {equity_exposure_guide && (
            <span className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50/70 px-2.5 py-1 text-blue-800 dark:border-blue-800/70 dark:bg-blue-950/50 dark:text-blue-300">
              <span>Exposición:</span>
              <strong className="text-blue-950 dark:text-blue-100">
                <ConceptText text={equity_exposure_guide.band} excludeIds={NO_HIKE_WALL} />
              </strong>
              {equity_exposure_guide.note && (
                <InfoTooltip
                  as="span"
                  title="Guía de exposición orientativa"
                  content={equity_exposure_guide.note}
                  ariaLabel={`Detalle de exposición orientativa: ${equity_exposure_guide.note}`}
                  className="inline-flex cursor-help items-center opacity-75 transition hover:opacity-100"
                >
                  <Info className="h-3 w-3 shrink-0" />
                </InfoTooltip>
              )}
            </span>
          )}
          <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 dark:border-slate-700 dark:bg-slate-800/70">
            Persistencia:{" "}
            <strong className="text-slate-900 dark:text-slate-100">
              {consecutive_days_in_regime}{" "}
              {consecutive_days_in_regime === 1 ? "sesión" : "sesiones"}
            </strong>
          </span>
          <span className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 dark:border-slate-700 dark:bg-slate-800/70">
            5D:{" "}
            <strong className="text-slate-900 dark:text-slate-100">
              {formatSigned(score_5d_delta, "", 1)}
            </strong>{" "}
            · 1M:{" "}
            <strong className="text-slate-900 dark:text-slate-100">
              {formatSigned(score_1m_delta, "", 1)}
            </strong>
          </span>
        </div>
      </div>

      {/* CAPA 1 · TARJETA DE VEREDICTO ÚNICO ("¿Qué hacer HOY?") */}
      {decision_verdict ? (
        <div
          id="tactical-verdict-card"
          className={`mt-3.5 rounded-xl border px-4 py-3.5 ${verdictSurfaceClass(
            decision_verdict.tone
          )}`}
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="text-[13.5px] leading-snug font-semibold text-slate-900 dark:text-slate-50">
              <ConceptText text={decision_verdict.headline} excludeIds={NO_HIKE_WALL} />
            </p>
            <span className="shrink-0 rounded-md border border-slate-200/80 bg-white/80 px-2 py-0.5 text-[11px] font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-900/80 dark:text-slate-200">
              Ritmo: <ConceptText text={decision_verdict.pace} excludeIds={NO_HIKE_WALL} />
            </span>
          </div>

          {(decision_verdict.blockers.length > 0 ||
            decision_verdict.catalysts.length > 0 ||
            (eurSig && eurSig.hedging_stance !== "neutral")) && (
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
              {decision_verdict.blockers.map((blk) => {
                const concept = getConceptFromText(blk);
                const showBlockerTooltip =
                  concept &&
                  !QUADRANT_CONCEPT_IDS.has(concept.id) &&
                  (concept.id !== "hike_wall" || blk === firstHikeWallBlocker);
                if (showBlockerTooltip) {
                  return (
                    <InfoTooltip
                      key={blk}
                      title={concept.title}
                      content={concept.short}
                      ariaLabel={`${concept.title}: ${concept.oneLiner}`}
                      className="inline-flex cursor-help items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 font-semibold text-red-800 transition hover:border-red-300 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300 dark:hover:border-red-700"
                    >
                      <ShieldAlert className="h-3 w-3 shrink-0" />
                      <span>{blk}</span>
                      <Info className="h-3 w-3 shrink-0 opacity-75" />
                    </InfoTooltip>
                  );
                }
                return (
                  <span
                    key={blk}
                    className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 font-semibold text-red-800 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
                  >
                    <ShieldAlert className="h-3 w-3 shrink-0" />
                    {blk}
                  </span>
                );
              })}
              {decision_verdict.catalysts.map((cat) => (
                <span
                  key={cat}
                  className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-semibold text-emerald-800 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                >
                  <Sparkles className="h-3 w-3 shrink-0" />
                  <span>
                    <ConceptText text={cat} showIcon excludeIds={NO_HIKE_WALL} />
                  </span>
                </span>
              ))}
              {eurSig && eurSig.hedging_stance !== "neutral" && (
                <a
                  href="#global-context-panel"
                  title={eurSig.action_note}
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-semibold hover:underline ${toneBadgeClass(
                    eurSig.tone
                  )}`}
                >
                  <Globe className="h-3 w-3 shrink-0" />
                  EUR/USD {eurSpot != null ? eurSpot.toFixed(3) : ""} · {eurSig.label}
                </a>
              )}
            </div>
          )}

          {v4_gates?.hike_wall && (
            <div
              id="hike-wall-explainer"
              className="mt-2.5 flex items-start gap-2 rounded-lg border border-amber-200/80 bg-white/75 px-3 py-2 text-[11.5px] leading-snug text-slate-700 dark:border-amber-800/50 dark:bg-slate-900/65 dark:text-slate-300"
            >
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700 dark:text-amber-400" />
              <p>
                <strong className="font-semibold text-slate-900 dark:text-slate-100">
                  {CONCEPTS.hike_wall.title}
                </strong>{" "}
                {CONCEPTS.hike_wall.short}
              </p>
            </div>
          )}

          {radar.hike_wall_rebound?.active && (
            <div
              id="radar-hike-wall-rebound-notice"
              className="mt-2.5 flex items-start gap-2 rounded-lg border border-sky-200/90 bg-sky-50/85 px-3 py-2 text-[11.5px] leading-snug text-sky-950 dark:border-sky-800/70 dark:bg-sky-950/45 dark:text-sky-100"
            >
              <Activity className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-700 dark:text-sky-400" />
              <div className="space-y-0.5">
                <p>
                  <strong className="font-semibold">
                    Aviso informativo ·{" "}
                    <ConceptText
                      text={radar.hike_wall_rebound.label}
                      showIcon
                      excludeIds={NO_HIKE_WALL}
                    />
                  </strong>{" "}
                  <span className="inline-flex items-center rounded border border-sky-300/80 bg-white/80 px-1.5 py-0 text-[10px] font-bold uppercase tracking-wide text-sky-800 dark:border-sky-700/80 dark:bg-sky-900/60 dark:text-sky-200">
                    No señal Verde estructural
                  </span>
                </p>
                <p className="text-sky-900/90 dark:text-sky-200/90">
                  <ConceptText text={radar.hike_wall_rebound.summary} excludeIds={NO_HIKE_WALL} />
                </p>
                <p className="text-[11px] font-medium text-amber-900 dark:text-amber-300">
                  <ConceptText text={radar.hike_wall_rebound.caution} excludeIds={NO_HIKE_WALL} />
                </p>
              </div>
            </div>
          )}

          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-900/10 pt-2 text-[12px] text-slate-700 dark:border-white/10 dark:text-slate-300">
            <span>
              <strong className="text-slate-900 dark:text-slate-100">Próximo gatillo:</strong>{" "}
              <ConceptText text={decision_verdict.next_trigger} excludeIds={NO_HIKE_WALL} />
            </span>
          </div>
        </div>
      ) : (
        <p className="mt-2 text-[13px] leading-snug text-slate-600 dark:text-slate-300">
          <ConceptText text={signal_phase.guidance} excludeIds={NO_HIKE_WALL} />
        </p>
      )}

      {/* Aviso cuando salta alerta activa con el score fuera de Capitulación (<25) o Euforia (≥76) */}
      {radar.active_signal_state &&
        radar.active_signal_state.signal !== "none" &&
        radar.active_signal_state.off_extreme_zone &&
        radar.active_signal_state.score_disclaimer && (
          <div
            id="radar-signal-off-zone-disclaimer"
            className="mt-3 flex items-start gap-2.5 rounded-xl border border-slate-200/90 bg-slate-50/90 px-3.5 py-2.5 text-xs text-slate-700 dark:border-slate-700/80 dark:bg-slate-900/75 dark:text-slate-200"
          >
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
            <div className="leading-snug">
              <span className="font-bold text-slate-900 dark:text-slate-100">
                <ConceptText
                  text={
                    radar.active_signal_state.score_disclaimer_short ||
                    "Score fuera de zona extrema"
                  }
                  excludeIds={NO_HIKE_WALL}
                />
                :{" "}
              </span>
              <span>
                <ConceptText
                  text={radar.active_signal_state.score_disclaimer}
                  excludeIds={NO_HIKE_WALL}
                />
              </span>
            </div>
          </div>
        )}

      {/* Aviso de Freno Monetario (si no está ya resumido en el Muro de Subidas del veredicto) */}
      {monetary_headwind.active && !v4_gates?.hike_wall && (
        <div className="mt-3 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/75 px-3.5 py-2.5 text-xs text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <div>
            <span className="font-bold">
              <ConceptText text={monetary_headwind.label} showIcon excludeIds={NO_HIKE_WALL} />:{" "}
            </span>
            <span>
              <ConceptText text={monetary_headwind.reason} excludeIds={NO_HIKE_WALL} />
            </span>
          </div>
        </div>
      )}

      {/* Aviso de Suelo Táctico en V */}
      {radar.v_washout?.active && (
        <div className="mt-3 flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-900 dark:border-emerald-800/70 dark:bg-emerald-950/45 dark:text-emerald-200">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
          <div>
            <span className="font-bold">
              <ConceptText text={radar.v_washout.label} showIcon excludeIds={NO_HIKE_WALL} />:{" "}
            </span>
            <span>
              <ConceptText text={radar.v_washout.summary} excludeIds={NO_HIKE_WALL} />
            </span>
          </div>
        </div>
      )}

      {/* Barra visual de proximidad a umbrales (incluyendo credit_triggers reales) */}
      <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11.5px]">
          <span className="font-semibold text-slate-900 dark:text-slate-100">
            Proximidad a zonas de acción
          </span>
          <span className="font-medium text-slate-600 tabular-nums dark:text-slate-300">
            <ConceptText text={proximity.next_watch} excludeIds={NO_HIKE_WALL} />
          </span>
        </div>

        <div className="relative mt-3 mb-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
          <div
            className="absolute inset-y-0 left-0 bg-emerald-500/30"
            style={{ width: `${capMax}%` }}
          />
          <div
            className="absolute inset-y-0 right-0 bg-red-500/30"
            style={{ width: `${100 - euphMin}%` }}
          />
          <div
            className="absolute inset-y-0 w-0.5 bg-emerald-600 dark:bg-emerald-400"
            style={{ left: `${capMax}%` }}
          />
          <div
            className="absolute inset-y-0 w-0.5 bg-red-600 dark:bg-red-400"
            style={{ left: `${euphMin}%` }}
          />
          <div
            className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-slate-900 shadow-xs dark:border-slate-900 dark:bg-blue-400"
            style={{ left: `${clampedScore}%` }}
            title={`Score actual: ${score.toFixed(1)} / 100`}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
          <span>
            <strong className="text-emerald-700 dark:text-emerald-400">
              Capitulación (&lt;{capMax}):
            </strong>{" "}
            {proximity.to_capitulation_pts === 0
              ? "ACTIVA"
              : `a ${proximity.to_capitulation_pts.toFixed(1)} pts`}
          </span>
          {(() => {
            const creditTier =
              proximity.credit_alert_tier ??
              (creditTriggers.length > 0 ? "selective" : "none");
            const creditWatchTriggers = proximity.credit_watch_triggers ?? [];

            if (creditTier === "systemic" && creditTriggers.length > 0) {
              return (
                <span className="font-semibold text-red-700 dark:text-red-400">
                  <strong>Alerta crédito SISTÉMICA:</strong> {creditTriggers.join(" · ")}
                </span>
              );
            }
            if (creditTier === "selective" && creditTriggers.length > 0) {
              return (
                <span className="font-semibold text-emerald-700 dark:text-emerald-400">
                  <strong>Alerta crédito selectiva:</strong> {creditTriggers.join(" · ")}
                </span>
              );
            }
            if (creditTier === "watch" && creditWatchTriggers.length > 0) {
              return (
                <span className="font-semibold text-amber-800 dark:text-amber-300">
                  <strong>Vigilancia crédito:</strong> {creditWatchTriggers.join(" · ")} (sin confirmación)
                </span>
              );
            }
            return (
              proximity.hy_to_alert_bp !== null && (
                <span>
                  <strong className="text-slate-700 dark:text-slate-300">
                    Crédito HY (&gt;{proximity.hy_alert_threshold_bp.toFixed(0)} pb):
                  </strong>{" "}
                  {proximity.hy_to_alert_bp === 0
                    ? "ACTIVA"
                    : `a ${proximity.hy_to_alert_bp.toFixed(0)} pb`}
                </span>
              )
            );
          })()}
          <span>
            <strong className="text-slate-700 dark:text-slate-300">
              <ConceptText text="Alerta Tech" showIcon />:
            </strong>{" "}
            {proximity.ew_conditions_met}/{proximity.ew_required} mín.
          </span>
          <span>
            <strong className="text-red-700 dark:text-red-400">Euforia (≥{euphMin}):</strong>{" "}
            {proximity.to_euphoria_pts === 0
              ? "ACTIVA"
              : `a ${proximity.to_euphoria_pts.toFixed(1)} pts`}
          </span>
        </div>
      </div>

      {/* CAPA 2A · EMBUDO DE 4 PUERTAS DE CONFIRMACIÓN DE COMPRA (espejo 1:1 del Backtest 10A) */}
      {bottom_confirmation && bottom_confirmation.relevant && (
        <div
          id="bottom-confirmation-panel"
          className="mt-4 rounded-xl border border-blue-200/80 bg-blue-50/35 p-3.5 dark:border-blue-900/60 dark:bg-blue-950/20"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-slate-800 uppercase dark:text-slate-200">
                Puertas de Confirmación · Compra ({bottom_confirmation.met_count}/
                {bottom_confirmation.total})
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${toneBadgeClass(
                  bottom_confirmation.tone
                )}`}
              >
                <ConceptText
                  text={bottom_confirmation.status}
                  showIcon
                  excludeIds={NO_HIKE_WALL}
                />
              </span>
              {v4_gates?.cap_armed && v4_gates.cap_arm_days_left != null && (
                <span className="rounded-full border border-slate-200 bg-white/80 px-2 py-0.5 font-mono text-[10.5px] font-semibold text-slate-700 tabular-nums dark:border-slate-700 dark:bg-slate-900/80 dark:text-slate-200">
                  Ventana: {v4_gates.cap_arm_days_left} ses.
                </span>
              )}
            </div>
            <span className="hidden text-[11px] text-slate-500 sm:inline dark:text-slate-400">
              Reglas del Backtest 10A
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-slate-700 dark:text-slate-200">
            <ConceptText text={bottom_confirmation.summary} excludeIds={NO_HIKE_WALL} />
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {bottom_confirmation.checks.map((chk) => {
              const isBlockedWall = chk.id === "b_macro_gate" && !chk.met;
              const isOutOfWindow =
                chk.id === "b_bounce" && !chk.met && v4_gates?.score_window_ok === false;
              return (
                <div
                  key={chk.id}
                  className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                    chk.met
                      ? "border-emerald-200 bg-emerald-50 text-emerald-950 dark:border-emerald-800/70 dark:bg-emerald-950/50 dark:text-emerald-200"
                      : isBlockedWall
                      ? "border-red-200 bg-red-50/80 text-red-900 dark:border-red-800/70 dark:bg-red-950/45 dark:text-red-200"
                      : isOutOfWindow
                      ? "border-amber-200 bg-amber-50/80 text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/45 dark:text-amber-200"
                      : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                  }`}
                >
                  {chk.met ? (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                  ) : isBlockedWall ? (
                    <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600 dark:text-red-400" />
                  ) : isOutOfWindow ? (
                    <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                  ) : (
                    <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-start justify-between gap-1.5 font-semibold leading-snug">
                      <span>
                        <ConceptText text={chk.label} excludeIds={NO_HIKE_WALL} />
                      </span>
                    </div>
                    <div className="mt-0.5 font-mono text-[10.5px] opacity-85 tabular-nums">
                      <ConceptText text={chk.reading} excludeIds={NO_HIKE_WALL} />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* CAPA 2B · CHECKLIST SECUENCIAL POR TRAMOS */}
      <div className="mt-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h3 className="text-[12px] font-bold tracking-wide text-slate-900 uppercase dark:text-slate-100">
            <ConceptText text={tranche_plan.title} excludeIds={NO_HIKE_WALL} />
          </h3>
          <span className="hidden text-[11px] text-slate-500 sm:inline dark:text-slate-400">
            Checklist secuencial de ejecución
          </span>
        </div>

        <div
          className={`grid grid-cols-1 gap-2.5 sm:grid-cols-2 ${
            tranche_plan.steps.length === 4 ? "lg:grid-cols-4" : "lg:grid-cols-3"
          }`}
        >
          {tranche_plan.steps.map((step) => {
            const metTone =
              tranche_plan.mode === "buy"
                ? step.id === "t4"
                  ? "border-amber-200 bg-amber-50/80 text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/45 dark:text-amber-200"
                  : "border-emerald-200 bg-emerald-50/75 text-emerald-950 dark:border-emerald-800/70 dark:bg-emerald-950/45 dark:text-emerald-200"
                : tranche_plan.mode === "sell"
                ? "border-amber-200 bg-amber-50/80 text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/45 dark:text-amber-200"
                : "border-blue-200 bg-blue-50/70 text-blue-950 dark:border-blue-800/70 dark:bg-blue-950/40 dark:text-blue-200";

            return (
              <div
                key={step.id}
                className={`flex items-start gap-2 rounded-xl border px-3 py-2.5 text-xs ${
                  step.met
                    ? metTone
                    : "border-slate-200/80 bg-slate-50/60 text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300"
                }`}
              >
                {step.met ? (
                  step.id === "t4" ? (
                    <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  ) : (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  )
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">
                    <ConceptText text={step.title} showIcon excludeIds={NO_HIKE_WALL} />
                  </div>
                  <div className="mt-0.5 text-[11px] leading-snug opacity-80">
                    <ConceptText text={step.detail} excludeIds={NO_HIKE_WALL} />
                  </div>
                  <div className="mt-1 font-mono text-[10.5px] font-semibold opacity-90 tabular-nums">
                    <ConceptText text={step.reading} excludeIds={NO_HIKE_WALL} />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Panel de Canarios de Techo (solo cuando relevante) */}
      {top_canaries && top_canaries.relevant && (
        <div
          id="top-canaries-panel"
          className="mt-4 rounded-xl border border-amber-200/90 bg-amber-50/45 p-3.5 dark:border-amber-900/60 dark:bg-amber-950/25"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-amber-900 uppercase dark:text-amber-300">
                <ConceptText text="Canarios de Techo" showIcon /> ({top_canaries.active_count}/
                {top_canaries.total})
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${toneBadgeClass(
                  top_canaries.tone
                )}`}
              >
                <ConceptText text={top_canaries.status} excludeIds={NO_HIKE_WALL} />
              </span>
            </div>
            <span className="hidden text-[11px] text-amber-800/80 sm:inline dark:text-amber-300/75">
              Grietas tempranas bajo la superficie antes de caer el índice
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-slate-700 dark:text-slate-200">
            <ConceptText text={top_canaries.summary} excludeIds={NO_HIKE_WALL} />
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {top_canaries.items.map((item) => (
              <div
                key={item.id}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                  item.active
                    ? "border-red-200 bg-red-50 text-red-900 dark:border-red-800/70 dark:bg-red-950/50 dark:text-red-200"
                    : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                }`}
              >
                {item.active ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600 dark:text-red-400" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">
                    <ConceptText text={item.label} excludeIds={NO_HIKE_WALL} />
                  </div>
                  <div className="mt-0.5 font-mono text-[10px] opacity-80 tabular-nums">
                    {item.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Checklist de Confirmación de Giro de Techo (solo cuando relevante) */}
      {top_confirmation && top_confirmation.relevant && (
        <div
          id="top-confirmation-panel"
          className="mt-4 rounded-xl border border-red-200/90 bg-red-50/40 p-3.5 dark:border-red-900/60 dark:bg-red-950/25"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-red-800 uppercase dark:text-red-300">
                Confirmación de Giro de Techo ({top_confirmation.met_count}/
                {top_confirmation.total})
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${toneBadgeClass(
                  top_confirmation.tone
                )}`}
              >
                <ConceptText text={top_confirmation.status} excludeIds={NO_HIKE_WALL} />
              </span>
            </div>
            <span className="hidden text-[11px] text-red-700/80 sm:inline dark:text-red-300/75">
              Distingue euforia con inercia de un techo rompiéndose
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-slate-700 dark:text-slate-200">
            <ConceptText text={top_confirmation.summary} excludeIds={NO_HIKE_WALL} />
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {top_confirmation.checks.map((chk) => (
              <div
                key={chk.id}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                  chk.met
                    ? "border-red-200 bg-red-50 text-red-900 dark:border-red-800/70 dark:bg-red-950/50 dark:text-red-200"
                    : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                }`}
              >
                {chk.met ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600 dark:text-red-400" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">
                    <ConceptText text={chk.label} excludeIds={NO_HIKE_WALL} />
                  </div>
                  <div className="mt-0.5 font-mono text-[10.5px] opacity-80 tabular-nums">
                    {chk.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* CAPA 4A · NIVELES CLAVE DINÁMICOS (QQQ · SMH · SPY) con disparador de giro y soporte siempre bajo precio */}
      {key_levels && key_levels.length > 0 && (
        <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/50 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/40">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] font-bold tracking-wide text-slate-700 uppercase dark:text-slate-300">
              Niveles Operativos ({key_levels.map((l) => l.ticker).join(" · ")})
            </span>
            <span className="hidden text-[11px] text-slate-500 sm:inline dark:text-slate-400">
              Nivel de giro, siguiente soporte bajo precio y zona de recorte
            </span>
          </div>
          <div
            className={`grid grid-cols-1 gap-2.5 ${
              key_levels.length >= 3 ? "lg:grid-cols-3" : "md:grid-cols-2"
            }`}
          >
            {key_levels.map((lv) => (
              <div
                key={lv.ticker}
                className="rounded-lg border border-slate-200/80 bg-white px-3 py-2.5 text-[11.5px] tabular-nums dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
                  <div>
                    <span className="font-bold text-slate-900 dark:text-slate-50">
                      {lv.ticker}
                    </span>{" "}
                    <span className="font-bold text-blue-700 dark:text-blue-400">
                      ${lv.price.toFixed(2)}
                    </span>
                  </div>
                  <span className="text-[10.5px] text-slate-500 dark:text-slate-400">
                    {formatSigned(lv.dist_sma200_pct, "%", 1)} SMA200 ·{" "}
                    {formatSigned(lv.drawdown_52w_pct, "%", 1)} máx.52s
                  </span>
                </div>
                <div className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-slate-600 sm:flex sm:flex-wrap sm:items-center dark:text-slate-300">
                  {lv.v4_trigger_price != null && (
                    <span className="font-semibold text-blue-700 dark:text-blue-400">
                      {lv.v4_trigger_label || "Nivel de giro"}: ${lv.v4_trigger_price.toFixed(0)}
                      {lv.v4_trigger_dist_pct != null && (
                        <span className="ml-1 text-[10px] opacity-85">
                          ({formatSigned(lv.v4_trigger_dist_pct, "%", 1)})
                        </span>
                      )}
                    </span>
                  )}
                  {lv.deep_buy_zone !== null && (
                    <span className="text-emerald-700 dark:text-emerald-400">
                      <strong>{lv.deep_buy_label || "−20% máx."}:</strong> $
                      {lv.deep_buy_zone.toFixed(0)}
                    </span>
                  )}
                  {lv.sma200 !== null && (
                    <span>
                      <strong>SMA200:</strong> ${lv.sma200.toFixed(0)}
                    </span>
                  )}
                  {lv.trim_zone !== null && (
                    <span className="text-amber-700 dark:text-amber-400">
                      <strong>Recorte:</strong> ${lv.trim_zone.toFixed(0)}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* CAPA 4B · PUENTE DIRECTO SECCIÓN 3 (ACTIVOS HOY) + ANÁLOGO HISTÓRICO 10A */}
      {(hasSec3Bridge || historicalAnalog) && (
        <div
          className={`mt-4 grid grid-cols-1 gap-3 ${
            hasSec3Bridge && historicalAnalog ? "lg:grid-cols-12" : ""
          }`}
        >
          {hasSec3Bridge && euphoria && (
            <div
              id="sec1-to-sec3-bridge"
              className={`rounded-xl border border-slate-200/90 bg-slate-50/70 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/50 ${
                historicalAnalog ? "lg:col-span-6" : ""
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-bold tracking-wide text-slate-800 uppercase dark:text-slate-200">
                  <Flame className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
                  {isBuyMode
                    ? "Activos en Zona de Recompra (Sección 3)"
                    : "Activos en Recorte / Vigilancia (Sección 3)"}
                </span>
                <a
                  href="#section-3-euphoria"
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-700 hover:underline dark:text-blue-400"
                >
                  Abrir escalera <ArrowRight className="h-3 w-3" />
                </a>
              </div>

              {isBuyMode ? (
                <div className="mt-2 space-y-2">
                  {rebuyAssets.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 tabular-nums">
                      {rebuyAssets.slice(0, 6).map((a) => (
                        <a
                          key={a.ticker}
                          href="#section-3-euphoria"
                          className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-bold text-emerald-800 hover:underline dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                        >
                          <span>{a.ticker}</span>
                          {a.kpis?.dist_sma200_pct != null && (
                            <span className="font-mono text-[10px] font-semibold opacity-80">
                              {formatSigned(a.kpis.dist_sma200_pct, "%", 0)}
                            </span>
                          )}
                        </a>
                      ))}
                    </div>
                  )}
                  {oversoldTop.length > 0 && (
                    <div className="text-[11px] text-slate-600 tabular-nums dark:text-slate-300">
                      <strong className="text-slate-800 dark:text-slate-100">
                        Más castigados (vs SMA200):
                      </strong>{" "}
                      {oversoldTop
                        .map(
                          (o) =>
                            `${o.ticker} (${formatSigned(o.dist_sma200_pct, "%", 0)})`
                        )
                        .join(" · ")}
                    </div>
                  )}
                  <p className="text-[11px] leading-snug text-slate-500 dark:text-slate-400">
                    Preparar lista prioritaria; escalonar entradas según las puertas de confirmación de arriba.
                  </p>
                </div>
              ) : (
                <div className="mt-2 space-y-2">
                  {sellAssets.length > 0 ? (
                    <div className="flex flex-wrap gap-1.5 tabular-nums">
                      {sellAssets.slice(0, 6).map((a) => (
                        <a
                          key={a.ticker}
                          href="#section-3-euphoria"
                          className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-bold text-red-800 hover:underline dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
                        >
                          <span>{a.ticker}</span>
                          <span className="font-mono text-[10px] opacity-80">
                            {a.level_label}
                          </span>
                        </a>
                      ))}
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-1.5 tabular-nums">
                      {(euphoria.summary.top ?? []).slice(0, 4).map((t) => (
                        <a
                          key={t.ticker}
                          href="#section-3-euphoria"
                          className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-900 hover:underline dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
                        >
                          <span>{t.ticker}</span>
                          {t.euphoria_score != null && (
                            <span className="font-mono text-[10px] opacity-80">
                              {t.euphoria_score.toFixed(0)}/100
                            </span>
                          )}
                        </a>
                      ))}
                    </div>
                  )}
                  <p className="text-[11px] leading-snug text-slate-500 dark:text-slate-400">
                    <ConceptText text={euphoria.summary.headline} excludeIds={NO_HIKE_WALL} />
                  </p>
                </div>
              )}
            </div>
          )}

          {historicalAnalog && (
            <div
              id="historical-analog-card"
              className={`rounded-xl border border-slate-200/90 bg-slate-50/70 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/50 ${
                hasSec3Bridge ? "lg:col-span-6" : ""
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-bold tracking-wide text-slate-800 uppercase dark:text-slate-200">
                  <History className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
                  Análogo Histórico 10A (M1–M9)
                </span>
                <span className="rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10.5px] font-bold text-blue-800 tabular-nums dark:border-blue-800/70 dark:bg-blue-950/60 dark:text-blue-300">
                  {historicalAnalog.date_es} · {historicalAnalog.similarity_pct}% similitud
                </span>
              </div>
              <div className="mt-1.5 text-[11.5px] text-slate-600 tabular-nums dark:text-slate-300">
                Score entonces:{" "}
                <strong className="text-slate-900 dark:text-slate-100">
                  {historicalAnalog.analog_score?.toFixed(1) ?? "—"}
                </strong>{" "}
                ({historicalAnalog.analog_regime}
                {historicalAnalog.analog_macro_subscore != null &&
                historicalAnalog.analog_market_subscore != null
                  ? ` · Macro ${historicalAnalog.analog_macro_subscore.toFixed(0)} / Mercado ${historicalAnalog.analog_market_subscore.toFixed(0)}`
                  : ""}
                )
              </div>
              <div className="mt-2 grid grid-cols-1 gap-2 text-[11px] tabular-nums sm:grid-cols-2">
                <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
                  <div className="font-bold text-slate-800 dark:text-slate-100">QQQ tras fecha</div>
                  <div className="mt-0.5 flex flex-wrap gap-x-2.5 gap-y-0.5 text-slate-600 dark:text-slate-300">
                    <span className="whitespace-nowrap">
                      3M <strong>{formatSigned(historicalAnalog.qqq_fwd_3m_pct, "%", 1)}</strong>
                    </span>
                    <span className="whitespace-nowrap">
                      6M <strong>{formatSigned(historicalAnalog.qqq_fwd_6m_pct, "%", 1)}</strong>
                    </span>
                    <span className="whitespace-nowrap">
                      1A <strong>{formatSigned(historicalAnalog.qqq_fwd_1y_pct, "%", 1)}</strong>
                    </span>
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 dark:border-slate-800 dark:bg-slate-900">
                  <div className="font-bold text-slate-800 dark:text-slate-100">SMH tras fecha</div>
                  <div className="mt-0.5 flex flex-wrap gap-x-2.5 gap-y-0.5 text-slate-600 dark:text-slate-300">
                    <span className="whitespace-nowrap">
                      3M <strong>{formatSigned(historicalAnalog.smh_fwd_3m_pct, "%", 1)}</strong>
                    </span>
                    <span className="whitespace-nowrap">
                      6M <strong>{formatSigned(historicalAnalog.smh_fwd_6m_pct, "%", 1)}</strong>
                    </span>
                    <span className="whitespace-nowrap">
                      1A <strong>{formatSigned(historicalAnalog.smh_fwd_1y_pct, "%", 1)}</strong>
                    </span>
                  </div>
                </div>
              </div>
              <p className="mt-1.5 text-[10.5px] text-slate-500 dark:text-slate-400">
                Referencia estadística causal · excluye últimos 3 meses.
              </p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
