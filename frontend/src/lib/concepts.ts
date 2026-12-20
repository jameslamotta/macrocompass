export interface ConceptDefinition {
  id: string;
  label: string;
  title: string;
  short: string;
  oneLiner: string;
}

export const CONCEPTS: Record<string, ConceptDefinition> = {
  hike_wall: {
    id: "hike_wall",
    label: "Muro de Subidas",
    title: "¿Qué es el Muro de Subidas?",
    short:
      "Freno de seguridad que bloquea compras plenas cuando coinciden 3 riesgos a la vez: el mercado descuenta subidas de la Fed (Policy Spread ≥ +50 pb, bono 2A vs tipos Fed), la inflación subyacente sigue alta (Core PCE ≥ 2,8%) y el Nasdaq cotiza en tendencia bajista (QQQ < SMA200). Evita comprar demasiado pronto en mercados bajistas tipo 2022 y se levanta si cede la presión de tipos (< +50 pb), QQQ recupera la SMA200 o hay capitulación extrema (Score < 18).",
    oneLiner:
      "Freno de seguridad que bloquea compras plenas ante tipos restrictivos (Policy ≥ +50 pb), inflación alta (PCE ≥ 2,8%) y QQQ bajo SMA200.",
  },
  goldilocks_trap: {
    id: "goldilocks_trap",
    label: "Trampa Goldilocks",
    title: "¿Qué es la Trampa Goldilocks?",
    short:
      "Divergencia en la que el bloque Mercado cotiza en euforia (≥ 76) mientras una macro templada mantiene bajo el Score global, enmascarando el riesgo de techo en tecnología.",
    oneLiner:
      "Mercado en euforia (≥ 76) enmascarada por una macro templada que mantiene bajo el Score global.",
  },
  sahm_rule: {
    id: "sahm_rule",
    label: "Regla de Sahm",
    title: "¿Qué es la Regla de Sahm?",
    short:
      "Indicador temprano de recesión en EE. UU.: se activa cuando la media de 3 meses del desempleo sube ≥ 0,50 puntos sobre su mínimo de los últimos 12 meses. Recomienda espaciar compras.",
    oneLiner:
      "Indicador de recesión por repunte del desempleo en EE. UU. (≥ 0,50 pts sobre su mínimo anual).",
  },
  monetary_headwind: {
    id: "monetary_headwind",
    label: "Freno de tipos e inflación",
    title: "¿Qué es el freno monetario?",
    short:
      "Entorno de inflación alta o tipos restrictivos que deja poco margen a la Fed para bajar tipos rápido; el modelo recomienda espaciar las compras 3–4 semanas.",
    oneLiner:
      "Inflación alta o tipos restrictivos que aconsejan espaciar las compras 3–4 semanas.",
  },
  immature_cycle: {
    id: "immature_cycle",
    label: "Ciclo inmaduro",
    title: "¿Qué es un ciclo inmaduro?",
    short:
      "Han pasado menos de 63 sesiones desde un suelo de capitulación: el modelo evita disparar ventas de euforia demasiado pronto al arrancar un nuevo tramo alcista.",
    oneLiner:
      "Menos de 63 sesiones desde un suelo reciente; evita vender demasiado pronto al inicio de un ciclo.",
  },
  deep_washout: {
    id: "deep_washout",
    label: "Lavado profundo (<18)",
    title: "¿Qué es el lavado profundo (<18)?",
    short:
      "Capitulación extrema (Score < 18 con caída anual profunda) en la que el pánico ya descuenta gran parte del escenario adverso, permitiendo desbloquear incluso el Muro de Subidas.",
    oneLiner:
      "Capitulación extrema (Score < 18) que desbloquea compras incluso con Muro de Subidas activo.",
  },
};

export function getConceptFromText(text?: string | null): ConceptDefinition | null {
  if (!text) return null;
  const lower = text.toLowerCase();
  if (lower.includes("muro de subidas") || lower.includes("muro subidas")) {
    return CONCEPTS.hike_wall;
  }
  if (lower.includes("trampa goldilocks")) {
    return CONCEPTS.goldilocks_trap;
  }
  if (lower.includes("regla de sahm") || lower.includes("sahm")) {
    return CONCEPTS.sahm_rule;
  }
  if (lower.includes("freno de tipos") || lower.includes("freno monetario")) {
    return CONCEPTS.monetary_headwind;
  }
  if (lower.includes("ciclo inmaduro")) {
    return CONCEPTS.immature_cycle;
  }
  return null;
}
