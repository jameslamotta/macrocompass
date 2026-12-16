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
      return "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]";
    case "teal":
      return "border-[#99F6E4] bg-[#F0FDFA] text-[#0F766E]";
    case "amber":
      return "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]";
    case "red":
      return "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]";
    default:
      return "border-[#E5E7EB] bg-[#F3F4F6] text-[#374151]";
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
      className="rounded-2xl border border-[#E6E8EC] bg-white p-5"
    >
      {/* Cabecera + Momentum de señal */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#2573C2] text-white">
              <Crosshair className="h-3.5 w-3.5" />
            </span>
            <span className="text-[11px] font-bold tracking-[0.07em] text-[#1E3A5F] uppercase">
              Táctica · Momentum, Proximidad y Ejecución por Tramos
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
          <p className="text-[13px] leading-snug text-[#334155]">
            {signal_phase.guidance}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-[#4B5563] tabular-nums">
          {equity_exposure_guide && (
            <span
              title={equity_exposure_guide.note}
              className="rounded-lg bg-[#EFF6FF] px-2.5 py-1 text-[#1E3A8A] ring-1 ring-[#BFDBFE]"
            >
              Exposición orientativa:{" "}
              <strong className="text-[#162C4E]">{equity_exposure_guide.band}</strong>
            </span>
          )}
          <span className="rounded-lg bg-[#F8FAFC] px-2.5 py-1 ring-1 ring-[#E2E8F0]">
            Persistencia:{" "}
            <strong className="text-[#111827]">
              {consecutive_days_in_regime}{" "}
              {consecutive_days_in_regime === 1 ? "sesión" : "sesiones"}
            </strong>
          </span>
          <span className="rounded-lg bg-[#F8FAFC] px-2.5 py-1 ring-1 ring-[#E2E8F0]">
            5D: <strong className="text-[#111827]">{formatSigned(score_5d_delta, "", 1)}</strong> · 1M:{" "}
            <strong className="text-[#111827]">{formatSigned(score_1m_delta, "", 1)}</strong>
          </span>
        </div>
      </div>

      {/* Aviso de Freno Monetario / Estanflación (hermano de Sahm) */}
      {monetary_headwind.active && (
        <div className="mt-3.5 flex items-start gap-2.5 rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#991B1B]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" />
          <div>
            <span className="font-bold">{monetary_headwind.label}: </span>
            <span>{monetary_headwind.reason}</span>
          </div>
        </div>
      )}

      {/* Barra visual de proximidad a umbrales */}
      <div className="mt-4 rounded-xl border border-[#EDF0F3] bg-[#FAFBFD] px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11.5px]">
          <span className="font-semibold text-[#111827]">
            Radar de proximidad a zonas de acción
          </span>
          <span className="font-medium text-[#4B5563] tabular-nums">
            {proximity.next_watch}
          </span>
        </div>

        <div className="relative mt-3 mb-2 h-2.5 w-full overflow-hidden rounded-full bg-[#E5E7EB]">
          {/* Zona verde Capitulación */}
          <div
            className="absolute inset-y-0 left-0 bg-[#16A34A]/25"
            style={{ width: `${capMax}%` }}
          />
          {/* Zona roja Euforia */}
          <div
            className="absolute inset-y-0 right-0 bg-[#DC2626]/25"
            style={{ width: `${100 - euphMin}%` }}
          />
          {/* Líneas de umbral */}
          <div
            className="absolute inset-y-0 w-0.5 bg-[#15803D]"
            style={{ left: `${capMax}%` }}
          />
          <div
            className="absolute inset-y-0 w-0.5 bg-[#B91C1C]"
            style={{ left: `${euphMin}%` }}
          />
          {/* Posición actual */}
          <div
            className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-[#111827] shadow-xs"
            style={{ left: `${clampedScore}%` }}
            title={`Score actual: ${score.toFixed(1)} / 100`}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-[11px] text-[#64748B] tabular-nums">
          <span>
            <strong className="text-[#15803D]">Capitulación (&lt;{capMax}):</strong>{" "}
            {proximity.to_capitulation_pts === 0
              ? "ACTIVA"
              : `a ${proximity.to_capitulation_pts.toFixed(1)} pts`}
          </span>
          {proximity.hy_to_alert_bp !== null && (
            <span>
              <strong className="text-[#334155]">Crédito HY (&gt;{proximity.hy_alert_threshold_bp.toFixed(0)} pb):</strong>{" "}
              {proximity.hy_to_alert_bp === 0
                ? "ACTIVA"
                : `a ${proximity.hy_to_alert_bp.toFixed(0)} pb`}
            </span>
          )}
          <span>
            <strong className="text-[#334155]">Alerta Tech:</strong>{" "}
            {proximity.ew_conditions_met}/{proximity.ew_required} mín.
          </span>
          <span>
            <strong className="text-[#B91C1C]">Euforia (≥{euphMin}):</strong>{" "}
            {proximity.to_euphoria_pts === 0
              ? "ACTIVA"
              : `a ${proximity.to_euphoria_pts.toFixed(1)} pts`}
          </span>
        </div>
      </div>

      {/* Checklist accionable por tramos */}
      <div className="mt-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h3 className="text-[12px] font-bold tracking-wide text-[#111827] uppercase">
            {tranche_plan.title}
          </h3>
          <span className="text-[11px] text-[#6B7280]">
            Checklist objetivo de ejecución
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
                  ? "border-[#FECACA] bg-[#FEF2F2]/80 text-[#7F1D1D]"
                  : "border-[#BBF7D0] bg-[#ECFDF5]/80 text-[#14532D]"
                : tranche_plan.mode === "sell"
                ? "border-[#FDE68A] bg-[#FFFBEB]/85 text-[#78350F]"
                : "border-[#BFDBFE] bg-[#EFF6FF]/70 text-[#1E3A8A]";

            return (
              <div
                key={step.id}
                className={`flex items-start gap-2 rounded-xl border px-3 py-2.5 text-xs ${
                  step.met ? metTone : "border-[#EDF0F3] bg-[#FAFBFD] text-[#4B5563]"
                }`}
              >
                {step.met ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#CBD5E1]" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">{step.title}</div>
                  <div className="mt-0.5 text-[11px] leading-snug opacity-85">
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

      {/* Panel de Canarios de Techo (qué se agrieta primero antes de caer QQQ) */}
      {top_canaries && top_canaries.relevant && (
        <div
          id="top-canaries-panel"
          className="mt-4 rounded-xl border border-[#FDE68A] bg-[#FFFBEB]/55 p-3.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-[#78350F] uppercase">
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
            <span className="text-[11px] text-[#78350F]/80">
              Grietas tempranas bajo la superficie (semis, crédito basura, volatilidad, amplitud y tipos/liquidez)
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-[#451A03]">
            {top_canaries.summary}
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {top_canaries.items.map((item) => (
              <div
                key={item.id}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                  item.active
                    ? "border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]"
                    : "border-[#E2E8F0] bg-white text-[#475569]"
                }`}
              >
                {item.active ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#DC2626]" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#CBD5E1]" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">{item.label}</div>
                  <div className="mt-0.5 font-mono text-[10px] opacity-85 tabular-nums">
                    {item.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Checklist espejo de Confirmación de Giro de Techo (evitar vender demasiado pronto en inercia) */}
      {top_confirmation && top_confirmation.relevant && (
        <div
          id="top-confirmation-panel"
          className="mt-4 rounded-xl border border-[#FECACA] bg-[#FEF2F2]/45 p-3.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-[#991B1B] uppercase">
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
            <span className="text-[11px] text-[#7F1D1D]/80">
              Espejo del checklist de suelo: distingue euforia con inercia de un techo rompiéndose
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-[#450A0A]">
            {top_confirmation.summary}
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {top_confirmation.checks.map((chk) => (
              <div
                key={chk.id}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                  chk.met
                    ? "border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]"
                    : "border-[#E2E8F0] bg-white text-[#475569]"
                }`}
              >
                {chk.met ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#DC2626]" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#CBD5E1]" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">{chk.label}</div>
                  <div className="mt-0.5 font-mono text-[10.5px] opacity-85 tabular-nums">
                    {chk.reading}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Checklist de Confirmación de Suelo (visible en Miedo / Capitulación / Crédito) */}
      {bottom_confirmation && bottom_confirmation.relevant && (
        <div
          id="bottom-confirmation-panel"
          className="mt-4 rounded-xl border border-[#DCE4EE] bg-[#F8FAFD] p-3.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11.5px] font-bold tracking-wide text-[#162C4E] uppercase">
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
            <span className="text-[11px] text-[#64748B]">
              Señal práctica para no atrapar cuchillos cayendo
            </span>
          </div>
          <p className="mt-1.5 text-[12px] leading-snug text-[#334155]">
            {bottom_confirmation.summary}
          </p>
          <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {bottom_confirmation.checks.map((chk) => (
              <div
                key={chk.id}
                className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 text-[11.5px] ${
                  chk.met
                    ? "border-[#BBF7D0] bg-[#ECFDF5] text-[#14532D]"
                    : "border-[#E2E8F0] bg-white text-[#475569]"
                }`}
              >
                {chk.met ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#16A34A]" />
                ) : (
                  <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#CBD5E1]" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold leading-snug">{chk.label}</div>
                  <div className="mt-0.5 font-mono text-[10.5px] opacity-85 tabular-nums">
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
        <div className="mt-4 rounded-xl border border-[#EDF0F3] bg-white px-3.5 py-3">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] font-bold tracking-wide text-[#1E293B] uppercase">
              Niveles Tácticos de Referencia (QQQ · SMH)
            </span>
            <span className="text-[11px] text-[#64748B]">
              Guía para órdenes limitadas escalonadas (compra en soporte / recorte en extensión)
            </span>
          </div>
          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
            {key_levels.map((lv) => (
              <div
                key={lv.ticker}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#F8FAFC] px-3 py-2 text-[11.5px] tabular-nums"
              >
                <div>
                  <span className="font-bold text-[#111827]">{lv.ticker}</span>{" "}
                  <span className="font-bold text-[#1E3A8A]">${lv.price.toFixed(2)}</span>
                  <span className="ml-1.5 text-[10.5px] text-[#64748B]">
                    ({formatSigned(lv.dist_sma200_pct, "%", 1)} vs SMA200 · {formatSigned(lv.drawdown_52w_pct, "%", 1)} máx. 52s)
                  </span>
                </div>
                <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-[#475569]">
                  {lv.deep_buy_zone !== null && (
                    <span className="text-[#15803D]">
                      <strong>−20% máx.:</strong> ${lv.deep_buy_zone.toFixed(0)}
                      {lv.price <= lv.deep_buy_zone && (
                        <span className="ml-1 rounded bg-[#DCFCE7] px-1 py-0.5 text-[9.5px] font-bold">en zona</span>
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
                    <span className="text-[#B45309]">
                      <strong>Recorte:</strong> ${lv.trim_zone.toFixed(0)}
                      {lv.price >= lv.trim_zone && (
                        <span className="ml-1 rounded bg-[#FEF3C7] px-1 py-0.5 text-[9.5px] font-bold">en zona</span>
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
