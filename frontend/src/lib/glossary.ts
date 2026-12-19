export interface GlossaryEntry {
  term: string;
  meaning: string;
}

export const MODULE_GLOSSARY: Record<string, GlossaryEntry[]> = {
  liquidity: [
    {
      term: "Liquidez Neta",
      meaning: "Dinero efectivo disponible en el sistema financiero (WALCL − TGA − RRP).",
    },
    {
      term: "WALCL",
      meaning: "Tamaño total del balance de activos de la Reserva Federal (Fed).",
    },
    {
      term: "TGA",
      meaning: "Cuenta corriente del Tesoro de EE. UU. en la Fed; cuando sube, retira liquidez del mercado.",
    },
    {
      term: "RRP",
      meaning: "Facilidad Reverse Repo nocturna; liquidez aparcada en la Fed por fondos monetarios.",
    },
    {
      term: "NFCI",
      meaning: "Índice de condiciones financieras de la Fed de Chicago (<0 holgadas, >0 tensión).",
    },
    {
      term: "RoC 3M",
      meaning: "Variación porcentual acumulada durante los últimos 3 meses.",
    },
  ],
  real_rates: [
    {
      term: "DFII10",
      meaning: "Tipo de interés real a 10 años en EE. UU. (bono TIPS, descontada la inflación).",
    },
    {
      term: "EFFR",
      meaning: "Tipo de interés oficial efectivo a un día fijado por la Reserva Federal.",
    },
    {
      term: "DGS2",
      meaning: "Rentabilidad del bono del Tesoro a 2 años; anticipa los próximos movimientos de la Fed.",
    },
    {
      term: "DGS2 − EFFR",
      meaning: "Sesgo implícito de la Fed: negativo descuenta recortes (dovish), positivo descuenta subidas (hawkish).",
    },
    {
      term: "T10Y2Y",
      meaning: "Diferencial entre el bono a 10 años y el de 2 años; por debajo de 0 indica curva invertida.",
    },
    {
      term: "pb / bp",
      meaning: "Puntos básicos: 100 pb equivalen a 1 punto porcentual (1,00%).",
    },
  ],
  economic_growth: [
    {
      term: "CFNAI-MA3",
      meaning: "Índice agregado de 85 indicadores de la Fed de Chicago (0 = media histórica, ≤ −0,70 = riesgo recesivo).",
    },
    {
      term: "INDPRO (YoY)",
      meaning: "Producción industrial de EE. UU. en tasa interanual (Year-over-Year).",
    },
    {
      term: "Permisos Vivienda",
      meaning: "Licencias de nueva construcción residencial (PERMIT); indicador adelantado del ciclo económico.",
    },
    {
      term: "ICSA 4S",
      meaning: "Media de 4 semanas de peticiones iniciales de subsidio por desempleo (en miles).",
    },
    {
      term: "WEI (Weekly Economic Index)",
      meaning: "Índice semanal de actividad real de la Fed de Dallas/NY (10 series de alta frecuencia escaladas a crecimiento anualizado del PIB).",
    },
    {
      term: "Regla de Sahm",
      meaning: "Repunte de la media de 3 meses del paro frente a su mínimo de 12 meses; ≥ 0,50 señala recesión.",
    },
  ],
  inflation: [
    {
      term: "Core PCE",
      meaning: "Inflación subyacente del consumo personal (sin energía ni alimentos); referencia oficial de la Fed (objetivo 2%).",
    },
    {
      term: "PCE 3M anual.",
      meaning: "Ritmo de inflación de los últimos 3 meses proyectado a un año; detecta giros antes que la tasa anual.",
    },
    {
      term: "Core CPI",
      meaning: "Índice de Precios al Consumo subyacente en variación interanual.",
    },
    {
      term: "T5YIE (Breakeven 5A)",
      meaning: "Inflación media anual que descuenta el mercado de bonos para los próximos 5 años.",
    },
    {
      term: "T5YIFR (5Y5Y Forward)",
      meaning: "Expectativa de inflación a largo plazo descontada para el tramo entre los años 5 y 10.",
    },
  ],
  price_of_risk: [
    {
      term: "OAS",
      meaning: "Option-Adjusted Spread: prima de riesgo (en pb) exigida a un bono corporativo sobre un bono del Tesoro.",
    },
    {
      term: "HY OAS",
      meaning: "Diferencial de deuda High Yield (bonos de alto rendimiento y mayor riesgo de impago).",
    },
    {
      term: "BBB OAS",
      meaning: "Diferencial del tramo más bajo del grado de inversión (empresas solventes de calidad media).",
    },
    {
      term: "CCC OAS",
      meaning: "Diferencial de deuda distressed (calificación CCC o inferior); suele tensionarse primero en crisis.",
    },
    {
      term: "Baa−10Y (Moody's)",
      meaning: "Diferencial diario entre bonos corporativos grado de inversión Moody's Baa y el Tesoro a 10 años; aporta historial completo de 10+ años frente a la ventana de 3 años de los OAS.",
    },
    {
      term: "STLFSI4",
      meaning: "Índice semanal de estrés financiero de la Fed de St. Louis (0 = normal, > +1,5 = estrés severo).",
    },
    {
      term: "SLOOS C&I",
      meaning: "Encuesta de la Fed sobre endurecimiento de préstamos bancarios a empresas (>0 = bancos más restrictivos).",
    },
    {
      term: "HYG/IEF y EMB/IEF",
      meaning: "Fuerza relativa de crédito High Yield (HYG) y deuda emergente (EMB) frente a bonos del Tesoro (IEF).",
    },
  ],
  tech_extension: [
    {
      term: "QQQ",
      meaning: "ETF que replica el índice Nasdaq-100 (principales tecnológicas de EE. UU.).",
    },
    {
      term: "SMH",
      meaning: "ETF de semiconductores; termómetro muy sensible al ciclo tecnológico y de IA.",
    },
    {
      term: "SMA 200",
      meaning: "Media móvil simple de 200 sesiones (~10 meses); referencia principal de tendencia a largo plazo.",
    },
    {
      term: "IWF / IWD",
      meaning: "Ratio entre acciones de crecimiento (Growth, IWF) y valor (Value, IWD), normalizado 0–100 en 2 años.",
    },
  ],
  market_breadth: [
    {
      term: "RSP / SPY",
      meaning: "S&P 500 equiponderado (RSP) frente al S&P 500 tradicional (SPY); si sube, participan más compañías.",
    },
    {
      term: "QQQE / QQQ",
      meaning: "Nasdaq-100 equiponderado (QQQE) frente al tradicional (QQQ); si cae en máximos hay concentración.",
    },
    {
      term: "Sectores US > SMA 200",
      meaning: "Porcentaje de los 11 sectores del S&P 500 en tendencia alcista sobre su media de 200 sesiones.",
    },
    {
      term: "Global BofA > SMA 200",
      meaning: "Porcentaje de los 12 grandes mercados bursátiles internacionales (regla global BofA) por encima de su media de 200 días.",
    },
  ],
  volatility: [
    {
      term: "^VXN",
      meaning: "Volatilidad implícita a 30 días del Nasdaq-100 (<17 complacencia, >32 pánico).",
    },
    {
      term: "^VIX / ^VIX3M",
      meaning: "Ratio entre volatilidad implícita a 1 mes (^VIX) y a 3 meses (^VIX3M) del S&P 500.",
    },
    {
      term: "Contango (< 1,0)",
      meaning: "Situación normal: calma a corto plazo frente a 3 meses. Por debajo de 0,85 indica complacencia alta.",
    },
    {
      term: "Backwardation (> 1,0)",
      meaning: "Curva invertida: el miedo inmediato supera al de 3 meses; señal clásica de pánico y suelos tácticos.",
    },
  ],
  cyclicals_defensives: [
    {
      term: "Cíclicos / Defensivos",
      meaning: "Sectores ligados al ciclo (XLY, XLI, XLF, XLK, XLB) frente a refugio (XLP, XLU, XLV) en escala 0–100 (2A).",
    },
    {
      term: "MA5",
      meaning: "Media móvil de 5 sesiones para suavizar el ruido diario del indicador.",
    },
    {
      term: "SPY / TLT",
      meaning: "Bolsa de EE. UU. (SPY) frente a bonos del Tesoro a largo plazo (TLT); mide apetito por riesgo.",
    },
    {
      term: "EEM / SPY",
      meaning: "Bolsas emergentes (EEM) frente a bolsa de EE. UU. (SPY); refleja flujos globales de riesgo.",
    },
    {
      term: "XLK / XLP",
      meaning: "Tecnología (XLK) frente a consumo básico defensivo (XLP).",
    },
    {
      term: "P2A",
      meaning: "Percentil dentro del rango de los últimos 2 años (0% = mínimo reciente, 100% = máximo reciente).",
    },
  ],
  backtest: [
    {
      term: "Sin look-ahead bias",
      meaning: "Cálculo estrictamente causal: cada fecha usa únicamente los datos ya publicados ese día.",
    },
    {
      term: "Retorno +3M / +6M",
      meaning: "Rentabilidad media obtenida por el activo 3 y 6 meses después de cada señal histórica.",
    },
    {
      term: "Escala Log / Lineal",
      meaning: "La escala logarítmica muestra cambios porcentuales equivalentes a igual altura visual.",
    },
    {
      term: "QQQ · SMH · SPY",
      meaning: "ETFs de referencia para Nasdaq-100 (QQQ), Semiconductores (SMH) y S&P 500 (SPY).",
    },
  ],
};
