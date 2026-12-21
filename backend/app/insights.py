"""Analítica estratégica y táctica para MacroCompass (Bloques 1 y 2).

Genera de forma estrictamente causal (salvo estadísticas ex-post del backtest):
  1. Matriz de 4 regímenes macro (Crecimiento × Inflación).
  2. Mapa de sesgos estratégicos por clase de activo.
  3. Radar táctico: momentum de señal, proximidad a umbrales, freno monetario y plan de tramos.
  4. Contexto global diario: Dólar EE. UU. (UUP) y ratio Cobre/Oro (CPER / GLD).
  5. Δ 1M, contribución ponderada y frescura de datos por módulo.
  6. Métricas de riesgo real en backtest (Hit Rate, Max Drawdown 3M y tabla de episodios).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def _clean_float(val: Any, digits: int = 2) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, digits)


def _col_or_nan(df: pd.DataFrame, col: str) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").astype(float)
    return pd.Series(np.nan, index=df.index, dtype=float, name=col)


def _delta_days_ago(series: pd.Series, days: int) -> float | None:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 2:
        return None
    last_dt = s.index[-1]
    prior = s[s.index <= last_dt - pd.Timedelta(days=days)]
    if prior.empty:
        return None
    return float(s.iloc[-1] - prior.iloc[-1])


def _last_change_date(series: pd.Series) -> str | None:
    """Devuelve la fecha más reciente en que cambió el valor de una serie (útil para series con ffill)."""
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return None
    changed = s[s.diff().abs().fillna(1.0) > 1e-12]
    if changed.empty:
        return pd.Timestamp(s.index[-1]).strftime("%Y-%m-%d")
    return pd.Timestamp(changed.index[-1]).strftime("%Y-%m-%d")


def build_signal_score_disclaimer(
    signal: str | None,
    subtype: str | None,
    score: float | None,
    *,
    macro_score: float | None = None,
    cap_max: float = 25.0,
    euph_min: float = 76.0,
) -> dict[str, Any]:
    """Devuelve aviso/disclaimer cuando una alerta de compra, venta o techo salta fuera de Capitulación (<25) o Euforia (≥76)."""
    if not signal or signal == "none" or score is None or math.isnan(float(score)):
        return {
            "off_extreme_zone": False,
            "score_disclaimer_short": None,
            "score_disclaimer": None,
        }

    sc = float(score)
    mac = float(macro_score) if (macro_score is not None and not math.isnan(float(macro_score))) else None
    sub = str(subtype or "")

    if signal == "red" and sc < euph_min:
        if mac is not None and mac >= 80.0:
            return {
                "off_extreme_zone": True,
                "score_disclaimer_short": "Score fuera de Euforia (giro tras techo / Macro ≥ 80)",
                "score_disclaimer": (
                    f"Aviso: el score actual ({sc:.1f}) está por debajo de Euforia (≥{euph_min:.0f}), "
                    f"pero la venta se confirma por giro bajista y ruptura técnica bajo sobrecalentamiento macro extremo (Macro {mac:.1f})."
                ),
            }
        return {
            "off_extreme_zone": True,
            "score_disclaimer_short": f"Score fuera de Euforia (giro confirmado tras techo ≥{euph_min:.0f})",
            "score_disclaimer": (
                f"Aviso: el score actual ({sc:.1f}) ya ha cedido por debajo de Euforia (≥{euph_min:.0f}); "
                "es normal en una venta confirmada porque la alerta espera a que el precio rompa soporte y el score gire tras haber tocado zona de techo."
            ),
        }

    if signal == "green" and sc >= cap_max:
        if sub == "tactical_washout_buy":
            if sc > 48.0 and mac is not None and mac >= 55.0:
                return {
                    "off_extreme_zone": True,
                    "score_disclaimer_short": "Score fuera de Capitulación (lavado táctico en Mercado con Macro alta)",
                    "score_disclaimer": (
                        f"Aviso: el score compuesto ({sc:.1f}) sigue en zona neutral porque el bloque Macro ({mac:.1f}) permanece elevado, "
                        "pero el bloque Mercado sufrió un lavado rápido de pánico/volatilidad ya estabilizado sobre SMA10 dentro de una tendencia primaria alcista."
                    ),
                }
            return {
                "off_extreme_zone": True,
                "score_disclaimer_short": "Score fuera de Capitulación (lavado táctico en V)",
                "score_disclaimer": (
                    f"Aviso: el score actual ({sc:.1f}) no ha entrado en Capitulación (<{cap_max:.0f}); "
                    "esta compra responde a un Lavado Táctico en V por pico rápido de volatilidad ya calmado dentro de una tendencia primaria alcista."
                ),
            }
        return {
            "off_extreme_zone": True,
            "score_disclaimer_short": "Score fuera de Capitulación (giro confirmado tras suelo)",
            "score_disclaimer": (
                f"Aviso: el score actual ({sc:.1f}) ya ha salido de Capitulación (<{cap_max:.0f}); "
                "la compra confirmada espera a que el pánico frene y el precio gire al alza para evitar atrapar un cuchillo cayendo."
            ),
        }

    if signal == "amber" and sc < euph_min:
        return {
            "off_extreme_zone": True,
            "score_disclaimer_short": "Score fuera de Euforia (pre-aviso por extensión tech)",
            "score_disclaimer": (
                f"Aviso: el score actual ({sc:.1f}) aún no alcanza Euforia (≥{euph_min:.0f}); "
                "esta alerta temprana avisa de sobreextensión y fragilidad interna en tech/semis antes de un posible techo global."
            ),
        }

    return {
        "off_extreme_zone": False,
        "score_disclaimer_short": None,
        "score_disclaimer": None,
    }


# ======================================================================
# 1. CUADRANTE MACRO (CRECIMIENTO × INFLACIÓN)
# ======================================================================

_QUADRANT_LABELS: dict[str, str] = {
    "goldilocks": "Goldilocks",
    "reflation": "Reflación",
    "stagflation": "Estanflación",
    "disinflation": "Desinflación / Enfriamiento",
}


def _quadrant_key(growth_up: bool, inflation_up: bool) -> str:
    if growth_up and not inflation_up:
        return "goldilocks"
    if growth_up and inflation_up:
        return "reflation"
    if (not growth_up) and inflation_up:
        return "stagflation"
    return "disinflation"


def _weighted_axis(parts: list[tuple[pd.Series, float]], index: pd.Index) -> pd.Series:
    """Media ponderada fila a fila que renormaliza los pesos de los componentes disponibles."""
    num = pd.Series(0.0, index=index, dtype=float)
    den = pd.Series(0.0, index=index, dtype=float)
    for s, w in parts:
        valid = s.notna()
        num = num + s.fillna(0.0) * w
        den = den + valid.astype(float) * w
    return pd.Series(np.where(den > 0, num / den.replace(0.0, np.nan), np.nan), index=index, dtype=float)


def compute_growth_inflation_axes(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Ejes continuos (≈ −2 a +2) de Crecimiento (incl. pulso industrial Cobre/Oro) e Inflación, estrictamente causales.

    Eje Crecimiento > 0 = expansión; Eje Inflación > 0 = inflación alta o reacelerando.
    """
    idx = df.index
    cfnai = _col_or_nan(df, "cfnai")
    indpro = _col_or_nan(df, "indpro_yoy_pct")
    permits = _col_or_nan(df, "permit_yoy_pct")
    icsa_gap = _col_or_nan(df, "icsa_vs_52w_min_pct")
    sahm = _col_or_nan(df, "sahm")
    wei = _col_or_nan(df, "wei")
    wei_4w = _col_or_nan(df, "wei_4w_ma")
    wei_eff = wei_4w.where(wei_4w.notna(), wei)
    wei_axis = ((wei_eff - 1.5) / 1.5).clip(-2.0, 2.0)

    cg_3m = _col_or_nan(df, "copper_gold_roc_3m_pct")
    cg_dist = _col_or_nan(df, "copper_gold_dist_sma200_pct")
    cper_3m = _col_or_nan(df, "cper_roc_3m_pct")
    copper_axis = _weighted_axis(
        [
            ((cg_3m / 7.0).clip(-2.0, 2.0), 0.50),
            ((cg_dist / 7.0).clip(-2.0, 2.0), 0.25),
            ((cper_3m / 12.0).clip(-2.0, 2.0), 0.25),
        ],
        idx,
    )

    growth = _weighted_axis(
        [
            (((cfnai + 0.15) / 0.35).clip(-2.0, 2.0), 0.28),
            ((indpro / 2.0).clip(-2.0, 2.0), 0.15),
            ((permits / 10.0).clip(-2.0, 2.0), 0.13),
            ((1.0 - icsa_gap / 10.0).clip(-2.0, 2.0), 0.12),
            (wei_axis, 0.14),
            (copper_axis, 0.18),
        ],
        idx,
    )
    # La Regla de Sahm activada fuerza el eje a contracción
    growth = growth.where(~(sahm >= 0.50), np.minimum(growth.fillna(-1.0), -1.0))

    pce = _col_or_nan(df, "core_pce_yoy_pct")
    pce_3m = _col_or_nan(df, "core_pce_3m_ann_pct")
    t5yie = _col_or_nan(df, "t5yie")
    t5yie_chg = _col_or_nan(df, "t5yie_chg_3m_bp")

    inflation = _weighted_axis(
        [
            (((pce - 2.6) / 0.4).clip(-2.0, 2.0), 0.40),
            (((pce_3m - 2.8) / 0.6).clip(-2.0, 2.0), 0.30),
            (((t5yie - 2.4) / 0.25).clip(-2.0, 2.0), 0.20),
            ((t5yie_chg / 25.0).clip(-2.0, 2.0), 0.10),
        ],
        idx,
    )
    return growth, inflation


def build_macro_quadrant(scored: pd.DataFrame, latest: pd.Series) -> dict[str, Any]:
    """Clasifica el entorno económico en uno de 4 cuadrantes causales (Crecimiento × Inflación).

    Integra señal adelantada de Cobre (CPER/GLD) en el eje de crecimiento, expone trayectoria 3M,
    corrige detección de deriva hacia la frontera y añade el 3er eje de Condiciones Financieras (M5 + Cobre + Dólar).
    """
    cfnai = _clean_float(latest.get("cfnai"), 2)
    cfnai_3m = _delta_days_ago(_col_or_nan(scored, "cfnai"), 90)
    indpro_yoy = _clean_float(latest.get("indpro_yoy_pct"), 1)
    sahm = _clean_float(latest.get("sahm"), 2)
    permits_yoy = _clean_float(latest.get("permit_yoy_pct"), 1)
    wei_now = _clean_float(latest.get("wei_4w_ma"), 2)
    if wei_now is None:
        wei_now = _clean_float(latest.get("wei"), 2)
    wei_axis_now = (
        round(max(-2.0, min(2.0, (wei_now - 1.5) / 1.5)), 2)
        if wei_now is not None
        else None
    )

    pce_yoy = _clean_float(latest.get("core_pce_yoy_pct"), 2)
    pce_3m = _clean_float(latest.get("core_pce_3m_ann_pct"), 2)
    t5yie = _clean_float(latest.get("t5yie"), 2)
    t5yie_3m_bp = _clean_float(latest.get("t5yie_chg_3m_bp"), 0)

    cg_3m = _clean_float(latest.get("copper_gold_roc_3m_pct"), 1)
    cg_dist = _clean_float(latest.get("copper_gold_dist_sma200_pct"), 1)
    cper_3m = _clean_float(latest.get("cper_roc_3m_pct"), 1)
    uup_pct = _clean_float(latest.get("uup_2y_pct"), 0)
    uup_3m = _clean_float(latest.get("uup_roc_3m_pct"), 1)
    m5_now = _clean_float(latest.get("score_price_of_risk"), 1)
    m1_now = _clean_float(latest.get("score_liquidity"), 1)

    growth_s, infl_s = compute_growth_inflation_axes(scored)
    g_valid = growth_s.dropna()
    i_valid = infl_s.dropna()
    g_now = float(g_valid.iloc[-1]) if not g_valid.empty else None
    i_now = float(i_valid.iloc[-1]) if not i_valid.empty else None
    g_prev = float(g_valid.iloc[-64]) if len(g_valid) >= 64 else None
    i_prev = float(i_valid.iloc[-64]) if len(i_valid) >= 64 else None

    # Componente mensual puro vs pulso diario de Cobre (para detectar divergencia macro retrasado vs mercado real)
    monthly_parts: list[tuple[float, float]] = []
    if cfnai is not None:
        monthly_parts.append((max(-2.0, min(2.0, (cfnai + 0.15) / 0.35)), 0.28))
    if indpro_yoy is not None:
        monthly_parts.append((max(-2.0, min(2.0, indpro_yoy / 2.0)), 0.15))
    if permits_yoy is not None:
        monthly_parts.append((max(-2.0, min(2.0, permits_yoy / 10.0)), 0.13))
    icsa_gap_now = _clean_float(latest.get("icsa_vs_52w_min_pct"), 1)
    if icsa_gap_now is not None:
        monthly_parts.append((max(-2.0, min(2.0, 1.0 - icsa_gap_now / 10.0)), 0.12))
    growth_monthly_now = (
        round(sum(v * w for v, w in monthly_parts) / sum(w for _, w in monthly_parts), 2)
        if monthly_parts
        else None
    )

    copper_parts: list[tuple[float, float]] = []
    if cg_3m is not None:
        copper_parts.append((max(-2.0, min(2.0, cg_3m / 7.0)), 0.50))
    if cg_dist is not None:
        copper_parts.append((max(-2.0, min(2.0, cg_dist / 7.0)), 0.25))
    if cper_3m is not None:
        copper_parts.append((max(-2.0, min(2.0, cper_3m / 12.0)), 0.25))
    copper_axis_now = (
        round(sum(v * w for v, w in copper_parts) / sum(w for _, w in copper_parts), 2)
        if copper_parts
        else None
    )

    # Eje Crecimiento: continuo con respaldo binario si faltan datos
    if g_now is not None:
        growth_up = g_now >= 0.0
    elif sahm is not None and sahm >= 0.50:
        growth_up = False
    elif cfnai is not None:
        growth_up = (cfnai >= -0.15) or (cfnai >= -0.35 and cfnai_3m is not None and cfnai_3m >= 0.15)
    elif indpro_yoy is not None:
        growth_up = indpro_yoy >= 0.0
    else:
        growth_up = True

    # Eje Inflación: continuo con respaldo binario si faltan datos
    if i_now is not None:
        inflation_up = i_now >= 0.0
    elif pce_yoy is not None:
        sticky_high = pce_yoy >= 2.6
        reaccelerating = (pce_3m is not None and pce_3m >= 2.8 and pce_3m > pce_yoy + 0.15)
        breakeven_hot = (t5yie is not None and t5yie >= 2.55) or (t5yie_3m_bp is not None and t5yie_3m_bp >= 25)
        inflation_up = sticky_high or reaccelerating or breakeven_hot
    elif t5yie is not None:
        inflation_up = t5yie >= 2.50
    else:
        inflation_up = False

    # --- 3er eje: Condiciones Financieras, Crédito (M5), Cobre (CPER/GLD) y Dólar (UUP) ---
    copper_cooling = bool(
        (cg_3m is not None and cg_3m <= -4.0)
        or (cper_3m is not None and cper_3m <= -8.0)
        or (copper_axis_now is not None and copper_axis_now <= -0.55)
    )
    copper_heating = bool(
        (cg_3m is not None and cg_3m >= 4.0 and (cper_3m is None or cper_3m >= 2.0))
        or (copper_axis_now is not None and copper_axis_now >= 0.60)
    )
    dollar_tight = bool((uup_pct is not None and uup_pct >= 85.0) or (uup_3m is not None and uup_3m >= 4.0))
    credit_stressed = bool(m5_now is not None and m5_now < 35.0)
    credit_caution = bool(m5_now is not None and m5_now < 48.0)
    liq_tight = bool(m1_now is not None and m1_now < 42.0)

    stress_active = bool(
        credit_stressed
        or (copper_cooling and (dollar_tight or credit_caution or liq_tight))
    )
    caution_active = bool(not stress_active and (copper_cooling or credit_caution or dollar_tight))
    supportive_active = bool(
        not stress_active
        and not caution_active
        and (copper_heating or (m5_now is not None and m5_now >= 58.0))
    )

    lens_metrics_parts: list[str] = []
    if m5_now is not None:
        lens_metrics_parts.append(f"Crédito M5 {m5_now:.0f}/100")
    if cg_3m is not None:
        lens_metrics_parts.append(f"Cobre/Oro {cg_3m:+.1f}% 3M")
    if cper_3m is not None:
        lens_metrics_parts.append(f"CPER {cper_3m:+.1f}%")
    if uup_pct is not None:
        lens_metrics_parts.append(f"Dólar P{uup_pct:.0f}")

    copper_div_monthly = bool(
        growth_monthly_now is not None
        and copper_axis_now is not None
        and growth_monthly_now >= 0.15
        and copper_axis_now <= -0.45
    )

    if stress_active:
        fin_status, fin_tone = "stress", "red"
        fin_label = "3er eje · Estrés financiero y cobre débil"
        fin_note = (
            "Los datos mensuales aún lucen más benignos, pero el mercado diario (Crédito M5, Cobre y Dólar fuerte) "
            "marca tensión de liquidez: no perseguir beta cíclica ni semiconductores hasta confirmación de giro."
            if (growth_up or copper_div_monthly)
            else "Crédito, Cobre y liquidez confirman tensión financiera: priorizar preservación, bonos reales (TIPS/IEF) y compras solo tras confirmación de giro."
        )
    elif caution_active:
        fin_status, fin_tone = "caution", "amber"
        fin_label = "3er eje · Presión en cobre / dólar"
        fin_note = (
            "El pulso diario del cobre o la fortaleza del dólar avisan de menor tracción antes que los datos mensuales (M3): "
            "exigir calidad de balance y evitar compras por inercia en cíclicos."
        )
    elif supportive_active:
        fin_status, fin_tone = "supportive", "green"
        fin_label = "3er eje · Cobre y crédito apoyan"
        fin_note = (
            "El pulso industrial diario del cobre y un crédito tranquilo respaldan la lectura macro: "
            "entorno constructivo para rotación cíclica y líderes de crecimiento."
        )
    else:
        fin_status, fin_tone = "neutral", "slate"
        fin_label = "3er eje · Condiciones equilibradas"
        fin_note = (
            "Crédito corporativo, cobre y dólar cotizan en rango estable sin contradecir el cuadrante macro."
        )

    financial_lens = {
        "status": fin_status,
        "label": fin_label,
        "tone": fin_tone,
        "stress_active": stress_active,
        "copper_cooling": copper_cooling,
        "copper_heating": copper_heating,
        "dollar_tight": dollar_tight,
        "copper_divergence": copper_div_monthly,
        "metrics": " · ".join(lens_metrics_parts) if lens_metrics_parts else "N/D",
        "note": fin_note,
    }

    if growth_up and not inflation_up:
        key = "goldilocks"
        label = "Goldilocks"
        tone = "green"
        summary = (
            "Crecimiento económico resistente combinado con inflación controlada: el entorno históricamente más favorable "
            "para activos de crecimiento, tecnología y expansión de múltiplos."
        )
        leaders = (
            ["Bonos reales / Calidad (TIPS, IEF)", "Liquidez táctica esperando confirmación de giro"]
            if stress_active
            else ["Tech y Semiconductores (QQQ, SMH)", "Bolsa EE. UU. (SPY)", "Crédito Corporativo"]
        )
        laggards = (
            ["Cíclicos apalancados", "Beta alta sin confirmación de suelo"]
            if stress_active
            else ["Exceso de liquidez", "Defensivos puros"]
        )
    elif growth_up and inflation_up:
        key = "reflation"
        label = "Reflación"
        tone = "amber"
        summary = (
            "Los datos mensuales siguen en Reflación (crecimiento > 0 con inflación alta), pero el 3er eje de crédito y cobre "
            "muestra estrés financiero: la Fed tiene poco margen y conviene esperar confirmación antes de rotar a cíclicos."
            if stress_active
            else "La economía crece pero las presiones de precios siguen altas o repuntando: la Fed tiene menos margen para bajar tipos, "
            "lo que favorece rotación cíclica y penaliza la duración larga en bonos."
        )
        leaders = (
            ["Bonos reales / Duración media (TIPS, IEF)", "Liquidez remunerada (T-Bills)", "Calidad defensiva hasta confirmar giro"]
            if stress_active
            else ["Cíclicos e Industria (XLI, XLF)", "Semiconductores / Energía", "Activos reales / Materias primas"]
        )
        laggards = (
            ["Cíclicos y Semis en caída sin suelo confirmado", "Bonos largos (TLT)"]
            if stress_active
            else ["Bonos largos del Tesoro (TLT)", "Growth muy caro en múltiplos"]
        )
    elif (not growth_up) and inflation_up:
        key = "stagflation"
        label = "Estanflación"
        tone = "red"
        summary = (
            "Combinación incómoda de enfriamiento económico (confirmado por datos reales o caída del cobre) con inflación pegajosa: "
            "los márgenes se estrechan y la Fed tarda más en rescatar. Priorizar liquidez, bonos reales y compras muy pacientes."
        )
        leaders = ["Liquidez / Renta fija corta", "Bonos ligados a inflación (TIPS)", "Defensivos de calidad (XLP, XLV)"]
        laggards = ["Beta alta sin beneficios", "Bonos largos (TLT)", "Cíclicos apalancados"]
    else:
        key = "disinflation"
        label = "Desinflación / Enfriamiento"
        tone = "teal"
        summary = (
            "La actividad se enfría mientras la inflación cede: la Fed recupera capacidad para recortar tipos. "
            "Los bonos del Tesoro vuelven a actuar como cobertura y conviene preparar compras escalonadas en calidad tech."
        )
        leaders = ["Bonos del Tesoro (IEF, TLT)", "Calidad defensiva (XLV, XLU)", "Compras escalonadas en QQQ si se confirma giro"]
        laggards = ["Cíclicos sensibles al crédito", "Small caps apalancadas"]

    g_parts = []
    if cfnai is not None:
        g_parts.append(f"CFNAI {cfnai:+.2f}")
    if wei_now is not None:
        g_parts.append(f"WEI {wei_now:+.2f}%")
    if indpro_yoy is not None:
        g_parts.append(f"INDPRO {indpro_yoy:+.1f}%")
    if permits_yoy is not None:
        g_parts.append(f"Permisos {permits_yoy:+.1f}%")
    if sahm is not None:
        g_parts.append(f"Sahm {sahm:.2f}")
    if cg_3m is not None:
        g_parts.append(f"Cobre/Oro {cg_3m:+.1f}% 3M")
    if cper_3m is not None:
        g_parts.append(f"CPER {cper_3m:+.1f}%")

    i_parts = []
    if pce_yoy is not None:
        i_parts.append(f"Core PCE {pce_yoy:.2f}%")
    if pce_3m is not None:
        i_parts.append(f"3M anual. {pce_3m:.2f}%")
    if t5yie is not None:
        i_parts.append(f"Breakeven 5A {t5yie:.2f}%")

    # --- Confianza, frontera, deriva corregida y trayectoria 3M ---
    confidence = None
    frontier = {"active": False, "label": None, "text": None}
    drift = None
    position = None
    position_3m = None
    if g_now is not None and i_now is not None:
        m = min(abs(g_now), abs(i_now))
        if m >= 0.6:
            conf_key, conf_label = "alta", "Confianza alta"
            conf_text = "Ambos ejes están claramente lejos de la frontera: la clasificación es robusta."
        elif m >= 0.3:
            conf_key, conf_label = "media", "Confianza media"
            conf_text = "Uno de los ejes está a distancia moderada de la frontera: clasificación razonable pero revisable."
        else:
            conf_key, conf_label = "baja", "Confianza baja"
            conf_text = "Uno de los ejes está casi en cero: el entorno puede cambiar de cuadrante con un solo dato."
        confidence = {"key": conf_key, "label": conf_label, "score": round(m, 2), "text": conf_text}

        weak_is_growth = abs(g_now) <= abs(i_now)
        weak_val = abs(g_now) if weak_is_growth else abs(i_now)
        if weak_val < 0.3:
            other_key = (
                _quadrant_key(not growth_up, inflation_up) if weak_is_growth else _quadrant_key(growth_up, not inflation_up)
            )
            axis_name = "Crecimiento" if weak_is_growth else "Inflación"
            frontier = {
                "active": True,
                "label": f"{label} ↔ {_QUADRANT_LABELS[other_key]}",
                "other_key": other_key,
                "text": (
                    f"El eje de {axis_name} está en {(g_now if weak_is_growth else i_now):+.2f} (casi en la frontera): "
                    f"un par de datos flojos/fuertes moverían el entorno a {_QUADRANT_LABELS[other_key]}. "
                    "Diversificar la apuesta entre ambos cuadrantes en lugar de ir 'all-in' a uno."
                ),
            }

        position = {"x": round(max(-2.0, min(2.0, g_now)), 2), "y": round(max(-2.0, min(2.0, i_now)), 2)}

        if g_prev is not None and i_prev is not None:
            position_3m = {"x": round(max(-2.0, min(2.0, g_prev)), 2), "y": round(max(-2.0, min(2.0, i_prev)), 2)}
            dg = round(g_now - g_prev, 2)
            di = round(i_now - i_prev, 2)
            proj_key = _quadrant_key((g_now + dg) >= 0.0, (i_now + di) >= 0.0)
            eroding_g = (g_now >= 0.0 and dg <= -0.10) or (g_now < 0.0 and dg >= 0.10)
            eroding_i = (i_now >= 0.0 and di <= -0.10) or (i_now < 0.0 and di >= 0.10)
            g_word = "mejora" if dg > 0.1 else ("empeora" if dg < -0.1 else "estable")
            i_word = "repunta" if di > 0.1 else ("cede" if di < -0.1 else "estable")

            if proj_key != key:
                tgt_key = proj_key
                consolidating = False
                d_text = (
                    f"En 3 meses el crecimiento {g_word} ({dg:+.2f}) y la inflación {i_word} ({di:+.2f}): "
                    f"si la tendencia continúa, el entorno deriva hacia {_QUADRANT_LABELS[tgt_key]}."
                )
            elif eroding_g or eroding_i:
                # Un eje retrocede ≥0.10 hacia la frontera cero aunque no la cruce en 1 paso: NO se consolida
                if eroding_g and eroding_i:
                    # Elegir el eje que más erosiona respecto a su distancia al cero
                    g_ratio = abs(dg) / max(abs(g_now), 0.15)
                    i_ratio = abs(di) / max(abs(i_now), 0.15)
                    tgt_key = (
                        _quadrant_key(not growth_up, inflation_up)
                        if g_ratio >= i_ratio
                        else _quadrant_key(growth_up, not inflation_up)
                    )
                elif eroding_g:
                    tgt_key = _quadrant_key(not growth_up, inflation_up)
                else:
                    tgt_key = _quadrant_key(growth_up, not inflation_up)
                consolidating = False
                d_text = (
                    f"En 3 meses el crecimiento {g_word} ({dg:+.2f}) y la inflación {i_word} ({di:+.2f}): "
                    f"el margen se estrecha y el ciclo pierde tracción hacia {_QUADRANT_LABELS[tgt_key]}."
                )
            else:
                tgt_key = key
                consolidating = True
                d_text = (
                    f"En 3 meses el crecimiento {g_word} ({dg:+.2f}) y la inflación {i_word} ({di:+.2f}): "
                    f"si la tendencia continúa, {label} se consolida."
                )
            drift = {
                "growth_3m_delta": round(dg, 2),
                "inflation_3m_delta": round(di, 2),
                "toward_key": tgt_key,
                "toward_label": _QUADRANT_LABELS[tgt_key],
                "consolidating": consolidating,
                "text": d_text,
            }

    return {
        "key": key,
        "label": label,
        "tone": tone,
        "growth_up": growth_up,
        "growth_state": "Expansión / Estable" if growth_up else "Desaceleración / Contracción",
        "inflation_up": inflation_up,
        "inflation_state": "Alta / Pegajosa" if inflation_up else "Controlada / Bajando",
        "summary": summary,
        "leaders": leaders,
        "laggards": laggards,
        "growth_metrics": " · ".join(g_parts) if g_parts else "N/D",
        "inflation_metrics": " · ".join(i_parts) if i_parts else "N/D",
        "growth_axis": round(g_now, 2) if g_now is not None else None,
        "growth_monthly_axis": growth_monthly_now,
        "wei": wei_now,
        "wei_axis": wei_axis_now,
        "copper_axis": copper_axis_now,
        "inflation_axis": round(i_now, 2) if i_now is not None else None,
        "confidence": confidence,
        "frontier": frontier,
        "drift": drift,
        "position": position,
        "position_3m": position_3m,
        "financial_lens": financial_lens,
    }


# ======================================================================
# 2. MAPA DE SESGOS ESTRATÉGICOS POR CLASE DE ACTIVO
# ======================================================================

_BASE_PORTFOLIO_WEIGHTS: dict[str, int] = {
    "tech": 25,
    "broad_equity": 30,
    "defensives": 15,
    "bonds": 20,
    "cash": 10,
}


def _allocate_zero_sum_deltas(
    rows: list[dict[str, Any]],
) -> None:
    """Asigna delta_pct entero (suma 0) y target_weight_pct (suma 100, >=0) coherente con stance."""
    ow_rows = [r for r in rows if r["stance"] == "sobreponderar"]
    uw_rows = [r for r in rows if r["stance"] == "infraponderar"]
    for r in rows:
        r["base_weight_pct"] = _BASE_PORTFOLIO_WEIGHTS.get(r["id"], 20)
        r["delta_pct"] = 0
        r["target_weight_pct"] = r["base_weight_pct"]

    if not ow_rows or not uw_rows:
        return

    max_uw_cap = sum(int(r["base_weight_pct"]) for r in uw_rows)
    desired = 15 if (len(ow_rows) >= 3 or len(uw_rows) >= 3) else 10
    budget = min(desired, max_uw_cap)
    # Garantizar al menos 1 punto por cada fila OW/UW
    min_needed = max(len(ow_rows), len(uw_rows))
    if budget < min_needed:
        budget = min(min_needed, max_uw_cap)

    # Distribuir +budget entre OW en múltiplos limpios cuando sea posible
    ow_n = len(ow_rows)
    if budget % ow_n == 0:
        ow_alloc = [budget // ow_n] * ow_n
    elif budget == 10 and ow_n == 3:
        ow_alloc = [4, 3, 3]
    elif budget == 15 and ow_n == 2:
        ow_alloc = [10, 5]
    else:
        base_q, rem = divmod(budget, ow_n)
        ow_alloc = [base_q + (1 if i < rem else 0) for i in range(ow_n)]

    # Distribuir -budget entre UW sin dejar ningún peso negativo
    uw_alloc = [0] * len(uw_rows)
    rem_uw = budget
    # Primero repartir 1 mínimo a cada UW que tenga capacidad
    for i, r in enumerate(uw_rows):
        if rem_uw > 0 and r["base_weight_pct"] > uw_alloc[i]:
            uw_alloc[i] += 1
            rem_uw -= 1
    # Repartir el resto en pasos de 1 proporcionalmente a la capacidad restante
    guard = 0
    while rem_uw > 0 and guard < 200:
        progressed = False
        for i, r in enumerate(uw_rows):
            if rem_uw <= 0:
                break
            if r["base_weight_pct"] - uw_alloc[i] > 0:
                uw_alloc[i] += 1
                rem_uw -= 1
                progressed = True
        if not progressed:
            break
        guard += 1

    # Si no se pudo absorber todo el presupuesto por límites de base, ajustar OW a suma exacta
    total_uw = sum(uw_alloc)
    diff = sum(ow_alloc) - total_uw
    idx_adj = len(ow_alloc) - 1
    while diff > 0 and idx_adj >= 0:
        take = min(diff, max(0, ow_alloc[idx_adj] - 1))
        ow_alloc[idx_adj] -= take
        diff -= take
        idx_adj -= 1

    for r, d in zip(ow_rows, ow_alloc):
        r["delta_pct"] = int(d)
        r["target_weight_pct"] = int(r["base_weight_pct"]) + int(d)
    for r, d in zip(uw_rows, uw_alloc):
        r["delta_pct"] = -int(d)
        r["target_weight_pct"] = int(r["base_weight_pct"]) - int(d)


def build_asset_allocation_biases(
    score_now: float,
    macro_sub: float | None,
    market_sub: float | None,
    quadrant: dict[str, Any],
    ew_active: bool,
    credit_buy: bool,
    sahm_now: float | None,
    dfii10_now: float | None,
    pce_yoy_now: float | None,
    cap_max: float = 25.0,
    euph_min: float = 76.0,
    phase_key: str | None = None,
    monetary_headwind: bool = False,
    goldilocks_trap: bool = False,
    top_canaries_count: int = 0,
    cap_confirmed: bool = False,
    v_washout: bool = False,
    euph_confirmed: bool = False,
    hike_wall: bool = False,
    financial_stress: bool = False,
    copper_cooling: bool = False,
) -> list[dict[str, Any]]:
    """Traduce Score 0-100 + Cuadrante Macro (3 ejes con Cobre) + Señales V4.1 en sesgos balanceados (suma neta 0%).

    Invariantes clave:
      - 100% sincronizado con V4.1: en señal Verde confirmada nunca infrapondera Tech; en Muro de Subidas
        (score >= cap_max) evita sobreponderar renta variable sin confirmación.
      - En Capitulación con caída activa o freno monetario no vacía caja ni defensivos.
      - En Trampa Goldilocks nunca recomienda sobreponderar Tech.
      - Presupuesto de riesgo equilibrado: toda sobreponderación tiene contrapartida financiada (delta neto = 0%).
    """
    q_key = quadrant["key"]
    fin_lens = quadrant.get("financial_lens") or {}
    fin_stress = bool(financial_stress or fin_lens.get("stress_active"))
    cu_cool = bool(copper_cooling or fin_lens.get("copper_cooling"))
    sahm_alert = sahm_now is not None and sahm_now >= 0.50
    div = (market_sub - macro_sub) if (macro_sub is not None and market_sub is not None) else 0.0
    green_confirmed = bool(cap_confirmed or v_washout)

    # 1) Tech y Semiconductores (QQQ / SMH)
    if euph_confirmed or score_now >= euph_min or ew_active:
        tech_stance = "infraponderar"
        tech_why = (
            "Euforia confirmada o Alerta Tech activa: recortar 15–30% en ganadoras extendidas y evitar nuevas entradas por FOMO."
        )
    elif green_confirmed:
        tech_stance = "sobreponderar"
        tech_why = (
            "Señal de compra confirmada (Capitulación o Lavado en V): ventana de alta convicción para acumular líderes tech"
            + (" espaciando tramos por freno monetario/recesión." if (monetary_headwind or sahm_alert) else " en tramos disciplinados.")
        )
    elif score_now < cap_max or credit_buy:
        tech_stance = "sobreponderar"
        tech_why = (
            "Ventana contrarian de acumulación escalonada en líderes tech"
            + (" (espaciar tramos varias semanas por cautela recesiva/estanflación)." if (sahm_alert or q_key == "stagflation") else " en 3–4 tramos.")
        )
    elif score_now >= 65.0 or q_key == "stagflation":
        tech_stance = "infraponderar" if q_key == "stagflation" else "neutral"
        tech_why = (
            "Entorno estanflacionario o de calentamiento: mantener solo calidad de balance fuerte y ajustar stops dinámicos."
        )
    elif q_key == "goldilocks" and score_now < 60.0 and not fin_stress:
        tech_stance = "sobreponderar"
        tech_why = "Cuadrante Goldilocks sin sobrecompra extrema ni estrés financiero: viento de cola estructural para crecimiento y semiconductores."
    else:
        tech_stance = "neutral"
        tech_why = "Mantener posición núcleo sin perseguir subidas; reservar liquidez para retrocesos o confirmación de giro."

    # 2) Renta Variable Amplia y Cíclicos (SPY / RSP / XLI)
    if euph_confirmed or score_now >= euph_min:
        eq_stance = "infraponderar"
        eq_why = "Posicionamiento y ciclo en niveles exigentes: priorizar protección de beneficios sobre beta cíclica."
    elif green_confirmed:
        eq_stance = "neutral" if sahm_alert else "sobreponderar"
        eq_why = (
            "Señal de compra activa con cautela Sahm: construir exposición amplia (SPY/RSP) gradualmente priorizando calidad."
            if sahm_alert
            else "Señal de compra confirmada: construir exposición amplia (SPY/RSP) acompañando el giro del ciclo."
        )
    elif score_now < cap_max:
        eq_stance = "sobreponderar"
        eq_why = "Sentimiento lavado en mínimos históricos: empezar a construir exposición amplia (SPY/RSP) de forma gradual."
    elif q_key in ("goldilocks", "reflation") and score_now < 68.0:
        if fin_stress or (cu_cool and score_now < 45.0):
            eq_stance = "infraponderar" if (fin_stress and score_now < 40.0) else "neutral"
            eq_why = (
                "Datos mensuales aún en expansión, pero el 3er eje (Crédito M5 y caída del Cobre) marca estrés: "
                "evitar beta cíclica hasta confirmación de suelo."
            )
        else:
            eq_stance = "sobreponderar" if div <= 10 else "neutral"
            eq_why = (
                "Actividad económica en expansión respaldada por pulso industrial estable; preferir participación amplia (RSP/cíclicos)."
            )
    elif q_key == "stagflation":
        eq_stance = "infraponderar"
        eq_why = "Menor crecimiento con inflación resistente presiona márgenes cíclicos; reducir sensibilidad económica."
    else:
        eq_stance = "neutral"
        eq_why = "Mantener exposición diversificada en cartera núcleo sin sobreapalancarse en sectores cíclicos."

    # 3) Defensivos y Calidad (XLP / XLV / XLU)
    if euph_confirmed or score_now >= 68.0 or ew_active or (q_key == "stagflation" and not green_confirmed):
        def_stance = "sobreponderar"
        def_why = "Refugio útil ante valoraciones tensas, alerta tech o desaceleración con inflación pegajosa."
    elif (green_confirmed or score_now < cap_max) and q_key != "stagflation":
        def_stance = "infraponderar"
        def_why = "En zonas de capitulación o giro confirmado conviene rotar progresivamente desde defensivos hacia activos de mayor recuperación."
    elif green_confirmed and q_key == "stagflation":
        def_stance = "infraponderar" if monetary_headwind else "neutral"
        def_why = "Giro de compra activo en entorno estanflacionario: rotar parcialmente desde defensivos hacia líderes de calidad manteniendo caja prudente."
    else:
        def_stance = "neutral"
        def_why = "Conservar un bloque estable de calidad/salud como amortiguador natural de volatilidad."

    # 4) Bonos del Tesoro / Duración (IEF / TLT / TIPS)
    infl_high = pce_yoy_now is not None and pce_yoy_now >= 2.8
    real_yield_attractive = dfii10_now is not None and dfii10_now >= 1.8
    if q_key == "disinflation" and not infl_high:
        bond_stance = "sobreponderar"
        bond_why = "Desaceleración con inflación a la baja: los bonos del Tesoro ofrecen carry atractivo y protección si la Fed recorta."
    elif q_key in ("reflation", "stagflation") and infl_high:
        bond_stance = "infraponderar"
        bond_why = "Inflación resistente sobre 2,8% penaliza la duración larga; priorizar tramos cortos frente a TLT."
    elif real_yield_attractive and score_now >= 65.0:
        bond_stance = "sobreponderar"
        bond_why = f"Tipos reales atractivos ({dfii10_now:.2f}%) en un entorno bursátil exigente: buen refugio con rentabilidad real positiva."
    else:
        bond_stance = "neutral"
        bond_why = "Mantener duración intermedia (IEF) como diversificador sin asumir apuestas direccionales extremas en tipos."

    # 5) Liquidez / Renta Fija Corta (Caja)
    if euph_confirmed or score_now >= euph_min or ew_active:
        cash_stance = "sobreponderar"
        cash_why = "Acumular caja remunerada (letras/monetarios) tras tomas parciales para tener pólvora seca en futuras correcciones."
    elif green_confirmed:
        if monetary_headwind or sahm_alert:
            cash_stance = "neutral"
            cash_why = "Señal de compra activa pero con freno monetario/recesivo: desplegar por tramos conservando reserva táctica para el siguiente escalón."
        else:
            cash_stance = "infraponderar"
            cash_why = "Señal de compra confirmada sin freno monetario: desplegar liquidez acumulada hacia renta variable de calidad."
    elif score_now >= 65.0 or q_key == "stagflation":
        cash_stance = "sobreponderar"
        cash_why = "No desplegar capital nuevo todavía; mantener colchón táctico remunerado esperando mejores precios."
    elif score_now < cap_max:
        cash_stance = "infraponderar"
        cash_why = "Momento de desplegar liquidez acumulada en tramos disciplinados hacia renta variable de calidad."
    else:
        cash_stance = "neutral"
        cash_why = "Conservar reserva táctica habitual para oportunidades puntuales o retrocesos hacia <25."

    # --- Ajustes de coherencia con señal confirmada, Muro de Subidas, Cobre/Crédito y Regla de Tipos Reales ---
    tech_adj = eq_adj = def_adj = bond_adj = cash_adj = None

    if green_confirmed and (q_key == "stagflation" or score_now >= cap_max):
        tech_adj = "Señal de compra"
        if eq_stance == "sobreponderar":
            eq_adj = "Señal de compra"
        if monetary_headwind and cash_stance == "neutral":
            cash_adj = "Freno monetario"

    if (fin_stress or cu_cool) and q_key in ("goldilocks", "reflation") and score_now < 45.0 and not green_confirmed and score_now >= cap_max:
        eq_adj = "Cobre / Crédito M5"

    # Muro de Subidas activo con Score >= 25 y sin confirmación de giro: evitar compras prematuras (ej. crédito CCC tenso pero Fed subiendo)
    if hike_wall and not green_confirmed and score_now >= cap_max:
        tech_stance = "neutral"
        tech_why = (
            "Muro de Subidas activo (tipos restrictivos + inflación alta bajo SMA200): pese a la tensión de crédito, "
            "esperar perforación <25 o confirmación de giro antes de sobreponderar Tech."
        )
        tech_adj = "Muro de Subidas"
        eq_stance = "infraponderar"
        eq_why = (
            "Muro de Subidas con estrés financiero/cobre: evitar beta cíclica y financiar liquidez/bonos reales hasta confirmar suelo."
            if (fin_stress or cu_cool)
            else "Muro de Subidas activo bajo SMA200: infraponderar cíclicos hasta confirmación de suelo."
        )
        eq_adj = "Muro de Subidas / Cobre" if (fin_stress or cu_cool) else "Muro de Subidas"
        cash_stance = "sobreponderar"
        cash_why = "Con Muro de Subidas bloqueando compras plenas, preservar caja remunerada lista para desplegar cuando se confirme el giro."
        cash_adj = "Muro de Subidas"

    cautious_cap = (score_now < cap_max) and (phase_key == "falling_knife" or monetary_headwind or hike_wall)
    if score_now < cap_max and not green_confirmed:
        if cautious_cap:
            cash_stance = "neutral"
            cash_why = (
                "Desplegando por tramos: la señal aún cae o hay freno monetario, así que se ejecuta solo el tramo 1 "
                "y se conserva la caja de los tramos 2–3 hasta ver estabilización."
            )
            cash_adj = "Fase táctica" if phase_key == "falling_knife" else ("Muro de Subidas" if hike_wall else "Freno monetario")
            if def_stance == "infraponderar":
                def_stance = "neutral"
                def_why = (
                    "No vaciar todavía los defensivos: mientras la señal siga cayendo, sirven de amortiguador "
                    "y de fuente de liquidez para los tramos siguientes."
                )
                def_adj = cash_adj
        elif phase_key in ("turning_up", "stabilizing"):
            cash_stance = "infraponderar"
            cash_why = "Señal estabilizada o girando al alza sin freno monetario: desplegar la caja reservada en los tramos 2–3."
        if tech_stance == "sobreponderar" and cautious_cap:
            tech_why = tech_why.rstrip(".") + ". Solo tramo 1 hasta confirmación; espaciar los siguientes 3–4 semanas."
            tech_adj = cash_adj
        if eq_stance == "sobreponderar" and cautious_cap:
            eq_why = eq_why.rstrip(".") + ". Solo tramo 1 hasta confirmación; espaciar los siguientes 3–4 semanas."
            eq_adj = cash_adj

    # Ajuste por Trampa Goldilocks: el bloque Mercado está en euforia (>=76) aunque Macro (65%) enfríe el Score global
    trap_detected = bool(
        goldilocks_trap
        or (
            score_now < euph_min
            and market_sub is not None
            and macro_sub is not None
            and market_sub >= 76.0
            and (market_sub - macro_sub) >= 15.0
        )
    )
    if trap_detected and score_now >= cap_max and not credit_buy and not green_confirmed:
        if top_canaries_count >= 3:
            tech_stance = "infraponderar"
            tech_why = (
                f"Trampa Goldilocks con {top_canaries_count}/5 canarios de techo activos: el mercado tech cotiza en euforia "
                f"({market_sub:.0f}/100) enmascarada por un fondo macro templado ({macro_sub:.0f}/100). Activar recortes escalonados en Sección 3."
                if (market_sub is not None and macro_sub is not None)
                else "Trampa Goldilocks con canarios de techo activos: activar recortes escalonados en Sección 3."
            )
            tech_adj = "Trampa Goldilocks"
        elif tech_stance != "infraponderar":
            tech_stance = "neutral"
            tech_why = (
                f"Trampa Goldilocks: Mercado & Posicionamiento está en euforia ({market_sub:.0f}/100) aunque Macro ({macro_sub:.0f}/100) "
                "frene el Score global. Prohibido añadir capital por FOMO; ceñir stops chandelier y vigilar canarios de techo."
                if (market_sub is not None and macro_sub is not None)
                else "Trampa Goldilocks: mercado tech sobrecalentado bajo macro templado; no añadir capital nuevo."
            )
            tech_adj = "Trampa Goldilocks"
        if top_canaries_count >= 2 and cash_stance == "neutral":
            cash_stance = "sobreponderar"
            cash_why = "Con Trampa Goldilocks y primeras grietas en los canarios de techo, preservar colchón de liquidez remunerada."
            cash_adj = "Trampa Goldilocks"

    real_yield_high = dfii10_now is not None and dfii10_now >= 2.5
    if real_yield_high:
        growth_down = not bool(quadrant.get("growth_up", True))
        if score_now < 40.0 or growth_down:
            if bond_stance != "sobreponderar":
                bond_adj = "Tipos reales"
            bond_stance = "sobreponderar"
            bond_why = (
                f"Tipos reales del {dfii10_now:.2f}% en un entorno de estrés: preferir TIPS e IEF (duración intermedia) "
                "como refugio con rentabilidad real; evitar TLT mientras el Core PCE siga por encima del 2,8%."
                if infl_high
                else f"Tipos reales del {dfii10_now:.2f}% en un entorno de estrés: bonos del Tesoro (IEF/TLT) "
                "con rentabilidad real elevada y potencial de revalorización si la Fed recorta."
            )
        elif bond_stance == "infraponderar":
            bond_stance = "neutral"
            bond_adj = "Tipos reales"
            bond_why = (
                f"Inflación pegajosa, pero tipos reales del {dfii10_now:.2f}% ya compensan: neutral con sesgo a tramos "
                "cortos y TIPS; evitar duración muy larga (TLT)."
            )

    # --- Invariante de Presupuesto de Riesgo: ninguna sobreponderación sin contrapartida financiada ---
    rows = [
        {
            "id": "tech",
            "asset": "Tech y Semiconductores",
            "tickers": "QQQ · SMH",
            "stance": tech_stance,
            "rationale": tech_why,
            "adjusted_by": tech_adj,
        },
        {
            "id": "broad_equity",
            "asset": "Bolsa Amplia y Cíclicos",
            "tickers": "SPY · RSP · XLI",
            "stance": eq_stance,
            "rationale": eq_why,
            "adjusted_by": eq_adj,
        },
        {
            "id": "defensives",
            "asset": "Defensivos y Calidad",
            "tickers": "XLP · XLV · XLU",
            "stance": def_stance,
            "rationale": def_why,
            "adjusted_by": def_adj,
        },
        {
            "id": "bonds",
            "asset": "Bonos del Tesoro / Duración",
            "tickers": "IEF · TLT · TIPS",
            "stance": bond_stance,
            "rationale": bond_why,
            "adjusted_by": bond_adj,
        },
        {
            "id": "cash",
            "asset": "Liquidez / Renta Fija Corta",
            "tickers": "Caja · T-Bills",
            "stance": cash_stance,
            "rationale": cash_why,
            "adjusted_by": cash_adj,
        },
    ]
    by_id = {r["id"]: r for r in rows}
    ow_cnt = sum(1 for r in rows if r["stance"] == "sobreponderar")
    uw_cnt = sum(1 for r in rows if r["stance"] == "infraponderar")

    # Clases protegidas que no se deben forzar a infraponderar en la compensación automática
    protected_from_uw: set[str] = set()
    if real_yield_high:
        protected_from_uw.add("bonds")
    if cautious_cap:
        protected_from_uw.update({"cash", "defensives", "tech"})
    if green_confirmed:
        protected_from_uw.add("tech")
        if monetary_headwind or sahm_alert:
            protected_from_uw.add("cash")
    if trap_detected:
        protected_from_uw.add("cash")

    if ow_cnt >= 1 and uw_cnt == 0:
        if score_now < 40.0 and cautious_cap:
            fund_order = ["broad_equity", "bonds", "defensives", "cash"]
        elif score_now >= 58.0 or trap_detected or ew_active:
            fund_order = ["broad_equity", "tech", "bonds", "defensives", "cash"]
        else:
            fund_order = ["cash", "defensives", "bonds", "broad_equity", "tech"]

        funded = False
        for cid in fund_order:
            cand = by_id[cid]
            if cid in protected_from_uw:
                continue
            if cand["stance"] == "neutral":
                cand["stance"] = "infraponderar"
                cand["adjusted_by"] = cand["adjusted_by"] or "Presupuesto cartera"
                if cid == "cash":
                    cand["rationale"] = (
                        "Fuente de financiación táctica: desplegar parte de la reserva de caja para financiar las clases sobreponderadas."
                    )
                elif cid == "defensives":
                    cand["rationale"] = (
                        "Fuente de rotación táctica: reducir ligeramente defensivos para financiar las oportunidades sobreponderadas."
                    )
                elif cid == "broad_equity":
                    cand["rationale"] = (
                        "Fuente de financiación táctica: reducir beta amplia/cíclica hasta mayor claridad, priorizando el resto de convicciones."
                    )
                elif cid == "bonds":
                    cand["rationale"] = (
                        "Fuente de financiación táctica: reducir duración para financiar el sesgo sobreponderado en el resto de la cartera."
                    )
                funded = True
                break
        if not funded:
            # Si todas las neutrales estaban protegidas (ej. falling_knife + monetary_headwind con OW en Tech, Broad Equity y Bonds)
            for cid in ("broad_equity", "defensives", "bonds", "cash"):
                if cid in protected_from_uw:
                    continue
                cand = by_id[cid]
                cand["stance"] = "infraponderar"
                cand["adjusted_by"] = "Presupuesto cartera"
                if cid == "broad_equity":
                    cand["rationale"] = (
                        "Esperar confirmación de giro para beta cíclica; priorizar solo el Tramo 1 en calidad tech y refugio en tipos reales."
                    )
                break
    elif uw_cnt >= 1 and ow_cnt == 0:
        for cid in ("cash", "defensives", "bonds"):
            cand = by_id[cid]
            if cand["stance"] == "neutral":
                cand["stance"] = "sobreponderar"
                cand["adjusted_by"] = cand["adjusted_by"] or "Presupuesto cartera"
                if cid == "cash":
                    cand["rationale"] = (
                        "Destino natural de los recortes: aparcar el capital liberado en liquidez remunerada (T-Bills / monetarios)."
                    )
                elif cid == "defensives":
                    cand["rationale"] = (
                        "Destino defensivo del capital liberado en renta variable de mayor beta."
                    )
                break

    labels = {
        "sobreponderar": "Sobreponderar",
        "neutral": "Neutral",
        "infraponderar": "Infraponderar",
    }
    _allocate_zero_sum_deltas(rows)
    for r in rows:
        r["stance_label"] = labels[r["stance"]]
        d = int(r["delta_pct"])
        d_txt = f"{d:+d}%" if d != 0 else "en base"
        r["target_band"] = f"{r['target_weight_pct']}% ({d_txt})"

    return rows


# ======================================================================
# 3. RADAR TÁCTICO: MOMENTUM, PROXIMIDAD, FRENO MONETARIO Y PLAN DE TRAMOS
# ======================================================================

def build_tactical_radar(
    scored: pd.DataFrame,
    latest: pd.Series,
    score_now: float,
    regime: dict[str, Any],
    early_warning: dict[str, Any],
    credit_buy: bool,
    credit_triggers: list[str],
    cap_max: float = 25.0,
    euph_min: float = 76.0,
    cfg: dict[str, Any] | None = None,
    active_signal_state: dict[str, Any] | None = None,
    credit_alert_tier: str | None = None,
    credit_watch_triggers: list[str] | None = None,
) -> dict[str, Any]:
    """Calcula momentum del score, proximidad a umbrales, aviso de freno monetario y checklist de tramos."""
    cfg_dict = cfg or {}
    th = cfg_dict.get("thresholds", {})
    cfg_weights = cfg_dict.get("weights", {})
    cfg_groups = cfg_dict.get("module_groups", {})
    macro_weight_pct = (
        int(round(sum(float(w) for k, w in cfg_weights.items() if cfg_groups.get(k, "macro") == "macro") * 100))
        if cfg_weights
        else 65
    )
    s = scored["growth_macro_score"].dropna()

    # Días consecutivos en el régimen actual
    def _regime_key_for(val: float) -> str:
        if val >= euph_min:
            return "euforia_extrema"
        if val >= 65.0:
            return "calentamiento"
        if val >= 40.0:
            return "neutral"
        if val >= cap_max:
            return "miedo_estres"
        return "capitulacion"

    cur_key = _regime_key_for(score_now)
    consec_days = 0
    for v in reversed(s.to_numpy(dtype=float)):
        if _regime_key_for(float(v)) == cur_key:
            consec_days += 1
        else:
            break

    score_5d = _clean_float(score_now - float(s.iloc[-6]), 1) if len(s) >= 6 else None
    score_1m = _clean_float(score_now - float(s.iloc[-22]), 1) if len(s) >= 22 else None
    recent_1m = s.iloc[-22:] if len(s) >= 22 else s
    min_1m = _clean_float(float(recent_1m.min()), 1) if not recent_1m.empty else score_now
    max_1m = _clean_float(float(recent_1m.max()), 1) if not recent_1m.empty else score_now
    rebound_from_low = round(score_now - (min_1m or score_now), 1)
    pullback_from_high = round((max_1m or score_now) - score_now, 1)

    cycle_mature_now = (
        bool(latest.get("cycle_mature_post_cap"))
        if pd.notna(latest.get("cycle_mature_post_cap"))
        else True
    )
    euph_conf_now = (
        bool(latest.get("euphoria_confirmed"))
        if pd.notna(latest.get("euphoria_confirmed"))
        else False
    )
    cap_conf_now = (
        bool(latest.get("capitulation_confirmed"))
        if pd.notna(latest.get("capitulation_confirmed"))
        else False
    )
    v_wash_now = (
        bool(latest.get("bull_v_washout"))
        if pd.notna(latest.get("bull_v_washout"))
        else False
    )
    if active_signal_state is not None:
        euph_conf_now = bool(active_signal_state.get("red_active", euph_conf_now))
        cap_conf_now = bool(active_signal_state.get("capitulation_confirmed", cap_conf_now))
        v_wash_now = bool(active_signal_state.get("tactical_washout_buy", v_wash_now))
        active_sig_payload = dict(active_signal_state)
        if "off_extreme_zone" not in active_sig_payload:
            active_sig_payload.update(
                build_signal_score_disclaimer(
                    active_sig_payload.get("signal"),
                    active_sig_payload.get("subtype"),
                    score_now,
                    macro_score=_clean_float(latest.get("macro_subscore"), 1),
                    cap_max=cap_max,
                    euph_min=euph_min,
                )
            )
    else:
        av4_sig = (cfg or {}).get("alerts_v4") or {}
        tac_ceil_sig = max(
            float(av4_sig.get("tac_score_max", 48.0)),
            float(av4_sig.get("tac_macro_drag_score_max", 60.0)),
        )
        cap_flag = cap_conf_now and score_now <= 48.0 and not euph_conf_now and not early_warning.get("active")
        tac_flag = v_wash_now and score_now <= tac_ceil_sig and not euph_conf_now and not early_warning.get("active") and not cap_flag
        amb_flag = bool(early_warning.get("active")) and not euph_conf_now
        sig_kind_now = "red" if euph_conf_now else ("amber" if amb_flag else ("green" if (cap_flag or tac_flag) else "none"))
        sig_sub_now = "euphoria_confirmed" if euph_conf_now else ("tech_early_warning" if amb_flag else ("capitulation_confirmed" if cap_flag else ("tactical_washout_buy" if tac_flag else "none")))
        active_sig_payload = {
            "signal": sig_kind_now,
            "subtype": sig_sub_now,
            "label": "Euforia Confirmada · Reducir Riesgo" if euph_conf_now else ("Alerta Temprana Tech · Vigilar Techos" if amb_flag else ("Capitulación Confirmada · Compra Estructural" if cap_flag else ("Lavado Táctico en V · Recompra Escalonada" if tac_flag else f"Sin señal táctica extrema · Régimen {regime['label']}"))),
            "tone": "red" if euph_conf_now else ("amber" if amb_flag else ("green" if (cap_flag or tac_flag) else "slate")),
            "red_active": euph_conf_now,
            "amber_active": amb_flag,
            "green_active": cap_flag or tac_flag,
            "capitulation_confirmed": cap_flag,
            "tactical_washout_buy": tac_flag,
            **build_signal_score_disclaimer(
                sig_kind_now,
                sig_sub_now,
                score_now,
                macro_score=_clean_float(latest.get("macro_subscore"), 1),
                cap_max=cap_max,
                euph_min=euph_min,
            ),
        }

    av4_buy = (cfg or {}).get("alerts_v4") or {}
    tac_ceil_buy = max(
        float(av4_buy.get("tac_score_max", 48.0)),
        float(av4_buy.get("tac_macro_drag_score_max", 60.0)),
    )
    buy_plan_allowed = bool(
        score_now < 40.0
        or (score_now <= 48.0 and cap_conf_now)
        or (score_now <= tac_ceil_buy and v_wash_now)
        or (credit_buy and score_now < 50.0)
    )

    # Fase táctica de la señal (evitar atrapar cuchillos cayendo o vender demasiado pronto)
    if score_now < cap_max:
        if cap_conf_now or (rebound_from_low >= 3.0 and (score_5d is not None and score_5d > 0.5)):
            phase = {
                "key": "turning_up",
                "label": "Girando al alza (confirmación)",
                "tone": "green",
                "guidance": f"El score rebota +{rebound_from_low:.1f} pts desde su mínimo del último mes ({min_1m:.1f}): mejor ventana para ejecutar tramos 2–3.",
            }
        elif score_5d is not None and score_5d <= -2.0:
            phase = {
                "key": "falling_knife",
                "label": "Aún en caída (no apresurarse)",
                "tone": "amber",
                "guidance": f"El score sigue cayendo ({score_5d:+.1f} pts en 5 sesiones): empezar solo con tramo inicial pequeño y esperar estabilización.",
            }
        else:
            phase = {
                "key": "stabilizing",
                "label": "Estabilizándose en suelo",
                "tone": "teal",
                "guidance": "La presión vendedora frena en zona de capitulación: buen punto para desplegar compras escalonadas con disciplina.",
            }
    elif v_wash_now:
        phase = {
            "key": "v_washout_buy",
            "label": "Suelo táctico en V confirmado",
            "tone": "green",
            "guidance": "Sacudida rápida de miedo ya calmada con tendencia alcista de fondo intacta: buena ventana para comprar en una corrección puntual sin recesión.",
        }
    elif score_now >= euph_min:
        if not cycle_mature_now:
            phase = {
                "key": "post_cap_impulse",
                "label": "Impulso temprano tras suelo (no vender pronto)",
                "tone": "teal",
                "guidance": "El mercado salió de zona de suelo hace menos de ~3 meses (63 sesiones): la fuerte subida es propia del arranque de un nuevo ciclo alcista. Mantener posiciones protegiendo ganancias sin precipitar ventas.",
            }
        elif euph_conf_now or (pullback_from_high >= 2.5 and (score_5d is not None and score_5d < -0.5)):
            phase = {
                "key": "rolling_over",
                "label": "Perdiendo impulso en techo",
                "tone": "red",
                "guidance": f"El termómetro cede -{pullback_from_high:.1f} pts desde su pico reciente ({max_1m:.1f}): momento prioritario para recoger beneficios parciales y asegurar ganancias.",
            }
        else:
            phase = {
                "key": "accelerating",
                "label": "Euforia con tendencia aún fuerte",
                "tone": "amber",
                "guidance": "Mercado recalentado pero subiendo sin grietas aún: no comprar por FOMO, subir niveles de protección y esperar la primera señal de agotamiento antes de vender.",
            }
    elif score_now >= 65.0:
        if euph_conf_now:
            phase = {
                "key": "rolling_over",
                "label": "Giro desde euforia confirmado",
                "tone": "red",
                "guidance": f"Tras marcar pico en zona de euforia ({max_1m:.1f}), el score pierde tracción y rompe soportes cortos: ventana óptima para ejecutar recortes pendientes.",
            }
        elif score_5d is not None and score_5d >= 1.5:
            phase = {
                "key": "approaching_euphoria",
                "label": "Acercándose a Euforia",
                "tone": "amber",
                "guidance": "Temperatura en ascenso hacia zona roja: preparar lista de posiciones extendidas a recortar cuando aparezca agotamiento.",
            }
        else:
            phase = {
                "key": "cooling_from_warm",
                "label": "Enfriándose desde zona alta",
                "tone": "slate",
                "guidance": "Digestión saludable tras calentamiento; mantener stops dinámicos sin añadir capital nuevo.",
            }
    elif score_now < 40.0:
        if cap_conf_now:
            phase = {
                "key": "turning_up",
                "label": "Giro post-capitulación confirmado",
                "tone": "green",
                "guidance": f"Rebote confirmado (+{rebound_from_low:.1f} pts desde el mínimo mensual {min_1m:.1f} en capitulación): ventana de alta convicción para completar tramos 2–3.",
            }
        elif score_5d is not None and score_5d <= -1.5:
            phase = {
                "key": "approaching_capitulation",
                "label": "Acercándose a Capitulación",
                "tone": "teal",
                "guidance": "El mercado sigue enfriándose hacia zona de compra (<25): preparar liquidez y niveles límite sin vender por pánico.",
            }
        else:
            phase = {
                "key": "recovering_from_fear",
                "label": "Estabilizándose en miedo",
                "tone": "teal",
                "guidance": "El estrés empieza a moderarse sin llegar a pánico extremo; vigilar oportunidades selectivas en calidad.",
            }
    else:
        phase = {
            "key": "neutral_drift",
            "label": "Régimen estable",
            "tone": "slate",
            "guidance": "Sin señales extremas activas: mantener cartera núcleo y dejar trabajar las tesis de largo plazo.",
        }

    # Aviso de Freno Monetario / Estanflación
    pce_yoy = _clean_float(latest.get("core_pce_yoy_pct"), 2)
    pol_bp = _clean_float(latest.get("policy_spread_bp"), 0)
    dfii_shock = _clean_float(latest.get("dfii10_max_shock_bp"), 0)
    hawkish_reasons: list[str] = []
    if pce_yoy is not None and pce_yoy >= float(th.get("core_pce_hot_pct", 2.8)):
        hawkish_reasons.append(f"inflación subyacente alta ({pce_yoy:.2f}%)")
    if pol_bp is not None and pol_bp >= float(th.get("policy_hawkish_bp", 40.0)):
        hawkish_reasons.append(f"tipos de interés aún restrictivos ({pol_bp:+.0f} pb)")
    if dfii_shock is not None and dfii_shock >= float(th.get("real_rates_shock_bp", 35.0)):
        hawkish_reasons.append(f"subida rápida de tipos reales ({dfii_shock:+.0f} pb)")

    av4_hw = cfg_dict.get("alerts_v4") or {}
    hw_pol_th = float(av4_hw.get("hike_wall_pol_bp", 50.0))
    hw_pce_th = float(av4_hw.get("hike_wall_pce_min", 2.8))
    hw_deep_gen = bool(latest["v4_deep_gen_washout"]) if pd.notna(latest.get("v4_deep_gen_washout")) else False
    qqq_px_hw = _clean_float(latest.get("price_qqq"), 2)
    qqq_s200_hw = _clean_float(latest.get("qqq_sma200"), 2)
    hw_below_200 = bool(qqq_px_hw is not None and qqq_s200_hw is not None and qqq_px_hw < qqq_s200_hw)
    hw_fb = bool(
        pol_bp is not None
        and pol_bp >= hw_pol_th
        and pce_yoy is not None
        and pce_yoy >= hw_pce_th
        and hw_below_200
        and not hw_deep_gen
    )
    hike_wall_for_hw = bool(latest["v4_hike_wall"]) if pd.notna(latest.get("v4_hike_wall")) else hw_fb
    monetary_headwind_active = bool((score_now < 40.0 or hike_wall_for_hw) and len(hawkish_reasons) > 0)
    monetary_headwind = {
        "active": monetary_headwind_active,
        "label": "Freno de tipos e inflación activo",
        "reason": (
            f"Con {', '.join(hawkish_reasons)}, los bancos centrales tienen poco margen para bajar tipos rápido: conviene espaciar las compras varias semanas."
            if monetary_headwind_active
            else "Sin freno de tipos ni inflación en contra de las compras."
        ),
    }

    # Proximidad a umbrales de acción
    hy_now = _clean_float(latest.get("hy_oas_bp"), 0)
    hy_th = float(th.get("hy_priority_buy_bp", 500.0))
    hy_dist = max(0.0, round(hy_th - hy_now, 0)) if hy_now is not None else None
    to_cap = max(0.0, round(score_now - cap_max, 1))
    to_euph = max(0.0, round(euph_min - score_now, 1))

    if score_now < cap_max:
        next_watch = f"Ya en zona de Capitulación ({score_now:.1f} < {cap_max:.0f}): ejecutar plan de tramos de compra."
    elif score_now >= euph_min:
        next_watch = f"Ya en zona de Euforia ({score_now:.1f} ≥ {euph_min:.0f}): ejecutar plan escalonado de recorte."
    elif to_euph <= to_cap:
        next_watch = f"A {to_euph:.1f} pts de Euforia (≥{euph_min:.0f}) · Alerta Tech en {early_warning['conditions_met']}/4 condiciones."
    else:
        hy_txt = f" · HY OAS a {hy_dist:.0f} pb de alerta crédito" if hy_dist is not None else ""
        next_watch = f"A {to_cap:.1f} pts de Capitulación (<{cap_max:.0f}){hy_txt}."

    # Hoja de ruta de ejecución por tramos y métricas de techo / canarios
    vxn_now = _clean_float(latest.get("vxn"), 1)
    vix_term_now = _clean_float(latest.get("vix_term_ratio"), 2)
    vix_term_5d = _delta_days_ago(_col_or_nan(scored, "vix_term_ratio"), 7)
    hy_5d = _delta_days_ago(_col_or_nan(scored, "hy_oas_bp"), 7)
    pct_sec = _clean_float(latest.get("pct_sectors_above_sma200"), 0)
    qqq_dist = _clean_float(latest.get("qqq_dist_sma200_pct"), 1)
    sahm_now = _clean_float(latest.get("sahm"), 2)
    macro_sub = _clean_float(latest.get("macro_subscore"), 1)
    market_sub = _clean_float(latest.get("market_subscore"), 1)
    mm_div = round(market_sub - macro_sub, 1) if (macro_sub is not None and market_sub is not None) else None

    pct_sec20_now = _clean_float(latest.get("pct_sectors_above_sma20"), 0)
    sec20_cnt = int(latest["sectors_above_sma20_count"]) if pd.notna(latest.get("sectors_above_sma20_count")) else None

    qqq_px = _clean_float(latest.get("price_qqq"), 2)
    qqq_sma20 = _clean_float(latest.get("qqq_sma20"), 2)
    qqq_sma50 = _clean_float(latest.get("qqq_sma50"), 2)
    qqq_sma200 = _clean_float(latest.get("qqq_sma200"), 2)
    qqq_52w = _clean_float(latest.get("qqq_52w_high"), 2)

    smh_px = _clean_float(latest.get("price_smh"), 2)
    smh_sma20 = _clean_float(latest.get("smh_sma20"), 2)
    smh_sma50 = _clean_float(latest.get("smh_sma50"), 2)
    smh_sma200 = _clean_float(latest.get("smh_sma200"), 2)
    smh_52w = _clean_float(latest.get("smh_52w_high"), 2)

    # --- Panel de Canarios en la Mina (qué se agrieta primero antes de caer QQQ) ---
    smh_qqq_1m = _clean_float(latest.get("smh_qqq_roc_1m_pct"), 1)
    smh_qqq_r = _clean_float(latest.get("smh_qqq_ratio"), 4)
    smh_qqq_s50 = _clean_float(latest.get("smh_qqq_sma50"), 4)
    qqq_near_hi = bool(latest.get("qqq_near_3m_high")) if pd.notna(latest.get("qqq_near_3m_high")) else False
    ccc_jump = _clean_float(latest.get("ccc_vs_20d_min_bp"), 0)
    hy_jump = _clean_float(latest.get("hy_vs_20d_min_bp"), 0)
    hyg_lqd_1m = _clean_float(latest.get("hyg_lqd_roc_1m_pct"), 1)
    vxn_jump = _clean_float(latest.get("vxn_jump_20d_pct"), 0)
    vterm_5d_chg = _clean_float(latest.get("vix_term_5d_chg"), 2)
    div_flag = bool(latest.get("breadth_bearish_divergence")) if pd.notna(latest.get("breadth_bearish_divergence")) else False
    liq_3m = _clean_float(latest.get("net_liq_roc_3m_pct"), 1)

    canary_semis = bool(
        (smh_qqq_1m is not None and smh_qqq_1m <= -3.0)
        or (smh_qqq_r is not None and smh_qqq_s50 is not None and smh_qqq_r < smh_qqq_s50 and qqq_near_hi)
    )
    canary_credit = bool(
        (ccc_jump is not None and ccc_jump >= 40.0)
        or (hy_jump is not None and hy_jump >= 20.0)
        or (hyg_lqd_1m is not None and hyg_lqd_1m <= -1.5)
    )
    canary_vol = bool(
        (vxn_jump is not None and vxn_jump >= 15.0)
        or (vix_term_now is not None and vix_term_now >= 0.92 and vterm_5d_chg is not None and vterm_5d_chg >= 0.04)
    )
    canary_breadth = bool(
        div_flag or (pct_sec20_now is not None and pct_sec20_now < 50.0 and qqq_dist is not None and qqq_dist >= 5.0)
    )
    canary_rates_liq = bool(
        (dfii_shock is not None and dfii_shock >= 30.0) or (liq_3m is not None and liq_3m <= -2.0)
    )

    credit_parts_c = []
    if ccc_jump is not None:
        credit_parts_c.append(f"CCC +{ccc_jump:.0f} pb vs mín. 20s")
    if hy_jump is not None:
        credit_parts_c.append(f"HY +{hy_jump:.0f} pb")
    if hyg_lqd_1m is not None:
        credit_parts_c.append(f"HYG/LQD {hyg_lqd_1m:+.1f}% 1M")

    vol_parts_c = []
    if vxn_jump is not None:
        vol_parts_c.append(f"VXN {vxn_jump:+.0f}% vs mín. 20s")
    if vix_term_now is not None:
        vol_parts_c.append(f"VIX/VIX3M {vix_term_now:.2f}")

    rates_parts_c = []
    if dfii_shock is not None:
        rates_parts_c.append(f"DFII10 {dfii_shock:+.0f} pb")
    if liq_3m is not None:
        rates_parts_c.append(f"Liq Fed 3M {liq_3m:+.1f}%")

    canary_items = [
        {
            "id": "c_semis",
            "label": "Semiconductores liderando a la baja (SMH/QQQ)",
            "active": canary_semis,
            "reading": (
                f"SMH/QQQ {smh_qqq_1m:+.1f}% 1M"
                + (" · bajo SMA50" if (smh_qqq_r is not None and smh_qqq_s50 is not None and smh_qqq_r < smh_qqq_s50) else " · sobre SMA50")
                if smh_qqq_1m is not None
                else "N/D"
            ),
        },
        {
            "id": "c_credit",
            "label": "Crédito basura abriéndose (CCC / HY / HYG-LQD)",
            "active": canary_credit,
            "reading": " · ".join(credit_parts_c) if credit_parts_c else "N/D",
        },
        {
            "id": "c_vol",
            "label": "Volatilidad despertando (^VXN / curva VIX)",
            "active": canary_vol,
            "reading": " · ".join(vol_parts_c) if vol_parts_c else "N/D",
        },
        {
            "id": "c_breadth",
            "label": "Amplitud interna cediendo (QQQE/QQQ · SMA20)",
            "active": canary_breadth,
            "reading": (
                f"Div. QQQE/QQQ: {'Sí' if div_flag else 'No'} · Sectores >SMA20: {pct_sec20_now:.0f}%"
                if pct_sec20_now is not None
                else f"Div. QQQE/QQQ: {'Sí' if div_flag else 'No'}"
            ),
        },
        {
            "id": "c_rates_liq",
            "label": "Freno de tipos reales o liquidez (DFII10 / Fed)",
            "active": canary_rates_liq,
            "reading": " · ".join(rates_parts_c) if rates_parts_c else "N/D",
        },
    ]
    canaries_active = sum(1 for c in canary_items if c["active"])
    if canaries_active >= 3:
        c_status, c_tone = "Canarios cantando (riesgo alto de giro)", "red"
        c_summary = (
            f"{canaries_active}/5 canarios activos bajo la superficie: el liderazgo interno, el crédito o la volatilidad "
            "ya muestran grietas antes de un quiebre mayor del índice."
        )
    elif canaries_active == 2:
        c_status, c_tone = "Primeras grietas bajo la superficie", "amber"
        c_summary = (
            "2/5 canarios activos: aparecen las primeras señales tempranas de desgaste; congelar compras nuevas y ceñir stops chandelier."
        )
    else:
        c_status, c_tone = "Sin grietas tempranas relevantes", "teal"
        c_summary = (
            f"Solo {canaries_active}/5 canarios activos: semis, crédito y volatilidad todavía no contradicen la tendencia de fondo."
        )

    # --- Detector de «Trampa Goldilocks» (euforia en Mercado 35% enmascarada por Macro 65% templado) ---
    trap_active = bool(
        market_sub is not None
        and macro_sub is not None
        and market_sub >= 76.0
        and score_now < euph_min
        and (market_sub - macro_sub) >= 15.0
        and (qqq_dist is None or qqq_dist >= 8.0)
    )
    trap_severity = (
        "high"
        if (trap_active and (market_sub >= 82.0 or canaries_active >= 2 or int(early_warning.get("conditions_met", 0)) >= 3))
        else ("watch" if trap_active else "none")
    )
    goldilocks_trap = {
        "active": trap_active,
        "severity": trap_severity,
        "market_subscore": market_sub,
        "macro_subscore": macro_sub,
        "divergence_pts": mm_div,
        "label": (
            "Trampa Goldilocks activa (riesgo elevado)"
            if trap_severity == "high"
            else ("Trampa Goldilocks detectada" if trap_active else "Sin Trampa Goldilocks")
        ),
        "summary": (
            f"Mercado & Posicionamiento cotiza en euforia ({market_sub:.1f}/100) mientras Macro ({macro_sub:.1f}/100, peso {macro_weight_pct}%) "
            f"mantiene el Score global diluido en {score_now:.1f} y filtra la Alerta Tech (patrón típico de techos desinflacionarios como Jul-2024 o Ene-2018)."
            if (trap_active and market_sub is not None and macro_sub is not None)
            else "Sin divergencia crítica de euforia en mercado enmascarada por un bloque macro templado."
        ),
        "action": (
            "No perseguir rallies ni sobreponderar Tech por ver el Score global templado; apoyarse en los Canarios de Techo y en la escalera por activo de la Sección 3."
            if trap_active
            else ""
        ),
    }

    top_canaries = {
        "relevant": bool(
            score_now >= 60.0
            or early_warning.get("active")
            or trap_active
            or (market_sub is not None and market_sub >= 70.0 and (qqq_dist is None or qqq_dist >= 5.0))
        ),
        "active_count": canaries_active,
        "total": len(canary_items),
        "status": c_status,
        "tone": c_tone,
        "summary": c_summary,
        "items": canary_items,
    }

    # --- Checklist espejo de Confirmación de Giro de Techo (evitar vender cohetes demasiado pronto) ---
    top_price_crack = bool(
        (qqq_px is not None and qqq_sma20 is not None and qqq_px < qqq_sma20)
        or (smh_px is not None and smh_sma20 is not None and smh_px < smh_sma20)
        or (smh_qqq_1m is not None and smh_qqq_1m <= -3.0)
        or (pullback_from_high >= 2.5 and score_5d is not None and score_5d < -0.5)
    )
    top_checks = [
        {
            "id": "t_vol",
            "label": "Volatilidad despertando (^VXN ≥ +15% vs mín. 20s o curva VIX subiendo)",
            "met": canary_vol,
            "reading": " · ".join(vol_parts_c) if vol_parts_c else "N/D",
        },
        {
            "id": "t_breadth",
            "label": "Amplitud corto plazo deteriorándose (<50% sectores > SMA20 o div. QQQE/QQQ)",
            "met": canary_breadth,
            "reading": (
                f"{pct_sec20_now:.0f}% ({sec20_cnt}/11 sectores) · Div. {'Sí' if div_flag else 'No'}"
                if (pct_sec20_now is not None and sec20_cnt is not None)
                else f"Div. {'Sí' if div_flag else 'No'}"
            ),
        },
        {
            "id": "t_credit",
            "label": "Crédito empezando a tensionarse (CCC +40 pb, HY +20 pb o HYG/LQD ≤ −1,5%)",
            "met": canary_credit,
            "reading": " · ".join(credit_parts_c) if credit_parts_c else "N/D",
        },
        {
            "id": "t_price",
            "label": "Tracción tech cediendo (QQQ/SMH < SMA20, SMH/QQQ ≤ −3% o giro del score)",
            "met": top_price_crack,
            "reading": (
                f"QQQ ${qqq_px:.0f} vs SMA20 ${qqq_sma20:.0f} · SMH/QQQ {smh_qqq_1m:+.1f}% 1M"
                if (qqq_px is not None and qqq_sma20 is not None and smh_qqq_1m is not None)
                else f"Desde pico 1M: -{pullback_from_high:.1f} pts"
            ),
        },
    ]
    top_met = sum(1 for c in top_checks if c["met"])
    if euph_conf_now:
        t_status, t_tone = "Euforia confirmada", "red"
        t_text = (
            f"Señal de Euforia activa ({top_met}/4 señales auxiliares): giro de techo confirmado en ciclo maduro. "
            "Ventana prioritaria para ejecutar Recorte 2 y Venta táctica (+20%) en los activos armados de la Sección 3."
        )
    elif top_met >= 3:
        t_status, t_tone = "Giro de techo confirmado", "red"
        t_text = (
            f"{top_met}/4 señales activas: la euforia empieza a romperse en precio, amplitud, crédito o volatilidad. "
            "Ventana óptima para ejecutar Recorte 2 y Venta táctica (+20%) en los activos armados de la Sección 3."
        )
    elif top_met == 2:
        t_status, t_tone = "Primeras señales de giro", "amber"
        t_text = (
            "2/4 señales activas: aparecen las primeras grietas. Ejecutar Recorte 1 (10%), no añadir capital nuevo y subir stops chandelier."
        )
    else:
        t_status, t_tone = "Inercia alcista aún intacta", "teal"
        t_text = (
            f"Solo {top_met}/4 señales activas: el rally sigue con inercia limpia. Dejar correr con stop chandelier ceñido y no cortar el tramo final antes de tiempo."
        )

    top_confirmation = {
        "relevant": bool(
            euph_conf_now
            or score_now >= 65.0
            or early_warning.get("active")
            or trap_active
            or (market_sub is not None and market_sub >= 74.0 and (qqq_dist is None or qqq_dist >= 5.0))
        ),
        "met_count": top_met,
        "total": len(top_checks),
        "status": t_status,
        "tone": t_tone,
        "summary": t_text,
        "checks": top_checks,
    }

    # --- Puertas causales exactas del motor V4.1 (fuente única de verdad con Backtest 10A) ---
    av4 = cfg_dict.get("alerts_v4") or {}
    hike_pol_th = float(av4.get("hike_wall_pol_bp", 50.0))
    hike_pce_th = float(av4.get("hike_wall_pce_min", 2.8))
    sc_bounce_min = float(av4.get("sc_bounce_min", 2.5))
    mkt_bounce_min = float(av4.get("mkt_bounce_min", 4.0))
    stag_vt_max = float(av4.get("stag_vt_max", 0.98))
    cap_vt_calm = float(av4.get("cap_vt_calm", 0.95))
    cap_arm_win = int(av4.get("cap_arm_window", 25))
    cap_turn_ceil = float(av4.get("cap_turn_ceil", 42.0))
    tac_score_max = float(av4.get("tac_score_max", 45.0))
    cap_fresh_dd25_min = float(av4.get("cap_fresh_dd25_min", -7.5))
    cap_panic_ceil = float(av4.get("cap_panic_ceil", 34.0))
    cap_mkt_panic = float(av4.get("cap_mkt_panic", 18.0))
    cap_vxn_panic = float(av4.get("cap_vxn_panic", 32.0))
    cap_vt_panic = float(av4.get("cap_vt_panic", 1.05))

    def _bool_or(col: str, fallback: bool) -> bool:
        val = latest.get(col)
        if val is not None and pd.notna(val):
            return bool(val)
        return bool(fallback)

    qqq_s = _col_or_nan(scored, "price_qqq").dropna()
    qqq_sma10 = _clean_float(latest.get("qqq_sma10"), 2)
    if qqq_sma10 is None and len(qqq_s) >= 5:
        qqq_sma10 = _clean_float(float(qqq_s.iloc[-10:].mean()), 2)
    qqq_sma15 = _clean_float(latest.get("qqq_sma15"), 2)
    if qqq_sma15 is None and len(qqq_s) >= 10:
        qqq_sma15 = _clean_float(float(qqq_s.iloc[-15:].mean()), 2)

    sc_min15 = _clean_float(latest.get("v4_sc_min15"), 1)
    if sc_min15 is None and not s.empty:
        sc_min15 = _clean_float(float(s.iloc[-15:].min()), 1)
    mkt_s = _col_or_nan(scored, "market_subscore").dropna()
    mkt_min15 = _clean_float(latest.get("v4_mkt_min15"), 1)
    if mkt_min15 is None and not mkt_s.empty:
        mkt_min15 = _clean_float(float(mkt_s.iloc[-15:].min()), 1)
    sc_ma3 = _clean_float(latest.get("v4_sc_ma3"), 1)
    if sc_ma3 is None and not s.empty:
        sc_ma3 = _clean_float(float(s.iloc[-3:].mean()), 1)

    vxn_s = _col_or_nan(scored, "vxn")
    vt_s = _col_or_nan(scored, "vix_term_ratio")
    sc_min_arm = _clean_float(latest.get("v4_sc_min_arm"), 1)
    if sc_min_arm is None and not s.empty:
        sc_min_arm = _clean_float(float(s.iloc[-cap_arm_win:].min()), 1)
    mkt_min20 = _clean_float(latest.get("v4_mkt_min20"), 1)
    if mkt_min20 is None and not mkt_s.empty:
        mkt_min20 = _clean_float(float(mkt_s.iloc[-20:].min()), 1)
    vxn_max20 = _clean_float(latest.get("v4_vxn_max20"), 1)
    if vxn_max20 is None and not vxn_s.dropna().empty:
        vxn_max20 = _clean_float(float(vxn_s.dropna().iloc[-20:].max()), 1)
    vt_max20 = _clean_float(latest.get("v4_vt_max20"), 2)
    if vt_max20 is None and not vt_s.dropna().empty:
        vt_max20 = _clean_float(float(vt_s.dropna().iloc[-20:].max()), 2)
    dd25_min15 = _clean_float(latest.get("v4_dd25_min15"), 1)

    below_sma200 = bool(qqq_px is not None and qqq_sma200 is not None and qqq_px < qqq_sma200)
    deep_gen_now = _bool_or("v4_deep_gen_washout", False)
    hike_wall_fb = bool(
        pol_bp is not None
        and pol_bp >= hike_pol_th
        and pce_yoy is not None
        and pce_yoy >= hike_pce_th
        and below_sma200
        and not deep_gen_now
    )
    hike_wall_now = _bool_or("v4_hike_wall", hike_wall_fb)
    stag_bear_fb = bool(
        pce_yoy is not None and pce_yoy >= 3.2 and pol_bp is not None and pol_bp >= 40.0 and below_sma200
    )
    stag_bear_now = _bool_or("v4_stag_bear", stag_bear_fb)
    cap_armed_now = _bool_or("capitulation_armed", score_now < cap_max)
    bear_exh_now = _bool_or("v4_bear_exhaustion_armed", False)
    fresh_pullback_ok_now = _bool_or("v4_fresh_pullback_ok", True)
    score_window_ok_now = _bool_or(
        "v4_cap_score_window_ok",
        bool(score_now < cap_turn_ceil and score_now <= tac_score_max),
    )
    euph_armed_now = _bool_or("euphoria_armed", score_now >= euph_min and cycle_mature_now)

    # Sesiones restantes de validez de la ventana de armado (causal)
    def _last_true_age(mask_series: pd.Series) -> int | None:
        arr = mask_series.fillna(False).to_numpy(dtype=bool)
        if arr.size == 0:
            return None
        hits = np.flatnonzero(arr)
        if hits.size == 0:
            return None
        return int((arr.size - 1) - hits[-1])

    cap_arm_days_left: int | None = None
    if cap_armed_now and not scored.empty:
        sc_win_arm = _col_or_nan(scored, "growth_macro_score").iloc[-cap_arm_win:]
        age_sc_cap = _last_true_age(sc_win_arm < cap_max)
        days_left_sc = max(1, cap_arm_win - age_sc_cap) if age_sc_cap is not None else 0

        sc_w20 = _col_or_nan(scored, "growth_macro_score").iloc[-20:]
        mkt_w20 = _col_or_nan(scored, "market_subscore").iloc[-20:]
        vxn_w20 = vxn_s.iloc[-20:]
        vt_w20 = vt_s.iloc[-20:]
        age_sc_p = _last_true_age(sc_w20 < cap_panic_ceil)
        age_mkt_p = _last_true_age(mkt_w20 < cap_mkt_panic)
        age_vol_p = _last_true_age((vxn_w20 >= cap_vxn_panic) | (vt_w20 >= cap_vt_panic))
        if age_sc_p is not None and age_mkt_p is not None and age_vol_p is not None:
            days_left_panic = max(1, 20 - max(age_sc_p, age_mkt_p, age_vol_p))
        else:
            days_left_panic = 0

        days_left_best = max(days_left_sc, days_left_panic)
        if days_left_best > 0:
            cap_arm_days_left = int(days_left_best)
        elif bear_exh_now:
            cap_arm_days_left = 15

    sc_bounce_15d = round(score_now - sc_min15, 1) if sc_min15 is not None else rebound_from_low
    mkt_bounce_15d = (
        round(market_sub - mkt_min15, 1) if (market_sub is not None and mkt_min15 is not None) else None
    )
    above_ma3 = bool(sc_ma3 is None or score_now >= sc_ma3 - 1e-9)
    bounce_ok_fb = bool(
        sc_bounce_15d >= sc_bounce_min
        and above_ma3
        and (mkt_bounce_15d is None or mkt_bounce_15d >= mkt_bounce_min)
    )
    bounce_ok_now = _bool_or("v4_bounce_ok", bounce_ok_fb)

    vt_target_max = stag_vt_max if stag_bear_now else cap_vt_calm
    vt_calm_fb = bool(vix_term_now is not None and vix_term_now <= vt_target_max)
    target_sma_px = qqq_sma20 if stag_bear_now else (qqq_sma15 or qqq_sma20)
    target_sma_lbl = "SMA20×2d" if stag_bear_now else "SMA15"
    turn_ok_fb = bool(qqq_px is not None and target_sma_px is not None and qqq_px > target_sma_px and vt_calm_fb)
    turn_ok_now = _bool_or("v4_turn_ok", turn_ok_fb)

    green_confirmed_now = bool(cap_conf_now or v_wash_now)
    hw_reb_mkt_min20_th = float(av4.get("hike_wall_rebound_mkt_min20", 15.0))
    hw_reb_mkt_bounce_th = float(av4.get("hike_wall_rebound_mkt_bounce", 12.0))
    hw_reb_vt_max_th = float(av4.get("hike_wall_rebound_vt_max", 0.98))
    hike_wall_rebound_fb = bool(
        hike_wall_now
        and not green_confirmed_now
        and not euph_conf_now
        and not early_warning.get("active")
        and score_now < 65.0
        and mkt_min20 is not None
        and mkt_min20 <= hw_reb_mkt_min20_th
        and mkt_bounce_15d is not None
        and mkt_bounce_15d >= hw_reb_mkt_bounce_th
        and qqq_px is not None
        and qqq_sma15 is not None
        and qqq_px > qqq_sma15
        and (vix_term_now is None or vix_term_now <= hw_reb_vt_max_th)
    )
    hike_wall_rebound_now = _bool_or("v4_hike_wall_rebound", hike_wall_rebound_fb)
    if green_confirmed_now or euph_conf_now or early_warning.get("active") or not hike_wall_now:
        hike_wall_rebound_now = False

    v4_gates = {
        "cap_armed": cap_armed_now,
        "bear_exhaustion_armed": bear_exh_now,
        "hike_wall": hike_wall_now,
        "hike_wall_rebound": hike_wall_rebound_now,
        "deep_gen_washout": deep_gen_now,
        "stag_bear": stag_bear_now,
        "bounce_ok": bounce_ok_now,
        "turn_ok": turn_ok_now,
        "euph_armed": euph_armed_now,
        "cycle_mature": cycle_mature_now,
        "fresh_pullback_ok": fresh_pullback_ok_now,
        "score_window_ok": score_window_ok_now,
        "cap_turn_ceil": cap_turn_ceil,
        "cap_arm_days_left": cap_arm_days_left,
    }

    # Si hay Trampa Goldilocks estando el score global por debajo de 65, reflejarlo en la fase táctica
    if trap_active and score_now < 65.0:
        phase = {
            "key": "goldilocks_trap",
            "label": "Trampa Goldilocks (euforia en Mercado)",
            "tone": "amber" if canaries_active < 3 else "red",
            "guidance": (
                f"Mercado & Posicionamiento en {market_sub:.1f}/100 con Macro en {macro_sub:.1f}/100 ({canaries_active}/5 canarios activos): "
                "no perseguir rallies; gestionar recortes escalonados desde la Sección 3."
            ),
        }

    regime_label = regime["label"] if isinstance(regime, dict) else str(regime)

    # --- Checklist de 4 Puertas Reales de Compra V4.1 (paridad 1:1 con Backtest 10A cap_raw) ---
    gate1_armed = bool(green_confirmed_now or (cap_armed_now and fresh_pullback_ok_now))
    gate2_macro_free = bool(green_confirmed_now or (not hike_wall_now))
    gate3_bounce = bool(green_confirmed_now or (bounce_ok_now and score_window_ok_now))
    gate4_turn = bool(green_confirmed_now or turn_ok_now)

    sc_bounce_fmt = f"{sc_bounce_min:g}"
    mkt_bounce_fmt = f"{mkt_bounce_min:g}"
    g1_parts: list[str] = []
    if cap_armed_now:
        win_bits: list[str] = []
        if sc_min_arm is not None:
            win_bits.append(f"mín Score {sc_min_arm:.1f} ({cap_arm_win}d)")
        if mkt_min20 is not None:
            win_bits.append(f"Mkt {mkt_min20:.1f} (20d)")
        if vxn_max20 is not None and vxn_max20 >= cap_vxn_panic:
            win_bits.append(f"^VXN {vxn_max20:.1f}")
        elif vt_max20 is not None and vt_max20 >= cap_vt_panic:
            win_bits.append(f"VIX/3M {vt_max20:.2f}")
        if win_bits:
            g1_parts.append(" · ".join(win_bits))
        if bear_exh_now:
            g1_parts.append("Doble suelo bajista")
        if cap_arm_days_left is not None:
            g1_parts.append(f"Ventana: {cap_arm_days_left} ses.")
        if not fresh_pullback_ok_now:
            dd_txt = f" ({dd25_min15:.1f}%)" if dd25_min15 is not None else ""
            g1_parts.append(f"Falta caída fresca ≤{cap_fresh_dd25_min:g}%{dd_txt}")
    else:
        g1_parts.append(f"Score {score_now:.1f}")
        if market_sub is not None:
            g1_parts.append(f"Mkt {market_sub:.1f}")
    if credit_buy and credit_triggers:
        g1_parts.append(f"Crédito: {credit_triggers[0]}")

    if deep_gen_now:
        g2_reading = "LIBRE · Lavado profundo activo (supera Muro de Subidas)"
    elif hike_wall_now:
        pol_gap = (pol_bp - hike_pol_th) if pol_bp is not None else 0.0
        g2_reading = (
            f"BLOQUEADA · Policy {pol_bp:+.0f} pb (a −{pol_gap + 1:.0f} pb de liberar) · PCE {pce_yoy:.2f}% · QQQ < SMA200"
            if (pol_bp is not None and pce_yoy is not None)
            else "BLOQUEADA por Muro de Subidas"
        )
    else:
        g2_reading = (
            f"LIBRE · Policy {pol_bp:+.0f} pb · PCE {pce_yoy:.2f}%"
            if (pol_bp is not None and pce_yoy is not None)
            else "LIBRE (sin Muro de Subidas)"
        )

    g3_core = (
        f"Score +{sc_bounce_15d:.1f} vs mín.15d (≥+{sc_bounce_fmt}) · "
        + (f"Mkt +{mkt_bounce_15d:.1f} (≥+{mkt_bounce_fmt}) · " if mkt_bounce_15d is not None else "")
        + ("≥ MA3 ✓" if above_ma3 else "< MA3")
    )
    if not score_window_ok_now and not green_confirmed_now:
        g3_reading = f"Fuera de ventana (Score {score_now:.1f} ≥ {cap_turn_ceil:.0f}) · {g3_core}"
    else:
        g3_reading = g3_core

    if qqq_px is not None and target_sma_px is not None:
        dist_target_pct = (target_sma_px / qqq_px - 1.0) * 100.0
        sma_gap_txt = f"{dist_target_pct:+.1f}%" if dist_target_pct > 0 else "superada ✓"
        vt_txt = (
            f" · VIX/VIX3M {vix_term_now:.2f} (≤{vt_target_max:.2f})"
            if vix_term_now is not None
            else ""
        )
        g4_reading = f"QQQ ${qqq_px:.0f} vs {target_sma_lbl} ${target_sma_px:.0f} ({sma_gap_txt}){vt_txt}"
    else:
        g4_reading = (
            f"VIX/VIX3M {vix_term_now:.2f} (≤{vt_target_max:.2f})"
            if vix_term_now is not None
            else "N/D"
        )

    bottom_checks = [
        {
            "id": "b_armed",
            "label": f"1. Suelo armado (Score <{cap_max:.0f} en {cap_arm_win}d o pánico Mkt/VXN + caída fresca)",
            "met": gate1_armed,
            "reading": " · ".join(g1_parts),
        },
        {
            "id": "b_macro_gate",
            "label": "2. Puerta macro libre (sin Muro de Subidas o con lavado profundo <18)",
            "met": gate2_macro_free,
            "reading": g2_reading,
        },
        {
            "id": "b_bounce",
            "label": f"3. Rebote en ventana (Score <{cap_turn_ceil:.0f}, +{sc_bounce_fmt} pts, Mkt ≥+{mkt_bounce_fmt} y ≥MA3)",
            "met": gate3_bounce,
            "reading": g3_reading,
        },
        {
            "id": "b_price_vol",
            "label": f"4. Giro de precio y volatilidad (QQQ > {target_sma_lbl} y VIX/3M ≤ {vt_target_max:.2f})",
            "met": gate4_turn,
            "reading": g4_reading,
        },
    ]
    bottom_met = sum(1 for c in bottom_checks if c["met"])
    if green_confirmed_now:
        b_status = "Señal de Compra Confirmada"
        b_tone = "green"
        b_text = (
            f"Todas las puertas de compra están confirmadas ({bottom_met}/4): "
            + ("Capitulación Estructural activa" if cap_conf_now else "Lavado Táctico en V activo")
            + ". Ventana de alta convicción para desplegar tramos de compra"
            + (" espaciando cada entrada por freno monetario." if monetary_headwind_active else ".")
        )
    elif gate1_armed and hike_wall_now and not score_window_ok_now:
        b_status = f"Armado · Muro de Subidas y Score ≥{cap_turn_ceil:.0f}"
        b_tone = "amber"
        b_text = (
            f"{bottom_met}/4 condiciones activas: el pánico reciente dejó armado el suelo, pero el Score ({score_now:.1f}) ya salió "
            f"de la ventana de compra (<{cap_turn_ceil:.0f}) y el Muro de Subidas sigue activo. No perseguir el rebote."
        )
    elif gate1_armed and hike_wall_now:
        b_status = "Armado · Frenado por Muro de Subidas"
        b_tone = "amber"
        b_text = (
            f"{bottom_met}/4 condiciones activas: el miedo ya está armado, pero el Muro de Subidas (tipos restrictivos + inflación alta bajo SMA200) "
            "bloquea la señal verde para evitar compras prematuras tipo 2022. Preparar niveles y esperar liberación o lavado profundo."
        )
    elif cap_armed_now and not score_window_ok_now:
        b_status = f"Armado · Score fuera de ventana (<{cap_turn_ceil:.0f})"
        b_tone = "amber"
        b_text = (
            f"{bottom_met}/4 condiciones activas: el susto reciente armó la ventana, pero el Score ({score_now:.1f}) ya rebotó por encima de {cap_turn_ceil:.0f}. "
            "Backtest 10A no dispara compra verde persiguiendo rebotes altos; esperar un nuevo retroceso."
        )
    elif bottom_met >= 3:
        b_status = "A punto de confirmar giro"
        b_tone = "teal"
        b_text = f"{bottom_met}/4 condiciones activas: solo falta la última confirmación de precio/rebote para activar señal de compra."
    elif bottom_met == 2:
        b_status = "Estabilización inicial (falta confirmación)"
        b_tone = "teal"
        b_text = "2/4 condiciones activas: el estrés empieza a frenar, pero todavía falta confirmación de rebote y precio antes de cargar tramos 2–3."
    else:
        b_status = "Suelo aún sin confirmar"
        b_tone = "amber"
        b_text = f"Solo {bottom_met}/4 condiciones activas: el ajuste sigue en marcha. Limitarse a preparar liquidez y niveles límite."

    sell_mode_active = bool(euph_conf_now or score_now >= 65.0 or early_warning.get("active") or trap_active)
    cap_armed_active = bool(cap_armed_now and not sell_mode_active)

    bottom_confirmation = {
        "relevant": bool((buy_plan_allowed or cap_armed_active) and not sell_mode_active),
        "met_count": bottom_met,
        "total": len(bottom_checks),
        "status": b_status,
        "tone": b_tone,
        "summary": b_text,
        "checks": bottom_checks,
    }

    # --- Plan táctico por tramos (secuencial y 100% coherente con las puertas de confirmación) ---
    if (buy_plan_allowed or cap_armed_active) and not sell_mode_active:
        t1_blocked_by_wall = bool(hike_wall_now and score_now >= cap_max and not green_confirmed_now)
        t1_met = bool(
            green_confirmed_now
            or (
                not t1_blocked_by_wall
                and (score_now < cap_max or credit_buy or (pct_sec is not None and pct_sec < 25 and score_now < 32.0))
            )
        )
        t2_met = bool(
            green_confirmed_now
            or (
                t1_met
                and vix_term_now is not None
                and vix_term_now <= 0.98
                and (vix_term_5d is not None and vix_term_5d <= 0.0)
                and (hy_5d is None or hy_5d <= 0.0)
            )
        )
        t3_met = bool(green_confirmed_now)
        t4_active = bool((sahm_now is not None and sahm_now >= 0.50) or monetary_headwind_active or hike_wall_now)

        if credit_buy and credit_triggers and t1_blocked_by_wall:
            t1_reading = f"EN ESPERA (Muro Subidas) · {credit_triggers[0]} · Score {score_now:.1f}"
        elif credit_triggers and credit_buy:
            t1_reading = f"ACTIVO ({credit_triggers[0]}) · Score {score_now:.1f}"
        elif green_confirmed_now:
            t1_reading = f"ACTIVO (Señal de compra) · Score {score_now:.1f}"
        else:
            t1_reading = f"Score {score_now:.1f} · Sectores US {pct_sec:.0f}%" if pct_sec is not None else f"Score {score_now:.1f}"

        tranche_plan = {
            "mode": "buy",
            "title": "Plan táctico de compras escalonadas",
            "steps": [
                {
                    "id": "t1",
                    "title": "Tramo 1 (20–25%): Primera entrada en zona de capitulación",
                    "detail": (
                        f"Requiere Score <{cap_max:.0f} o alerta de crédito sin bloqueo por Muro de Subidas (tamaño reducido si cae aún)."
                    ),
                    "met": t1_met,
                    "reading": t1_reading,
                },
                {
                    "id": "t2",
                    "title": "Tramo 2 (30%): Volatilidad y crédito dejan de empeorar",
                    "detail": "Solo tras Tramo 1: curva VIX ≤ 0.98 bajando en 1S y spreads HY planos o cediendo.",
                    "met": t2_met,
                    "reading": (
                        f"VIX/VIX3M {vix_term_now:.2f}"
                        + (f" (1S {vix_term_5d:+.2f})" if vix_term_5d is not None else "")
                        + (f" · HY 1S {hy_5d:+.0f} pb" if hy_5d is not None else "")
                        if vix_term_now is not None
                        else "N/D"
                    ),
                },
                {
                    "id": "t3",
                    "title": "Tramo 3 (45%): Compra Confirmada",
                    "detail": "Sincronizado 1:1 con el Backtest 10A (Capitulación Confirmada o Lavado Táctico en V).",
                    "met": t3_met,
                    "reading": (
                        "ACTIVO · " + ("Capitulación confirmada" if cap_conf_now else "Lavado en V")
                        if t3_met
                        else f"Confirmación: {bottom_met}/4 · Score +{sc_bounce_15d:.1f} (15d)"
                    ),
                },
                {
                    "id": "t4",
                    "title": "Regla de ritmo / Muro de Subidas",
                    "detail": "Con Muro de Subidas, freno monetario o Sahm ≥ 0.50, espaciar compras 3–4 semanas y priorizar calidad.",
                    "met": t4_active,
                    "reading": (
                        "ACTIVA: Muro de Subidas · espaciar 3–4 sem."
                        if hike_wall_now
                        else ("ACTIVA: freno monetario/Sahm · espaciar compras" if t4_active else "Normal (sin freno económico ni de tipos)")
                    ),
                },
            ],
        }
    elif sell_mode_active:
        step2_sell_met = bool(
            euph_conf_now
            or early_warning.get("active")
            or (trap_active and canaries_active >= 2)
            or (score_now >= euph_min and cycle_mature_now and top_met >= 2)
        )
        step3_sell_met = bool(
            (cycle_mature_now and euph_conf_now)
            or (cycle_mature_now and top_met >= 3 and (score_now >= 68.0 or early_warning.get("active") or trap_active))
        )
        tranche_plan = {
            "mode": "sell",
            "title": "Plan táctico de gestión de beneficios y riesgo",
            "steps": [
                {
                    "id": "s1",
                    "title": "Paso 1: Frenar compras por FOMO y subir stops",
                    "detail": "Score en Calentamiento (≥65) o Trampa Goldilocks (Mercado ≥ 76): no añadir capital nuevo en beta alta.",
                    "met": bool(euph_conf_now or score_now >= 65.0 or trap_active or early_warning.get("active")),
                    "reading": f"Score {score_now:.1f} · Mercado {market_sub:.0f}/100" if market_sub is not None else f"Score {score_now:.1f} / 100",
                },
                {
                    "id": "s2",
                    "title": "Paso 2: Recorte táctico 10–15% en posiciones muy extendidas",
                    "detail": "Disparado por Alerta Temprana Tech, Trampa Goldilocks (≥2 canarios) o Euforia con primeras grietas.",
                    "met": step2_sell_met,
                    "reading": f"Alerta Tech {early_warning['conditions_met']}/4 · Canarios {canaries_active}/5",
                },
                {
                    "id": "s3",
                    "title": "Paso 3: Tramo táctico final / liquidez (+20%, núcleo 55%)",
                    "detail": "Solo cuando se confirma giro de techo (Euforia confirmada o ≥ 3/4 grietas en ciclo maduro).",
                    "met": step3_sell_met,
                    "reading": (
                        "ACTIVO · Euforia confirmada"
                        if euph_conf_now
                        else (f"Confirmación techo {top_met}/4 · ^VXN {vxn_now:.1f}" if vxn_now is not None else f"Confirmación techo {top_met}/4")
                    ),
                },
            ],
        }
    else:
        tranche_plan = {
            "mode": "hold",
            "title": "Disciplina en régimen neutral (sin extremos)",
            "steps": [
                {
                    "id": "h1",
                    "title": "Mantener núcleo invertido",
                    "detail": "Entre 40 y 65 no hay asimetría extrema: evitar sobreoperar por ruido semanal.",
                    "met": True,
                    "reading": f"Score {score_now:.1f} · {consec_days} ses. en {regime_label}",
                },
                {
                    "id": "h2",
                    "title": f"Preparar compras si perfora < {cap_max:.0f}",
                    "detail": "Definir lista de líderes de calidad y tramos antes de que llegue una corrección.",
                    "met": False,
                    "reading": f"A {to_cap:.1f} pts de Capitulación",
                },
                {
                    "id": "h3",
                    "title": f"Preparar recortes con Alerta Tech o ≥ {euph_min:.0f}",
                    "detail": "Identificar posiciones más extendidas para deshacer tramos cuando aparezca agotamiento.",
                    "met": False,
                    "reading": f"A {to_euph:.1f} pts de Euforia",
                },
            ],
        }

    # --- Niveles clave dinámicos de precio (QQQ, SMH y SPY) con disparador real V4.1 y soporte siempre bajo precio ---
    smh_s = _col_or_nan(scored, "price_smh").dropna()
    spy_s = _col_or_nan(scored, "price_spy").dropna()

    def _series_levels(
        ticker: str,
        ser: pd.Series,
        px: float | None,
        s20: float | None,
        s50: float | None,
        s200: float | None,
        hi52: float | None,
        trim_ext: float,
    ) -> dict[str, Any] | None:
        if px is None:
            if ser.empty:
                return None
            px = _clean_float(float(ser.iloc[-1]), 2)
        if px is None:
            return None
        s15 = _clean_float(float(ser.iloc[-15:].mean()), 2) if len(ser) >= 10 else None
        if s20 is None and len(ser) >= 15:
            s20 = _clean_float(float(ser.iloc[-20:].mean()), 2)
        if s50 is None and len(ser) >= 30:
            s50 = _clean_float(float(ser.iloc[-50:].mean()), 2)
        if s200 is None and len(ser) >= 120:
            s200 = _clean_float(float(ser.iloc[-200:].mean()), 2)
        if hi52 is None and len(ser) >= 20:
            hi52 = _clean_float(float(ser.iloc[-252:].max()), 2)
        lo52 = _clean_float(float(ser.iloc[-252:].min()), 2) if len(ser) >= 20 else None

        dd52 = round((px / hi52 - 1.0) * 100.0, 1) if (hi52 and hi52 > 0) else None
        dist200 = round((px / s200 - 1.0) * 100.0, 1) if (s200 and s200 > 0) else None

        # Soporte dinámico siempre estrictamente por debajo del precio actual (evita mostrar -20% por encima del precio)
        deep_zone = None
        deep_label = "−20% máx."
        if hi52 and hi52 > 0:
            for pct_drop in (0.20, 0.30, 0.40, 0.50):
                lvl = round(hi52 * (1.0 - pct_drop), 2)
                if lvl < px * 0.99:
                    deep_zone = lvl
                    deep_label = f"−{int(round(pct_drop * 100))}% máx."
                    break
            if deep_zone is None:
                deep_zone = round(px * 0.90, 2)
                deep_label = "−10% spot"

        # Disparador de giro según modo (compra: recuperación SMA20/SMA15; techo: pérdida SMA20)
        if ((buy_plan_allowed or cap_armed_active) and not sell_mode_active) or (s200 is not None and px < s200):
            trig_px = s20 if stag_bear_now else (s15 or s20)
            trig_lbl = "Giro alcista (SMA20)" if stag_bear_now else "Giro alcista (SMA15)"
        else:
            trig_px = s20
            trig_lbl = "Ruptura bajista (SMA20)"
        trig_dist = round((trig_px / px - 1.0) * 100.0, 1) if (trig_px and px > 0) else None

        return {
            "ticker": ticker,
            "price": px,
            "sma15": s15,
            "sma20": s20,
            "sma50": s50,
            "sma200": s200,
            "low_52w": lo52,
            "dist_sma200_pct": dist200,
            "drawdown_52w_pct": dd52,
            "deep_buy_zone": deep_zone,
            "deep_buy_label": deep_label,
            "v4_trigger_label": trig_lbl,
            "v4_trigger_price": trig_px,
            "v4_trigger_dist_pct": trig_dist,
            "trim_zone": round(s200 * (1.0 + trim_ext), 2) if s200 else None,
        }

    key_levels = [
        lv
        for lv in (
            _series_levels("QQQ", qqq_s, qqq_px, qqq_sma20, qqq_sma50, qqq_sma200, qqq_52w, 0.16),
            _series_levels("SMH", smh_s, smh_px, smh_sma20, smh_sma50, smh_sma200, smh_52w, 0.25),
            _series_levels("SPY", spy_s, None, None, None, None, None, 0.12),
        )
        if lv is not None
    ]

    # --- Banda orientativa de exposición a bolsa sobre el peso estratégico del inversor ---
    p_key = phase["key"]
    if (cycle_mature_now and euph_conf_now) or (score_now >= euph_min and p_key == "rolling_over") or (trap_active and canaries_active >= 3):
        exp_band = "60–75% de tu peso objetivo"
        exp_note = "Giro de techo confirmado: recortar 15–30% de forma escalonada (ver Sección 3 para Mag7/Semis) y aparcar en monetario remunerado."
    elif early_warning.get("active") or (score_now >= euph_min and p_key == "accelerating"):
        exp_band = "75–85% de tu peso objetivo"
        exp_note = "Valoración/extensión tech exigente con tendencia aún viva: deshacer 10–15% solo en las posiciones más extendidas y ceñir stops chandelier sin vender el resto antes de tiempo."
    elif score_now >= 65.0 or trap_active:
        exp_band = "85–95% de tu peso objetivo"
        exp_note = (
            "Trampa Goldilocks activa: no añadir capital nuevo en tech; subir stops chandelier y vigilar canarios de techo."
            if trap_active
            else "No añadir capital nuevo; subir stops dinámicos y dejar definida la escalera de recorte."
        )
    elif green_confirmed_now:
        if monetary_headwind_active or (sahm_now is not None and sahm_now >= 0.50):
            exp_band = "95–105% (compra escalonada)"
            exp_note = "Señal de compra confirmada con freno monetario/Sahm: desplegar tramos de compra espaciados 3–4 semanas."
        else:
            exp_band = "100–110% (compra confirmada)"
            exp_note = "Señal de compra confirmada sin freno monetario: desplegar la caja reservada hacia líderes tech y bolsa amplia."
    elif hike_wall_now and score_now >= cap_max:
        exp_band = "85–95% (pausa por Muro de Subidas)"
        exp_note = "Muro de Subidas bloqueando compras plenas: no vender por pánico, preservar liquidez y esperar <25 o giro confirmado."
    elif (buy_plan_allowed or cap_armed_now) and score_now < cap_max:
        if p_key == "falling_knife" or monetary_headwind_active or hike_wall_now:
            exp_band = "85–95% (desplegando Tramo 1)"
            exp_note = "Aún sin confirmación de giro o con freno monetario: desplegar solo tramo 1 y reservar 10–20% de pólvora seca para tramos 2–3."
        else:
            exp_band = "100–105% (zona contrarian)"
            exp_note = "Suelo estabilizado en capitulación: desplegar progresivamente la caja reservada hacia líderes tech y bolsa amplia."
    elif score_now < 40.0:
        exp_band = "90–100% (preparando liquidez)"
        exp_note = "Mantener núcleo invertido sin vender por pánico; reservar caja táctica esperando confirmación de giro."
    else:
        exp_band = "95–100% (cartera núcleo)"
        exp_note = "Régimen equilibrado: mantener tu asignación estratégica sin sobreoperar."

    equity_exposure_guide = {
        "band": exp_band,
        "note": exp_note,
    }

    # --- Capa 1: Tarjeta de Veredicto Único ("¿Qué hacer HOY?") sin contradicciones ---
    verdict_blockers: list[str] = []
    verdict_catalysts: list[str] = []

    if hike_wall_now:
        verdict_blockers.append(
            f"Muro de Subidas (Policy {pol_bp:+.0f} pb · PCE {pce_yoy:.2f}% · QQQ < SMA200)"
            if (pol_bp is not None and pce_yoy is not None)
            else "Muro de Subidas activo"
        )
    elif monetary_headwind_active:
        verdict_blockers.append("Freno de tipos e inflación (espaciar 3–4 sem.)")
    if sahm_now is not None and sahm_now >= 0.50:
        verdict_blockers.append(f"Regla de Sahm activa ({sahm_now:.2f} ≥ 0.50)")
    if not cycle_mature_now and score_now >= 65.0:
        verdict_blockers.append("Ciclo inmaduro (<63 ses. post-capitulación)")
    if trap_active:
        verdict_blockers.append(f"Trampa Goldilocks (Mkt {market_sub:.0f} vs Macro {macro_sub:.0f})")

    if cap_armed_active and not green_confirmed_now:
        verdict_catalysts.append(
            "Doble suelo bajista armado" if bear_exh_now else f"Capitulación armada (Mkt {market_sub:.0f})" if market_sub is not None else "Capitulación armada"
        )
    if credit_buy and credit_triggers:
        verdict_catalysts.extend(credit_triggers[:2])
    if top_canaries["relevant"] and canaries_active >= 2:
        verdict_catalysts.append(f"Canarios de techo: {canaries_active}/5 activos")

    if cycle_mature_now and euph_conf_now:
        v_key, v_label, v_tone = "tactical_sell", "Venta táctica · Reducir riesgo", "red"
        v_head = "Euforia confirmada: ejecutar recortes escalonados (15–30%) en posiciones extendidas y aparcar en liquidez remunerada."
        v_pace = "Escalonar ventas en activos armados de Sección 3"
        v_next = "Vigilar estabilización de QQQ sobre SMA50 o caída de Top Risk antes de recomprar."
    elif early_warning.get("active") or (trap_active and canaries_active >= 3):
        v_key, v_label, v_tone = "trim_1", "Recorte parcial (10–15%) · Sin FOMO", "amber"
        v_head = "Alerta Temprana Tech o Trampa Goldilocks con grietas: asegurar beneficios parciales y ceñir stops sin añadir capital nuevo."
        v_pace = "Recorte selectivo en ganadoras extendidas (Sección 3)"
        v_next = "Confirmación de venta adicional si QQQ pierde SMA20 × 2d o SMA50 con score ≥ 68."
    elif green_confirmed_now:
        v_key = "buy_confirmed"
        v_label = "Compra Confirmada · Desplegar tramos"
        v_tone = "green"
        v_head = (
            "Capitulación estructural confirmada: ventana de alta convicción para comprar líderes de calidad"
            if cap_conf_now
            else "Lavado Táctico en V confirmado: corrección rápida calmada dentro de tendencia alcista primaria"
        ) + (" espaciando cada tramo 3–4 semanas." if monetary_headwind_active else " en tramos disciplinados.")
        v_pace = "Espaciar tramos 3–4 sem. (freno monetario)" if monetary_headwind_active else "Ejecutar tramos 2–3 de forma escalonada"
        v_next = "Mantener disciplina de tramos; solo pausar si QQQ vuelve a perder mínimos recientes."
    elif hike_wall_now and score_now >= cap_max:
        v_key, v_label, v_tone = "wait_prepare", "Pausa táctica · Muro de Subidas", "amber"
        if score_now >= 40.0 and not score_window_ok_now:
            v_head = (
                f"Rebote tras el susto reciente (Score {score_now:.1f}, ya fuera de ventana <{cap_turn_ceil:.0f}), pero el Muro de Subidas sigue activo: "
                "no perseguir el rebote, mantener caja/bonos reales y esperar desbloqueo macro o nuevo retroceso."
            )
        elif score_now >= 40.0:
            v_head = (
                f"Score en zona neutral ({score_now:.1f}) con suelo armado en la ventana reciente, pero el Muro de Subidas bloquea compras plenas: "
                "mantener caja/bonos reales y esperar desbloqueo o lavado profundo."
            )
        else:
            v_head = (
                "Estrés elevado con suelo armado, pero el Muro de Subidas bloquea compras plenas para evitar trampas bajistas: "
                "no vender por pánico, mantener caja/bonos reales y esperar señal de compra confirmada."
            )
        v_pace = "Sin prisa · preparar lista y órdenes límite"
        if turn_ok_now and not score_window_ok_now:
            v_next = (
                f"Desbloquear Muro (Policy < +{hike_pol_th:.0f} pb) y esperar retroceso a Score <{cap_turn_ceil:.0f} (giro {target_sma_lbl} ya superado)."
            )
        elif turn_ok_now:
            v_next = (
                f"Desbloquear Muro (Policy < +{hike_pol_th:.0f} pb o lavado <18); QQQ ya sostiene giro sobre {target_sma_lbl}."
            )
        else:
            v_next = (
                f"Desbloquear Muro (Policy < +{hike_pol_th:.0f} pb o lavado <18) y cierre QQQ > {target_sma_lbl} (${target_sma_px:.0f})."
                if target_sma_px is not None
                else f"Desbloquear Muro (Policy < +{hike_pol_th:.0f} pb) y confirmación de rebote."
            )
    elif score_now < cap_max:
        v_key, v_label, v_tone = "cautious_tranche_1", "Tramo 1 cauteloso · Esperar confirmación", "teal"
        v_head = (
            f"Score en zona de capitulación ({score_now:.1f} < {cap_max:.0f}), pero con {bottom_met}/4 condiciones confirmadas: "
            "solo primer tramo pequeño (20–25%) y guardar pólvora seca hasta confirmación."
        )
        v_pace = "Espaciar tramos 3–4 sem. (freno monetario/caída)" if (monetary_headwind_active or hike_wall_now) else "Tramo 1 ahora · tramos 2–3 al confirmar giro"
        v_next = (
            f"Confirmación al superar QQQ {target_sma_lbl} (${target_sma_px:.0f}) con rebote de Score (+{sc_bounce_min:g}) y Mercado (+{mkt_bounce_min:g})."
            if target_sma_px is not None
            else "Confirmación de rebote en Score, Mercado y precio para liberar Tramo 3."
        )
    elif score_now < 40.0 or cap_armed_active:
        v_key, v_label, v_tone = "wait_prepare", "Preparar liquidez · Vigilar confirmación", "teal"
        v_head = (
            f"Entorno de miedo/estrés ({score_now:.1f}/100) con {bottom_met}/4 condiciones activas: "
            "mantener núcleo sin vender por pánico y preparar liquidez para el giro confirmado."
            if score_now < 40.0
            else f"Suelo armado en ventana reciente con Score ya en {score_now:.1f}/100 ({bottom_met}/4 puertas activas): "
            "no perseguir rebotes fuera de ventana y preparar liquidez para un nuevo retroceso."
        )
        v_pace = "Preparación · sin compras agresivas todavía"
        if turn_ok_now and not score_window_ok_now:
            v_next = f"Nuevo retroceso a Score <{cap_turn_ceil:.0f} (a {max(0.0, round(score_now - cap_turn_ceil, 1)):.1f} pts) o capitulación <{cap_max:.0f}."
        else:
            v_next = (
                f"Perforar <{cap_max:.0f} (a {to_cap:.1f} pts) o confirmar giro sobre {target_sma_lbl} (${target_sma_px:.0f})."
                if target_sma_px is not None
                else f"Perforar <{cap_max:.0f} (a {to_cap:.1f} pts) o confirmar rebote."
            )
    elif score_now >= 65.0 or trap_active:
        v_key, v_label, v_tone = "watch_top", "Frenar FOMO · Subir stops", "amber"
        v_head = (
            "Zona de calentamiento o Trampa Goldilocks sin ruptura confirmada aún: dejar correr el núcleo con stops dinámicos sin añadir capital nuevo."
        )
        v_pace = "Sin compras nuevas · preparar escalera Sección 3"
        v_next = f"Recorte parcial si salta Alerta Tech ({early_warning['conditions_met']}/{early_warning['required']}) o ≥2 canarios con ruptura SMA20."
    else:
        v_key, v_label, v_tone = "hold_core", "Mantener cartera núcleo", "slate"
        v_head = "Régimen equilibrado sin asimetría extrema: mantener exposición estratégica sin sobreoperar por ruido semanal."
        v_pace = "Disciplina pasiva · revisar semanalmente"
        v_next = f"Vigilar extremos: Compra si <{cap_max:.0f} (a {to_cap:.1f} pts) o Euforia si ≥{euph_min:.0f} (a {to_euph:.1f} pts)."

    decision_verdict = {
        "action_key": v_key,
        "action_label": v_label,
        "tone": v_tone,
        "headline": v_head,
        "pace": v_pace,
        "blockers": verdict_blockers,
        "catalysts": verdict_catalysts,
        "next_trigger": v_next,
    }

    v_washout_info = {
        "active": v_wash_now,
        "label": "Suelo táctico en V confirmado" if v_wash_now else "Sin washout táctico en V activo",
        "summary": (
            "Corrección rápida con pico de volatilidad (^VXN / backwardation VIX) ya estabilizada sobre SMA10 dentro de una tendencia primaria alcista."
            if v_wash_now
            else "Sin señal de lavado rápido de volatilidad en tendencia alcista."
        ),
    }

    if hike_wall_rebound_now:
        mkt_bits: list[str] = []
        if mkt_bounce_15d is not None:
            mkt_bits.append(f"+{mkt_bounce_15d:.1f} pts en 15d")
        if mkt_min20 is not None:
            mkt_bits.append(f"mín. 20d: {mkt_min20:.1f}")
        mkt_txt = f" ({' · '.join(mkt_bits)})" if mkt_bits else ""
        vt_note = f" y VIX/VIX3M calmándose ({vix_term_now:.2f})" if vix_term_now is not None else ""
        hw_metrics = (
            f"Policy {pol_bp:+.0f} pb · Core PCE {pce_yoy:.2f}% · QQQ < SMA200"
            if (pol_bp is not None and pce_yoy is not None)
            else "tipos restrictivos e inflación alta con QQQ < SMA200"
        )
        hike_wall_rebound_info: dict[str, Any] = {
            "active": True,
            "label": "Rebote táctico bajo Muro de Subidas",
            "summary": (
                f"El bloque Mercado descarga pánico extremo{mkt_txt} con QQQ sobre SMA15{vt_note}, "
                f"pero el Muro de Subidas sigue activo ({hw_metrics})."
            ),
            "caution": (
                "No equivale a una señal Verde estructural (riesgo de bear-market rally tipo jul-2022). "
                "Si se aprovecha, limitar a un primer tramo pequeño y stop estricto."
            ),
            "mkt_min20": mkt_min20,
            "mkt_bounce_15d": mkt_bounce_15d,
        }
    else:
        hike_wall_rebound_info = {
            "active": False,
            "label": "Sin rebote táctico bajo Muro de Subidas",
            "summary": "",
            "caution": "",
            "mkt_min20": mkt_min20,
            "mkt_bounce_15d": mkt_bounce_15d,
        }

    resolved_credit_tier = credit_alert_tier or (
        "selective" if credit_buy else ("watch" if credit_watch_triggers else "none")
    )
    resolved_credit_watch = list(credit_watch_triggers or [])

    return {
        "consecutive_days_in_regime": consec_days,
        "score_5d_delta": score_5d,
        "score_1m_delta": score_1m,
        "min_1m_score": min_1m,
        "max_1m_score": max_1m,
        "cycle_mature": cycle_mature_now,
        "euphoria_confirmed": euph_conf_now,
        "capitulation_confirmed": cap_conf_now,
        "active_signal_state": active_sig_payload,
        "decision_verdict": decision_verdict,
        "v4_gates": v4_gates,
        "v_washout": v_washout_info,
        "hike_wall_rebound": hike_wall_rebound_info,
        "signal_phase": phase,
        "monetary_headwind": monetary_headwind,
        "goldilocks_trap": goldilocks_trap,
        "top_canaries": top_canaries,
        "top_confirmation": top_confirmation,
        "proximity": {
            "to_capitulation_pts": to_cap,
            "to_euphoria_pts": to_euph,
            "hy_to_alert_bp": hy_dist,
            "hy_alert_threshold_bp": hy_th,
            "ew_conditions_met": int(early_warning["conditions_met"]),
            "ew_required": int(early_warning["required"]),
            "next_watch": next_watch,
            "credit_triggers": credit_triggers if credit_buy else [],
            "credit_alert_tier": resolved_credit_tier,
            "credit_watch_triggers": resolved_credit_watch,
        },
        "tranche_plan": tranche_plan,
        "bottom_confirmation": bottom_confirmation,
        "key_levels": key_levels,
        "equity_exposure_guide": equity_exposure_guide,
    }


# ======================================================================
# 4. CONTEXTO GLOBAL DIARIO: DÓLAR (UUP) Y COBRE/ORO (CPER / GLD)
# ======================================================================

def build_global_context(scored: pd.DataFrame, latest: pd.Series) -> dict[str, Any] | None:
    """Construye el panel informativo de contexto global diario: Dólar (UUP), EUR/USD (lente inversor EUR) y Cobre/Oro."""
    uup = _clean_float(latest.get("uup_price"), 2)
    uup_3m = _clean_float(latest.get("uup_roc_3m_pct"), 1)
    uup_dist = _clean_float(latest.get("uup_dist_sma200_pct"), 1)
    uup_pct = _clean_float(latest.get("uup_2y_pct"), 0)

    eurusd = _clean_float(latest.get("eurusd_price"), 4)
    eurusd_sma200 = _clean_float(latest.get("eurusd_sma200"), 4)
    eurusd_dist = _clean_float(latest.get("eurusd_dist_sma200_pct"), 1)
    eurusd_3m = _clean_float(latest.get("eurusd_roc_3m_pct"), 1)
    eurusd_pct = _clean_float(latest.get("eurusd_2y_pct"), 0)
    qqq_3m_usd = _clean_float(latest.get("qqq_roc_3m_pct"), 1)
    qqq_3m_eur = _clean_float(latest.get("qqq_eur_roc_3m_pct"), 1)
    smh_3m_usd = _clean_float(latest.get("smh_roc_3m_pct"), 1)
    smh_3m_eur = _clean_float(latest.get("smh_eur_roc_3m_pct"), 1)

    cg_ratio = _clean_float(latest.get("copper_gold_ratio"), 4)
    cg_dist = _clean_float(latest.get("copper_gold_dist_sma200_pct"), 1)
    cg_3m = _clean_float(latest.get("copper_gold_roc_3m_pct"), 1)
    cg_pct = _clean_float(latest.get("copper_gold_2y_pct"), 0)
    cper_3m = _clean_float(latest.get("cper_roc_3m_pct"), 1)
    gld_3m = _clean_float(latest.get("gld_roc_3m_pct"), 1)

    if uup is None and cg_ratio is None and eurusd is None:
        return None

    # Diagnóstico del Dólar (UUP) — considerar TANTO momentum 3M como percentil extremo 2A
    if (uup_3m is not None and uup_3m >= 3.0) or (uup_pct is not None and uup_pct >= 85.0):
        usd_label = "Dólar fuerte (viento en contra)"
        usd_tone = "red"
        usd_text = (
            f"El dólar (UUP) cotiza en zona exigente (percentil {uup_pct:.0f} de 2A; {uup_3m:+.1f}% en 3M), "
            "endureciendo la liquidez global y presionando beneficios exteriores de megacaps USA."
            if (uup_pct is not None and uup_3m is not None)
            else "El dólar (UUP) muestra fortaleza elevada, endureciendo las condiciones financieras globales."
        )
    elif (uup_3m is not None and uup_3m <= -3.0) or (uup_pct is not None and uup_pct <= 15.0):
        usd_label = "Dólar débil (viento de cola)"
        usd_tone = "green"
        usd_text = (
            f"El dólar (UUP) cotiza débil ({uup_3m:+.1f}% en 3M; percentil {uup_pct:.0f} de 2A), "
            "relajando la presión financiera global y apoyando a tecnología, emergentes y materias primas."
            if (uup_pct is not None and uup_3m is not None)
            else "El dólar (UUP) cede terreno, aportando viento de cola a activos de riesgo."
        )
    else:
        usd_label = "Dólar estable"
        usd_tone = "slate"
        usd_text = f"El dólar (UUP) se mueve estable ({uup_3m:+.1f}% en 3M)" if uup_3m is not None else "Dólar en rango estable"
        usd_text += ", sin generar distorsiones cambiarias relevantes sobre los activos de riesgo."

    # Señal Euro / Dólar (EUR/USD) — referencia secundaria en Sección 2
    eurusd_signal: dict[str, Any] | None = None
    eurusd_text = ""
    if eurusd is not None:
        usd_expensive = (eurusd_pct is not None and eurusd_pct <= 20.0) or eurusd <= 1.05 or (uup_pct is not None and uup_pct >= 85.0 and eurusd_dist is not None and eurusd_dist <= -1.0)
        usd_cheap = (eurusd_pct is not None and eurusd_pct >= 80.0) or eurusd >= 1.15
        if usd_expensive:
            eur_label = "USD caro · Valorar cobertura EUR"
            eur_tone = "amber"
            eur_stance = "cubrir_nuevos_tramos"
            eur_action = (
                "Referencia cambiaria: el USD está caro frente al euro; si añades nuevos ETFs USA, "
                "puedes valorar clase EUR-Hedged para no asumir riesgo divisa en máximos del dólar."
            )
            eurusd_text = (
                f"Referencia EUR/USD en {eurusd:.4f} ({eurusd_dist:+.1f}% vs SMA200; P{eurusd_pct:.0f} de 2A): dólar caro."
                if (eurusd_dist is not None and eurusd_pct is not None)
                else f"Referencia EUR/USD en {eurusd:.4f}: dólar caro."
            )
        elif usd_cheap:
            eur_label = "USD barato · Comprar sin cubrir"
            eur_tone = "green"
            eur_stance = "sin_cubrir"
            eur_action = (
                "Referencia cambiaria: el euro cotiza fuerte frente al dólar; entorno favorable para aportar "
                "sin pagar coste de cobertura EUR."
            )
            eurusd_text = (
                f"Referencia EUR/USD en {eurusd:.4f} ({eurusd_dist:+.1f}% vs SMA200; P{eurusd_pct:.0f} de 2A): dólar barato."
                if (eurusd_dist is not None and eurusd_pct is not None)
                else f"Referencia EUR/USD en {eurusd:.4f}: dólar barato."
            )
        else:
            eur_label = "EUR/USD equilibrado"
            eur_tone = "slate"
            eur_stance = "neutral"
            eur_action = (
                "Referencia cambiaria en rango intermedio: no compensa pagar coste de cobertura."
            )
            eurusd_text = (
                f"Referencia EUR/USD en {eurusd:.4f} ({eurusd_dist:+.1f}% vs SMA200; P{eurusd_pct:.0f} de 2A): rango equilibrado."
                if (eurusd_dist is not None and eurusd_pct is not None)
                else f"Referencia EUR/USD en {eurusd:.4f}: rango equilibrado."
            )
        eurusd_signal = {
            "label": eur_label,
            "tone": eur_tone,
            "hedging_stance": eur_stance,
            "action_note": eur_action,
            "summary": eurusd_text,
        }

    # Diagnóstico enriquecido Cobre/Oro (CPER/GLD) — termómetro diario adelantado de ciclo industrial y capex
    legs_detail = (
        f" (Cobre CPER {cper_3m:+.1f}% vs Oro GLD {gld_3m:+.1f}% en 3M)"
        if (cper_3m is not None and gld_3m is not None)
        else ""
    )
    dist_detail = f"; {cg_dist:+.1f}% vs SMA200" if cg_dist is not None else ""
    pct_detail = f"; P{cg_pct:.0f} de 2A" if cg_pct is not None else ""

    if (cg_3m is not None and cg_3m >= 4.0) or (cg_dist is not None and cg_dist >= 3.0 and (cg_3m is None or cg_3m >= 1.5)):
        if cper_3m is None or cper_3m >= 0.0:
            cg_label = "Cobre/Oro al alza · Tracción industrial"
            cg_tone = "green"
            cg_driver = "Cobre lidera al alza (expansión / capex)"
            cg_action = (
                "Demanda industrial real por delante de los datos mensuales (M3): confirma tracción de capex "
                "de electrificación, redes y centros de datos IA, apoyando a semiconductores y cíclicos."
            )
        else:
            cg_label = "Cobre/Oro al alza · Alivio de refugio"
            cg_tone = "slate"
            cg_driver = "Oro cede más que Cobre (descompresión defensiva)"
            cg_action = (
                "El ratio mejora porque se relaja la demanda de oro refugio más que por un boom del cobre: "
                "señal constructiva de menor miedo, pero vigilar que el cobre confirme en positivo."
            )
        cg_text = (
            f"El ratio Cobre/Oro avanza {cg_3m:+.1f}% en 3M{dist_detail}{pct_detail}{legs_detail}: {cg_action}"
            if cg_3m is not None
            else f"El ratio Cobre/Oro apunta al alza{dist_detail}{legs_detail}: {cg_action}"
        )
    elif (cg_3m is not None and cg_3m <= -4.0) or (cg_dist is not None and cg_dist <= -3.0 and (cg_3m is None or cg_3m <= -1.5)):
        if cper_3m is not None and gld_3m is not None and cper_3m < -1.0 and gld_3m >= 1.0:
            cg_label = "Cobre/Oro a la baja · Enfriamiento industrial"
            cg_tone = "red" if (cg_3m is not None and cg_3m <= -8.0) else "amber"
            cg_driver = "Cobre cae + Oro sube (enfriamiento y refugio)"
            cg_action = (
                "Doble aviso adelantado: cae la demanda industrial (cobre) mientras entra flujo a refugio (oro). "
                "Suele anticipar moderación en los datos de M3 (1–3 meses antes) y pide selectividad en cíclicos y semiconductores."
            )
        elif cper_3m is not None and gld_3m is not None and cper_3m >= 0.0 and gld_3m > cper_3m:
            cg_label = "Cobre/Oro a la baja · Demanda de oro refugio"
            cg_tone = "amber"
            cg_driver = "Ambos suben, pero Oro lidera (refugio / bancos centrales)"
            cg_action = (
                "El cobre sigue en positivo, pero el oro corre más por demanda de refugio/bancos centrales: "
                "no confirma contracción industrial todavía, aunque refleja prima defensiva frente a tipos altos."
            )
        elif cper_3m is not None and gld_3m is not None and cper_3m < 0.0 and gld_3m < 0.0:
            cg_label = "Cobre/Oro a la baja · Presión de liquidez"
            cg_tone = "amber"
            cg_driver = "Cobre cae más que Oro (liquidez exigente / USD fuerte)"
            cg_action = (
                "Retroceden tanto el cobre como el oro, con mayor castigo en el metal industrial: patrón típico "
                "de liquidez financiera apretada y dólar fuerte más que de recesión industrial pura."
            )
        else:
            cg_label = "Cobre/Oro a la baja · Cautela industrial"
            cg_tone = "amber"
            cg_driver = "Ratio cediendo en 3M (cautela cíclica)"
            cg_action = (
                "Refleja mayor demanda de refugio o enfriamiento industrial antes de que aparezca en los datos mensuales de M3."
            )
        cg_text = (
            f"El ratio Cobre/Oro cae {cg_3m:+.1f}% en 3M{dist_detail}{pct_detail}{legs_detail}: {cg_action}"
            if cg_3m is not None
            else f"El ratio Cobre/Oro cede terreno{dist_detail}{legs_detail}: {cg_action}"
        )
    else:
        cg_label = "Cobre/Oro equilibrado · Ciclo estable"
        cg_tone = "slate"
        cg_driver = "Cobre y Oro en equilibrio"
        cg_action = (
            "Sin señal extrema de enfriamiento ni de recalentamiento industrial: el pulso diario de actividad "
            "acompaña de forma estable a los datos de M3."
        )
        cg_text = (
            f"El ratio Cobre/Oro permanece equilibrado ({cg_3m:+.1f}% en 3M{dist_detail}{pct_detail}){legs_detail}: {cg_action}"
            if cg_3m is not None
            else f"Ratio Cobre/Oro en rango equilibrado{legs_detail}: {cg_action}"
        )

    copper_gold_signal = {
        "label": cg_label,
        "tone": cg_tone,
        "driver_label": cg_driver,
        "action_note": cg_action,
        "summary": cg_text,
    }

    # Serie 5 años normalizada a base 100 para visualizar Cobre/Oro, Dólar (UUP) y EUR/USD
    cutoff = scored.index[-1] - pd.DateOffset(years=5)
    sub = scored[scored.index >= cutoff].copy()
    uup_s = _col_or_nan(sub, "uup_price")
    cg_s = _col_or_nan(sub, "copper_gold_ratio")
    eur_s = _col_or_nan(sub, "eurusd_price")
    if not uup_s.dropna().empty:
        sub["uup_base100"] = (uup_s / uup_s.dropna().iloc[0]) * 100.0
    if not cg_s.dropna().empty:
        sub["cg_base100"] = (cg_s / cg_s.dropna().iloc[0]) * 100.0
    if not eur_s.dropna().empty:
        sub["eurusd_base100"] = (eur_s / eur_s.dropna().iloc[0]) * 100.0

    # Stride 3 para JSON ligero
    idx_pos = list(range(0, len(sub), 3))
    if idx_pos and idx_pos[-1] != len(sub) - 1:
        idx_pos.append(len(sub) - 1)
    sampled = sub.iloc[idx_pos] if idx_pos else sub

    series: list[dict[str, Any]] = []
    for dt, row in sampled.iterrows():
        u_v = _clean_float(row.get("uup_base100"), 1)
        c_v = _clean_float(row.get("cg_base100"), 1)
        e_v = _clean_float(row.get("eurusd_base100"), 1)
        e_spot = _clean_float(row.get("eurusd_price"), 4)
        if u_v is not None or c_v is not None or e_v is not None:
            series.append(
                {
                    "date": pd.Timestamp(dt).strftime("%Y-%m-%d"),
                    "uup_base100": u_v,
                    "copper_gold_base100": c_v,
                    "eurusd_base100": e_v,
                    "eurusd": e_spot,
                }
            )

    narrative_parts = [p for p in (cg_text, usd_text) if p]

    return {
        "kpis": {
            "uup_price": uup,
            "uup_roc_3m_pct": uup_3m,
            "uup_dist_sma200_pct": uup_dist,
            "uup_2y_pct": uup_pct,
            "eurusd_price": eurusd,
            "eurusd_sma200": eurusd_sma200,
            "eurusd_dist_sma200_pct": eurusd_dist,
            "eurusd_roc_3m_pct": eurusd_3m,
            "eurusd_2y_pct": eurusd_pct,
            "qqq_roc_3m_pct": qqq_3m_usd,
            "qqq_eur_roc_3m_pct": qqq_3m_eur,
            "smh_roc_3m_pct": smh_3m_usd,
            "smh_eur_roc_3m_pct": smh_3m_eur,
            "copper_gold_ratio": cg_ratio,
            "copper_gold_dist_sma200_pct": cg_dist,
            "copper_gold_roc_3m_pct": cg_3m,
            "copper_gold_2y_pct": cg_pct,
            "cper_roc_3m_pct": cper_3m,
            "gld_roc_3m_pct": gld_3m,
        },
        "dollar_signal": {"label": usd_label, "tone": usd_tone},
        "eurusd_signal": eurusd_signal,
        "copper_gold_signal": copper_gold_signal,
        "narrative": " ".join(narrative_parts).strip(),
        "series": series,
    }


# ======================================================================
# 5. Δ 1M, CONTRIBUCIÓN PONDERADA Y FRESCURA DE DATOS POR MÓDULO
# ======================================================================

_MODULE_SCORE_COL: dict[str, str] = {
    "liquidity": "score_liquidity",
    "real_rates": "score_real_rates",
    "economic_growth": "score_economic_growth",
    "inflation": "score_inflation",
    "price_of_risk": "score_price_of_risk",
    "tech_extension": "score_tech_extension",
    "market_breadth": "score_market_breadth",
    "volatility": "score_volatility",
    "cyclicals_defensives": "score_cyclicals_defensives",
}

_MODULE_FRESHNESS_SPEC: dict[str, tuple[str, str, str | None]] = {
    "liquidity": ("Semanal", "Balance Fed y NFCI con publicación semanal", "walcl_bn"),
    "real_rates": ("Diario", "Tipos reales TIPS y bonos actualizados a cierre diario", None),
    "economic_growth": (
        "Semanal + Mensual",
        "WEI e ICSA semanales · CFNAI, INDPRO, Permisos y Sahm mensuales",
        "cfnai",
    ),
    "inflation": (
        "Mensual + Diario",
        "Core PCE y Core CPI mensuales · breakevens T5YIE diarios",
        "core_pce_yoy_pct",
    ),
    "price_of_risk": (
        "Diario + Semanal",
        "OAS (3A), Moody's Baa−10Y (10A), ETFs crédito diarios · STLFSI4 semanal · SLOOS trimestral",
        None,
    ),
    "tech_extension": ("Diario", "Precios y medias móviles al último cierre de NY", None),
    "market_breadth": ("Diario", "Sectores US y 12 mercados globales al último cierre", None),
    "volatility": ("Diario", "Volatilidad implícita ^VXN y curva VIX al cierre diario", None),
    "cyclicals_defensives": ("Diario", "Flujos sectoriales y cross-asset al último cierre", None),
}

_MONTHS_ES_SHORT = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def _fmt_short_es(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    parts = str(iso_date)[:10].split("-")
    if len(parts) != 3:
        return iso_date
    return f"{parts[2]}/{parts[1]}"


def _fmt_mon_es(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    parts = str(iso_date)[:10].split("-")
    if len(parts) != 3:
        return None
    try:
        m_idx = int(parts[1]) - 1
    except ValueError:
        return None
    return _MONTHS_ES_SHORT[m_idx] if 0 <= m_idx < 12 else None


def _fmt_qtr_es(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    parts = str(iso_date)[:10].split("-")
    if len(parts) != 3:
        return None
    try:
        m_num = int(parts[1])
    except ValueError:
        return None
    return f"Q{(m_num - 1) // 3 + 1}"


def _lag_days_between(as_of_iso: str, other_iso: str | None) -> int | None:
    if not other_iso:
        return None
    try:
        return max(0, int((pd.Timestamp(as_of_iso[:10]) - pd.Timestamp(str(other_iso)[:10])).days))
    except Exception:
        return None


def enrich_modules_with_deltas_and_freshness(
    scored: pd.DataFrame,
    modules: list[dict[str, Any]],
    as_of_date: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Añade score_1m_delta, expz_contribution, weighted_contribution y freshness a cada módulo; devuelve top_movers_1m."""
    movers: list[dict[str, Any]] = []
    sf = (metadata or {}).get("series_freshness") if isinstance(metadata, dict) else None
    sf_map: dict[str, dict[str, Any]] = sf if isinstance(sf, dict) else {}

    def _s_max(sid: str) -> str | None:
        entry = sf_map.get(sid) or {}
        val = entry.get("max_date")
        return str(val)[:10] if val else None

    for mod in modules:
        mod_id = str(mod["id"])
        score_col = _MODULE_SCORE_COL.get(mod_id)
        contrib_col = f"contrib_{mod_id}"
        score_now = mod.get("score")
        weight = float(mod.get("weight", 0.0))

        delta_1m: float | None = None
        if score_col and score_col in scored.columns:
            s = pd.to_numeric(scored[score_col], errors="coerce").dropna()
            if len(s) >= 22:
                delta_1m = _clean_float(float(s.iloc[-1] - s.iloc[-22]), 1)
            elif len(s) >= 2:
                delta_1m = _clean_float(float(s.iloc[-1] - s.iloc[0]), 1)

        expz_c: float | None = None
        weighted_pts: float | None = _clean_float(float(score_now) * weight, 1) if score_now is not None else None
        weighted_delta_1m: float | None = _clean_float(float(delta_1m) * weight, 2) if delta_1m is not None else None

        if contrib_col in scored.columns:
            cs = pd.to_numeric(scored[contrib_col], errors="coerce").dropna()
            if not cs.empty:
                c_now = float(cs.iloc[-1])
                expz_c = _clean_float(c_now, 2)
                weighted_pts = _clean_float(50.0 * weight + c_now, 1)
                if len(cs) >= 22:
                    weighted_delta_1m = _clean_float(float(c_now - float(cs.iloc[-22])), 2)
                elif len(cs) >= 2:
                    weighted_delta_1m = _clean_float(float(c_now - float(cs.iloc[0])), 2)

        freq, lag_note, slow_col = _MODULE_FRESHNESS_SPEC.get(mod_id, ("Diario", "Actualizado al cierre", None))
        last_update = _last_change_date(_col_or_nan(scored, slow_col)) if slow_col else as_of_date
        obs_period: str | None = None
        lag_days: int | None = None
        stale_warning = False

        if sf_map:
            if mod_id == "liquidity":
                w_dt = _s_max("WALCL") or _s_max("NFCI")
                n_dt = _s_max("NFCI")
                if w_dt:
                    last_update = w_dt
                    obs_period = f"Fed {_fmt_short_es(w_dt)}" + (f" · NFCI {_fmt_short_es(n_dt)}" if n_dt and n_dt != w_dt else "")
                    lag_days = _lag_days_between(as_of_date, w_dt)
                    stale_warning = lag_days is not None and lag_days > 14
            elif mod_id == "real_rates":
                r_dt = _s_max("DFII10") or _s_max("DGS2")
                if r_dt:
                    last_update = r_dt
                    lag_days = _lag_days_between(as_of_date, r_dt)
                    obs_period = f"{_fmt_short_es(r_dt)} (T-1)" if (lag_days is not None and lag_days >= 1) else _fmt_short_es(r_dt)
                    stale_warning = lag_days is not None and lag_days > 5
            elif mod_id == "economic_growth":
                c_dt = _s_max("CFNAIMA3")
                i_dt = _s_max("INDPRO")
                w_dt = _s_max("WEI")
                cc_dt = _s_max("CCSA")
                if c_dt or i_dt or w_dt or cc_dt:
                    last_update = max(d for d in (c_dt, i_dt, w_dt, cc_dt) if d)
                    bits = []
                    if w_dt:
                        bits.append(f"WEI {_fmt_short_es(w_dt)}")
                    if cc_dt:
                        bits.append(f"CCSA {_fmt_short_es(cc_dt)}")
                    if i_dt:
                        bits.append(f"INDPRO {_fmt_mon_es(i_dt)}")
                    if c_dt:
                        bits.append(f"CFNAI {_fmt_mon_es(c_dt)}")
                    obs_period = " · ".join(bits)
                    ref_old = min(d for d in (c_dt, i_dt) if d) if (c_dt or i_dt) else (w_dt or cc_dt)
                    lag_days = _lag_days_between(as_of_date, ref_old)
                    stale_warning = lag_days is not None and lag_days > 65
            elif mod_id == "inflation":
                p_dt = _s_max("PCEPILFE")
                c_dt = _s_max("CPILFESL")
                t_dt = _s_max("T5YIE")
                if p_dt or c_dt or t_dt:
                    last_update = p_dt or c_dt or t_dt
                    bits = []
                    if p_dt:
                        bits.append(f"PCE {_fmt_mon_es(p_dt)}")
                    if c_dt:
                        bits.append(f"CPI {_fmt_mon_es(c_dt)}")
                    if t_dt:
                        bits.append(f"BE {_fmt_short_es(t_dt)}")
                    obs_period = " · ".join(bits)
                    ref_old = min(d for d in (p_dt, c_dt) if d) if (p_dt or c_dt) else t_dt
                    lag_days = _lag_days_between(as_of_date, ref_old)
                    stale_warning = lag_days is not None and lag_days > 70
            elif mod_id == "price_of_risk":
                o_dt = _s_max("BAMLH0A0HYM2") or _s_max("BAA10Y")
                f_dt = _s_max("STLFSI4")
                q_dt = _s_max("DRTSCILM")
                if o_dt or f_dt or q_dt:
                    last_update = o_dt or f_dt or q_dt
                    bits = []
                    if o_dt:
                        o_lag = _lag_days_between(as_of_date, o_dt)
                        bits.append(f"OAS {_fmt_short_es(o_dt)}" + (" (T-1)" if (o_lag is not None and o_lag >= 1) else ""))
                    if f_dt:
                        bits.append(f"FSI {_fmt_short_es(f_dt)}")
                    if q_dt:
                        bits.append(f"SLOOS {_fmt_qtr_es(q_dt)}")
                    obs_period = " · ".join(bits)
                    lag_days = _lag_days_between(as_of_date, o_dt or f_dt)
                    stale_warning = lag_days is not None and lag_days > 7
            else:
                _mkt_tickers = {
                    "tech_extension": ("QQQ", "SMH", "IWF", "IWD"),
                    "market_breadth": ("RSP", "QQQE", "SPY", "XLK", "EWU", "EWJ"),
                    "volatility": ("^VXN", "^VIX", "^VIX3M"),
                    "cyclicals_defensives": ("SPY", "IEF", "EEM", "IWM", "XLY", "XLP"),
                }.get(mod_id, ("QQQ", "SPY"))
                avail_dts = [d for d in (_s_max(t) for t in _mkt_tickers) if d]
                m_dt = min(avail_dts) if avail_dts else (_s_max("QQQ") or _s_max("SPY") or as_of_date)
                last_update = m_dt
                lag_days = _lag_days_between(as_of_date, m_dt)
                obs_period = _fmt_short_es(m_dt)
                stale_warning = lag_days is not None and lag_days > 4
        else:
            lag_days = _lag_days_between(as_of_date, last_update)
            obs_period = _fmt_short_es(last_update)

        mod["score_1m_delta"] = delta_1m
        mod["expz_contribution"] = expz_c
        mod["weighted_contribution"] = weighted_pts
        mod["freshness"] = {
            "frequency": freq,
            "lag_note": lag_note,
            "last_update_date": last_update or as_of_date,
            "observation_period": obs_period,
            "lag_days": lag_days,
            "stale_warning": stale_warning,
        }

        if delta_1m is not None and weighted_delta_1m is not None:
            movers.append(
                {
                    "id": mod_id,
                    "number": mod["number"],
                    "title": mod["title"],
                    "category": mod.get("category", "macro"),
                    "delta_1m": delta_1m,
                    "weighted_impact_1m": weighted_delta_1m,
                }
            )

    rising = sorted([m for m in movers if m["weighted_impact_1m"] > 0.15], key=lambda x: x["weighted_impact_1m"], reverse=True)[:3]
    falling = sorted([m for m in movers if m["weighted_impact_1m"] < -0.15], key=lambda x: x["weighted_impact_1m"])[:3]
    return {"rising": rising, "falling": falling}


# ======================================================================
# 6. MÉTRICAS DE RIESGO REAL Y EPISODIOS HISTÓRICOS EN BACKTEST
# ======================================================================

def compute_forward_max_drawdown(prices: pd.Series, horizon: int = 63) -> pd.Series:
    """Calcula ex-post la caída máxima (%) desde el precio en t dentro de las siguientes `horizon` sesiones."""
    arr = pd.to_numeric(prices, errors="coerce").to_numpy(dtype=float)
    n = len(arr)
    out = np.full(n, np.nan, dtype=float)
    for i in range(n - 5):
        p0 = arr[i]
        if np.isnan(p0) or p0 <= 0.0:
            continue
        future = arr[i + 1 : min(n, i + 1 + horizon)]
        valid = future[~np.isnan(future)]
        if valid.size < 5:
            continue
        min_p = float(np.min(valid))
        out[i] = min(0.0, (min_p / p0 - 1.0) * 100.0)
    return pd.Series(out, index=prices.index, dtype=float)


def extract_backtest_episodes(
    window: pd.DataFrame,
    price_col: str,
    is_red: pd.Series,
    is_amber: pd.Series,
    is_green: pd.Series,
    gap_sessions: int = 15,
    is_cap: pd.Series | None = None,
    is_tac: pd.Series | None = None,
    window_start_dt: pd.Timestamp | None = None,
    cap_max: float = 25.0,
    euph_min: float = 76.0,
) -> list[dict[str, Any]]:
    """Agrupa sesiones extremas contiguas en episodios discretos para tabla histórica del backtest."""
    episodes: list[dict[str, Any]] = []
    specs = (
        ("green", "capitulation", "Capitulación Confirmada", is_green),
        ("red", "euphoria_confirmed", "Euforia Confirmada", is_red),
        ("amber", "tech_early_warning", "Alerta Temprana Tech", is_amber),
    )

    for ep_type, default_subtype, default_label, mask in specs:
        positions = np.flatnonzero(mask.fillna(False).to_numpy(dtype=bool))
        if positions.size == 0:
            continue

        groups: list[list[int]] = [[int(positions[0])]]
        for pos in positions[1:]:
            p = int(pos)
            if p - groups[-1][-1] >= gap_sessions:
                groups.append([p])
            else:
                groups[-1].append(p)

        for grp in groups:
            start_i = grp[0]
            end_i = grp[-1]
            start_dt = window.index[start_i]
            if window_start_dt is not None and pd.Timestamp(start_dt) < pd.Timestamp(window_start_dt):
                continue
            end_dt = window.index[end_i]
            start_row = window.iloc[start_i]

            ep_subtype = default_subtype
            ep_label = default_label
            if ep_type == "green":
                if is_cap is not None and is_tac is not None:
                    if bool(is_cap.iloc[start_i]):
                        ep_subtype = "capitulation_confirmed"
                        ep_label = "Capitulación Confirmada"
                    elif bool(is_tac.iloc[start_i]):
                        ep_subtype = "tactical_washout_buy"
                        ep_label = "Lavado Táctico en V"
                    else:
                        ep_subtype = "capitulation_confirmed"
                        ep_label = "Capitulación Confirmada"
                else:
                    ep_subtype = "capitulation"
                    ep_label = "Capitulación"

            entry_sc = _clean_float(start_row.get("growth_macro_score"), 1)
            entry_mac = _clean_float(start_row.get("macro_subscore"), 1)
            disc = build_signal_score_disclaimer(
                ep_type,
                ep_subtype,
                entry_sc,
                macro_score=entry_mac,
                cap_max=cap_max,
                euph_min=euph_min,
            )

            episodes.append(
                {
                    "id": f"{ep_type}-{pd.Timestamp(start_dt).strftime('%Y-%m-%d')}",
                    "type": ep_type,
                    "subtype": ep_subtype,
                    "type_label": ep_label,
                    "start_date": pd.Timestamp(start_dt).strftime("%Y-%m-%d"),
                    "end_date": pd.Timestamp(end_dt).strftime("%Y-%m-%d"),
                    "sessions": len(grp),
                    "entry_score": entry_sc,
                    "entry_price": _clean_float(start_row.get(price_col), 2),
                    "max_dd_3m_pct": _clean_float(start_row.get("fwd_max_dd_3m_pct"), 1),
                    "fwd_3m_pct": _clean_float(start_row.get("fwd_3m_pct"), 1),
                    "fwd_6m_pct": _clean_float(start_row.get("fwd_6m_pct"), 1),
                    "fwd_1y_pct": _clean_float(start_row.get("fwd_1y_pct"), 1),
                    "off_extreme_zone": disc["off_extreme_zone"],
                    "score_disclaimer_short": disc["score_disclaimer_short"],
                    "score_disclaimer": disc["score_disclaimer"],
                }
            )

    episodes.sort(key=lambda e: e["start_date"], reverse=True)
    return episodes


# ======================================================================
# 7. ANÁLOGO HISTÓRICO (10A) Y CAMBIOS RECIENTES (1D / 5D) — 100% CAUSAL
# ======================================================================

_ANALOG_MODULE_DEFAULT_WEIGHTS: tuple[tuple[str, str, float], ...] = (
    ("liquidity", "score_liquidity", 0.16),
    ("real_rates", "score_real_rates", 0.14),
    ("economic_growth", "score_economic_growth", 0.13),
    ("inflation", "score_inflation", 0.10),
    ("price_of_risk", "score_price_of_risk", 0.12),
    ("tech_extension", "score_tech_extension", 0.09),
    ("market_breadth", "score_market_breadth", 0.08),
    ("volatility", "score_volatility", 0.09),
    ("cyclicals_defensives", "score_cyclicals_defensives", 0.09),
)


def compute_historical_analog(
    scored: pd.DataFrame,
    years: int = 10,
    exclude_recent_sessions: int = 63,
    cap_max: float = 25.0,
    euph_min: float = 76.0,
) -> dict[str, Any] | None:
    """Encuentra el episodio pasado más parecido al perfil M1–M9 actual (100% causal).

    Solo evalúa fechas <= t - exclude_recent_sessions dentro de los últimos `years` años
    y solo informa retornos forward (3M/6M/1A) estrictamente ya observados en <= t.
    """
    if scored is None or len(scored) < exclude_recent_sessions + 126:
        return None

    last_i = len(scored) - 1
    latest = scored.iloc[last_i]
    cur_score = _clean_float(latest.get("growth_macro_score"), 1)
    if cur_score is None:
        return None

    from app.config import load_weights_config

    cfg_weights = (load_weights_config() or {}).get("weights", {})
    analog_cols = [
        (col, float(cfg_weights.get(mod_id, default_w)))
        for mod_id, col, default_w in _ANALOG_MODULE_DEFAULT_WEIGHTS
    ]
    available_cols = [(c, w) for c, w in analog_cols if c in scored.columns and w > 0.0]
    if len(available_cols) < 5:
        return None

    start_i = max(0, last_i - 252 * years)
    end_i = last_i - exclude_recent_sessions
    if end_i <= start_i + 20:
        return None

    cand = scored.iloc[start_i:end_i]
    cur_vec = np.array([pd.to_numeric(latest.get(c), errors="coerce") for c, _ in available_cols], dtype=float)
    weights = np.array([w for _, w in available_cols], dtype=float)
    valid_cur = ~np.isnan(cur_vec)
    if valid_cur.sum() < 5:
        return None

    mat = cand[[c for c, _ in available_cols]].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    # Diferencia ponderada sobre los módulos válidos en cada fila + consistencia de Score compuesto y brecha Macro-Mercado
    diff_sq = (mat - cur_vec[None, :]) ** 2
    valid_mask = (~np.isnan(diff_sq)) & valid_cur[None, :]
    w_mat = np.where(valid_mask, weights[None, :], 0.0)
    w_sum = w_mat.sum(axis=1)
    safe_diff = np.where(valid_mask, diff_sq, 0.0)
    mod_mse = np.where(w_sum > 0.5, (safe_diff * w_mat).sum(axis=1) / np.where(w_sum > 0, w_sum, 1.0), np.nan)

    cand_scores = pd.to_numeric(cand["growth_macro_score"], errors="coerce").to_numpy(dtype=float)
    score_mse = (cand_scores - cur_score) ** 2

    cur_mac = _clean_float(latest.get("macro_subscore"), 1)
    cur_mkt = _clean_float(latest.get("market_subscore"), 1)
    if cur_mac is not None and cur_mkt is not None and "macro_subscore" in cand.columns and "market_subscore" in cand.columns:
        cur_gap = cur_mac - cur_mkt
        cand_gap = (
            pd.to_numeric(cand["macro_subscore"], errors="coerce").to_numpy(dtype=float)
            - pd.to_numeric(cand["market_subscore"], errors="coerce").to_numpy(dtype=float)
        )
        gap_mse = (cand_gap - cur_gap) ** 2
        total_rmse = np.sqrt(0.65 * mod_mse + 0.25 * score_mse + 0.10 * np.where(np.isnan(gap_mse), score_mse, gap_mse))
    else:
        total_rmse = np.sqrt(0.72 * mod_mse + 0.28 * score_mse)

    if np.all(np.isnan(total_rmse)):
        return None

    best_rel = int(np.nanargmin(total_rmse))
    best_rmse = float(total_rmse[best_rel])
    best_i = start_i + best_rel
    best_row = scored.iloc[best_i]
    best_dt = pd.Timestamp(scored.index[best_i])

    similarity_pct = int(round(max(10.0, min(99.0, 100.0 - 1.65 * best_rmse))))
    analog_score = _clean_float(best_row.get("growth_macro_score"), 1)
    analog_mac = _clean_float(best_row.get("macro_subscore"), 1)
    analog_mkt = _clean_float(best_row.get("market_subscore"), 1)

    if analog_score is None:
        analog_regime = "Neutral"
    elif analog_score < cap_max:
        analog_regime = "Capitulación"
    elif analog_score < 40.0:
        analog_regime = "Miedo / Estrés"
    elif analog_score >= euph_min:
        analog_regime = "Euforia extrema"
    elif analog_score >= 65.0:
        analog_regime = "Calentamiento"
    else:
        analog_regime = "Neutral"

    def _causal_fwd(col: str, horizon: int) -> float | None:
        if col not in scored.columns or best_i + horizon > last_i:
            return None
        p0 = _clean_float(scored[col].iloc[best_i], 4)
        p1 = _clean_float(scored[col].iloc[best_i + horizon], 4)
        if p0 is None or p1 is None or p0 <= 0.0:
            return None
        return round((p1 / p0 - 1.0) * 100.0, 1)

    qqq_3m = _causal_fwd("price_qqq", 63)
    qqq_6m = _causal_fwd("price_qqq", 126)
    qqq_1y = _causal_fwd("price_qqq", 252)
    smh_3m = _causal_fwd("price_smh", 63)
    smh_6m = _causal_fwd("price_smh", 126)
    smh_1y = _causal_fwd("price_smh", 252)

    dt_es = best_dt.strftime("%d/%m/%Y")
    qqq_parts = [f"{lbl} {v:+.1f}%" for lbl, v in (("+3M", qqq_3m), ("+6M", qqq_6m), ("+1A", qqq_1y)) if v is not None]
    smh_parts = [f"{lbl} {v:+.1f}%" for lbl, v in (("+3M", smh_3m), ("+6M", smh_6m), ("+1A", smh_1y)) if v is not None]
    perf_bits = []
    if qqq_parts:
        perf_bits.append(f"QQQ {' · '.join(qqq_parts)}")
    if smh_parts:
        perf_bits.append(f"SMH {' · '.join(smh_parts)}")
    perf_txt = f" Desde esa fecha: {'; '.join(perf_bits)}." if perf_bits else ""

    summary = (
        f"Perfil M1–M9 más parecido al {dt_es} (similitud {similarity_pct}% · Score {analog_score:.1f}, {analog_regime})."
        f"{perf_txt}"
    )

    return {
        "date": best_dt.strftime("%Y-%m-%d"),
        "date_es": dt_es,
        "similarity_pct": similarity_pct,
        "analog_score": analog_score,
        "analog_macro_subscore": analog_mac,
        "analog_market_subscore": analog_mkt,
        "analog_regime": analog_regime,
        "qqq_fwd_3m_pct": qqq_3m,
        "qqq_fwd_6m_pct": qqq_6m,
        "qqq_fwd_1y_pct": qqq_1y,
        "smh_fwd_3m_pct": smh_3m,
        "smh_fwd_6m_pct": smh_6m,
        "smh_fwd_1y_pct": smh_1y,
        "summary": summary,
    }


def compute_recent_shifts(scored: pd.DataFrame) -> dict[str, Any]:
    """Calcula variaciones recientes en 5 y 20 sesiones (Score, S&P 500, QQQ, SMH, STOXX 600, ^VXN, tipos y crédito)."""
    if scored is None or len(scored) < 6:
        return {
            "highlights": [],
            "highlights_5d": [],
            "highlights_20d": [],
            "tone_5d": "slate",
            "tone_20d": "slate",
        }

    def _diff(col: str, lag: int, decimals: int = 1) -> float | None:
        if col not in scored.columns or len(scored) <= lag:
            return None
        s = pd.to_numeric(scored[col], errors="coerce").dropna()
        if len(s) <= lag:
            return None
        return _clean_float(float(s.iloc[-1] - s.iloc[-1 - lag]), decimals)

    def _pct(col: str, lag: int, decimals: int = 1) -> float | None:
        if col not in scored.columns or len(scored) <= lag:
            return None
        s = pd.to_numeric(scored[col], errors="coerce").dropna()
        if len(s) <= lag:
            return None
        p0 = float(s.iloc[-1 - lag])
        p1 = float(s.iloc[-1])
        if p0 <= 0.0:
            return None
        return _clean_float((p1 / p0 - 1.0) * 100.0, decimals)

    score_1d = _diff("growth_macro_score", 1, 1)
    score_5d = _diff("growth_macro_score", 5, 1)
    score_20d = _diff("growth_macro_score", 20, 1)

    spy_1d = _pct("price_spy", 1, 1)
    spy_5d = _pct("price_spy", 5, 1)
    spy_20d = _pct("price_spy", 20, 1)

    qqq_1d = _pct("price_qqq", 1, 1)
    qqq_5d = _pct("price_qqq", 5, 1)
    qqq_20d = _pct("price_qqq", 20, 1)

    smh_1d = _pct("price_smh", 1, 1)
    smh_5d = _pct("price_smh", 5, 1)
    smh_20d = _pct("price_smh", 20, 1)

    stoxx_1d = _pct("price_stoxx600", 1, 1)
    stoxx_5d = _pct("price_stoxx600", 5, 1)
    stoxx_20d = _pct("price_stoxx600", 20, 1)

    vxn_5d = _diff("vxn", 5, 1)
    vxn_20d = _diff("vxn", 20, 1)

    dfii10_5d_raw = _diff("dfii10", 5, 3)
    dfii10_5d_bp = round(dfii10_5d_raw * 100.0, 0) if dfii10_5d_raw is not None else None
    dfii10_20d_raw = _diff("dfii10", 20, 3)
    dfii10_20d_bp = round(dfii10_20d_raw * 100.0, 0) if dfii10_20d_raw is not None else None

    hy_5d_bp = _diff("hy_oas_bp", 5, 0)
    hy_20d_bp = _diff("hy_oas_bp", 20, 0)
    ccc_5d_bp = _diff("ccc_oas_bp", 5, 0)
    cg_5d = _pct("copper_gold_ratio", 5, 1)
    cg_20d = _pct("copper_gold_ratio", 20, 1)

    def _eq_tone(val: float | None, pos_th: float, neg_th: float) -> str:
        if val is None:
            return "slate"
        if val >= pos_th:
            return "green"
        if val <= neg_th:
            return "red"
        return "slate"

    def _build_window_pills(
        *,
        is_20d: bool,
        sc_delta: float | None,
        spy_pct: float | None,
        qqq_pct: float | None,
        smh_pct: float | None,
        stoxx_pct: float | None,
        vxn_delta: float | None,
        dfii_bp: float | None,
        hy_bp: float | None,
    ) -> list[dict[str, str]]:
        sc_th = 4.5 if is_20d else 3.0
        eq_th = 2.5 if is_20d else 1.5
        semi_th = 4.5 if is_20d else 2.5
        vxn_min = 2.0 if is_20d else 1.2
        vxn_hi = 3.8 if is_20d else 2.5
        rate_min = 10.0 if is_20d else 6.0
        rate_hi = 20.0 if is_20d else 12.0
        hy_min = 18.0 if is_20d else 12.0
        hy_hi = 35.0 if is_20d else 20.0

        pills: list[dict[str, str]] = []
        if sc_delta is not None:
            tone = "amber" if sc_delta >= sc_th else ("teal" if sc_delta <= -sc_th else "slate")
            pills.append({"label": "Score", "value": f"{sc_delta:+.1f} pts", "tone": tone})
        if spy_pct is not None:
            pills.append({"label": "S&P 500", "value": f"{spy_pct:+.1f}%", "tone": _eq_tone(spy_pct, eq_th, -eq_th)})
        if qqq_pct is not None:
            pills.append({"label": "Nasdaq", "value": f"{qqq_pct:+.1f}%", "tone": _eq_tone(qqq_pct, eq_th + 0.5, -(eq_th + 0.5))})
        if smh_pct is not None:
            pills.append({"label": "Semis", "value": f"{smh_pct:+.1f}%", "tone": _eq_tone(smh_pct, semi_th, -semi_th)})
        if stoxx_pct is not None:
            pills.append({"label": "STOXX 600", "value": f"{stoxx_pct:+.1f}%", "tone": _eq_tone(stoxx_pct, eq_th, -eq_th)})
        if vxn_delta is not None and abs(vxn_delta) >= vxn_min:
            tone = "red" if vxn_delta >= vxn_hi else ("green" if vxn_delta <= -vxn_hi else "slate")
            pills.append({"label": "^VXN", "value": f"{vxn_delta:+.1f} pts", "tone": tone})
        if dfii_bp is not None and abs(dfii_bp) >= rate_min:
            tone = "red" if dfii_bp >= rate_hi else ("green" if dfii_bp <= -rate_hi else "slate")
            pills.append({"label": "Tipos reales", "value": f"{dfii_bp:+.0f} pb", "tone": tone})
        if hy_bp is not None and abs(hy_bp) >= hy_min:
            tone = "red" if hy_bp >= hy_hi else ("green" if hy_bp <= -hy_hi else "slate")
            pills.append({"label": "Crédito HY", "value": f"{hy_bp:+.0f} pb", "tone": tone})
        return pills[:7]

    highlights_5d = _build_window_pills(
        is_20d=False,
        sc_delta=score_5d,
        spy_pct=spy_5d,
        qqq_pct=qqq_5d,
        smh_pct=smh_5d,
        stoxx_pct=stoxx_5d,
        vxn_delta=vxn_5d,
        dfii_bp=dfii10_5d_bp,
        hy_bp=hy_5d_bp,
    )
    highlights_20d = _build_window_pills(
        is_20d=True,
        sc_delta=score_20d,
        spy_pct=spy_20d,
        qqq_pct=qqq_20d,
        smh_pct=smh_20d,
        stoxx_pct=stoxx_20d,
        vxn_delta=vxn_20d,
        dfii_bp=dfii10_20d_bp,
        hy_bp=hy_20d_bp,
    )

    def _window_tone(vals: list[float | None], th: float) -> str:
        valid = [v for v in vals if v is not None]
        if not valid:
            return "slate"
        avg = sum(valid) / len(valid)
        if avg >= th:
            return "green"
        if avg <= -th:
            return "red"
        return "slate"

    tone_5d = _window_tone([spy_5d, qqq_5d, stoxx_5d], 1.2)
    tone_20d = _window_tone([spy_20d, qqq_20d, stoxx_20d], 2.2)

    return {
        "score_1d_delta": score_1d,
        "score_5d_delta": score_5d,
        "score_20d_delta": score_20d,
        "spy_1d_pct": spy_1d,
        "spy_5d_pct": spy_5d,
        "spy_20d_pct": spy_20d,
        "qqq_1d_pct": qqq_1d,
        "qqq_5d_pct": qqq_5d,
        "qqq_20d_pct": qqq_20d,
        "smh_1d_pct": smh_1d,
        "smh_5d_pct": smh_5d,
        "smh_20d_pct": smh_20d,
        "stoxx_1d_pct": stoxx_1d,
        "stoxx_5d_pct": stoxx_5d,
        "stoxx_20d_pct": stoxx_20d,
        "vxn_5d_delta": vxn_5d,
        "vxn_20d_delta": vxn_20d,
        "dfii10_5d_bp": dfii10_5d_bp,
        "dfii10_20d_bp": dfii10_20d_bp,
        "hy_oas_5d_bp": hy_5d_bp,
        "hy_oas_20d_bp": hy_20d_bp,
        "ccc_oas_5d_bp": ccc_5d_bp,
        "copper_gold_5d_pct": cg_5d,
        "copper_gold_20d_pct": cg_20d,
        "tone_5d": tone_5d,
        "tone_20d": tone_20d,
        "highlights_5d": highlights_5d,
        "highlights_20d": highlights_20d,
        "highlights": highlights_5d,
    }


