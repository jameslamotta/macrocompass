"use client";

import { useMemo, useState } from "react";
import { BookOpen, Flame, Info, Landmark } from "lucide-react";
import { EuphoriaAssetDetail, LEVEL_STYLES } from "@/components/EuphoriaAssetDetail";
import { formatDateES, formatSigned } from "@/lib/api";
import type { EuphoriaAsset, EuphoriaPayload } from "@/lib/types";

type Tab = "mag7" | "semis" | "all";

const TABS: Array<{ id: Tab; label: string }> = [
  { id: "mag7", label: "Mag7" },
  { id: "semis", label: "Semiconductores" },
  { id: "all", label: "Todos" },
];

function heat(score: number | null): string {
  if (score === null) return "bg-[#F8FAFC] text-[#94A3B8]";
  if (score >= 90) return "bg-[#FECACA] text-[#7F1D1D]";
  if (score >= 80) return "bg-[#FED7AA] text-[#7C2D12]";
  if (score >= 70) return "bg-[#FDE68A] text-[#78350F]";
  if (score >= 60) return "bg-[#CCFBF1] text-[#134E4A]";
  if (score >= 40) return "bg-[#F1F5F9] text-[#334155]";
  return "bg-[#F8FAFC] text-[#64748B]";
}

interface Props {
  data: EuphoriaPayload | null;
}

export function EuphoriaSellPanel({ data }: Props) {
  const [tab, setTab] = useState<Tab>("mag7");
  const [selected, setSelected] = useState<string | null>(null);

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

  return (
    <section id="section-euphoria" aria-label="Sección III · Venta en Euforia · Mag7 y Semiconductores" className="space-y-4 pt-2">
      {/* Cabecera de sección */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E9D5FF] bg-[#FAF5FF] px-4 py-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#6D28D9] text-white">
            <Flame className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-[14px] font-bold tracking-tight text-[#4C1D95]">
              Sección III · Venta en Euforia · Mag7 y Semiconductores
            </h2>
            <p className="text-[12px] text-[#6D28D9]">
              Cuándo recoger beneficios en las grandes tecnológicas y en los semiconductores sin vender el núcleo de la cartera
            </p>
          </div>
        </div>
        <span className="rounded-lg bg-white px-3 py-1 text-xs font-extrabold text-[#4C1D95] ring-1 ring-[#E9D5FF]">
          {data.profile_label}
        </span>
      </div>

      <div className="rounded-2xl border border-[#E6E8EC] bg-white p-5">
        <p className="text-[13px] leading-relaxed text-[#334155]">
          El <strong>Euphoria Score (0–100)</strong> mide para cada activo cuánto se ha alejado de su tendencia, con qué velocidad
          sube y si el mercado en conjunto está caliente. Combina cinco piezas: <strong>Extensión</strong> sobre la SMA200 (30%),
          <strong> Momento</strong> (20%), <strong>Parabolicidad</strong> (15%), <strong>Fuerza relativa</strong> frente a su
          referencia (15%) y <strong>Contexto</strong> de mercado (20%). Cada pieza se compara con los últimos 10 años del propio
          activo, de modo que 90 significa «más extremo que el 90% de su historia reciente». La regla es vender por tramos: nadie
          acierta el techo, pero recortar en los excesos reduce las caídas sin renunciar a la tendencia.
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
          Porcentajes sobre la posición inicial de cada activo. El núcleo del <strong>{data.core_pct}%</strong> se mantiene siempre:
          es la parte que captura la tendencia de largo plazo. La recompra se activa cuando el precio vuelve a la SMA200 o el Score
          cae por debajo de 40.
        </p>

        {/* Titular y contexto */}
        <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
          <div className="rounded-xl bg-[#F8FAFC] px-3.5 py-2.5">
            <div className="text-[10.5px] font-bold text-[#64748B] uppercase">Lectura de hoy {data.as_of_date ? `· ${formatDateES(data.as_of_date)}` : ""}</div>
            <p className="mt-1 text-[12.5px] font-semibold leading-snug text-[#111827]">{data.summary.headline}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {data.ladder.map((lv) => (
                <span key={lv.key} className={`rounded-full border px-2 py-0.5 text-[10.5px] font-bold ${(LEVEL_STYLES[lv.key] ?? LEVEL_STYLES.hold).badge}`}>
                  {lv.label}: {counts[lv.key] ?? 0}
                </span>
              ))}
            </div>
          </div>
          <div className="rounded-xl bg-[#F8FAFC] px-3.5 py-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[10.5px] font-bold text-[#64748B] uppercase">Contexto de mercado (20% del Score)</span>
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
                <th className="py-1.5 pr-1 text-center">Ext.</th>
                <th className="py-1.5 pr-1 text-center">Mom.</th>
                <th className="py-1.5 pr-1 text-center">Parab.</th>
                <th className="py-1.5 pr-1 text-center">F. rel.</th>
                <th className="py-1.5 pr-2 text-center">Ctx.</th>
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
                      {lv && lv.sell_pct > 0 ? `Vender ${lv.sell_pct}% (acum. ${lv.cum_pct}%)` : a.level === "watch" ? "Preparar órdenes" : "Mantener"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {current && <EuphoriaAssetDetail key={current.ticker} asset={current} corePct={data.core_pct} />}

        {/* Glosario y nota fiscal */}
        <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-2">
          <div className="rounded-xl border border-[#EDF0F3] p-3.5">
            <div className="flex items-center gap-1.5 text-[11px] font-bold tracking-[0.06em] text-[#1E293B] uppercase">
              <BookOpen className="h-3.5 w-3.5" /> Glosario
            </div>
            <dl className="mt-2 space-y-1 text-[11.5px] leading-snug text-[#334155]">
              <div><dt className="inline font-bold">Mag7:</dt> <dd className="inline">«Magnificent 7»: Apple, Microsoft, NVIDIA, Alphabet, Amazon, Meta y Tesla.</dd></div>
              <div><dt className="inline font-bold">SMA200 / SMA20:</dt> <dd className="inline">media simple de los últimos 200 / 20 cierres. La SMA200 marca la tendencia de fondo.</dd></div>
              <div><dt className="inline font-bold">RSI 14:</dt> <dd className="inline">índice de fuerza relativa (0–100) de 14 sesiones; por encima de 70 indica sobrecompra.</dd></div>
              <div><dt className="inline font-bold">ROC 6M:</dt> <dd className="inline">rentabilidad de las últimas 126 sesiones (≈ 6 meses).</dd></div>
              <div><dt className="inline font-bold">Parabolicidad:</dt> <dd className="inline">si los últimos 3 meses suben mucho más rápido que el ritmo medio del año: subidas verticales.</dd></div>
              <div><dt className="inline font-bold">Stop chandelier:</dt> <dd className="inline">nivel de salida que «cuelga» del máximo reciente (máx. 22 sesiones − 3 × movimiento medio diario, aproximación del ATR).</dd></div>
              <div><dt className="inline font-bold">P85 / P92 / P97:</dt> <dd className="inline">percentiles: extensión que solo se ha superado el 15%, 8% o 3% del tiempo en 10 años.</dd></div>
              <div><dt className="inline font-bold">Núcleo:</dt> <dd className="inline">parte de la posición que no se vende por euforia ({data.core_pct}%).</dd></div>
              <div><dt className="inline font-bold">Puerta macro:</dt> <dd className="inline">Score MacroCompass ≥ 76 o Alerta Tech activa: adelanta el Recorte 2 a un Euphoria Score ≥ 70.</dd></div>
            </dl>
          </div>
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
    </section>
  );
}
