"use client";

import { Fragment } from "react";
import { Info } from "lucide-react";
import { InfoTooltip } from "@/components/InfoTooltip";
import {
  CONCEPT_BY_ALIAS_LOWER,
  CONCEPT_MATCH_PATTERN,
  QUADRANT_CONCEPT_IDS,
} from "@/lib/concepts";

interface ConceptTextProps {
  text?: string | null;
  /** Muestra un icono discreto (i) junto a cada concepto detectado (ideal en badges, títulos y etiquetas cortas). */
  showIcon?: boolean;
  /** Lista opcional de IDs de concepto a excluir (por ejemplo, dentro de su propia caja explicativa o para evitar repeticiones). */
  excludeIds?: string[];
  /** Lista opcional de IDs de concepto que solo deben mostrar tooltip en su primera aparición dentro de este texto. */
  onceIds?: string[];
  /** Habilita los tooltips de los 4 cuadrantes macro (reservado exclusivamente a la sección de Estrategia). */
  includeQuadrants?: boolean;
}

/**
 * Detecta automáticamente menciones a conceptos propios de MacroCompass
 * (p. ej. "Muro de Subidas", "Trampa Goldilocks", "Goldilocks", "Regla de Sahm",
 * "Canarios de Techo", "Lavado Táctico en V", "Top Risk", "Stop Chandelier"...)
 * y los envuelve en un InfoTooltip interactivo (hover, click/tap y teclado).
 */
export function ConceptText({
  text,
  showIcon = false,
  excludeIds,
  onceIds,
  includeQuadrants = false,
}: ConceptTextProps) {
  if (!text) return null;

  const excluded = excludeIds && excludeIds.length > 0 ? new Set(excludeIds) : null;
  const onceSet = onceIds && onceIds.length > 0 ? new Set(onceIds) : null;
  const seenOnce = new Set<string>();
  const regex = new RegExp(CONCEPT_MATCH_PATTERN, "giu");

  const nodes: React.ReactNode[] = [];
  let lastIndex = 0;
  let matchIndex = 0;

  for (const match of text.matchAll(regex)) {
    const start = match.index ?? 0;
    const matchedText = match[0];
    const concept = CONCEPT_BY_ALIAS_LOWER[matchedText.toLowerCase()];

    if (
      !concept ||
      (!includeQuadrants && QUADRANT_CONCEPT_IDS.has(concept.id)) ||
      (excluded && excluded.has(concept.id)) ||
      (onceSet && onceSet.has(concept.id) && seenOnce.has(concept.id))
    ) {
      continue;
    }

    if (onceSet && onceSet.has(concept.id)) {
      seenOnce.add(concept.id);
    }

    if (start > lastIndex) {
      nodes.push(
        <Fragment key={`t-${matchIndex}`}>{text.slice(lastIndex, start)}</Fragment>
      );
    }

    nodes.push(
      <InfoTooltip
        key={`c-${matchIndex}-${concept.id}`}
        as="span"
        title={concept.title}
        content={concept.short}
        ariaLabel={`${concept.title} ${concept.oneLiner}`}
        className="inline cursor-help rounded-xs underline decoration-dotted decoration-current/60 underline-offset-[3px] transition hover:decoration-solid focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-blue-500"
      >
        {matchedText}
        {showIcon && (
          <Info className="ml-0.5 inline h-3 w-3 align-[-0.12em] opacity-75" />
        )}
      </InfoTooltip>
    );

    lastIndex = start + matchedText.length;
    matchIndex += 1;
  }

  if (matchIndex === 0) {
    return <>{text}</>;
  }

  if (lastIndex < text.length) {
    nodes.push(<Fragment key="t-end">{text.slice(lastIndex)}</Fragment>);
  }

  return <>{nodes}</>;
}
