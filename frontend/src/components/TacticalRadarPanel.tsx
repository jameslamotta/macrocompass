"use client";

import {
  Activity,
  CheckCircle2,
  Circle,
  Crosshair,
  ShieldAlert,
} from "lucide-react";
import { formatSigned } from "@/lib/api";
import type { TacticalRadar } from "@/lib/types";

interface TacticalRadarPanelProps {
  score: number;
  capMax?: number;
  euphMin?: number;
  radar: TacticalRadar;
}

function phaseBadgeClass(tone: string): string {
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

export function TacticalRadarPanel({
  score,
  capMax = 25,
  euphMin = 76,
  radar,
}: TacticalRadarPanelProps) {
  const {
    consecutive_days_in_regime,
    score_5d_delta,
    score_1m_delta,
    signal_phase,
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

  return (
    <section
      id="tactical-radar-panel"
      aria-label="Radar táctico: momentum de señal, proximidad a umbrales y hoja de ruta por tramos"
      className="scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900"
    >
      {/* Cabecera + Momentum de señal */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-blue-600 text-white">
              <Crosshair className="h-3.5 w-3.5" />
            </span>
            <span className="text-[11px] font-bold tracking-[0.07em] text-slate-700 uppercase dark:text-slate-300">
              Táctica · Proximidad y Ejecución por Tramos
            </span>
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${phaseBadgeClass(
                signal_phase.tone
              )}`}
            >
              <Activity className="h-3 w-3" />
              {signal_phase.label}
            </span>
          </div>
          <p className="text-[13px] leading-snug text-slate-600 dark:text-slate-300">
            {signal_phase.guidance}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-slate-600 tabular-nums dark:text-slate-300">
          {equity_exposure_guide && (
            <span
              title={equity_exposure_guide.note}
              className="rounded-lg border border-blue-200 bg-blue-50/70 px-2.5 py-1 text-blue-800 dark:border-blue-800/70 dark:bg-blue-950/50 dark:text-blue-300"
            >
              Exposición:{" "}
              <strong className="text-blue-950 dark:text-blue-100">
                {equity_exposure_guide.band}
              </strong>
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

      {/* Aviso de Freno Monetario / Estanflación */}
      {monetary_headwind.active && (
        <div className="mt-3.5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800 dark:border-red-800/70 dark:bg-red-950/45 dark:text-red-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600 dark:text-red-400" />
          <div>
            <span className="font-bold">{monetary_headwind.label}: </span>
            <span>{monetary_headwind.reason}</span>
          </div>
        </div>
      )}

      {/* Aviso de Suelo Táctico en V (washout rápido de volatilidad estabilizado en tendencia alcista) */}
      {radar.v_washout?.active && (
        <div className="mt-3.5 flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-900 dark:border-emerald-800/70 dark:bg-emerald-950/45 dark:text-emerald-200">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
          <div>
            <span className="font-bold">{radar.v_washout.label}: </span>
            <span>{radar.v_washout.summary}</span>
          </div>
        </div>
      )}

      {/* Barra visual de proximidad a umbrales */}
      <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11.5px]">
          <span className="font-semibold text-slate-900 dark:text-slate-100">
            Proximidad a zonas de acción
          </span>
          <span className="font-medium text-slate-600 tabular-nums dark:text-slate-300">
            {proximity.next_watch}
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
          {proximity.hy_to_alert_bp !== null && (
            <span>
              <strong className="text-slate-700 dark:text-slate-300">
                Crédito HY (&gt;{proximity.hy_alert_threshold_bp.toFixed(0)} pb):
              </strong>{" "}
              {proximity.hy_to_alert_bp === 0
                ? "ACTIVA"
                : `a ${proximity.hy_to_alert_bp.toFixed(0)} pb`}
            </span>
          )}
          <span>
            <strong className="text-slate-700 dark:text-slate-300">Alerta Tech:</strong>{" "}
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

      {/* Checklist accionable por tramos */}
      <div className="mt-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h3 className="text-[12px] font-bold tracking-wide text-slate-900 uppercase dark:text-slate-100">
            {tranche_plan.title}
          </h3>
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            Checklist de ejecución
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
                  ? "border-red-200 bg-red-50/75 text-red-900 dark:border-red-800/70 dark:bg-red-950/45 dark:text-red-200"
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
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">{step.title}</div>
                  <div className="mt-0.5 text-[11px] leading-snug opacity-80">
                    {step.detail}
                  </div>
                  <div className="mt-1 font-mono text-[10.5px] font-semibold opacity-90 tabular-nums">
                    {step.reading}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Panel de Canarios de Techo */}
      {top_canaries && top_canaries.relevant && (
        <div
          id="top-canaries-panel"
          className="mt-4 rounded-xl border border-amber-200/90 bg-amber-50/45 p-3.5 dark:border-amber-900/60 dark:bg-amber-950/25"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-amber-900 uppercase dark:text-amber-300">
                Canarios de Techo ({top_canaries.active_count}/{top_canaries.total})
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${phaseBadgeClass(
                  top_canaries.tone
                )}`}
              >
                {top_canaries.status}
              </span>
            </div>
            <span className="text-[11px] text-amber-800/80 dark:text-amber-300/75">
              Grietas tempranas bajo la superficie antes de caer el índice
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-slate-700 dark:text-slate-200">
            {top_canaries.summary}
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
                  <div className="font-semibold leading-snug">{item.label}</div>
                  <div className="mt-0.5 font-mono text-[10px] opacity-80 tabular-nums">
                    {item.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Checklist espejo de Confirmación de Giro de Techo */}
      {top_confirmation && top_confirmation.relevant && (
        <div
          id="top-confirmation-panel"
          className="mt-4 rounded-xl border border-red-200/90 bg-red-50/40 p-3.5 dark:border-red-900/60 dark:bg-red-950/25"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-red-800 uppercase dark:text-red-300">
                Confirmación de Giro de Techo ({top_confirmation.met_count}/{top_confirmation.total})
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${phaseBadgeClass(
                  top_confirmation.tone
                )}`}
              >
                {top_confirmation.status}
              </span>
            </div>
            <span className="text-[11px] text-red-700/80 dark:text-red-300/75">
              Distingue euforia con inercia de un techo rompiéndose
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-slate-700 dark:text-slate-200">
            {top_confirmation.summary}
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
                  <div className="font-semibold leading-snug">{chk.label}</div>
                  <div className="mt-0.5 font-mono text-[10.5px] opacity-80 tabular-nums">
                    {chk.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Checklist de Confirmación de Suelo */}
      {bottom_confirmation && bottom_confirmation.relevant && (
        <div
          id="bottom-confirmation-panel"
          className="mt-4 rounded-xl border border-blue-200/80 bg-blue-50/40 p-3.5 dark:border-blue-900/60 dark:bg-blue-950/25"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-slate-800 uppercase dark:text-slate-200">
                Confirmación de Giro de Suelo ({bottom_confirmation.met_count}/{bottom_confirmation.total})
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${phaseBadgeClass(
                  bottom_confirmation.tone
                )}`}
              >
                {bottom_confirmation.status}
              </span>
            </div>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">
              Señal práctica para no atrapar cuchillos cayendo
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-slate-700 dark:text-slate-200">
            {bottom_confirmation.summary}
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {bottom_confirmation.checks.map((chk) => (
              <div
                key={chk.id}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                  chk.met
                    ? "border-emerald-200 bg-emerald-50 text-emerald-950 dark:border-emerald-800/70 dark:bg-emerald-950/50 dark:text-emerald-200"
                    : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                }`}
              >
                {chk.met ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-300 dark:text-slate-600" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">{chk.label}</div>
                  <div className="mt-0.5 font-mono text-[10.5px] opacity-80 tabular-nums">
                    {chk.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Niveles clave de precio tácticos (QQQ y SMH) */}
      {key_levels && key_levels.length > 0 && (
        <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/50 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/40">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] font-bold tracking-wide text-slate-700 uppercase dark:text-slate-300">
              Niveles de Referencia (QQQ · SMH)
            </span>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">
              Soportes de compra y zonas de recorte
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
            {key_levels.map((lv) => (
              <div
                key={lv.ticker}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200/80 bg-white px-3 py-2 text-[11.5px] tabular-nums dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <span className="font-bold text-slate-900 dark:text-slate-50">{lv.ticker}</span>{" "}
                  <span className="font-bold text-blue-700 dark:text-blue-400">
                    ${lv.price.toFixed(2)}
                  </span>
                  <span className="ml-1.5 text-[10.5px] text-slate-500 dark:text-slate-400">
                    ({formatSigned(lv.dist_sma200_pct, "%", 1)} vs SMA200 ·{" "}
                    {formatSigned(lv.drawdown_52w_pct, "%", 1)} máx. 52s)
                  </span>
                </div>
                <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-600 dark:text-slate-300">
                  {lv.deep_buy_zone !== null && (
                    <span className="text-emerald-700 dark:text-emerald-400">
                      <strong>−20% máx.:</strong> ${lv.deep_buy_zone.toFixed(0)}
                      {lv.price <= lv.deep_buy_zone && (
                        <span className="ml-1 rounded bg-emerald-100 px-1 py-0.5 text-[9.5px] font-bold dark:bg-emerald-950/80">
                          en zona
                        </span>
                      )}
                    </span>
                  )}
                  {lv.sma50 !== null && (
                    <span>
                      <strong>SMA50:</strong> ${lv.sma50.toFixed(0)}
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
                      {lv.price >= lv.trim_zone && (
                        <span className="ml-1 rounded bg-amber-100 px-1 py-0.5 text-[9.5px] font-bold dark:bg-amber-950/80">
                          en zona
                        </span>
                      )}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

