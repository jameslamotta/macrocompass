"use client";

import { useMemo, useState } from "react";
import { Flame, Info, Landmark, Minus, Plus } from "lucide-react";
import { CollapsibleLegend } from "@/components/CollapsibleLegend";
import { EuphoriaAssetDetail, LEVEL_STYLES } from "@/components/EuphoriaAssetDetail";
import { TopRiskPanel } from "@/components/TopRiskPanel";
import { formatDateES, formatSigned } from "@/lib/api";
import type { EuphoriaAsset, EuphoriaPayload } from "@/lib/types";

type Tab = "mag7" | "semis" | "all";

const TABS: Array<{ id: Tab; label: string }> = [
  { id: "mag7", label: "Big Tech" },
  { id: "semis", label: "Semiconductores" },
  { id: "all", label: "Todos" },
];

function heat(score: number | null): string {
  if (score === null) return "bg-[#F8FAFC] text-[#94A3B8]";
  if (score >= 90) return "bg-[#FECACA] text-[#7F1D1D]";
  if (score >= 85) return "bg-[#FED7AA] text-[#7C2D12]";
  if (score >= 75) return "bg-[#FDE68A] text-[#78350F]";
  if (score >= 65) return "bg-[#CCFBF1] text-[#134E4A]";
  if (score <= 22) return "bg-[#DCFCE7] text-[#166534]";
  return "bg-[#F1F5F9] text-[#334155]";
}

interface Props {
  data: EuphoriaPayload | null;
  isOpen?: boolean;
  onToggle?: () => void;
}

export function EuphoriaSellPanel({ data, isOpen, onToggle }: Props) {
  const [internalOpen, setInternalOpen] = useState(false);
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

  const current =
    data.assets.find((a) => a.ticker === selected) ??
    [...rows].sort((a, b) => (b.euphoria_score ?? -1) - (a.euphoria_score ?? -1))[0] ??
    data.assets[0];

  const ctx = data.macro_context;
  const counts = data.summary.counts;
  const sellCount = (counts.trim1 ?? 0) + (counts.trim2 ?? 0) + (counts.sell ?? 0);
  const rebuyCount = counts.rebuy ?? 0;

  return (
    <section
      id="section-3-euphoria"
      aria-label="Sección 3 · Venta en Euforia y Recompra · Big Tech y Semiconductores"
      className="scroll-mt-24 space-y-4 border-t-2 border-[#E9D5FF] pt-6"
    >
      {/* Cabecera colapsable de Sección 3 */}
      <button
        id="toggle-section-3"
        type="button"
        onClick={handleToggle}
        aria-expanded={expanded}
        aria-controls="section-3-content"
        className="flex w-full cursor-pointer flex-wrap items-center justify-between gap-3 rounded-xl border border-[#DDD6FE] bg-gradient-to-r from-[#FAF5FF] to-[#F5F3FF] px-4 py-3.5 text-left transition hover:border-[#C4B5FD] hover:from-[#F5F3FF] hover:to-[#EDE9FE]"
      >
        <div className="flex items-center gap-3">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#6D28D9] text-white shadow-2xs">
            <Flame className="h-4 w-4" />
          </span>
          <div>
            <div className="text-[10.5px] font-bold tracking-[0.08em] text-[#7C3AED] uppercase">
              Sección 3 · Gestión Táctica de Posiciones Tech
            </div>
            <h2 className="text-[16px] font-bold tracking-tight text-[#4C1D95]">
              Venta en Euforia y Zona de Recompra · Big Tech y Semiconductores
            </h2>
            <p className="text-[12px] text-[#6D28D9]">
              Escalera sistemática para recoger beneficios en excesos sin tocar el núcleo ({data.core_pct}%) y detectar zonas de recompra en correcciones
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {sellCount > 0 ? (
            <span className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1 text-xs font-bold text-[#991B1B] tabular-nums">
              {sellCount} en recorte/venta
            </span>
          ) : rebuyCount > 0 ? (
            <span className="rounded-lg border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-1 text-xs font-bold text-[#15803D] tabular-nums">
              {rebuyCount} en recompra
            </span>
          ) : null}
          <span className="rounded-lg bg-white px-2.5 py-1 text-xs font-extrabold text-[#4C1D95] ring-1 ring-[#DDD6FE]">
            {data.profile_label}
          </span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold shadow-2xs transition ${
              expanded
                ? "bg-white text-[#4C1D95] ring-1 ring-[#C4B5FD]"
                : "bg-[#6D28D9] text-white"
            }`}
          >
            {expanded ? <Minus className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {expanded ? "Minimizar" : "Desplegar"}
          </span>
        </div>
      </button>

      {expanded && (
        <div id="section-3-content" className="rounded-2xl border border-[#E6E8EC] bg-white p-5">
        <p className="text-[13px] leading-relaxed text-[#334155]">
          El <strong>Euphoria Score (0–100)</strong> mide para cada líder tecnológico cuánto se ha separado de su tendencia y si la
          subida es vertical. Combina cinco piezas calibradas sobre 10 años de historia propia (100% causal):{" "}
          <strong>Extensión</strong> sobre SMA200 y SMA50 (34%), <strong>Momento maduro</strong> con RSI semanal 14S y ROC 6M (22%),{" "}
          <strong>Parabolicidad</strong> condicionada a tendencia alcista (15%), <strong>Fuerza relativa</strong> frente a QQQ/SMH (14%) y{" "}
          <strong>Contexto</strong> macro-tech (15%). La regla es recortar por tramos en euforia —exigiendo confirmación de giro en el
          tercer tramo— y señalar <strong>Zona de Recompra</strong> cuando un líder cotiza muy lavado (Score ≤ 22 y ≥ 5% bajo su SMA200).
        </p>

        {/* Escalera */}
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
                  {lv.sell_pct > 0 ? `Vender ${lv.sell_pct}% · acumulado ${lv.cum_pct}%` : "Sin ventas"}
                </div>
                <div className="mt-0.5 text-[10.5px] leading-snug opacity-90">{lv.action}</div>
              </div>
            );
          })}
        </div>
        <p className="mt-2 text-[11px] text-[#64748B]">
          Porcentajes sobre la posición inicial de cada activo. El núcleo del <strong>{data.core_pct}%</strong> se mantiene siempre para
          capturar el compounding de largo plazo. El capital recortado (remunerado al tipo libre de riesgo en la simulación) se recompone
          cuando el precio vuelve a la <strong>SMA200</strong>, toca la <strong>SMA50</strong> con Score &lt; 48 tras un recorte, o el
          Score MacroCompass cae por debajo de 30.
        </p>

        {/* Titular y contexto */}
        <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
          <div className="rounded-xl bg-[#F8FAFC] px-3.5 py-2.5">
            <div className="text-[10.5px] font-bold text-[#64748B] uppercase">Lectura de hoy {data.as_of_date ? `· ${formatDateES(data.as_of_date)}` : ""}</div>
            <p className="mt-1 text-[12.5px] font-semibold leading-snug text-[#111827]">{data.summary.headline}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <span className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${LEVEL_STYLES.rebuy.badge}`}>
                Zona recompra: {counts.rebuy ?? 0}
              </span>
              {data.ladder.map((lv) => (
                <span key={lv.key} className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${(LEVEL_STYLES[lv.key] ?? LEVEL_STYLES.hold).badge}`}>
                  {lv.label}: {counts[lv.key] ?? 0}
                </span>
              ))}
            </div>
          </div>
          <div className="rounded-xl bg-[#F8FAFC] px-3.5 py-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[10.5px] font-bold text-[#64748B] uppercase">Contexto de mercado (15% del Score)</span>
              <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-bold tabular-nums text-[#111827] ring-1 ring-[#E5E7EB]">
                {ctx.context_score ?? "N/D"} / 100
              </span>
            </div>
            <p className="mt-1 text-[12px] leading-snug text-[#334155]">{ctx.text}</p>
            <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-[#64748B] tabular-nums">
              <span>Score MacroCompass {ctx.growth_macro_score?.toFixed(1) ?? "N/D"}</span>
              <span>^VXN {ctx.vxn?.toFixed(1) ?? "N/D"}</span>
              <span>QQQE/QQQ 3M {formatSigned(ctx.qqqe_qqq_roc_3m_pct, "%", 1)}</span>
              <span>Alerta Tech {ctx.tech_alert_active ? "activa" : "inactiva"}</span>
            </div>
          </div>
        </div>

        {/* Top Risk de mercado: señal de techo tecnológico */}
        {data.top_risk && <TopRiskPanel data={data.top_risk} />}

        {/* Pestañas */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex rounded-lg border border-[#E5E7EB] bg-[#F5F6F8] p-0.5" role="tablist" aria-label="Cesta de activos">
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
                className={`cursor-pointer rounded-md px-3 py-1 text-[12px] font-semibold transition ${
                  tab === t.id ? "bg-white text-[#111827] shadow-2xs" : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                {t.label}
                {t.id !== "all" && data.baskets[t.id]?.avg_euphoria != null && (
                  <span className="ml-1.5 text-[10.5px] font-normal text-[#64748B]">media {data.baskets[t.id].avg_euphoria?.toFixed(0)}</span>
                )}
              </button>
            ))}
          </div>
          <span className="text-[11px] text-[#64748B]">Pulsa una fila para ver la ficha del activo</span>
        </div>

        {/* Mapa de calor */}
        <div className="mt-2 overflow-x-auto">
          <table id="euphoria-heatmap" className="w-full min-w-[860px] text-[12px] tabular-nums">
            <thead>
              <tr className="text-left text-[10.5px] text-[#64748B] uppercase">
                <th className="py-1.5 pr-2">Activo</th>
                <th className="py-1.5 pr-2 text-right">Precio</th>
                <th className="py-1.5 pr-2 text-center">Score</th>
                <th className="py-1.5 pr-2 text-right">Δ 1M</th>
                <th
                  className="py-1.5 pr-1 text-center cursor-help underline decoration-dotted underline-offset-2"
                  title="Extensión (34%): distancia del precio sobre SMA200 (75%) y SMA50 (25%) frente a su histórico de 10 años."
                >
                  Ext.
                </th>
                <th
                  className="py-1.5 pr-1 text-center cursor-help underline decoration-dotted underline-offset-2"
                  title="Momento (22%): madurez del impulso alcista combinando RSI semanal causal 14S (55%) y rentabilidad 6M / ROC 126 (45%)."
                >
                  Mom.
                </th>
                <th
                  className="py-1.5 pr-1 text-center cursor-help underline decoration-dotted underline-offset-2"
                  title="Parabolicidad (15%): aceleración vertical de los últimos 3 meses frente al ritmo anual positivo (solo en tendencia alcista madura)."
                >
                  Parab.
                </th>
                <th
                  className="py-1.5 pr-1 text-center cursor-help underline decoration-dotted underline-offset-2"
                  title="Fuerza relativa (14%): comportamiento del activo frente a su referencia (QQQ en Big Tech, SMH en Semis) respecto a la SMA200 de ese ratio."
                >
                  F. rel.
                </th>
                <th
                  className="py-1.5 pr-2 text-center cursor-help underline decoration-dotted underline-offset-2"
                  title="Contexto (15%): temperatura macro-tech común (Score MacroCompass, complacencia ^VXN, concentración QQQE/QQQ y ciclo semis IPG3344S)."
                >
                  Ctx.
                </th>
                <th className="py-1.5 pr-2">Nivel</th>
                <th className="py-1.5">Acción</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              {rows.map((a) => {
                const isSel = current?.ticker === a.ticker;
                const st = LEVEL_STYLES[a.level ?? "hold"] ?? LEVEL_STYLES.hold;
                const lv = data.ladder.find((l) => l.key === a.level);
                return (
                  <tr
                    key={a.ticker}
                    id={`euphoria-row-${a.ticker}`}
                    onClick={() => setSelected(a.ticker)}
                    className={`cursor-pointer transition hover:bg-[#F8FAFC] ${isSel ? "bg-[#F5F3FF] ring-1 ring-inset ring-[#C4B5FD]" : ""}`}
                  >
                    <td className="py-1.5 pr-2">
                      <div className="font-bold text-[#111827]">{a.ticker}</div>
                      <div className="text-[10.5px] text-[#64748B]">{a.name}</div>
                    </td>
                    <td className="py-1.5 pr-2 text-right">{a.price !== null ? `$${a.price.toFixed(2)}` : "N/D"}</td>
                    <td className="py-1.5 pr-2 text-center">
                      <span className={`inline-block min-w-[44px] rounded-md px-1.5 py-0.5 font-extrabold ${heat(a.euphoria_score)}`}>
                        {a.euphoria_score !== null ? a.euphoria_score.toFixed(0) : "N/D"}
                      </span>
                    </td>
                    <td className="py-1.5 pr-2 text-right">{formatSigned(a.euphoria_1m_delta, "", 1)}</td>
                    {a.components.map((c) => (
                      <td key={c.key} className="py-1.5 pr-1 text-center">
                        <span title={c.reading} className={`inline-block min-w-[34px] rounded px-1 py-0.5 text-[11px] font-semibold ${heat(c.score)}`}>
                          {c.score !== null ? c.score.toFixed(0) : "–"}
                        </span>
                      </td>
                    ))}
                    <td className="py-1.5 pr-2">
                      <span className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${st.badge}`}>
                        {a.level_label}
                      </span>
                      {a.missing_confirmation && <div className="mt-0.5 text-[10px] text-[#B91C1C]">falta confirmación</div>}
                    </td>
                    <td className="py-1.5 text-[11px] text-[#475569]">
                      {a.level === "rebuy" ? (
                        <span className="font-semibold text-[#15803D]">Recompra escalonada</span>
                      ) : lv && lv.sell_pct > 0 ? (
                        `Vender ${lv.sell_pct}% (acum. ${lv.cum_pct}%)`
                      ) : a.level === "watch" ? (
                        "Preparar órdenes"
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

        {current && <EuphoriaAssetDetail key={current.ticker} asset={current} corePct={data.core_pct} />}

        {/* Glosario (minimizado por defecto) y nota fiscal */}
        <div className="mt-4 grid grid-cols-1 items-start gap-3 lg:grid-cols-2">
          <CollapsibleLegend id="legend-euphoria" title="Leyenda y glosario de siglas y términos" count={19} className="">
            <dl className="space-y-1 text-[11.5px] leading-snug text-[#334155]">
              <div><dt className="inline font-bold">Ext. (Extensión · 34%):</dt> <dd className="inline">cuánto se ha separado el precio de su tendencia — 75% distancia a la SMA200 y 25% a la SMA50 — comparado con los últimos 10 años del propio activo.</dd></div>
              <div><dt className="inline font-bold">Mom. (Momento · 22%):</dt> <dd className="inline">fuerza y madurez del impulso alcista combinando RSI semanal causal de 14 semanas (55%) y rentabilidad de 6 meses / ROC 126 (45%).</dd></div>
              <div><dt className="inline font-bold">Parab. (Parabolicidad · 15%):</dt> <dd className="inline">aceleración vertical: mide si los últimos 3 meses suben mucho más rápido que el ritmo medio anual positivo (solo penaliza en tendencia alcista madura).</dd></div>
              <div><dt className="inline font-bold">F. rel. (Fuerza relativa · 14%):</dt> <dd className="inline">comportamiento del activo frente a su referencia (QQQ en Big Tech, SMH en Semis) medido frente a la SMA200 de ese ratio.</dd></div>
              <div><dt className="inline font-bold">Ctx. (Contexto · 15%):</dt> <dd className="inline">temperatura macro-tech compartida por toda la tabla: Score MacroCompass, complacencia (^VXN), concentración (QQQE/QQQ) y ciclo industrial de semis (IPG3344S).</dd></div>
              <div><dt className="inline font-bold">Big Tech (MAG7):</dt> <dd className="inline">cesta tecnológica seguida: NVIDIA (NVDA), Alphabet (GOOGL), Amazon (AMZN), Meta (META) y Tesla (TSLA).</dd></div>
              <div><dt className="inline font-bold">Semiconductores:</dt> <dd className="inline">ETFs SMH y SOXX junto a NVDA, TSMC (TSM), AMD, ASML, Micron (MU) y Marvell (MRVL).</dd></div>
              <div><dt className="inline font-bold">SMA200 / SMA50 / SMA20:</dt> <dd className="inline">medias simples de 200, 50 y 20 sesiones. La SMA200 marca la tendencia de fondo y la SMA50 el primer soporte táctico.</dd></div>
              <div><dt className="inline font-bold">RSI 14S / RSI 14D:</dt> <dd className="inline">fuerza relativa semanal causal (14 semanas, evita ruido de rebotes cortos) y diaria (14 sesiones); sobre 70 señala sobrecompra.</dd></div>
              <div><dt className="inline font-bold">ROC 6M:</dt> <dd className="inline">rentabilidad de las últimas 126 sesiones (≈ 6 meses).</dd></div>
              <div><dt className="inline font-bold">Stop chandelier:</dt> <dd className="inline">nivel de salida que «cuelga» del máximo reciente (máx. 22 sesiones − 3 × movimiento medio diario).</dd></div>
              <div><dt className="inline font-bold">Zona recompra:</dt> <dd className="inline">Euphoria Score ≤ 22 y precio ≥ 5% bajo la SMA200: activo muy lavado donde preparar recompras graduales cuando gire la volatilidad.</dd></div>
              <div><dt className="inline font-bold">Núcleo:</dt> <dd className="inline">parte de la posición que no se vende por euforia ({data.core_pct}%).</dd></div>
              <div><dt className="inline font-bold">Puerta macro:</dt> <dd className="inline">Score MacroCompass ≥ 76, Alerta Tech activa o Top Risk de mercado ≥ 50: adelanta el Recorte 2 a Euphoria Score ≥ 75 (con Extensión ≥ P82).</dd></div>
              <div><dt className="inline font-bold">Top Risk Score:</dt> <dd className="inline">riesgo de techo del mercado tecnológico (0–100): 70% amplitud y participación, 15% ruptura de VXN y 15% agotamiento generalizado; se atenúa si QQQ ya corrigió más de un 12%.</dd></div>
              <div><dt className="inline font-bold">Amplitud:</dt> <dd className="inline">porcentaje de los 10 valores individuales (Big Tech y semis) que cotizan sobre su SMA50 y su SMA200. Un índice en máximos con poca amplitud es la señal clásica de techo.</dd></div>
              <div><dt className="inline font-bold">VXN:</dt> <dd className="inline">índice de volatilidad implícita del Nasdaq-100. Su ruptura al alza desde mínimos de 20 sesiones actúa como disparador; la complacencia y la curva VIX/VIX3M se muestran solo como información.</dd></div>
              <div><dt className="inline font-bold">Señales de techo (por activo):</dt> <dd className="inline">6 señales causales —SMA20 sostenida, SMA50, stop chandelier, divergencia RSI, reversión ≥ 6% desde máximo extendido y ruptura de fuerza relativa—; la venta táctica requiere ≥ 3 y Score ≥ 90.</dd></div>
              <div><dt className="inline font-bold">Sharpe (escalera vs mantener):</dt> <dd className="inline">rentabilidad anual ajustada por volatilidad, remunerando la caja de recortes al tipo EFFR diario.</dd></div>
            </dl>
          </CollapsibleLegend>
          <div className="rounded-xl border border-[#EDF0F3] p-3.5">
            <div className="flex items-center gap-1.5 text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">
              <Landmark className="h-3.5 w-3.5" /> Nota fiscal (inversor residente en España)
            </div>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-[11.5px] leading-snug text-[#334155]">
              <li>
                <strong>Fondos indexados:</strong> el traspaso entre fondos no tributa (difiere la plusvalía). Recortar exposición tech
                traspasando a un fondo monetario o de renta fija permite ejecutar la escalera sin pagar impuestos hasta el reembolso final.
              </li>
              <li>
                <strong>ETFs y acciones:</strong> cada venta con ganancia tributa en la base del ahorro (19%–30% según tramos). Recortar por
                tramos también reparte la carga fiscal entre ejercicios.
              </li>
              <li>
                <strong>Regla antiaplicación (2 meses):</strong> si vendes con pérdidas y recompras el mismo valor en los dos meses
                siguientes, la pérdida no se puede compensar hasta que vendas lo recomprado.
              </li>
            </ul>
            <p className="mt-2 flex items-start gap-1.5 text-[11px] leading-snug text-[#64748B]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {data.disclaimer} Consulta con un asesor fiscal tu caso concreto.
            </p>
          </div>
        </div>
        </div>
      )}
    </section>
  );
}
