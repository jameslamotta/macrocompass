"use client";

import { InfoTooltip } from "@/components/InfoTooltip";
import { formatDateES } from "@/lib/api";
import type { HistoricalAnchor } from "@/lib/types";

interface BofAGaugeProps {
  score: number;
  bofaScale?: number;
  capMax?: number;
  euphMin?: number;
  anchors?: HistoricalAnchor[];
}

function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy - r * Math.sin(rad),
  };
}

function describeArcBand(
  cx: number,
  cy: number,
  rOuter: number,
  rInner: number,
  startDeg: number,
  endDeg: number
) {
  const p1 = polarToCartesian(cx, cy, rOuter, startDeg);
  const p2 = polarToCartesian(cx, cy, rOuter, endDeg);
  const p3 = polarToCartesian(cx, cy, rInner, endDeg);
  const p4 = polarToCartesian(cx, cy, rInner, startDeg);
  const largeArc = Math.abs(startDeg - endDeg) > 180 ? 1 : 0;
  return [
    `M ${p1.x.toFixed(2)} ${p1.y.toFixed(2)}`,
    `A ${rOuter} ${rOuter} 0 ${largeArc} 1 ${p2.x.toFixed(2)} ${p2.y.toFixed(2)}`,
    `L ${p3.x.toFixed(2)} ${p3.y.toFixed(2)}`,
    `A ${rInner} ${rInner} 0 ${largeArc} 0 ${p4.x.toFixed(2)} ${p4.y.toFixed(2)}`,
    "Z",
  ].join(" ");
}

export function BofAGauge({
  score,
  capMax = 25,
  euphMin = 76,
  anchors = [],
}: BofAGaugeProps) {
  const clamped = Math.max(0, Math.min(100, score));
  const cx = 140;
  const cy = 126;
  const rOuter = 104;
  const rInner = 62;

  // 0 -> 180° (left), 100 -> 0° (right)
  const scoreToDeg = (s: number) => 180 - (s / 100) * 180;
  const needleDeg = scoreToDeg(clamped);
  const needleTip = polarToCartesian(cx, cy, rOuter + 6, needleDeg);

  const capDeg = scoreToDeg(capMax);
  const euphDeg = scoreToDeg(euphMin);
  const capOuter = polarToCartesian(cx, cy, rOuter + 1, capDeg);
  const capInner = polarToCartesian(cx, cy, rInner - 1, capDeg);
  const euphOuter = polarToCartesian(cx, cy, rOuter + 1, euphDeg);
  const euphInner = polarToCartesian(cx, cy, rInner - 1, euphDeg);

  const buyLabelPos = polarToCartesian(cx, cy, (rOuter + rInner) / 2, scoreToDeg(capMax / 2));
  const sellLabelPos = polarToCartesian(
    cx,
    cy,
    (rOuter + rInner) / 2,
    scoreToDeg(euphMin + (100 - euphMin) / 2)
  );

  const ticks = [0, 20, 40, 60, 80, 100];

  return (
    <div id="macro-score-gauge" className="flex w-full flex-col items-center">
      <svg
        viewBox="0 0 280 154"
        className="w-full max-w-[274px] overflow-visible"
        role="img"
        aria-label={`Termómetro MacroCompass: ${score.toFixed(1)} sobre 100`}
      >
        <defs>
          <linearGradient id="scoreGaugeGrad" x1="0%" y1="50%" x2="100%" y2="50%">
            <stop offset="0%" stopColor="#16A34A" />
            <stop offset="26%" stopColor="#4D9F3C" />
            <stop offset="52%" stopColor="#B8A438" />
            <stop offset="76%" stopColor="#D96B27" />
            <stop offset="100%" stopColor="#C81E2B" />
          </linearGradient>
        </defs>

        {/* Arco principal 0–100 */}
        <path
          d={describeArcBand(cx, cy, rOuter, rInner, 180, 0)}
          fill="url(#scoreGaugeGrad)"
          opacity={0.92}
        />

        {/* Líneas divisorias para zonas de Compra (<capMax) y Venta (>=euphMin) */}
        <line
          x1={capInner.x}
          y1={capInner.y}
          x2={capOuter.x}
          y2={capOuter.y}
          className="stroke-white dark:stroke-slate-950"
          strokeWidth={2}
        />
        <line
          x1={euphInner.x}
          y1={euphInner.y}
          x2={euphOuter.x}
          y2={euphOuter.y}
          className="stroke-white dark:stroke-slate-950"
          strokeWidth={2}
        />

        {/* Etiquetas internas Compra / Venta */}
        <text
          x={buyLabelPos.x}
          y={buyLabelPos.y + 2.5}
          textAnchor="middle"
          fill="#FFFFFF"
          fontSize="7.3"
          fontWeight="700"
          letterSpacing="0.02em"
        >
          COMPRA
        </text>
        <text
          x={sellLabelPos.x}
          y={sellLabelPos.y + 2.5}
          textAnchor="middle"
          fill="#FFFFFF"
          fontSize="7.3"
          fontWeight="700"
          letterSpacing="0.02em"
        >
          VENTA
        </text>

        {/* Escala numérica interior 0..100 */}
        {ticks.map((t) => {
          const deg = scoreToDeg(t);
          const pos = polarToCartesian(cx, cy, rInner - 12, deg);
          return (
            <text
              key={t}
              x={pos.x}
              y={pos.y + 3}
              textAnchor="middle"
              fontSize="9"
              fontWeight="600"
              className="fill-slate-500 tabular-nums dark:fill-slate-400"
            >
              {t}
            </text>
          );
        })}

        {/* Aguja adaptable claro/oscuro + centro */}
        <line
          x1={cx}
          y1={cy}
          x2={needleTip.x}
          y2={needleTip.y}
          className="stroke-slate-900 dark:stroke-slate-100"
          strokeWidth={2.5}
          strokeLinecap="round"
        />
        <circle
          cx={cx}
          cy={cy}
          r={5}
          className="fill-slate-900 stroke-white dark:fill-slate-100 dark:stroke-slate-950"
          strokeWidth={1.8}
        />

        {/* Etiquetas de extremos bajo el arco */}
        <text
          x={cx - rOuter - 2}
          y={cy + 18}
          textAnchor="start"
          fontSize="9.5"
          fontWeight="700"
          className="fill-emerald-700 dark:fill-emerald-400"
        >
          Capitulación (&lt;{capMax})
        </text>
        <text
          x={cx + rOuter + 2}
          y={cy + 18}
          textAnchor="end"
          fontSize="9.5"
          fontWeight="700"
          className="fill-red-700 dark:fill-red-400"
        >
          Euforia (≥{euphMin})
        </text>
      </svg>

      {/* Referencias históricas reales del modelo */}
      {anchors.length > 0 && (
        <div className="mt-1.5 flex flex-wrap items-center justify-center gap-1.5">
          {anchors.map((a) => (
            <InfoTooltip
              key={a.label}
              as="button"
              title={`Referencia ${a.label}`}
              content={`${formatDateES(a.date)} · MacroCompass Score ${a.score.toFixed(1)} / 100`}
              className={`inline-flex cursor-help items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold tabular-nums transition hover:opacity-90 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${
                a.side === "bear"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : "border-red-200 bg-red-50 text-red-700 dark:border-red-800/70 dark:bg-red-950/60 dark:text-red-300"
              }`}
            >
              <span>{a.label}:</span>
              <span>{a.score.toFixed(0)}</span>
            </InfoTooltip>
          ))}
        </div>
      )}
    </div>
  );
}
