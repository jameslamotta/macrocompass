"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { CollapsibleLegend } from "@/components/CollapsibleLegend";
import { CollapsibleSection } from "@/components/CollapsibleSection";
import { ConceptText } from "@/components/ConceptText";
import { EuphoriaAssetDetail, LEVEL_STYLES } from "@/components/EuphoriaAssetDetail";
import { InfoTooltip } from "@/components/InfoTooltip";
import { TopRiskPanel } from "@/components/TopRiskPanel";
import { formatDateES, formatSigned } from "@/lib/api";
import { CONCEPTS } from "@/lib/concepts";
import type { EuphoriaAsset, EuphoriaPayload } from "@/lib/types";

type Tab = "mag7" | "semis" | "all";

const TABS: Array<{ id: Tab; label: string }> = [
  { id: "mag7", label: "Big Tech" },
  { id: "semis", label: "Semiconductores" },
  { id: "all", label: "Todos" },
];

function heat(score: number | null): string {
  if (score === null) {
    return "bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500";
  }
  if (score >= 90) {
    return "bg-red-200 text-red-950 dark:bg-red-900/75 dark:text-red-100";
  }
  if (score >= 85) {
    return "bg-orange-200 text-orange-950 dark:bg-orange-900/75 dark:text-orange-100";
  }
  if (score >= 75) {
    return "bg-amber-200 text-amber-950 dark:bg-amber-900/70 dark:text-amber-100";
  }
  if (score >= 65) {
    return "bg-teal-100 text-teal-900 dark:bg-teal-900/70 dark:text-teal-100";
  }
  if (score <= 22) {
    return "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/70 dark:text-emerald-100";
  }
  return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";
}

interface Props {
  data: EuphoriaPayload | null;
  isOpen?: boolean;
  onToggle?: () => void;
}

export function EuphoriaSellPanel({ data, isOpen, onToggle }: Props) {
  const [internalOpen, setInternalOpen] = useState(false);
  const [ladderOpen, setLadderOpen] = useState(false);
  const [tab, setTab] = useState<Tab>("mag7");
  const [selected, setSelected] = useState<string | null>(null);

  const expanded = isOpen ?? internalOpen;
  const handleToggle = onToggle ?? (() => setInternalOpen((prev) => !prev));

  const rows: EuphoriaAsset[] = useMemo(() => {
    if (!data) return [];
    if (tab === "all") return data.assets;
    return data.assets.filter((a) => a.baskets.includes(tab));
  }, [data, tab]);

  if (!data || data.assets.length === 0) return null;

  const individualStockCount = data.assets.filter(
    (a) => !["MAG7", "SMH", "SOXX"].includes(a.ticker)
  ).length;

  const current =
    data.assets.find((a) => a.ticker === selected) ??
    [...rows].sort((a, b) => (b.euphoria_score ?? -1) - (a.euphoria_score ?? -1))[0] ??
    data.assets[0];

  const ctx = data.macro_context;
  const counts = data.summary.counts;
  const sellCount = (counts.trim1 ?? 0) + (counts.trim2 ?? 0) + (counts.sell ?? 0);
  const rebuyCount = counts.rebuy ?? 0;
  const armedCount = data.summary.armed_count ?? 0;
  const tr = data.top_risk;
  const trBadgeTone =
    tr?.level_tone === "red"
      ? "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
      : tr?.level_tone === "amber"
      ? "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300"
      : tr?.level_tone === "teal"
      ? "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-800/70 dark:bg-teal-950/60 dark:text-teal-300"
      : "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200";

  const activeLevelPills = [
    ...(rebuyCount > 0
      ? [{ key: "rebuy", label: "Zona recompra", count: rebuyCount, badge: LEVEL_STYLES.rebuy.badge }]
      : []),
    ...data.ladder
      .filter((lv) => (counts[lv.key] ?? 0) > 0)
      .map((lv) => ({
        key: lv.key,
        label: lv.label,
        count: counts[lv.key] ?? 0,
        badge: (LEVEL_STYLES[lv.key] ?? LEVEL_STYLES.hold).badge,
      })),
  ];

  return (
    <CollapsibleSection
      id="section-3-euphoria"
      toggleId="toggle-section-3"
      contentId="section-3-content"
      sectionNumber={3}
      eyebrow="Sección 3 · Gestión Táctica Tech"
      title="Venta en Euforia y Zona de Recompra · Big Tech y Semiconductores"
      description={`Riesgo de techo tecnológico, mapa de calor y niveles de recorte o recompra (núcleo ${data.core_pct}%).`}
      isOpen={expanded}
      onToggle={handleToggle}
      badges={
        <>
          {tr && tr.score !== null && (
            <InfoTooltip
              as="span"
              title={CONCEPTS.top_risk.title}
              content={CONCEPTS.top_risk.short}
              ariaLabel={`${CONCEPTS.top_risk.title} ${CONCEPTS.top_risk.oneLiner}`}
              className={`inline-flex cursor-help items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-bold tabular-nums transition ${trBadgeTone}`}
            >
              <span>
                Top Risk {tr.score.toFixed(0)}/100 · {tr.level_label}
              </span>
              <Info className="h-3 w-3 shrink-0 opacity-75" />
            </InfoTooltip>
          )}
          {sellCount > 0 ? (
            <span className="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-bold text-red-700 tabular-nums dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300">
              {sellCount} en recorte/venta
            </span>
          ) : rebuyCount > 0 ? (
            <span className="rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-bold text-emerald-700 tabular-nums dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300">
              {rebuyCount} en recompra
            </span>
          ) : null}
          {armedCount > 0 && (
            <span className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800 tabular-nums dark:border-amber-800/70 dark:bg-amber-950/60 dark:text-amber-300">
              {armedCount} venta armada
            </span>
          )}
        </>
      }
    >
      <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900">
        {/* Titular y contexto inmediato */}
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/50">
            <div className="text-[10.5px] font-bold text-slate-500 uppercase dark:text-slate-400">
              Lectura de hoy {data.as_of_date ? `· ${formatDateES(data.as_of_date)}` : ""}
            </div>
            <p className="mt-1 text-[13px] font-semibold leading-snug text-slate-900 dark:text-slate-100">
              <ConceptText text={data.summary.headline} excludeIds={["hike_wall"]} />
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {activeLevelPills.length > 0 ? (
                activeLevelPills.map((item) => (
                  <span
                    key={item.key}
                    className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold tabular-nums ${item.badge}`}
                  >
                    {item.label}: {item.count}
                  </span>
                ))
              ) : (
                <span
                  className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${LEVEL_STYLES.hold.badge}`}
                >
                  Mantener: 0
                </span>
              )}
            </div>
            {sellCount > 0 &&
              ctx.growth_macro_score != null &&
              ctx.growth_macro_score < 76 && (
                <div
                  id="euphoria-sell-off-zone-disclaimer"
                  className="mt-2 flex items-start gap-1.5 rounded-lg border border-slate-200/90 bg-white/85 px-2.5 py-1.5 text-[11px] leading-snug text-slate-700 dark:border-slate-700/80 dark:bg-slate-900/80 dark:text-slate-200"
                >
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
                  <span>
                    Aviso: el score global ({ctx.growth_macro_score.toFixed(1)}) está fuera de Euforia (≥76);
                    estos recortes responden a sobreextensión individual del activo.
                  </span>
                </div>
              )}
            {sellCount === 0 &&
              rebuyCount > 0 &&
              ctx.growth_macro_score != null &&
              ctx.growth_macro_score >= 25 && (
                <div
                  id="euphoria-rebuy-off-zone-disclaimer"
                  className="mt-2 flex items-start gap-1.5 rounded-lg border border-slate-200/90 bg-white/85 px-2.5 py-1.5 text-[11px] leading-snug text-slate-700 dark:border-slate-700/80 dark:bg-slate-900/80 dark:text-slate-200"
                >
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
                  <span>
                    Aviso: el score global ({ctx.growth_macro_score.toFixed(1)}) no está en Capitulación (&lt;25);
                    la zona de recompra refleja castigo individual del activo.
                  </span>
                </div>
              )}
          </div>

          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 px-3.5 py-3 dark:border-slate-800 dark:bg-slate-950/50">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[10.5px] font-bold text-slate-500 uppercase dark:text-slate-400">
                Contexto de mercado (15% del Score)
              </span>
              <span className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-bold tabular-nums text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100">
                {ctx.context_score ?? "N/D"} / 100
              </span>
            </div>
            <p className="mt-1 text-[12px] leading-snug text-slate-600 dark:text-slate-300">
              <ConceptText text={ctx.text} excludeIds={["hike_wall"]} />
            </p>
            <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
              <span>Score MacroCompass {ctx.growth_macro_score?.toFixed(1) ?? "N/D"}</span>
              <span>^VXN {ctx.vxn?.toFixed(1) ?? "N/D"}</span>
              <span>QQQE/QQQ 3M {formatSigned(ctx.qqqe_qqq_roc_3m_pct, "%", 1)}</span>
              <span>
                <ConceptText text="Alerta Tech" showIcon />{" "}
                {ctx.tech_alert_active ? "activa" : "inactiva"}
              </span>
            </div>
          </div>
        </div>

        {/* Reglas de la escalera y metodología (desplegable con descripción previa) */}
        <div className="mt-3 rounded-xl border border-slate-200/90 bg-slate-50/50 dark:border-slate-800 dark:bg-slate-950/40">
          <button
            id="euphoria-methodology-toggle"
            type="button"
            onClick={() => setLadderOpen((v) => !v)}
            aria-expanded={ladderOpen}
            className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-2.5 px-4 py-2.5 text-left transition hover:bg-slate-100/70 dark:hover:bg-slate-800/60"
          >
            <div className="min-w-0 flex-1">
              <div className="text-[11.5px] font-bold text-slate-800 dark:text-slate-100">
                Reglas de la escalera de venta ({data.ladder.length} niveles · núcleo {data.core_pct}%)
              </div>
              <p className="mt-0.5 text-[11.5px] text-slate-500 dark:text-slate-400">
                Detalle de los porcentajes de recorte (10% / 15% / 20%), pesos del Euphoria Score, perfiles calibrados y reglas de recompra.
              </p>
            </div>
            <span
              className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                ladderOpen
                  ? "border border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800/70 dark:bg-blue-950/70 dark:text-blue-300"
                  : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              }`}
            >
              {ladderOpen ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Minimizar
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Desplegar
                </>
              )}
            </span>
          </button>

          {ladderOpen && (
            <div className="border-t border-slate-200/80 px-4 py-3.5 dark:border-slate-800">
              <p className="text-[12.5px] leading-relaxed text-slate-600 dark:text-slate-300">
                El <strong className="text-slate-900 dark:text-slate-100">Euphoria Score (0–100)</strong> mide cuánto se ha separado cada líder tecnológico de su tendencia y si la subida es vertical. Combina cinco piezas calibradas sobre 10 años de historia propia (100% causal):{" "}
                <strong>Extensión</strong> sobre SMA200 y SMA50 (34%), <strong>Momento</strong> con RSI semanal 14S y ROC 6M (22%),{" "}
                <strong>Parabolicidad</strong> en tendencia alcista (15%), <strong>Fuerza relativa</strong> vs QQQ/SMH (14%) y{" "}
                <strong>Contexto</strong> macro-tech (15%). La <strong>Venta táctica (+20%)</strong> queda armada durante 30 sesiones hasta confirmar ≥ 3 de 6 señales de giro, y la <strong>Zona de Recompra</strong> detecta líderes lavados (Score ≤ 22 y ≥ 8% bajo SMA200).
              </p>

              <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-5">
                {data.ladder.map((lv) => {
                  const st = LEVEL_STYLES[lv.key] ?? LEVEL_STYLES.hold;
                  return (
                    <div key={lv.key} className={`rounded-xl border px-3 py-2 ${st.badge}`}>
                      <div className="flex flex-col">
                        <span className="text-[12px] font-bold whitespace-nowrap">{lv.label}</span>
                        <span className="text-[10.5px] font-semibold opacity-80">{lv.range}</span>
                      </div>
                      <div className="mt-0.5 text-[11px] font-bold tabular-nums">
                        {lv.sell_pct > 0
                          ? `Vender ${lv.sell_pct}% · acum. ${lv.cum_pct}%`
                          : "Sin ventas"}
                      </div>
                      <div className="mt-0.5 text-[10.5px] leading-snug opacity-90">{lv.action}</div>
                    </div>
                  );
                })}
              </div>

              <p className="mt-2.5 text-[11px] text-slate-500 dark:text-slate-400">
                Porcentajes sobre la posición inicial de cada activo. El núcleo del{" "}
                <strong>{data.core_pct}%</strong> se mantiene siempre. El capital recortado se recompone cuando el precio vuelve a la <strong>SMA200</strong>, toca la <strong>SMA50</strong> con Score &lt; 48 tras un recorte, o el Score MacroCompass cae bajo 30.
              </p>
            </div>
          )}
        </div>

        {/* Top Risk de mercado: señal de techo tecnológico */}
        {data.top_risk && <TopRiskPanel data={data.top_risk} />}

        {/* Pestañas de cesta */}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
          <div
            className="inline-flex rounded-xl border border-slate-200 bg-slate-100/80 p-0.5 dark:border-slate-800 dark:bg-slate-950"
            role="tablist"
            aria-label="Cesta de activos"
          >
            {TABS.map((t) => (
              <button
                key={t.id}
                id={`euphoria-tab-${t.id}`}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => {
                  setTab(t.id);
                  setSelected(null);
                }}
                className={`cursor-pointer rounded-lg px-3 py-1.5 text-[12px] font-semibold transition ${
                  tab === t.id
                    ? "bg-white text-slate-900 shadow-2xs dark:bg-slate-800 dark:text-slate-50"
                    : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                }`}
              >
                {t.label}
                {t.id !== "all" && data.baskets[t.id]?.avg_euphoria != null && (
                  <span className="ml-1.5 text-[10.5px] font-normal text-slate-500 dark:text-slate-400">
                    media {data.baskets[t.id].avg_euphoria?.toFixed(0)}
                  </span>
                )}
              </button>
            ))}
          </div>
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            <span className="sm:hidden">Desliza ↔ · Pulsa una fila para ver detalle</span>
            <span className="hidden sm:inline">
              Pulsa una fila para inspeccionar su gráfico y niveles
            </span>
          </span>
        </div>

        {/* Mapa de calor */}
        <div className="mt-2.5 overflow-x-auto rounded-xl border border-slate-200/80 dark:border-slate-800">
          <table id="euphoria-heatmap" className="w-full min-w-[860px] text-[12px] tabular-nums">
            <thead>
              <tr className="border-b border-slate-200/80 bg-slate-50 text-left text-[10.5px] text-slate-500 uppercase dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
                <th className="sticky left-0 z-10 border-r border-slate-200/70 bg-slate-50 py-2 pr-2 pl-3 sm:border-r-0 dark:border-slate-800 dark:bg-slate-950">
                  Activo
                </th>
                <th className="py-2 pr-2 text-right">Precio</th>
                <th className="py-2 pr-2 text-center">Score</th>
                <th className="py-2 pr-2 text-right">Δ 1M</th>
                <th className="py-2 pr-1 text-center">
                  <InfoTooltip
                    as="button"
                    title="Extensión (34%)"
                    content="Distancia del precio sobre SMA200 (75%) y SMA50 (25%) frente a su histórico de 10 años."
                    className="cursor-help rounded-xs underline decoration-dotted underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
                  >
                    Ext.
                  </InfoTooltip>
                </th>
                <th className="py-2 pr-1 text-center">
                  <InfoTooltip
                    as="button"
                    title="Momento (22%)"
                    content="Madurez del impulso alcista combinando RSI semanal causal 14S (55%) y rentabilidad 6M / ROC 126 (45%)."
                    className="cursor-help rounded-xs underline decoration-dotted underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
                  >
                    Mom.
                  </InfoTooltip>
                </th>
                <th className="py-2 pr-1 text-center">
                  <InfoTooltip
                    as="button"
                    title="Parabolicidad (15%)"
                    content="Aceleración vertical de los últimos 3 meses frente al ritmo anual positivo (solo en tendencia alcista madura)."
                    className="cursor-help rounded-xs underline decoration-dotted underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
                  >
                    Parab.
                  </InfoTooltip>
                </th>
                <th className="py-2 pr-1 text-center">
                  <InfoTooltip
                    as="button"
                    title="Fuerza relativa (14%)"
                    content="Comportamiento del activo frente a su referencia (QQQ en Big Tech, SMH en Semis) respecto a la SMA200 de ese ratio."
                    className="cursor-help rounded-xs underline decoration-dotted underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
                  >
                    F. rel.
                  </InfoTooltip>
                </th>
                <th className="py-2 pr-2 text-center">
                  <InfoTooltip
                    as="button"
                    title="Contexto (15%)"
                    content="Temperatura macro-tech común (Score MacroCompass, complacencia ^VXN, concentración QQQE/QQQ y ciclo semis IPG3344S)."
                    className="cursor-help rounded-xs underline decoration-dotted underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
                  >
                    Ctx.
                  </InfoTooltip>
                </th>
                <th className="py-2 pr-2">Nivel</th>
                <th className="py-2 pr-3">Acción</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {rows.map((a) => {
                const isSel = current?.ticker === a.ticker;
                const st = LEVEL_STYLES[a.level ?? "hold"] ?? LEVEL_STYLES.hold;
                const lv = data.ladder.find((l) => l.key === a.level);
                const pth = a.asset_profile?.thresholds;
                return (
                  <tr
                    key={a.ticker}
                    id={`euphoria-row-${a.ticker}`}
                    onClick={() => setSelected(a.ticker)}
                    className={`group cursor-pointer transition hover:bg-slate-50 dark:hover:bg-slate-800/50 ${
                      isSel
                        ? "bg-blue-50/75 ring-1 ring-inset ring-blue-300 dark:bg-blue-950/40 dark:ring-blue-700/70"
                        : ""
                    }`}
                  >
                    <td
                      className={`sticky left-0 z-10 border-r border-slate-100 py-2 pr-2 pl-3 sm:border-r-0 dark:border-slate-800 ${
                        isSel
                          ? "bg-blue-50 dark:bg-slate-800"
                          : "bg-white group-hover:bg-slate-50 dark:bg-slate-900 dark:group-hover:bg-slate-800"
                      }`}
                    >
                      <div className="flex items-center gap-1.5">
                        <span className="font-bold text-slate-900 dark:text-slate-100">
                          {a.ticker}
                        </span>
                        {a.asset_profile && pth && (
                          <span className="hidden rounded border border-slate-200 bg-slate-100 px-1.5 py-0.2 text-[9.5px] font-semibold text-slate-600 sm:inline-block dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                            {a.asset_profile.label} {pth.trim1.toFixed(0)}/{pth.trim2.toFixed(0)}/
                            {pth.sell.toFixed(0)}
                          </span>
                        )}
                      </div>
                      <div className="max-w-[88px] truncate text-[10.5px] text-slate-500 sm:max-w-none dark:text-slate-400">
                        {a.name}
                      </div>
                    </td>
                    <td className="py-2 pr-2 text-right text-slate-700 dark:text-slate-200">
                      {a.price !== null ? `$${a.price.toFixed(2)}` : "N/D"}
                    </td>
                    <td className="py-2 pr-2 text-center">
                      <span
                        className={`inline-block min-w-[44px] rounded-md px-1.5 py-0.5 font-extrabold ${heat(
                          a.euphoria_score
                        )}`}
                      >
                        {a.euphoria_score !== null ? a.euphoria_score.toFixed(0) : "N/D"}
                      </span>
                    </td>
                    <td className="py-2 pr-2 text-right text-slate-600 dark:text-slate-300">
                      {formatSigned(a.euphoria_1m_delta, "", 1)}
                    </td>
                    {a.components.map((c) => (
                      <td key={c.key} className="py-2 pr-1 text-center">
                        <InfoTooltip
                          as="span"
                          title={`${a.ticker} · ${c.label} (${Math.round(c.weight * 100)}%)`}
                          content={`${c.score !== null ? `${c.score.toFixed(0)}/100 · ` : ""}${c.reading}`}
                          className="inline-block"
                        >
                          <span
                            className={`inline-block min-w-[34px] rounded px-1 py-0.5 text-[11px] font-semibold ${heat(
                              c.score
                            )}`}
                          >
                            {c.score !== null ? c.score.toFixed(0) : "–"}
                          </span>
                        </InfoTooltip>
                      </td>
                    ))}
                    <td className="py-2 pr-2">
                      <span
                        className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${st.badge}`}
                      >
                        {a.level_label}
                      </span>
                      {a.armed ? (
                        <div className="mt-0.5 text-[10px] font-semibold text-red-700 dark:text-red-400">
                          Armada ({a.confirmation.count ?? 0}/{a.confirmation.needed ?? 3} señ.)
                        </div>
                      ) : a.holding_rocket ? (
                        <div className="mt-0.5 text-[10px] font-semibold text-blue-700 dark:text-blue-400">
                          Inercia sin grietas
                        </div>
                      ) : a.missing_confirmation ? (
                        <div className="mt-0.5 text-[10px] text-red-700 dark:text-red-400">
                          falta confirmación
                        </div>
                      ) : null}
                    </td>
                    <td className="py-2 pr-3 text-[11px] text-slate-600 dark:text-slate-300">
                      {a.level === "rebuy" ? (
                        <span className="font-semibold text-emerald-700 dark:text-emerald-400">
                          Recompra escalonada
                        </span>
                      ) : lv && lv.sell_pct > 0 ? (
                        `Vender ${lv.sell_pct}% (acum. ${lv.cum_pct}%)`
                      ) : a.level === "watch" ? (
                        a.holding_rocket ? "Dejar correr (stop ceñido)" : "Preparar órdenes"
                      ) : (
                        "Mantener"
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {current && (
          <EuphoriaAssetDetail key={current.ticker} asset={current} corePct={data.core_pct} />
        )}

        {/* Glosario (minimizado por defecto con descripción visible) */}
        <div className="mt-4">
          <CollapsibleLegend
            id="legend-euphoria"
            title="Glosario de señales, perfiles y términos"
            description="Explicación de las 5 piezas del Score, perfiles por activo, Stop Chandelier, Top Risk y frenos macro."
            count={22}
            className=""
          >
            <dl className="space-y-1.5 text-[11.5px] leading-snug text-slate-600 dark:text-slate-300">
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Ext. (Extensión · 34%):</dt> <dd className="inline">cuánto se ha separado el precio de su tendencia — 75% distancia a la SMA200 y 25% a la SMA50 — comparado con los últimos 10 años del propio activo.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Mom. (Momento · 22%):</dt> <dd className="inline">fuerza y madurez del impulso alcista combinando RSI semanal causal de 14 semanas (55%) y rentabilidad de 6 meses / ROC 126 (45%).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Parab. (Parabolicidad · 15%):</dt> <dd className="inline">aceleración vertical: mide si los últimos 3 meses suben mucho más rápido que el ritmo medio anual positivo (solo penaliza en tendencia alcista madura).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">F. rel. (Fuerza relativa · 14%):</dt> <dd className="inline">comportamiento del activo frente a su referencia (QQQ en Big Tech, SMH en Semis) medido frente a la SMA200 de ese ratio.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Ctx. (Contexto · 15%):</dt> <dd className="inline">temperatura macro-tech compartida por toda la tabla: Score MacroCompass, complacencia (^VXN), concentración (QQQE/QQQ) y ciclo industrial de semis (IPG3344S).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Big Tech (MAG7):</dt> <dd className="inline">cesta seguida: NVIDIA (NVDA), Alphabet (GOOGL), Amazon (AMZN), Meta (META), Tesla (TSLA), Nebius (NBIS), Brookfield (BN), Tempus AI (TEM), Lemonade (LMND) y Coinbase (COIN).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Semiconductores:</dt> <dd className="inline">ETFs SMH y SOXX junto a NVDA, TSMC (TSM), AMD, ASML, Micron (MU) y Marvell (MRVL).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Perfiles de activo:</dt> <dd className="inline">umbrales R1/R2/Venta calibrados con percentiles propios (10A causales): Cesta/ETF (MAG7, SMH, SOXX) exige cuantiles más altos para no sobreoperar; Alto beta (NVDA, MU, MRVL, AMD, TSLA, NBIS, TEM, LMND, COIN) y Megacap (GOOGL, AMZN, META, TSM, ASML, BN) se adaptan a su distribución histórica.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Venta táctica armada (30 ses.):</dt> <dd className="inline">cuando un activo toca su umbral de Venta táctica queda armado durante 30 sesiones; si dentro de esa ventana se activan ≥ 3 de 6 señales de giro, dispara el tramo del +20% aunque el Score ya haya empezado a enfriarse.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Inercia vertical sin grietas:</dt> <dd className="inline">si el Score sube en línea recta con 0/6 señales de techo y sin puerta macro activa, difiere el recorte hasta la primera pérdida de impulso (≥ 2,5 pts desde el pico de 20 sesiones) para no cortar cohetes prematuramente.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">SMA200 / SMA50 / SMA20:</dt> <dd className="inline">medias simples de 200, 50 y 20 sesiones. La SMA200 marca la tendencia de fondo y la SMA50 el primer soporte táctico.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">RSI 14S / RSI 14D:</dt> <dd className="inline">fuerza relativa semanal causal (14 semanas, evita ruido de rebotes cortos) y diaria (14 sesiones); sobre 70 señala sobrecompra.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">ROC 6M:</dt> <dd className="inline">rentabilidad de las últimas 126 sesiones (≈ 6 meses).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Stop chandelier:</dt> <dd className="inline">nivel de salida que «cuelga» del máximo reciente (máx. 22 sesiones − 3,6–4,2 × movimiento medio diario según perfil).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Zona recompra:</dt> <dd className="inline">Euphoria Score ≤ 22 y precio ≥ 8% bajo la SMA200: activo muy lavado donde preparar recompras graduales cuando gire la volatilidad.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Núcleo:</dt> <dd className="inline">parte de la posición que no se vende por euforia ({data.core_pct}%).</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Puerta macro:</dt> <dd className="inline">Score MacroCompass ≥ 76 con Macro caliente en ciclo maduro o Top Risk de mercado ≥ 54: adelanta el Recorte 2 al cruzar el primer umbral del perfil.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Top Risk Score:</dt> <dd className="inline">riesgo de techo del mercado tecnológico (0–100): 70% amplitud y participación, 15% ruptura de VXN y 15% agotamiento generalizado, condicionado a cercanía a máximos y a calor previo en la cesta.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Frenos macro/crédito (peso 0%):</dt> <dd className="inline">4 señales informativas que suelen deteriorarse antes de un techo mayor: HYG/LQD o HY OAS, shock de tipos reales DFII10, drenaje de liquidez neta Fed y caída del ratio Cobre/Oro.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Amplitud:</dt> <dd className="inline">porcentaje de los {individualStockCount} valores individuales (Big Tech y semis) que cotizan sobre su SMA50 y su SMA200. Un índice en máximos con poca amplitud es la señal clásica de techo.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">VXN:</dt> <dd className="inline">índice de volatilidad implícita del Nasdaq-100. Su ruptura al alza desde mínimos de 20 sesiones actúa como disparador; la complacencia y la curva VIX/VIX3M se muestran solo como información.</dd></div>
              <div><dt className="inline font-bold text-slate-900 dark:text-slate-100">Sharpe (escalera vs mantener):</dt> <dd className="inline">rentabilidad anual ajustada por volatilidad, remunerando la caja de recortes al tipo EFFR diario.</dd></div>
            </dl>
          </CollapsibleLegend>
        </div>
      </div>
    </CollapsibleSection>
  );
}

