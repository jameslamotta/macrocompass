"""Módulo «Venta en Euforia y Recompra» · Mag7 y Semiconductores.

Calcula un Euphoria Score 0–100 por activo, estrictamente causal (solo usa datos <= t),
combinando cinco componentes calibrados sobre 10 años de historia propia:

  * Extensión (34%)        → 75% percentil 10A de distancia a SMA200 + 25% distancia a SMA50.
  * Momento maduro (22%)   → 55% RSI semanal causal (14 semanas) + 45% percentil ROC 126.
  * Parabolicidad (15%)    → aceleración 3M vs ritmo anual positivo, condicionada a tendencia alcista madura.
  * Fuerza relativa (14%)  → ratio frente a su referencia (QQQ o SMH) sobre su SMA200.
  * Contexto (15%)         → Score MacroCompass, complacencia (^VXN), concentración (QQQE/QQQ) y ciclo semis (IPG3344S).

Traduce el score en una escalera conservadora de venta parcial (10% / 15% / 20% de la posición inicial
y núcleo ≥ 55%) con confirmación de giro en el tercer tramo, e identifica además la «Zona de Recompra»
cuando un líder cotiza muy lavado bajo su SMA200. Las métricas forward solo se usan en backtest.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.config import EUPHORIA_TICKERS, MAG7_TICKERS, SEMIS_TICKERS

PERCENTILE_WINDOW = 2520  # ~10 años de sesiones
PERCENTILE_MIN_PERIODS = 252

COMPONENT_WEIGHTS: dict[str, float] = {
    "extension": 0.34,
    "momentum": 0.22,
    "parabolic": 0.15,
    "relative": 0.14,
    "context": 0.15,
}

COMPONENT_LABELS: dict[str, str] = {
    "extension": "Extensión",
    "momentum": "Momento",
    "parabolic": "Parabolicidad",
    "relative": "Fuerza relativa",
    "context": "Contexto",
}

ASSET_NAMES: dict[str, str] = {
    "MAG7": "Cesta Big Tech (equiponderada)",
    "NVDA": "NVIDIA",
    "GOOGL": "Alphabet (Google)",
    "AMZN": "Amazon",
    "META": "Meta Platforms",
    "TSLA": "Tesla",
    "NBIS": "Nebius Group",
    "BN": "Brookfield Corporation",
    "TEM": "Tempus AI",
    "LMND": "Lemonade",
    "COIN": "Coinbase Global",
    "SMH": "VanEck Semiconductor ETF",
    "SOXX": "iShares Semiconductor ETF",
    "TSM": "TSMC (ADR)",
    "AMD": "AMD",
    "ASML": "ASML (ADR)",
    "MU": "Micron Technology",
    "MRVL": "Marvell Technology",
}

CORE_PCT = 55

# Checklist de Confirmación de Techo (por activo): se necesitan ≥ CONFIRM_MIN de 6 señales
CONFIRM_MIN = 3
TOP_SIGNALS: list[tuple[str, str]] = [
    ("sma20", "Pérdida sostenida de SMA20"),
    ("sma50", "Cierre bajo SMA50"),
    ("stop", "Ruptura del stop chandelier"),
    ("rsi_div", "Divergencia bajista RSI (semanal o agotamiento diario)"),
    ("peak_rev", "Reversión desde máximo extendido (8,5–12% según perfil)"),
    ("rel", "Ruptura de fuerza relativa vs referencia"),
]

# Top Risk Score (mercado): niveles y umbral de puerta macro adicional
TOP_RISK_LEVELS: list[dict[str, Any]] = [
    {"key": "low", "label": "Bajo", "min": 0.0, "tone": "slate"},
    {"key": "moderate", "label": "Moderado", "min": 35.0, "tone": "teal"},
    {"key": "high", "label": "Elevado", "min": 50.0, "tone": "amber"},
    {"key": "critical", "label": "Crítico", "min": 65.0, "tone": "red"},
]
TOP_RISK_GATE = 54.0

# Fase B · Perfiles de volatilidad y ventana causal de armado tras pico de euforia
HIGH_BETA_TICKERS: frozenset[str] = frozenset({"NVDA", "TSLA", "AMD", "MU", "MRVL", "NBIS", "TEM", "LMND", "COIN"})
BASKET_ETF_TICKERS: frozenset[str] = frozenset({"MAG7", "SMH", "SOXX"})
ARMED_SELL_WINDOW = 30   # ~6 semanas bursátiles de memoria causal tras alcanzar el umbral de venta táctica
TRIM_HOOK_WINDOW = 20    # ~4 semanas para detectar primera pérdida de inercia antes de recortar cohetes verticales
TRIM_HOOK_PTS = 2.5      # caída mínima desde pico reciente de Euphoria si hay 0/6 señales y puerta macro inactiva

ASSET_PROFILES: dict[str, dict[str, Any]] = {
    "basket_etf": {
        "key": "basket_etf",
        "label": "Cesta / ETF",
        "watch": 65.0,
        "trim1_bounds": (76.0, 84.0),
        "trim2_bounds": (85.0, 91.0),
        "sell_bounds": (90.0, 96.0),
        "ext_min": 82.0,
    },
    "high_beta": {
        "key": "high_beta",
        "label": "Alto beta",
        "watch": 66.0,
        "trim1_bounds": (74.0, 83.0),
        "trim2_bounds": (82.0, 90.0),
        "sell_bounds": (87.0, 95.0),
        "ext_min": 84.0,
    },
    "large_cap": {
        "key": "large_cap",
        "label": "Megacap",
        "watch": 65.0,
        "trim1_bounds": (74.0, 81.0),
        "trim2_bounds": (83.0, 89.0),
        "sell_bounds": (88.0, 94.0),
        "ext_min": 82.0,
    },
}


def asset_profile_meta(ticker: str | None) -> dict[str, Any]:
    """Devuelve la especificación de perfil para un ticker (basket_etf / high_beta / large_cap)."""
    if ticker in BASKET_ETF_TICKERS:
        return ASSET_PROFILES["basket_etf"]
    if ticker in HIGH_BETA_TICKERS:
        return ASSET_PROFILES["high_beta"]
    return ASSET_PROFILES["large_cap"]

# Escalera conservadora de venta (5 niveles de menor a mayor euforia)
LADDER: list[dict[str, Any]] = [
    {
        "key": "hold",
        "label": "Mantener",
        "range": "< 65",
        "min": 0,
        "sell_pct": 0,
        "cum_pct": 0,
        "tone": "slate",
        "action": "Mantener la posición completa: sin señales de exceso alcista.",
    },
    {
        "key": "watch",
        "label": "Vigilar",
        "range": "65–75",
        "min": 65,
        "sell_pct": 0,
        "cum_pct": 0,
        "tone": "teal",
        "action": "Congelar nuevas compras en fuerza, subir el stop chandelier y preparar órdenes de recorte.",
    },
    {
        "key": "trim1",
        "label": "Recorte 1",
        "range": "≥ 75 + Ext. P82",
        "min": 75,
        "sell_pct": 10,
        "cum_pct": 10,
        "tone": "amber",
        "action": "Vender el 10% de la posición inicial para asegurar plusvalías en fuerza.",
    },
    {
        "key": "trim2",
        "label": "Recorte 2",
        "range": "≥ 85 (o ≥ 75 + puerta macro)",
        "min": 85,
        "sell_pct": 15,
        "cum_pct": 25,
        "tone": "orange",
        "action": "Vender un 15% adicional (acumulado 25%) y ajustar el stop al nivel chandelier.",
    },
    {
        "key": "sell",
        "label": "Venta táctica",
        "range": "≥ 90 + confirmación",
        "min": 90,
        "sell_pct": 20,
        "cum_pct": 45,
        "tone": "red",
        "action": "Vender un 20% adicional (acumulado 45%) tras confirmación de giro y conservar el núcleo del 55%.",
    },
]
_LADDER_BY_KEY = {lv["key"]: lv for lv in LADDER}
_REBUY_META: dict[str, Any] = {
    "key": "rebuy",
    "label": "Zona recompra",
    "tone": "green",
    "sell_pct": 0,
    "cum_pct": 0,
    "action": (
        "Sin euforia: activo muy castigado bajo su SMA200. Zona de recompra escalonada de tramos previos "
        "(confirmar estabilización de suelo en Sección 1 antes de cargar)."
    ),
}


# ======================================================================
# Utilidades causales
# ======================================================================

def _f(val: Any, digits: int = 2) -> float | None:
    try:
        v = float(val)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(v):
        return None
    return round(v, digits)


def _col(df: pd.DataFrame, col: str) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").astype(float)
    return pd.Series(np.nan, index=df.index, dtype=float)


def _pct_rank(s: pd.Series, window: int = PERCENTILE_WINDOW, min_periods: int = PERCENTILE_MIN_PERIODS) -> pd.Series:
    """Percentil causal (0–100) de la observación actual dentro de su ventana histórica."""
    return s.rolling(window=window, min_periods=min_periods).rank(method="max", pct=True) * 100.0


def _interp(x: pd.Series, xp: list[float], fp: list[float]) -> pd.Series:
    arr = x.to_numpy(dtype=float)
    out = np.interp(arr, xp, fp)
    out[np.isnan(arr)] = np.nan
    return pd.Series(out, index=x.index, dtype=float)


def _rsi_wilder(price: pd.Series, n: int = 14) -> pd.Series:
    delta = price.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = rsi.where(~((avg_loss == 0.0) & (avg_gain > 0.0)), 100.0)
    return rsi.where(price.notna())


def _rsi_weekly_causal(price: pd.Series, weeks: int = 14) -> pd.Series:
    """RSI semanal estrictamente causal (variación de 5 sesiones suavizada 14 semanas).

    Evita falsos positivos de sobrecompra en las primeras semanas de un rebote alcista.
    """
    d5 = price - price.shift(5)
    gain = d5.clip(lower=0.0)
    loss = (-d5).clip(lower=0.0)
    span = weeks * 5
    avg_gain = gain.ewm(alpha=1.0 / span, adjust=False, min_periods=span).mean()
    avg_loss = loss.ewm(alpha=1.0 / span, adjust=False, min_periods=span).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = rsi.where(~((avg_loss == 0.0) & (avg_gain > 0.0)), 100.0)
    return rsi.where(price.notna())


def _weighted(parts: list[tuple[pd.Series, float]], index: pd.Index) -> pd.Series:
    num = pd.Series(0.0, index=index, dtype=float)
    den = pd.Series(0.0, index=index, dtype=float)
    for s, w in parts:
        num = num + s.fillna(0.0) * w
        den = den + s.notna().astype(float) * w
    return (num / den.replace(0.0, np.nan)).astype(float)


# ======================================================================
# Contexto macro común
# ======================================================================

def compute_euphoria_context(scored: pd.DataFrame) -> pd.DataFrame:
    """Componente de contexto (0–100) común a todos los activos y puerta macro."""
    idx = scored.index
    score = _col(scored, "growth_macro_score")
    vxn = _col(scored, "vxn")
    conc = _col(scored, "qqqe_qqq_roc_3m_pct")
    ew = (
        scored["tech_early_warning"].fillna(False).astype(bool)
        if "tech_early_warning" in scored.columns
        else pd.Series(False, index=idx)
    )

    ctx = _weighted(
        [
            (_interp(score, [45.0, 62.0, 76.0, 90.0], [0.0, 45.0, 78.0, 100.0]), 0.55),
            (_interp(vxn, [14.0, 17.0, 22.0, 30.0], [100.0, 80.0, 30.0, 0.0]), 0.25),
            (_interp(conc, [-6.0, -3.0, 0.0, 3.0], [100.0, 70.0, 30.0, 0.0]), 0.20),
        ],
        idx,
    )
    ctx = ctx.where(~ew, np.maximum(ctx.fillna(80.0), 80.0)).clip(0.0, 100.0)

    semis_cycle = _pct_rank(_col(scored, "semis_ip_yoy_pct"))
    ctx_semis = (0.8 * ctx + 0.2 * semis_cycle).where(semis_cycle.notna(), ctx)

    cycle_mature = (
        scored["cycle_mature_post_cap"].fillna(True).astype(bool)
        if "cycle_mature_post_cap" in scored.columns
        else ~(score.rolling(185, min_periods=1).min() < 25.0).fillna(False)
    )
    macro_sub = _col(scored, "macro_subscore")
    macro_ok = macro_sub.isna() | (macro_sub >= 74.5)
    # Desacoplamos `ew` de `gate` para que la Alerta Tech informe el contexto sin forzar Recorte 2 (-25%) prematuro
    gate = (score >= 76.0) & macro_ok & cycle_mature
    return pd.DataFrame(
        {
            "ctx": ctx,
            "ctx_semis": ctx_semis,
            "gate": gate.astype(bool),
            "ew": ew,
            "score": score,
            "vxn": vxn,
            "conc": conc,
            "cycle_mature": cycle_mature,
        },
        index=idx,
    )


# ======================================================================
# Euphoria Score por activo (estrictamente causal)
# ======================================================================

def compute_profile_thresholds(
    euph: pd.Series,
    ticker: str | None = None,
) -> pd.DataFrame:
    """Calibra umbrales causales por activo combinando su perfil de volatilidad y sus percentiles 10A propios.

    Evita vender demasiado pronto cestas/ETFs en tendencia persistente (p. ej. SMH/SOXX) o perder techos
    en valores de beta alta cuya distribución histórica difiere de 75/85/90 universales.
    """
    idx = euph.index
    prof = asset_profile_meta(ticker)
    q80 = euph.rolling(window=PERCENTILE_WINDOW, min_periods=PERCENTILE_MIN_PERIODS).quantile(0.80)
    q88 = euph.rolling(window=PERCENTILE_WINDOW, min_periods=PERCENTILE_MIN_PERIODS).quantile(0.88)
    q94 = euph.rolling(window=PERCENTILE_WINDOW, min_periods=PERCENTILE_MIN_PERIODS).quantile(0.94)

    b1 = prof["trim1_bounds"]
    b2 = prof["trim2_bounds"]
    b3 = prof["sell_bounds"]

    th_watch = pd.Series(float(prof["watch"]), index=idx, dtype=float)
    th_trim1 = q80.clip(b1[0], b1[1]).fillna(75.0)
    th_trim2 = pd.Series(
        np.maximum(th_trim1.to_numpy(float) + 5.0, q88.clip(b2[0], b2[1]).fillna(85.0).to_numpy(float)),
        index=idx,
        dtype=float,
    )
    th_sell = pd.Series(
        np.maximum(th_trim2.to_numpy(float) + 3.0, q94.clip(b3[0], b3[1]).fillna(90.0).to_numpy(float)),
        index=idx,
        dtype=float,
    )
    ext_min = pd.Series(float(prof["ext_min"]), index=idx, dtype=float)
    return pd.DataFrame(
        {
            "th_watch": th_watch,
            "th_trim1": th_trim1,
            "th_trim2": th_trim2,
            "th_sell": th_sell,
            "ext_min": ext_min,
        },
        index=idx,
    )


def classify_levels(
    euph: pd.Series,
    dist200: pd.Series,
    ext200: pd.Series,
    confirm: pd.Series,
    gate: pd.Series,
    th_df: pd.DataFrame | None = None,
    top_signals: pd.Series | None = None,
    trend_intact_above_sma20: pd.Series | None = None,
    in_recovery_wave: pd.Series | None = None,
    rebuy_ready: pd.Series | None = None,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Clasifica cada sesión en (level, armed_sell, holding_rocket) de forma estrictamente causal.

    - Mantiene intacto el Euphoria Score.
    - «Inmunidad de recuperación post-lavado»: tras un suelo profundo, no recorta la primera onda de recuperación
      hacia el antiguo máximo de 2 años (evita vender líderes recién salidos de un mercado bajista).
    - «Filtro anti-corte vertical»: mientras el precio viaje limpio sobre SMA20 alcista sin puerta macro crítica,
      protege el cohete incluso en clímax y exige grieta real antes de activar Recorte 1/2.
    - «Ventana de armado (30s)»: si alcanzó ≥ th_sell en las últimas 30 sesiones y se confirma el giro (≥ 3/6),
      ejecuta la Venta táctica (+20%).
    """
    idx = euph.index
    e = euph
    g = gate.reindex(idx).fillna(False).astype(bool)
    conf = confirm.reindex(idx).fillna(False).astype(bool)

    if th_df is not None:
        th_watch = th_df["th_watch"].reindex(idx).fillna(65.0)
        th_trim1 = th_df["th_trim1"].reindex(idx).fillna(75.0)
        th_trim2 = th_df["th_trim2"].reindex(idx).fillna(85.0)
        th_sell = th_df["th_sell"].reindex(idx).fillna(90.0)
        ext_min = th_df["ext_min"].reindex(idx).fillna(82.0)
    else:
        th_watch = pd.Series(65.0, index=idx, dtype=float)
        th_trim1 = pd.Series(75.0, index=idx, dtype=float)
        th_trim2 = pd.Series(85.0, index=idx, dtype=float)
        th_sell = pd.Series(90.0, index=idx, dtype=float)
        ext_min = pd.Series(82.0, index=idx, dtype=float)

    ext_high = (ext200 >= ext_min).fillna(False)
    rec_wave = (
        in_recovery_wave.reindex(idx).fillna(False).astype(bool)
        if in_recovery_wave is not None
        else pd.Series(False, index=idx, dtype=bool)
    )

    if top_signals is not None:
        n_sig = top_signals.reindex(idx).fillna(0.0)
        e_peak_hook = e.rolling(TRIM_HOOK_WINDOW, min_periods=1).max()
        if trend_intact_above_sma20 is not None:
            clean_rocket = trend_intact_above_sma20.reindex(idx).fillna(False).astype(bool)
            # Con precio limpio sobre SMA20>SMA50, no apagar la protección de cohete por mero nivel >= th_sell:
            # exigir grieta de precio (~clean_rocket), caída más clara de Euphoria (>= 5.5 pts), >=2 señales o puerta macro
            base_ready = (
                ((~clean_rocket) & ((e <= e_peak_hook - TRIM_HOOK_PTS) | (n_sig >= 1.0)))
                | (e <= e_peak_hook - 5.5)
                | (n_sig >= 2.0)
                | g
            )
            trim_ready = (base_ready & (~rec_wave)).fillna(False)
        else:
            trim_ready = (((e <= e_peak_hook - TRIM_HOOK_PTS) | (n_sig >= 1.0) | g | (e >= th_sell)) & (~rec_wave)).fillna(False)
    else:
        trim_ready = (~rec_wave).fillna(True)

    holding_rocket = ((e >= th_trim1) & ext_high & (~trim_ready)).fillna(False)

    e_peak_arm = e.rolling(ARMED_SELL_WINDOW, min_periods=1).max()
    armed_window_ok = ((e_peak_arm >= th_sell) & (dist200 >= -2.0) & (e >= 50.0) & (~rec_wave)).fillna(False)

    if rebuy_ready is not None:
        rb_mask = rebuy_ready.reindex(idx).fillna(False).astype(bool)
    else:
        rb_mask = ((e <= 22.0) & (dist200 <= -5.0)).fillna(False)

    level = pd.Series(np.nan, index=idx, dtype=object)
    level = level.mask(e.notna(), "hold")
    level = level.mask(rb_mask, "rebuy")
    level = level.mask(e >= th_watch, "watch")
    level = level.mask((e >= th_trim1) & ext_high & trim_ready, "trim1")
    level = level.mask((((e >= th_trim2) & trim_ready) | ((e >= th_trim1) & g & (~rec_wave))) & ext_high, "trim2")
    level = level.mask(armed_window_ok & conf, "sell")

    armed_waiting = (armed_window_ok & (~conf)).fillna(False)
    return level, armed_waiting, holding_rocket


def compute_euphoria_frame(
    price: pd.Series,
    bench: pd.Series | None,
    ctx: pd.Series,
    gate: pd.Series,
    ticker: str | None = None,
) -> pd.DataFrame:
    """Calcula componentes, Euphoria Score calibrado (intacto), umbrales de perfil, confirmación y nivel."""
    idx = price.index
    p = price.astype(float)
    sma200 = p.rolling(200, min_periods=200).mean()
    sma50 = p.rolling(50, min_periods=50).mean()
    sma20 = p.rolling(20, min_periods=20).mean()
    dist200 = (p / sma200 - 1.0) * 100.0
    dist50 = (p / sma50 - 1.0) * 100.0
    dd52 = (p / p.rolling(252, min_periods=60).max() - 1.0) * 100.0

    # 1) Extensión (34%): SMA200 + SMA50 en percentil 10A
    ext200 = _pct_rank(dist200)
    ext = _weighted([(ext200, 0.75), (_pct_rank(dist50), 0.25)], idx)

    # 2) Momento maduro (22%): RSI semanal causal + percentil ROC 6M
    rsi_w = _rsi_weekly_causal(p, 14)
    rsi_d = _rsi_wilder(p, 14)
    roc126 = (p / p.shift(126) - 1.0) * 100.0
    rsi_part = ((rsi_w - 48.0) / 30.0 * 100.0).clip(0.0, 100.0)
    mom = _weighted([(rsi_part, 0.55), (_pct_rank(roc126), 0.45)], idx)

    # 3) Parabolicidad condicionada (15%): solo cuenta en tendencia alcista madura cerca de máximos
    ret63 = (p / p.shift(63) - 1.0) * 100.0
    ret252 = (p / p.shift(252) - 1.0) * 100.0
    accel = ret63 - np.maximum(0.0, ret252) / 4.0
    bull_maturity = ((dist200 / 10.0).clip(0.0, 1.0) * ((dd52 + 15.0) / 10.0).clip(0.0, 1.0)).fillna(0.0)
    para = (_pct_rank(accel) * bull_maturity).clip(0.0, 100.0)

    # 4) Fuerza relativa extrema (14%)
    if bench is not None and bench.notna().sum() > 200:
        ratio = p / bench.astype(float).replace(0.0, np.nan)
        rs_raw = (ratio / ratio.rolling(200, min_periods=200).mean() - 1.0) * 100.0
        rel = _pct_rank(rs_raw)
    else:
        rs_raw = pd.Series(np.nan, index=idx, dtype=float)
        rel = pd.Series(np.nan, index=idx, dtype=float)

    # Mezcla + restauración causal de cola superior (1.25x >50) sin aplastar la zona de suelo
    raw = _weighted(
        [
            (ext, COMPONENT_WEIGHTS["extension"]),
            (mom, COMPONENT_WEIGHTS["momentum"]),
            (para, COMPONENT_WEIGHTS["parabolic"]),
            (rel, COMPONENT_WEIGHTS["relative"]),
            (ctx, COMPONENT_WEIGHTS["context"]),
        ],
        idx,
    ).where(ext.notna())

    euph = pd.Series(
        np.where(raw > 50.0, 50.0 + 1.25 * (raw - 50.0), raw),
        index=idx,
        dtype=float,
    ).clip(0.0, 100.0)
    # Bajo la SMA200 nunca puede haber señal de euforia (techo 45)
    euph = euph.where(dist200 >= 0.0, np.minimum(euph, 45.0))

    is_high_beta = ticker in HIGH_BETA_TICKERS
    stop_mult = 4.2 if is_high_beta else 3.6
    rev_factor = 0.88 if is_high_beta else 0.915  # -12% alto beta vs -8.5% ETF/megacap

    # Stop dinámico chandelier calibrado por volatilidad para no disparar en pausas rutinarias del -4.5%
    stop = p.rolling(22, min_periods=22).max() - stop_mult * p.diff().abs().rolling(22, min_periods=22).mean()

    # Checklist de Confirmación de Techo: 6 señales causales desduplicadas
    below_sma20 = (p < sma20) & sma20.notna()
    max63 = p.rolling(63, min_periods=20).max()
    near_high = p >= 0.975 * max63
    rsi_d_peak63 = rsi_d.rolling(63, min_periods=20).max()
    rsi_div_d = near_high & (rsi_d_peak63 >= 76.0) & (rsi_d <= 62.0)
    rsi_div_w = near_high & (rsi_w < rsi_w.rolling(126, min_periods=60).max() - 6.5)
    rsi_div = (rsi_div_d | rsi_div_w).fillna(False)
    below_stop = (p < stop) & stop.notna()
    sma20_flattening = sma20 <= sma20.shift(3) * 1.002
    sig_sma20 = (below_sma20.astype(float).rolling(5, min_periods=5).sum() >= 4.0) & sma20_flattening
    sig_sma50 = (p < sma50) & sma50.notna()
    sig_peak = (p <= rev_factor * max63) & (max63 >= 1.12 * sma200)
    if bench is not None and bench.notna().sum() > 200:
        ratio_b = p / bench.astype(float).replace(0.0, np.nan)
        ratio_s50 = ratio_b.rolling(50, min_periods=50).mean()
        sig_rel = (ratio_b < ratio_s50) & (ratio_b <= ratio_b.shift(15) * 0.975) & (dd52 > -16.0)
    else:
        sig_rel = pd.Series(False, index=idx)

    sigs = pd.DataFrame(
        {
            "sig_sma20": sig_sma20.fillna(False),
            "sig_sma50": sig_sma50.fillna(False),
            "sig_stop": below_stop.fillna(False),
            "sig_rsi_div": rsi_div,
            "sig_peak_rev": sig_peak.fillna(False),
            "sig_rel": sig_rel.fillna(False),
        },
        index=idx,
    ).astype(bool)
    top_signals = sigs.sum(axis=1).astype(float).where(p.notna())
    confirm = (top_signals >= CONFIRM_MIN).fillna(False)

    # Inmunidad causal de primera onda post-suelo bajista (~8.5 meses tras lavado profundo si aún no rompe +30% sobre máx. 2A previo)
    deep_washout = (euph <= 18.0) & (dist200 <= -12.0)
    recent_deep_washout = (deep_washout.astype(float).rolling(180, min_periods=1).max() > 0.5).fillna(False)
    prior_2y_high = p.rolling(504, min_periods=60).max().shift(60)
    in_recovery_wave = (recent_deep_washout & prior_2y_high.notna() & (p < 1.30 * prior_2y_high)).fillna(False)

    # Protección de cohete: tendencia intacta sobre SMA20 >= SMA50
    trend_intact = (sma20.notna() & sma50.notna() & (p >= sma20) & (sma20 >= sma50)).fillna(False)

    # Filtro anti-cuchillo en Zona Recompra (<= 22): exigir lavado bajo SMA200 + estabilización (recupera SMA20 o rebote RSI)
    rsi_rebound = rsi_d >= (rsi_d.rolling(10, min_periods=2).min() + 6.0)
    rebuy_ready = ((euph <= 22.0) & (dist200 <= -8.0) & ((p >= sma20) | rsi_rebound)).fillna(False)

    th_df = compute_profile_thresholds(euph, ticker=ticker)
    level, armed_waiting, holding_rocket = classify_levels(
        euph,
        dist200,
        ext200,
        confirm,
        gate,
        th_df=th_df,
        top_signals=top_signals,
        trend_intact_above_sma20=trend_intact,
        in_recovery_wave=in_recovery_wave,
        rebuy_ready=rebuy_ready,
    )

    return pd.DataFrame(
        {
            "price": p,
            "sma200": sma200,
            "sma50": sma50,
            "sma20": sma20,
            "dist_sma200_pct": dist200,
            "dist_sma50_pct": dist50,
            "ext200_pct": ext200,
            "rsi14": rsi_d,
            "rsi14_weekly": rsi_w,
            "roc126_pct": roc126,
            "ret63_pct": ret63,
            "accel_pct": accel,
            "rs_vs_bench_pct": rs_raw,
            "c_extension": ext,
            "c_momentum": mom,
            "c_parabolic": para,
            "c_relative": rel,
            "c_context": ctx.reindex(idx),
            "euphoria": euph,
            "th_watch": th_df["th_watch"],
            "th_trim1": th_df["th_trim1"],
            "th_trim2": th_df["th_trim2"],
            "th_sell": th_df["th_sell"],
            "ext_min": th_df["ext_min"],
            "in_recovery_wave": in_recovery_wave,
            "trend_intact": trend_intact,
            "rebuy_ready": rebuy_ready,
            "armed_waiting": armed_waiting,
            "holding_rocket": holding_rocket,
            "below_sma20": below_sma20.fillna(False),
            "rsi_divergence": rsi_div.fillna(False),
            "below_stop": below_stop.fillna(False),
            **{c: sigs[c] for c in sigs.columns},
            "top_signals": top_signals,
            "confirm": confirm,
            "level": level,
            "chandelier_stop": stop,
        },
        index=idx,
    )


# ======================================================================
# Top Risk Score de mercado (amplitud + volatilidad + confirmación, condicionado a euforia reciente)
# ======================================================================

# Activos individuales usados para medir amplitud (se excluyen cesta MAG7 y ETFs para no duplicar)
_BREADTH_EXCLUDE = {"MAG7", "SMH", "SOXX"}


def top_risk_level(score: float | None) -> dict[str, Any]:
    if score is None:
        return TOP_RISK_LEVELS[0]
    lv = TOP_RISK_LEVELS[0]
    for cand in TOP_RISK_LEVELS:
        if score >= cand["min"]:
            lv = cand
    return lv


def compute_top_risk(
    scored: pd.DataFrame,
    frames: dict[str, pd.DataFrame],
    ctx: pd.DataFrame,
) -> pd.DataFrame:
    """Top Risk Score (0–100) causal: vulnerabilidad de techo del mercado tecnológico.

    Combina amplitud/participación (70%), ruptura de volatilidad (15%) y confirmación de agotamiento (15%) y lo condiciona
    tanto a que el índice siga cerca de máximos como a que haya existido euforia reciente (tr_heat_peak), evitando falsas
    alarmas de «techo» al salir de mercados bajistas fríos. Incluye además 4 frenos macro/crédito informativos (peso 0%).
    """
    idx = scored.index
    stocks = [t for t in frames if t not in _BREADTH_EXCLUDE]
    above50 = pd.DataFrame(
        {t: (frames[t]["price"] > frames[t]["sma50"]).where(frames[t]["sma50"].notna() & frames[t]["price"].notna()) for t in stocks},
        index=idx,
    ).astype(float)
    above200 = pd.DataFrame(
        {t: (frames[t]["price"] > frames[t]["sma200"]).where(frames[t]["sma200"].notna() & frames[t]["price"].notna()) for t in stocks},
        index=idx,
    ).astype(float)
    pct50 = above50.mean(axis=1, skipna=True) * 100.0
    pct200 = above200.mean(axis=1, skipna=True) * 100.0

    n_sig = pd.DataFrame({t: frames[t]["top_signals"] for t in stocks}, index=idx)
    conf = pd.DataFrame({t: frames[t]["confirm"].astype(float).where(frames[t]["price"].notna()) for t in stocks}, index=idx)
    conf_share = conf.mean(axis=1, skipna=True)
    avg_sig = n_sig.mean(axis=1, skipna=True)

    heat = pd.DataFrame({t: frames[t]["euphoria"] for t in frames}, index=idx).mean(axis=1, skipna=True)
    heat_peak = heat.rolling(63, min_periods=20).max()

    conc = ctx["conc"]
    vxn = _col(scored, "vxn")
    vix = _col(scored, "vix")
    vix3m = _col(scored, "vix3m")
    vxn_pct = _pct_rank(vxn)
    vix_term = vix / vix3m.replace(0.0, np.nan)
    vxn_jump = (vxn / vxn.rolling(20, min_periods=10).min().replace(0.0, np.nan) - 1.0) * 100.0

    breadth_c = _weighted(
        [
            (_interp(pct50, [30.0, 50.0, 70.0, 85.0], [90.0, 60.0, 20.0, 0.0]), 0.25),
            (_interp(pct200, [40.0, 60.0, 80.0, 95.0], [100.0, 60.0, 20.0, 0.0]), 0.35),
            (_interp(conc, [-6.0, -3.0, 0.0, 3.0], [100.0, 70.0, 30.0, 0.0]), 0.40),
        ],
        idx,
    )
    vol_c = _interp(vxn_jump, [0.0, 10.0, 25.0, 50.0], [0.0, 20.0, 70.0, 100.0])
    confirm_c = _weighted(
        [
            (_interp(conf_share, [0.0, 0.2, 0.4, 0.6], [0.0, 30.0, 70.0, 100.0]), 0.60),
            (_interp(avg_sig, [0.5, 1.5, 2.5, 3.5], [0.0, 30.0, 70.0, 100.0]), 0.40),
        ],
        idx,
    )
    raw = _weighted([(breadth_c, 0.70), (vol_c, 0.15), (confirm_c, 0.15)], idx)

    # Relevancia doble: (1) QQQ cerca de máximos (si ya corrigió >12% es corrección, no techo)
    # y (2) calor previo en la cesta (heat_peak: si no hubo euforia previa en 3M, atenúa salidas de bear market)
    qqq = _col(scored, "price_qqq")
    dd_q = (qqq / qqq.rolling(252, min_periods=100).max() - 1.0) * 100.0
    dd_factor = _interp(dd_q, [-20.0, -12.0, -6.0, 0.0], [0.4, 0.7, 1.0, 1.0]).fillna(1.0)
    heat_factor = _interp(heat_peak, [36.0, 48.0, 58.0], [0.60, 0.85, 1.00]).fillna(1.0)
    factor = (dd_factor * heat_factor).clip(0.25, 1.0)
    score = (raw * factor).where(raw.notna()).clip(0.0, 100.0)

    # Frenos informativos de crédito, tipos reales, liquidez y ciclo Cobre/Oro (peso 0% en Top Risk Score)
    hyg_ief = _col(scored, "hyg_ief_ratio")
    lqd_ief = _col(scored, "lqd_ief_ratio").replace(0.0, np.nan)
    hyg_lqd = hyg_ief / lqd_ief
    hyg_lqd_3m = (hyg_lqd / hyg_lqd.shift(63).replace(0.0, np.nan) - 1.0) * 100.0
    hy_chg_3m = _col(scored, "hy_chg_3m_bp")
    dfii_shock = _col(scored, "dfii10_max_shock_bp")
    net_liq_3m = _col(scored, "net_liq_roc_3m_pct")
    cg_3m = _col(scored, "copper_gold_roc_3m_pct")

    return pd.DataFrame(
        {
            "top_risk": score,
            "tr_breadth": breadth_c,
            "tr_vol": vol_c,
            "tr_confirm": confirm_c,
            "tr_raw": raw,
            "tr_heat": heat,
            "tr_heat_peak": heat_peak,
            "tr_heat_factor": heat_factor,
            "tr_factor": factor,
            "qqq_dd_pct": dd_q,
            "pct_above_sma50": pct50,
            "pct_above_sma200": pct200,
            "conf_share": conf_share,
            "avg_signals": avg_sig,
            "vxn_pct": vxn_pct,
            "vix_term": vix_term,
            "vxn_jump_pct": vxn_jump,
            "hyg_lqd_roc_3m_pct": hyg_lqd_3m,
            "hy_chg_3m_bp": hy_chg_3m,
            "dfii10_shock_bp": dfii_shock,
            "net_liq_roc_3m_pct": net_liq_3m,
            "copper_gold_roc_3m_pct": cg_3m,
        },
        index=idx,
    )


# ======================================================================
# Backtest (estadísticas forward, solo descriptivas)
# ======================================================================

def _episode_starts(e: pd.Series, threshold: float, lookback: int = 12, below: bool = False) -> list[int]:
    arr = e.to_numpy(dtype=float)
    starts: list[int] = []
    for i in range(lookback, len(arr)):
        if np.isnan(arr[i]):
            continue
        if below:
            if arr[i] > threshold:
                continue
            prev = arr[i - lookback : i]
            if np.all(~np.isnan(prev) & (prev > threshold)):
                starts.append(i)
        else:
            if arr[i] < threshold:
                continue
            prev = arr[i - lookback : i]
            if np.all(~np.isnan(prev) & (prev < threshold)):
                starts.append(i)
    return starts


def _episode_starts_mask(active: pd.Series, lookback: int = 12) -> list[int]:
    arr = active.fillna(False).to_numpy(dtype=bool)
    starts: list[int] = []
    for i in range(lookback, len(arr)):
        if arr[i] and not np.any(arr[i - lookback : i]):
            starts.append(i)
    return starts


def backtest_thresholds(frame: pd.DataFrame, years: int = 10) -> dict[str, Any]:
    window = frame.iloc[-252 * years :]
    p = window["price"].to_numpy(dtype=float)
    e = window["euphoria"]
    n = len(p)

    # Ejecución estrictamente causal al cierre siguiente (t+1)
    def fwd(i: int, h: int) -> float | None:
        exec_i = i + 1
        if exec_i + h >= n or np.isnan(p[exec_i]) or np.isnan(p[exec_i + h]) or p[exec_i] <= 0:
            return None
        return (p[exec_i + h] / p[exec_i] - 1.0) * 100.0

    base6 = [fwd(i, 126) for i in range(n)]
    base6v = [x for x in base6 if x is not None]
    baseline_6m = _f(np.mean(base6v), 1) if base6v else None
    baseline_pos = _f(100.0 * np.mean([x > 0 for x in base6v]), 0) if base6v else None

    base1y = [fwd(i, 252) for i in range(n)]
    base1yv = [x for x in base1y if x is not None]
    baseline_1y = _f(np.mean(base1yv), 1) if base1yv else None
    baseline_pos_1y = _f(100.0 * np.mean([x > 0 for x in base1yv]), 0) if base1yv else None

    def _stats_for(starts: list[int], threshold: int, label: str, kind: str = "sell") -> dict[str, Any]:
        r1 = [x for x in (fwd(i, 21) for i in starts) if x is not None]
        r3 = [x for x in (fwd(i, 63) for i in starts) if x is not None]
        r6 = [x for x in (fwd(i, 126) for i in starts) if x is not None]
        r12 = [x for x in (fwd(i, 252) for i in starts) if x is not None]
        dds, ups, days = [], [], []
        for i in starts:
            exec_i = i + 1
            if exec_i >= n or np.isnan(p[exec_i]) or p[exec_i] <= 0:
                continue
            if exec_i + 63 < n:
                fut = p[exec_i + 1 : exec_i + 64]
                fut = fut[~np.isnan(fut)]
                if fut.size:
                    dds.append(min(0.0, (fut.min() / p[exec_i] - 1.0) * 100.0))
            if exec_i + 126 < n:
                fut6 = p[exec_i + 1 : exec_i + 127]
                if np.any(~np.isnan(fut6)):
                    k = int(np.nanargmax(fut6))
                    ups.append(max(0.0, (fut6[k] / p[exec_i] - 1.0) * 100.0))
                    days.append(k + 1)
        return {
            "threshold": threshold,
            "level_label": label,
            "kind": kind,
            "episodes": len(starts),
            "avg_1m_pct": _f(np.mean(r1), 1) if r1 else None,
            "avg_3m_pct": _f(np.mean(r3), 1) if r3 else None,
            "avg_6m_pct": _f(np.mean(r6), 1) if r6 else None,
            "avg_1y_pct": _f(np.mean(r12), 1) if r12 else None,
            "pct_positive_6m": _f(100.0 * np.mean([x > 0 for x in r6]), 0) if r6 else None,
            "pct_positive_1y": _f(100.0 * np.mean([x > 0 for x in r12]), 0) if r12 else None,
            "avg_max_dd_3m_pct": _f(np.mean(dds), 1) if dds else None,
            "avg_extra_upside_6m_pct": _f(np.mean(ups), 1) if ups else None,
            "median_days_to_peak": int(np.median(days)) if days else None,
        }

    last_valid = window.dropna(subset=["price"])
    th1_cur = int(round(float(last_valid["th_trim1"].iloc[-1]))) if ("th_trim1" in last_valid.columns and not last_valid.empty) else 75
    th2_cur = int(round(float(last_valid["th_trim2"].iloc[-1]))) if ("th_trim2" in last_valid.columns and not last_valid.empty) else 85
    th3_cur = int(round(float(last_valid["th_sell"].iloc[-1]))) if ("th_sell" in last_valid.columns and not last_valid.empty) else 90

    def _pit_starts(col: str, fallback_th: float) -> list[int]:
        if col in window.columns:
            th_s = pd.to_numeric(window[col], errors="coerce")
            return _episode_starts_mask(e.notna() & th_s.notna() & (e >= th_s), lookback=12)
        return _episode_starts(e, fallback_th, lookback=12)

    rows = [
        _stats_for(_pit_starts("th_trim1", float(th1_cur)), th1_cur, "Recorte 1", "sell"),
        _stats_for(_pit_starts("th_trim2", float(th2_cur)), th2_cur, "Recorte 2", "sell"),
        _stats_for(_pit_starts("th_sell", float(th3_cur)), th3_cur, "Venta táctica", "sell"),
    ]
    if "level" in window.columns:
        rebuy_starts = _episode_starts_mask(window["level"] == "rebuy", lookback=12)
        if not rebuy_starts:
            rebuy_starts = _episode_starts(e, 22.0, below=True)
    else:
        rebuy_starts = _episode_starts(e, 22.0, below=True)
    rebuy_stats = _stats_for(rebuy_starts, 22, "Zona recompra (≤22)", "rebuy")

    # Episodios reales de Venta táctica confirmada (ventana armada + ≥ 3 señales de techo)
    confirmed_sell_stats = None
    if "level" in window.columns:
        sell_starts = _episode_starts_mask(window["level"] == "sell", lookback=12)
        confirmed_sell_stats = _stats_for(sell_starts, th3_cur, f"Venta táctica confirmada (≥{CONFIRM_MIN}/6)", "sell_confirmed")

    return {
        "years": years,
        "baseline_avg_6m_pct": baseline_6m,
        "baseline_pct_positive_6m": baseline_pos,
        "baseline_avg_1y_pct": baseline_1y,
        "baseline_pct_positive_1y": baseline_pos_1y,
        "by_threshold": rows,
        "confirmed_sell_stats": confirmed_sell_stats,
        "rebuy_stats": rebuy_stats,
    }


def _simulate_ladder_curve(
    p: np.ndarray,
    s200: np.ndarray,
    s50: np.ndarray,
    e: np.ndarray,
    lv: np.ndarray,
    mv: np.ndarray,
    rf_daily: np.ndarray,
    s20: np.ndarray | None = None,
) -> tuple[np.ndarray, int]:
    """Simula curva patrimonial t+1 de la escalera conservadora (10/15/20%, caja remunerada al tipo EFFR).

    Recompra dual causal:
      1) Corrección sana sobre/junto a SMA200: exige descuento real respecto al precio medio de venta (≥8%)
         o test de SMA200 con descuento, más estabilización sobre SMA20 (evita quedarse fuera en tendencias
         seculares donde el Euphoria Score no baja de 48 al tocar SMA50).
      2) Mercado bajista (< 0.94 × SMA200): prohíbe recomprar el primer día de ruptura de SMA200; espera lavado
         profundo (Euphoria ≤ 24, Score Global < 26 o ≤ 0.82 × SMA200) y confirmación de giro (cierre > SMA20).
    """
    n = len(p)
    units = 1.0
    cash = 0.0
    cycle_units = units
    done: set[str] = set()
    avg_sell_px = 0.0
    sold_units_acc = 0.0
    trades = 0
    cooldown = 0
    equity = np.empty(n, dtype=float)
    equity[0] = units * p[0]
    pct = {"trim1": 0.10, "trim2": 0.15, "sell": 0.20}
    chain = {"trim1": ["trim1"], "trim2": ["trim1", "trim2"], "sell": ["trim1", "trim2", "sell"]}

    for t in range(1, n):
        cash += cash * max(0.0, float(rf_daily[t]))
        sig = lv[t - 1]
        exec_px = float(p[t])
        if cooldown > 0:
            cooldown -= 1
        if cooldown == 0 and isinstance(sig, str) and sig in chain:
            for step in chain[sig]:
                if step not in done:
                    q = min(units, cycle_units * pct[step])
                    if q > 0 and exec_px > 0:
                        units -= q
                        cash += q * exec_px
                        avg_sell_px = (avg_sell_px * sold_units_acc + exec_px * q) / (sold_units_acc + q)
                        sold_units_acc += q
                        trades += 1
                    done.add(step)
        elif done and cash > 0:
            px_prev = float(p[t - 1])
            s200_prev = float(s200[t - 1]) if not np.isnan(s200[t - 1]) else np.nan
            s20_prev = float(s20[t - 1]) if (s20 is not None and not np.isnan(s20[t - 1])) else np.nan
            e_prev = float(e[t - 1]) if not np.isnan(e[t - 1]) else np.nan
            mv_prev = float(mv[t - 1]) if not np.isnan(mv[t - 1]) else np.nan

            above_s20 = np.isnan(s20_prev) or (px_prev > s20_prev)
            has_s200 = not np.isnan(s200_prev) and s200_prev > 0
            recent_low_15 = float(np.nanmin(p[max(0, t - 15) : t]))

            if has_s200 and px_prev >= 0.94 * s200_prev:
                discount_ok = avg_sell_px > 0 and (
                    (px_prev <= 0.91 * avg_sell_px)
                    or (recent_low_15 <= 1.015 * s200_prev and px_prev <= 0.96 * avg_sell_px)
                )
                rebuy = discount_ok and above_s20
            elif has_s200:
                deep_wash = (
                    (not np.isnan(e_prev) and e_prev <= 24.0)
                    or (not np.isnan(mv_prev) and mv_prev < 26.0)
                    or (px_prev <= 0.82 * s200_prev)
                )
                rebuy = deep_wash and above_s20
            else:
                rebuy = (not np.isnan(mv_prev) and mv_prev < 26.0) and above_s20

            if rebuy and exec_px > 0:
                units += cash / exec_px
                cash = 0.0
                trades += 1
                done = set()
                avg_sell_px = 0.0
                sold_units_acc = 0.0
                cycle_units = units
                cooldown = 10
        equity[t] = units * p[t] + cash

    return equity, trades


def _format_strategy_verdict(
    l_cagr: float | None,
    l_mdd: float | None,
    l_sharpe: float | None,
    h_cagr: float | None,
    h_mdd: float | None,
    h_sharpe: float | None,
) -> str | None:
    if l_cagr is None or h_cagr is None or l_mdd is None or h_mdd is None:
        return None
    d_cagr = round(l_cagr - h_cagr, 1)
    d_mdd = round(l_mdd - h_mdd, 1)
    better_sharpe = l_sharpe is not None and h_sharpe is not None and l_sharpe >= h_sharpe
    if d_cagr >= 0 and d_mdd >= 0.5:
        return f"La escalera mejoró rentabilidad ({d_cagr:+.1f} pp/año), Sharpe y redujo la caída máxima en {d_mdd:.1f} pp."
    if d_cagr >= 0:
        return f"La escalera mejoró la rentabilidad ({d_cagr:+.1f} pp/año) con una caída máxima similar."
    if better_sharpe and d_mdd >= 0.5:
        return (
            f"La escalera mejoró el ratio Sharpe ({l_sharpe:.2f} vs {h_sharpe:.2f}) y recortó la caída máxima en {d_mdd:.1f} pp "
            f"cediendo solo {abs(d_cagr):.1f} pp/año de rentabilidad."
        )
    if d_mdd >= 0.5:
        return (
            f"La escalera sacrificó {abs(d_cagr):.1f} pp/año a cambio de recortar la caída máxima en {d_mdd:.1f} pp: "
            "actúa como seguro frente a desplomes, manteniendo el 55% invertido en el núcleo."
        )
    return (
        f"Tendencia muy persistente: la escalera costó {abs(d_cagr):.1f} pp/año sin recortar la caída máxima; "
        "priorizar el stop chandelier frente a ventas tempranas."
    )


def compare_ladder_vs_hold(
    frame: pd.DataFrame,
    macro_score: pd.Series | None = None,
    effr: pd.Series | None = None,
    years: int = 10,
) -> dict[str, Any] | None:
    """Escalera conservadora (10/15/20%, caja en monetario EFFR, ejecución t+1) frente a comprar y mantener."""
    window = frame.iloc[-252 * years :]
    window = window[window["price"].notna()]
    if len(window) < 260:
        return None
    p = window["price"].to_numpy(dtype=float)
    s200 = window["sma200"].to_numpy(dtype=float)
    s50 = window["sma50"].to_numpy(dtype=float)
    s20 = window["sma20"].to_numpy(dtype=float) if "sma20" in window.columns else None
    e = window["euphoria"].to_numpy(dtype=float)
    lv = window["level"].to_numpy(dtype=object)
    mv = macro_score.reindex(window.index).to_numpy(dtype=float) if macro_score is not None else np.full(len(p), np.nan)
    rf_daily = (
        (effr.reindex(window.index).fillna(2.0).to_numpy(dtype=float) / 100.0) / 252.0
        if effr is not None
        else np.full(len(p), 0.02 / 252.0)
    )
    n = len(p)
    yrs = n / 252.0

    equity_gross, trades = _simulate_ladder_curve(p, s200, s50, e, lv, mv, rf_daily, s20=s20)

    def stats(curve: np.ndarray) -> tuple[float | None, float | None, float | None]:
        if curve[0] <= 0 or yrs <= 0:
            return None, None, None
        cagr = ((curve[-1] / curve[0]) ** (1.0 / yrs) - 1.0) * 100.0
        peak = np.maximum.accumulate(curve)
        mdd = float(np.min(curve / peak - 1.0)) * 100.0
        ex = np.diff(curve) / curve[:-1] - rf_daily[1:]
        sd = float(np.std(ex))
        sharpe = (float(np.mean(ex)) / sd * np.sqrt(252.0)) if sd > 1e-9 else None
        return _f(cagr, 1), _f(mdd, 1), _f(sharpe, 2)

    l_cagr, l_mdd, l_sharpe = stats(equity_gross)
    h_cagr, h_mdd, h_sharpe = stats(p.copy())
    verdict = _format_strategy_verdict(l_cagr, l_mdd, l_sharpe, h_cagr, h_mdd, h_sharpe)

    return {
        "years": round(yrs, 1),
        "ladder_cagr_pct": l_cagr,
        "ladder_max_dd_pct": l_mdd,
        "ladder_sharpe": l_sharpe,
        "hold_cagr_pct": h_cagr,
        "hold_max_dd_pct": h_mdd,
        "hold_sharpe": h_sharpe,
        "trades": trades,
        "verdict": verdict,
    }


def backtest_top_risk(ctx: pd.DataFrame, qqq: pd.Series) -> dict[str, Any]:
    """Estadística descriptiva del Top Risk con el índice cerca de máximos (QQQ ≥ 95% del máx. 252s)."""
    q = qqq.reindex(ctx.index).astype(float)
    near = (q >= 0.95 * q.rolling(252, min_periods=100).max()).fillna(False)
    fwd_min = q[::-1].rolling(63, min_periods=63).min()[::-1].shift(-1)
    dd3 = (fwd_min / q - 1.0) * 100.0
    r3 = (q.shift(-63) / q - 1.0) * 100.0
    d = pd.DataFrame({"s": ctx["top_risk"], "dd": dd3, "r3": r3})[near].dropna()
    base_p = _f(100.0 * float((d["dd"] <= -10.0).mean()), 0) if len(d) else None
    rows = []
    for th, lab in ((35.0, "Moderado ≥ 35"), (50.0, "Elevado ≥ 50"), (65.0, "Crítico ≥ 65")):
        h = d[d["s"] >= th]
        rows.append(
            {
                "threshold": int(th),
                "label": lab,
                "days": int(len(h)),
                "avg_dd_3m_pct": _f(h["dd"].mean(), 1) if len(h) else None,
                "avg_ret_3m_pct": _f(h["r3"].mean(), 1) if len(h) else None,
                "prob_dd10_pct": _f(100.0 * float((h["dd"] <= -10.0).mean()), 0) if len(h) else None,
            }
        )
    return {
        "reference": "QQQ",
        "since": d.index[0].strftime("%Y-%m-%d") if len(d) else None,
        "days": int(len(d)),
        "baseline_avg_dd_3m_pct": _f(d["dd"].mean(), 1) if len(d) else None,
        "baseline_avg_ret_3m_pct": _f(d["r3"].mean(), 1) if len(d) else None,
        "baseline_prob_dd10_pct": base_p,
        "by_level": rows,
    }


def backtest_real_tops(
    ctx: pd.DataFrame,
    qqq: pd.Series,
    frames: dict[str, pd.DataFrame] | None = None,
    min_drawdown_pct: float = -12.0,
) -> dict[str, Any]:
    """Backtest de techos tecnológicos reales (picos de QQQ seguidos de caídas ≥ 12% en ≤ 9 meses).

    Evalúa para cada techo histórico real:
      - Con cuántas sesiones de antelación (−) o retraso (+) avisó Top Risk ≥ 50 (o pre-aviso ≥ 35).
      - Qué caída adicional evitó tras la señal frente al desplome total del episodio.
      - Qué porcentaje de la cesta Mag7/Semis entró en recorte (trim1/trim2/sell).
      - Tasa de acierto vs falsas alarmas y coste de oportunidad a 3M en los episodios Top Risk ≥ 50.
    """
    q_s = qqq.reindex(ctx.index).astype(float)
    valid_mask = q_s.notna() & ctx["top_risk"].notna()
    q_clean = q_s[valid_mask]
    if len(q_clean) < 160:
        return {
            "reference": "QQQ",
            "min_drawdown_pct": min_drawdown_pct,
            "peaks": [],
            "summary": {
                "total_peaks": 0,
                "detected_peaks": 0,
                "detection_rate_pct": None,
                "median_lead_sessions": None,
                "avg_avoided_dd_pct": None,
                "warning_episodes": 0,
                "true_warnings": 0,
                "false_alarms": 0,
                "precision_pct": None,
                "false_alarm_opp_cost_3m_pct": None,
            },
        }

    c_sub = ctx.loc[q_clean.index]
    qa = q_clean.to_numpy(dtype=float)
    tra = c_sub["top_risk"].to_numpy(dtype=float)
    qi = q_clean.index
    n = len(qa)

    trim_share_s: np.ndarray | None = None
    if frames:
        in_trim_df = pd.DataFrame(
            {
                t: fr["level"].reindex(qi).isin(["trim1", "trim2", "sell"]).astype(float).where(fr["price"].reindex(qi).notna())
                for t, fr in frames.items()
            },
            index=qi,
        )
        trim_share_s = (in_trim_df.mean(axis=1, skipna=True) * 100.0).to_numpy(dtype=float)

    peaks_out: list[dict[str, Any]] = []
    lead_vals: list[int] = []
    avoided_vals: list[float] = []
    last_pk = -90

    for i in range(90, n - 15):
        w_prev = qa[max(0, i - 105) : i + 1]
        w_next = qa[i : min(n, i + 30)]
        if qa[i] < np.nanmax(w_prev) or qa[i] < np.nanmax(w_next):
            continue
        fut = qa[i + 1 : min(n, i + 190)]
        if fut.size == 0:
            continue
        k = int(np.nanargmin(fut))
        mdd = (fut[k] / qa[i] - 1.0) * 100.0
        if mdd > min_drawdown_pct or (i - last_pk) < 85:
            continue
        last_pk = i

        w0 = max(0, i - 45)
        w1 = min(n - 1, i + 15)
        tr_win = tra[w0 : w1 + 1]
        max_tr = float(np.nanmax(tr_win)) if np.any(~np.isnan(tr_win)) else np.nan

        ge50_rel = np.flatnonzero(tr_win >= TOP_RISK_GATE)
        ge35_rel = np.flatnonzero(tr_win >= 35.0)
        warn_i = int(w0 + ge50_rel[0]) if ge50_rel.size > 0 else None
        prewarn_i = int(w0 + ge35_rel[0]) if ge35_rel.size > 0 else None

        lead_50 = int(warn_i - i) if warn_i is not None else None
        lead_35 = int(prewarn_i - i) if prewarn_i is not None else None
        loss_at_sig = ((qa[warn_i] / qa[i] - 1.0) * 100.0) if warn_i is not None else None
        avoided_dd = (mdd - min(0.0, loss_at_sig)) if loss_at_sig is not None else None

        if lead_50 is not None:
            lead_vals.append(lead_50)
        if avoided_dd is not None:
            avoided_vals.append(avoided_dd)

        trim_pk = None
        if trim_share_s is not None:
            ts_win = trim_share_s[max(0, i - 30) : w1 + 1]
            if np.any(~np.isnan(ts_win)):
                trim_pk = _f(float(np.nanmax(ts_win)), 0)

        row_pk = c_sub.iloc[i]
        brakes = int(
            bool((pd.notna(row_pk.get("hyg_lqd_roc_3m_pct")) and row_pk["hyg_lqd_roc_3m_pct"] <= -1.5) or (pd.notna(row_pk.get("hy_chg_3m_bp")) and row_pk["hy_chg_3m_bp"] >= 35.0))
            + bool(pd.notna(row_pk.get("dfii10_shock_bp")) and row_pk["dfii10_shock_bp"] >= 30.0)
            + bool(pd.notna(row_pk.get("net_liq_roc_3m_pct")) and row_pk["net_liq_roc_3m_pct"] <= -2.0)
            + bool(pd.notna(row_pk.get("copper_gold_roc_3m_pct")) and row_pk["copper_gold_roc_3m_pct"] <= -4.0)
        )

        peaks_out.append(
            {
                "peak_date": qi[i].strftime("%Y-%m-%d"),
                "peak_price": _f(qa[i], 2),
                "trough_date": qi[i + 1 + k].strftime("%Y-%m-%d"),
                "max_dd_pct": _f(mdd, 1),
                "sessions_to_trough": int(k + 1),
                "top_risk_at_peak": _f(tra[i], 0),
                "max_top_risk_window": _f(max_tr, 0),
                "detected": warn_i is not None,
                "prewarned": prewarn_i is not None,
                "lead_sessions": lead_50,
                "prewarn_lead_sessions": lead_35,
                "qqq_change_at_signal_pct": _f(loss_at_sig, 1),
                "avoided_dd_pct": _f(avoided_dd, 1),
                "assets_in_trim_pct": trim_pk,
                "macro_brakes_active": brakes,
            }
        )

    # Precisión por episodios discretos de Top Risk ≥ 50 con QQQ cerca de máximos (≥ 95% máx. 252s)
    roll_max = pd.Series(qa, index=qi).rolling(252, min_periods=90).max().to_numpy(dtype=float)
    active_warn = (tra >= TOP_RISK_GATE) & (qa >= 0.95 * roll_max)
    ep_starts: list[int] = []
    last_ep = -40
    for j in range(20, n - 45):
        if active_warn[j] and (j - last_ep) >= 30 and not np.any(active_warn[max(0, j - 10) : j]):
            ep_starts.append(j)
            last_ep = j

    true_ep = 0
    false_opp_rets: list[float] = []
    for j in ep_starts:
        fut90 = qa[j + 1 : min(n, j + 91)]
        if fut90.size < 20:
            continue
        dd90 = (float(np.nanmin(fut90)) / qa[j] - 1.0) * 100.0
        ret63 = ((qa[min(n - 1, j + 63)] / qa[j]) - 1.0) * 100.0
        if dd90 <= -8.0:
            true_ep += 1
        else:
            false_opp_rets.append(ret63)

    tot_ep = len(ep_starts)
    false_ep = max(0, tot_ep - true_ep)
    det_cnt = sum(1 for p_item in peaks_out if p_item["detected"])

    return {
        "reference": "QQQ",
        "min_drawdown_pct": min_drawdown_pct,
        "peaks": list(reversed(peaks_out)),
        "summary": {
            "total_peaks": len(peaks_out),
            "detected_peaks": det_cnt,
            "detection_rate_pct": _f(100.0 * det_cnt / len(peaks_out), 0) if peaks_out else None,
            "median_lead_sessions": int(round(float(np.median(lead_vals)))) if lead_vals else None,
            "avg_avoided_dd_pct": _f(float(np.mean(avoided_vals)), 1) if avoided_vals else None,
            "warning_episodes": tot_ep,
            "true_warnings": true_ep,
            "false_alarms": false_ep,
            "precision_pct": _f(100.0 * true_ep / tot_ep, 0) if tot_ep else None,
            "false_alarm_opp_cost_3m_pct": _f(float(np.mean(false_opp_rets)), 1) if false_opp_rets else None,
        },
    }


def build_top_risk_payload(
    scored: pd.DataFrame,
    ctx: pd.DataFrame,
    frames: dict[str, pd.DataFrame] | None = None,
) -> dict[str, Any] | None:
    """Payload del Top Risk de mercado: score, componentes, checklist, frenos macro/crédito, serie y backtest de techos."""
    if "top_risk" not in ctx.columns:
        return None
    t = ctx["top_risk"].dropna()
    if t.empty:
        return None
    last = ctx.loc[t.index[-1]]
    score = _f(last["top_risk"], 0)
    lv = top_risk_level(float(last["top_risk"]))
    w1 = _f(last["top_risk"] - t.iloc[-6], 0) if len(t) >= 6 else None
    qqq = _col(scored, "price_qqq")
    qd = _f(last.get("qqq_dd_pct"), 1)
    near_high = qd is not None and qd >= -3.0

    pct50 = _f(last["pct_above_sma50"], 0)
    pct200 = _f(last["pct_above_sma200"], 0)
    conc = _f(last["conc"], 1)
    jump = _f(last["vxn_jump_pct"], 0)
    share = _f(100.0 * last["conf_share"], 0) if np.isfinite(last["conf_share"]) else None
    term = _f(last["vix_term"], 2)
    vpct = _f(last["vxn_pct"], 0)

    # Frenos informativos de crédito, tipos reales, liquidez y ciclo (Mejora 4 · peso 0% inicial)
    hyg_lqd_3m = _f(last.get("hyg_lqd_roc_3m_pct"), 1)
    hy_chg_3m = _f(last.get("hy_chg_3m_bp"), 0)
    dfii_shk = _f(last.get("dfii10_shock_bp"), 0)
    liq_3m = _f(last.get("net_liq_roc_3m_pct"), 1)
    cg_3m = _f(last.get("copper_gold_roc_3m_pct"), 1)

    credit_trig = (hyg_lqd_3m is not None and hyg_lqd_3m <= -1.5) or (hy_chg_3m is not None and hy_chg_3m >= 35.0)
    credit_parts = []
    if hyg_lqd_3m is not None:
        credit_parts.append(f"HYG/LQD {hyg_lqd_3m:+.1f}% 3M")
    if hy_chg_3m is not None:
        credit_parts.append(f"HY OAS {hy_chg_3m:+.0f} pb 3M")
    credit_read = (" · ".join(credit_parts) + " (freno si ≤ −1,5% o ≥ +35 pb)") if credit_parts else "N/D"

    def _item(
        key: str,
        label: str,
        trig: bool | None,
        reading: str,
        informative: bool = False,
        group: str = "core",
    ) -> dict[str, Any]:
        return {
            "key": key,
            "label": label,
            "triggered": bool(trig) if trig is not None else False,
            "reading": reading,
            "informative": informative,
            "group": group,
        }

    n_stocks = (
        len([t for t in frames if t not in _BREADTH_EXCLUDE])
        if frames
        else len([t for t in EUPHORIA_TICKERS if t not in _BREADTH_EXCLUDE])
    )
    checklist = [
        _item("breadth50", "Amplitud corta (sobre SMA50)", pct50 is not None and pct50 < 60, f"{pct50:.0f}% de los {n_stocks} valores sobre SMA50 (alerta < 60%)" if pct50 is not None else "N/D"),
        _item("breadth200", "Amplitud larga (sobre SMA200)", pct200 is not None and pct200 < 70, f"{pct200:.0f}% sobre SMA200 (alerta < 70%)" if pct200 is not None else "N/D"),
        _item("concentration", "Concentración del liderazgo", conc is not None and conc <= -2.0, f"QQQE/QQQ {conc:+.1f}% a 3M (alerta ≤ −2%)" if conc is not None else "N/D"),
        _item("divergence", "Máximos sin amplitud (divergencia)", near_high and pct50 is not None and pct50 < 60, f"QQQ a {qd:+.1f}% de su máx. 52s con {pct50:.0f}% de valores sobre SMA50" if (qd is not None and pct50 is not None) else "N/D"),
        _item("vxn_break", "Ruptura de VXN desde mínimos", jump is not None and jump >= 25.0, f"VXN {jump:+.0f}% sobre su mínimo de 20 sesiones (alerta ≥ +25%)" if jump is not None else "N/D"),
        _item("confirm_share", "Agotamiento generalizado", share is not None and share >= 33.0, f"{share:.0f}% de los valores con ≥ {CONFIRM_MIN} de 6 señales de techo (alerta ≥ 33%)" if share is not None else "N/D"),
        _item("vol_complacency", "Complacencia de volatilidad (informativo)", vpct is not None and vpct <= 25.0, f"VXN en percentil {vpct:.0f} de 10A: baja volatilidad por sí sola no ha anticipado caídas (sin peso)" if vpct is not None else "N/D", True, "volatility_info"),
        _item("vix_curve", "Curva VIX/VIX3M plana (informativo)", term is not None and term >= 0.92, f"VIX/VIX3M {term:.2f} (≥ 0,92 = curva plana; sin peso)" if term is not None else "N/D", True, "volatility_info"),
        _item("credit_brake", "Freno de crédito HYG/LQD · HY OAS (informativo)", credit_trig, credit_read, True, "macro_brake"),
        _item("rates_brake", "Presión de tipos reales DFII10 (informativo)", dfii_shk is not None and dfii_shk >= 30.0, f"Shock tipos reales 10A {dfii_shk:+.0f} pb en 1–3M (freno ≥ +30 pb)" if dfii_shk is not None else "N/D", True, "macro_brake"),
        _item("liquidity_brake", "Drenaje de liquidez neta Fed (informativo)", liq_3m is not None and liq_3m <= -2.0, f"Liquidez neta Fed {liq_3m:+.1f}% a 3M (freno ≤ −2,0%)" if liq_3m is not None else "N/D", True, "macro_brake"),
        _item("capex_cycle_brake", "Freno industrial Cobre/Oro (informativo)", cg_3m is not None and cg_3m <= -4.0, f"Ratio Cobre/Oro {cg_3m:+.1f}% a 3M (freno ≤ −4,0%)" if cg_3m is not None else "N/D", True, "macro_brake"),
    ]
    counted = [c for c in checklist if not c["informative"]]
    triggered = sum(1 for c in counted if c["triggered"])
    brakes_items = [c for c in checklist if c.get("group") == "macro_brake"]
    brakes_active = sum(1 for c in brakes_items if c["triggered"])

    comps = [
        {"key": "breadth", "label": "Amplitud y participación", "weight": 0.70, "score": _f(last["tr_breadth"], 0),
         "reading": f"{pct50:.0f}% sobre SMA50 · {pct200:.0f}% sobre SMA200 · QQQE/QQQ {conc:+.1f}% 3M" if None not in (pct50, pct200, conc) else "N/D"},
        {"key": "vol", "label": "Ruptura de volatilidad", "weight": 0.15, "score": _f(last["tr_vol"], 0),
         "reading": f"VXN {jump:+.0f}% sobre mínimo 20s" if jump is not None else "N/D"},
        {"key": "confirm", "label": "Confirmación de agotamiento", "weight": 0.15, "score": _f(last["tr_confirm"], 0),
         "reading": f"{share:.0f}% de valores con señales de techo confirmadas · media {_f(last['avg_signals'], 1)}/6" if share is not None else "N/D"},
    ]

    actions = {
        "low": (
            "Sin señales de techo de mercado: la amplitud acompaña. Mantener la escalera por activo y no anticipar ventas."
            if triggered == 0
            else f"Puntuación baja con {triggered} señal(es) de deterioro: vigilar, pero no anticipar ventas sin euforia."
        ),
        "moderate": "Primeros signos de fatiga: congelar compras nuevas en fuerza, subir stops chandelier y preparar órdenes de recorte.",
        "high": "Riesgo de techo elevado: se habilita el Recorte 2 sobre el umbral de perfil (puerta macro por Top Risk). Priorizar recortes en los activos más extendidos.",
        "critical": "Techo probable: ejecutar los tramos pendientes de la escalera y ajustar stops; mantener siempre el núcleo del 55%.",
    }
    phase = "correction" if (qd is not None and qd <= -10.0) else "uptrend"
    if phase == "correction":
        text = (
            f"QQQ corrige {qd:.1f}% desde su máximo de 52 semanas: las señales de deterioro describen una fase de corrección, "
            f"no un techo de euforia (Top Risk atenuado ×{_f(last['tr_factor'], 2)}). El foco pasa a la Zona de Recompra y al checklist de suelo de la Sección 1."
        )
    else:
        text = actions[lv["key"]]
        if brakes_active >= 2:
            text += f" Atención: {brakes_active} de 4 frenos macro/crédito activos respaldan cautela adicional."

    w = ctx.iloc[-252 * 5 :]
    w = w[w["top_risk"].notna()]
    pos = list(range(0, len(w), 5))
    if pos and pos[-1] != len(w) - 1:
        pos.append(len(w) - 1)
    q_al = qqq.reindex(w.index)
    series = [
        {
            "date": w.index[i].strftime("%Y-%m-%d"),
            "top_risk": _f(w["top_risk"].iloc[i], 0),
            "breadth": _f(w["pct_above_sma50"].iloc[i], 0),
            "qqq": _f(q_al.iloc[i], 2),
        }
        for i in pos
    ]
    return {
        "score": score,
        "level": lv["key"],
        "level_label": lv["label"],
        "level_tone": lv["tone"],
        "delta_1w": w1,
        "levels": [{"key": x["key"], "label": x["label"], "min": x["min"], "tone": x["tone"]} for x in TOP_RISK_LEVELS],
        "gate_active": bool(float(last["top_risk"]) >= TOP_RISK_GATE),
        "gate_threshold": TOP_RISK_GATE,
        "triggered": triggered,
        "total": len(counted),
        "macro_brakes_active": brakes_active,
        "macro_brakes_total": len(brakes_items),
        "components": comps,
        "checklist": checklist,
        "phase": phase,
        "qqq_dd_pct": qd,
        "heat_peak": _f(last["tr_heat_peak"], 0),
        "relevance_factor": _f(last["tr_factor"], 2),
        "text": text,
        "backtest": backtest_top_risk(ctx, qqq),
        "real_tops_backtest": backtest_real_tops(ctx, qqq, frames=frames),
        "series": series,
        "methodology": (
            "Top Risk = 70% amplitud/participación + 15% ruptura de VXN + 15% confirmación de agotamiento, "
            "condicionado a cercanía a máximos y a calor previo en la cesta (evitando falsos techos al salir de suelos). "
            "La complacencia VXN, la curva VIX/VIX3M y los 4 frenos de crédito/tipos/liquidez/ciclo se muestran como contexto informativo (peso 0%)."
        ),
    }


# ======================================================================
# Payload
# ======================================================================

def _component_reading(key: str, row: pd.Series, bench_label: str | None) -> str:
    if key == "extension":
        d = _f(row["dist_sma200_pct"], 1)
        d50 = _f(row.get("dist_sma50_pct"), 1)
        if d is None:
            return "N/D"
        return f"{d:+.1f}% vs SMA200 · {d50:+.1f}% vs SMA50" if d50 is not None else f"{d:+.1f}% vs SMA200"
    if key == "momentum":
        rw = _f(row.get("rsi14_weekly"), 0)
        roc = _f(row["roc126_pct"], 1)
        parts = []
        if rw is not None:
            parts.append(f"RSI semanal {rw:.0f}")
        if roc is not None:
            parts.append(f"ROC 6M {roc:+.1f}%")
        return " · ".join(parts) if parts else "N/D"
    if key == "parabolic":
        a = _f(row["accel_pct"], 1)
        r3 = _f(row["ret63_pct"], 1)
        d = _f(row["dist_sma200_pct"], 1)
        if a is None:
            return "N/D"
        if d is not None and d < 0:
            return f"3M {r3:+.1f}% · bajo SMA200 (sin parabolicidad alcista)" if r3 is not None else "bajo SMA200"
        return f"3M {r3:+.1f}% · aceleración {a:+.1f} pp vs ritmo anual" if r3 is not None else f"aceleración {a:+.1f} pp"
    if key == "relative":
        rs = _f(row["rs_vs_bench_pct"], 1)
        return f"{rs:+.1f}% vs tendencia frente a {bench_label}" if (rs is not None and bench_label) else "N/D"
    return "Score MacroCompass, ^VXN y concentración QQQE/QQQ"


def _price_levels(frame: pd.DataFrame) -> dict[str, Any]:
    last = frame.iloc[-1]
    sma200 = _f(last["sma200"], 2)
    sma50 = _f(last.get("sma50"), 2)
    hist = frame["dist_sma200_pct"].dropna().iloc[-PERCENTILE_WINDOW:]
    out: dict[str, Any] = {"sma200": sma200, "sma50": sma50, "rebuy": sma200, "trim1": None, "trim2": None, "sell": None}
    if sma200 is None or len(hist) < PERCENTILE_MIN_PERIODS:
        return out
    for key, q in (("trim1", 0.85), ("trim2", 0.92), ("sell", 0.97)):
        dq = float(hist.quantile(q))
        out[key] = _f(sma200 * (1.0 + dq / 100.0), 2)
        out[f"{key}_dist_pct"] = _f(dq, 1)
    return out


def _series_points(frame: pd.DataFrame, years: int = 5, step: int = 5) -> list[dict[str, Any]]:
    w = frame.iloc[-252 * years :]
    w = w[w["price"].notna()]
    if w.empty:
        return []
    keep = np.zeros(len(w), dtype=bool)
    keep[::step] = True
    keep[0] = True
    keep[-1] = True
    lvl_s = w["level"].fillna("") if "level" in w.columns else pd.Series("", index=w.index)
    keep |= (lvl_s != lvl_s.shift(1)).to_numpy(dtype=bool)
    keep |= lvl_s.isin(["trim1", "trim2", "sell", "rebuy"]).to_numpy(dtype=bool)
    pts = []
    for i in np.flatnonzero(keep):
        r = w.iloc[int(i)]
        lvl = r["level"]
        pts.append(
            {
                "date": w.index[int(i)].strftime("%Y-%m-%d"),
                "price": _f(r["price"], 2),
                "sma200": _f(r["sma200"], 2),
                "chandelier_stop": _f(r.get("chandelier_stop"), 2),
                "euphoria": _f(r["euphoria"], 1),
                "level": lvl if isinstance(lvl, str) else None,
            }
        )
    return pts


def _asset_universe(scored: pd.DataFrame) -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = []
    if "px_mag7" in scored.columns and scored["px_mag7"].notna().sum() > 260:
        assets.append({"ticker": "MAG7", "col": "px_mag7", "baskets": ["mag7"], "bench": "QQQ", "semis_ctx": False})
    seen = {"MAG7"}
    for t in (*MAG7_TICKERS, *SEMIS_TICKERS):
        if t in seen:
            continue
        seen.add(t)
        col = f"px_{t.lower()}"
        if col not in scored.columns or scored[col].notna().sum() < 260:
            continue
        baskets = [b for b, members in (("mag7", MAG7_TICKERS), ("semis", SEMIS_TICKERS)) if t in members]
        bench = "QQQ" if (t in MAG7_TICKERS or t in ("SMH", "SOXX")) else "SMH"
        assets.append({"ticker": t, "col": col, "baskets": baskets, "bench": bench, "semis_ctx": "semis" in baskets and "mag7" not in baskets})
    return assets


def build_euphoria_frames(scored: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], list[dict[str, Any]]]:
    """Calcula el contexto y los frames de cada activo disponible (uso interno y tests de causalidad)."""
    ctx = compute_euphoria_context(scored)
    bench_cols = {"QQQ": "price_qqq", "SMH": "price_smh"}
    frames: dict[str, pd.DataFrame] = {}
    universe = _asset_universe(scored)
    for a in universe:
        bench_col = bench_cols.get(a["bench"])
        bench = _col(scored, bench_col) if bench_col else None
        if a["ticker"] in ("QQQ", "SMH") and a["bench"] == a["ticker"]:
            bench = None
        c = ctx["ctx_semis"] if a["semis_ctx"] else ctx["ctx"]
        frames[a["ticker"]] = compute_euphoria_frame(_col(scored, a["col"]), bench, c, ctx["gate"], ticker=a["ticker"])

    # Segunda pasada: Top Risk de mercado como puerta macro adicional (causal) para Recorte 2
    tr = compute_top_risk(scored, frames, ctx)
    gate_ext = (ctx["gate"] | (tr["top_risk"] >= TOP_RISK_GATE).fillna(False)).astype(bool)
    for t, fr in frames.items():
        th_df = fr[["th_watch", "th_trim1", "th_trim2", "th_sell", "ext_min"]]
        lvl, armed_w, hold_r = classify_levels(
            fr["euphoria"],
            fr["dist_sma200_pct"],
            fr["ext200_pct"],
            fr["confirm"],
            gate_ext,
            th_df=th_df,
            top_signals=fr["top_signals"],
            trend_intact_above_sma20=fr.get("trend_intact"),
            in_recovery_wave=fr.get("in_recovery_wave"),
            rebuy_ready=fr.get("rebuy_ready"),
        )
        fr["level"] = lvl
        fr["armed_waiting"] = armed_w
        fr["holding_rocket"] = hold_r
    ctx = pd.concat([ctx.assign(gate_base=ctx["gate"]), tr], axis=1)
    ctx["gate"] = gate_ext
    return ctx, frames, universe


def build_euphoria_payload(scored: pd.DataFrame, years: int = 10) -> dict[str, Any]:
    """Construye el payload completo del módulo de Venta en Euforia y Recompra (Mag7 y Semis)."""
    ctx, frames, universe = build_euphoria_frames(scored)
    as_of = scored.index[-1].strftime("%Y-%m-%d") if len(scored.index) else None
    last_ctx = ctx.iloc[-1] if len(ctx) else None
    effr_s = _col(scored, "effr") if "effr" in scored.columns else None
    macro_s = _col(scored, "growth_macro_score") if "growth_macro_score" in scored.columns else None

    gate_now = bool(last_ctx["gate"]) if last_ctx is not None else False
    gate_base_now = bool(last_ctx["gate_base"]) if last_ctx is not None else False
    top_risk_payload = build_top_risk_payload(scored, ctx, frames=frames)
    ew_now = bool(last_ctx["ew"]) if last_ctx is not None else False
    score_now = _f(last_ctx["score"], 1) if last_ctx is not None else None
    ctx_now = _f(last_ctx["ctx"], 0) if last_ctx is not None else None
    if ctx_now is None:
        ctx_text = "Sin datos suficientes para valorar el contexto de mercado."
    elif ctx_now >= 70:
        ctx_text = "Contexto caliente: Score alto, volatilidad deprimida o liderazgo muy concentrado. Las señales de recorte individual ganan fiabilidad."
    elif ctx_now >= 40:
        ctx_text = "Contexto templado: el mercado no está eufórico en conjunto; los recortes dependen de la extensión y parabolicidad de cada activo."
    else:
        ctx_text = "Contexto frío (miedo / capitulación): no es momento de vender en euforia; el foco pasa a identificar líderes en zona de recompra escalonada."
    if gate_now:
        why = "Score ≥ 76 con Macro caliente en ciclo maduro" if gate_base_now else f"Top Risk de mercado ≥ {TOP_RISK_GATE:.0f}"
        ctx_text += f" Puerta macro activa ({why}): adelanta el Recorte 2 cuando un activo extendido rompe su inercia."

    assets_out: list[dict[str, Any]] = []
    for a in universe:
        t = a["ticker"]
        fr = frames[t]
        valid = fr[fr["price"].notna()]
        if valid.empty:
            continue
        last = valid.iloc[-1]
        e_now = _f(last["euphoria"], 1)
        e_series = valid["euphoria"]
        e_1m = (
            _f(e_now - float(e_series.iloc[-22]), 1)
            if (e_now is not None and len(e_series) >= 22 and np.isfinite(e_series.iloc[-22]))
            else None
        )
        confirm = bool(last["confirm"])
        ext200_now = _f(last.get("ext200_pct"), 1)
        dist200_now = _f(last.get("dist_sma200_pct"), 1)
        lvl_raw = last.get("level")
        lvl_key = str(lvl_raw) if isinstance(lvl_raw, str) else ("hold" if e_now is not None else None)
        armed_now = bool(last.get("armed_waiting", False))
        holding_rocket_now = bool(last.get("holding_rocket", False))
        missing_conf = armed_now

        prof_meta = asset_profile_meta(t)
        th_watch_now = _f(last.get("th_watch"), 1) or prof_meta["watch"]
        th_trim1_now = _f(last.get("th_trim1"), 1) or 75.0
        th_trim2_now = _f(last.get("th_trim2"), 1) or 85.0
        th_sell_now = _f(last.get("th_sell"), 1) or 90.0
        ext_min_now = _f(last.get("ext_min"), 0) or prof_meta["ext_min"]

        lvl = _REBUY_META if lvl_key == "rebuy" else (_LADDER_BY_KEY.get(lvl_key) if lvl_key else None)
        action = lvl["action"] if lvl else "Sin datos suficientes."
        if holding_rocket_now:
            action += (
                f" Impulso vertical intacto sin grietas (Euphoria ≥ {th_trim1_now:.0f} con 0/6 señales y puerta macro inactiva): "
                "dejar correr con stop chandelier ceñido hasta primera pérdida de inercia."
            )
        if missing_conf:
            action += (
                f" Venta táctica ARMADA (alcanzó ≥ {th_sell_now:.0f} en las últimas {ARMED_SELL_WINDOW} sesiones): "
                f"esperar confirmación ≥ {CONFIRM_MIN} de 6 señales de techo antes de vender el +20%."
            )

        bench_label = a["bench"] if t not in ("MAG7",) else "QQQ"
        components = [
            {
                "key": key,
                "label": COMPONENT_LABELS[key],
                "weight": COMPONENT_WEIGHTS[key],
                "score": _f(last[f"c_{key}"], 0),
                "reading": _component_reading(key, last, bench_label),
            }
            for key in ("extension", "momentum", "parabolic", "relative", "context")
        ]

        price = _f(last["price"], 2)
        stop = _f(last["chandelier_stop"], 2)
        hi52 = valid["price"].iloc[-252:].max()
        kpis = {
            "dist_sma200_pct": dist200_now,
            "rsi14": _f(last["rsi14"], 0),
            "rsi14_weekly": _f(last.get("rsi14_weekly"), 0),
            "roc126_pct": _f(last["roc126_pct"], 1),
            "ret63_pct": _f(last["ret63_pct"], 1),
            "rs_vs_bench_pct": _f(last["rs_vs_bench_pct"], 1),
            "benchmark": bench_label,
            "chandelier_stop": stop,
            "stop_dist_pct": _f((stop / price - 1.0) * 100.0, 1) if (stop and price) else None,
            "drawdown_52w_pct": _f((float(last["price"]) / float(hi52) - 1.0) * 100.0, 1) if np.isfinite(hi52) and hi52 > 0 else None,
        }
        levels = _price_levels(valid)
        sig_defs = []
        for key, label in TOP_SIGNALS:
            col = {"sma20": "sig_sma20", "sma50": "sig_sma50", "stop": "sig_stop", "rsi_div": "sig_rsi_div", "peak_rev": "sig_peak_rev", "rel": "sig_rel"}[key]
            sig_defs.append({"key": key, "label": label, "active": bool(last[col])})
        n_sig = int(sum(1 for x in sig_defs if x["active"]))
        confirmation = {
            "confirmed": confirm,
            "armed": armed_now,
            "holding_rocket": holding_rocket_now,
            "count": n_sig,
            "total": len(TOP_SIGNALS),
            "needed": CONFIRM_MIN,
            "signals": sig_defs,
            "below_sma20": bool(last["below_sma20"]),
            "rsi_divergence": bool(last["rsi_divergence"]),
            "below_stop": bool(last.get("below_stop", False)),
            "sma20": _f(last["sma20"], 2),
            "text": (
                f"Confirmación de agotamiento ({n_sig} de {len(TOP_SIGNALS)} señales): el impulso empieza a fallar."
                if confirm
                else (
                    f"Venta táctica ARMADA ({n_sig} de {len(TOP_SIGNALS)} señales; dispara con ≥ {CONFIRM_MIN}): vigilar pérdida de soportes."
                    if armed_now
                    else f"Sin confirmación de techo ({n_sig} de {len(TOP_SIGNALS)} señales; se requieren {CONFIRM_MIN}): el impulso sigue intacto."
                )
            ),
        }
        assets_out.append(
            {
                "ticker": t,
                "name": ASSET_NAMES.get(t, t),
                "baskets": a["baskets"],
                "asset_profile": {
                    "key": prof_meta["key"],
                    "label": prof_meta["label"],
                    "thresholds": {
                        "watch": th_watch_now,
                        "trim1": th_trim1_now,
                        "trim2": th_trim2_now,
                        "sell": th_sell_now,
                        "ext_min": ext_min_now,
                    },
                },
                "price": price,
                "euphoria_score": e_now,
                "euphoria_1m_delta": e_1m,
                "level": lvl_key,
                "level_label": lvl["label"] if lvl else "N/D",
                "level_tone": lvl["tone"] if lvl else "slate",
                "missing_confirmation": missing_conf,
                "armed": armed_now,
                "holding_rocket": holding_rocket_now,
                "action": action,
                "components": components,
                "kpis": kpis,
                "price_levels": levels,
                "confirmation": confirmation,
                "backtest": backtest_thresholds(valid, years=years),
                "strategy_comparison": compare_ladder_vs_hold(valid, macro_score=macro_s, effr=effr_s, years=years),
                "series": _series_points(valid),
            }
        )

    # Resumen (mantiene claves de LADDER + cuenta de rebuy)
    counts: dict[str, int] = {lv["key"]: 0 for lv in LADDER}
    counts["rebuy"] = 0
    for x in assets_out:
        if x["level"] in counts:
            counts[x["level"]] += 1

    scored_assets = [x for x in assets_out if x["euphoria_score"] is not None]
    top = sorted(scored_assets, key=lambda x: x["euphoria_score"], reverse=True)[:3]
    most_oversold = sorted(scored_assets, key=lambda x: x["euphoria_score"])[:3]
    in_trim = [x for x in assets_out if x["level"] in ("trim1", "trim2", "sell")]
    in_rebuy = [x for x in assets_out if x["level"] == "rebuy"]
    in_armed = [x for x in assets_out if x.get("armed")]

    if not assets_out:
        headline = "Sin datos de precios para Mag7 y semiconductores."
    elif in_trim:
        names = ", ".join(x["ticker"] for x in sorted(in_trim, key=lambda x: -(x["euphoria_score"] or 0))[:5])
        headline = (
            f"{len(in_trim)} de {len(assets_out)} activos en zona de recorte ({names}): ejecutar la escalera conservadora "
            "(10% / 15% / 20%) y mantener siempre el núcleo del 55%."
        )
    elif counts["watch"]:
        names = ", ".join(x["ticker"] for x in assets_out if x["level"] == "watch")
        headline = f"Ningún activo en recorte todavía; {counts['watch']} en vigilancia ({names}): congelar compras nuevas y subir stops."
    elif in_rebuy:
        names = ", ".join(x["ticker"] for x in sorted(in_rebuy, key=lambda x: x["euphoria_score"] or 99)[:5])
        headline = (
            f"Sin euforia: {len(in_rebuy)} de {len(assets_out)} activos en Zona de Recompra ({names}). "
            "No toca vender; preparar recompra/acumulación escalonada conforme se confirme suelo en la Sección 1."
        )
    else:
        headline = "Ningún activo muestra euforia ni castigo extremo: mantener posiciones núcleo sin sobreoperar."

    baskets = {}
    for b, label, members in (("mag7", "Magnificent 7", MAG7_TICKERS), ("semis", "Semiconductores", SEMIS_TICKERS)):
        vals = [x["euphoria_score"] for x in assets_out if b in x["baskets"] and x["ticker"] != "MAG7" and x["euphoria_score"] is not None]
        baskets[b] = {
            "label": label,
            "tickers": list(members),
            "avg_euphoria": _f(np.mean(vals), 1) if vals else None,
            "max_euphoria": _f(np.max(vals), 1) if vals else None,
        }

    return {
        "as_of_date": as_of,
        "profile": "conservadora",
        "profile_label": "Escalera conservadora (10% / 15% / 20% · núcleo ≥ 55%)",
        "ladder": LADDER,
        "core_pct": CORE_PCT,
        "component_weights": COMPONENT_WEIGHTS,
        "macro_context": {
            "growth_macro_score": score_now,
            "vxn": _f(last_ctx["vxn"], 1) if last_ctx is not None else None,
            "qqqe_qqq_roc_3m_pct": _f(last_ctx["conc"], 1) if last_ctx is not None else None,
            "tech_alert_active": ew_now,
            "gate_active": gate_now,
            "gate_base_active": gate_base_now,
            "top_risk_gate_active": bool(top_risk_payload and top_risk_payload["gate_active"]),
            "context_score": ctx_now,
            "text": ctx_text,
        },
        "baskets": baskets,
        "top_risk": top_risk_payload,
        "summary": {
            "counts": counts,
            "trim_count": len(in_trim),
            "armed_count": len(in_armed),
            "rebuy_count": len(in_rebuy),
            "top": [{"ticker": x["ticker"], "euphoria_score": x["euphoria_score"], "level_label": x["level_label"]} for x in top],
            "most_oversold": [
                {"ticker": x["ticker"], "euphoria_score": x["euphoria_score"], "dist_sma200_pct": x["kpis"]["dist_sma200_pct"]}
                for x in most_oversold
            ],
            "headline": headline,
            "top_risk_score": top_risk_payload["score"] if top_risk_payload else None,
            "top_risk_level": top_risk_payload["level_label"] if top_risk_payload else None,
        },
        "assets": assets_out,
        "disclaimer": "Herramienta informativa y educativa; no constituye asesoramiento financiero ni recomendación personalizada.",
    }

