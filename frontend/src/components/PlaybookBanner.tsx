"use client";

import { AlertTriangle, CheckCircle2, Circle, Flame, Landmark, ShieldAlert, TrendingUp } from "lucide-react";
import { BofAGauge } from "@/components/BofAGauge";
import { formatSigned } from "@/lib/api";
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
    badge: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
    accent: "bg-[#DC2626]",
    scoreColor: "text-[#B91C1C]",
    barBg: "bg-[#FEF2F2]/60 border-[#FECACA]",
  },
  amber: {
    badge: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
    accent: "bg-[#D97706]",
    scoreColor: "text-[#B45309]",
    barBg: "bg-[#FFFBEB]/60 border-[#FDE68A]",
  },
  slate: {
    badge: "bg-[#F3F4F6] text-[#374151] border-[#E5E7EB]",
    accent: "bg-[#4B5563]",
    scoreColor: "text-[#111827]",
    barBg: "bg-[#F8F9FA] border-[#E5E7EB]",
  },
  teal: {
    badge: "bg-[#F0FDFA] text-[#0F766E] border-[#99F6E4]",
    accent: "bg-[#0D9488]",
    scoreColor: "text-[#0F766E]",
    barBg: "bg-[#F0FDFA]/60 border-[#99F6E4]",
  },
  green: {
    badge: "bg-[#ECFDF5] text-[#15803D] border-[#BBF7D0]",
    accent: "bg-[#16A34A]",
    scoreColor: "text-[#15803D]",
    barBg: "bg-[#ECFDF5]/70 border-[#BBF7D0]",
  },
};

function sentimentPillClasses(tone?: string): string {
  switch (tone) {
    case "green":
      return "bg-[#ECFDF5] text-[#15803D] border-[#BBF7D0]";
    case "teal":
      return "bg-[#F0FDFA] text-[#0F766E] border-[#99F6E4]";
    case "amber":
      return "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]";
    case "red":
      return "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]";
    default:
      return "bg-[#F3F4F6] text-[#374151] border-[#E5E7EB]";
  }
}

export function PlaybookBanner({ summary, euphoria }: PlaybookBannerProps) {
  const {
    growth_macro_score,
    score_1w_delta,
    score_1m_delta,
    macro_subscore,
    macro_weight_pct = 70,
    macro_sentiment,
    market_subscore,
    market_weight_pct = 30,
    market_sentiment,
    macro_market_divergence,
    historical_anchors = [],
    regime,
    early_warning_tech,
    credit_priority_buy,
    credit_priority_triggers = [],
    zone_thresholds,
  } = summary;

  const style = REGIME_STYLES[regime.color] || REGIME_STYLES.slate;
  const capMax = zone_thresholds?.capitulation_max ?? 25;
  const euphMin = zone_thresholds?.euphoria_min ?? 76;
  const hasDivergence =
    macro_market_divergence !== null &&
    macro_market_divergence !== undefined &&
    Math.abs(macro_market_divergence) >= 12;

  return (
    <section
      id="playbook-banner"
      aria-label="MacroCompass Score sobre 100, desglose Macro vs Mercado y Playbook táctico"
      className="rounded-2xl border border-[#E6E8EC] bg-[#FAFBFD] p-5 sm:p-6"
    >
      {/* Fila superior: Velocímetro 0–100 + Score & Sub-Scores Macro/Mercado + Playbook */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-center">
        {/* Columna izquierda: Velocímetro Semicircular 0–100 */}
        <div className="flex flex-col items-center justify-center rounded-xl border border-[#EAECF0] bg-white px-3 py-3.5 lg:col-span-4">
          <div className="mb-1 flex w-full items-center justify-between px-1">
            <span className="text-[10.5px] font-semibold tracking-[0.07em] text-[#6B7280] uppercase">
              Termómetro MacroCompass
            </span>
            <span className="rounded-md bg-[#F3F4F6] px-2 py-0.5 text-[11px] font-bold text-[#111827] tabular-nums">
              {growth_macro_score.toFixed(1)} / 100
            </span>
          </div>
          <BofAGauge
            score={growth_macro_score}
            capMax={capMax}
            euphMin={euphMin}
            anchors={historical_anchors}
          />
          <p className="mt-1.5 text-center text-[10.5px] text-[#6B7280]">
            Hitos históricos del modelo sobre escala 0–100
          </p>
        </div>

        {/* Columna central: Score principal + Desglose paralelo Macro (70%) vs Mercado (30%) */}
        <div className="lg:col-span-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold tracking-[0.08em] text-[#6B7280] uppercase">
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
              className={`text-[44px] leading-none font-extrabold tracking-[-0.04em] tabular-nums ${style.scoreColor}`}
            >
              {growth_macro_score.toFixed(1)}
            </span>
            <span className="text-base font-medium text-[#9CA3AF] tabular-nums">
              / 100
            </span>
            <div className="ml-auto flex items-center gap-2.5 text-xs text-[#6B7280] tabular-nums">
              <span title="Cambio frente a hace 1 semana">1S: {formatSigned(score_1w_delta, "", 1)}</span>
              <span title="Cambio frente a hace 1 mes">1M: {formatSigned(score_1m_delta, "", 1)}</span>
            </div>
          </div>

          <p className="mt-1 text-[11px] text-[#6B7280]">
            0 = capitulación / oportunidad · 50 = neutral · 100 = euforia / recorte
          </p>

          {/* Dos sub-scores independientes: Macro (70%) vs Mercado (30%) */}
          <div className="mt-3.5 grid grid-cols-2 gap-2.5">
            <div
              id="subscore-macro"
              className="rounded-xl border border-[#DBEAFE] bg-white p-3"
            >
              <div className="flex items-center justify-between gap-1 text-[10.5px] font-bold tracking-wide text-[#1E40AF] uppercase">
                <span className="inline-flex items-center gap-1">
                  <Landmark className="h-3 w-3" />
                  Macro
                </span>
                <span className="tabular-nums">{macro_weight_pct}%</span>
              </div>
              <div className="mt-1.5 flex items-baseline justify-between gap-1">
                <span className="text-[22px] leading-none font-extrabold text-[#111827] tabular-nums">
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
              <div className="mt-1 text-[10px] text-[#6B7280]">
                Liquidez, tipos, ciclo, inflación y crédito
              </div>
            </div>

            <div
              id="subscore-market"
              className="rounded-xl border border-[#E5E7EB] bg-white p-3"
            >
              <div className="flex items-start justify-between gap-1 text-[9.5px] leading-tight font-bold tracking-wide text-[#374151] uppercase">
                <span className="inline-flex items-start gap-1">
                  <TrendingUp className="mt-0.5 h-3 w-3 shrink-0" />
                  <span>Mercado &amp; Posicionamiento</span>
                </span>
                <span className="shrink-0 tabular-nums">{market_weight_pct}%</span>
              </div>
              <div className="mt-1.5 flex items-baseline justify-between gap-1">
                <span className="text-[22px] leading-none font-extrabold text-[#111827] tabular-nums">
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
              <div className="mt-1 text-[10px] text-[#6B7280]">
                Técnicos, amplitud, volatilidad y rotación
              </div>
            </div>
          </div>

          {hasDivergence && macro_market_divergence !== null && macro_market_divergence !== undefined && (
            <div className="mt-2.5 rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-3 py-1.5 text-[11px] font-medium text-[#374151]">
              <strong className="font-semibold text-[#111827]">
                Divergencia {formatSigned(macro_market_divergence, " pts", 1)}:
              </strong>{" "}
              {macro_market_divergence < 0
                ? "el mercado descuenta más miedo que los datos macro."
                : "el mercado cotiza más optimista que el fondo macro."}
            </div>
          )}
        </div>

        {/* Columna derecha: Playbook táctico accionable */}
        <div className="lg:col-span-4">
          <div className={`rounded-xl border p-4 sm:p-5 ${style.barBg}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-semibold tracking-[0.08em] text-[#4B5563] uppercase">
                Guía táctica activa
              </span>
            </div>
            <p
              id="playbook-text"
              className="mt-2 text-[14.5px] leading-relaxed font-semibold text-[#111827]"
            >
              {regime.playbook}
            </p>
            {(regime.sahm_caution || credit_priority_buy) && (
              <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-black/5 pt-2.5">
                {regime.sahm_caution && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-[#FEF2F2] px-2.5 py-0.5 text-[11px] font-semibold text-[#B91C1C]">
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Regla de Sahm ≥ 0.50: espaciar compras varias semanas
                  </span>
                )}
                {credit_priority_buy && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-0.5 text-[11px] font-semibold text-[#15803D]">
                    🟢 Estrés Crédito:{" "}
                    {credit_priority_triggers.length > 0
                      ? credit_priority_triggers.join(" · ")
                      : "HY / BBB / CCC / STLFSI4"}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Franja inferior: Alerta táctica — Alerta Temprana Tech (3 de 4 + filtro de régimen) */}
      <div
        id="early-warning-panel"
        className={`mt-5 rounded-xl border p-4 transition-colors ${
          early_warning_tech.active
            ? "border-[#FCD34D] bg-[#FFFBEB]"
            : "border-[#E6E8EC] bg-white"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            {early_warning_tech.active ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#D97706] px-3 py-1 text-xs font-bold text-white">
                <AlertTriangle className="h-3.5 w-3.5" />
                {early_warning_tech.badge_label}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F3F4F6] px-2.5 py-0.5 text-xs font-semibold text-[#374151]">
                Alerta Temprana Tech (Aviso táctico)
              </span>
            )}
            <span
              className={`text-xs font-medium tabular-nums ${
                early_warning_tech.active ? "text-[#92400E]" : "text-[#6B7280]"
              }`}
            >
              {early_warning_tech.conditions_met} de 4 condiciones activas (dispara con ≥{" "}
              {early_warning_tech.required})
              {early_warning_tech.min_score !== undefined &&
                early_warning_tech.conditions_met >= early_warning_tech.required &&
                early_warning_tech.regime_gate_met === false &&
                " · filtrada por régimen"}
            </span>
          </div>

          <span className="text-[11px] text-[#6B7280] tabular-nums">
            Requiere Score ≥ {early_warning_tech.min_score ?? 72} y Macro ≥{" "}
            {early_warning_tech.min_macro_score ?? 68} · Separada de Euforia roja
          </span>
        </div>

        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {early_warning_tech.conditions.map((cond) => (
            <div
              key={cond.id}
              className={`flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${
                cond.met
                  ? "border-[#FDE68A] bg-[#FFFBEB]/80 text-[#78350F]"
                  : "border-[#EDF0F3] bg-[#FAFBFD] text-[#4B5563]"
              }`}
            >
              {cond.met ? (
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#D97706]" />
              ) : (
                <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#CBD5E1]" />
              )}
              <div className="min-w-0">
                <div className="font-semibold leading-snug">{cond.label}</div>
                <div className="mt-0.5 text-[11px] opacity-85 tabular-nums">
                  {cond.reading}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Aviso de «Trampa Goldilocks»: Mercado en euforia enmascarado por Macro templado */}
      {summary.tactical_radar?.goldilocks_trap?.active && (
        <div
          id="goldilocks-trap-banner"
          className={`mt-3 rounded-xl border px-4 py-3 text-xs ${
            summary.tactical_radar.goldilocks_trap.severity === "high"
              ? "border-[#FCA5A5] bg-[#FEF2F2]"
              : "border-[#FDE68A] bg-[#FFFBEB]"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold text-white ${
                  summary.tactical_radar.goldilocks_trap.severity === "high"
                    ? "bg-[#DC2626]"
                    : "bg-[#D97706]"
                }`}
              >
                <AlertTriangle className="h-3 w-3" />
                {summary.tactical_radar.goldilocks_trap.label}
              </span>
              {summary.tactical_radar.goldilocks_trap.market_subscore !== null &&
                summary.tactical_radar.goldilocks_trap.macro_subscore !== null && (
                  <span className="font-semibold text-[#78350F] tabular-nums">
                    Mercado {summary.tactical_radar.goldilocks_trap.market_subscore.toFixed(1)} vs Macro{" "}
                    {summary.tactical_radar.goldilocks_trap.macro_subscore.toFixed(1)}
                    {summary.tactical_radar.goldilocks_trap.divergence_pts !== null
                      ? ` (${formatSigned(summary.tactical_radar.goldilocks_trap.divergence_pts, " pts", 1)})`
                      : ""}
                  </span>
                )}
            </div>
            <a
              href="#section-3-euphoria"
              className="font-bold text-[#9A3412] hover:underline"
            >
              Revisar escalera en Sección 3 →
            </a>
          </div>
          <p className="mt-1.5 leading-snug text-[#451A03]">
            {summary.tactical_radar.goldilocks_trap.summary}{" "}
            <strong>{summary.tactical_radar.goldilocks_trap.action}</strong>
          </p>
        </div>
      )}

      {/* Franja ejecutiva de Riesgo de Techo y Escalera Euforia (Sección 3) */}
      {euphoria && (
        <div
          id="euphoria-overview-strip"
          className="mt-3 flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-[#DDD6FE] bg-gradient-to-r from-[#FAF5FF] to-white px-4 py-2.5 text-xs"
        >
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#6D28D9] px-2.5 py-0.5 text-[11px] font-bold text-white tabular-nums">
              <Flame className="h-3 w-3" />
              Top Risk Tech:{" "}
              {euphoria.top_risk?.score !== null && euphoria.top_risk?.score !== undefined
                ? `${euphoria.top_risk.score.toFixed(0)}/100 · ${euphoria.top_risk.level_label}`
                : "N/D"}
            </span>
            {((euphoria.summary.trim_count ?? 0) > 0 ||
              ((euphoria.summary.counts.trim1 ?? 0) +
                (euphoria.summary.counts.trim2 ?? 0) +
                (euphoria.summary.counts.sell ?? 0)) >
                0) && (
              <span className="rounded-full border border-[#FECACA] bg-[#FEF2F2] px-2 py-0.5 text-[11px] font-bold text-[#991B1B] tabular-nums">
                {euphoria.summary.trim_count ??
                  (euphoria.summary.counts.trim1 ?? 0) +
                    (euphoria.summary.counts.trim2 ?? 0) +
                    (euphoria.summary.counts.sell ?? 0)}{" "}
                en recorte/venta
              </span>
            )}
            {(euphoria.summary.armed_count ?? 0) > 0 && (
              <span className="rounded-full border border-[#FED7AA] bg-[#FFF7ED] px-2 py-0.5 text-[11px] font-bold text-[#9A3412] tabular-nums">
                🎯 {euphoria.summary.armed_count} venta armada
              </span>
            )}
            {(euphoria.summary.rebuy_count ?? euphoria.summary.counts.rebuy ?? 0) > 0 && (
              <span className="rounded-full border border-[#BBF7D0] bg-[#ECFDF5] px-2 py-0.5 text-[11px] font-bold text-[#15803D] tabular-nums">
                {euphoria.summary.rebuy_count ?? euphoria.summary.counts.rebuy} en zona recompra
              </span>
            )}
            {(euphoria.top_risk?.macro_brakes_active ?? 0) > 0 && (
              <span className="rounded-full border border-[#E5E7EB] bg-[#F8FAFC] px-2 py-0.5 text-[11px] font-semibold text-[#475569] tabular-nums">
                Frenos macro {euphoria.top_risk?.macro_brakes_active}/{euphoria.top_risk?.macro_brakes_total ?? 4}
              </span>
            )}
            <span className="text-[11.5px] text-[#334155]">{euphoria.summary.headline}</span>
          </div>
          <a
            href="#section-3-euphoria"
            className="shrink-0 font-bold text-[#6D28D9] hover:text-[#4C1D95] hover:underline"
          >
            Ver detalle en Sección 3 →
          </a>
        </div>
      )}
    </section>
  );
}
