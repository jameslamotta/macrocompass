export interface ConceptDefinition {
  id: string;
  label: string;
  title: string;
  short: string;
  oneLiner: string;
  /** Variantes de texto que activan el tooltip automáticamente (insensible a mayúsculas). */
  aliases: string[];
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
    aliases: ["Muro de Subidas", "Muro Subidas", "Desbloquear Muro"],
  },
  goldilocks_trap: {
    id: "goldilocks_trap",
    label: "Trampa Goldilocks",
    title: "¿Qué es la Trampa Goldilocks?",
    short:
      "Divergencia en la que el bloque Mercado cotiza en euforia (≥ 76) mientras una macro templada mantiene bajo el Score global, enmascarando el riesgo de techo en tecnología y grandes valores.",
    oneLiner:
      "Mercado en euforia (≥ 76) enmascarada por una macro templada que mantiene bajo el Score global.",
    aliases: ["Trampa Goldilocks"],
  },
  goldilocks: {
    id: "goldilocks",
    label: "Goldilocks",
    title: "¿Qué es el régimen Goldilocks?",
    short:
      "Cuadrante macro ideal («ni demasiado frío ni demasiado caliente»): crecimiento económico sólido acompañado de inflación contenida o moderándose. Históricamente es el entorno más favorable para renta variable y tecnología.",
    oneLiner:
      "Crecimiento económico sólido con inflación contenida; el entorno más favorable para bolsa y tecnología.",
    aliases: ["Goldilocks"],
  },
  stagflation: {
    id: "stagflation",
    label: "Estanflación",
    title: "¿Qué es la Estanflación?",
    short:
      "Cuadrante macro adverso en el que el crecimiento económico se frena mientras la inflación permanece alta o reacelera. Limita la capacidad de la Fed para estimular y presiona tanto a la bolsa como a los bonos largos.",
    oneLiner:
      "Crecimiento debilitándose con inflación alta o al alza; presiona múltiplos bursátiles y bonos.",
    aliases: ["Estanflación"],
  },
  reflation: {
    id: "reflation",
    label: "Reflación",
    title: "¿Qué es la Reflación?",
    short:
      "Cuadrante macro de expansión económica acompañada de repunte inflacionario. Suele favorecer a sectores cíclicos, industriales, energía y materias primas frente a bonos de larga duración.",
    oneLiner:
      "Crecimiento sólido con inflación al alza; favorece cíclicos y materias primas frente a bonos largos.",
    aliases: ["Reflación"],
  },
  disinflation: {
    id: "disinflation",
    label: "Desinflación / Enfriamiento",
    title: "¿Qué es Desinflación / Enfriamiento?",
    short:
      "Cuadrante macro donde la actividad se modera a la vez que la inflación cede. Abre la puerta a recortes de tipos de la Fed y suele beneficiar a bonos del Tesoro, calidad y activos sensibles a tipos reales.",
    oneLiner:
      "Crecimiento moderándose con inflación cediendo; favorece bonos largos y calidad al permitir alivio monetario.",
    aliases: ["Desinflación / Enfriamiento", "Desinflación"],
  },
  sahm_rule: {
    id: "sahm_rule",
    label: "Regla de Sahm",
    title: "¿Qué es la Regla de Sahm?",
    short:
      "Indicador temprano de recesión en EE. UU.: se activa cuando la media de 3 meses del desempleo sube ≥ 0,50 puntos sobre su mínimo de los últimos 12 meses. El modelo aconseja espaciar las compras varias semanas.",
    oneLiner:
      "Indicador de recesión por repunte del desempleo en EE. UU. (≥ 0,50 pts sobre su mínimo anual).",
    aliases: ["Regla de Sahm", "cautela Sahm", "Sahm ≥ 0.50"],
  },
  monetary_headwind: {
    id: "monetary_headwind",
    label: "Freno monetario",
    title: "¿Qué es el freno monetario?",
    short:
      "Entorno de inflación alta o tipos restrictivos que deja poco margen a la Fed para bajar tipos rápido; incluso en caídas, el modelo recomienda espaciar las compras 3–4 semanas.",
    oneLiner:
      "Inflación alta o tipos restrictivos que aconsejan espaciar las compras 3–4 semanas.",
    aliases: [
      "Freno de tipos e inflación",
      "Freno monetario",
      "Freno de tipos",
    ],
  },
  immature_cycle: {
    id: "immature_cycle",
    label: "Ciclo inmaduro",
    title: "¿Qué es un ciclo inmaduro?",
    short:
      "Han pasado menos de 63 sesiones (~3 meses) desde un suelo de capitulación: el modelo bloquea ventas prematuras de euforia durante el primer impulso alcista de un nuevo ciclo.",
    oneLiner:
      "Menos de 63 sesiones desde un suelo reciente; evita vender demasiado pronto al inicio de un ciclo.",
    aliases: ["Ciclo inmaduro", "Impulso post-suelo"],
  },
  deep_washout: {
    id: "deep_washout",
    label: "Lavado profundo (<18)",
    title: "¿Qué es el lavado profundo (<18)?",
    short:
      "Capitulación extrema (Score < 18 con caída anual profunda ≤ −28% y liquidez sin colapso severo) en la que el pánico ya descuenta gran parte del riesgo, permitiendo desbloquear incluso el Muro de Subidas.",
    oneLiner:
      "Capitulación extrema (Score < 18) que desbloquea compras incluso con Muro de Subidas activo.",
    aliases: [
      "Lavado profundo (<18)",
      "Lavado profundo <18",
      "Lavado profundo",
      "lavado <18",
    ],
  },
  tactical_washout: {
    id: "tactical_washout",
    label: "Lavado Táctico en V",
    title: "¿Qué es un Lavado Táctico en V?",
    short:
      "Señal verde de compra en correcciones rápidas dentro de un mercado alcista primario (SMA200 subiendo y sin techo Rojo reciente): exige pico de volatilidad (^VXN o VIX/VIX3M) ya calmado y recuperación sobre la SMA10.",
    oneLiner:
      "Compra táctica tras una sacudida rápida de volatilidad ya estabilizada dentro de una tendencia primaria alcista.",
    aliases: [
      "Lavado Táctico en V",
      "Suelo táctico en V",
      "Washout táctico en V",
      "Lavado en V",
    ],
  },
  top_canaries: {
    id: "top_canaries",
    label: "Canarios de Techo",
    title: "¿Qué son los Canarios de Techo?",
    short:
      "Cinco grietas internas tempranas que suelen avisar antes de que caiga el índice principal: pérdida de liderazgo en semiconductores (SMH/QQQ), amplitud estrecha (QQQE/QQQ), repunte de spreads de crédito HY/CCC, drenaje de liquidez/tipos reales y pérdida de impulso.",
    oneLiner:
      "5 grietas internas tempranas (semis, amplitud, crédito, liquidez/tipos e impulso) que avisan antes de un techo.",
    aliases: [
      "Canarios de Techo",
      "Canarios de techo",
      "Canarios cantando",
      "canarios activos",
    ],
  },
  top_risk: {
    id: "top_risk",
    label: "Top Risk Tech",
    title: "¿Qué es el Top Risk Tech?",
    short:
      "Termómetro 0–100 específico de riesgo de techo en tecnología (Big Tech y Semiconductores). Combina sobreextensión, divergencias de amplitud, volatilidad y confirmación técnica para graduar recortes parciales en la Sección 3.",
    oneLiner:
      "Termómetro 0–100 de riesgo de techo en Big Tech y Semis que guía los recortes parciales de la Sección 3.",
    aliases: ["Top Risk Score", "Top Risk Tech", "Top Risk"],
  },
  early_warning_tech: {
    id: "early_warning_tech",
    label: "Alerta Temprana Tech",
    title: "¿Qué es la Alerta Temprana Tech (Ámbar)?",
    short:
      "Pre-aviso táctico de techo en tecnología (persistencia de 2 sesiones) que se activa por 3 vías causales: frenazo bajo tensión (Score ≥ 74), extensión parabólica (QQQ ≥ +19% sobre SMA200) o triple grieta simultánea en euforia (Score ≥ 75). Invita a recoger beneficios parciales sin esperar al desplome.",
    oneLiner:
      "Pre-aviso Ámbar de techo tech (frenazo en altura, extensión parabólica o triple grieta en euforia).",
    aliases: ["Alerta Temprana Tech V4", "Alerta Temprana Tech", "Alerta Tech"],
  },
  chandelier_stop: {
    id: "chandelier_stop",
    label: "Stop Chandelier",
    title: "¿Qué es el Stop Chandelier?",
    short:
      "Nivel dinámico de protección de beneficios calculado por debajo del máximo reciente restando un múltiplo de la volatilidad real (ATR). Sube a medida que el precio marca nuevos máximos y nunca baja, protegiendo ganancias sin salir antes de tiempo por ruido normal.",
    oneLiner:
      "Stop dinámico basado en máximos recientes menos volatilidad (ATR) que sube con la tendencia para proteger ganancias.",
    aliases: [
      "Stop dinámico (chandelier)",
      "Stops chandelier",
      "Stop chandelier",
      "Stop Chandelier",
    ],
  },
  bear_market_rally: {
    id: "bear_market_rally",
    label: "Bear-market rally",
    title: "¿Qué es un bear-market rally?",
    short:
      "Rebote fuerte pero temporal dentro de una tendencia bajista mayor (como los repuntes de marzo o julio de 2022) que suele engañar a compradores prematuros antes de marcar nuevos mínimos mientras tipos e inflación siguen restrictivos.",
    oneLiner:
      "Rebote fuerte pero pasajero dentro de un mercado bajista (como jul-2022) antes de retomar caídas.",
    aliases: ["bear-market rally", "trampas bajistas", "trampa bajista"],
  },
};

export interface ConceptAliasEntry {
  alias: string;
  concept: ConceptDefinition;
}

/** Lista ordenada de mayor a menor longitud para priorizar frases compuestas (ej. 'Trampa Goldilocks' antes de 'Goldilocks'). */
export const CONCEPT_ALIAS_ENTRIES: ConceptAliasEntry[] = Object.values(CONCEPTS)
  .flatMap((concept) => concept.aliases.map((alias) => ({ alias, concept })))
  .sort((a, b) => b.alias.length - a.alias.length);

export const CONCEPT_BY_ALIAS_LOWER: Record<string, ConceptDefinition> =
  Object.fromEntries(
    CONCEPT_ALIAS_ENTRIES.map((e) => [e.alias.toLowerCase(), e.concept])
  );

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Patrón Unicode-safe (respeta acentos españoles) para resaltar conceptos propios en cualquier texto. */
export const CONCEPT_MATCH_PATTERN = `(?<![\\p{L}\\p{N}])(${CONCEPT_ALIAS_ENTRIES.map((e) =>
  escapeRegExp(e.alias)
).join("|")})(?![\\p{L}\\p{N}])`;

export const QUADRANT_CONCEPT_IDS = new Set([
  "goldilocks",
  "stagflation",
  "reflation",
  "disinflation",
]);

export const NO_HIKE_WALL: string[] = ["hike_wall"];

export function textContainsConcept(
  text: string | null | undefined,
  conceptId: string
): boolean {
  if (!text) return false;
  const regex = new RegExp(CONCEPT_MATCH_PATTERN, "giu");
  for (const match of text.matchAll(regex)) {
    const concept = CONCEPT_BY_ALIAS_LOWER[match[0].toLowerCase()];
    if (concept?.id === conceptId) {
      return true;
    }
  }
  return false;
}

export function getConceptFromText(text?: string | null): ConceptDefinition | null {
  if (!text) return null;
  const lower = text.toLowerCase();
  for (const entry of CONCEPT_ALIAS_ENTRIES) {
    if (lower.includes(entry.alias.toLowerCase())) {
      return entry.concept;
    }
  }
  return null;
}
