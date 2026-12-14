"use client";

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
  const rInner = 64;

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
    <div id="macro-score-gauge" className="flex flex-col items-center">
      <svg
        viewBox="0 0 280 156"
        className="w-full max-w-[278px] overflow-visible"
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
          stroke="#FFFFFF"
          strokeWidth={2}
        />
        <line
          x1={euphInner.x}
          y1={euphInner.y}
          x2={euphOuter.x}
          y2={euphOuter.y}
          stroke="#FFFFFF"
          strokeWidth={2}
        />

        {/* Etiquetas internas Compra / Venta */}
        <text
          x={buyLabelPos.x}
          y={buyLabelPos.y + 3}
          textAnchor="middle"
          fill="#FFFFFF"
          fontSize="8.5"
          fontWeight="700"
          letterSpacing="0.02em"
        >
          COMPRA
        </text>
        <text
          x={sellLabelPos.x}
          y={sellLabelPos.y + 3}
          textAnchor="middle"
          fill="#FFFFFF"
          fontSize="8.5"
          fontWeight="700"
          letterSpacing="0.02em"
        >
          VENTA
        </text>

        {/* Escala numérica interior 0..100 */}
        {ticks.map((t) => {
          const deg = scoreToDeg(t);
          const pos = polarToCartesian(cx, cy, rInner - 13, deg);
          return (
            <text
              key={t}
              x={pos.x}
              y={pos.y + 3}
              textAnchor="middle"
              fill="#6B7280"
              fontSize="9"
              fontWeight="600"
              className="tabular-nums"
            >
              {t}
            </text>
          );
        })}

        {/* Aguja negra + centro */}
        <line
          x1={cx}
          y1={cy}
          x2={needleTip.x}
          y2={needleTip.y}
          stroke="#111827"
          strokeWidth={2.5}
          strokeLinecap="round"
        />
        <circle cx={cx} cy={cy} r={5} fill="#111827" stroke="#FFFFFF" strokeWidth={1.8} />

        {/* Etiquetas de extremos bajo el arco */}
        <text
          x={cx - rOuter - 2}
          y={cy + 18}
          textAnchor="start"
          fill="#15803D"
          fontSize="9.5"
          fontWeight="700"
        >
          Capitulación (&lt;{capMax})
        </text>
        <text
          x={cx + rOuter + 2}
          y={cy + 18}
          textAnchor="end"
          fill="#B91C1C"
          fontSize="9.5"
          fontWeight="700"
        >
          Euforia (≥{euphMin})
        </text>
      </svg>

      {/* Hitos históricos reales del modelo sobre 100 */}
      {anchors.length > 0 && (
        <div className="mt-1 flex flex-wrap items-center justify-center gap-1.5">
          {anchors.map((a) => (
            <span
              key={a.label}
              title={`Referencia histórica ${a.label} (${a.date}): ${a.score.toFixed(1)} / 100`}
              className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold tabular-nums ${
                a.side === "bear"
                  ? "border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]"
                  : "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]"
              }`}
            >
              <span>{a.label}:</span>
              <span>{a.score.toFixed(0)}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
