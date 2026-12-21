"""Motor de scoring V2 (0-100 / escala BofA 0-10), Sub-Scores Macro vs Mercado,
Alerta Temprana Tech, Playbook y Backtest de 10 años.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from app.config import load_weights_config
from app.insights import (
    build_asset_allocation_biases,
    build_global_context,
    build_macro_quadrant,
    build_signal_score_disclaimer,
    build_tactical_radar,
    compute_forward_max_drawdown,
    compute_historical_analog,
    compute_recent_shifts,
    enrich_modules_with_deltas_and_freshness,
    extract_backtest_episodes,
)


def piecewise_score(
    series: pd.Series,
    xp: list[float],
    fp: list[float],
) -> pd.Series:
    """Interpolación lineal por tramos en [0, 100] que preserva NaNs de forma exacta."""
    s = pd.to_numeric(series, errors="coerce").astype(float)
    arr = s.to_numpy(dtype=float)
    out = np.full(arr.shape, np.nan, dtype=float)
    valid = ~np.isnan(arr)
    if valid.any():
        out[valid] = np.interp(arr[valid], xp, fp)
    return pd.Series(np.clip(out, 0.0, 100.0), index=s.index, dtype=float)


def _weighted_blend(components: list[tuple[pd.Series, float]]) -> pd.Series:
    """Combina múltiples sub-scores en [0, 100] renormalizando pesos cuando hay NaNs."""
    index = components[0][0].index
    num = pd.Series(0.0, index=index, dtype=float)
    den = pd.Series(0.0, index=index, dtype=float)
    for series, weight in components:
        valid = series.notna()
        num = num + series.fillna(0.0) * weight * valid.astype(float)
        den = den + weight * valid.astype(float)
    out = np.where(den > 0.0, num / den, np.nan)
    return pd.Series(np.clip(out, 0.0, 100.0), index=index, dtype=float)


def _col_or_nan(df: pd.DataFrame, col: str) -> pd.Series:
    """Devuelve la columna float o una serie de NaNs alineada si no existe."""
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").astype(float)
    return pd.Series(np.nan, index=df.index, dtype=float, name=col)


DEFAULT_V4_ALERT_PARAMS: dict[str, float | int | bool] = {
    "cap_max": 25.0,
    "cap_panic_ceil": 34.0,
    "cap_mkt_panic": 18.0,
    "cap_vxn_panic": 32.0,
    "cap_vt_panic": 1.05,
    "cap_vt_calm": 0.95,
    "cap_arm_window": 25,
    "cap_turn_ceil": 42.0,
    "sc_bounce_min": 2.5,
    "mkt_bounce_min": 4.0,
    "stag_sma20_days": 2,
    "stag_vt_max": 0.98,
    "cap_fresh_dd25_min": -7.5,
    "bear_exhaustion_dd252_min": -22.0,
    "bear_exhaustion_score_max": 46.0,
    "bear_exhaustion_mkt_max": 22.0,
    "bear_exhaustion_turn_ceil": 48.0,
    "bear_exhaustion_pol_max_bp": 25.0,
    "bear_exhaustion_t5yie_max": 2.30,
    "bear_exh_macro_ease_pts": 2.0,
    "bear_exh_mkt_bounce_min": 6.0,
    "hike_wall_pol_bp": 50.0,
    "hike_wall_pce_min": 2.8,
    "hike_wall_rebound_mkt_min20": 15.0,
    "hike_wall_rebound_mkt_bounce": 12.0,
    "hike_wall_rebound_vt_max": 0.98,
    "deep_gen_score_max": 18.0,
    "deep_gen_dd252_min": -28.0,
    "deep_gen_nlr_min": -5.0,
    "tac_score_max": 48.0,
    "tac_mkt_max": 62.0,
    "tac_dd15_min": -8.5,
    "tac_dd_now": -3.5,
    "tac_vxn_panic": 25.0,
    "tac_vt_panic": 1.00,
    "tac_vt_calm": 0.95,
    "tac_sma200_floor_pct": 0.01,
    "tac_red_cooldown_only": True,
    "tac_macro_drag_score_max": 60.0,
    "tac_macro_drag_mkt_min10": 34.0,
    "tac_macro_drag_mkt_max": 52.0,
    "tac_macro_drag_dd15_min": -9.5,
    "tac_macro_drag_dd_now": -2.5,
    "tac_macro_drag_vxn_panic": 24.5,
    "tac_macro_drag_vt_panic": 0.98,
    "euph_min": 76.0,
    "red_arm_days": 2,
    "red_arm_window": 30,
    "red_macro_hot_arm_min": 80.0,
    "red_macro_hot_sc_min": 73.0,
    "post_cap_grace_days": 63,
    "red_floor": 68.0,
    "red_floor_sma50": 65.0,
    "red_floor_sma50_macro_min": 75.0,
    "red_dd_floor": -6.5,
    "red_no_crash_dd5": -5.0,
    "red_max_ret1d": 1.5,
    "red_sc_drop": 3.0,
    "red_sc_diff5": -1.5,
    "red_macro_crack_mkt_diff5": -5.0,
    "red_macro_crack_mkt_drop": 10.0,
    "red_s20_days": 3,
    "red_sma10_hot_macro_min": 78.0,
    "red_fast2d_macro_min": 78.0,
    "red_fast2d_sc_diff5": -4.0,
    "red_fast2d_min_cracks": 2,
    "red_require_sma20_falling": True,
    "red_require_structural_crack": True,
    "amber_min": 70.0,
    "amber_persist": 2,
    "amber_qd_min": 11.0,
    "amber_p1_qd_min": 11.5,
    "amber_frag_qd_min": 14.0,
    "amber_stall_sc_min": 74.0,
    "amber_stall_mkt_min": 68.0,
    "amber_mkt_min": 70.0,
    "amber_vxn_lift": 1.15,
    "amber_dd_floor": -7.0,
    "amber_blowoff_qd_min": 19.0,
    "amber_blowoff_sc_min": 74.0,
    "amber_blowoff_mkt_min": 73.0,
    "amber_blowoff_euph_mkt_min": 80.0,
    "amber_triple_sc_min": 75.0,
    "amber_triple_mkt_cracks": 2,
}

BETA_DD_BY_TICKER: dict[str, float] = {"SPY": 0.78, "QQQ": 1.00, "SMH": 1.35}
CONSERVATIVE_TICKER_SIGNAL_MAP: dict[str, tuple[str, float]] = {
    "QQQ": ("QQQ", 1.00),
    "SPY": ("SPY", 0.78),
    "SMH": ("QQQ", 1.00),
}


def classify_bofa_sentiment(
    score: float | None,
    cap_max: float = 25.0,
    euph_min: float = 76.0,
) -> dict[str, str]:
    """Clasifica un score 0-100 en una etiqueta de sentimiento estilo Table 1."""
    if score is None or math.isnan(score):
        return {"key": "nd", "label": "N/D", "tone": "slate"}
    if score < cap_max:
        return {"key": "capitulacion", "label": "Capitulación", "tone": "green"}
    if score < 40.0:
        return {"key": "bajista", "label": "Bajista", "tone": "teal"}
    if score < 65.0:
        return {"key": "neutral", "label": "Neutral", "tone": "slate"}
    if score < euph_min:
        return {"key": "alcista", "label": "Alcista", "tone": "amber"}
    return {"key": "euforia", "label": "Euforia", "tone": "red"}


_MODULE_SENTIMENT_LABELS: dict[str, tuple[str, str, str, str, str]] = {
    "liquidity": (
        "Inyección / Soporte",
        "Holgada",
        "Neutral",
        "Tensión / Drenaje",
        "Drenaje Severo",
    ),
    "real_rates": (
        "Alivio Monetario",
        "Acomodaticio",
        "Neutral",
        "Restrictivo",
        "Choque Restrictivo",
    ),
    "economic_growth": (
        "Contracción",
        "Desaceleración",
        "Neutral",
        "Sobrecalentado",
        "Recalentamiento",
    ),
    "inflation": (
        "Desinflación",
        "Moderándose",
        "Neutral",
        "Presión Alta",
        "Sobrecalentada",
    ),
    "price_of_risk": (
        "Pánico Crediticio",
        "Estrés Crediticio",
        "Normal",
        "Spreads Estrechos",
        "Complacencia",
    ),
    "macro": (
        "Soporte / Estrés",
        "Favorable / Miedo",
        "Neutral",
        "Presión / Calor",
        "Riesgo Techo",
    ),
    "tech_extension": (
        "Capitulación",
        "Bajista",
        "Neutral",
        "Calentamiento",
        "Euforia",
    ),
    "market_breadth": (
        "Capitulación",
        "Bajista",
        "Neutral",
        "Calentamiento",
        "Euforia",
    ),
    "volatility": (
        "Capitulación",
        "Bajista",
        "Neutral",
        "Calentamiento",
        "Euforia",
    ),
    "cyclicals_defensives": (
        "Capitulación",
        "Bajista",
        "Neutral",
        "Calentamiento",
        "Euforia",
    ),
}


def classify_module_sentiment(
    mod_id: str,
    score: float | None,
    cap_max: float = 25.0,
    euph_min: float = 76.0,
) -> dict[str, str]:
    """Clasifica un score 0-100 con etiquetas fieles al dominio de cada módulo (nunca 'Alcista' en Macro)."""
    if score is None or math.isnan(score):
        return {"key": "nd", "label": "N/D", "tone": "slate"}
    labels = _MODULE_SENTIMENT_LABELS.get(mod_id)
    if labels is None:
        return classify_bofa_sentiment(score, cap_max=cap_max, euph_min=euph_min)
    if score < cap_max:
        return {"key": "capitulacion", "label": labels[0], "tone": "green"}
    if score < 40.0:
        return {"key": "bajista", "label": labels[1], "tone": "teal"}
    if score < 65.0:
        return {"key": "neutral", "label": labels[2], "tone": "slate"}
    if score < euph_min:
        return {"key": "calentamiento", "label": labels[3], "tone": "amber"}
    return {"key": "euforia", "label": labels[4], "tone": "red"}


def compute_ticker_signals(
    scored: pd.DataFrame,
    ticker: str = "QQQ",
    config: dict[str, Any] | None = None,
    force_own_price: bool = False,
    assert_invariants: bool = False,
) -> dict[str, Any]:
    """Calcula las señales causales V4 (Verde dual / Rojo / Ámbar) con jerarquía estricta Red > Amber > Green.

    Política conservadora C6 por defecto:
    - QQQ -> referencia QQQ (beta_dd=1.00)
    - SPY -> referencia SPY (beta_dd=0.78)
    - SMH -> anclado conservadoramente a QQQ (beta_dd=1.00)
    """
    cfg = config or load_weights_config()
    p = dict(DEFAULT_V4_ALERT_PARAMS)
    alerts_v4_cfg = cfg.get("alerts_v4") or {}
    for k, v in alerts_v4_cfg.items():
        if k in p and v is not None:
            p[k] = v
    zone_cfg = cfg.get("zone_thresholds") or {}
    if "cap_max" not in alerts_v4_cfg and "capitulation_max" in zone_cfg:
        p["cap_max"] = float(zone_cfg["capitulation_max"])
    if "euph_min" not in alerts_v4_cfg and "euphoria_min" in zone_cfg:
        p["euph_min"] = float(zone_cfg["euphoria_min"])

    ticker_u = str(ticker or "QQQ").strip().upper()
    if force_own_price:
        ref_ticker = ticker_u
        beta_dd = float(BETA_DD_BY_TICKER.get(ticker_u, 1.0))
    else:
        ref_ticker, beta_dd = CONSERVATIVE_TICKER_SIGNAL_MAP.get(
            ticker_u,
            (ticker_u, float(BETA_DD_BY_TICKER.get(ticker_u, 1.0))),
        )

    price_col = f"price_{ref_ticker.lower()}"
    if price_col not in scored.columns or scored[price_col].dropna().empty:
        own_col = f"price_{ticker_u.lower()}"
        if own_col in scored.columns and not scored[own_col].dropna().empty:
            ref_ticker = ticker_u
            beta_dd = float(BETA_DD_BY_TICKER.get(ticker_u, 1.0))
            price_col = own_col
        elif "price_qqq" in scored.columns:
            ref_ticker = "QQQ"
            beta_dd = 1.0
            price_col = "price_qqq"

    px = _col_or_nan(scored, price_col)
    sc = _col_or_nan(scored, "growth_macro_score")
    sc_u = _col_or_nan(scored, "growth_macro_score_unclipped").combine_first(sc)
    mac = _col_or_nan(scored, "macro_subscore")
    mkt = _col_or_nan(scored, "market_subscore")

    sma10 = px.rolling(10, min_periods=5).mean()
    sma15 = px.rolling(15, min_periods=10).mean()
    sma20 = px.rolling(20, min_periods=15).mean()
    sma50 = px.rolling(50, min_periods=30).mean()
    sma200 = px.rolling(200, min_periods=120).mean()
    # Drawdown en 5 sesiones completas [t-5..t] (rolling(6), consistente con diff(5)/shift(5))
    dd5 = (px / px.rolling(6, min_periods=3).max().replace(0.0, np.nan) - 1.0) * 100.0
    dd25 = (px / px.rolling(25, min_periods=10).max().replace(0.0, np.nan) - 1.0) * 100.0
    dd63 = (px / px.rolling(63, min_periods=15).max().replace(0.0, np.nan) - 1.0) * 100.0
    dd252 = (px / px.rolling(252, min_periods=63).max().replace(0.0, np.nan) - 1.0) * 100.0

    vxn = _col_or_nan(scored, "vxn")
    vt = _col_or_nan(scored, "vix_term_ratio")
    pce_yoy = _col_or_nan(scored, "core_pce_yoy_pct")
    pce_3m = _col_or_nan(scored, "core_pce_3m_ann_pct")
    t5yie_s = _col_or_nan(scored, "t5yie")
    nlr_s = _col_or_nan(scored, "net_liq_roc_3m_pct")
    pol_bp = _col_or_nan(scored, "policy_spread_bp")
    dfii10_1m = _col_or_nan(scored, "dfii10_chg_1m_bp")
    hawkish_stag = (pce_yoy.notna() & (pce_yoy >= 3.2) & pol_bp.notna() & (pol_bp >= 40.0)).fillna(False)

    cap_max = float(p["cap_max"])
    euph_min = float(p["euph_min"])
    grace_days = int(p["post_cap_grace_days"])
    mature_63d = ~(sc.rolling(grace_days, min_periods=1).min() < (cap_max - 3.0)).fillna(False)

    deep_gen_washout = (
        (sc.rolling(20, min_periods=1).min() < float(p["deep_gen_score_max"]))
        & (dd252.rolling(20, min_periods=1).min() <= float(p["deep_gen_dd252_min"]) * beta_dd)
        & (nlr_s.isna() | (nlr_s > float(p["deep_gen_nlr_min"])))
    ).fillna(False)
    hike_wall = (
        pol_bp.notna()
        & (pol_bp >= float(p["hike_wall_pol_bp"]))
        & pce_yoy.notna()
        & (pce_yoy >= float(p["hike_wall_pce_min"]))
        & sma200.notna()
        & (px < sma200)
        & (~deep_gen_washout)
    ).fillna(False)

    # 1A. Green — Capitulación Estructural Confirmada (+ Agotamiento Bajista Inflacionario 100% Macro Puro)
    cap_arm_win = int(p["cap_arm_window"])
    cap_armed_panic = (
        (sc.rolling(cap_arm_win, min_periods=1).min() < cap_max)
        | (
            (sc.rolling(20, min_periods=1).min() < float(p["cap_panic_ceil"]))
            & (mkt.rolling(20, min_periods=1).min() < float(p["cap_mkt_panic"]))
            & (
                (vxn.rolling(20, min_periods=1).max() >= float(p["cap_vxn_panic"]))
                | (vt.rolling(20, min_periods=1).max() >= float(p["cap_vt_panic"]))
            )
        )
    ).fillna(False)

    disinflating = (
        (pce_3m.notna() & pce_yoy.notna() & (pce_3m < pce_yoy))
        | (t5yie_s.notna() & (t5yie_s <= float(p["bear_exhaustion_t5yie_max"])))
    ).fillna(False)
    pol_easing = (
        (pol_bp.notna() & (pol_bp < float(p["bear_exhaustion_pol_max_bp"])))
        | (
            pol_bp.notna()
            & (pol_bp <= pol_bp.rolling(63, min_periods=20).max() - 35.0)
            & (pol_bp < 45.0)
        )
    ).fillna(False)
    bear_exhaustion_armed = (
        (dd252.rolling(15, min_periods=1).min() <= float(p["bear_exhaustion_dd252_min"]) * beta_dd)
        & sma200.notna()
        & (px < sma200)
        & (sc.rolling(15, min_periods=1).min() <= float(p["bear_exhaustion_score_max"]))
        & (mkt.rolling(15, min_periods=1).min() <= float(p["bear_exhaustion_mkt_max"]))
        & pol_easing
        & (disinflating | (dfii10_1m.notna() & (dfii10_1m < 0.0)))
    ).fillna(False)
    cap_armed = (cap_armed_panic | bear_exhaustion_armed).fillna(False)

    vt_calm = (vt <= vt.rolling(15, min_periods=1).max() - 0.05) | (vt <= float(p["cap_vt_calm"]))
    stag_bear = hawkish_stag & sma200.notna() & (px < sma200)
    stag_d = int(p["stag_sma20_days"])
    stag_vt_max = float(p["stag_vt_max"])
    turn_ok = pd.Series(
        np.where(
            stag_bear,
            ((px > sma20).fillna(False).rolling(stag_d).sum() >= stag_d) & (vt <= stag_vt_max),
            (px > sma15) & vt_calm,
        ),
        index=scored.index,
        dtype=bool,
    )
    fresh_pullback_ok = (
        dd25.isna()
        | (dd25.rolling(15, min_periods=1).min() <= float(p["cap_fresh_dd25_min"]) * beta_dd)
    ).fillna(True)

    # Rebote medido también sobre el score ExpZ sin clipear (evita bloqueo en suelo 0.0 tipo abr-2020)
    sc_min15 = sc.rolling(15, min_periods=1).min()
    sc_u_min15 = sc_u.rolling(15, min_periods=1).min()
    sc_bounce_eff = np.maximum(sc - sc_min15, sc_u - sc_u_min15)
    sc_ma3 = sc.rolling(3, min_periods=1).mean()
    sc_u_ma3 = sc_u.rolling(3, min_periods=1).mean()
    above_ma3_eff = ((sc >= sc_ma3) | (sc_u >= sc_u_ma3)).fillna(False)
    mkt_min15 = mkt.rolling(15, min_periods=1).min()
    cap_turn_ceil_eff = pd.Series(
        np.where(
            bear_exhaustion_armed,
            float(p.get("bear_exhaustion_turn_ceil", 48.0)),
            float(p["cap_turn_ceil"]),
        ),
        index=scored.index,
        dtype=float,
    )
    cap_score_window_ok = (
        (sc < cap_turn_ceil_eff)
        & (sc <= float(p["tac_score_max"]))
    ).fillna(False)
    bounce_std_ok = (
        (sc_bounce_eff >= float(p["sc_bounce_min"]))
        & above_ma3_eff
        & (mkt >= mkt_min15 + float(p["mkt_bounce_min"]))
    ).fillna(False)
    # W4 B1: en agotamiento bajista con Macro enfriándose (desinflación), un rebote fuerte de Mercado confirma giro sin retardo aritmético
    macro_easing_15d = (
        mac <= mac.rolling(15, min_periods=1).max() - float(p.get("bear_exh_macro_ease_pts", 2.0))
    ).fillna(False)
    mkt_bounce_strong = (
        (mkt >= mkt_min15 + float(p.get("bear_exh_mkt_bounce_min", 6.0)))
        & (mkt >= mkt.rolling(3, min_periods=1).mean())
    ).fillna(False)
    bounce_ok = (bounce_std_ok | (bear_exhaustion_armed & macro_easing_15d & mkt_bounce_strong)).fillna(False)
    cap_raw = (
        cap_armed
        & fresh_pullback_ok
        & (~hike_wall)
        & cap_score_window_ok
        & bounce_ok
        & turn_ok
    ).fillna(False)

    # Columnas compartidas de grietas estructurales (semis, crédito, amplitud, macro)
    qd = _col_or_nan(scored, "qqq_dist_sma200_pct")
    nlr = _col_or_nan(scored, "net_liq_roc_3m_pct")
    dmx = _col_or_nan(scored, "dfii10_max_shock_bp")
    divf = (
        scored["breadth_bearish_divergence"].fillna(False)
        if "breadth_bearish_divergence" in scored.columns
        else pd.Series(False, index=scored.index, dtype=bool)
    )
    qnh = (
        scored["qqq_near_3m_high"].fillna(False).astype(bool)
        if "qqq_near_3m_high" in scored.columns
        else pd.Series(False, index=scored.index, dtype=bool)
    )
    p20 = _col_or_nan(scored, "pct_sectors_above_sma20")
    iwf = _col_or_nan(scored, "iwf_iwd_2y_minmax")
    sq_r = _col_or_nan(scored, "smh_qqq_ratio")
    sq_s50 = _col_or_nan(scored, "smh_qqq_sma50")
    sq_1m = _col_or_nan(scored, "smh_qqq_roc_1m_pct")
    qe_r = _col_or_nan(scored, "qqqe_qqq_ratio")
    qe_s200 = _col_or_nan(scored, "qqqe_qqq_sma200")
    qe_1m = _col_or_nan(scored, "qqqe_qqq_roc_1m_pct")
    ccc_jump = _col_or_nan(scored, "ccc_vs_20d_min_bp")
    hy_jump = _col_or_nan(scored, "hy_vs_20d_min_bp")

    # 2. Red — Euforia Confirmada (distribución con confirmación de tendencia y grieta estructural)
    red_arm_days = int(p["red_arm_days"])
    red_arm_win = int(p["red_arm_window"])
    red_macro_hot_arm_min = float(p.get("red_macro_hot_arm_min", 80.0))
    red_macro_hot_sc_min = float(p.get("red_macro_hot_sc_min", 73.0))
    red_s20_days = int(p["red_s20_days"])
    red_floor = float(p["red_floor"])
    red_floor_sma50 = float(p.get("red_floor_sma50", red_floor))
    red_floor_sma50_macro_min = float(p.get("red_floor_sma50_macro_min", 75.0))
    red_no_crash_dd5 = float(p.get("red_no_crash_dd5", -5.0))
    red_max_ret1d = float(p.get("red_max_ret1d", 1.5))
    red_sma10_hot_macro_min = float(p.get("red_sma10_hot_macro_min", 78.0))
    red_fast2d_macro_min = float(p.get("red_fast2d_macro_min", 78.0))
    red_fast2d_sc_diff5 = float(p.get("red_fast2d_sc_diff5", -4.0))
    red_fast2d_min_cracks = int(p.get("red_fast2d_min_cracks", 2))
    red_macro_crack_mkt_diff5 = float(p.get("red_macro_crack_mkt_diff5", -5.0))
    red_macro_crack_mkt_drop = float(p.get("red_macro_crack_mkt_drop", 10.0))
    req_sma20_fall = bool(p.get("red_require_sma20_falling", True))
    req_struct_crack = bool(p.get("red_require_structural_crack", True))

    # Armado estricto de 2+ sesiones (elimina falsos picos de 1 día como jul-2023) o
    # sobrecalentamiento macro extremo (mac >= 80 & sc >= 73 durante 2+ sesiones)
    std_arm_2d = (sc >= euph_min).fillna(False).rolling(red_arm_win, min_periods=1).sum() >= red_arm_days
    mac_hot_arm_2d = (
        ((mac >= red_macro_hot_arm_min) & (sc >= red_macro_hot_sc_min))
        .fillna(False)
        .rolling(red_arm_win, min_periods=1)
        .sum()
        >= red_arm_days
    )
    euph_armed = mature_63d & (std_arm_2d | mac_hot_arm_2d)

    c_red_semis = (sq_r.notna() & sq_s50.notna() & (sq_r < sq_s50) & sq_1m.notna() & (sq_1m <= -2.0)).fillna(False)
    c_red_credit = ((ccc_jump.notna() & (ccc_jump >= 40.0)) | (hy_jump.notna() & (hy_jump >= 20.0))).fillna(False)
    c_red_bdiv = (
        divf
        | (qe_r.notna() & qe_s200.notna() & (qe_r < qe_s200) & qe_1m.notna() & (qe_1m <= -1.5))
    ).fillna(False)
    c_red_macro = (
        (nlr.notna() & (nlr <= -2.2))
        | (dmx.notna() & (dmx >= 30.0))
        | (pol_bp.notna() & (pol_bp >= 40.0) & pce_yoy.notna() & (pce_yoy >= 2.8))
    ).fillna(False)
    struct_cracks_5d = (
        c_red_semis.rolling(5, min_periods=1).max().fillna(0).astype(int)
        + c_red_credit.rolling(5, min_periods=1).max().fillna(0).astype(int)
        + c_red_bdiv.rolling(5, min_periods=1).max().fillna(0).astype(int)
        + c_red_macro.rolling(5, min_periods=1).max().fillna(0).astype(int)
    )
    has_crack_data = (
        sq_r.notna() | ccc_jump.notna() | hy_jump.notna() | qe_r.notna() | nlr.notna() | dmx.notna() | pol_bp.notna()
    )
    crack_gate_ok = (
        ((~has_crack_data) | (struct_cracks_5d >= 1))
        if req_struct_crack
        else pd.Series(True, index=scored.index, dtype=bool)
    )

    px_below_s20_2d = (px < sma20).fillna(False).rolling(2).sum() >= 2
    px_below_s20_streak = (px < sma20).fillna(False).rolling(red_s20_days).sum() >= red_s20_days
    px_below_s50 = (px < sma50).fillna(False)
    sma10_falling = (sma10 <= sma10.shift(5)).fillna(False)
    if req_sma20_fall:
        # Bajo macro restrictiva (>=78), SMA10 girando a la baja evita el retardo de 5 sesiones de SMA20
        sma20_falling = (sma20 <= sma20.shift(5)).fillna(False)
        red_px_break = (
            (px_below_s20_streak & sma10_falling & (mac >= red_sma10_hot_macro_min).fillna(False))
            | (px_below_s20_streak & sma20_falling)
            | px_below_s50
        )
    else:
        red_px_break = px_below_s20_streak | px_below_s50

    red_score_ok = (sc >= red_floor) | (
        (sc >= red_floor_sma50) & px_below_s50 & (mac >= red_floor_sma50_macro_min).fillna(False)
    )
    # Giro bajista: caída del Composite O divergencia Macro al rojo vivo (>=80) + ruptura de Mercado (-10 pts, <SMA50)
    std_rollover = (sc.diff(5) <= float(p["red_sc_diff5"])) & (
        (sc.rolling(25, min_periods=1).max() - sc) >= float(p["red_sc_drop"])
    )
    mac_crack_rollover = (
        (mac >= red_macro_hot_arm_min)
        & (mkt.diff(5) <= red_macro_crack_mkt_diff5)
        & ((mkt.rolling(25, min_periods=1).max() - mkt) >= red_macro_crack_mkt_drop)
        & px_below_s50
    )
    red_rollover_ok = std_rollover | mac_crack_rollover

    ret1d = px.pct_change(1, fill_method=None) * 100.0
    red_no_flash_crash = dd5.isna() | (dd5 >= red_no_crash_dd5 * beta_dd)
    red_no_bounce_day = ret1d.isna() | (ret1d <= red_max_ret1d * beta_dd)
    red_std = (
        euph_armed
        & (dd63 >= float(p["red_dd_floor"]) * beta_dd)
        & red_no_flash_crash
        & red_no_bounce_day
        & (px >= (1.0 - 0.02 * beta_dd) * sma200)
        & red_score_ok
        & red_rollover_ok
        & red_px_break
        & crack_gate_ok
    ).fillna(False)
    # W4 S2: bajo sobrecalentamiento macro extremo (>=78), caída rápida (diff5 <= -4) y >=2 grietas, bastan 2 cierres < SMA20
    red_fast2d = (
        euph_armed
        & (dd63 >= float(p["red_dd_floor"]) * beta_dd)
        & red_no_flash_crash
        & red_no_bounce_day
        & (px >= (1.0 - 0.02 * beta_dd) * sma200)
        & (sc >= red_floor)
        & (sc.diff(5) <= red_fast2d_sc_diff5)
        & ((sc.rolling(25, min_periods=1).max() - sc) >= float(p["red_sc_drop"]))
        & px_below_s20_2d
        & sma10_falling
        & (mac >= red_fast2d_macro_min).fillna(False)
        & (struct_cracks_5d >= red_fast2d_min_cracks)
    ).fillna(False)
    red_raw = (red_std | red_fast2d).fillna(False)

    # 1B. Green — Lavado Táctico en V (W4 B2: cooldown solo tras techo Rojo confirmado + rama desacoplada de Macro alta)
    tac_floor = float(p["tac_sma200_floor_pct"])
    tac_no_recent_top = (
        ~(red_raw.rolling(63, min_periods=1).max() > 0).fillna(False)
        if bool(p.get("tac_red_cooldown_only", True))
        else (
            (~(sc.rolling(63, min_periods=1).max() >= euph_min).fillna(False))
            & (~(red_raw.rolling(63, min_periods=1).max() > 0).fillna(False))
        )
    )
    tac_std_gate = (
        (sc <= float(p["tac_score_max"]))
        & (mkt <= float(p["tac_mkt_max"]))
        & (dd63.rolling(15, min_periods=1).min() <= float(p["tac_dd15_min"]) * beta_dd)
        & (dd63 <= float(p["tac_dd_now"]) * beta_dd)
        & (
            (vxn.rolling(15, min_periods=1).max() >= float(p["tac_vxn_panic"]))
            | (vt.rolling(15, min_periods=1).max() >= float(p["tac_vt_panic"]))
        )
    )
    tac_macro_drag_gate = (
        (sc <= float(p.get("tac_macro_drag_score_max", 60.0)))
        & (mkt.rolling(10, min_periods=1).min() <= float(p.get("tac_macro_drag_mkt_min10", 34.0)))
        & (mkt <= float(p.get("tac_macro_drag_mkt_max", 52.0)))
        & (dd63.rolling(15, min_periods=1).min() <= float(p.get("tac_macro_drag_dd15_min", -9.5)) * beta_dd)
        & (dd63 <= float(p.get("tac_macro_drag_dd_now", -2.5)) * beta_dd)
        & (
            (vxn.rolling(15, min_periods=1).max() >= float(p.get("tac_macro_drag_vxn_panic", 24.5)))
            | (vt.rolling(15, min_periods=1).max() >= float(p.get("tac_macro_drag_vt_panic", 0.98)))
        )
    )
    tac_raw = (
        (tac_std_gate | tac_macro_drag_gate)
        & (sma200 > sma200.shift(20))
        & tac_no_recent_top
        & (~hawkish_stag)
        & (~hike_wall)
        & (vt <= float(p["tac_vt_calm"]))
        & (px > sma10)
        & (px >= (1.0 - tac_floor * beta_dd) * sma200)
        & (~cap_armed)
    ).fillna(False)

    # 3. Amber — Alerta Temprana Tech V2 (A7d: 3 pilares causales de alta precisión, persistencia 2d)
    c_ext = (qd.notna() & (qd >= float(p["amber_qd_min"]))).fillna(False)
    c_macro_shock = ((nlr.notna() & (nlr < -2.2)) | (dmx.notna() & (dmx >= 30.0))).fillna(False)
    c_frag = (
        divf
        | c_red_semis
        | (
            iwf.notna()
            & (iwf > 90.0)
            & (
                (qe_r.notna() & qe_s200.notna() & (qe_r < qe_s200) & (qe_1m.isna() | (qe_1m <= -0.8)))
                | (qnh & p20.notna() & (p20 < 50.0))
            )
        )
    ).fillna(False)
    mom_stall = (
        (px < sma10)
        | (vxn >= vxn.rolling(10, min_periods=5).min() * float(p["amber_vxn_lift"]))
    ).fillna(False)

    # Pilar 1: Frenazo real (px < SMA10 o ^VXN >= +15%) bajo tensión (sc >= 74, qd >= 11.5%, mkt >= 68)
    amber_p1_qd = qd.notna() & (qd >= float(p.get("amber_p1_qd_min", 11.5)))
    amber_p1 = (
        (sc >= float(p.get("amber_stall_sc_min", 74.0)))
        & amber_p1_qd
        & (
            (c_macro_shock | divf)
            | (c_frag & qd.notna() & (qd >= float(p.get("amber_frag_qd_min", 14.0))))
        )
        & mom_stall
        & (mkt >= float(p.get("amber_stall_mkt_min", 68.0)))
    ).fillna(False)

    # Pilar 2: Extensión parabólica / Blowoff (qd >= 19% con shock macro + sc>=74 + mkt>=73, O mkt>=80 + sc>=70 + shock/frag)
    amber_p2 = (
        (qd.notna() & (qd >= float(p.get("amber_blowoff_qd_min", 19.0))))
        & (
            (
                c_macro_shock
                & (sc >= float(p.get("amber_blowoff_sc_min", 74.0)))
                & (mkt >= float(p.get("amber_blowoff_mkt_min", 73.0)))
            )
            | (
                (mkt >= float(p.get("amber_blowoff_euph_mkt_min", 80.0)))
                & (sc >= float(p["amber_min"]))
                & (c_frag | c_macro_shock)
            )
        )
    ).fillna(False)

    # Pilar 3: Convergencia de 3 grietas en euforia (sc >= 75, qd >= 11.5%, shock macro + >=2 grietas de mercado simultáneas)
    amber_mkt_cracks_day = divf.astype(int) + c_red_semis.astype(int) + c_red_credit.astype(int)
    amber_p3 = (
        (sc >= float(p.get("amber_triple_sc_min", 75.0)))
        & amber_p1_qd
        & c_macro_shock
        & (amber_mkt_cracks_day >= int(p.get("amber_triple_mkt_cracks", 2)))
    ).fillna(False)

    amber_day = (
        mature_63d
        & (amber_p1 | amber_p2 | amber_p3)
        & (dd63 >= float(p["amber_dd_floor"]) * beta_dd)
        & (px >= sma200)
    ).fillna(False)
    amber_persist = int(p["amber_persist"])
    amber_raw = (amber_day.rolling(amber_persist).sum() >= amber_persist).fillna(False)

    # Jerarquía estricta de exclusión mutua: Red > Amber > Green (Cap > Tac)
    final_red = red_raw.astype(bool)
    final_amber = (amber_raw & (~final_red)).astype(bool)
    final_cap = (cap_raw & (~final_red) & (~final_amber)).astype(bool)
    final_tac = (tac_raw & (~final_red) & (~final_amber) & (~final_cap)).astype(bool)
    final_green = (final_cap | final_tac).astype(bool)

    if assert_invariants:
        assert not (final_red & final_amber).any(), "Mutual exclusivity violation: Red & Amber!"
        assert not (final_red & final_green).any(), "Mutual exclusivity violation: Red & Green!"
        assert not (final_amber & final_green).any(), "Mutual exclusivity violation: Amber & Green!"
        if final_cap.any():
            assert (sc.loc[final_cap] <= float(p["tac_score_max"]) + 1e-12).all(), "Score coherence violation on Cap Green!"
        if final_tac.any():
            tac_max_bound = max(
                float(p["tac_score_max"]),
                float(p.get("tac_macro_drag_score_max", p["tac_score_max"])),
            )
            assert (sc.loc[final_tac] <= tac_max_bound + 1e-12).all(), "Score coherence violation on Tac Green!"
        if final_amber.any():
            assert (sc.loc[final_amber] >= float(p["amber_min"]) - 1e-12).all(), "Score coherence violation on Amber!"
        if final_red.any():
            red_min_bound = min(red_floor, red_floor_sma50)
            assert (sc.loc[final_red] >= red_min_bound - 1e-12).all(), "Score coherence violation on Red!"

    amber_regime_gate = (
        mature_63d
        & sc.notna()
        & (sc >= float(p["amber_min"]))
        & mkt.notna()
        & (mkt >= float(p["amber_mkt_min"]))
        & (dd63 >= float(p["amber_dd_floor"]) * beta_dd)
        & (px >= sma200)
    ).fillna(False)

    sc_min_arm = sc.rolling(cap_arm_win, min_periods=1).min()
    mkt_min20 = mkt.rolling(20, min_periods=1).min()
    vxn_max20 = vxn.rolling(20, min_periods=1).max()
    vt_max20 = vt.rolling(20, min_periods=1).max()
    dd25_min15 = dd25.rolling(15, min_periods=1).min()

    # Aviso informativo separado (NO señal Verde estructural): rebote táctico de Mercado tras pánico bajo Muro de Subidas
    hike_wall_rebound = (
        hike_wall
        & (~final_green)
        & (~final_red)
        & (~final_amber)
        & sc.notna()
        & (sc < 65.0)
        & mkt_min20.notna()
        & (mkt_min20 <= float(p.get("hike_wall_rebound_mkt_min20", 15.0)))
        & mkt.notna()
        & mkt_min15.notna()
        & (mkt >= mkt_min15 + float(p.get("hike_wall_rebound_mkt_bounce", 12.0)))
        & px.notna()
        & sma15.notna()
        & (px > sma15)
        & (vt.isna() | (vt <= float(p.get("hike_wall_rebound_vt_max", 0.98))))
    ).fillna(False)

    return {
        "green_union": final_green,
        "capitulation_confirmed": final_cap,
        "tactical_washout_buy": final_tac,
        "green_raw_lt25": (sc.notna() & (sc < cap_max)).astype(bool),
        "red_confirmed": final_red,
        "red_raw_ge76": (sc.notna() & (sc >= euph_min)).astype(bool),
        "amber_masked": final_amber,
        "amber_unmasked": amber_raw.astype(bool),
        "mature_63d": mature_63d.astype(bool),
        "cap_armed": cap_armed.astype(bool),
        "cap_armed_panic": cap_armed_panic.astype(bool),
        "bear_exhaustion_armed": bear_exhaustion_armed.astype(bool),
        "hike_wall": hike_wall.astype(bool),
        "hike_wall_rebound": hike_wall_rebound.astype(bool),
        "deep_gen_washout": deep_gen_washout.astype(bool),
        "stag_bear": stag_bear.astype(bool),
        "fresh_pullback_ok": fresh_pullback_ok.astype(bool),
        "turn_ok": turn_ok.astype(bool),
        "bounce_ok": bounce_ok.astype(bool),
        "sc_min15": sc_min15,
        "mkt_min15": mkt_min15,
        "sc_ma3": sc_ma3,
        "sc_min_arm": sc_min_arm,
        "mkt_min20": mkt_min20,
        "vxn_max20": vxn_max20,
        "vt_max20": vt_max20,
        "dd25_min15": dd25_min15,
        "cap_score_window_ok": cap_score_window_ok.astype(bool),
        "euph_armed": (mature_63d & euph_armed).fillna(False).astype(bool),
        "c_ext": c_ext.astype(bool),
        "mom_stall": mom_stall.astype(bool),
        "c_macro_shock": c_macro_shock.astype(bool),
        "c_frag": c_frag.astype(bool),
        "amber_regime_gate": amber_regime_gate.astype(bool),
        "dd63": dd63,
        "sma10": sma10,
        "sma15": sma15,
        "sma20": sma20,
        "sma200": sma200,
        "signal_reference_ticker": ref_ticker,
        "beta_dd": beta_dd,
        "params": p,
    }


def compute_module_scores_and_composite(
    ind: pd.DataFrame,
    config: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Calcula scores 0-100 por módulo (M1-M9), ExpZ causal por bloque (65% Macro / 35% Mercado) y señales V4."""
    cfg = config or load_weights_config()
    weights = cfg["weights"]
    module_groups = cfg.get(
        "module_groups",
        {
            "liquidity": "macro",
            "real_rates": "macro",
            "economic_growth": "macro",
            "inflation": "macro",
            "price_of_risk": "macro",
            "tech_extension": "market",
            "market_breadth": "market",
            "volatility": "market",
            "cyclicals_defensives": "market",
        },
    )
    th = cfg.get("thresholds", {})
    expz_cfg = cfg.get("expz_standardization") or {}

    scored = ind.copy()

    # ==================================================================
    # BLOQUE A — MACROECONOMÍA PURA & POLÍTICA MONETARIA (65%)
    # Cero inputs de renta variable (ni QQQ, ni SPY, ni ^VXN)
    # ==================================================================

    # ------------------------------------------------------------------
    # M1: Liquidez Neta suavizada MA20 (65%) + NFCI nivel (35%) — 100% Macro Puro
    # ------------------------------------------------------------------
    net_liq_roc_s = _col_or_nan(ind, "net_liq_roc_3m_smooth_pct").combine_first(
        _col_or_nan(ind, "net_liq_roc_3m_pct")
    )
    liq_roc_score = piecewise_score(
        net_liq_roc_s,
        xp=[-8.0, -4.0, -1.5, 0.0, 2.5, 6.0, 12.0],
        fp=[95.0, 84.0, 70.0, 52.0, 38.0, 20.0, 5.0],
    )
    nfci_s = _col_or_nan(ind, "nfci")
    # Atenuación puramente macro: si NFCI ya muestra estrés de financiación (>0),
    # el drenaje pasado de balance no debe inflar M1 hacia "complacencia/techo".
    nfci_stress_att = piecewise_score(nfci_s, xp=[0.0, 0.25, 0.75], fp=[1.0, 0.70, 0.20]).fillna(1.0)
    liq_eff = pd.Series(
        np.where(
            liq_roc_score.notna(),
            np.where(liq_roc_score > 50.0, 50.0 + (liq_roc_score - 50.0) * nfci_stress_att, liq_roc_score),
            np.nan,
        ),
        index=ind.index,
        dtype=float,
    ).clip(0.0, 100.0)
    nfci_level_score = piecewise_score(
        nfci_s,
        xp=[-0.85, -0.60, -0.40, -0.15, 0.10, 0.50, 1.20],
        fp=[88.0, 68.0, 50.0, 35.0, 20.0, 6.0, 0.0],
    )
    scored["score_liquidity"] = _weighted_blend(
        [(liq_eff, 0.65), (nfci_level_score, 0.35)]
    )

    # ------------------------------------------------------------------
    # M2: Política Monetaria (DGS2-EFFR) y Tipos Reales (DFII10 asimétrico) — 100% Macro Puro
    # ------------------------------------------------------------------
    dfii10_max_shock = _col_or_nan(ind, "dfii10_max_shock_bp")
    dfii10_blend_shock = _col_or_nan(ind, "dfii10_blend_shock_bp").combine_first(dfii10_max_shock)
    # Asimetría económica: repuntes rápidos comprimen múltiplos al instante (max 1M/3M); caídas alivian gradualmente (blend)
    shock_s = pd.Series(
        np.where(dfii10_max_shock.notna() & (dfii10_max_shock > 0.0), dfii10_max_shock, dfii10_blend_shock),
        index=ind.index,
        dtype=float,
    )
    rate_shock_score = piecewise_score(
        shock_s,
        xp=[-65.0, -35.0, -15.0, 0.0, 20.0, 35.0, 55.0, 80.0],
        fp=[5.0, 18.0, 34.0, 46.0, 62.0, 82.0, 94.0, 100.0],
    )
    rate_level_score = piecewise_score(
        _col_or_nan(ind, "dfii10"),
        xp=[-1.0, 0.0, 1.0, 2.0, 2.8, 3.5],
        fp=[25.0, 35.0, 45.0, 56.0, 72.0, 86.0],
    )
    policy_spread_score = piecewise_score(
        _col_or_nan(ind, "policy_spread_bp"),
        xp=[-120.0, -70.0, -40.0, 0.0, 25.0, 40.0, 80.0, 140.0],
        fp=[5.0, 18.0, 30.0, 48.0, 62.0, 74.0, 86.0, 96.0],
    )
    m2_base = _weighted_blend(
        [
            (rate_shock_score, 0.45),
            (rate_level_score, 0.20),
            (policy_spread_score, 0.35),
        ]
    )

    sahm_s = _col_or_nan(ind, "sahm")
    dfii10_1m = _col_or_nan(ind, "dfii10_chg_1m_bp")
    dfii10_3m = _col_or_nan(ind, "dfii10_chg_3m_bp")

    sahm_recession = sahm_s.notna() & (sahm_s >= float(th.get("sahm_recession", 0.50)))
    rates_falling = dfii10_3m.notna() & (dfii10_3m < -20.0)
    m2_adjusted = np.where(
        sahm_recession & rates_falling,
        np.minimum(m2_base, 22.0),
        m2_base,
    )
    acute_rate_shock = (
        dfii10_max_shock.notna()
        & (dfii10_max_shock >= float(th.get("real_rates_shock_bp", 35.0)))
        & (dfii10_1m.isna() | (dfii10_1m > 0.0))
    )
    m2_adjusted = np.where(acute_rate_shock & ~sahm_recession, np.maximum(m2_adjusted, 78.0), m2_adjusted)
    scored["score_real_rates"] = pd.Series(m2_adjusted, index=ind.index, dtype=float).clip(0.0, 100.0)

    # ------------------------------------------------------------------
    # M3: Crecimiento Económico, Actividad (WEI) y Empleo (ICSA + CCSA)
    # ------------------------------------------------------------------
    cfnai_s = _col_or_nan(ind, "cfnai")
    cfnai_score = piecewise_score(
        cfnai_s,
        xp=[-1.50, -0.70, -0.25, 0.0, 0.25, 0.50, 1.00],
        fp=[4.0, 14.0, 34.0, 50.0, 66.0, 80.0, 94.0],
    )
    indpro_score = piecewise_score(
        _col_or_nan(ind, "indpro_yoy_pct"),
        xp=[-8.0, -3.5, -1.0, 1.0, 3.0, 5.5, 9.0],
        fp=[4.0, 16.0, 34.0, 50.0, 68.0, 84.0, 95.0],
    )
    icsa_yoy_score = piecewise_score(
        _col_or_nan(ind, "icsa_yoy_pct"),
        xp=[-15.0, -5.0, 0.0, 8.0, 18.0, 35.0, 70.0],
        fp=[82.0, 68.0, 56.0, 44.0, 28.0, 14.0, 2.0],
    )
    ccsa_yoy_score = piecewise_score(
        _col_or_nan(ind, "ccsa_yoy_pct"),
        xp=[-15.0, -5.0, 0.0, 8.0, 18.0, 35.0, 70.0],
        fp=[82.0, 68.0, 56.0, 44.0, 28.0, 14.0, 2.0],
    )
    icsa_min_score = piecewise_score(
        _col_or_nan(ind, "icsa_vs_52w_min_pct"),
        xp=[0.0, 4.0, 10.0, 18.0, 30.0, 50.0, 90.0],
        fp=[74.0, 66.0, 54.0, 38.0, 20.0, 8.0, 0.0],
    )
    labor_score = _weighted_blend(
        [(icsa_yoy_score, 0.40), (ccsa_yoy_score, 0.35), (icsa_min_score, 0.25)]
    )
    wei_s = _col_or_nan(ind, "wei_4w_ma").combine_first(_col_or_nan(ind, "wei"))
    wei_score = piecewise_score(
        wei_s,
        xp=[-4.0, -1.5, 0.0, 1.5, 2.5, 4.0, 6.0],
        fp=[4.0, 16.0, 32.0, 48.0, 62.0, 78.0, 94.0],
    )
    permit_score = piecewise_score(
        _col_or_nan(ind, "permit_yoy_pct"),
        xp=[-30.0, -15.0, -5.0, 2.0, 10.0, 20.0, 35.0],
        fp=[6.0, 18.0, 36.0, 50.0, 66.0, 82.0, 94.0],
    )
    m3_growth_base = _weighted_blend(
        [
            (cfnai_score, 0.25),
            (indpro_score, 0.20),
            (labor_score, 0.25),
            (wei_score, 0.15),
            (permit_score, 0.15),
        ]
    )
    cfnai_recession = cfnai_s.notna() & (cfnai_s <= float(th.get("cfnai_recession", -0.70)))
    scored["score_economic_growth"] = pd.Series(
        np.where(
            m3_growth_base.notna() & (sahm_recession | cfnai_recession),
            np.minimum(m3_growth_base, 22.0),
            m3_growth_base,
        ),
        index=ind.index,
        dtype=float,
    ).clip(0.0, 100.0)

    # ------------------------------------------------------------------
    # M4: Inflación (Core PCE + Core CPI) y Expectativas (T5YIE + T5YIFR)
    # ------------------------------------------------------------------
    pce_yoy_s = _col_or_nan(ind, "core_pce_yoy_pct")
    pce_3m_s = _col_or_nan(ind, "core_pce_3m_ann_pct")
    pce_yoy_score = piecewise_score(
        pce_yoy_s,
        xp=[1.0, 1.6, 2.0, 2.4, 2.8, 3.5, 4.8],
        fp=[12.0, 26.0, 42.0, 58.0, 74.0, 88.0, 98.0],
    )
    pce_3m_score = piecewise_score(
        pce_3m_s,
        xp=[0.5, 1.5, 2.0, 2.6, 3.2, 4.2, 5.5],
        fp=[10.0, 26.0, 42.0, 58.0, 76.0, 90.0, 98.0],
    )
    cpi_yoy_score = piecewise_score(
        _col_or_nan(ind, "core_cpi_yoy_pct"),
        xp=[1.2, 1.8, 2.3, 2.7, 3.2, 4.0, 5.2],
        fp=[12.0, 26.0, 42.0, 58.0, 74.0, 88.0, 98.0],
    )
    cpi_3m_score = piecewise_score(
        _col_or_nan(ind, "core_cpi_3m_ann_pct"),
        xp=[0.8, 1.7, 2.3, 2.9, 3.5, 4.5, 5.8],
        fp=[10.0, 26.0, 42.0, 58.0, 76.0, 90.0, 98.0],
    )
    cpi_blend_score = _weighted_blend([(cpi_yoy_score, 0.60), (cpi_3m_score, 0.40)])
    t5yie_level_score = piecewise_score(
        _col_or_nan(ind, "t5yie"),
        xp=[1.0, 1.5, 1.9, 2.2, 2.5, 2.8, 3.3],
        fp=[6.0, 18.0, 36.0, 52.0, 68.0, 84.0, 96.0],
    )
    t5yifr_score = piecewise_score(
        _col_or_nan(ind, "t5yifr"),
        xp=[1.4, 1.8, 2.1, 2.3, 2.55, 2.85, 3.2],
        fp=[8.0, 22.0, 40.0, 54.0, 70.0, 86.0, 96.0],
    )
    t5yie_mom_score = piecewise_score(
        _col_or_nan(ind, "t5yie_chg_3m_bp"),
        xp=[-60.0, -30.0, -10.0, 0.0, 15.0, 35.0, 60.0],
        fp=[6.0, 20.0, 38.0, 50.0, 66.0, 82.0, 95.0],
    )
    # Limitar alivio por caída de breakevens cuando la inflación realizada sigue caliente y acelerando
    sticky_hot_pce = (
        pce_yoy_s.notna() & (pce_yoy_s >= 3.0) & pce_3m_s.notna() & (pce_3m_s >= pce_yoy_s)
    )
    t5yie_mom_eff = pd.Series(
        np.where(t5yie_mom_score.notna() & sticky_hot_pce, np.maximum(t5yie_mom_score, 45.0), t5yie_mom_score),
        index=ind.index,
        dtype=float,
    )
    scored["score_inflation"] = _weighted_blend(
        [
            (pce_yoy_score, 0.25),
            (pce_3m_score, 0.20),
            (cpi_blend_score, 0.18),
            (t5yie_level_score, 0.14),
            (t5yifr_score, 0.13),
            (t5yie_mom_eff, 0.10),
        ]
    )

    # ------------------------------------------------------------------
    # M5: Estrés Crediticio y Financiero — 100% Puro Crédito/Bonos (continuo)
    # Polaridad contrarian: 0 = pánico/estrés máximo (compra), 100 = complacencia (venta)
    # ------------------------------------------------------------------
    stlfsi_s = _col_or_nan(ind, "stlfsi4")
    stlfsi_score = piecewise_score(
        stlfsi_s,
        xp=[-0.85, -0.45, -0.10, 0.30, 0.85, 1.50, 2.80],
        fp=[88.0, 70.0, 52.0, 36.0, 20.0, 8.0, 0.0],
    )
    baa_lvl = piecewise_score(
        _col_or_nan(ind, "baa10y_bp"),
        xp=[135.0, 165.0, 200.0, 250.0, 320.0, 420.0],
        fp=[88.0, 72.0, 54.0, 34.0, 16.0, 2.0],
    )
    baa_chg = piecewise_score(
        _col_or_nan(ind, "baa10y_chg_3m_bp"),
        xp=[-45.0, -20.0, 0.0, 20.0, 45.0, 90.0],
        fp=[88.0, 70.0, 52.0, 36.0, 18.0, 2.0],
    )
    baa_score = _weighted_blend([(baa_lvl, 0.70), (baa_chg, 0.30)])
    sloos_score = piecewise_score(
        _col_or_nan(ind, "sloos_ci"),
        xp=[-25.0, -8.0, 5.0, 20.0, 40.0, 65.0],
        fp=[86.0, 68.0, 52.0, 34.0, 16.0, 4.0],
    )
    dd252_hy = _col_or_nan(ind, "hy_dur_dd252_pct").combine_first(_col_or_nan(ind, "hyg_ief_dd126_pct"))
    roc63_hy = _col_or_nan(ind, "hy_dur_roc63_pct")
    dd252_ig = _col_or_nan(ind, "ig_dur_dd252_pct").combine_first(_col_or_nan(ind, "hyg_lqd_dd126_pct"))
    s_hy_dd = piecewise_score(
        dd252_hy,
        xp=[-16.0, -9.5, -5.5, -3.0, -1.2, -0.2],
        fp=[0.0, 14.0, 32.0, 56.0, 80.0, 94.0],
    )
    s_hy_roc = piecewise_score(
        roc63_hy,
        xp=[-9.0, -4.5, -2.2, -0.5, 0.6, 2.5],
        fp=[0.0, 15.0, 32.0, 56.0, 76.0, 92.0],
    )
    s_hy_dur = _weighted_blend([(s_hy_dd, 0.60), (s_hy_roc, 0.40)])
    s_ig_dd = piecewise_score(
        dd252_ig,
        xp=[-11.0, -6.0, -3.2, -1.5, -0.6, -0.1],
        fp=[0.0, 16.0, 34.0, 58.0, 80.0, 94.0],
    )
    emb_ief_dd_score = piecewise_score(
        _col_or_nan(ind, "emb_ief_dd126_pct"),
        xp=[-16.0, -10.0, -6.0, -3.0, -1.2, -0.2],
        fp=[0.0, 14.0, 34.0, 56.0, 76.0, 92.0],
    )
    s_ig_em = _weighted_blend([(s_ig_dd, 0.60), (emb_ief_dd_score, 0.40)])

    m5_base = _weighted_blend(
        [
            (stlfsi_score, 0.25),
            (baa_score, 0.18),
            (sloos_score, 0.12),
            (s_hy_dur, 0.25),
            (s_ig_em, 0.20),
        ]
    )

    hy_oas_s = _col_or_nan(ind, "hy_oas_bp")
    hy_chg3_s = _col_or_nan(ind, "hy_chg_3m_bp")
    ccc_oas_s = _col_or_nan(ind, "ccc_oas_bp")
    bbb_oas_s = _col_or_nan(ind, "bbb_oas_bp")
    ccc_hy_s = _col_or_nan(ind, "ccc_hy_spread_bp").combine_first(ccc_oas_s - hy_oas_s)

    s_hy_oas = piecewise_score(hy_oas_s, xp=[260.0, 310.0, 370.0, 430.0, 520.0, 680.0], fp=[94.0, 78.0, 54.0, 30.0, 14.0, 2.0])
    s_hy_chg = piecewise_score(hy_chg3_s, xp=[-80.0, -30.0, 0.0, 45.0, 95.0, 175.0], fp=[90.0, 74.0, 58.0, 34.0, 14.0, 4.0])
    s_ccc_oas = piecewise_score(ccc_oas_s, xp=[700.0, 880.0, 1050.0, 1200.0, 1350.0, 1650.0], fp=[92.0, 74.0, 50.0, 24.0, 10.0, 2.0])
    s_ccc_hy_disp = piecewise_score(ccc_hy_s, xp=[420.0, 560.0, 700.0, 850.0, 1000.0, 1250.0], fp=[90.0, 74.0, 54.0, 30.0, 12.0, 2.0])
    s_bbb_oas = piecewise_score(bbb_oas_s, xp=[85.0, 105.0, 125.0, 145.0, 180.0, 240.0], fp=[92.0, 74.0, 46.0, 24.0, 10.0, 2.0])
    s_oas_stress = _weighted_blend(
        [
            (s_hy_oas, 0.25),
            (s_hy_chg, 0.25),
            (s_ccc_oas, 0.20),
            (s_ccc_hy_disp, 0.15),
            (s_bbb_oas, 0.15),
        ]
    )

    # Mezcla continua asimétrica (sin saltos binarios ni dependencia de QQQ; activa solo bajo estrés real OAS < 48)
    w_oas = piecewise_score(s_oas_stress, xp=[22.0, 36.0, 48.0], fp=[0.72, 0.45, 0.0]).fillna(0.0)
    m5_cont = pd.Series(
        np.where(
            m5_base.notna() & s_oas_stress.notna(),
            (1.0 - w_oas) * m5_base + w_oas * np.minimum(m5_base, s_oas_stress),
            np.where(m5_base.notna(), m5_base, s_oas_stress),
        ),
        index=ind.index,
        dtype=float,
    )
    credit_cap = (
        ind["credit_stress_cap_10y"].fillna(False)
        if "credit_stress_cap_10y" in ind.columns
        else pd.Series(False, index=ind.index, dtype=bool)
    )
    sys_cap = (
        credit_cap
        | (hy_oas_s.notna() & (hy_oas_s > 500.0))
        | (stlfsi_s.notna() & (stlfsi_s > 1.5))
        | (dd252_hy.notna() & (dd252_hy <= -10.0))
    ).fillna(False)
    scored["score_price_of_risk"] = pd.Series(
        np.where(m5_cont.notna() & sys_cap, np.minimum(m5_cont, 16.0), m5_cont),
        index=ind.index,
        dtype=float,
    ).clip(0.0, 100.0)

    # ==================================================================
    # BLOQUE B — MERCADO, POSICIONAMIENTO Y TÉCNICOS (35%)
    # ==================================================================

    # ------------------------------------------------------------------
    # M6: Sobreextensión Tech (QQQ), Semis (SMH) ajustada por vol + IWF/IWD 5A + RSI14/SMA50
    # ------------------------------------------------------------------
    qqq_dist_s = _col_or_nan(ind, "qqq_dist_sma200_pct")
    smh_dist_s = _col_or_nan(ind, "smh_dist_sma200_pct")
    qqq_dist_sc = piecewise_score(
        qqq_dist_s,
        xp=[-20.0, -10.0, -4.0, 0.0, 8.0, 16.0, 24.0],
        fp=[0.0, 14.0, 34.0, 50.0, 68.0, 86.0, 100.0],
    )
    qqq_vadj_sc = piecewise_score(
        _col_or_nan(ind, "qqq_vol_adj_ext"),
        xp=[-1.0, -0.50, -0.20, 0.0, 0.35, 0.70, 1.10],
        fp=[0.0, 14.0, 34.0, 50.0, 68.0, 86.0, 100.0],
    )
    qqq_blend_sc = _weighted_blend([(qqq_dist_sc, 0.50), (qqq_vadj_sc, 0.50)])
    # Bajo SMA200, evitar que la alta volatilidad de un crash diluya el descuento real
    qqq_ext_score = pd.Series(
        np.where(
            qqq_dist_s.notna() & (qqq_dist_s < 0.0) & qqq_dist_sc.notna() & qqq_vadj_sc.notna(),
            np.minimum(qqq_dist_sc, qqq_vadj_sc),
            qqq_blend_sc,
        ),
        index=ind.index,
        dtype=float,
    )

    smh_dist_sc = piecewise_score(
        smh_dist_s,
        xp=[-28.0, -15.0, -6.0, 0.0, 12.0, 25.0, 38.0],
        fp=[0.0, 14.0, 34.0, 50.0, 68.0, 86.0, 100.0],
    )
    smh_vadj_sc = piecewise_score(
        _col_or_nan(ind, "smh_vol_adj_ext"),
        xp=[-1.0, -0.50, -0.20, 0.0, 0.35, 0.70, 1.10],
        fp=[0.0, 14.0, 34.0, 50.0, 68.0, 86.0, 100.0],
    )
    smh_blend_sc = _weighted_blend([(smh_dist_sc, 0.50), (smh_vadj_sc, 0.50)])
    smh_ext_score = pd.Series(
        np.where(
            smh_dist_s.notna() & (smh_dist_s < 0.0) & smh_dist_sc.notna() & smh_vadj_sc.notna(),
            np.minimum(smh_dist_sc, smh_vadj_sc),
            smh_blend_sc,
        ),
        index=ind.index,
        dtype=float,
    )

    growth_factor_score = _col_or_nan(ind, "iwf_iwd_5y_pct").combine_first(
        _col_or_nan(ind, "iwf_iwd_2y_minmax")
    ).clip(0.0, 100.0)
    tech_tactical_score = _weighted_blend(
        [
            (
                piecewise_score(
                    _col_or_nan(ind, "qqq_dist_sma50_pct"),
                    xp=[-12.0, -6.0, -2.0, 0.0, 4.0, 8.0, 13.0],
                    fp=[2.0, 16.0, 36.0, 50.0, 68.0, 86.0, 98.0],
                ),
                0.50,
            ),
            (
                piecewise_score(
                    _col_or_nan(ind, "qqq_rsi14"),
                    xp=[22.0, 32.0, 42.0, 50.0, 62.0, 72.0, 82.0],
                    fp=[2.0, 16.0, 36.0, 50.0, 68.0, 86.0, 98.0],
                ),
                0.50,
            ),
        ]
    )
    m6_base = _weighted_blend(
        [
            (qqq_ext_score, 0.35),
            (smh_ext_score, 0.30),
            (growth_factor_score, 0.20),
            (tech_tactical_score, 0.15),
        ]
    )
    deep_tech_washout = (
        (qqq_dist_s.notna() & (qqq_dist_s <= float(th.get("qqq_capitulation_pct", -10.0))))
        & (smh_dist_s.notna() & (smh_dist_s <= float(th.get("smh_capitulation_pct", -15.0))))
    )
    scored["score_tech_extension"] = pd.Series(
        np.where(m6_base.notna() & deep_tech_washout, np.minimum(m6_base, 14.0), m6_base),
        index=ind.index,
        dtype=float,
    ).clip(0.0, 100.0)

    # ------------------------------------------------------------------
    # M7: Amplitud US suavizada (50%) + Global FX-ajustada (32%) + Equal-Weight (18%)
    # ------------------------------------------------------------------
    us_breadth = _col_or_nan(ind, "pct_sectors_smooth").combine_first(
        _col_or_nan(ind, "pct_sectors_above_sma200")
    ).clip(0.0, 100.0)
    global_breadth = _col_or_nan(ind, "pct_global_smooth").combine_first(
        _col_or_nan(ind, "pct_global_above_sma200")
    ).clip(0.0, 100.0)
    div_flag = (
        ind["breadth_bearish_divergence"].fillna(False)
        if "breadth_bearish_divergence" in ind.columns
        else pd.Series(False, index=ind.index, dtype=bool)
    )
    qqq_near_hi = (
        ind["qqq_near_3m_high"].fillna(False).astype(bool)
        if "qqq_near_3m_high" in ind.columns
        else pd.Series(False, index=ind.index, dtype=bool)
    )
    eq_wt_raw = _weighted_blend(
        [
            (
                piecewise_score(
                    _col_or_nan(ind, "rsp_spy_roc_3m_pct"),
                    xp=[-8.0, -4.0, -1.5, 0.0, 2.0, 5.0, 9.0],
                    fp=[10.0, 24.0, 40.0, 50.0, 62.0, 78.0, 92.0],
                ),
                0.50,
            ),
            (
                piecewise_score(
                    _col_or_nan(ind, "qqqe_qqq_roc_3m_pct"),
                    xp=[-10.0, -5.0, -2.0, 0.0, 2.5, 6.0, 10.0],
                    fp=[10.0, 24.0, 40.0, 50.0, 62.0, 78.0, 92.0],
                ),
                0.50,
            ),
        ]
    )
    # En máximos (qqq_near_3m_high), la caída de RSP/SPY y QQQE/QQQ refleja concentración megacap (riesgo de techo, no miedo)
    eq_wt_breadth = pd.Series(
        np.where(
            eq_wt_raw.notna() & qqq_near_hi & (eq_wt_raw < 50.0),
            50.0 + (50.0 - eq_wt_raw) * 0.85,
            eq_wt_raw,
        ),
        index=ind.index,
        dtype=float,
    ).clip(0.0, 100.0)
    breadth_base = _weighted_blend(
        [(us_breadth, 0.50), (global_breadth, 0.32), (eq_wt_breadth, 0.18)]
    )
    breadth_scaled = piecewise_score(
        breadth_base,
        xp=[0.0, 15.0, 35.0, 55.0, 75.0, 90.0, 100.0],
        fp=[0.0, 10.0, 28.0, 46.0, 66.0, 84.0, 96.0],
    )
    pct_sec20_s = _col_or_nan(ind, "pct_sectors_above_sma20")
    internal_narrowing = qqq_near_hi & pct_sec20_s.notna() & (pct_sec20_s < 50.0)
    breadth_top_penalty = np.where(div_flag, 18.0, np.where(internal_narrowing, 12.0, 0.0))
    scored["score_market_breadth"] = pd.Series(
        np.where(breadth_scaled.notna(), np.clip(breadth_scaled + breadth_top_penalty, 0.0, 100.0), np.nan),
        index=ind.index,
        dtype=float,
    )

    # ------------------------------------------------------------------
    # M8: Volatilidad (^VXN 50%, VIX/VIX3M EMA3 35%, QQQ Semivol. Bajista 20d 15%)
    # ------------------------------------------------------------------
    vxn_score = piecewise_score(
        _col_or_nan(ind, "vxn"),
        xp=[13.0, 17.0, 20.0, 24.0, 32.0, 42.0],
        fp=[100.0, 85.0, 66.0, 45.0, 15.0, 0.0],
    )
    term_s = _col_or_nan(ind, "vix_term_ema3").combine_first(_col_or_nan(ind, "vix_term_ratio"))
    term_score = piecewise_score(
        term_s,
        xp=[0.78, 0.85, 0.90, 0.95, 1.00, 1.15],
        fp=[100.0, 85.0, 66.0, 44.0, 15.0, 0.0],
    )
    down_rv_s = _col_or_nan(ind, "qqq_down_rv20").combine_first(_col_or_nan(ind, "qqq_rv20"))
    qqq_down_rv20_score = piecewise_score(
        down_rv_s,
        xp=[8.0, 12.0, 17.0, 23.0, 32.0, 46.0],
        fp=[98.0, 84.0, 66.0, 44.0, 18.0, 2.0],
    )
    scored["score_volatility"] = _weighted_blend(
        [
            (vxn_score, 0.50),
            (term_score, 0.35),
            (qqq_down_rv20_score, 0.15),
        ]
    )

    # ------------------------------------------------------------------
    # M9: Posicionamiento Cross-Asset (Cíc/Def 45% + XLK/XLP 20% + SPY/IEF 20% + IWM/SPY 10% + EEM/SPY 5%)
    # ------------------------------------------------------------------
    spy_ief_score = piecewise_score(
        _col_or_nan(ind, "spy_ief_3m_z"),
        xp=[-2.2, -1.2, -0.4, 0.0, 0.5, 1.2, 2.2],
        fp=[4.0, 20.0, 38.0, 50.0, 64.0, 82.0, 96.0],
    ).combine_first(_col_or_nan(ind, "spy_tlt_2y_pct").clip(0.0, 100.0))
    xlk_xlp_score = _col_or_nan(ind, "xlk_xlp_3y_pct").combine_first(
        _col_or_nan(ind, "xlk_xlp_2y_pct")
    ).clip(0.0, 100.0)
    iwm_spy_score = _col_or_nan(ind, "iwm_spy_3y_pct").combine_first(
        _col_or_nan(ind, "xlk_xlp_2y_pct")
    ).clip(0.0, 100.0)
    eem_spy_score = _col_or_nan(ind, "eem_spy_3y_pct").combine_first(
        _col_or_nan(ind, "eem_spy_2y_pct")
    ).clip(0.0, 100.0)
    scored["score_cyclicals_defensives"] = _weighted_blend(
        [
            (_col_or_nan(ind, "cyc_def_ma5").clip(0.0, 100.0), 0.45),
            (xlk_xlp_score, 0.20),
            (spy_ief_score, 0.20),
            (iwm_spy_score, 0.10),
            (eem_spy_score, 0.05),
        ]
    )

    # ==================================================================
    # ESTANDARIZACIÓN CAUSAL EXPZ POR BLOQUE + CONTRIBS EXACTAS
    # ==================================================================
    module_score_cols = {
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

    macro_pairs: list[tuple[pd.Series, float]] = []
    market_pairs: list[tuple[pd.Series, float]] = []
    macro_mods: list[tuple[str, str, float]] = []
    market_mods: list[tuple[str, str, float]] = []

    for mod_id, col_name in module_score_cols.items():
        w = float(weights.get(mod_id, 0.0))
        if w <= 0.0:
            scored[f"contrib_{mod_id}"] = 0.0
            continue
        pair = (scored[col_name], w)
        if module_groups.get(mod_id, "macro") == "macro":
            macro_pairs.append(pair)
            macro_mods.append((mod_id, col_name, w))
        else:
            market_pairs.append(pair)
            market_mods.append((mod_id, col_name, w))

    raw_macro = _weighted_blend(macro_pairs) if macro_pairs else pd.Series(np.nan, index=ind.index, dtype=float)
    raw_market = _weighted_blend(market_pairs) if market_pairs else pd.Series(np.nan, index=ind.index, dtype=float)
    scored["raw_macro"] = raw_macro
    scored["raw_macro_struct"] = raw_macro
    scored["raw_market"] = raw_market

    scale_mode = str(expz_cfg.get("mode", "expz"))
    expz_window = int(expz_cfg.get("window", 0))
    gamma = float(expz_cfg.get("gamma", 22.0))
    min_periods = int(expz_cfg.get("min_periods", 504))
    std_ddof = int(expz_cfg.get("std_ddof", 0))
    mask_all_valid = bool(expz_cfg.get("mask_per_block_all_valid", True))

    mac_unclipped = raw_macro.copy()
    mkt_unclipped = raw_market.copy()

    if scale_mode == "linear":
        lin_stretch = float(expz_cfg.get("linear_macro_stretch", 1.25))
        scored["mu_macro_prev"] = 50.0
        scored["sd_macro_prev"] = 1.0 / lin_stretch if lin_stretch > 0 else np.nan
        scored["mu_market_prev"] = 50.0
        scored["sd_market_prev"] = 1.0
        scored["z_macro"] = (raw_macro - 50.0) * lin_stretch
        scored["z_market"] = raw_market - 50.0
        mac_unclipped = 50.0 + lin_stretch * (raw_macro - 50.0)
        mkt_unclipped = raw_market
        scored["macro_subscore"] = mac_unclipped.clip(0.0, 100.0)
        scored["market_subscore"] = mkt_unclipped.clip(0.0, 100.0)
        for mod_id, col_name, w in macro_mods:
            scored[f"contrib_{mod_id}"] = w * lin_stretch * (scored[col_name] - 50.0)
        for mod_id, col_name, w in market_mods:
            scored[f"contrib_{mod_id}"] = w * (scored[col_name] - 50.0)
    else:
        mac_cols = [col_name for _, col_name, _ in macro_mods]
        mkt_cols = [col_name for _, col_name, _ in market_mods]
        all_mac_valid = (
            scored[mac_cols].notna().all(axis=1)
            if (mask_all_valid and mac_cols)
            else raw_macro.notna()
        )
        all_mkt_valid = (
            scored[mkt_cols].notna().all(axis=1)
            if (mask_all_valid and mkt_cols)
            else raw_market.notna()
        )
        sv_mac = raw_macro.where(all_mac_valid)
        sv_mkt = raw_market.where(all_mkt_valid)

        if expz_window > 0:
            mu_mac_prev = sv_mac.rolling(window=expz_window, min_periods=min_periods).mean().shift(1)
            sd_mac_prev = (
                sv_mac.rolling(window=expz_window, min_periods=min_periods)
                .std(ddof=std_ddof)
                .shift(1)
                .replace(0.0, np.nan)
            )
            mu_mkt_prev = sv_mkt.rolling(window=expz_window, min_periods=min_periods).mean().shift(1)
            sd_mkt_prev = (
                sv_mkt.rolling(window=expz_window, min_periods=min_periods)
                .std(ddof=std_ddof)
                .shift(1)
                .replace(0.0, np.nan)
            )
        else:
            mu_mac_prev = sv_mac.expanding(min_periods=min_periods).mean().shift(1)
            sd_mac_prev = sv_mac.expanding(min_periods=min_periods).std(ddof=std_ddof).shift(1).replace(0.0, np.nan)
            mu_mkt_prev = sv_mkt.expanding(min_periods=min_periods).mean().shift(1)
            sd_mkt_prev = sv_mkt.expanding(min_periods=min_periods).std(ddof=std_ddof).shift(1).replace(0.0, np.nan)

        z_mac = (sv_mac - mu_mac_prev) / sd_mac_prev
        z_mkt = (sv_mkt - mu_mkt_prev) / sd_mkt_prev
        mac_raw_expz = 50.0 + gamma * z_mac
        mkt_raw_expz = 50.0 + gamma * z_mkt
        mac_expz = mac_raw_expz.clip(0.0, 100.0)
        mkt_expz = mkt_raw_expz.clip(0.0, 100.0)
        mac_unclipped = mac_raw_expz.where(mac_raw_expz.notna(), raw_macro)
        mkt_unclipped = mkt_raw_expz.where(mkt_raw_expz.notna(), raw_market)

        # Fallback limpio a escala lineal durante warmup (< min_periods) o fixtures sintéticos cortos
        scored["mu_macro_prev"] = mu_mac_prev
        scored["sd_macro_prev"] = sd_mac_prev
        scored["mu_market_prev"] = mu_mkt_prev
        scored["sd_market_prev"] = sd_mkt_prev
        scored["z_macro"] = z_mac
        scored["z_market"] = z_mkt
        scored["macro_subscore"] = mac_expz.where(mac_expz.notna(), raw_macro.clip(0.0, 100.0))
        scored["market_subscore"] = mkt_expz.where(mkt_expz.notna(), raw_market.clip(0.0, 100.0))

        for mod_id, col_name, w in macro_mods:
            c_expz = w * (gamma / sd_mac_prev) * (scored[col_name] - mu_mac_prev)
            c_fb = w * (scored[col_name] - 50.0)
            scored[f"contrib_{mod_id}"] = pd.Series(
                np.where(mac_expz.notna() & sd_mac_prev.notna(), c_expz, c_fb),
                index=ind.index,
                dtype=float,
            )
        for mod_id, col_name, w in market_mods:
            c_expz = w * (gamma / sd_mkt_prev) * (scored[col_name] - mu_mkt_prev)
            c_fb = w * (scored[col_name] - 50.0)
            scored[f"contrib_{mod_id}"] = pd.Series(
                np.where(mkt_expz.notna() & sd_mkt_prev.notna(), c_expz, c_fb),
                index=ind.index,
                dtype=float,
            )

    macro_total_w = sum(w for _, w in macro_pairs)
    market_total_w = sum(w for _, w in market_pairs)
    scored["growth_macro_score"] = _weighted_blend(
        [
            (scored["macro_subscore"], macro_total_w),
            (scored["market_subscore"], market_total_w),
        ]
    )
    total_w = macro_total_w + market_total_w
    scored["growth_macro_score_unclipped"] = (
        (macro_total_w * mac_unclipped + market_total_w * mkt_unclipped) / total_w
        if total_w > 0.0
        else scored["growth_macro_score"]
    )

    # ==================================================================
    # SEÑALES CAUSALES V4 (Verde Dual / Ámbar / Rojo con Exclusión Mutua)
    # ==================================================================
    qqq_sig = compute_ticker_signals(scored, ticker="QQQ", config=cfg)

    scored["cycle_mature_post_cap"] = qqq_sig["mature_63d"]
    scored["ew_cond_1_extension"] = qqq_sig["c_ext"]
    scored["ew_cond_2_vxn"] = qqq_sig["mom_stall"]
    scored["ew_cond_3_liq_rates"] = qqq_sig["c_macro_shock"]
    scored["ew_cond_4_breadth_growth"] = qqq_sig["c_frag"]
    scored["ew_conditions_met"] = (
        scored["ew_cond_1_extension"].astype(int)
        + scored["ew_cond_2_vxn"].astype(int)
        + scored["ew_cond_3_liq_rates"].astype(int)
        + scored["ew_cond_4_breadth_growth"].astype(int)
    )
    scored["ew_regime_gate_met"] = qqq_sig["amber_regime_gate"]
    scored["tech_early_warning"] = qqq_sig["amber_masked"]
    scored["tech_early_warning_unmasked"] = qqq_sig["amber_unmasked"]

    scored["euphoria_armed"] = qqq_sig["euph_armed"]
    scored["euphoria_confirmed"] = qqq_sig["red_confirmed"]
    scored["capitulation_armed"] = qqq_sig["cap_armed"]
    scored["capitulation_confirmed"] = qqq_sig["capitulation_confirmed"]
    scored["bull_v_washout"] = qqq_sig["tactical_washout_buy"]
    scored["tactical_washout_buy"] = qqq_sig["tactical_washout_buy"]
    scored["green_union"] = qqq_sig["green_union"]

    # Puertas diagnósticas causales V4.1 para Sección 1 (sin look-ahead)
    scored["v4_cap_armed_panic"] = qqq_sig["cap_armed_panic"]
    scored["v4_bear_exhaustion_armed"] = qqq_sig["bear_exhaustion_armed"]
    scored["v4_hike_wall"] = qqq_sig["hike_wall"]
    scored["v4_hike_wall_rebound"] = qqq_sig["hike_wall_rebound"]
    scored["v4_deep_gen_washout"] = qqq_sig["deep_gen_washout"]
    scored["v4_stag_bear"] = qqq_sig["stag_bear"]
    scored["v4_fresh_pullback_ok"] = qqq_sig["fresh_pullback_ok"]
    scored["v4_turn_ok"] = qqq_sig["turn_ok"]
    scored["v4_bounce_ok"] = qqq_sig["bounce_ok"]
    scored["v4_sc_min15"] = qqq_sig["sc_min15"]
    scored["v4_mkt_min15"] = qqq_sig["mkt_min15"]
    scored["v4_sc_ma3"] = qqq_sig["sc_ma3"]
    scored["v4_sc_min_arm"] = qqq_sig["sc_min_arm"]
    scored["v4_mkt_min20"] = qqq_sig["mkt_min20"]
    scored["v4_vxn_max20"] = qqq_sig["vxn_max20"]
    scored["v4_vt_max20"] = qqq_sig["vt_max20"]
    scored["v4_dd25_min15"] = qqq_sig["dd25_min15"]
    scored["v4_cap_score_window_ok"] = qqq_sig["cap_score_window_ok"]
    scored["qqq_sma10"] = qqq_sig["sma10"]
    scored["qqq_sma15"] = qqq_sig["sma15"]

    return scored


def classify_regime(
    score: float,
    sahm_value: float | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Clasifica el Growth Macro Score en su régimen y devuelve el Playbook exacto."""
    cfg = config or load_weights_config()
    regimes = cfg["regimes"]
    clamped = float(np.clip(score, 0.0, 100.0)) if score is not None and not math.isnan(score) else 50.0

    selected = regimes[2]  # Neutral por defecto
    for reg in regimes:
        if float(reg["min_score"]) <= clamped <= float(reg["max_score"]) + 1e-6:
            selected = reg
            break

    playbook = str(selected["playbook"])
    sahm_warning = bool(
        sahm_value is not None
        and not math.isnan(sahm_value)
        and sahm_value >= float(cfg.get("thresholds", {}).get("sahm_recession", 0.50))
    )
    return {
        "key": selected["key"],
        "label": selected["label"],
        "color": selected["color"],
        "playbook": playbook,
        "sahm_caution": sahm_warning,
    }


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


def _fmt_signed(val: float | None, suffix: str = "", digits: int = 1) -> str:
    if val is None:
        return "N/D"
    sign = "+" if val > 0 else ""
    return f"{sign}{val:.{digits}f}{suffix}"


def _series_to_points(
    df: pd.DataFrame,
    cols: dict[str, str],
    years: int | None = None,
    stride: int = 1,
    digits: int = 2,
) -> list[dict[str, Any]]:
    """Convierte columnas seleccionadas a lista JSON compacta para Recharts."""
    sub = df
    if years is not None and not df.empty:
        cutoff = df.index[-1] - pd.DateOffset(years=years)
        sub = df[df.index >= cutoff]

    if stride > 1 and len(sub) > stride:
        idx_positions = list(range(0, len(sub), stride))
        if idx_positions[-1] != len(sub) - 1:
            idx_positions.append(len(sub) - 1)
        sub = sub.iloc[idx_positions]

    points: list[dict[str, Any]] = []
    for dt, row in sub.iterrows():
        item: dict[str, Any] = {"date": pd.Timestamp(dt).strftime("%Y-%m-%d")}
        has_any = False
        for out_key, col_name in cols.items():
            v = _clean_float(row[col_name], digits=digits) if col_name in sub.columns else None
            item[out_key] = v
            if v is not None:
                has_any = True
        if has_any:
            points.append(item)
    return points


def _historical_stats(
    series: pd.Series,
    years: int = 5,
) -> dict[str, Any]:
    """Calcula estadísticas causales de tendencia (1M/3M/6M) y posición histórica (mediana y percentil)."""
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return {
            "current": None,
            "delta_1m": None,
            "delta_3m": None,
            "delta_6m": None,
            "median": None,
            "pct": None,
            "span_years": 0,
        }

    last_dt = s.index[-1]
    cutoff = last_dt - pd.DateOffset(years=years)
    window = s[s.index >= cutoff]
    if window.empty:
        window = s

    cur = float(s.iloc[-1])

    def _val_days_ago(days: int) -> float | None:
        target = last_dt - pd.Timedelta(days=days)
        prior = s[s.index <= target]
        if prior.empty:
            return None
        return float(prior.iloc[-1])

    prev_1m = _val_days_ago(30)
    prev_3m = _val_days_ago(90)
    prev_6m = _val_days_ago(180)

    span_days = max(0, int((window.index[-1] - window.index[0]).days))
    span_years = max(1, int(round(span_days / 365.25))) if span_days >= 180 else 0
    if len(window) >= 10:
        arr = window.to_numpy(dtype=float)
        pct = float((np.mean(arr < cur) + 0.5 * np.mean(arr == cur)) * 100.0)
    else:
        pct = None
    median = float(window.median()) if len(window) >= 5 else None

    return {
        "current": cur,
        "delta_1m": (cur - prev_1m) if prev_1m is not None else None,
        "delta_3m": (cur - prev_3m) if prev_3m is not None else None,
        "delta_6m": (cur - prev_6m) if prev_6m is not None else None,
        "median": median,
        "pct": pct,
        "span_years": span_years,
    }


def _pct_band_phrase(pct: float | None, years: int, detail: str = "") -> tuple[str, str]:
    """Devuelve (frase descriptiva, etiqueta corta) de posición respecto al histórico."""
    if pct is None or years <= 0:
        return ("sin historial suficiente para comparativa plurianual", "Sin historial")
    yr_txt = f"{years} año" if years == 1 else f"{years} años"
    p_int = int(round(pct))
    extra = f"; {detail}" if detail else ""
    if pct >= 80.0:
        return (f"en la parte alta de su histórico de {yr_txt} (percentil {p_int}{extra})", f"Parte alta · P{p_int} ({years}A)")
    if pct >= 62.0:
        return (f"por encima de su promedio de los últimos {yr_txt} (percentil {p_int}{extra})", f"Sobre media · P{p_int} ({years}A)")
    if pct <= 20.0:
        return (f"en la parte baja de su histórico de {yr_txt} (percentil {p_int}{extra})", f"Parte baja · P{p_int} ({years}A)")
    if pct <= 38.0:
        return (f"por debajo de su promedio de los últimos {yr_txt} (percentil {p_int}{extra})", f"Bajo media · P{p_int} ({years}A)")
    return (f"en torno a su mediana histórica de {yr_txt} (percentil {p_int}{extra})", f"En media · P{p_int} ({years}A)")


def _classify_trend_3m(
    delta: float | None,
    threshold: float,
    up_text: str,
    down_text: str,
    flat_text: str,
) -> tuple[str, str]:
    """Clasifica un cambio a 3 meses en (frase narrativa, etiqueta corta)."""
    if delta is None:
        return ("sin suficiente referencia trimestral reciente", "Estable")
    if delta >= threshold:
        return (up_text, "Al alza")
    if delta <= -threshold:
        return (down_text, "A la baja")
    return (flat_text, "Estable")


def _compute_historical_anchors(scored: pd.DataFrame) -> list[dict[str, Any]]:
    """Extrae hitos históricos reales del propio score (Mar'20, Oct'22, Jul'24, Abr'25) para el velocímetro."""
    s = scored["growth_macro_score"].dropna()
    if s.empty:
        return []

    episodes = [
        ("Mar'20", "2020-02-15", "2020-04-30", "min", "bear"),
        ("Oct'22", "2022-09-01", "2022-11-15", "min", "bear"),
        ("Jul'24", "2024-06-01", "2024-08-15", "max", "bull"),
        ("Abr'25", "2025-03-01", "2025-05-15", "min", "bear"),
    ]
    anchors: list[dict[str, Any]] = []
    for label, start, end, kind, side in episodes:
        sub = s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]
        if sub.empty:
            continue
        val = float(sub.min() if kind == "min" else sub.max())
        dt = sub.idxmin() if kind == "min" else sub.idxmax()
        anchors.append(
            {
                "label": label,
                "date": pd.Timestamp(dt).strftime("%Y-%m-%d"),
                "score": round(val, 1),
                "bofa_0_10": round(val / 10.0, 1),
                "side": side,
            }
        )
    return anchors


MODULE_SENTIMENT_EXPLANATIONS: dict[str, dict[str, str]] = {
    "liquidity": {
        "why_it_matters": (
            "La liquidez neta de la Reserva Federal (balance menos TGA y RRP, suavizada a 20 sesiones) actúa como "
            "el oxígeno monetario que sostiene el apalancamiento y los múltiplos bursátiles. Junto con el nivel del "
            "índice de condiciones financieras NFCI, mide si el sistema facilita la toma de riesgo o fuerza "
            "desapalancamiento (100% indicadores monetarios y de financiación, sin precios de bolsa)."
        ),
        "fear_signal": (
            "Puntuación baja (inyección neta de liquidez o tensión financiera aguda en NFCI): entorno de soporte "
            "monetario donde suele gestarse el suelo del ciclo."
        ),
        "greed_signal": (
            "Puntuación alta (drenaje persistente de reservas o condiciones excesivamente laxas): aumenta la "
            "fragilidad de los múltiplos y el riesgo de techo; no equivale a señal alcista."
        ),
    },
    "real_rates": {
        "why_it_matters": (
            "El tipo real a 10 años (TIPS), su velocidad de repunte y el diferencial bono 2A frente al tipo oficial "
            "marcan el coste real del capital (100% renta fija, sin bolsa; con la curva 10Y−2Y como contexto de ciclo). "
            "Una lectura alta refleja política monetaria restrictiva que comprime valoraciones y acerca riesgo "
            "de techo, nunca un sesgo alcista para las acciones."
        ),
        "fear_signal": (
            "Puntuación baja (caída de tipos reales y expectativa de recortes de la Fed): alivio monetario que "
            "reduce la presión sobre los múltiplos en zonas de miedo."
        ),
        "greed_signal": (
            "Puntuación alta (tipos reales exigentes, repunte rápido y Fed restrictiva): freno severo a las "
            "valoraciones que aproxima riesgo de corrección o venta."
        ),
    },
    "economic_growth": {
        "why_it_matters": (
            "El pulso de la actividad real (CFNAI, producción industrial, permisos de vivienda y el índice semanal "
            "WEI) junto con el mercado laboral (peticiones iniciales y continuadas CCSA interanuales) ancla las "
            "expectativas de beneficios empresariales. Es un bloque puramente económico sin métricas bursátiles."
        ),
        "fear_signal": (
            "Puntuación baja (contracción económica o deterioro laboral en Sahm/CFNAI/CCSA): miedo a recesión "
            "de beneficios que suele coincidir con suelos de ciclo."
        ),
        "greed_signal": (
            "Puntuación alta (actividad recalentada y empleo muy tenso): alimenta presiones de precios, bloquea "
            "recortes de tipos y acerca momentos de sobrecalentamiento."
        ),
    },
    "inflation": {
        "why_it_matters": (
            "La inflación subyacente (Core PCE y Core CPI en tasa anual y ritmo trimestral anualizado) junto a las "
            "expectativas implícitas en bonos (breakeven a 5 años y expectativa futura 5Y5Y) determinan el margen "
            "real de la Fed. Una puntuación alta significa presión inflacionista y menor red monetaria, es decir, "
            "riesgo para la bolsa y no una señal alcista."
        ),
        "fear_signal": (
            "Puntuación baja (desinflación consolidada cerca del 2% y expectativas ancladas): devuelve margen a "
            "la Fed para estimular y estabilizar el riesgo."
        ),
        "greed_signal": (
            "Puntuación alta (inflación pegajosa o acelerando sobre el objetivo): bloquea el respaldo monetario, "
            "presiona los tipos al alza y aproxima zonas de venta prudente."
        ),
    },
    "price_of_risk": {
        "why_it_matters": (
            "El mercado de crédito corporativo (100% bonos y macro: STLFSI4, Moody's Baa−10Y, encuesta bancaria SLOOS, "
            "exceso de retorno ajustado por duración en deuda corporativa y diferenciales HY, BBB, CCC y dispersión "
            "CCC−HY) mide el precio institucional del riesgo de impago. Polaridad contrarian: puntuación baja "
            "indica estrés crediticio (oportunidad gradual de compra); puntuación alta indica complacencia."
        ),
        "fear_signal": (
            "Puntuación baja (estrés crediticio: spreads ensanchándose, tensión CCC−HY o estrés financiero alto): "
            "miedo institucional que históricamente precede a suelos de mercado."
        ),
        "greed_signal": (
            "Puntuación alta (spreads muy estrechos y financiación laxa): complacencia crediticia con margen "
            "mínimo de seguridad ante cualquier choque económico."
        ),
    },
    "tech_extension": {
        "why_it_matters": (
            "La distancia del Nasdaq-100 y los semiconductores frente a su media de 200 sesiones (ajustada por "
            "volatilidad realizada en fase alcista), el liderazgo Growth frente a Value en 5 años y el impulso táctico "
            "(SMA50 y RSI14) miden cuánto consenso y persecución de tendencia se acumula en los activos de mayor beta."
        ),
        "fear_signal": (
            "Descuento profundo bajo medias de largo plazo, RSI sobrevendido y rotación fuera de Growth: lavado "
            "técnico propio de fases de capitulación."
        ),
        "greed_signal": (
            "Fuerte sobreextensión alcista en tecnología y semiconductores: euforia por persecución de tendencia "
            "con escasos compradores marginales disponibles."
        ),
    },
    "market_breadth": {
        "why_it_matters": (
            "La amplitud suavizada de los 11 sectores de EE. UU. y de 12 mercados internacionales individuales "
            "(ajustados por dólar), junto al impulso equiponderado RSP/SPY y QQQE/QQQ, revela si el apetito por "
            "riesgo es generalizado o se concentra peligrosamente en pocas megacaps."
        ),
        "fear_signal": (
            "Participación sectorial y global desplomada bajo su media de 200 sesiones: liquidación indiscriminada "
            "típica de suelos de pánico."
        ),
        "greed_signal": (
            "Sobrecompra generalizada o máximos estrechos con divergencia bajista: euforia saturada o liderazgo "
            "frágil propenso a correcciones."
        ),
    },
    "volatility": {
        "why_it_matters": (
            "La volatilidad implícita del Nasdaq (^VXN), la estructura temporal suavizada del VIX (EMA 3 días) y "
            "la semivolatilidad bajista a 20 días del QQQ (que separa caídas bruscas de rallies verticales) reflejan "
            "en tiempo real cuánto pagan los inversores por protegerse y si el miedo está acelerando o agotándose."
        ),
        "fear_signal": (
            "Volatilidad implícita y bajista disparadas con curva invertida (backwardation): pánico agudo y "
            "demanda forzada de cobertura propios de suelos tácticos."
        ),
        "greed_signal": (
            "Volatilidad comprimida, caídas mínimas y contango profundo: complacencia extrema, coberturas baratas "
            "y elevada vulnerabilidad a repuntes bruscos."
        ),
    },
    "cyclicals_defensives": {
        "why_it_matters": (
            "La rotación relativa entre sectores cíclicos (incluida comunicación XLC) y defensivos en 3 años, "
            "tecnología frente a consumo básico (XLK/XLP), bolsa frente a bonos (SPY/IEF), pequeñas frente a grandes "
            "(IWM/SPY) y emergentes (EEM/SPY) contrasta dónde asigna realmente el capital institucional."
        ),
        "fear_signal": (
            "Refugio intenso en consumo básico, utilities, salud y bonos del Tesoro: posicionamiento defensivo "
            "que refleja aversión al riesgo elevada."
        ),
        "greed_signal": (
            "Rotación agresiva hacia cíclicos, tecnología, small caps y bolsa frente a bonos: apetito por riesgo "
            "saturado y concurrido."
        ),
    },
}


def build_dashboard_payload(
    scored: pd.DataFrame,
    metadata: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construye el JSON completo con 9 módulos agrupados (70% Macro / 30% Mercado) y contexto histórico."""
    cfg = config or load_weights_config()
    weights = cfg["weights"]
    module_groups = cfg.get("module_groups", {})
    ew_cfg = cfg["early_warning_tech"]
    th = cfg.get("thresholds", {})
    zone_cfg = cfg.get("zone_thresholds", {})
    cap_max = float(zone_cfg.get("capitulation_max", 25.0))
    euph_min = float(zone_cfg.get("euphoria_min", 76.0))

    valid_scores = scored.dropna(subset=["growth_macro_score"])
    if valid_scores.empty:
        raise ValueError("No hay suficientes datos históricos para calcular el Growth Macro Score.")

    last_dt = valid_scores.index[-1]
    latest = scored.loc[last_dt]
    prev_1w = valid_scores.iloc[-6] if len(valid_scores) >= 6 else latest
    prev_1m = valid_scores.iloc[-22] if len(valid_scores) >= 22 else latest

    score_now = _clean_float(latest["growth_macro_score"], 1) or 50.0
    bofa_0_10 = round(score_now / 10.0, 1)
    score_1w_delta = _clean_float(score_now - float(prev_1w["growth_macro_score"]), 1)
    score_1m_delta = _clean_float(score_now - float(prev_1m["growth_macro_score"]), 1)

    macro_sub_now = _clean_float(latest.get("macro_subscore"), 1)
    market_sub_now = _clean_float(latest.get("market_subscore"), 1)
    macro_weight_pct = int(
        round(sum(float(w) for k, w in weights.items() if module_groups.get(k, "macro") == "macro") * 100)
    )
    market_weight_pct = 100 - macro_weight_pct
    macro_market_div = (
        _clean_float(market_sub_now - macro_sub_now, 1)
        if (macro_sub_now is not None and market_sub_now is not None)
        else None
    )

    sahm_now = _clean_float(latest.get("sahm"), 2)
    regime = classify_regime(score_now, sahm_value=sahm_now, config=cfg)

    # Checklist V4 de Alerta Temprana Tech (extensión + freno impulso/vol + choque macro/tipos + fragilidad interna)
    v4_cfg = cfg.get("alerts_v4") or {}
    amber_min_cfg = float(v4_cfg.get("amber_min", ew_cfg.get("min_score", 70.0)))
    amber_mkt_cfg = float(v4_cfg.get("amber_mkt_min", ew_cfg.get("min_market_score", 70.0)))
    amber_qd_cfg = float(v4_cfg.get("amber_qd_min", ew_cfg.get("qqq_min_sma200_pct", 11.0)))
    amber_persist_cfg = int(v4_cfg.get("amber_persist", ew_cfg.get("persist_days", 2)))
    post_cap_days_cfg = int(v4_cfg.get("post_cap_grace_days", ew_cfg.get("post_cap_cooldown_days", 63)))

    qqq_dist = _clean_float(latest.get("qqq_dist_sma200_pct"), 1)
    smh_dist = _clean_float(latest.get("smh_dist_sma200_pct"), 1)
    vxn_now = _clean_float(latest.get("vxn"), 1)
    vix_term_now = _clean_float(latest.get("vix_term_ratio"), 2)
    liq_3m_pct = _clean_float(latest.get("net_liq_roc_3m_pct"), 1)
    dfii10_now = _clean_float(latest.get("dfii10"), 2)
    dfii10_shock = _clean_float(latest.get("dfii10_max_shock_bp"), 0)
    iwf_iwd_now = _clean_float(latest.get("iwf_iwd_2y_minmax"), 0)
    smh_qqq_1m_now = _clean_float(latest.get("smh_qqq_roc_1m_pct"), 1)
    div_now = bool(latest["breadth_bearish_divergence"]) if pd.notna(latest.get("breadth_bearish_divergence")) else False
    gate_met_now = bool(latest["ew_regime_gate_met"]) if pd.notna(latest.get("ew_regime_gate_met")) else True
    cycle_mature_now = bool(latest["cycle_mature_post_cap"]) if pd.notna(latest.get("cycle_mature_post_cap")) else True

    scored_upto_last = scored.loc[:last_dt]
    qqq_px_s = _col_or_nan(scored_upto_last, "price_qqq")
    qqq_sma10_s = qqq_px_s.rolling(10, min_periods=5).mean()
    qqq_vs_sma10_pct = (
        _clean_float(((float(qqq_px_s.iloc[-1]) / float(qqq_sma10_s.iloc[-1])) - 1.0) * 100.0, 2)
        if not qqq_px_s.empty and pd.notna(qqq_px_s.iloc[-1]) and pd.notna(qqq_sma10_s.iloc[-1]) and float(qqq_sma10_s.iloc[-1]) > 0
        else None
    )
    vxn_col_s = _col_or_nan(scored_upto_last, "vxn")
    vxn_min10_s = vxn_col_s.rolling(10, min_periods=5).min()
    vxn_lift_pct = (
        _clean_float(((float(vxn_col_s.iloc[-1]) / float(vxn_min10_s.iloc[-1])) - 1.0) * 100.0, 0)
        if not vxn_col_s.empty and pd.notna(vxn_col_s.iloc[-1]) and pd.notna(vxn_min10_s.iloc[-1]) and float(vxn_min10_s.iloc[-1]) > 0
        else None
    )

    stall_reading_parts = []
    if qqq_vs_sma10_pct is not None:
        stall_reading_parts.append(f"QQQ {_fmt_signed(qqq_vs_sma10_pct, '%')} vs SMA10")
    if vxn_now is not None:
        lift_txt = f" ({vxn_lift_pct:+.0f}% vs mín10d)" if vxn_lift_pct is not None else ""
        stall_reading_parts.append(f"^VXN {vxn_now:.1f}{lift_txt}")

    rates_reading_parts = [f"Liq 3M {_fmt_signed(liq_3m_pct, '%')}"]
    if dfii10_shock is not None:
        rates_reading_parts.append(f"DFII10 {_fmt_signed(dfii10_shock, ' pb', 0)}")
    if dfii10_now is not None:
        rates_reading_parts.append(f"real {dfii10_now:.2f}%")

    frag_reading_parts = [f"Div. QQQE: {'Sí' if div_now else 'No'}"]
    if smh_qqq_1m_now is not None:
        frag_reading_parts.append(f"SMH/QQQ {_fmt_signed(smh_qqq_1m_now, '%')} 1M")
    if iwf_iwd_now is not None:
        frag_reading_parts.append(f"IWF/IWD {iwf_iwd_now:.0f}/100")

    early_warning = {
        "active": bool(latest["tech_early_warning"]),
        "conditions_met": int(latest["ew_conditions_met"]),
        "required": 2,
        "min_score": amber_min_cfg,
        "min_macro_score": float(ew_cfg.get("min_macro_score", 70.0)),
        "min_market_score": amber_mkt_cfg,
        "persist_days": amber_persist_cfg,
        "post_cap_cooldown_days": post_cap_days_cfg,
        "cycle_mature": cycle_mature_now,
        "regime_gate_met": gate_met_now,
        "badge_label": "Alerta Temprana Tech V4",
        "conditions": [
            {
                "id": "extension",
                "label": (
                    f"Sobreextensión Tech: QQQ ≥ +{amber_qd_cfg:.0f}% sobre SMA200"
                ),
                "met": bool(latest["ew_cond_1_extension"]),
                "reading": f"QQQ {_fmt_signed(qqq_dist, '%')} · SMH {_fmt_signed(smh_dist, '%')}",
            },
            {
                "id": "momentum_stall",
                "label": (
                    "Freno de impulso o repunte de vol.: cierre < SMA10 o ^VXN ≥ +15% vs mínimo 10d"
                ),
                "met": bool(latest["ew_cond_2_vxn"]),
                "reading": " · ".join(stall_reading_parts) if stall_reading_parts else "N/D",
            },
            {
                "id": "liq_rates",
                "label": (
                    "Choque macro/tipos: Liquidez Neta 3M < -2,2% o DFII10 shock ≥ +30 pb"
                ),
                "met": bool(latest["ew_cond_3_liq_rates"]),
                "reading": " · ".join(rates_reading_parts),
            },
            {
                "id": "breadth_growth",
                "label": (
                    f"Fragilidad interna: divergencia QQQE/QQQ, SMH/QQQ débil o concentración IWF/IWD > {ew_cfg['iwf_iwd_above']:.0f} estrechándose"
                ),
                "met": bool(latest["ew_cond_4_breadth_growth"]),
                "reading": " · ".join(frag_reading_parts),
            },
        ],
    }

    red_active = bool(latest.get("euphoria_confirmed", False))
    amber_active = bool(latest.get("tech_early_warning", False)) and not red_active
    cap_active = bool(latest.get("capitulation_confirmed", False)) and not red_active and not amber_active
    tac_active = bool(latest.get("bull_v_washout", False)) and not red_active and not amber_active and not cap_active
    green_active = cap_active or tac_active
    if red_active:
        active_signal_state: dict[str, Any] = {
            "signal": "red",
            "subtype": "euphoria_confirmed",
            "label": "Euforia Confirmada · Reducir Riesgo",
            "tone": "red",
        }
    elif amber_active:
        active_signal_state = {
            "signal": "amber",
            "subtype": "tech_early_warning",
            "label": "Alerta Temprana Tech · Vigilar Techos",
            "tone": "amber",
        }
    elif cap_active:
        active_signal_state = {
            "signal": "green",
            "subtype": "capitulation_confirmed",
            "label": "Capitulación Confirmada · Compra Estructural",
            "tone": "green",
        }
    elif tac_active:
        active_signal_state = {
            "signal": "green",
            "subtype": "tactical_washout_buy",
            "label": "Lavado Táctico en V · Recompra Escalonada",
            "tone": "green",
        }
    else:
        active_signal_state = {
            "signal": "none",
            "subtype": "none",
            "label": f"Sin señal táctica extrema · Régimen {regime['label']}",
            "tone": "slate",
        }
    active_signal_state["red_active"] = red_active
    active_signal_state["amber_active"] = amber_active
    active_signal_state["green_active"] = green_active
    active_signal_state["capitulation_confirmed"] = cap_active
    active_signal_state["tactical_washout_buy"] = tac_active
    active_signal_state.update(
        build_signal_score_disclaimer(
            active_signal_state.get("signal"),
            active_signal_state.get("subtype"),
            score_now,
            macro_score=macro_sub_now,
            cap_max=cap_max,
            euph_min=euph_min,
        )
    )

    def _meta_tags(
        mod_id: str,
        pillar_3p: str,
        pillar_label: str,
        score_val: float | None,
    ) -> dict[str, Any]:
        cat = module_groups.get(mod_id, "macro")
        return {
            "category": cat,
            "category_label": "Macro" if cat == "macro" else "Mercado & Posicionamiento",
            "pillar_3p": pillar_3p,
            "pillar_label": pillar_label,
            "sentiment": classify_module_sentiment(mod_id, score_val, cap_max=cap_max, euph_min=euph_min),
            "sentiment_explanation": dict(MODULE_SENTIMENT_EXPLANATIONS[mod_id]),
        }

    # ==================================================================
    # BLOQUE A — MACROECONOMÍA (M1–M5 · 65%)
    # ==================================================================

    # --- M1: Liquidez Neta y Condiciones Financieras (18%) ---
    m1_score = _clean_float(latest.get("score_liquidity"), 1)
    net_liq_now = _clean_float(latest.get("net_liquidity_bn"), 0)
    net_liq_chg_bn = _clean_float(latest.get("net_liq_chg_3m_bn"), 0)
    nfci_now = _clean_float(latest.get("nfci"), 2)
    liq_hist = _historical_stats(_col_or_nan(scored, "net_liquidity_bn"), years=5)
    nfci_hist = _historical_stats(_col_or_nan(scored, "nfci"), years=5)

    if net_liq_now is not None:
        if liq_3m_pct is not None and liq_3m_pct <= -1.5:
            m1_sit = (
                f"La liquidez neta de la Reserva Federal se sitúa en ${net_liq_now:,.0f}B y viene drenando "
                f"({_fmt_signed(liq_3m_pct, '%')} en 3 meses), lo que suele restar combustible a los múltiplos tecnológicos."
            )
            m1_trend_tag = "Contrayéndose"
        elif liq_3m_pct is not None and liq_3m_pct >= 1.5:
            m1_sit = (
                f"La liquidez neta de la Fed avanza hasta ${net_liq_now:,.0f}B ({_fmt_signed(liq_3m_pct, '%')} en 3 meses), "
                "aportando un colchón monetario favorable para los activos de riesgo."
            )
            m1_trend_tag = "Expandiéndose"
        else:
            m1_sit = (
                f"La liquidez neta de la Fed se mantiene prácticamente estable en ${net_liq_now:,.0f}B "
                f"({_fmt_signed(liq_3m_pct, '%')} en 3 meses), sin drenajes bruscos ni inyecciones extraordinarias."
            )
            m1_trend_tag = "Estable"

        if nfci_now is not None:
            nfci_state = (
                "condiciones financieras holgadas (sin tensión bancaria ni de crédito)"
                if nfci_now < -0.20
                else ("condiciones financieras restrictivas que reflejan tensión en el sistema" if nfci_now > 0.0 else "condiciones financieras equilibradas")
            )
            nfci_med_txt = (
                f" frente a una mediana de {nfci_hist['median']:+.2f} en los últimos {nfci_hist['span_years']} años"
                if (nfci_hist["median"] is not None and nfci_hist["span_years"] > 0)
                else ""
            )
            m1_nfci_clause = f" El índice NFCI ({nfci_now:+.2f}) apunta a {nfci_state}{nfci_med_txt}."
        else:
            m1_nfci_clause = ""

        liq_detail = (
            f"mediana {liq_hist['span_years']}A: ${liq_hist['median']:,.0f}B"
            if (liq_hist["median"] is not None and liq_hist["span_years"] > 0)
            else ""
        )
        liq_band_txt, liq_hist_tag = _pct_band_phrase(liq_hist["pct"], liq_hist["span_years"], detail=liq_detail)
        m1_tac = (
            " Mientras no haya drenaje brusco de liquidez, las correcciones suelen ser más ordenadas y recuperables una vez ceden los tipos."
            if (liq_3m_pct is None or liq_3m_pct > -1.5)
            else " Tácticamente, un drenaje de liquidez frena los rebotes en tech y aconseja espaciar compras o recortar en fuerza."
        )
        m1_hist_clause = f" En perspectiva histórica, el saldo de liquidez se encuentra {liq_band_txt}.{m1_tac}"
        m1_note = (m1_sit + m1_nfci_clause + m1_hist_clause).strip()
    else:
        m1_note = "Datos de liquidez neta y condiciones financieras en actualización."
        m1_trend_tag = "Sin datos"
        liq_hist_tag = "Sin historial"

    module_1 = {
        "id": "liquidity",
        "number": 1,
        "title": "Liquidez Neta y Condiciones Financieras",
        "subtitle": "Dinero disponible en el sistema financiero (balance Fed menos Tesoro y Reverse Repo) y tensión financiera (NFCI)",
        "weight": weights["liquidity"],
        "score": m1_score,
        **_meta_tags("liquidity", "Policy", "Política monetaria", m1_score),
        "kpis": {
            "net_liquidity_bn": net_liq_now,
            "net_liq_roc_3m_pct": liq_3m_pct,
            "net_liq_chg_3m_bn": net_liq_chg_bn,
            "nfci": nfci_now,
            "walcl_bn": _clean_float(latest.get("walcl_bn"), 0),
            "tga_bn": _clean_float(latest.get("tga_bn"), 0),
            "rrp_bn": _clean_float(latest.get("rrp_bn"), 0),
        },
        "interpretation": m1_note,
        "section_analysis": {
            "paragraph": m1_note,
            "trend_label": m1_trend_tag,
            "history_label": liq_hist_tag,
        },
        "series": _series_to_points(
            scored,
            {
                "net_liquidity_bn": "net_liquidity_bn",
                "roc_3m_pct": "net_liq_roc_3m_pct",
                "nfci": "nfci",
                "score": "score_liquidity",
            },
            years=5,
            stride=2,
            digits=2,
        ),
    }

    # --- M2: Política Monetaria y Tipos Reales (16%) ---
    m2_score = _clean_float(latest.get("score_real_rates"), 1)
    dfii10_now = _clean_float(latest.get("dfii10"), 2)
    dfii10_1m = _clean_float(latest.get("dfii10_chg_1m_bp"), 0)
    dfii10_3m = _clean_float(latest.get("dfii10_chg_3m_bp"), 0)
    t10y2y_now = _clean_float(latest.get("t10y2y"), 2)
    effr_now = _clean_float(latest.get("effr"), 2)
    dgs2_now = _clean_float(latest.get("dgs2"), 2)
    policy_spread_now = _clean_float(latest.get("policy_spread_bp"), 0)
    policy_stance_now = str(latest.get("policy_stance_label", "Neutral"))
    cycle_now = str(latest.get("cycle_label", "Expansión"))
    dfii_hist = _historical_stats(_col_or_nan(scored, "dfii10"), years=5)

    if dfii10_now is not None:
        rates_trend_phrase, m2_trend_tag = _classify_trend_3m(
            dfii10_3m,
            threshold=20.0,
            up_text="han repuntado en el último trimestre",
            down_text="han cedido en el último trimestre, aliviando el coste real del capital",
            flat_text="se han movido de forma lateral en el último trimestre",
        )
        if cycle_now == "Alerta Recesión" and sahm_now is not None:
            m2_sit = (
                f"La Regla de Sahm ({sahm_now:.2f}) activa cautela recesiva mientras el tipo real a 10 años cotiza en {dfii10_now:.2f}%, "
                f"y los tipos reales {rates_trend_phrase}."
            )
        elif cycle_now == "Presión de Tipos":
            m2_sit = (
                f"El tipo real a 10 años alcanza el {dfii10_now:.2f}% tras un repunte acelerado ({_fmt_signed(dfii10_3m, ' pb', 0)} en 3 meses), "
                "un ritmo de subida que históricamente comprime múltiplos en tecnología."
            )
            m2_trend_tag = "Repunte rápido"
        elif dfii10_now >= 2.25:
            m2_sit = (
                f"El tipo real a 10 años cotiza en un nivel exigente del {dfii10_now:.2f}% (freno directo para los múltiplos de crecimiento y tech), "
                f"y {rates_trend_phrase} ({_fmt_signed(dfii10_3m, ' pb', 0)})."
            )
        elif dfii10_now <= 1.25:
            m2_sit = (
                f"El tipo real a 10 años se sitúa en un nivel acomodaticio del {dfii10_now:.2f}% y {rates_trend_phrase}."
            )
        else:
            m2_sit = (
                f"El tipo real a 10 años se ubica en {dfii10_now:.2f}% y {rates_trend_phrase}."
            )

        if policy_spread_now is not None:
            if policy_spread_now <= -40:
                pol_desc = f" El mercado de bonos descuenta recortes de la Fed (sesgo dovish, DGS2−EFFR {policy_spread_now:+.0f} pb)."
            elif policy_spread_now >= 40:
                pol_desc = (
                    f" El mercado descuenta una Fed restrictiva (sesgo hawkish, DGS2−EFFR {policy_spread_now:+.0f} pb): "
                    "no hay rescate monetario inmediato y un suelo sostenible en tech requerirá que el tipo real ceda o el bono 2A vuelva hacia el tipo oficial."
                )
            else:
                pol_desc = f" Las expectativas sobre la Fed se mantienen en tono neutral (bono 2A alineado con el tipo oficial)."
        else:
            pol_desc = ""

        curve_desc = ""
        if t10y2y_now is not None:
            curve_desc = (
                " La curva 10Y-2Y sigue invertida (señal clásica de política monetaria exigente)."
                if t10y2y_now < 0
                else f" La curva 10Y-2Y presenta pendiente positiva ({t10y2y_now:+.2f}%)."
            )

        dfii_detail = (
            f"mediana {dfii_hist['span_years']}A: {dfii_hist['median']:.2f}%"
            if (dfii_hist["median"] is not None and dfii_hist["span_years"] > 0)
            else ""
        )
        dfii_band_txt, m2_hist_tag = _pct_band_phrase(dfii_hist["pct"], dfii_hist["span_years"], detail=dfii_detail)
        m2_note = f"{m2_sit}{pol_desc}{curve_desc} Frente a su historial, el tipo real está {dfii_band_txt}."
    else:
        m2_note = "Datos de política monetaria y tipos reales en actualización."
        m2_trend_tag = "Sin datos"
        m2_hist_tag = "Sin historial"

    module_2 = {
        "id": "real_rates",
        "number": 2,
        "title": "Política Monetaria y Tipos Reales",
        "subtitle": "Coste real del dinero a 10 años (TIPS), pendiente de la curva y expectativas de tipos de la Reserva Federal",
        "weight": weights["real_rates"],
        "score": m2_score,
        **_meta_tags("real_rates", "Policy", "Política monetaria", m2_score),
        "cycle_label": cycle_now,
        "policy_stance": policy_stance_now,
        "kpis": {
            "dfii10": dfii10_now,
            "dfii10_chg_1m_bp": dfii10_1m,
            "dfii10_chg_3m_bp": dfii10_3m,
            "t10y2y": t10y2y_now,
            "effr": effr_now,
            "dgs2": dgs2_now,
            "policy_spread_bp": policy_spread_now,
            "sahm": sahm_now,
        },
        "interpretation": m2_note.strip(),
        "section_analysis": {
            "paragraph": m2_note.strip(),
            "trend_label": m2_trend_tag,
            "history_label": m2_hist_tag,
        },
        "series": _series_to_points(
            scored,
            {
                "dfii10": "dfii10",
                "chg_3m_bp": "dfii10_chg_3m_bp",
                "t10y2y": "t10y2y",
                "effr": "effr",
                "dgs2": "dgs2",
                "policy_spread_bp": "policy_spread_bp",
                "sahm": "sahm",
                "score": "score_real_rates",
            },
            years=5,
            stride=2,
            digits=2,
        ),
    }

    # --- M3: Crecimiento Económico, Actividad y Empleo (14%) ---
    m3_score = _clean_float(latest.get("score_economic_growth"), 1)
    cfnai_now = _clean_float(latest.get("cfnai"), 2)
    indpro_yoy_now = _clean_float(latest.get("indpro_yoy_pct"), 1)
    permit_yoy_now = _clean_float(latest.get("permit_yoy_pct"), 1)
    wei_now = _clean_float(latest.get("wei"), 2)
    wei_4w_now = _clean_float(latest.get("wei_4w_ma"), 2)
    wei_chg_3m_now = _clean_float(latest.get("wei_chg_3m"), 2)
    icsa_4w_now = _clean_float(latest.get("icsa_4w_ma"), 0)
    icsa_vs_min_now = _clean_float(latest.get("icsa_vs_52w_min_pct"), 1)
    cfnai_hist = _historical_stats(_col_or_nan(scored, "cfnai"), years=5)

    if cfnai_now is not None and icsa_4w_now is not None and sahm_now is not None:
        if sahm_now >= 0.50 or cfnai_now <= -0.70:
            growth_sit = "La economía muestra señales claras de contracción o riesgo recesivo, una fase históricamente asociada a suelos de mercado."
        elif cfnai_now >= 0.50:
            growth_sit = "La actividad económica avanza a un ritmo sobrecalentado, lo que suele dificultar que la Fed relaje condiciones monetarias."
        elif cfnai_now < -0.25 or (icsa_vs_min_now is not None and icsa_vs_min_now >= 20.0):
            growth_sit = "La economía estadounidense atraviesa una desaceleración moderada, con menor tracción industrial o cierto enfriamiento laboral."
        else:
            growth_sit = "La actividad económica crece cerca de su ritmo tendencial, con un mercado laboral todavía resistente y sin señales de recalentamiento."

        cfnai_trend_phrase, m3_trend_tag = _classify_trend_3m(
            cfnai_hist["delta_3m"],
            threshold=0.15,
            up_text="ha ganado tracción en los últimos meses",
            down_text="ha ido perdiendo impulso de forma gradual en los últimos meses",
            flat_text="se mantiene estable en los últimos meses",
        )
        wei_clause = (
            f" En alta frecuencia, el índice semanal WEI marca {wei_now:+.2f}%"
            + (f" (media 4S {wei_4w_now:+.2f}%)." if wei_4w_now is not None else ".")
            if wei_now is not None
            else ""
        )
        m3_trend_clause = (
            f" El índice agregado de actividad (CFNAI en {cfnai_now:+.2f}) {cfnai_trend_phrase}, "
            f"con el paro semanal en {icsa_4w_now:.0f}k solicitudes y la Regla de Sahm en {sahm_now:.2f} "
            f"({'por encima' if sahm_now >= 0.50 else 'lejos'} del umbral recesivo de 0,50)."
            + wei_clause
        )
        cfnai_band_txt, m3_hist_tag = _pct_band_phrase(
            cfnai_hist["pct"], cfnai_hist["span_years"], detail="0,00 = crecimiento medio histórico"
        )
        m3_tac = (
            " Si la bolsa cae mientras el empleo y la actividad aguantan, suele tratarse de un ajuste de múltiplos (rebote más rápido) y no de un mercado bajista recesivo."
            if (sahm_now < 0.50 and cfnai_now > -0.40)
            else " Con enfriamiento económico o riesgo recesivo, los suelos tardan más en cuajar: espaciar las compras 3–4 semanas."
        )
        m3_hist_clause = f" Comparado con su evolución reciente, el pulso económico se sitúa {cfnai_band_txt}.{m3_tac}"
        m3_note = (growth_sit + m3_trend_clause + m3_hist_clause).strip()
    else:
        m3_note = "Indicadores de crecimiento económico y empleo en actualización."
        m3_trend_tag = "Sin datos"
        m3_hist_tag = "Sin historial"

    module_3 = {
        "id": "economic_growth",
        "number": 3,
        "title": "Crecimiento Económico, Actividad y Empleo",
        "subtitle": "Salud de la economía real: actividad agregada (85 indicadores), pulso semanal WEI, industria, vivienda y mercado laboral de EE. UU.",
        "weight": weights["economic_growth"],
        "score": m3_score,
        **_meta_tags("economic_growth", "Profits", "Economía real", m3_score),
        "kpis": {
            "cfnai": cfnai_now,
            "indpro_yoy_pct": indpro_yoy_now,
            "permit_yoy_pct": permit_yoy_now,
            "wei": wei_now,
            "wei_4w_ma": wei_4w_now,
            "wei_chg_3m": wei_chg_3m_now,
            "icsa_4w_k": icsa_4w_now,
            "icsa_vs_52w_min_pct": icsa_vs_min_now,
            "icsa_yoy_pct": _clean_float(latest.get("icsa_yoy_pct"), 1),
            "ccsa_4w_k": _clean_float(latest.get("ccsa_4w_ma"), 0),
            "ccsa_yoy_pct": _clean_float(latest.get("ccsa_yoy_pct"), 1),
            "sahm": sahm_now,
        },
        "interpretation": m3_note,
        "section_analysis": {
            "paragraph": m3_note,
            "trend_label": m3_trend_tag,
            "history_label": m3_hist_tag,
        },
        "series": _series_to_points(
            scored,
            {
                "cfnai": "cfnai",
                "wei": "wei",
                "sahm": "sahm",
                "indpro_yoy": "indpro_yoy_pct",
                "permit_yoy": "permit_yoy_pct",
                "icsa_4w_k": "icsa_4w_ma",
                "score": "score_economic_growth",
            },
            years=5,
            stride=2,
            digits=2,
        ),
    }

    # --- M4: Inflación y Expectativas de Precios (10%) ---
    m4_score = _clean_float(latest.get("score_inflation"), 1)
    pce_yoy_now = _clean_float(latest.get("core_pce_yoy_pct"), 2)
    pce_3m_now = _clean_float(latest.get("core_pce_3m_ann_pct"), 2)
    cpi_yoy_now = _clean_float(latest.get("core_cpi_yoy_pct"), 2)
    t5yie_now = _clean_float(latest.get("t5yie"), 2)
    t10yie_now = _clean_float(latest.get("t10yie"), 2)
    t5yifr_now = _clean_float(latest.get("t5yifr"), 2)
    t5yie_3m_bp = _clean_float(latest.get("t5yie_chg_3m_bp"), 0)
    pce_hist = _historical_stats(_col_or_nan(scored, "core_pce_yoy_pct"), years=5)

    if pce_yoy_now is not None and cpi_yoy_now is not None and t5yie_now is not None and t5yifr_now is not None and pce_3m_now is not None:
        if pce_yoy_now >= 2.8 or t5yie_now >= 2.6:
            infl_sit = (
                f"La inflación subyacente (Core PCE en {pce_yoy_now:.2f}% interanual) sigue claramente por encima del objetivo del 2,0% de la Fed, "
                "quitando margen para un rescate monetario rápido (sin «put» inmediata de la Fed)."
            )
        elif pce_yoy_now <= 2.1 and t5yie_now <= 2.2:
            infl_sit = (
                f"La inflación subyacente (Core PCE en {pce_yoy_now:.2f}%) se ha consolidado cerca del objetivo del 2,0%, "
                "ofreciendo un telón de fondo cómodo para la política monetaria y los múltiplos de crecimiento."
            )
        else:
            infl_sit = (
                f"La inflación subyacente (Core PCE en {pce_yoy_now:.2f}%) permanece contenida aunque todavía algo por encima del objetivo del 2,0%, "
                f"con expectativas de mercado a 5 años ({t5yie_now:.2f}%) razonablemente ancladas."
            )

        pce_momentum = pce_3m_now - pce_yoy_now
        if pce_momentum >= 0.30 or (t5yie_3m_bp is not None and t5yie_3m_bp >= 20):
            infl_trend = (
                f" A corto plazo, el ritmo anualizado de 3 meses ({pce_3m_now:.2f}%) apunta a un repunte de presiones de precios."
            )
            m4_trend_tag = "Repuntando"
        elif pce_momentum <= -0.30 or (t5yie_3m_bp is not None and t5yie_3m_bp <= -20):
            infl_trend = (
                f" La inercia reciente es favorable: el ritmo de 3 meses ({pce_3m_now:.2f}%) corre por debajo de la tasa anual, reforzando la tendencia desinflacionaria."
            )
            m4_trend_tag = "Desacelerando"
        else:
            infl_trend = (
                f" La tendencia de los últimos meses es lateral, con el ritmo trimestral ({pce_3m_now:.2f}%) alineado con la tasa anual."
            )
            m4_trend_tag = "Estable"

        pce_detail = (
            f"mediana {pce_hist['span_years']}A: {pce_hist['median']:.2f}%"
            if (pce_hist["median"] is not None and pce_hist["span_years"] > 0)
            else ""
        )
        pce_band_txt, m4_hist_tag = _pct_band_phrase(pce_hist["pct"], pce_hist["span_years"], detail=pce_detail)
        m4_tac = (
            " Lectura táctica: con inflación pegajosa conviene espaciar los tramos de compra en correcciones y vigilar si el ritmo 3M vuelve por debajo del 2,8% como catalizador de giro."
            if pce_yoy_now >= 2.8
            else " Lectura táctica: unas expectativas contenidas (T5YIE en " + f"{t5yie_now:.2f}%) permiten que los rebotes en bolsa sean más sostenibles."
        )
        m4_note = f"{infl_sit}{infl_trend} Respecto a los últimos años, el nivel actual se ubica {pce_band_txt}.{m4_tac}"
    else:
        m4_note = "Datos de inflación y expectativas de precios en actualización."
        m4_trend_tag = "Sin datos"
        m4_hist_tag = "Sin historial"

    module_4 = {
        "id": "inflation",
        "number": 4,
        "title": "Inflación y Expectativas de Precios",
        "subtitle": "Inflación subyacente (Core PCE y Core CPI) frente al objetivo del 2% y expectativas descontadas por el mercado de bonos",
        "weight": weights["inflation"],
        "score": m4_score,
        **_meta_tags("inflation", "Policy", "Inflación y precios", m4_score),
        "kpis": {
            "core_pce_yoy_pct": pce_yoy_now,
            "core_pce_3m_ann_pct": pce_3m_now,
            "core_cpi_yoy_pct": cpi_yoy_now,
            "core_cpi_3m_ann_pct": _clean_float(latest.get("core_cpi_3m_ann_pct"), 2),
            "t5yie": t5yie_now,
            "t10yie": t10yie_now,
            "t5yifr": t5yifr_now,
            "t5yie_chg_3m_bp": t5yie_3m_bp,
        },
        "interpretation": m4_note,
        "section_analysis": {
            "paragraph": m4_note,
            "trend_label": m4_trend_tag,
            "history_label": m4_hist_tag,
        },
        "series": _series_to_points(
            scored,
            {
                "core_pce_yoy": "core_pce_yoy_pct",
                "core_pce_3m_ann": "core_pce_3m_ann_pct",
                "core_cpi_yoy": "core_cpi_yoy_pct",
                "t5yie": "t5yie",
                "t5yifr": "t5yifr",
                "score": "score_inflation",
            },
            years=5,
            stride=2,
            digits=2,
        ),
    }

    # --- M5: Estrés Crediticio y Financiero (12%) ---
    m5_score = _clean_float(latest.get("score_price_of_risk"), 1)
    hy_now = _clean_float(latest.get("hy_oas_bp"), 0)
    hy_1m = _clean_float(latest.get("hy_chg_1m_bp"), 0)
    hy_3m = _clean_float(latest.get("hy_chg_3m_bp"), 0)
    hy_pct = _clean_float(latest.get("hy_pct_10y"), 0)
    hy_med = _clean_float(latest.get("hy_median_hist_bp"), 0)

    bbb_now = _clean_float(latest.get("bbb_oas_bp"), 0)
    bbb_1m = _clean_float(latest.get("bbb_chg_1m_bp"), 0)
    bbb_3m = _clean_float(latest.get("bbb_chg_3m_bp"), 0)
    bbb_pct = _clean_float(latest.get("bbb_pct_10y"), 0)
    bbb_med = _clean_float(latest.get("bbb_median_hist_bp"), 0)

    ccc_now = _clean_float(latest.get("ccc_oas_bp"), 0)
    ccc_1m = _clean_float(latest.get("ccc_chg_1m_bp"), 0)
    ccc_3m = _clean_float(latest.get("ccc_chg_3m_bp"), 0)
    ccc_pct = _clean_float(latest.get("ccc_pct_10y"), 0)
    ccc_med = _clean_float(latest.get("ccc_median_hist_bp"), 0)

    baa10y_now = _clean_float(latest.get("baa10y_bp"), 0)
    baa10y_3m = _clean_float(latest.get("baa10y_chg_3m_bp"), 0)
    baa10y_pct = _clean_float(latest.get("baa10y_pct_10y"), 0)
    baa10y_med = _clean_float(latest.get("baa10y_median_10y_bp"), 0)

    stlfsi_now = _clean_float(latest.get("stlfsi4"), 2)
    sloos_now = _clean_float(latest.get("sloos_ci"), 1)
    hyg_ief_now = _clean_float(latest.get("hyg_ief_2y_minmax"), 0)
    emb_ief_now = _clean_float(latest.get("emb_ief_2y_minmax"), 0)

    hy_buy_th = float(th.get("hy_priority_buy_bp", 500.0))
    bbb_buy_th = float(th.get("bbb_priority_buy_bp", 130.0))
    ccc_buy_th = float(th.get("ccc_priority_buy_bp", 1200.0))
    stlfsi_buy_th = float(th.get("stlfsi_stress_buy", 1.5))

    raw_credit_triggers: list[str] = []
    if hy_now is not None and hy_now > hy_buy_th:
        raw_credit_triggers.append(f"US HY OAS {hy_now:.0f} pb (>{hy_buy_th:.0f})")
    if bbb_now is not None and bbb_now > bbb_buy_th:
        raw_credit_triggers.append(f"US BBB OAS {bbb_now:.0f} pb (>{bbb_buy_th:.0f})")
    if ccc_now is not None and ccc_now > ccc_buy_th:
        raw_credit_triggers.append(f"US CCC OAS {ccc_now:.0f} pb (>{ccc_buy_th:.0f})")
    if stlfsi_now is not None and stlfsi_now > stlfsi_buy_th:
        raw_credit_triggers.append(f"STLFSI4 {stlfsi_now:+.2f} (>{stlfsi_buy_th:.1f})")

    credit_buy_now = bool(latest["credit_priority_buy"]) if pd.notna(latest.get("credit_priority_buy")) else False
    credit_sys_now = bool(latest["credit_systemic_buy"]) if pd.notna(latest.get("credit_systemic_buy")) else (
        credit_buy_now and ((hy_now is not None and hy_now > hy_buy_th) or (stlfsi_now is not None and stlfsi_now > stlfsi_buy_th) or len(raw_credit_triggers) >= 2)
    )
    if credit_buy_now and credit_sys_now:
        credit_alert_tier = "systemic"
    elif credit_buy_now:
        credit_alert_tier = "selective"
    elif raw_credit_triggers:
        credit_alert_tier = "watch"
    else:
        credit_alert_tier = "none"
    credit_triggers = raw_credit_triggers if credit_buy_now else []
    credit_watch_triggers = raw_credit_triggers if (not credit_buy_now and raw_credit_triggers) else []

    credit_meta = metadata.get("credit_history", {})
    span_years = credit_meta.get("span_years")
    is_limited_csv = bool(credit_meta.get("is_limited_csv_window", False))
    if span_years is not None and span_years < 5:
        credit_window_label = f"{span_years} años · ventana FRED"
    elif is_limited_csv:
        credit_window_label = "3 años · FRED público"
    else:
        credit_window_label = "10 años · FRED API"

    def _credit_status(val: float | None, buy_th: float, tight_th: float) -> dict[str, str]:
        if val is None:
            return {"level": "neutral", "text": "sin datos"}
        if val > buy_th:
            if not credit_buy_now:
                return {"level": "watch", "text": "por encima del umbral (vigilancia aislada, sin confirmación de compra)"}
            return {"level": "buy", "text": "amplio: estrés — alerta prioritaria de compra"}
        if val >= buy_th * 0.88:
            return {"level": "watch", "text": "ensanchándose: vigilar estrés de crédito"}
        if val <= tight_th:
            return {"level": "tight", "text": "estrecho: apetito elevado / complacencia"}
        return {"level": "normal", "text": "normal"}

    hy_status = _credit_status(hy_now, hy_buy_th, 320.0)
    bbb_status = _credit_status(bbb_now, bbb_buy_th, 95.0)
    ccc_status = _credit_status(ccc_now, ccc_buy_th, 820.0)

    if hy_now is not None and bbb_now is not None and ccc_now is not None:
        if credit_alert_tier == "systemic":
            trig_txt = ", ".join(credit_triggers) if credit_triggers else "umbral de estrés superado"
            m5_sit = (
                f"Se activa la alerta prioritaria de estrés crediticio sistémico ({trig_txt}): los inversores exigen primas de riesgo elevadas en todo el espectro corporativo, "
                "una señal que históricamente coincide con suelos importantes y oportunidades de compra escalonada."
            )
        elif credit_alert_tier == "selective":
            trig_txt = ", ".join(credit_triggers) if credit_triggers else "umbral de estrés superado"
            m5_sit = (
                f"Se activa la alerta prioritaria de crédito de forma selectiva ({trig_txt}), mientras el High Yield amplio ({hy_now:.0f} pb) y el STLFSI4 "
                "aún no muestran fractura sistémica: señal de estrés en la deuda más frágil que aconseja desplegar por tramos y esperar a que los spreads frenen su ensanchamiento."
            )
        elif credit_alert_tier == "watch":
            watch_txt = ", ".join(credit_watch_triggers)
            m5_sit = (
                f"Vigilancia aislada en el tramo más frágil ({watch_txt}), sin confirmación amplia en High Yield ({hy_now:.0f} pb), "
                "Moody's Baa−10Y ni ETFs de crédito: no activa alerta prioritaria de compra."
            )
        elif hy_now <= 320 and bbb_now <= 95:
            m5_sit = (
                "Los diferenciales de crédito corporativo (HY, BBB y CCC) están muy comprimidos: el mercado apenas exige prima por riesgo de impago, "
                "lo que refleja calma sistémica pero también poca protección si la economía se enfría."
            )
        else:
            m5_sit = (
                "El mercado de crédito corporativo opera con normalidad y sin señales de fractura sistémica, "
                "tanto en bonos de grado de inversión (BBB) como en el segmento de mayor riesgo (High Yield y CCC)."
            )

        if hy_3m is not None and hy_3m >= 40:
            m5_trend = f" En los últimos 3 meses los diferenciales High Yield se han ensanchado ({hy_3m:+.0f} pb), señal de mayor cautela; la confirmación de suelo suele llegar cuando el HY deja de marcar máximos durante 5 sesiones."
            m5_trend_tag = "Ensanchándose"
        elif hy_3m is not None and hy_3m <= -40:
            m5_trend = f" En los últimos 3 meses los diferenciales High Yield se han estrechado ({hy_3m:+.0f} pb), confirmando recuperación del apetito por riesgo."
            m5_trend_tag = "Estrechándose"
        else:
            m5_trend = " La tendencia trimestral de los diferenciales es estable, sin sobresaltos relevantes en el coste de financiación empresarial."
            m5_trend_tag = "Estable"

        if hy_med is not None and hy_pct is not None:
            hist_rel = "por debajo de" if hy_now < hy_med else ("por encima de" if hy_now > hy_med else "en línea con")
            baa_clause = (
                f" En contraste de largo plazo (10A), Moody's Baa−10Y cotiza en {baa10y_now:.0f} pb (P{baa10y_pct:.0f})."
                if (baa10y_now is not None and baa10y_pct is not None)
                else ""
            )
            m5_hist = (
                f" Frente a su ventana reciente, el High Yield ({hy_now:.0f} pb) cotiza {hist_rel} su mediana ({hy_med:.0f} pb, percentil {hy_pct:.0f}), "
                f"mientras que el estrés financiero global STLFSI4 ({_fmt_signed(stlfsi_now, '', 2)}) "
                f"{'supera niveles de tensión' if (stlfsi_now is not None and stlfsi_now > 0.5) else 'se mantiene contenido'}."
                + baa_clause
            )
            m5_hist_tag = f"HY en P{hy_pct:.0f} (med. {hy_med:.0f} pb)"
        else:
            m5_hist = ""
            m5_hist_tag = "Sin historial"
        m5_note = (m5_sit + m5_trend + m5_hist).strip()
    else:
        m5_note = "Datos de estrés crediticio y financiero en actualización."
        m5_trend_tag = "Sin datos"
        m5_hist_tag = "Sin historial"

    module_5 = {
        "id": "price_of_risk",
        "number": 5,
        "title": "Estrés Crediticio y Financiero",
        "subtitle": f"Estrés financiero (STLFSI4), Moody's Baa−10Y (10A), crédito bancario (SLOOS), ETFs crédito y diferenciales OAS ({credit_window_label})",
        "weight": weights["price_of_risk"],
        "score": m5_score,
        **_meta_tags("price_of_risk", "Credit & Stress", "Crédito y riesgo", m5_score),
        "priority_buy_alert": credit_buy_now,
        "credit_alert_tier": credit_alert_tier,
        "priority_triggers": credit_triggers,
        "watch_triggers": credit_watch_triggers,
        "window_label": credit_window_label,
        "is_limited_csv_window": is_limited_csv,
        "kpis": {
            "stlfsi4": stlfsi_now,
            "sloos_ci": sloos_now,
            "hyg_ief_2y_minmax": hyg_ief_now,
            "emb_ief_2y_minmax": emb_ief_now,
            "lqd_ief_2y_minmax": _clean_float(latest.get("lqd_ief_2y_minmax"), 0),
            "baa10y_bp": baa10y_now,
            "baa10y_chg_3m_bp": baa10y_3m,
            "baa10y_pct_10y": baa10y_pct,
            "baa10y_median_10y_bp": baa10y_med,
            "ccc_hy_spread_bp": _clean_float(latest.get("ccc_hy_spread_bp"), 0),
        },
        "hy": {
            "label": "High Yield EE. UU. (HY OAS)",
            "series_code": "BAMLH0A0HYM2",
            "value_bp": hy_now,
            "chg_1m_bp": hy_1m,
            "chg_3m_bp": hy_3m,
            "percentile": hy_pct,
            "tighter_than_pct": _clean_float(100.0 - hy_pct, 0) if hy_pct is not None else None,
            "median_bp": hy_med,
            "buy_threshold_bp": hy_buy_th,
            "status": hy_status,
            "series": _series_to_points(
                scored.dropna(subset=["hy_oas_bp"]),
                {"value_bp": "hy_oas_bp"},
                years=5,
                stride=2,
                digits=1,
            ),
        },
        "bbb": {
            "label": "Grado Inversión BBB (BBB OAS)",
            "series_code": "BAMLC0A4CBBB",
            "value_bp": bbb_now,
            "chg_1m_bp": bbb_1m,
            "chg_3m_bp": bbb_3m,
            "percentile": bbb_pct,
            "tighter_than_pct": _clean_float(100.0 - bbb_pct, 0) if bbb_pct is not None else None,
            "median_bp": bbb_med,
            "buy_threshold_bp": bbb_buy_th,
            "status": bbb_status,
            "series": _series_to_points(
                scored.dropna(subset=["bbb_oas_bp"]),
                {"value_bp": "bbb_oas_bp"},
                years=5,
                stride=2,
                digits=1,
            ),
        },
        "ccc": {
            "label": "Deuda Distressed CCC (CCC OAS)",
            "series_code": "BAMLH0A3HYC",
            "value_bp": ccc_now,
            "chg_1m_bp": ccc_1m,
            "chg_3m_bp": ccc_3m,
            "percentile": ccc_pct,
            "tighter_than_pct": _clean_float(100.0 - ccc_pct, 0) if ccc_pct is not None else None,
            "median_bp": ccc_med,
            "buy_threshold_bp": ccc_buy_th,
            "status": ccc_status,
            "series": _series_to_points(
                scored.dropna(subset=["ccc_oas_bp"]),
                {"value_bp": "ccc_oas_bp"},
                years=5,
                stride=2,
                digits=1,
            ),
        },
        "stress_series": _series_to_points(
            scored,
            {
                "stlfsi4": "stlfsi4",
                "sloos_ci": "sloos_ci",
                "hyg_ief": "hyg_ief_2y_minmax",
                "emb_ief": "emb_ief_2y_minmax",
                "baa10y_bp": "baa10y_bp",
                "score": "score_price_of_risk",
            },
            years=5,
            stride=2,
            digits=2,
        ),
        "interpretation": m5_note.strip(),
        "section_analysis": {
            "paragraph": m5_note.strip(),
            "trend_label": m5_trend_tag,
            "history_label": m5_hist_tag,
        },
    }

    # ==================================================================
    # BLOQUE B — MERCADO Y POSICIONAMIENTO (M6–M9 · 35%)
    # ==================================================================

    # --- M6: Sobreextensión Tech, Semis y Factor Growth (10%) ---
    m6_score = _clean_float(latest.get("score_tech_extension"), 1)
    qqq_hist = _historical_stats(_col_or_nan(scored, "qqq_dist_sma200_pct"), years=5)

    if qqq_dist is not None and smh_dist is not None and iwf_iwd_now is not None:
        if qqq_dist > 16 or smh_dist > 25 or iwf_iwd_now > 85:
            m6_sit = (
                f"El bloque tecnológico y de semiconductores cotiza muy estirado frente a su tendencia de largo plazo "
                f"(QQQ {_fmt_signed(qqq_dist, '%')} y SMH {_fmt_signed(smh_dist, '%')} sobre su media de 200 días), "
                "una zona de asimetría desfavorable donde conviene activar la escalera de venta parcial (10/15/20% en Sección 3) y evitar entradas por FOMO."
            )
        elif qqq_dist < -10 or smh_dist < -15 or (m6_score is not None and m6_score < 22):
            m6_sit = (
                f"Tecnología y semiconductores muestran un castigo técnico profundo (QQQ {_fmt_signed(qqq_dist, '%')} y "
                f"SMH {_fmt_signed(smh_dist, '%')} bajo su media de 200 días; Growth/Value en {iwf_iwd_now:.0f}/100): "
                "son niveles donde se construyen suelos atractivos, priorizando compras escalonadas (ver zonas de recompra en Sección 3) conforme el precio recupere la SMA20."
            )
        elif qqq_dist < 0 or smh_dist < -5 or (m6_score is not None and m6_score < 40):
            m6_sit = (
                f"Tecnología y semiconductores atraviesan una fase de debilidad y digestión técnica "
                f"(QQQ {_fmt_signed(qqq_dist, '%')} y SMH {_fmt_signed(smh_dist, '%')} frente a su media de 200 días; "
                f"Growth/Value en {iwf_iwd_now:.0f}/100): conviene vigilar la estabilización antes de acelerar compras."
            )
        else:
            m6_sit = (
                f"Nasdaq-100 ({_fmt_signed(qqq_dist, '%')}) y semiconductores ({_fmt_signed(smh_dist, '%')}) cotizan dentro de un rango saludable "
                f"respecto a su media de 200 días, con el factor Growth frente a Value en {iwf_iwd_now:.0f}/100 sin excesos extremos."
            )

        qqq_trend_phrase, m6_trend_tag = _classify_trend_3m(
            qqq_hist["delta_3m"],
            threshold=4.0,
            up_text="ha acelerado su distanciamiento alcista en el último trimestre",
            down_text="ha corregido o digerido excesos durante el último trimestre",
            flat_text="avanza de forma ordenada sin aceleraciones bruscas en el último trimestre",
        )
        qqq_detail = (
            f"mediana {qqq_hist['span_years']}A: {qqq_hist['median']:+.1f}%"
            if (qqq_hist["median"] is not None and qqq_hist["span_years"] > 0)
            else ""
        )
        qqq_band_txt, m6_hist_tag = _pct_band_phrase(qqq_hist["pct"], qqq_hist["span_years"], detail=qqq_detail)
        m6_note = f"{m6_sit} La extensión del Nasdaq {qqq_trend_phrase} y se ubica {qqq_band_txt}."
    else:
        m6_note = "Datos de extensión técnica en tecnología y semiconductores en actualización."
        m6_trend_tag = "Sin datos"
        m6_hist_tag = "Sin historial"

    module_6 = {
        "id": "tech_extension",
        "number": 6,
        "title": "Sobreextensión Tech, Semiconductores y Factor Growth",
        "subtitle": "Cuánto se alejan Nasdaq-100 (QQQ) y semiconductores (SMH) de su tendencia de 200 sesiones (ajustado por vol), Growth/Value 5A y RSI14",
        "weight": weights["tech_extension"],
        "score": m6_score,
        **_meta_tags("tech_extension", "Positioning", "Posicionamiento", m6_score),
        "kpis": {
            "qqq_dist_sma200_pct": qqq_dist,
            "smh_dist_sma200_pct": smh_dist,
            "iwf_iwd_2y_minmax": iwf_iwd_now,
            "iwf_iwd_5y_pct": _clean_float(latest.get("iwf_iwd_5y_pct"), 0),
            "qqq_rsi14": _clean_float(latest.get("qqq_rsi14"), 1),
            "qqq_price": _clean_float(latest.get("price_qqq"), 2),
            "smh_price": _clean_float(latest.get("price_smh"), 2),
        },
        "interpretation": m6_note,
        "section_analysis": {
            "paragraph": m6_note,
            "trend_label": m6_trend_tag,
            "history_label": m6_hist_tag,
        },
        "series": _series_to_points(
            scored,
            {
                "qqq_dist": "qqq_dist_sma200_pct",
                "smh_dist": "smh_dist_sma200_pct",
                "iwf_iwd_0_100": "iwf_iwd_2y_minmax",
                "score": "score_tech_extension",
            },
            years=5,
            stride=2,
            digits=2,
        ),
    }

    # --- M7: Amplitud de Mercado US y Global (7%) ---
    m7_score = _clean_float(latest.get("score_market_breadth"), 1)
    cutoff_5y = scored.index[-1] - pd.DateOffset(years=5)
    b5 = scored[scored.index >= cutoff_5y].copy()

    rsp_base = b5["rsp_spy_ratio"].dropna().iloc[0] if not b5["rsp_spy_ratio"].dropna().empty else 1.0
    qqqe_base = b5["qqqe_qqq_ratio"].dropna().iloc[0] if not b5["qqqe_qqq_ratio"].dropna().empty else 1.0
    b5["rsp_spy_base100"] = (b5["rsp_spy_ratio"] / rsp_base) * 100.0
    b5["rsp_spy_sma200_base100"] = (b5["rsp_spy_sma200"] / rsp_base) * 100.0
    b5["qqqe_qqq_base100"] = (b5["qqqe_qqq_ratio"] / qqqe_base) * 100.0
    b5["qqqe_qqq_sma200_base100"] = (b5["qqqe_qqq_sma200"] / qqqe_base) * 100.0

    pct_sec_now = _clean_float(latest.get("pct_sectors_above_sma200"), 0)
    sec_above_n = int(latest["sectors_above_sma200_count"]) if pd.notna(latest.get("sectors_above_sma200_count")) else 0
    sec_valid_n = int(latest["sectors_valid_count"]) if pd.notna(latest.get("sectors_valid_count")) else 11

    pct_glb_now = _clean_float(latest.get("pct_global_above_sma200"), 0)
    glb_above_n = int(latest["global_above_sma200_count"]) if pd.notna(latest.get("global_above_sma200_count")) else 0
    glb_valid_n = int(latest["global_valid_count"]) if pd.notna(latest.get("global_valid_count")) else 12

    rsp_3m = _clean_float(latest.get("rsp_spy_roc_3m_pct"), 1)
    qqqe_3m = _clean_float(latest.get("qqqe_qqq_roc_3m_pct"), 1)
    breadth_hist = _historical_stats(_col_or_nan(scored, "pct_sectors_above_sma200"), years=5)

    if pct_sec_now is not None:
        glb_part = f" y el {pct_glb_now:.0f}% de la amplitud global ({glb_above_n}/{glb_valid_n} mercados)" if pct_glb_now is not None else ""
        breadth_washed = (
            pct_sec_now < 40.0
            or (pct_glb_now is not None and pct_glb_now <= 25.0)
            or (m7_score is not None and m7_score < 25.0)
        )
        if div_now:
            m7_sit = (
                f"Alerta de divergencia bajista: el Nasdaq se acerca a máximos pero la acción media pierde fuerza frente a las megacaps "
                f"(QQQE/QQQ {_fmt_signed(qqqe_3m, '%')} en 3M). En paralelo, {pct_sec_now:.0f}% de los sectores US ({sec_above_n}/{sec_valid_n}){glb_part} "
                "cotizan sobre su media de 200 días: señal clásica de techo estrecho donde conviene preparar recortes escalonados."
            )
        elif pct_sec_now >= 50.0 and pct_glb_now is not None and pct_glb_now <= 25.0:
            m7_sit = (
                f"Amplitud divergente: el {pct_sec_now:.0f}% de los sectores de EE. UU. ({sec_above_n}/{sec_valid_n}) resiste "
                f"sobre su media de 200 días, mientras la amplitud internacional está muy castigada ({pct_glb_now:.0f}%, {glb_above_n}/{glb_valid_n} mercados). "
                "El peso de EE. UU. evita un lavado generalizado, pero la debilidad externa exige selectividad."
            )
        elif breadth_washed:
            m7_sit = (
                f"Participación muy lavada y deteriorada: solo el {pct_sec_now:.0f}% de los sectores de EE. UU. ({sec_above_n}/{sec_valid_n}){glb_part} "
                "se mantienen sobre su media de 200 días. Este nivel de lavado es propio de fases cercanas a suelos contrarian, "
                "pero conviene esperar un giro de amplitud (sectores recuperando SMA20) para confirmar el cambio de tendencia."
            )
        elif pct_sec_now > euph_min and (pct_glb_now is None or pct_glb_now >= 70.0):
            m7_sit = (
                f"Amplitud muy extendida: el {pct_sec_now:.0f}% de los sectores de EE. UU. ({sec_above_n}/{sec_valid_n}){glb_part} "
                "cotizan sobre su media de 200 días, señal de fuerte optimismo generalizado donde los retornos futuros suelen moderarse."
            )
        else:
            m7_sit = (
                f"La participación de mercado es selectiva, con el {pct_sec_now:.0f}% de los sectores de EE. UU. ({sec_above_n}/{sec_valid_n}){glb_part} "
                "en tendencia alcista de largo plazo."
            )

        b_trend_phrase, m7_trend_tag = _classify_trend_3m(
            breadth_hist["delta_3m"],
            threshold=12.0,
            up_text="se ha ido ampliando en el último trimestre",
            down_text="se ha ido estrechando en el último trimestre",
            flat_text="se mantiene estable en los últimos meses",
        )
        b_detail = (
            f"mediana {breadth_hist['span_years']}A: {breadth_hist['median']:.0f}%"
            if (breadth_hist["median"] is not None and breadth_hist["span_years"] > 0)
            else ""
        )
        b_band_txt, m7_hist_tag = _pct_band_phrase(breadth_hist["pct"], breadth_hist["span_years"], detail=b_detail)
        m7_note = f"{m7_sit} La amplitud {b_trend_phrase} y se sitúa {b_band_txt}."
    else:
        m7_note = "Datos de amplitud de mercado en actualización."
        m7_trend_tag = "Sin datos"
        m7_hist_tag = "Sin historial"

    module_7 = {
        "id": "market_breadth",
        "number": 7,
        "title": "Amplitud de Mercado US y Global BofA",
        "subtitle": "Cuántas acciones, sectores de EE. UU. y mercados globales (12 mercados internacionales) acompañan realmente la tendencia del índice",
        "weight": weights["market_breadth"],
        "score": m7_score,
        **_meta_tags("market_breadth", "Positioning", "Posicionamiento", m7_score),
        "bearish_divergence": div_now,
        "kpis": {
            "pct_sectors_above_sma200": pct_sec_now,
            "sectors_above": sec_above_n,
            "sectors_total": sec_valid_n,
            "pct_global_above_sma200": pct_glb_now,
            "global_above": glb_above_n,
            "global_total": glb_valid_n,
            "rsp_spy_roc_3m_pct": rsp_3m,
            "qqqe_qqq_roc_3m_pct": qqqe_3m,
            "rsp_spy_base100": _clean_float(b5["rsp_spy_base100"].iloc[-1], 1),
            "qqqe_qqq_base100": _clean_float(b5["qqqe_qqq_base100"].iloc[-1], 1),
        },
        "interpretation": m7_note.strip(),
        "section_analysis": {
            "paragraph": m7_note.strip(),
            "trend_label": m7_trend_tag,
            "history_label": m7_hist_tag,
        },
        "series": _series_to_points(
            b5,
            {
                "rsp_spy": "rsp_spy_base100",
                "rsp_spy_sma200": "rsp_spy_sma200_base100",
                "qqqe_qqq": "qqqe_qqq_base100",
                "qqqe_qqq_sma200": "qqqe_qqq_sma200_base100",
                "pct_sectors": "pct_sectors_above_sma200",
                "pct_global": "pct_global_above_sma200",
            },
            years=None,
            stride=2,
            digits=2,
        ),
    }

    # --- M8: Volatilidad Nasdaq y Estructura Temporal (6%) ---
    m8_score = _clean_float(latest.get("score_volatility"), 1)
    term_now = _clean_float(latest.get("vix_term_ratio"), 2)
    vix_now = _clean_float(latest.get("vix"), 1)
    vix3m_now = _clean_float(latest.get("vix3m"), 1)
    vxn_hist = _historical_stats(_col_or_nan(scored, "vxn"), years=5)

    if vxn_now is not None and term_now is not None:
        if vxn_now < 17.0 and term_now < 0.85:
            m8_sit = (
                f"El mercado de opciones muestra complacencia elevada (^VXN en {vxn_now:.1f} y curva en contango pronunciado en {term_now:.2f}): "
                "las coberturas están baratas y cualquier susto macro puede provocar correcciones bruscas; buen entorno para reforzar recortes escalonados si Tech está estirado."
            )
        elif vxn_now >= 32.0 and term_now >= 1.0:
            m8_sit = (
                f"Episodio de capitulación en volatilidad (^VXN en {vxn_now:.1f} con curva invertida en backwardation en {term_now:.2f}): "
                "el miedo inmediato es extremo, patrón clásico cerca de suelos tácticos del Nasdaq; la confirmación de giro llega cuando el ^VXN hace techo y la curva vuelve bajo 0,95."
            )
        elif term_now >= 1.0:
            m8_sit = (
                f"La curva de volatilidad está invertida (backwardation en {term_now:.2f}, ^VXN en {vxn_now:.1f}), "
                "reflejando nerviosismo agudo a corto plazo donde conviene evitar ventas por pánico y esperar a que la curva se normalice para acelerar compras."
            )
        elif vxn_now >= 27.0 or term_now >= 0.96 or (m8_score is not None and m8_score < 28.0):
            m8_sit = (
                f"Volatilidad elevada y tensión cerca de capitulación (^VXN en {vxn_now:.1f}, rozando el umbral de pánico de 32, y curva VIX/VIX3M tensa en {term_now:.2f}): "
                "los inversores están pagando caro por cobertura; vigilar si ^VXN marca pico y la curva cae bajo 0,92 como señal de estabilización de suelo."
            )
        else:
            m8_sit = (
                f"La volatilidad implícita del Nasdaq (^VXN en {vxn_now:.1f}) y la curva del VIX ({term_now:.2f}, en contango normal) "
                "reflejan un entorno ordenado, sin pánico ni complacencia extrema."
            )

        vxn_trend_phrase, m8_trend_tag = _classify_trend_3m(
            vxn_hist["delta_3m"],
            threshold=3.0,
            up_text="ha repuntado con fuerza en el último trimestre, aumentando la demanda de protección",
            down_text="se ha comprimido en el último trimestre, reflejando mayor tranquilidad",
            flat_text="se mantiene estable frente a hace tres meses",
        )
        vxn_detail = (
            f"mediana {vxn_hist['span_years']}A: {vxn_hist['median']:.1f}"
            if (vxn_hist["median"] is not None and vxn_hist["span_years"] > 0)
            else ""
        )
        vxn_band_txt, m8_hist_tag = _pct_band_phrase(vxn_hist["pct"], vxn_hist["span_years"], detail=vxn_detail)
        m8_note = f"{m8_sit} En perspectiva reciente, la volatilidad {vxn_trend_phrase} y hoy cotiza {vxn_band_txt}."
    else:
        m8_note = "Datos de volatilidad implícita y estructura temporal en actualización."
        m8_trend_tag = "Sin datos"
        m8_hist_tag = "Sin historial"

    module_8 = {
        "id": "volatility",
        "number": 8,
        "title": "Volatilidad Nasdaq y Estructura Temporal",
        "subtitle": "Nivel de miedo o complacencia (^VXN), curva VIX suavizada (EMA3), prima tech ^VXN/^VIX y volatilidad realizada QQQ (20d)",
        "weight": weights["volatility"],
        "score": m8_score,
        **_meta_tags("volatility", "Positioning", "Posicionamiento", m8_score),
        "kpis": {
            "vxn": vxn_now,
            "vix": vix_now,
            "vix3m": vix3m_now,
            "vix_term_ratio": term_now,
            "vxn_vix_ratio": _clean_float(latest.get("vxn_vix_ratio"), 2),
            "qqq_rv20": _clean_float(latest.get("qqq_rv20"), 1),
        },
        "interpretation": m8_note,
        "section_analysis": {
            "paragraph": m8_note,
            "trend_label": m8_trend_tag,
            "history_label": m8_hist_tag,
        },
        "series": _series_to_points(
            scored,
            {
                "vxn": "vxn",
                "vix_term_ratio": "vix_term_ratio",
                "score": "score_volatility",
            },
            years=5,
            stride=2,
            digits=3,
        ),
    }

    # --- M9: Posicionamiento Cross-Asset y Cíclicos/Defensivos (7%) ---
    m9_score = _clean_float(latest.get("score_cyclicals_defensives"), 1)
    cyc_raw_now = _clean_float(latest.get("cyc_def_raw_0_100"), 0)
    cyc_ma5_now = _clean_float(latest.get("cyc_def_ma5"), 0)
    xlk_xlp_pct = _clean_float(latest.get("xlk_xlp_2y_pct"), 0)
    spy_tlt_pct = _clean_float(latest.get("spy_tlt_2y_pct"), 0)
    eem_spy_pct = _clean_float(latest.get("eem_spy_2y_pct"), 0)
    cyc_hist = _historical_stats(_col_or_nan(scored, "cyc_def_ma5"), years=5)

    eem_spy_3y = _clean_float(latest.get("eem_spy_3y_pct"), 0)
    iwm_spy_3y = _clean_float(latest.get("iwm_spy_3y_pct"), 0)
    spy_ief_z_now = _clean_float(latest.get("spy_ief_3m_z"), 2)
    spy_ief_3m_sc = _clean_float(
        piecewise_score(
            pd.Series([latest.get("spy_ief_3m_z")], dtype=float),
            xp=[-2.2, -1.2, -0.4, 0.0, 0.5, 1.2, 2.2],
            fp=[4.0, 20.0, 38.0, 50.0, 64.0, 82.0, 96.0],
        ).iloc[0],
        0,
    ) if pd.notna(latest.get("spy_ief_3m_z")) else None

    if cyc_raw_now is not None and cyc_ma5_now is not None:
        if cyc_ma5_now >= euph_min:
            m9_sit = (
                f"El posicionamiento hacia sectores cíclicos está muy estirado ({cyc_ma5_now:.0f}/100 en percentil 3A), "
                "una banda donde históricamente conviene reducir riesgo por tramos y rotar parcialmente hacia defensivos."
            )
        elif cyc_ma5_now <= cap_max:
            m9_sit = (
                f"Los sectores cíclicos están muy castigados frente a los defensivos ({cyc_ma5_now:.0f}/100 en percentil 3A), "
                "una zona de lavado que suele anticipar suelos tácticos cuando el flujo empieza a girar de nuevo hacia cíclicos."
            )
        else:
            m9_sit = (
                f"La rotación entre sectores cíclicos y defensivos se mueve en zona intermedia ({cyc_ma5_now:.0f}/100), "
                "sin una liquidación completa de cíclicos ni euforia sectorial extrema."
            )

        cyc_trend_phrase, m9_trend_tag = _classify_trend_3m(
            cyc_hist["delta_3m"],
            threshold=10.0,
            up_text="ha rotado progresivamente hacia activos más cíclicos y agresivos en el último trimestre",
            down_text="ha girado hacia posiciones más defensivas en el último trimestre",
            flat_text="se mantiene equilibrado sin una rotación dominante en los últimos meses",
        )
        cross_bits: list[str] = []
        if spy_ief_3m_sc is not None and spy_ief_z_now is not None:
            cross_bits.append(f"bolsa frente a bonos (SPY/IEF 3M) en {spy_ief_3m_sc:.0f}/100 (Z {spy_ief_z_now:+.2f})")
        elif spy_tlt_pct is not None:
            cross_bits.append(f"bolsa frente a bonos (SPY/TLT 2A) en {spy_tlt_pct:.0f}%")
        if iwm_spy_3y is not None:
            cross_bits.append(f"small caps frente a grandes (IWM/SPY 3A) en {iwm_spy_3y:.0f}%")
        if eem_spy_3y is not None:
            cross_bits.append(f"emergentes frente a EE. UU. (EEM/SPY 3A) en {eem_spy_3y:.0f}%")
        elif eem_spy_pct is not None:
            cross_bits.append(f"emergentes frente a EE. UU. (EEM/SPY 2A) en {eem_spy_pct:.0f}%")
        cross_extra = (" Entre clases de activos: " + ", ".join(cross_bits) + ".") if cross_bits else ""
        cyc_band_txt, m9_hist_tag = _pct_band_phrase(cyc_hist["pct"], cyc_hist["span_years"])
        m9_note = f"{m9_sit} El flujo sectorial {cyc_trend_phrase}, ubicándose {cyc_band_txt}.{cross_extra}"
    else:
        m9_note = "Datos insuficientes de posicionamiento sectorial."
        m9_trend_tag = "Sin datos"
        m9_hist_tag = "Sin historial"

    module_9 = {
        "id": "cyclicals_defensives",
        "number": 9,
        "title": "Posicionamiento Cross-Asset y Cíclicos vs. Defensivos",
        "subtitle": "Apetito por riesgo: cíclicos (+XLC) vs. defensivos (P3A), bolsa vs. bonos (SPY/IEF 3M Z), IWM/SPY (P3A) y EEM/SPY (P3A)",
        "weight": weights["cyclicals_defensives"],
        "score": m9_score,
        **_meta_tags("cyclicals_defensives", "Positioning", "Posicionamiento", m9_score),
        "kpis": {
            "raw_0_100": cyc_raw_now,
            "ma5_0_100": cyc_ma5_now,
            "xlk_xlp_2y_pct": xlk_xlp_pct,
            "spy_tlt_2y_pct": spy_tlt_pct,
            "eem_spy_2y_pct": eem_spy_pct,
            "spy_ief_3m_score": spy_ief_3m_sc,
            "iwm_spy_3y_pct": iwm_spy_3y,
            "eem_spy_3y_pct": eem_spy_3y,
        },
        "interpretation": m9_note,
        "section_analysis": {
            "paragraph": m9_note,
            "trend_label": m9_trend_tag,
            "history_label": m9_hist_tag,
        },
        "series": _series_to_points(
            scored.dropna(subset=["cyc_def_ma5"]),
            {
                "ma5": "cyc_def_ma5",
                "raw": "cyc_def_raw_0_100",
                "xlk_xlp_pct": "xlk_xlp_2y_pct",
                "spy_tlt_pct": "spy_tlt_2y_pct",
                "eem_spy_pct": "eem_spy_2y_pct",
            },
            years=None,
            stride=5,
            digits=1,
        ),
    }

    all_modules = [
        module_1,
        module_2,
        module_3,
        module_4,
        module_5,
        module_6,
        module_7,
        module_8,
        module_9,
    ]

    score_hist = _historical_stats(scored["growth_macro_score"], years=5)
    macro_hist = _historical_stats(scored["macro_subscore"], years=5)
    market_hist = _historical_stats(scored["market_subscore"], years=5)

    as_of_iso = pd.Timestamp(last_dt).strftime("%Y-%m-%d")
    top_movers_1m = enrich_modules_with_deltas_and_freshness(
        scored, all_modules, as_of_iso, metadata=metadata
    )
    macro_quadrant = build_macro_quadrant(scored, latest)
    tactical_radar = build_tactical_radar(
        scored=scored,
        latest=latest,
        score_now=score_now,
        regime=regime,
        early_warning=early_warning,
        credit_buy=credit_buy_now,
        credit_triggers=credit_triggers,
        cap_max=cap_max,
        euph_min=euph_min,
        cfg=cfg,
        active_signal_state=active_signal_state,
        credit_alert_tier=credit_alert_tier,
        credit_watch_triggers=credit_watch_triggers,
    )
    fin_lens = macro_quadrant.get("financial_lens") or {}
    v4_gates = tactical_radar.get("v4_gates") or {}
    asset_biases = build_asset_allocation_biases(
        score_now=score_now,
        macro_sub=macro_sub_now,
        market_sub=market_sub_now,
        quadrant=macro_quadrant,
        ew_active=bool(early_warning["active"]),
        credit_buy=credit_buy_now,
        sahm_now=sahm_now,
        dfii10_now=dfii10_now,
        pce_yoy_now=pce_yoy_now,
        cap_max=cap_max,
        euph_min=euph_min,
        phase_key=tactical_radar["signal_phase"]["key"],
        monetary_headwind=bool(tactical_radar["monetary_headwind"]["active"]),
        goldilocks_trap=bool((tactical_radar.get("goldilocks_trap") or {}).get("active")),
        top_canaries_count=int((tactical_radar.get("top_canaries") or {}).get("active_count", 0)),
        cap_confirmed=bool(tactical_radar.get("capitulation_confirmed")),
        v_washout=bool((tactical_radar.get("v_washout") or {}).get("active")),
        euph_confirmed=bool(tactical_radar.get("euphoria_confirmed")),
        hike_wall=bool(v4_gates.get("hike_wall")),
        financial_stress=bool(fin_lens.get("stress_active")),
        copper_cooling=bool(fin_lens.get("copper_cooling")),
    )
    global_context = build_global_context(scored, latest)
    historical_analog = compute_historical_analog(
        scored,
        years=10,
        cap_max=cap_max,
        euph_min=euph_min,
    )
    recent_shifts = compute_recent_shifts(scored)

    daily_briefing = build_daily_macro_briefing(
        as_of_date=as_of_iso,
        score_now=score_now,
        bofa_0_10=bofa_0_10,
        macro_subscore=macro_sub_now,
        market_subscore=market_sub_now,
        macro_weight_pct=macro_weight_pct,
        market_weight_pct=market_weight_pct,
        score_1w_delta=score_1w_delta,
        score_1m_delta=score_1m_delta,
        regime=regime,
        early_warning=early_warning,
        modules=all_modules,
        kpis={
            "net_liquidity_bn": net_liq_now,
            "liq_3m_pct": liq_3m_pct,
            "nfci": nfci_now,
            "dfii10": dfii10_now,
            "dfii10_1m": dfii10_1m,
            "dfii10_3m": dfii10_3m,
            "t10y2y": t10y2y_now,
            "effr": effr_now,
            "dgs2": dgs2_now,
            "policy_spread_bp": policy_spread_now,
            "policy_stance": policy_stance_now,
            "sahm": sahm_now,
            "cfnai": cfnai_now,
            "indpro_yoy": indpro_yoy_now,
            "wei": wei_now,
            "icsa_4w_k": icsa_4w_now,
            "core_pce_yoy": pce_yoy_now,
            "core_pce_3m": pce_3m_now,
            "t5yie": t5yie_now,
            "cycle_label": cycle_now,
            "qqq_dist": qqq_dist,
            "smh_dist": smh_dist,
            "iwf_iwd": iwf_iwd_now,
            "pct_sec": pct_sec_now,
            "pct_glb": pct_glb_now,
            "div_now": div_now,
            "vxn": vxn_now,
            "vix_term": term_now,
            "hy_bp": hy_now,
            "bbb_bp": bbb_now,
            "ccc_bp": ccc_now,
            "baa10y_bp": baa10y_now,
            "stlfsi4": stlfsi_now,
            "sloos_ci": sloos_now,
            "credit_buy": credit_buy_now,
            "credit_alert_tier": credit_alert_tier,
            "credit_triggers": credit_triggers,
            "credit_watch_triggers": credit_watch_triggers,
            "cyc_ma5": cyc_ma5_now,
            "xlk_xlp_pct": xlk_xlp_pct,
            "spy_tlt_pct": spy_tlt_pct,
            "score_3m_delta": _clean_float(score_hist["delta_3m"], 1),
            "score_hist_pct": _clean_float(score_hist["pct"], 0),
            "score_hist_years": score_hist["span_years"],
            "macro_3m_delta": _clean_float(macro_hist["delta_3m"], 1),
            "market_3m_delta": _clean_float(market_hist["delta_3m"], 1),
            "m2_score": m2_score,
            "m4_score": m4_score,
            "tactical_radar": tactical_radar,
            "macro_quadrant": macro_quadrant,
            "global_context": global_context,
            "historical_analog": historical_analog,
            "recent_shifts": recent_shifts,
        },
        cap_max=cap_max,
        euph_min=euph_min,
    )

    return {
        "as_of_date": as_of_iso,
        "metadata": metadata,
        "summary": {
            "growth_macro_score": score_now,
            "bofa_scale_0_10": bofa_0_10,
            "score_1w_delta": score_1w_delta,
            "score_1m_delta": score_1m_delta,
            "macro_subscore": macro_sub_now,
            "macro_weight_pct": macro_weight_pct,
            "macro_sentiment": classify_module_sentiment("macro", macro_sub_now, cap_max=cap_max, euph_min=euph_min),
            "market_subscore": market_sub_now,
            "market_weight_pct": market_weight_pct,
            "market_sentiment": classify_bofa_sentiment(market_sub_now, cap_max=cap_max, euph_min=euph_min),
            "macro_market_divergence": macro_market_div,
            "historical_anchors": _compute_historical_anchors(scored),
            "regime": regime,
            "early_warning_tech": early_warning,
            "active_signal_state": active_signal_state,
            "credit_priority_buy": credit_buy_now,
            "credit_alert_tier": credit_alert_tier,
            "credit_priority_triggers": credit_triggers,
            "credit_watch_triggers": credit_watch_triggers,
            "sahm": sahm_now,
            "zone_thresholds": {
                "capitulation_max": cap_max,
                "euphoria_min": euph_min,
            },
            "daily_briefing": daily_briefing,
            "macro_quadrant": macro_quadrant,
            "asset_allocation_biases": asset_biases,
            "tactical_radar": tactical_radar,
            "top_movers_1m": top_movers_1m,
            "global_context": global_context,
        },
        "modules": all_modules,
    }


def build_daily_macro_briefing(
    as_of_date: str,
    score_now: float,
    bofa_0_10: float,
    macro_subscore: float | None,
    market_subscore: float | None,
    macro_weight_pct: int,
    market_weight_pct: int,
    score_1w_delta: float | None,
    score_1m_delta: float | None,
    regime: dict[str, Any],
    early_warning: dict[str, Any],
    modules: list[dict[str, Any]],
    kpis: dict[str, Any],
    cap_max: float = 25.0,
    euph_min: float = 76.0,
) -> dict[str, Any]:
    """Genera un resumen editorial de analista veterano: contexto, suelos/giros, pulso industrial y venta escalonada."""
    del bofa_0_10  # Reservado por compatibilidad de firma; la narrativa opera en escala 0-100.
    d_parts = as_of_date.split("-")
    date_es = f"{d_parts[2]}/{d_parts[1]}/{d_parts[0]}" if len(d_parts) == 3 else as_of_date

    score_3m = kpis.get("score_3m_delta")
    score_hist_pct = kpis.get("score_hist_pct")
    score_hist_years = int(kpis.get("score_hist_years") or 0)
    radar = kpis.get("tactical_radar") or {}
    phase = radar.get("signal_phase") or {}
    phase_key = phase.get("key")
    headwind_active = bool((radar.get("monetary_headwind") or {}).get("active"))
    bottom_conf = radar.get("bottom_confirmation") or {}
    quad = kpis.get("macro_quadrant") or {}
    gctx = kpis.get("global_context") or {}
    consec_days = radar.get("consecutive_days_in_regime")

    # Tendencia de fondo
    ref_delta = score_3m if score_3m is not None else score_1m_delta
    if ref_delta is not None and ref_delta >= 7.0:
        trend_narrative = "viene ganando temperatura de forma sostenida durante los últimos meses"
        trend_pill = "Al alza (3M)" if score_3m is not None else "Al alza (1M)"
    elif ref_delta is not None and ref_delta <= -7.0:
        trend_narrative = "viene enfriándose con rapidez durante los últimos meses"
        trend_pill = "Enfriándose (3M)" if score_3m is not None else "Enfriándose (1M)"
    elif score_1m_delta is not None and score_1m_delta >= 3.5:
        trend_narrative = "muestra un sesgo gradual al alza en el último mes"
        trend_pill = "Sesgo alcista"
    elif score_1m_delta is not None and score_1m_delta <= -3.5:
        trend_narrative = "muestra una moderación progresiva en el último mes"
        trend_pill = "Moderándose"
    else:
        trend_narrative = "mantiene una trayectoria estable y sin giros bruscos en las últimas semanas"
        trend_pill = "Lateral / estable"

    div_pts = (
        market_subscore - macro_subscore
        if (macro_subscore is not None and market_subscore is not None)
        else 0.0
    )

    cfnai = kpis.get("cfnai")
    sahm = kpis.get("sahm")
    recession_flag = (sahm is not None and sahm >= 0.50) or (cfnai is not None and cfnai <= -0.70)
    if recession_flag:
        cycle_pill = "Riesgo recesivo"
    elif cfnai is not None and cfnai >= 0.50:
        cycle_pill = "Expansión caliente"
    elif cfnai is not None and cfnai < -0.25:
        cycle_pill = "Desaceleración"
    else:
        cycle_pill = "Expansión estable"

    hist_band_phrase, hist_pill = _pct_band_phrase(score_hist_pct, score_hist_years)

    if abs(div_pts) < 10.0:
        alignment_pill = "Alineados"
    elif div_pts > 0:
        alignment_pill = "Mercado más optimista"
    else:
        alignment_pill = "Mercado más defensivo"

    m2_sc_now = kpis.get("m2_score")
    m4_sc_now = kpis.get("m4_score")
    monetary_pressure = bool(
        headwind_active
        or (m2_sc_now is not None and float(m2_sc_now) >= 65.0)
        or (m4_sc_now is not None and float(m4_sc_now) >= 65.0)
    )

    # Titular editorial orientado a decisión (suelos/giros o venta escalonada)
    if early_warning.get("active"):
        headline = "Alerta táctica de techo en tecnología: activar recortes escalonados (10/15/20%) sin perseguir rallies"
    elif score_now >= euph_min:
        if phase_key == "rolling_over":
            headline = f"Euforia perdiendo impulso ({score_now:.0f}/100): consolidar beneficios por tramos y ajustar stops"
        else:
            headline = f"Zona de euforia ({score_now:.0f}/100): asimetría desfavorable que invita a vender en fuerza por tramos"
    elif score_now < cap_max:
        if phase_key == "turning_up":
            headline = f"Capitulación girando al alza ({score_now:.0f}/100): ventana táctica para ejecutar tramos 2–3 en tech de calidad"
        elif phase_key == "falling_knife" or headwind_active:
            headline = f"Capitulación en curso ({score_now:.0f}/100): oportunidad estratégica, pero aún sin giro confirmado"
        else:
            headline = f"Zona de capitulación ({score_now:.0f}/100): pesimismo extremo con oportunidad gradual de compra por tramos"
    elif div_pts >= 12.0:
        headline = "El mercado corre por delante de la economía: preparar recortes escalonados si Tech sigue estirándose"
    elif div_pts <= -12.0 and monetary_pressure:
        headline = "Divergencia por presión monetaria: tipos e inflación frenan a la bolsa pese al castigo técnico"
    elif div_pts <= -12.0:
        headline = "El mercado descuenta más miedo que la economía: vigilar señales de giro de suelo"
    elif score_now >= 65.0:
        headline = "Entorno exigente en calentamiento: mantener stops dinámicos y preparar la escalera de venta en Mag7/Semis"
    elif score_now < 40.0:
        headline = "Fase de estrés y digestión: prohibido vender por pánico; preparar lista y niveles de compra escalonada"
    else:
        headline = "Escenario equilibrado en zona neutral: mantener el núcleo invertido sin sobreoperar"

    # Párrafo 1: Contexto, diagnóstico de la naturaleza del ciclo (ajuste de múltiplos vs recesión), suelos/techos y balance Macro vs Mercado
    if macro_subscore is not None and market_subscore is not None:
        if div_pts >= 12.0:
            balance_clause = (
                f"Mercado & Posicionamiento ({market_subscore:.0f}/100, peso {market_weight_pct}%) cotiza claramente más caliente "
                f"que los datos macro ({macro_subscore:.0f}/100, peso {macro_weight_pct}%), reduciendo el margen de error ante cualquier susto."
            )
        elif div_pts <= -12.0 and monetary_pressure:
            balance_clause = (
                f"Mercado & Posicionamiento ({market_subscore:.0f}/100, peso {market_weight_pct}%) acusa el golpe mientras el bloque Macro "
                f"({macro_subscore:.0f}/100, peso {macro_weight_pct}%) sigue elevado por presión monetaria e inflacionista (freno de tipos, no complacencia)."
            )
        elif div_pts <= -12.0:
            balance_clause = (
                f"Mercado & Posicionamiento ({market_subscore:.0f}/100, peso {market_weight_pct}%) descuenta más miedo "
                f"que los fundamentos macro ({macro_subscore:.0f}/100, peso {macro_weight_pct}%), señal típica de limpieza técnica."
            )
        else:
            balance_clause = (
                f"Tanto el bloque Macro ({macro_subscore:.0f}/100, peso {macro_weight_pct}%) como Mercado & Posicionamiento "
                f"({market_subscore:.0f}/100, peso {market_weight_pct}%) se mueven en la misma dirección."
            )
    else:
        balance_clause = ""

    hist_sentence = (
        f" En perspectiva plurianual, cotiza {hist_band_phrase}."
        if score_hist_years > 0 and score_hist_pct is not None
        else ""
    )

    nature_sentence = ""
    if score_now < 40.0:
        if not recession_flag and (kpis.get("dfii10") is not None and float(kpis["dfii10"]) >= 2.2 or (kpis.get("core_pce_yoy") is not None and float(kpis["core_pce_yoy"]) >= 2.8)):
            nature_sentence = (
                " El deterioro actual es principalmente monetario y financiero mientras la economía real aguanta: "
                "suele corresponder a una corrección de múltiplos (rebote más rápido cuando ceden los tipos) y no a una recesión."
            )
        elif recession_flag:
            nature_sentence = (
                " Con señales de contracción económica activas, los suelos suelen ser más lentos y exigen espaciar las compras varias semanas."
            )
        if bottom_conf.get("relevant"):
            nature_sentence += (
                f" Confirmación de suelo: {bottom_conf.get('met_count', 0)}/{bottom_conf.get('total', 4)} señales "
                f"({str(bottom_conf.get('status', '')).lower()}), por lo que toca "
                + (
                    "desplegar tramos 2–3 con disciplina."
                    if int(bottom_conf.get("met_count", 0)) >= 3
                    else "limitarse a preparar niveles o a un tramo 1 pequeño sin atrapar el cuchillo cayendo."
                )
            )
    elif score_now >= 65.0 or early_warning.get("active"):
        nature_sentence = (
            " En zonas de sobrecalentamiento/euforia la ventaja del sistema es asimétrica: no implica vender toda la cartera, "
            "sino aplicar la escalera conservadora de venta parcial (10% / 15% / 20% en Mag7 y Semis, manteniendo un núcleo del 55%) "
            "para capturar beneficios y amortiguar caídas."
        )

    days_clause = (
        f" ({consec_days} {'sesión' if consec_days == 1 else 'sesiones'} en esta banda)"
        if consec_days is not None and consec_days >= 1
        else ""
    )
    p1 = (
        f"A cierre del {date_es}, MacroCompass marca {score_now:.1f}/100 en régimen de {regime['label'].lower()}{days_clause} y {trend_narrative}.{hist_sentence} "
        + balance_clause
        + nature_sentence
    ).strip()

    # Párrafo 2: Síntesis 100% fiel a los datos de los motores + pulso industrial Cobre/Oro
    drivers: list[str] = []

    # 1) Liquidez, tipos reales y Fed (distinguiendo NIVEL de cambio 3M)
    liq_3m = kpis.get("liq_3m_pct")
    dfii10 = kpis.get("dfii10")
    dfii10_3m = kpis.get("dfii10_3m")
    pol_stance = str(kpis.get("policy_stance") or "Neutral")
    if liq_3m is not None or dfii10 is not None:
        if liq_3m is not None and liq_3m <= -1.5:
            liq_phrase = "la liquidez de la Fed se contrae"
        elif liq_3m is not None and liq_3m >= 1.5:
            liq_phrase = "la liquidez de la Fed acompaña al alza"
        else:
            liq_phrase = "la liquidez de la Fed permanece estable"

        pol_lower = (
            "expectativas de recortes de la Fed"
            if "Dovish" in pol_stance
            else ("una Fed restrictiva (bono 2A por encima del tipo oficial)" if "Hawkish" in pol_stance else "expectativas neutrales sobre la Fed")
        )
        if dfii10 is not None and dfii10 >= 2.25:
            rates_phrase = f"con tipos reales muy exigentes ({dfii10:.2f}%, que comprimen múltiplos tech) y {pol_lower}"
        elif dfii10_3m is not None and dfii10_3m >= 25:
            rates_phrase = f"con tipos reales repuntando ({dfii10:.2f}%, +{dfii10_3m:.0f} pb en 3M) y {pol_lower}" if dfii10 is not None else "con tipos reales al alza"
        elif dfii10_3m is not None and dfii10_3m <= -25:
            rates_phrase = f"con tipos reales relajándose ({dfii10:.2f}%, {dfii10_3m:+.0f} pb en 3M) y dando oxígeno a la bolsa" if dfii10 is not None else "con tipos reales a la baja"
        else:
            rates_phrase = f"con tipos reales contenidos ({dfii10:.2f}%) y {pol_lower}" if dfii10 is not None else f"con {pol_lower}"
        drivers.append(f"En el frente monetario, {liq_phrase}, {rates_phrase}")

    # 2) Crecimiento e inflación
    pce_yoy = kpis.get("core_pce_yoy")
    if cfnai is not None or pce_yoy is not None:
        if recession_flag:
            eco_phrase = "la actividad muestra signos claros de contracción"
        elif cfnai is not None and cfnai >= 0.50:
            eco_phrase = "la actividad crece recalentada"
        elif cfnai is not None and cfnai < -0.25:
            eco_phrase = "la actividad pierde ritmo de forma gradual"
        else:
            eco_phrase = "la economía real y el empleo siguen resistentes cerca de tendencia"

        if pce_yoy is not None:
            if pce_yoy >= 2.8:
                infl_phrase = f"pero la inflación subyacente ({pce_yoy:.2f}%) sigue pegajosa y quita margen para un rescate rápido de la Fed"
            elif pce_yoy <= 2.1:
                infl_phrase = f"con inflación controlada ({pce_yoy:.2f}%) cerca del objetivo"
            else:
                infl_phrase = f"con inflación moderada ({pce_yoy:.2f}%) pero aún vigilada"
            drivers.append(f"En economía real, {eco_phrase}, {infl_phrase}")
        else:
            drivers.append(f"En economía real, {eco_phrase}")

    # 3) Crédito
    hy_bp = kpis.get("hy_bp")
    stlfsi4 = kpis.get("stlfsi4")
    if hy_bp is not None:
        if kpis.get("credit_buy"):
            if hy_bp > 500 or (stlfsi4 is not None and stlfsi4 > 1.5):
                drivers.append("El crédito corporativo muestra estrés sistémico generalizado, señal histórica de suelo contrarian")
            else:
                drivers.append(
                    f"El crédito activa alerta selectiva en deuda más frágil ({', '.join(kpis.get('credit_triggers') or ['CCC'])}), aunque el High Yield general ({hy_bp:.0f} pb) aún no marca pánico sistémico"
                )
        elif hy_bp <= 320:
            drivers.append("En crédito corporativo predomina la calma extrema con spreads muy comprimidos")
        else:
            drivers.append("El crédito corporativo se mantiene ordenado sin fracturas sistémicas")

    # 4) Pulso bursátil (QQQ/SMH, amplitud US/Global y volatilidad ^VXN)
    qqq_d = kpis.get("qqq_dist")
    smh_d = kpis.get("smh_dist")
    pct_sec = kpis.get("pct_sec")
    pct_glb = kpis.get("pct_glb")
    vxn = kpis.get("vxn")
    vix_term = kpis.get("vix_term")
    if qqq_d is not None or pct_sec is not None:
        if (qqq_d is not None and qqq_d > 16) or (smh_d is not None and smh_d > 25) or (vxn is not None and vxn < 17 and vix_term is not None and vix_term < 0.85):
            mkt_phrase = (
                f"el bloque técnico está muy estirado (QQQ {_fmt_signed(qqq_d, '%')}, SMH {_fmt_signed(smh_d, '%')}, ^VXN {vxn:.1f}), "
                "terreno propio de recortes escalonados en líderes extendidos"
                if vxn is not None
                else "el bloque técnico está muy estirado en tecnología, invitando a recortes escalonados"
            )
        elif (
            (qqq_d is not None and qqq_d <= -6.0)
            or (smh_d is not None and smh_d <= -12.0)
            or (vxn is not None and vxn >= 27.0)
            or (vix_term is not None and vix_term >= 0.98)
            or (pct_glb is not None and pct_glb <= 25.0)
        ):
            parts_mkt = []
            if qqq_d is not None and smh_d is not None:
                parts_mkt.append(f"QQQ {_fmt_signed(qqq_d, '%')} y SMH {_fmt_signed(smh_d, '%')} vs SMA200")
            if pct_glb is not None:
                parts_mkt.append(f"amplitud global lavada ({pct_glb:.0f}%)")
            if vxn is not None:
                parts_mkt.append(f"^VXN tenso en {vxn:.1f}")
            detail_mkt = f" ({', '.join(parts_mkt)})" if parts_mkt else ""
            mkt_phrase = f"el pulso bursátil refleja castigo técnico y estrés elevado{detail_mkt}, zona clásica de preparación de suelos donde conviene vigilar la recuperación de amplitud y de la SMA20"
        elif kpis.get("div_now"):
            mkt_phrase = "la bolsa muestra divergencia bajista en amplitud (subida concentrada en pocas megacaps), señal de vigilancia táctica"
        elif pct_sec is not None and pct_sec >= 65:
            mkt_phrase = "la participación bursátil es amplia y la volatilidad se mantiene ordenada"
        else:
            mkt_phrase = "la participación bursátil es selectiva y la volatilidad permanece en zona intermedia"
        drivers.append(f"En mercado, {mkt_phrase}")

    # 5) Pulso industrial adelantado Cobre/Oro (CPER/GLD) si aporta señal relevante
    cg_sig = gctx.get("copper_gold_signal") if isinstance(gctx, dict) else None
    cg_kpis = (gctx.get("kpis") or {}) if isinstance(gctx, dict) else {}
    cg_3m = cg_kpis.get("copper_gold_roc_3m_pct")
    cper_3m = cg_kpis.get("cper_roc_3m_pct")
    gld_3m = cg_kpis.get("gld_roc_3m_pct")
    if isinstance(cg_sig, dict) and cg_3m is not None and abs(float(cg_3m)) >= 4.0:
        legs_txt = (
            f" (Cobre {float(cper_3m):+.1f}% vs Oro {float(gld_3m):+.1f}%)"
            if (cper_3m is not None and gld_3m is not None)
            else ""
        )
        drivers.append(
            f"Como pulso industrial adelantado, el ratio Cobre/Oro marca {float(cg_3m):+.1f}% en 3M{legs_txt}: {cg_sig.get('driver_label') or cg_sig.get('label', '')}"
        )

    p2 = ". ".join(drivers) + "." if drivers else (
        "Los distintos bloques macroeconómicos y de mercado no muestran extremos coordinados por el momento."
    )

    # 3 tarjetas breves y escaneables de lectura de analista veterano
    q_label = quad.get("label") or "Macro"
    q_frontier = (quad.get("frontier") or {}).get("label")
    q_tag = q_frontier if q_frontier else q_label
    if score_now < 40.0:
        turn_title = "Giro de suelo · Qué vigilar"
        turn_text = (
            f"{bottom_conf.get('status', 'En vigilancia')} ({bottom_conf.get('met_count', 0)}/{bottom_conf.get('total', 4)}): "
            "buscar pico en ^VXN / VIX<0,95, sectores recuperando SMA20 y QQQ cerrando sobre SMA20 antes de cargar tramos 2–3."
        )
        plan_title = "Plan táctico escalonado"
        plan_text = (
            (radar.get("equity_exposure_guide") or {}).get("note")
            or "Desplegar liquidez por tramos (25–30% inicial, resto tras confirmación), espaciando 3–4 semanas si hay freno monetario."
        )
    elif score_now >= 65.0 or early_warning.get("active"):
        turn_title = "Riesgo de techo · Qué vigilar"
        turn_text = (
            "Vigilar divergencia QQQE/QQQ, complacencia (^VXN < 17) y señales individuales en Sección 3 "
            "(cierre bajo SMA20 o divergencia RSI con Euphoria ≥ 90)."
        )
        plan_title = "Venta escalonada (10/15/20%)"
        plan_text = (
            "Recortar en fuerza por tramos (10% en Recorte 1, +15% en Recorte 2, +20% con confirmación) manteniendo siempre el núcleo del 55% "
            "y ajustando stops dinámicos conforme madura el rally."
        )
    else:
        turn_title = "Equilibrio · Próximo catalizador"
        turn_text = (radar.get("proximity") or {}).get("next_watch") or "Sin extremos activos; vigilar proximidad a <25 o ≥76."
        plan_title = "Pulso industrial y disciplina"
        plan_text = (
            (cg_sig.get("action_note") if isinstance(cg_sig, dict) else None)
            or "Mantener la cartera núcleo invertida sin sobreoperar hasta que aparezca asimetría clara."
        )

    tactical_brief = [
        {
            "label": f"Escenario · {q_tag}",
            "text": (phase.get("label") + ": " + phase.get("guidance")) if phase.get("label") else regime["playbook"],
        },
        {"label": turn_title, "text": turn_text},
        {
            "label": plan_title,
            "text": plan_text,
        },
    ]

    return {
        "source": "deterministic",
        "headline": headline,
        "paragraphs": [p1, p2],
        "tactical_brief": tactical_brief,
        "context_pills": [
            {"label": "Ciclo económico", "value": cycle_pill},
            {"label": "Tendencia", "value": trend_pill},
            {"label": "vs. Histórico", "value": hist_pill},
            {"label": "Macro vs. Mercado", "value": alignment_pill},
        ],
        "historical_analog": kpis.get("historical_analog"),
        "recent_shifts": kpis.get("recent_shifts"),
    }


def build_backtest_payload(
    scored: pd.DataFrame,
    ticker: str = "QQQ",
    years: int = 10,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Genera el backtest histórico V4 con señales causales exclusivas, entrada t+1 y desglose por sub-ventana."""
    cfg = config or load_weights_config()
    weights = cfg.get("weights", {})
    module_groups = cfg.get("module_groups", {})
    macro_weight_pct = int(
        round(sum(float(w) for k, w in weights.items() if module_groups.get(k, "macro") == "macro") * 100)
    )
    market_weight_pct = 100 - macro_weight_pct

    v4_cfg = cfg.get("alerts_v4") or {}
    zone_cfg = cfg.get("zone_thresholds", {})
    cap_max = float(v4_cfg.get("cap_max", zone_cfg.get("capitulation_max", 25.0)))
    euph_min = float(v4_cfg.get("euph_min", zone_cfg.get("euphoria_min", 76.0)))

    clean_ticker = ticker.upper().strip()
    if clean_ticker not in ("QQQ", "SMH", "SPY"):
        raise ValueError("El ticker de backtest debe ser QQQ, SMH o SPY.")

    price_col = f"price_{clean_ticker.lower()}"
    valid_mask = scored[price_col].notna() & scored["growth_macro_score"].notna() if price_col in scored.columns else pd.Series(False, index=scored.index)
    if not valid_mask.any():
        raise ValueError(f"No hay historial disponible para {clean_ticker}.")

    # Evaluar señales V4 por ticker sobre todo el histórico para preservar contexto causal y mapeo conservador C6
    sig_full = compute_ticker_signals(scored, ticker=clean_ticker, config=cfg)
    ref_ticker = str(sig_full["signal_reference_ticker"])

    df = scored.loc[valid_mask].copy()
    df["_sig_red"] = sig_full["red_confirmed"].reindex(df.index, fill_value=False).astype(bool)
    df["_sig_amber"] = sig_full["amber_masked"].reindex(df.index, fill_value=False).astype(bool)
    df["_sig_cap"] = sig_full["capitulation_confirmed"].reindex(df.index, fill_value=False).astype(bool)
    df["_sig_tac"] = sig_full["tactical_washout_buy"].reindex(df.index, fill_value=False).astype(bool)

    # Retornos futuros causales con ejecución al cierre siguiente (t+1) solo para evaluación ex-post
    prices_all = pd.to_numeric(df[price_col], errors="coerce").to_numpy(dtype=float)
    n_all = len(prices_all)
    fwd_3m_arr = np.full(n_all, np.nan, dtype=float)
    fwd_6m_arr = np.full(n_all, np.nan, dtype=float)
    fwd_1y_arr = np.full(n_all, np.nan, dtype=float)
    dd_3m_arr = np.full(n_all, np.nan, dtype=float)
    for i in range(n_all):
        exec_i = i + 1
        if exec_i >= n_all or np.isnan(prices_all[exec_i]) or prices_all[exec_i] <= 0.0:
            continue
        p0 = float(prices_all[exec_i])
        if exec_i + 63 < n_all and not np.isnan(prices_all[exec_i + 63]):
            fwd_3m_arr[i] = (float(prices_all[exec_i + 63]) / p0 - 1.0) * 100.0
            fut = prices_all[exec_i + 1 : exec_i + 64]
            fut = fut[~np.isnan(fut)]
            if fut.size > 0:
                dd_3m_arr[i] = min(0.0, (float(np.min(fut)) / p0 - 1.0) * 100.0)
        if exec_i + 126 < n_all and not np.isnan(prices_all[exec_i + 126]):
            fwd_6m_arr[i] = (float(prices_all[exec_i + 126]) / p0 - 1.0) * 100.0
        if exec_i + 252 < n_all and not np.isnan(prices_all[exec_i + 252]):
            fwd_1y_arr[i] = (float(prices_all[exec_i + 252]) / p0 - 1.0) * 100.0

    df["fwd_3m_pct"] = fwd_3m_arr
    df["fwd_6m_pct"] = fwd_6m_arr
    df["fwd_1y_pct"] = fwd_1y_arr
    df["fwd_max_dd_3m_pct"] = dd_3m_arr

    cutoff = df.index[-1] - pd.DateOffset(years=years)
    window = df[df.index >= cutoff].copy()

    is_red_score = window["growth_macro_score"] >= euph_min
    is_green_score = window["growth_macro_score"] < cap_max
    raw_tech_alert = (
        window["tech_early_warning"].fillna(False).astype(bool)
        if "tech_early_warning" in window.columns
        else pd.Series(False, index=window.index, dtype=bool)
    )

    use_confirmed = (
        "euphoria_confirmed" in window.columns
        and "capitulation_confirmed" in window.columns
        and len(window) >= 260
    )
    if use_confirmed:
        is_red = window["_sig_red"].astype(bool)
        is_amber = window["_sig_amber"].astype(bool) & (~is_red)
        is_cap = window["_sig_cap"].astype(bool) & (~is_red) & (~is_amber)
        is_tac = window["_sig_tac"].astype(bool) & (~is_red) & (~is_amber) & (~is_cap)
    else:
        is_red = is_red_score.astype(bool)
        is_amber = (window["_sig_amber"].astype(bool) | raw_tech_alert) & (~is_red)
        is_cap = is_green_score.astype(bool) & (~is_red) & (~is_amber)
        is_tac = pd.Series(False, index=window.index, dtype=bool)

    is_green = (is_cap | is_tac).astype(bool)
    # C4: Ámbar enmascarado estrictamente excluye días de señal roja
    is_tech_alert = is_amber.astype(bool)

    window["_is_red"] = is_red
    window["_is_amber"] = is_amber
    window["_is_cap"] = is_cap
    window["_is_tac"] = is_tac
    window["_is_green"] = is_green
    window["_is_red_score"] = is_red_score.astype(bool)
    window["_is_green_score"] = is_green_score.astype(bool)

    # C8: Preservación de todos los días activos de señal y días de transición (0 descartes)
    signal_code = np.where(is_red, 3, np.where(is_amber, 2, np.where(is_cap, 1, np.where(is_tac, 4, 0))))
    sig_changed = pd.Series(signal_code, index=window.index).diff().fillna(0) != 0
    keep_mask = np.zeros(len(window), dtype=bool)
    keep_mask[::3] = True
    keep_mask[0] = True
    keep_mask[-1] = True
    keep_mask |= sig_changed.to_numpy()
    keep_mask |= is_red.to_numpy()
    keep_mask |= is_amber.to_numpy()
    keep_mask |= is_green.to_numpy()

    sampled = window.iloc[keep_mask]
    points: list[dict[str, Any]] = []
    for dt, row in sampled.iterrows():
        score_v = _clean_float(row["growth_macro_score"], 1)
        macro_v = _clean_float(row.get("macro_subscore"), 1)
        market_v = _clean_float(row.get("market_subscore"), 1)
        price_v = _clean_float(row[price_col], 2)
        red_v = bool(is_red.loc[dt])
        amber_v = bool(is_amber.loc[dt])
        cap_v = bool(is_cap.loc[dt])
        tac_v = bool(is_tac.loc[dt])
        green_v = cap_v or tac_v

        if red_v:
            sig_kind: str | None = "red"
            sig_subtype: str | None = "euphoria_confirmed" if use_confirmed else "euphoria_score"
            sig_label: str | None = "Euforia Confirmada"
        elif amber_v:
            sig_kind = "amber"
            sig_subtype = "tech_early_warning"
            sig_label = "Alerta Temprana Tech"
        elif cap_v:
            sig_kind = "green"
            sig_subtype = "capitulation_confirmed" if use_confirmed else "capitulation_score"
            sig_label = "Capitulación Confirmada"
        elif tac_v:
            sig_kind = "green"
            sig_subtype = "tactical_washout_buy"
            sig_label = "Lavado Táctico en V"
        else:
            sig_kind = None
            sig_subtype = None
            sig_label = None

        pt_obj: dict[str, Any] = {
            "date": pd.Timestamp(dt).strftime("%Y-%m-%d"),
            "price": price_v,
            "score": score_v,
            "macro_score": macro_v,
            "market_score": market_v,
            "tech_early_warning": amber_v,
            "signal": sig_kind,
            "signal_subtype": sig_subtype,
            "signal_label": sig_label,
            "red_marker": price_v if red_v else None,
            "amber_marker": price_v if amber_v else None,
            "green_marker": price_v if green_v else None,
        }
        if sig_kind is not None:
            pt_disc = build_signal_score_disclaimer(
                sig_kind,
                sig_subtype,
                score_v,
                macro_score=macro_v,
                cap_max=cap_max,
                euph_min=euph_min,
            )
            if pt_disc["off_extreme_zone"]:
                pt_obj["off_extreme_zone"] = True
                pt_obj["score_disclaimer"] = pt_disc["score_disclaimer"]
        points.append(pt_obj)

    def _episode_start_positions(mask: pd.Series) -> list[int]:
        positions = np.flatnonzero(mask.astype(bool).to_numpy(dtype=bool))
        starts: list[int] = []
        last_idx = -999
        for pos in positions:
            pos_i = int(pos)
            if not starts or (pos_i - last_idx >= 15):
                starts.append(pos_i)
            last_idx = pos_i
        return starts

    full_episode_starts: dict[str, list[int]] = {
        "_is_red": _episode_start_positions(window["_is_red"]),
        "_is_red_score": _episode_start_positions(window["_is_red_score"]),
        "_is_amber": _episode_start_positions(window["_is_amber"]),
        "_is_green": _episode_start_positions(window["_is_green"]),
        "_is_green_score": _episode_start_positions(window["_is_green_score"]),
    }

    def _zone_stats_sub(
        sub_win: pd.DataFrame,
        mask_col: str,
        kind: str,
        full_starts: list[int],
        sub_start_dt: pd.Timestamp,
        count_subtypes: bool = False,
    ) -> dict[str, Any]:
        if sub_win.empty:
            out_empty: dict[str, Any] = {
                "kind": kind,
                "days": 0,
                "episodes": 0,
                "avg_fwd_3m_pct": None,
                "avg_fwd_6m_pct": None,
                "avg_fwd_1y_pct": None,
                "hit_rate_3m_pct": None,
                "hit_rate_6m_pct": None,
                "hit_rate_1y_pct": None,
                "dir_hit_3m_pct": None,
                "false_pos_3m_pct": None,
                "avoided_3m_pct": None,
                "avg_max_dd_3m_pct": None,
            }
            if count_subtypes:
                out_empty["cap_episodes"] = 0
                out_empty["tac_episodes"] = 0
            return out_empty

        if kind == "baseline":
            f3 = sub_win["fwd_3m_pct"].dropna()
            f6 = sub_win["fwd_6m_pct"].dropna()
            f1y = sub_win["fwd_1y_pct"].dropna()
            dd3 = sub_win["fwd_max_dd_3m_pct"].dropna()
            return {
                "kind": "baseline",
                "days": int(len(sub_win)),
                "episodes": 0,
                "avg_fwd_3m_pct": _clean_float(f3.mean(), 1) if not f3.empty else None,
                "avg_fwd_6m_pct": _clean_float(f6.mean(), 1) if not f6.empty else None,
                "avg_fwd_1y_pct": _clean_float(f1y.mean(), 1) if not f1y.empty else None,
                "hit_rate_3m_pct": _clean_float(float((f3 > 0).mean() * 100.0), 0) if not f3.empty else None,
                "hit_rate_6m_pct": _clean_float(float((f6 > 0).mean() * 100.0), 0) if not f6.empty else None,
                "hit_rate_1y_pct": _clean_float(float((f1y > 0).mean() * 100.0), 0) if not f1y.empty else None,
                "dir_hit_3m_pct": None,
                "false_pos_3m_pct": None,
                "avoided_3m_pct": None,
                "avg_max_dd_3m_pct": _clean_float(dd3.mean(), 1) if not dd3.empty else None,
            }

        mask = sub_win[mask_col].astype(bool)
        starts = [s for s in full_starts if window.index[s] >= sub_start_dt]
        entry_df = window.iloc[starts] if starts else window.iloc[0:0]
        f3 = entry_df["fwd_3m_pct"].dropna()
        f6 = entry_df["fwd_6m_pct"].dropna()
        f1y = entry_df["fwd_1y_pct"].dropna()
        dd3 = entry_df["fwd_max_dd_3m_pct"].dropna()

        hit_3m = _clean_float(float((f3 > 0).mean() * 100.0), 0) if not f3.empty else None
        neg_3m = float((f3 < 0).mean() * 100.0) if not f3.empty else None
        pos_3m_raw = float((f3 > 0).mean() * 100.0) if not f3.empty else None
        avg_3m = _clean_float(f3.mean(), 1) if not f3.empty else None

        if kind == "buy":
            dir_hit = _clean_float(pos_3m_raw, 0) if pos_3m_raw is not None else None
            fp_rate = _clean_float(neg_3m, 0) if neg_3m is not None else None
            avoided_3m = None
        else:
            dir_hit = _clean_float(100.0 - pos_3m_raw, 0) if pos_3m_raw is not None else None
            fp_rate = _clean_float(pos_3m_raw, 0) if pos_3m_raw is not None else None
            avoided_3m = _clean_float(-float(f3.mean()), 1) if not f3.empty else None

        res: dict[str, Any] = {
            "kind": kind,
            "days": int(mask.sum()),
            "episodes": len(starts),
            "avg_fwd_3m_pct": avg_3m,
            "avg_fwd_6m_pct": _clean_float(f6.mean(), 1) if not f6.empty else None,
            "avg_fwd_1y_pct": _clean_float(f1y.mean(), 1) if not f1y.empty else None,
            "hit_rate_3m_pct": hit_3m,
            "hit_rate_6m_pct": _clean_float(float((f6 > 0).mean() * 100.0), 0) if not f6.empty else None,
            "hit_rate_1y_pct": _clean_float(float((f1y > 0).mean() * 100.0), 0) if not f1y.empty else None,
            "dir_hit_3m_pct": dir_hit,
            "false_pos_3m_pct": fp_rate,
            "avoided_3m_pct": avoided_3m,
            "avg_max_dd_3m_pct": _clean_float(dd3.mean(), 1) if not dd3.empty else None,
        }
        if count_subtypes:
            cap_ep = int(sum(bool(window["_is_cap"].iloc[s]) for s in starts))
            tac_ep = int(sum(bool(window["_is_tac"].iloc[s]) for s in starts))
            res["cap_episodes"] = cap_ep
            res["tac_episodes"] = tac_ep
        return res

    def _build_stats_bundle(sub_win: pd.DataFrame, sub_start_dt: pd.Timestamp) -> dict[str, Any]:
        return {
            "red_zone": _zone_stats_sub(sub_win, "_is_red", "sell", full_episode_starts["_is_red"], sub_start_dt),
            "euphoria_score_only": _zone_stats_sub(sub_win, "_is_red_score", "sell", full_episode_starts["_is_red_score"], sub_start_dt),
            "tech_early_warning": _zone_stats_sub(sub_win, "_is_amber", "warning", full_episode_starts["_is_amber"], sub_start_dt),
            "green_zone": _zone_stats_sub(sub_win, "_is_green", "buy", full_episode_starts["_is_green"], sub_start_dt, count_subtypes=True),
            "capitulation_score_only": _zone_stats_sub(sub_win, "_is_green_score", "buy", full_episode_starts["_is_green_score"], sub_start_dt),
            "baseline": _zone_stats_sub(sub_win, "_is_red", "baseline", [], sub_start_dt),
        }

    end_dt = window.index[-1]
    window_offsets: list[tuple[str, pd.DateOffset | None]] = [
        ("3M", pd.DateOffset(months=3)),
        ("6M", pd.DateOffset(months=6)),
        ("1A", pd.DateOffset(years=1)),
        ("2A", pd.DateOffset(years=2)),
        ("5A", pd.DateOffset(years=5)),
        ("Todo", None),
    ]
    window_stats: dict[str, Any] = {}
    for label, offset in window_offsets:
        if offset is None:
            sub_start_dt = window.index[0]
            sub_win = window
        else:
            sub_start_dt = end_dt - offset
            sub_win = window[window.index >= sub_start_dt]
        window_stats[label] = _build_stats_bundle(sub_win, sub_start_dt)

    episodes_list = extract_backtest_episodes(
        window=window,
        price_col=price_col,
        is_red=is_red,
        is_amber=is_amber,
        is_green=is_green,
        is_cap=is_cap,
        is_tac=is_tac,
        cap_max=cap_max,
        euph_min=euph_min,
    )

    return {
        "ticker": clean_ticker,
        "years": years,
        "macro_weight_pct": macro_weight_pct,
        "market_weight_pct": market_weight_pct,
        "signal_reference_ticker": ref_ticker,
        "start_date": window.index[0].strftime("%Y-%m-%d"),
        "end_date": window.index[-1].strftime("%Y-%m-%d"),
        "thresholds": {
            "capitulation_max": cap_max,
            "euphoria_min": euph_min,
        },
        "stats": window_stats["Todo"],
        "window_stats": window_stats,
        "episodes": episodes_list,
        "series": points,
    }
