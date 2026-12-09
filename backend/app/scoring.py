"""Motor de scoring V2 (0-100 / escala BofA 0-10), Sub-Scores Macro vs Mercado,
Alerta Temprana Tech, Playbook y Backtest de 10 años.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from app.config import load_weights_config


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


def _damp_hawkish_in_selloff(
    series: pd.Series,
    height_factor: pd.Series,
    strength: float = 1.0,
) -> pd.Series:
    """Atenúa causalmente lecturas restrictivas (> 50) cuando QQQ corrige bajo su SMA 200."""
    eff = (strength * height_factor + (1.0 - strength)).clip(0.0, 1.0)
    return pd.Series(
        np.where(
            series.notna(),
            np.where(height_factor.notna() & (series > 50.0), series * eff, series),
            np.nan,
        ),
        index=series.index,
        dtype=float,
    ).clip(0.0, 100.0)


def classify_bofa_sentiment(
    score: float | None,
    cap_max: float = 25.0,
    euph_min: float = 78.0,
) -> dict[str, str]:
    """Clasifica un score 0-100 en una etiqueta de sentimiento estilo Table 1 de BofA."""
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


def compute_module_scores_and_composite(
    ind: pd.DataFrame,
    config: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Calcula scores 0-100 por módulo (M1-M9), sub-scores Macro/Mercado, Score compuesto y Alerta Tech."""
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
    ew_cfg = cfg["early_warning_tech"]
    th = cfg.get("thresholds", {})

    scored = ind.copy()

    # ==================================================================
    # BLOQUE A — MACROECONOMÍA PURA & POLÍTICA MONETARIA (70%)
    # ==================================================================

    # ------------------------------------------------------------------
    # M1: Liquidez Neta de la Fed (60%) + NFCI (40%)
    # ------------------------------------------------------------------
    liq_roc_score = piecewise_score(
        _col_or_nan(ind, "net_liq_roc_3m_pct"),
        xp=[-8.0, -4.0, -1.5, 0.0, 2.5, 6.0, 12.0],
        fp=[95.0, 84.0, 70.0, 52.0, 38.0, 20.0, 5.0],
    )
    market_height_factor = piecewise_score(
        _col_or_nan(ind, "qqq_dist_sma200_pct"),
        xp=[-15.0, -8.0, 0.0, 8.0, 16.0],
        fp=[15.0, 30.0, 55.0, 85.0, 100.0],
    ) / 100.0
    qqq_near_high = (
        ind["qqq_near_3m_high"].fillna(False)
        if "qqq_near_3m_high" in ind.columns
        else pd.Series(False, index=ind.index, dtype=bool)
    )
    net_liq_roc = _col_or_nan(ind, "net_liq_roc_3m_pct")
    contracting_at_highs = net_liq_roc.notna() & (net_liq_roc < 0.0) & qqq_near_high

    liq_adj = pd.Series(
        np.where(
            liq_roc_score.notna(),
            np.where(
                market_height_factor.notna() & (liq_roc_score > 50.0),
                50.0 * market_height_factor + (liq_roc_score - 50.0) * market_height_factor,
                liq_roc_score,
            )
            + np.where(contracting_at_highs, 10.0, 0.0),
            np.nan,
        ),
        index=ind.index,
        dtype=float,
    ).clip(0.0, 100.0)

    nfci_score = piecewise_score(
        _col_or_nan(ind, "nfci"),
        xp=[-0.85, -0.60, -0.40, -0.15, 0.10, 0.50, 1.20],
        fp=[86.0, 66.0, 50.0, 35.0, 20.0, 6.0, 0.0],
    )
    scored["score_liquidity"] = _weighted_blend([(liq_adj, 0.60), (nfci_score, 0.40)])

    # ------------------------------------------------------------------
    # M2: Política Monetaria (DGS2-EFFR) y Tipos Reales (DFII10)
    # ------------------------------------------------------------------
    rate_shock_score = piecewise_score(
        _col_or_nan(ind, "dfii10_max_shock_bp"),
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
        [(rate_shock_score, 0.48), (rate_level_score, 0.22), (policy_spread_score, 0.30)]
    )

    sahm_s = _col_or_nan(ind, "sahm")
    dfii10_3m = _col_or_nan(ind, "dfii10_chg_3m_bp")
    dfii10_max_shock = _col_or_nan(ind, "dfii10_max_shock_bp")

    sahm_recession = sahm_s.notna() & (sahm_s >= float(th.get("sahm_recession", 0.50)))
    rates_falling = dfii10_3m.notna() & (dfii10_3m < -20.0)
    m2_adjusted = np.where(
        sahm_recession & rates_falling,
        np.minimum(m2_base, 22.0),
        m2_base,
    )
    acute_rate_shock = dfii10_max_shock.notna() & (
        dfii10_max_shock >= float(th.get("real_rates_shock_bp", 35.0))
    )
    m2_adjusted = np.where(acute_rate_shock & ~sahm_recession, np.maximum(m2_adjusted, 78.0), m2_adjusted)
    m2_raw = pd.Series(m2_adjusted, index=ind.index, dtype=float).clip(0.0, 100.0)
    # Factor causal de amortiguación bajo SMA 200 (1.00 si QQQ >= +4% sobre SMA 200):
    # evita que tipos reales o inflación rezagada marquen "euforia" durante un desplome bursátil.
    selloff_height_factor = piecewise_score(
        _col_or_nan(ind, "qqq_dist_sma200_pct"),
        xp=[-15.0, -8.0, -2.0, 4.0],
        fp=[15.0, 30.0, 62.0, 100.0],
    ) / 100.0
    scored["score_real_rates"] = _damp_hawkish_in_selloff(m2_raw, selloff_height_factor, strength=1.0)

    # ------------------------------------------------------------------
    # M3: Crecimiento Económico, Actividad y Empleo (3Ps: Profits) ★ NUEVO
    # Boom sobrecalentado -> score alto (riesgo de restricción monetaria)
    # Desaceleración severa / recesión -> score bajo (zona de capitulación)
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
    icsa_score = piecewise_score(
        _col_or_nan(ind, "icsa_vs_52w_min_pct"),
        xp=[0.0, 4.0, 10.0, 18.0, 30.0, 50.0, 90.0],
        fp=[82.0, 72.0, 56.0, 38.0, 20.0, 8.0, 0.0],
    )
    permit_score = piecewise_score(
        _col_or_nan(ind, "permit_yoy_pct"),
        xp=[-30.0, -15.0, -5.0, 2.0, 10.0, 20.0, 35.0],
        fp=[6.0, 18.0, 36.0, 50.0, 66.0, 82.0, 94.0],
    )
    m3_growth_base = _weighted_blend(
        [
            (cfnai_score, 0.35),
            (indpro_score, 0.25),
            (icsa_score, 0.25),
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
    # M4: Inflación y Expectativas de Precios (3Ps: Policy) ★ NUEVO
    # Core PCE caliente / breakevens al alza -> score alto (riesgo hawkish)
    # Desinflación hacia <= 2% / breakevens cayendo -> score bajo (estímulo)
    # ------------------------------------------------------------------
    pce_yoy_score = piecewise_score(
        _col_or_nan(ind, "core_pce_yoy_pct"),
        xp=[1.0, 1.6, 2.0, 2.4, 2.8, 3.5, 4.8],
        fp=[12.0, 26.0, 42.0, 58.0, 74.0, 88.0, 98.0],
    )
    pce_3m_score = piecewise_score(
        _col_or_nan(ind, "core_pce_3m_ann_pct"),
        xp=[0.5, 1.5, 2.0, 2.6, 3.2, 4.2, 5.5],
        fp=[10.0, 26.0, 42.0, 58.0, 76.0, 90.0, 98.0],
    )
    t5yie_level_score = piecewise_score(
        _col_or_nan(ind, "t5yie"),
        xp=[1.0, 1.5, 1.9, 2.2, 2.5, 2.8, 3.3],
        fp=[6.0, 18.0, 36.0, 52.0, 68.0, 84.0, 96.0],
    )
    t5yie_mom_score = piecewise_score(
        _col_or_nan(ind, "t5yie_chg_3m_bp"),
        xp=[-60.0, -30.0, -10.0, 0.0, 15.0, 35.0, 60.0],
        fp=[6.0, 20.0, 38.0, 50.0, 66.0, 82.0, 95.0],
    )
    m4_raw = _weighted_blend(
        [
            (pce_yoy_score, 0.35),
            (pce_3m_score, 0.25),
            (t5yie_level_score, 0.25),
            (t5yie_mom_score, 0.15),
        ]
    )
    # Atenuación parcial (85%) bajo SMA 200 para conservar cautela relativa en estanflación
    scored["score_inflation"] = _damp_hawkish_in_selloff(m4_raw, selloff_height_factor, strength=0.85)

    # ------------------------------------------------------------------
    # M5: Estrés Crediticio y Financiero — "The Price of Risk" ★ AMPLIADO
    # Combina OAS (HY/BBB/CCC), STLFSI4 (1993+), SLOOS (1990+) y BofA Credit ETFs (2012+)
    # ------------------------------------------------------------------
    hy_score = piecewise_score(
        _col_or_nan(ind, "hy_oas_bp"),
        xp=[260.0, 330.0, 400.0, 500.0, 650.0, 850.0],
        fp=[88.0, 72.0, 50.0, 15.0, 5.0, 0.0],
    )
    bbb_score = piecewise_score(
        _col_or_nan(ind, "bbb_oas_bp"),
        xp=[80.0, 100.0, 118.0, 130.0, 170.0, 240.0],
        fp=[88.0, 70.0, 46.0, 15.0, 5.0, 0.0],
    )
    ccc_score = piecewise_score(
        _col_or_nan(ind, "ccc_oas_bp"),
        xp=[650.0, 820.0, 980.0, 1200.0, 1500.0, 1900.0],
        fp=[88.0, 72.0, 50.0, 18.0, 6.0, 0.0],
    )
    stlfsi_score = piecewise_score(
        _col_or_nan(ind, "stlfsi4"),
        xp=[-0.85, -0.45, -0.10, 0.30, 0.85, 1.50, 2.80],
        fp=[86.0, 68.0, 52.0, 36.0, 20.0, 8.0, 0.0],
    )
    sloos_score = piecewise_score(
        _col_or_nan(ind, "sloos_ci"),
        xp=[-25.0, -8.0, 5.0, 20.0, 40.0, 65.0],
        fp=[85.0, 68.0, 52.0, 34.0, 16.0, 4.0],
    )
    credit_tech_score = _weighted_blend(
        [
            (_col_or_nan(ind, "hyg_ief_2y_minmax").clip(0.0, 100.0), 0.60),
            (_col_or_nan(ind, "emb_ief_2y_minmax").clip(0.0, 100.0), 0.40),
        ]
    )
    m5_base = _weighted_blend(
        [
            (hy_score, 0.24),
            (bbb_score, 0.16),
            (ccc_score, 0.12),
            (stlfsi_score, 0.20),
            (sloos_score, 0.10),
            (credit_tech_score, 0.18),
        ]
    )
    credit_buy = (
        ind["credit_priority_buy"].fillna(False)
        if "credit_priority_buy" in ind.columns
        else pd.Series(False, index=ind.index, dtype=bool)
    )
    scored["score_price_of_risk"] = pd.Series(
        np.where(m5_base.notna() & credit_buy, np.minimum(m5_base, 16.0), m5_base),
        index=ind.index,
        dtype=float,
    )

    # ==================================================================
    # BLOQUE B — MERCADO, POSICIONAMIENTO Y TÉCNICOS · BOFA (30%)
    # ==================================================================

    # ------------------------------------------------------------------
    # M6: Sobreextensión Tech (QQQ), Semis (SMH) y Factor Growth (IWF/IWD)
    # ------------------------------------------------------------------
    qqq_dist_s = _col_or_nan(ind, "qqq_dist_sma200_pct")
    smh_dist_s = _col_or_nan(ind, "smh_dist_sma200_pct")
    qqq_ext_score = piecewise_score(
        qqq_dist_s,
        xp=[-20.0, -10.0, -4.0, 0.0, 8.0, 16.0, 24.0],
        fp=[0.0, 12.0, 28.0, 44.0, 64.0, 86.0, 100.0],
    )
    smh_ext_score = piecewise_score(
        smh_dist_s,
        xp=[-28.0, -15.0, -6.0, 0.0, 12.0, 25.0, 38.0],
        fp=[0.0, 12.0, 28.0, 44.0, 64.0, 86.0, 100.0],
    )
    growth_factor_score = _col_or_nan(ind, "iwf_iwd_2y_minmax").clip(0.0, 100.0)
    m6_base = _weighted_blend(
        [(qqq_ext_score, 0.40), (smh_ext_score, 0.35), (growth_factor_score, 0.25)]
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
    # M7: Amplitud US (60%) + Amplitud Global BofA (40%) + prima divergencia bajista
    # ------------------------------------------------------------------
    us_breadth = _col_or_nan(ind, "pct_sectors_above_sma200").clip(0.0, 100.0)
    global_breadth = _col_or_nan(ind, "pct_global_above_sma200").clip(0.0, 100.0)
    breadth_base = _weighted_blend([(us_breadth, 0.60), (global_breadth, 0.40)])
    breadth_scaled = piecewise_score(
        breadth_base,
        xp=[0.0, 15.0, 35.0, 55.0, 75.0, 90.0, 100.0],
        fp=[0.0, 10.0, 28.0, 46.0, 66.0, 86.0, 98.0],
    )
    div_flag = (
        ind["breadth_bearish_divergence"].fillna(False)
        if "breadth_bearish_divergence" in ind.columns
        else pd.Series(False, index=ind.index, dtype=bool)
    )
    scored["score_market_breadth"] = pd.Series(
        np.where(breadth_scaled.notna(), np.clip(breadth_scaled + np.where(div_flag, 12.0, 0.0), 0.0, 100.0), np.nan),
        index=ind.index,
        dtype=float,
    )

    # ------------------------------------------------------------------
    # M8: Volatilidad Nasdaq (^VXN) y Estructura Temporal (^VIX / ^VIX3M)
    # ------------------------------------------------------------------
    vxn_score = piecewise_score(
        _col_or_nan(ind, "vxn"),
        xp=[13.0, 17.0, 20.0, 24.0, 32.0, 42.0],
        fp=[100.0, 85.0, 66.0, 45.0, 15.0, 0.0],
    )
    term_score = piecewise_score(
        _col_or_nan(ind, "vix_term_ratio"),
        xp=[0.78, 0.85, 0.90, 0.95, 1.00, 1.15],
        fp=[100.0, 85.0, 66.0, 44.0, 15.0, 0.0],
    )
    scored["score_volatility"] = _weighted_blend([(vxn_score, 0.55), (term_score, 0.45)])

    # ------------------------------------------------------------------
    # M9: Posicionamiento Cross-Asset y Cíclicos/Defensivos (Metodología BofA)
    # 60% Cíclicos/Defensivos + 20% SPY/TLT + 10% EEM/SPY + 10% XLK/XLP
    # ------------------------------------------------------------------
    scored["score_cyclicals_defensives"] = _weighted_blend(
        [
            (_col_or_nan(ind, "cyc_def_ma5").clip(0.0, 100.0), 0.60),
            (_col_or_nan(ind, "spy_tlt_2y_pct").clip(0.0, 100.0), 0.20),
            (_col_or_nan(ind, "eem_spy_2y_pct").clip(0.0, 100.0), 0.10),
            (_col_or_nan(ind, "xlk_xlp_2y_pct").clip(0.0, 100.0), 0.10),
        ]
    )

    # ==================================================================
    # SUB-SCORES (MACRO PURO 70% vs MERCADO & BOFA 30%) + SCORE COMPUESTO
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
    all_pairs: list[tuple[pd.Series, float]] = []

    for mod_id, col_name in module_score_cols.items():
        w = float(weights.get(mod_id, 0.0))
        if w <= 0.0:
            continue
        pair = (scored[col_name], w)
        all_pairs.append(pair)
        if module_groups.get(mod_id, "macro") == "macro":
            macro_pairs.append(pair)
        else:
            market_pairs.append(pair)

    raw_macro = _weighted_blend(macro_pairs) if macro_pairs else pd.Series(np.nan, index=ind.index)
    # Restauración causal de dispersión (1.50x sobre el centro 50):
    # promediar 5 pilares macro ortogonales comprime el rango efectivo a ~[16, 74];
    # restaurar la escala equipara su rango dinámico al sub-score de mercado sin sesgo futuro.
    scored["macro_subscore"] = (50.0 + 1.50 * (raw_macro - 50.0)).clip(0.0, 100.0)
    scored["market_subscore"] = _weighted_blend(market_pairs) if market_pairs else pd.Series(np.nan, index=ind.index)

    macro_total_w = sum(w for _, w in macro_pairs)
    market_total_w = sum(w for _, w in market_pairs)
    scored["growth_macro_score"] = _weighted_blend(
        [
            (scored["macro_subscore"], macro_total_w),
            (scored["market_subscore"], market_total_w),
        ]
    )

    # ------------------------------------------------------------------
    # Alerta Temprana Tech (Override táctico): >= 3 de 4 condiciones simultáneas
    # ------------------------------------------------------------------
    vxn_s = _col_or_nan(ind, "vxn")
    iwf_s = _col_or_nan(ind, "iwf_iwd_2y_minmax")

    cond_1 = (
        (qqq_dist_s.notna() & (qqq_dist_s > float(ew_cfg["qqq_sma200_pct"])))
        | (smh_dist_s.notna() & (smh_dist_s > float(ew_cfg["smh_sma200_pct"])))
    )
    cond_2 = vxn_s.notna() & (vxn_s < float(ew_cfg["vxn_below"]))
    cond_3 = (
        (net_liq_roc.notna() & (net_liq_roc < float(ew_cfg["net_liq_3m_below_pct"])))
        | (dfii10_max_shock.notna() & (dfii10_max_shock > float(ew_cfg["dfii10_rise_bp"])))
    )
    cond_4 = div_flag | (iwf_s.notna() & (iwf_s > float(ew_cfg["iwf_iwd_above"])))

    scored["ew_cond_1_extension"] = cond_1
    scored["ew_cond_2_vxn"] = cond_2
    scored["ew_cond_3_liq_rates"] = cond_3
    scored["ew_cond_4_breadth_growth"] = cond_4
    scored["ew_conditions_met"] = (
        cond_1.astype(int) + cond_2.astype(int) + cond_3.astype(int) + cond_4.astype(int)
    )
    ew_min_score = float(ew_cfg.get("min_score", 0.0))
    ew_min_macro = float(ew_cfg.get("min_macro_score", 0.0))
    ew_regime_gate = (
        scored["growth_macro_score"].notna()
        & (scored["growth_macro_score"] >= ew_min_score)
        & scored["macro_subscore"].notna()
        & (scored["macro_subscore"] >= ew_min_macro)
    )
    scored["ew_regime_gate_met"] = ew_regime_gate
    scored["tech_early_warning"] = (
        scored["ew_conditions_met"] >= int(ew_cfg.get("min_conditions", 3))
    ) & ew_regime_gate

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


def _compute_historical_anchors(scored: pd.DataFrame) -> list[dict[str, Any]]:
    """Extrae hitos históricos reales del propio score (Mar'20, Oct'22, Jul'24, Abr'25) para el velocímetro BofA."""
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


def build_dashboard_payload(
    scored: pd.DataFrame,
    metadata: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construye el JSON completo V2 con 9 módulos agrupados (70% Macro / 30% Mercado) + BofA Gauge."""
    cfg = config or load_weights_config()
    weights = cfg["weights"]
    module_groups = cfg.get("module_groups", {})
    ew_cfg = cfg["early_warning_tech"]
    th = cfg.get("thresholds", {})
    zone_cfg = cfg.get("zone_thresholds", {})
    cap_max = float(zone_cfg.get("capitulation_max", 25.0))
    euph_min = float(zone_cfg.get("euphoria_min", 78.0))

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

    # Checklist de Alerta Temprana Tech (4 condiciones + filtro de régimen)
    qqq_dist = _clean_float(latest.get("qqq_dist_sma200_pct"), 1)
    smh_dist = _clean_float(latest.get("smh_dist_sma200_pct"), 1)
    vxn_now = _clean_float(latest.get("vxn"), 1)
    liq_3m_pct = _clean_float(latest.get("net_liq_roc_3m_pct"), 1)
    dfii10_shock = _clean_float(latest.get("dfii10_max_shock_bp"), 0)
    iwf_iwd_now = _clean_float(latest.get("iwf_iwd_2y_minmax"), 0)
    div_now = bool(latest["breadth_bearish_divergence"]) if pd.notna(latest.get("breadth_bearish_divergence")) else False
    gate_met_now = bool(latest["ew_regime_gate_met"]) if pd.notna(latest.get("ew_regime_gate_met")) else True

    early_warning = {
        "active": bool(latest["tech_early_warning"]),
        "conditions_met": int(latest["ew_conditions_met"]),
        "required": int(ew_cfg.get("min_conditions", 3)),
        "min_score": float(ew_cfg.get("min_score", 0.0)),
        "min_macro_score": float(ew_cfg.get("min_macro_score", 0.0)),
        "regime_gate_met": gate_met_now,
        "badge_label": "Riesgo de Techo Tech",
        "conditions": [
            {
                "id": "extension",
                "label": f"QQQ > +{ew_cfg['qqq_sma200_pct']:.0f}% o SMH > +{ew_cfg['smh_sma200_pct']:.0f}% sobre SMA 200",
                "met": bool(latest["ew_cond_1_extension"]),
                "reading": f"QQQ {_fmt_signed(qqq_dist, '%')} · SMH {_fmt_signed(smh_dist, '%')}",
            },
            {
                "id": "vxn",
                "label": f"^VXN < {ew_cfg['vxn_below']:.1f} (complacencia Nasdaq)",
                "met": bool(latest["ew_cond_2_vxn"]),
                "reading": f"^VXN {vxn_now:.1f}" if vxn_now is not None else "N/D",
            },
            {
                "id": "liq_rates",
                "label": f"Liquidez neta 3M < {ew_cfg['net_liq_3m_below_pct']:.1f}% o DFII10 > +{ew_cfg['dfii10_rise_bp']:.0f} pb (1-3M)",
                "met": bool(latest["ew_cond_3_liq_rates"]),
                "reading": f"Liq 3M {_fmt_signed(liq_3m_pct, '%')} · DFII10 {_fmt_signed(dfii10_shock, ' pb', 0)}",
            },
            {
                "id": "breadth_growth",
                "label": f"Divergencia bajista QQQE/QQQ o IWF/IWD > {ew_cfg['iwf_iwd_above']:.0f}",
                "met": bool(latest["ew_cond_4_breadth_growth"]),
                "reading": f"Div: {'Sí' if div_now else 'No'} · IWF/IWD {iwf_iwd_now:.0f}/100" if iwf_iwd_now is not None else "N/D",
            },
        ],
    }

    def _meta_tags(mod_id: str, pillar_3p: str, score_val: float | None) -> dict[str, Any]:
        cat = module_groups.get(mod_id, "macro")
        return {
            "category": cat,
            "category_label": "Macro Puro" if cat == "macro" else "Mercado · BofA",
            "pillar_3p": pillar_3p,
            "sentiment": classify_bofa_sentiment(score_val, cap_max=cap_max, euph_min=euph_min),
        }

    # ==================================================================
    # BLOQUE A — MACROECONOMÍA PURA (M1–M5 · 70%)
    # ==================================================================

    # --- M1: Liquidez Neta y Condiciones Financieras (18%) ---
    m1_score = _clean_float(latest.get("score_liquidity"), 1)
    net_liq_now = _clean_float(latest.get("net_liquidity_bn"), 0)
    net_liq_chg_bn = _clean_float(latest.get("net_liq_chg_3m_bn"), 0)
    nfci_now = _clean_float(latest.get("nfci"), 2)
    m1_note = (
        f"Liquidez neta de la Fed en ${net_liq_now:,.0f}B ({_fmt_signed(liq_3m_pct, '%')} en 3M) y NFCI en {_fmt_signed(nfci_now, '', 2)}. "
        + (
            "La liquidez se contrae en 3 meses: viento en contra directo para múltiplos tech."
            if (liq_3m_pct is not None and liq_3m_pct < 0)
            else "Liquidez estable o expansiva en 3 meses: sin drenaje agudo de balance por ahora."
        )
    ) if net_liq_now is not None else "Datos de liquidez en actualización."

    module_1 = {
        "id": "liquidity",
        "number": 1,
        "title": "Liquidez Neta y Condiciones Financieras",
        "subtitle": "WALCL − TGA − RRP (miles de millones USD) · tasa de cambio 3M y Chicago Fed NFCI · 5 años",
        "weight": weights["liquidity"],
        "score": m1_score,
        **_meta_tags("liquidity", "Policy", m1_score),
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

    policy_clause = (
        f"Sesgo Fed (DGS2 {dgs2_now:.2f}% − EFFR {effr_now:.2f}%): {_fmt_signed(policy_spread_now, ' pb', 0)} ({policy_stance_now})."
        if (dgs2_now is not None and effr_now is not None and policy_spread_now is not None)
        else ""
    )
    if cycle_now == "Alerta Recesión":
        m2_note = (
            f"Regla de Sahm en {sahm_now:.2f} (>= 0.50): alerta de recesión activa. "
            f"DFII10 en {dfii10_now:.2f}% ({_fmt_signed(dfii10_3m, ' pb', 0)} en 3M). {policy_clause}"
        )
    elif cycle_now == "Presión de Tipos":
        m2_note = (
            f"DFII10 en {dfii10_now:.2f}% con repunte rápido ({_fmt_signed(dfii10_1m, ' pb', 0)} en 1M, {_fmt_signed(dfii10_3m, ' pb', 0)} en 3M > +35 pb): "
            f"presión directa sobre valoraciones growth. {policy_clause}"
        )
    else:
        m2_note = (
            f"Tipo real 10Y (DFII10) en {dfii10_now:.2f}% ({_fmt_signed(dfii10_1m, ' pb', 0)} en 1M, {_fmt_signed(dfii10_3m, ' pb', 0)} en 3M) "
            f"y curva 10Y-2Y en {_fmt_signed(t10y2y_now, '%', 2)}. {policy_clause}"
        )

    module_2 = {
        "id": "real_rates",
        "number": 2,
        "title": "Política Monetaria y Tipos Reales",
        "subtitle": "TIPS 10 años (DFII10), curva 10Y-2Y y sesgo Fed implícito (Treasury 2Y DGS2 vs. EFFR) · 5 años",
        "weight": weights["real_rates"],
        "score": m2_score,
        **_meta_tags("real_rates", "Policy", m2_score),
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

    # --- M3: Crecimiento Económico, Actividad y Empleo (14%) ★ NUEVO ---
    m3_score = _clean_float(latest.get("score_economic_growth"), 1)
    cfnai_now = _clean_float(latest.get("cfnai"), 2)
    indpro_yoy_now = _clean_float(latest.get("indpro_yoy_pct"), 1)
    permit_yoy_now = _clean_float(latest.get("permit_yoy_pct"), 1)
    icsa_4w_now = _clean_float(latest.get("icsa_4w_ma"), 0)
    icsa_vs_min_now = _clean_float(latest.get("icsa_vs_52w_min_pct"), 1)

    if (sahm_now is not None and sahm_now >= 0.50) or (cfnai_now is not None and cfnai_now <= -0.70):
        growth_state = "contracción / riesgo recesivo (pilar Profits en capitulación)"
    elif cfnai_now is not None and cfnai_now >= 0.50:
        growth_state = "expansión sobrecalentada (riesgo de freno monetario)"
    elif (cfnai_now is not None and cfnai_now < -0.25) or (icsa_vs_min_now is not None and icsa_vs_min_now >= 20.0):
        growth_state = "desaceleración moderada de actividad/empleo"
    else:
        growth_state = "expansión cercana a tendencia sin recalentamiento ni recesión"

    m3_note = (
        f"Actividad en {growth_state}: Chicago Fed CFNAI (85 indicadores) en {_fmt_signed(cfnai_now, '', 2)}, "
        f"Producción Industrial {_fmt_signed(indpro_yoy_now, '% YoY')}, Permisos de construcción {_fmt_signed(permit_yoy_now, '% YoY')}, "
        f"peticiones de paro (4S) en {icsa_4w_now:.0f}k ({_fmt_signed(icsa_vs_min_now, '%')} vs mín. 52S) y Regla de Sahm en {sahm_now:.2f}."
        if (cfnai_now is not None and icsa_4w_now is not None and sahm_now is not None)
        else "Indicadores de crecimiento económico en actualización."
    )

    module_3 = {
        "id": "economic_growth",
        "number": 3,
        "title": "Crecimiento Económico, Actividad y Empleo",
        "subtitle": "Chicago Fed CFNAI-MA3 (85 indicadores), Producción Industrial (% YoY), Permisos de construcción (% YoY), Paro semanal (ICSA 4S) y Sahm · 5 años",
        "weight": weights["economic_growth"],
        "score": m3_score,
        **_meta_tags("economic_growth", "Profits", m3_score),
        "kpis": {
            "cfnai": cfnai_now,
            "indpro_yoy_pct": indpro_yoy_now,
            "permit_yoy_pct": permit_yoy_now,
            "icsa_4w_k": icsa_4w_now,
            "icsa_vs_52w_min_pct": icsa_vs_min_now,
            "sahm": sahm_now,
        },
        "interpretation": m3_note,
        "series": _series_to_points(
            scored,
            {
                "cfnai": "cfnai",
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

    # --- M4: Inflación y Expectativas de Precios (10%) ★ NUEVO ---
    m4_score = _clean_float(latest.get("score_inflation"), 1)
    pce_yoy_now = _clean_float(latest.get("core_pce_yoy_pct"), 2)
    pce_3m_now = _clean_float(latest.get("core_pce_3m_ann_pct"), 2)
    cpi_yoy_now = _clean_float(latest.get("core_cpi_yoy_pct"), 2)
    t5yie_now = _clean_float(latest.get("t5yie"), 2)
    t10yie_now = _clean_float(latest.get("t10yie"), 2)
    t5yifr_now = _clean_float(latest.get("t5yifr"), 2)
    t5yie_3m_bp = _clean_float(latest.get("t5yie_chg_3m_bp"), 0)

    if (pce_yoy_now is not None and pce_yoy_now >= 2.8) or (t5yie_now is not None and t5yie_now >= 2.6):
        infl_diag = "presión inflacionaria elevada por encima del objetivo Fed (2.0%): limita recortes y presiona valoraciones."
    elif (pce_yoy_now is not None and pce_yoy_now <= 2.1) and (t5yie_now is not None and t5yie_now <= 2.2):
        infl_diag = "desinflación consolidada cerca del objetivo Fed (2.0%): margen monetario favorable."
    else:
        infl_diag = "inflación contenida pero vigilada sobre el objetivo del 2.0%, con expectativas de mercado ancladas."

    m4_note = (
        f"Core PCE en {pce_yoy_now:.2f}% YoY (ritmo 3M anualizado: {pce_3m_now:.2f}%), Core CPI en {cpi_yoy_now:.2f}% YoY, "
        f"breakeven 5Y (T5YIE) en {t5yie_now:.2f}% ({_fmt_signed(t5yie_3m_bp, ' pb', 0)} en 3M) y 5Y5Y forward en {t5yifr_now:.2f}%: {infl_diag}"
        if (pce_yoy_now is not None and cpi_yoy_now is not None and t5yie_now is not None and t5yifr_now is not None and pce_3m_now is not None)
        else "Datos de inflación y expectativas en actualización."
    )

    module_4 = {
        "id": "inflation",
        "number": 4,
        "title": "Inflación y Expectativas de Precios",
        "subtitle": "Core PCE (% YoY y ritmo 3M anual.), Core CPI (% YoY) vs. objetivo Fed (2.0%) · breakevens diarios T5YIE y T5YIFR · 5 años",
        "weight": weights["inflation"],
        "score": m4_score,
        **_meta_tags("inflation", "Policy", m4_score),
        "kpis": {
            "core_pce_yoy_pct": pce_yoy_now,
            "core_pce_3m_ann_pct": pce_3m_now,
            "core_cpi_yoy_pct": cpi_yoy_now,
            "t5yie": t5yie_now,
            "t10yie": t10yie_now,
            "t5yifr": t5yifr_now,
            "t5yie_chg_3m_bp": t5yie_3m_bp,
        },
        "interpretation": m4_note,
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

    # --- M5: Estrés Crediticio y Financiero — "The Price of Risk" (12%) ★ AMPLIADO ---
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

    stlfsi_now = _clean_float(latest.get("stlfsi4"), 2)
    sloos_now = _clean_float(latest.get("sloos_ci"), 1)
    hyg_ief_now = _clean_float(latest.get("hyg_ief_2y_minmax"), 0)
    emb_ief_now = _clean_float(latest.get("emb_ief_2y_minmax"), 0)

    hy_buy_th = float(th.get("hy_priority_buy_bp", 500.0))
    bbb_buy_th = float(th.get("bbb_priority_buy_bp", 130.0))
    ccc_buy_th = float(th.get("ccc_priority_buy_bp", 1200.0))
    stlfsi_buy_th = float(th.get("stlfsi_stress_buy", 1.5))

    credit_triggers: list[str] = []
    if hy_now is not None and hy_now > hy_buy_th:
        credit_triggers.append(f"US HY OAS {hy_now:.0f} bp (>{hy_buy_th:.0f})")
    if bbb_now is not None and bbb_now > bbb_buy_th:
        credit_triggers.append(f"US BBB OAS {bbb_now:.0f} bp (>{bbb_buy_th:.0f})")
    if ccc_now is not None and ccc_now > ccc_buy_th:
        credit_triggers.append(f"US CCC OAS {ccc_now:.0f} bp (>{ccc_buy_th:.0f})")
    if stlfsi_now is not None and stlfsi_now > stlfsi_buy_th:
        credit_triggers.append(f"STLFSI4 {stlfsi_now:+.2f} (>{stlfsi_buy_th:.1f})")

    credit_buy_now = bool(latest["credit_priority_buy"]) if pd.notna(latest.get("credit_priority_buy")) else False
    credit_meta = metadata.get("credit_history", {})
    span_years = credit_meta.get("span_years")
    is_limited_csv = bool(credit_meta.get("is_limited_csv_window", False))
    if span_years is not None and span_years < 5:
        credit_window_label = f"{span_years} años (límite ICE BofA en FRED)"
    elif is_limited_csv:
        credit_window_label = "3 años (FRED público)"
    else:
        credit_window_label = "10 años (FRED API)"

    def _credit_status(val: float | None, buy_th: float, tight_th: float) -> dict[str, str]:
        if val is None:
            return {"level": "neutral", "text": "sin datos"}
        if val > buy_th:
            return {"level": "buy", "text": "amplio: estrés — alerta prioritaria de compra"}
        if val >= buy_th * 0.88:
            return {"level": "watch", "text": "ensanchándose: vigilar estrés de crédito"}
        if val <= tight_th:
            return {"level": "tight", "text": "estrecho: apetito elevado / complacencia"}
        return {"level": "normal", "text": "normal"}

    hy_status = _credit_status(hy_now, hy_buy_th, 320.0)
    bbb_status = _credit_status(bbb_now, bbb_buy_th, 95.0)
    ccc_status = _credit_status(ccc_now, ccc_buy_th, 820.0)

    stress_tail = (
        f"STLFSI4 en {_fmt_signed(stlfsi_now, '', 2)}, bancos SLOOS C&I en {_fmt_signed(sloos_now, '%', 1)} "
        f"y técnicos de crédito BofA (HYG/IEF {hyg_ief_now:.0f}/100 · EMB/IEF {emb_ief_now:.0f}/100)."
        if (stlfsi_now is not None and sloos_now is not None and hyg_ief_now is not None and emb_ief_now is not None)
        else ""
    )
    if credit_buy_now:
        trig_txt = ", ".join(credit_triggers) if credit_triggers else "umbral de estrés superado"
        m5_note = (
            f"ALERTA PRIORITARIA DE ESTRÉS CREDITICIO ({trig_txt}). "
            f"HY {hy_now:.0f} bp · BBB {bbb_now:.0f} bp · CCC {ccc_now:.0f} bp. {stress_tail}"
            if (hy_now is not None and bbb_now is not None and ccc_now is not None)
            else f"ALERTA PRIORITARIA DE ESTRÉS CREDITICIO ({trig_txt}). {stress_tail}"
        )
    else:
        m5_note = (
            f"HY OAS en {hy_now:.0f} bp, BBB en {bbb_now:.0f} bp y CCC distressed en {ccc_now:.0f} bp. {stress_tail} "
            "Sin señales de fractura sistémica (alerta prioritaria si HY > 500, BBB > 130, CCC > 1200 o STLFSI4 > +1.5)."
            if (hy_now is not None and bbb_now is not None and ccc_now is not None)
            else f"Datos de estrés financiero y crédito en actualización. {stress_tail}"
        )

    module_5 = {
        "id": "price_of_risk",
        "number": 5,
        "title": "Estrés Crediticio y Financiero (The Price of Risk)",
        "subtitle": f"OAS HY / BBB / CCC ({credit_window_label}), estrés St. Louis Fed (STLFSI4), bancos SLOOS y BofA Credit Technicals (HYG/IEF, EMB/IEF)",
        "weight": weights["price_of_risk"],
        "score": m5_score,
        **_meta_tags("price_of_risk", "Credit & Stress", m5_score),
        "priority_buy_alert": credit_buy_now,
        "priority_triggers": credit_triggers,
        "window_label": credit_window_label,
        "is_limited_csv_window": is_limited_csv,
        "kpis": {
            "stlfsi4": stlfsi_now,
            "sloos_ci": sloos_now,
            "hyg_ief_2y_minmax": hyg_ief_now,
            "emb_ief_2y_minmax": emb_ief_now,
            "lqd_ief_2y_minmax": _clean_float(latest.get("lqd_ief_2y_minmax"), 0),
        },
        "hy": {
            "label": "US High Yield (BAMLH0A0HYM2)",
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
            "label": "US BBB Investment Grade (BAMLC0A4CBBB)",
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
            "label": "US CCC & Lower Distressed (BAMLH0A3HYC)",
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
                "score": "score_price_of_risk",
            },
            years=5,
            stride=2,
            digits=2,
        ),
        "interpretation": m5_note.strip(),
    }

    # ==================================================================
    # BLOQUE B — MERCADO, POSICIONAMIENTO Y TÉCNICOS · BOFA (M6–M9 · 30%)
    # ==================================================================

    # --- M6: Sobreextensión Tech, Semis y Factor Growth (10%) ---
    m6_score = _clean_float(latest.get("score_tech_extension"), 1)
    if (qqq_dist is not None and qqq_dist > 16) or (smh_dist is not None and smh_dist > 25) or (iwf_iwd_now is not None and iwf_iwd_now > 85):
        m6_note = (
            f"Sobrecalentamiento tech: QQQ {_fmt_signed(qqq_dist, '%')} y SMH {_fmt_signed(smh_dist, '%')} vs SMA 200; "
            f"factor Growth/Value (IWF/IWD) en {iwf_iwd_now:.0f}/100. Zona histórica de asimetría desfavorable para perseguir precio."
        )
    elif (qqq_dist is not None and qqq_dist < -10) or (smh_dist is not None and smh_dist < -15):
        m6_note = (
            f"Capitulación técnica: QQQ {_fmt_signed(qqq_dist, '%')} y SMH {_fmt_signed(smh_dist, '%')} bajo su SMA 200. "
            "Desviaciones de este calibre suelen abrir ventanas atractivas de compra escalonada."
        )
    else:
        m6_note = (
            f"QQQ {_fmt_signed(qqq_dist, '%')} y SMH {_fmt_signed(smh_dist, '%')} respecto a su SMA 200; "
            f"ratio Growth/Value (IWF/IWD) en {iwf_iwd_now:.0f} de 100 (rango 2 años). Sin extremos de euforia ni capitulación."
        )

    module_6 = {
        "id": "tech_extension",
        "number": 6,
        "title": "Sobreextensión Tech, Semis y Factor Growth",
        "subtitle": "distancia porcentual de QQQ y SMH frente a su SMA 200 · IWF/IWD normalizado 0–100 (2 años) · 5 años",
        "weight": weights["tech_extension"],
        "score": m6_score,
        **_meta_tags("tech_extension", "Positioning", m6_score),
        "kpis": {
            "qqq_dist_sma200_pct": qqq_dist,
            "smh_dist_sma200_pct": smh_dist,
            "iwf_iwd_2y_minmax": iwf_iwd_now,
            "qqq_price": _clean_float(latest.get("price_qqq"), 2),
            "smh_price": _clean_float(latest.get("price_smh"), 2),
        },
        "interpretation": m6_note,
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

    # --- M7: Amplitud US y Global — "How Many Stocks Take Part" (7%) ★ AMPLIADO ---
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

    glb_txt = f"Amplitud Global BofA: {pct_glb_now:.0f}% ({glb_above_n}/{glb_valid_n} mercados > SMA 200)." if pct_glb_now is not None else ""
    if div_now:
        m7_note = (
            f"Divergencia bajista activa: QQQ cerca de máximos de 3M mientras QQQE/QQQ se debilita ({_fmt_signed(qqqe_3m, '%')} en 3M). "
            f"US: {pct_sec_now:.0f}% ({sec_above_n}/{sec_valid_n} sectores > SMA 200). {glb_txt}"
        )
    elif pct_sec_now is not None and pct_sec_now < cap_max:
        m7_note = (
            f"Amplitud lavada: solo {pct_sec_now:.0f}% de sectores US ({sec_above_n}/{sec_valid_n}) sobre SMA 200 (<{cap_max:.0f}%). "
            f"{glb_txt} Zona histórica para iniciar tramos de compra."
        )
    elif pct_sec_now is not None and pct_sec_now > euph_min:
        m7_note = (
            f"Participación muy extendida: {pct_sec_now:.0f}% de sectores US ({sec_above_n}/{sec_valid_n}) sobre SMA 200 (>{euph_min:.0f}%). "
            f"{glb_txt} RSP/SPY 3M: {_fmt_signed(rsp_3m, '%')}."
        )
    else:
        m7_note = (
            f"Hoy {pct_sec_now:.0f}% de los sectores US ({sec_above_n}/{sec_valid_n}) cotizan sobre su SMA 200. "
            f"{glb_txt} RSP/SPY 3M: {_fmt_signed(rsp_3m, '%')} · QQQE/QQQ 3M: {_fmt_signed(qqqe_3m, '%')}."
        )

    module_7 = {
        "id": "market_breadth",
        "number": 7,
        "title": "Amplitud US y Global (How Many Stocks Take Part)",
        "subtitle": "5 años · arriba: RSP/SPY y QQQE/QQQ (base 100) con SMA 200 · abajo: % 11 sectores US + % 12 mercados globales BofA sobre SMA 200",
        "weight": weights["market_breadth"],
        "score": m7_score,
        **_meta_tags("market_breadth", "Positioning", m7_score),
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

    if (vxn_now is not None and vxn_now < 17.0) and (term_now is not None and term_now < 0.85):
        m8_note = (
            f"Complacencia elevada: ^VXN en {vxn_now:.1f} (< 17) y ^VIX/^VIX3M en {term_now:.2f} (< 0.85). "
            "Cobertura barata o buen entorno para recortar posiciones muy extendidas."
        )
    elif (vxn_now is not None and vxn_now > 32.0) and (term_now is not None and term_now > 1.0):
        m8_note = (
            f"Capitulación de volatilidad: ^VXN en {vxn_now:.1f} (> 32) con curva en backwardation (^VIX/^VIX3M = {term_now:.2f} > 1.0). "
            "Pánico agudo típico de suelos tácticos en Nasdaq."
        )
    elif term_now is not None and term_now > 1.0:
        m8_note = (
            f"Estructura temporal invertida (^VIX/^VIX3M = {term_now:.2f} > 1.0, backwardation) con ^VXN en {vxn_now:.1f}. "
            "Estrés a corto plazo elevado: evitar ventas emocionales."
        )
    else:
        m8_note = (
            f"^VXN en {vxn_now:.1f} y estructura temporal ^VIX/^VIX3M en {term_now:.2f} (contango normal). "
            "Complacencia extrema bajo ^VXN < 17 y ratio < 0.85; capitulación sobre ^VXN > 32 y backwardation (> 1.0)."
        )

    module_8 = {
        "id": "volatility",
        "number": 8,
        "title": "Volatilidad Nasdaq y Estructura Temporal",
        "subtitle": "volatilidad implícita del Nasdaq-100 (^VXN) y curva ^VIX / ^VIX3M · 5 años",
        "weight": weights["volatility"],
        "score": m8_score,
        **_meta_tags("volatility", "Positioning", m8_score),
        "kpis": {
            "vxn": vxn_now,
            "vix": vix_now,
            "vix3m": vix3m_now,
            "vix_term_ratio": term_now,
        },
        "interpretation": m8_note,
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

    # --- M9: Posicionamiento Cross-Asset y Cíclicos/Defensivos (7%) ★ AMPLIADO ---
    m9_score = _clean_float(latest.get("score_cyclicals_defensives"), 1)
    cyc_raw_now = _clean_float(latest.get("cyc_def_raw_0_100"), 0)
    cyc_ma5_now = _clean_float(latest.get("cyc_def_ma5"), 0)
    xlk_xlp_pct = _clean_float(latest.get("xlk_xlp_2y_pct"), 0)
    spy_tlt_pct = _clean_float(latest.get("spy_tlt_2y_pct"), 0)
    eem_spy_pct = _clean_float(latest.get("eem_spy_2y_pct"), 0)

    if cyc_ma5_now is not None and cyc_ma5_now >= euph_min:
        cyc_zone = "en banda roja (estirado: zona de recortar cíclicos hacia defensivos)"
    elif cyc_ma5_now is not None and cyc_ma5_now <= cap_max:
        cyc_zone = "en banda verde (lavado: zona histórica de comprar cíclicos y riesgo)"
    else:
        cyc_zone = "en zona intermedia"

    pos_extra = (
        f" Posicionamiento BofA (percentil 2A): Equity/Bonos (SPY/TLT) en {spy_tlt_pct:.0f}%, "
        f"Flujos EM (EEM/SPY) en {eem_spy_pct:.0f}% y Tech/Consumo (XLK/XLP) en {xlk_xlp_pct:.0f}%."
        if (spy_tlt_pct is not None and eem_spy_pct is not None and xlk_xlp_pct is not None)
        else ""
    )
    m9_note = (
        f"Hoy {cyc_raw_now:.0f} de 100 (línea 5 días: {cyc_ma5_now:.0f}): {cyc_zone}. "
        f"Por debajo de {cap_max:.0f} ha sido zona de compra; por encima de {euph_min:.0f}, zona de recorte.{pos_extra}"
    ) if (cyc_raw_now is not None and cyc_ma5_now is not None) else "Datos insuficientes."

    module_9 = {
        "id": "cyclicals_defensives",
        "number": 9,
        "title": "Posicionamiento Cross-Asset y Cíclicos/Defensivos",
        "subtitle": "Cíclicos (XLY, XLI, XLF, XLK, XLB) vs. Defensivos (XLP, XLU, XLV) rango 2A (MA5) + proxies BofA (SPY/TLT, EEM/SPY, XLK/XLP)",
        "weight": weights["cyclicals_defensives"],
        "score": m9_score,
        **_meta_tags("cyclicals_defensives", "Positioning", m9_score),
        "kpis": {
            "raw_0_100": cyc_raw_now,
            "ma5_0_100": cyc_ma5_now,
            "xlk_xlp_2y_pct": xlk_xlp_pct,
            "spy_tlt_2y_pct": spy_tlt_pct,
            "eem_spy_2y_pct": eem_spy_pct,
        },
        "interpretation": m9_note,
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

    daily_briefing = build_daily_macro_briefing(
        as_of_date=pd.Timestamp(last_dt).strftime("%Y-%m-%d"),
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
            "icsa_4w_k": icsa_4w_now,
            "core_pce_yoy": pce_yoy_now,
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
            "stlfsi4": stlfsi_now,
            "sloos_ci": sloos_now,
            "credit_buy": credit_buy_now,
            "credit_triggers": credit_triggers,
            "cyc_ma5": cyc_ma5_now,
            "xlk_xlp_pct": xlk_xlp_pct,
            "spy_tlt_pct": spy_tlt_pct,
        },
        cap_max=cap_max,
        euph_min=euph_min,
    )

    return {
        "as_of_date": pd.Timestamp(last_dt).strftime("%Y-%m-%d"),
        "metadata": metadata,
        "summary": {
            "growth_macro_score": score_now,
            "bofa_scale_0_10": bofa_0_10,
            "score_1w_delta": score_1w_delta,
            "score_1m_delta": score_1m_delta,
            "macro_subscore": macro_sub_now,
            "macro_weight_pct": macro_weight_pct,
            "macro_sentiment": classify_bofa_sentiment(macro_sub_now, cap_max=cap_max, euph_min=euph_min),
            "market_subscore": market_sub_now,
            "market_weight_pct": market_weight_pct,
            "market_sentiment": classify_bofa_sentiment(market_sub_now, cap_max=cap_max, euph_min=euph_min),
            "macro_market_divergence": macro_market_div,
            "historical_anchors": _compute_historical_anchors(scored),
            "regime": regime,
            "early_warning_tech": early_warning,
            "credit_priority_buy": credit_buy_now,
            "credit_priority_triggers": credit_triggers,
            "sahm": sahm_now,
            "zone_thresholds": {
                "capitulation_max": cap_max,
                "euphoria_min": euph_min,
            },
            "daily_briefing": daily_briefing,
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
    euph_min: float = 78.0,
) -> dict[str, Any]:
    """Genera un resumen editorial diario de 2 párrafos cortos: Macro Puro vs Mercado + contexto global."""
    d_parts = as_of_date.split("-")
    date_es = f"{d_parts[2]}/{d_parts[1]}/{d_parts[0]}" if len(d_parts) == 3 else as_of_date

    if score_1m_delta is not None and abs(score_1m_delta) >= 4.0:
        trend_phrase = (
            f"sube {score_1m_delta:+.1f} pts en el último mes"
            if score_1m_delta > 0
            else f"enfría {score_1m_delta:+.1f} pts en el último mes"
        )
    elif score_1w_delta is not None and abs(score_1w_delta) >= 2.0:
        trend_phrase = f"se mueve {score_1w_delta:+.1f} pts en la última semana"
    else:
        trend_phrase = "se mantiene estable frente a las últimas sesiones"

    valid_mods = [m for m in modules if m.get("score") is not None]
    hot_mods = sorted([m for m in valid_mods if float(m["score"]) >= 65.0], key=lambda m: float(m["score"]), reverse=True)
    cold_mods = sorted([m for m in valid_mods if float(m["score"]) <= 40.0], key=lambda m: float(m["score"]))

    div_pts = (
        market_subscore - macro_subscore
        if (macro_subscore is not None and market_subscore is not None)
        else 0.0
    )

    # Titular sintético del día
    if early_warning.get("active"):
        headline = f"Alerta táctica en tecnología: {early_warning['conditions_met']}/4 señales de techo activas"
    elif score_now >= euph_min:
        headline = f"Zona de euforia ({score_now:.1f}/100 · {bofa_0_10:.1f}/10 BofA): priorizar disciplina y toma parcial"
    elif score_now < cap_max:
        headline = f"Zona de capitulación ({score_now:.1f}/100 · {bofa_0_10:.1f}/10 BofA): ventana histórica de compra escalonada"
    elif abs(div_pts) >= 12.0:
        if div_pts > 0:
            headline = f"Divergencia ({regime['label']}): el mercado ({market_subscore:.0f}) cotiza más caliente que la macro ({macro_subscore:.0f})"
        else:
            headline = f"Divergencia ({regime['label']}): el mercado ({market_subscore:.0f}) descuenta más miedo que la macro ({macro_subscore:.0f})"
    elif hot_mods and cold_mods:
        headline = f"Escenario mixto ({regime['label']}): tensión entre {hot_mods[0]['title'].lower()} y {cold_mods[0]['title'].lower()}"
    else:
        headline = f"Régimen {regime['label'].lower()} ({score_now:.1f}/100 · {bofa_0_10:.1f}/10 BofA): sin extremos de euforia ni pánico"

    # Párrafo 1: Score compuesto, comparación Macro Puro (70%) vs Mercado BofA (30%) y pulso de mercado
    split_clause = ""
    if macro_subscore is not None and market_subscore is not None:
        split_clause = (
            f"El bloque de Macroeconomía Pura ({macro_weight_pct}%) marca {macro_subscore:.1f}/100 frente a "
            f"{market_subscore:.1f}/100 en Mercado & Posicionamiento BofA ({market_weight_pct}%). "
        )

    qqq_d = kpis.get("qqq_dist")
    smh_d = kpis.get("smh_dist")
    vxn = kpis.get("vxn")
    vix_term = kpis.get("vix_term")
    pct_sec = kpis.get("pct_sec")
    pct_glb = kpis.get("pct_glb")

    mkt_parts: list[str] = []
    if qqq_d is not None and smh_d is not None:
        mkt_parts.append(f"QQQ ({_fmt_signed(qqq_d, '%')}) y SMH ({_fmt_signed(smh_d, '%')}) frente a su SMA 200")
    if vxn is not None and vix_term is not None:
        curve_desc = "backwardation" if vix_term > 1.0 else ("contango complaciente" if vix_term < 0.85 else "contango normal")
        mkt_parts.append(f"^VXN en {vxn:.1f} ({curve_desc}, ^VIX/^VIX3M {vix_term:.2f})")
    if pct_sec is not None:
        glb_part = f" y {pct_glb:.0f}% de los 12 mercados globales" if pct_glb is not None else ""
        mkt_parts.append(
            f"amplitud con {pct_sec:.0f}% de sectores US{glb_part} sobre SMA 200"
            + (" y divergencia bajista en QQQE/QQQ" if kpis.get("div_now") else "")
        )

    mkt_sentence = ("En el pulso de mercado: " + "; ".join(mkt_parts) + ". ") if mkt_parts else ""
    ew_clause = (
        f"La Alerta Temprana Tech está ACTIVA ({early_warning['conditions_met']}/4 condiciones)."
        if early_warning.get("active")
        else f"Alerta Temprana Tech inactiva ({early_warning['conditions_met']}/4)."
    )

    p1 = (
        f"Al cierre del {date_es}, MacroCompass marca {score_now:.1f}/100 ({bofa_0_10:.1f}/10 escala BofA · {regime['label']}) y {trend_phrase}. "
        + split_clause
        + mkt_sentence
        + ew_clause
    )

    # Párrafo 2: Fundamentos Macro Puros (Liquidez, Política/Tipos, Crecimiento, Inflación y Crédito/Estrés)
    macro_parts: list[str] = []
    net_liq = kpis.get("net_liquidity_bn")
    liq_3m = kpis.get("liq_3m_pct")
    nfci = kpis.get("nfci")
    if net_liq is not None and liq_3m is not None:
        liq_dir = "contrayéndose" if liq_3m < 0 else "estable/expansiva"
        nfci_txt = f" y NFCI en {_fmt_signed(nfci, '', 2)}" if nfci is not None else ""
        macro_parts.append(
            f"En política monetaria y liquidez, la liquidez neta Fed se mantiene {liq_dir} en ${net_liq:,.0f}B ({_fmt_signed(liq_3m, '%')} 3M){nfci_txt}"
        )

    dfii10 = kpis.get("dfii10")
    dfii10_3m = kpis.get("dfii10_3m")
    pol_bp = kpis.get("policy_spread_bp")
    pol_stance = kpis.get("policy_stance")
    if dfii10 is not None:
        pol_txt = f" y el mercado descuenta tono {str(pol_stance).lower()} (DGS2−EFFR {_fmt_signed(pol_bp, ' pb', 0)})" if pol_bp is not None else ""
        macro_parts.append(
            f"los tipos reales 10Y (DFII10) cotizan en {dfii10:.2f}% ({_fmt_signed(dfii10_3m, ' pb', 0)} en 3M){pol_txt}"
        )

    cfnai = kpis.get("cfnai")
    indpro_yoy = kpis.get("indpro_yoy")
    icsa_4w = kpis.get("icsa_4w_k")
    pce_yoy = kpis.get("core_pce_yoy")
    t5yie = kpis.get("t5yie")
    if cfnai is not None and pce_yoy is not None:
        icsa_txt = f", paro semanal (4S) en {icsa_4w:.0f}k" if icsa_4w is not None else ""
        ind_txt = f", INDPRO {_fmt_signed(indpro_yoy, '% YoY')}" if indpro_yoy is not None else ""
        t5_txt = f" / breakeven 5Y {t5yie:.2f}%" if t5yie is not None else ""
        macro_parts.append(
            f"en economía real e inflación, CFNAI marca {_fmt_signed(cfnai, '', 2)}{ind_txt}{icsa_txt}, mientras Core PCE corre al {pce_yoy:.2f}% YoY{t5_txt}"
        )

    hy_bp = kpis.get("hy_bp")
    bbb_bp = kpis.get("bbb_bp")
    ccc_bp = kpis.get("ccc_bp")
    stlfsi4 = kpis.get("stlfsi4")
    if hy_bp is not None and bbb_bp is not None:
        ccc_txt = f", CCC {ccc_bp:.0f} bp" if ccc_bp is not None else ""
        st_txt = f", STLFSI4 {_fmt_signed(stlfsi4, '', 2)}" if stlfsi4 is not None else ""
        if kpis.get("credit_buy"):
            trigs = ", ".join(kpis.get("credit_triggers") or [])
            macro_parts.append(
                f"en crédito y estrés financiero salta aviso prioritario ({trigs}; HY {hy_bp:.0f} bp, BBB {bbb_bp:.0f} bp{ccc_txt}{st_txt})"
            )
        else:
            macro_parts.append(
                f"en crédito y estrés financiero no hay fractura sistémica (HY {hy_bp:.0f} bp, BBB {bbb_bp:.0f} bp{ccc_txt}{st_txt})"
            )

    p2 = ""
    if macro_parts:
        first = macro_parts[0]
        rest = [part[0].upper() + part[1:] if i > 0 else part for i, part in enumerate(macro_parts)]
        rest[0] = first
        p2 = ". ".join(rest) + "."

    return {
        "headline": headline,
        "paragraphs": [p for p in (p1, p2) if p],
    }


def build_backtest_payload(
    scored: pd.DataFrame,
    ticker: str = "QQQ",
    years: int = 10,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Genera la serie de backtest histórico (10 años) con señales rojas (>=78), ámbar (Alerta Tech) y verdes (<25)."""
    cfg = config or load_weights_config()
    zone_cfg = cfg.get("zone_thresholds", {})
    cap_max = float(zone_cfg.get("capitulation_max", 25.0))
    euph_min = float(zone_cfg.get("euphoria_min", 78.0))

    clean_ticker = ticker.upper().strip()
    if clean_ticker not in ("QQQ", "SMH", "SPY"):
        raise ValueError("El ticker de backtest debe ser QQQ, SMH o SPY.")

    price_col = f"price_{clean_ticker.lower()}"
    df = scored.dropna(subset=[price_col, "growth_macro_score"]).copy()
    if df.empty:
        raise ValueError(f"No hay historial disponible para {clean_ticker}.")

    # Retornos futuros descriptivos (solo para estadísticas de evaluación ex-post, nunca usados en el score)
    df["fwd_3m_pct"] = (df[price_col].shift(-63) / df[price_col] - 1.0) * 100.0
    df["fwd_6m_pct"] = (df[price_col].shift(-126) / df[price_col] - 1.0) * 100.0

    cutoff = df.index[-1] - pd.DateOffset(years=years)
    window = df[df.index >= cutoff].copy()

    is_red_score = window["growth_macro_score"] >= euph_min
    is_tech_alert = window["tech_early_warning"].fillna(False)
    is_red = is_red_score
    is_amber = is_tech_alert & ~is_red
    is_green = window["growth_macro_score"] < cap_max

    signal_code = np.where(is_red, 3, np.where(is_amber, 2, np.where(is_green, 1, 0)))
    sig_changed = pd.Series(signal_code, index=window.index).diff().fillna(0) != 0
    keep_mask = np.zeros(len(window), dtype=bool)
    keep_mask[::3] = True
    keep_mask[-1] = True
    keep_mask |= sig_changed.to_numpy()
    keep_mask |= (is_red.to_numpy() & (np.arange(len(window)) % 2 == 0))
    keep_mask |= (is_amber.to_numpy() & (np.arange(len(window)) % 2 == 0))
    keep_mask |= (is_green.to_numpy() & (np.arange(len(window)) % 2 == 0))

    sampled = window.iloc[keep_mask]
    points: list[dict[str, Any]] = []
    for dt, row in sampled.iterrows():
        score_v = _clean_float(row["growth_macro_score"], 1)
        macro_v = _clean_float(row.get("macro_subscore"), 1)
        market_v = _clean_float(row.get("market_subscore"), 1)
        price_v = _clean_float(row[price_col], 2)
        tech_v = bool(is_tech_alert.loc[dt])
        red_v = bool(is_red.loc[dt])
        amber_v = bool(is_amber.loc[dt])
        green_v = bool(is_green.loc[dt])
        points.append(
            {
                "date": pd.Timestamp(dt).strftime("%Y-%m-%d"),
                "price": price_v,
                "score": score_v,
                "macro_score": macro_v,
                "market_score": market_v,
                "tech_early_warning": tech_v,
                "signal": "red" if red_v else ("amber" if amber_v else ("green" if green_v else None)),
                "red_marker": price_v if red_v else None,
                "amber_marker": price_v if amber_v else None,
                "green_marker": price_v if green_v else None,
            }
        )

    def _zone_stats(mask: pd.Series) -> dict[str, Any]:
        sub = window[mask]
        episodes = 0
        last_idx = -999
        positions = np.flatnonzero(mask.to_numpy())
        for pos in positions:
            if pos - last_idx >= 15:
                episodes += 1
            last_idx = int(pos)
        return {
            "days": int(mask.sum()),
            "episodes": episodes,
            "avg_fwd_3m_pct": _clean_float(sub["fwd_3m_pct"].mean(), 1) if not sub["fwd_3m_pct"].dropna().empty else None,
            "avg_fwd_6m_pct": _clean_float(sub["fwd_6m_pct"].mean(), 1) if not sub["fwd_6m_pct"].dropna().empty else None,
        }

    return {
        "ticker": clean_ticker,
        "years": years,
        "start_date": window.index[0].strftime("%Y-%m-%d"),
        "end_date": window.index[-1].strftime("%Y-%m-%d"),
        "thresholds": {
            "capitulation_max": cap_max,
            "euphoria_min": euph_min,
        },
        "stats": {
            "red_zone": _zone_stats(is_red),
            "euphoria_score_only": _zone_stats(is_red_score),
            "tech_early_warning": _zone_stats(is_tech_alert),
            "green_zone": _zone_stats(is_green),
            "baseline": _zone_stats(pd.Series(True, index=window.index)),
        },
        "series": points,
    }
