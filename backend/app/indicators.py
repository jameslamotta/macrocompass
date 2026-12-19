"""Cálculo estrictamente causal de los indicadores de los 9 módulos de MacroCompass V2.

Bloque A — Macroeconomía Pura (M1-M5) y Bloque B — Mercado & Posicionamiento BofA (M6-M9).
Todas las funciones operan exclusivamente sobre observaciones <= t (sin look-ahead bias)
y preservan correctamente los valores NaN sin propagarlos innecesariamente entre módulos.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.config import (
    CYCLICAL_ETFS,
    DEFENSIVE_ETFS,
    EUPHORIA_TICKERS,
    GLOBAL_BREADTH_ETFS,
    MAG7_TICKERS,
    SECTOR_ETFS,
)


def _safe_col(df: pd.DataFrame, col: str) -> pd.Series:
    """Devuelve la columna como Serie float alineada al índice o NaN si no existe."""
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").astype(float)
    return pd.Series(np.nan, index=df.index, dtype=float, name=col)


def rolling_minmax_0_100(
    series: pd.Series,
    window: int = 504,
    min_periods: int = 126,
) -> pd.Series:
    """Normalización min-max estrictamente causal en [0, 100] sobre ventana móvil."""
    s = pd.to_numeric(series, errors="coerce").astype(float)
    roll_min = s.rolling(window=window, min_periods=min_periods).min()
    roll_max = s.rolling(window=window, min_periods=min_periods).max()
    denom = roll_max - roll_min

    out = pd.Series(np.nan, index=s.index, dtype=float)
    valid = s.notna() & roll_min.notna() & roll_max.notna()
    nonzero = valid & (denom > 1e-12)
    flat = valid & (denom <= 1e-12)

    out.loc[nonzero] = ((s.loc[nonzero] - roll_min.loc[nonzero]) / denom.loc[nonzero]) * 100.0
    out.loc[flat] = 50.0
    return out.clip(0.0, 100.0)


def rolling_percentile_0_100(
    series: pd.Series,
    window: int = 2520,
    min_periods: int = 126,
) -> pd.Series:
    """Percentil móvil estrictamente causal (0-100): % de observaciones en la ventana <= valor actual."""
    s = pd.to_numeric(series, errors="coerce").astype(float)

    def _pct_rank(arr: np.ndarray) -> float:
        cur = arr[-1]
        if np.isnan(cur):
            return np.nan
        valid = arr[~np.isnan(arr)]
        if valid.size < min_periods:
            return np.nan
        return float(np.mean(valid <= cur) * 100.0)

    return s.rolling(window=window, min_periods=min_periods).apply(_pct_rank, raw=True)


def compute_equal_weight_index(df: pd.DataFrame, tickers: tuple[str, ...]) -> pd.Series:
    """Construye un índice equiponderado de rentabilidad diaria acumulada (base 100, causal).

    Evita sesgos por precio nominal de cada ETF y tolera ETFs de inicio tardío sin romper la serie.
    """
    available = [t for t in tickers if t in df.columns]
    if not available:
        return pd.Series(np.nan, index=df.index, dtype=float)

    prices = df[available].apply(pd.to_numeric, errors="coerce")
    daily_rets = prices.pct_change(periods=1, fill_method=None)
    mean_ret = daily_rets.mean(axis=1, skipna=True)

    # Identificar primera fecha con al menos un precio válido
    has_any_price = prices.notna().any(axis=1)
    if not has_any_price.any():
        return pd.Series(np.nan, index=df.index, dtype=float)

    first_valid_pos = int(np.argmax(has_any_price.to_numpy()))
    clean_ret = mean_ret.fillna(0.0).copy()
    clean_ret.iloc[: first_valid_pos + 1] = 0.0

    idx_series = (1.0 + clean_ret).cumprod() * 100.0
    idx_series.iloc[:first_valid_pos] = np.nan
    return idx_series


def _pct_above_sma200(
    df: pd.DataFrame,
    tickers: tuple[str, ...],
    window: int = 200,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Calcula causalmente cuántos activos de una cesta cotizan sobre su SMA de `window` sesiones."""
    above_counts = pd.Series(0.0, index=df.index, dtype=float)
    valid_counts = pd.Series(0.0, index=df.index, dtype=float)
    for ticker in tickers:
        p = _safe_col(df, ticker)
        sma = p.rolling(window=window, min_periods=window).mean()
        is_valid = p.notna() & sma.notna()
        valid_counts = valid_counts + is_valid.astype(float)
        above_counts = above_counts + (is_valid & (p > sma)).astype(float)

    pct = pd.Series(
        np.where(valid_counts > 0, (above_counts / valid_counts) * 100.0, np.nan),
        index=df.index,
        dtype=float,
    )
    return valid_counts, above_counts, pct


def compute_all_indicators(
    df: pd.DataFrame,
    thresholds: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Calcula todos los indicadores de los 9 módulos en un DataFrame diario estrictamente causal."""
    th = thresholds or {}
    res = pd.DataFrame(index=df.index.copy())

    # Precios de referencia para backtest, triggers y pulso reciente (incl. STOXX 600)
    for ticker in ("QQQ", "SMH", "SPY"):
        res[f"price_{ticker.lower()}"] = _safe_col(df, ticker)
    stoxx_raw = _safe_col(df, "^STOXX").ffill(limit=5)
    vgk_raw = _safe_col(df, "VGK")
    res["price_stoxx600"] = stoxx_raw if int(stoxx_raw.notna().sum()) >= 30 else vgk_raw

    # ==================================================================
    # BLOQUE A — MACROECONOMÍA PURA & POLÍTICA MONETARIA (70%)
    # ==================================================================

    # ------------------------------------------------------------------
    # Módulo 1: Liquidez Neta de la Fed y Condiciones Financieras (18%)
    # WALCL y WTREGEN están en Millones USD -> /1000 para Miles de Millones USD.
    # RRPONTSYD ya está en Miles de Millones USD.
    # ------------------------------------------------------------------
    walcl_bn = _safe_col(df, "WALCL") / 1000.0
    tga_bn = _safe_col(df, "WTREGEN") / 1000.0
    rrp_bn = _safe_col(df, "RRPONTSYD")

    net_liq_bn = walcl_bn - tga_bn - rrp_bn
    res["walcl_bn"] = walcl_bn
    res["tga_bn"] = tga_bn
    res["rrp_bn"] = rrp_bn
    res["net_liquidity_bn"] = net_liq_bn
    res["net_liq_chg_3m_bn"] = net_liq_bn - net_liq_bn.shift(63)
    res["net_liq_roc_3m_pct"] = (net_liq_bn / net_liq_bn.shift(63).replace(0.0, np.nan) - 1.0) * 100.0
    res["nfci"] = _safe_col(df, "NFCI")

    # ------------------------------------------------------------------
    # Módulo 2: Política Monetaria y Tipos Reales (16%)
    # DFII10 (TIPS 10Y), curva T10Y2Y y sesgo Fed (DGS2 - EFFR en pb)
    # ------------------------------------------------------------------
    dfii10 = _safe_col(df, "DFII10")
    t10y2y = _safe_col(df, "T10Y2Y")
    effr = _safe_col(df, "EFFR")
    dgs2 = _safe_col(df, "DGS2")
    sahm = _safe_col(df, "SAHMREALTIME")

    dfii10_chg_1m_bp = (dfii10 - dfii10.shift(21)) * 100.0
    dfii10_chg_3m_bp = (dfii10 - dfii10.shift(63)) * 100.0
    dfii10_max_shock_bp = pd.concat([dfii10_chg_1m_bp, dfii10_chg_3m_bp], axis=1).max(axis=1)
    if "_native_policy_spread_bp" in df.columns:
        policy_spread_bp = _safe_col(df, "_native_policy_spread_bp")
    else:
        policy_spread_bp = (dgs2 - effr) * 100.0

    res["dfii10"] = dfii10
    res["dfii10_chg_1m_bp"] = dfii10_chg_1m_bp
    res["dfii10_chg_3m_bp"] = dfii10_chg_3m_bp
    res["dfii10_max_shock_bp"] = dfii10_max_shock_bp
    res["t10y2y"] = t10y2y
    res["effr"] = effr
    res["dgs2"] = dgs2
    res["policy_spread_bp"] = policy_spread_bp
    res["sahm"] = sahm

    hawkish_bp = float(th.get("policy_hawkish_bp", 40.0))
    dovish_bp = float(th.get("policy_dovish_bp", -40.0))
    policy_stance = pd.Series("Neutral", index=df.index, dtype=object)
    policy_stance = policy_stance.where(~(policy_spread_bp >= hawkish_bp), "Restrictivo (Hawkish)")
    policy_stance = policy_stance.where(~(policy_spread_bp <= dovish_bp), "Pivote / Recortes (Dovish)")
    res["policy_stance_label"] = policy_stance

    shock_th = float(th.get("real_rates_shock_bp", 35.0))
    sahm_th = float(th.get("sahm_recession", 0.50))
    cycle_label = pd.Series("Expansión", index=df.index, dtype=object)
    cycle_label = cycle_label.where(~(dfii10_max_shock_bp >= shock_th), "Presión de Tipos")
    cycle_label = cycle_label.where(~(sahm >= sahm_th), "Alerta Recesión")
    res["cycle_label"] = cycle_label

    # ------------------------------------------------------------------
    # Módulo 3: Crecimiento Económico, Actividad y Empleo (13%)
    # CFNAIMA3 (85 indicadores), INDPRO YoY, PERMIT YoY, ICSA 4S y Sahm
    # ------------------------------------------------------------------
    cfnai = _safe_col(df, "CFNAIMA3")
    indpro = _safe_col(df, "INDPRO")
    permit = _safe_col(df, "PERMIT")
    wei = _safe_col(df, "WEI")
    icsa_k = _safe_col(df, "ICSA") / 1000.0  # Miles de peticiones semanales

    if "_native_indpro_yoy_pct" in df.columns:
        indpro_yoy_pct = _safe_col(df, "_native_indpro_yoy_pct")
    else:
        indpro_yoy_pct = (indpro / indpro.shift(252).replace(0.0, np.nan) - 1.0) * 100.0
    if "_native_permit_yoy_pct" in df.columns:
        permit_yoy_pct = _safe_col(df, "_native_permit_yoy_pct")
    else:
        permit_yoy_pct = (permit / permit.shift(252).replace(0.0, np.nan) - 1.0) * 100.0
    icsa_4w_ma = icsa_k.rolling(window=20, min_periods=5).mean()
    icsa_52w_min = icsa_4w_ma.rolling(window=252, min_periods=63).min()
    icsa_vs_52w_min_pct = (icsa_4w_ma / icsa_52w_min.replace(0.0, np.nan) - 1.0) * 100.0
    wei_4w_ma = wei.rolling(window=20, min_periods=5).mean()
    wei_chg_3m = wei - wei.shift(63)

    res["cfnai"] = cfnai
    res["indpro_yoy_pct"] = indpro_yoy_pct
    res["permit_yoy_pct"] = permit_yoy_pct
    res["wei"] = wei
    res["wei_4w_ma"] = wei_4w_ma
    res["wei_chg_3m"] = wei_chg_3m
    res["icsa_k"] = icsa_k
    res["icsa_4w_ma"] = icsa_4w_ma
    res["icsa_vs_52w_min_pct"] = icsa_vs_52w_min_pct

    # ------------------------------------------------------------------
    # Módulo 4: Inflación y Expectativas de Precios (9%)
    # Core PCE (YoY + 3M anualizada), Core CPI YoY, breakevens T5YIE/T10YIE/T5YIFR
    # ------------------------------------------------------------------
    pce = _safe_col(df, "PCEPILFE")
    cpi = _safe_col(df, "CPILFESL")
    t5yie = _safe_col(df, "T5YIE")
    t10yie = _safe_col(df, "T10YIE")
    t5yifr = _safe_col(df, "T5YIFR")

    if "_native_core_pce_yoy_pct" in df.columns:
        core_pce_yoy_pct = _safe_col(df, "_native_core_pce_yoy_pct")
    else:
        core_pce_yoy_pct = (pce / pce.shift(252).replace(0.0, np.nan) - 1.0) * 100.0
    if "_native_core_pce_3m_ann_pct" in df.columns:
        core_pce_3m_ann_pct = _safe_col(df, "_native_core_pce_3m_ann_pct")
    else:
        pce_3m_ratio = pce / pce.shift(63).replace(0.0, np.nan)
        core_pce_3m_ann_pct = pd.Series(
            np.where(pce_3m_ratio > 0.0, (np.power(pce_3m_ratio, 4.0) - 1.0) * 100.0, np.nan),
            index=df.index,
            dtype=float,
        )
    if "_native_core_cpi_yoy_pct" in df.columns:
        core_cpi_yoy_pct = _safe_col(df, "_native_core_cpi_yoy_pct")
    else:
        core_cpi_yoy_pct = (cpi / cpi.shift(252).replace(0.0, np.nan) - 1.0) * 100.0
    t5yie_chg_3m_bp = (t5yie - t5yie.shift(63)) * 100.0

    res["core_pce_yoy_pct"] = core_pce_yoy_pct
    res["core_pce_3m_ann_pct"] = core_pce_3m_ann_pct
    res["core_cpi_yoy_pct"] = core_cpi_yoy_pct
    res["t5yie"] = t5yie
    res["t10yie"] = t10yie
    res["t5yifr"] = t5yifr
    res["t5yie_chg_3m_bp"] = t5yie_chg_3m_bp

    # ------------------------------------------------------------------
    # Módulo 5: Estrés Crediticio y Financiero — "The Price of Risk" (13%)
    # Scoring continuo 10A: STLFSI4, SLOOS y drawdowns 126d de ETFs de crédito
    # OAS (HY/BBB/CCC) preservados como KPIs informativos
    # ------------------------------------------------------------------
    hy_bp = _safe_col(df, "BAMLH0A0HYM2") * 100.0
    bbb_bp = _safe_col(df, "BAMLC0A4CBBB") * 100.0
    ccc_bp = _safe_col(df, "BAMLH0A3HYC") * 100.0
    baa10y_bp = _safe_col(df, "BAA10Y") * 100.0
    stlfsi4 = _safe_col(df, "STLFSI4")
    sloos_ci = _safe_col(df, "DRTSCILM")

    res["hy_oas_bp"] = hy_bp
    res["hy_chg_1m_bp"] = hy_bp - hy_bp.shift(21)
    res["hy_chg_3m_bp"] = hy_bp - hy_bp.shift(63)
    res["hy_pct_10y"] = rolling_percentile_0_100(hy_bp, window=2520, min_periods=126)
    res["hy_median_hist_bp"] = hy_bp.rolling(window=2520, min_periods=63).median()

    res["bbb_oas_bp"] = bbb_bp
    res["bbb_chg_1m_bp"] = bbb_bp - bbb_bp.shift(21)
    res["bbb_chg_3m_bp"] = bbb_bp - bbb_bp.shift(63)
    res["bbb_pct_10y"] = rolling_percentile_0_100(bbb_bp, window=2520, min_periods=126)
    res["bbb_median_hist_bp"] = bbb_bp.rolling(window=2520, min_periods=63).median()

    res["ccc_oas_bp"] = ccc_bp
    res["ccc_chg_1m_bp"] = ccc_bp - ccc_bp.shift(21)
    res["ccc_chg_3m_bp"] = ccc_bp - ccc_bp.shift(63)
    res["ccc_pct_10y"] = rolling_percentile_0_100(ccc_bp, window=2520, min_periods=126)
    res["ccc_median_hist_bp"] = ccc_bp.rolling(window=2520, min_periods=63).median()

    res["baa10y_bp"] = baa10y_bp
    res["baa10y_chg_1m_bp"] = baa10y_bp - baa10y_bp.shift(21)
    res["baa10y_chg_3m_bp"] = baa10y_bp - baa10y_bp.shift(63)
    res["baa10y_pct_10y"] = rolling_percentile_0_100(baa10y_bp, window=2520, min_periods=126)
    res["baa10y_median_10y_bp"] = baa10y_bp.rolling(window=2520, min_periods=63).median()

    res["stlfsi4"] = stlfsi4
    res["sloos_ci"] = sloos_ci

    # Credit Market Technicals (crédito relativo a US Treasuries IEF y LQD)
    hyg = _safe_col(df, "HYG")
    lqd = _safe_col(df, "LQD")
    emb = _safe_col(df, "EMB")
    ief = _safe_col(df, "IEF").replace(0.0, np.nan)

    hyg_ief_ratio = hyg / ief
    emb_ief_ratio = emb / ief
    lqd_ief_ratio = lqd / ief
    hyg_lqd_ratio = hyg / lqd.replace(0.0, np.nan)
    hi_dd126 = (hyg_ief_ratio / hyg_ief_ratio.rolling(126, min_periods=63).max().replace(0.0, np.nan) - 1.0) * 100.0
    hl_dd126 = (hyg_lqd_ratio / hyg_lqd_ratio.rolling(126, min_periods=63).max().replace(0.0, np.nan) - 1.0) * 100.0
    ei_dd126 = (emb_ief_ratio / emb_ief_ratio.rolling(126, min_periods=63).max().replace(0.0, np.nan) - 1.0) * 100.0

    res["hyg_ief_ratio"] = hyg_ief_ratio
    res["hyg_ief_2y_minmax"] = rolling_minmax_0_100(hyg_ief_ratio, window=504, min_periods=126)
    res["emb_ief_ratio"] = emb_ief_ratio
    res["emb_ief_2y_minmax"] = rolling_minmax_0_100(emb_ief_ratio, window=504, min_periods=126)
    res["lqd_ief_ratio"] = lqd_ief_ratio
    res["lqd_ief_2y_minmax"] = rolling_minmax_0_100(lqd_ief_ratio, window=504, min_periods=126)
    res["hyg_ief_dd126_pct"] = hi_dd126
    res["hyg_lqd_dd126_pct"] = hl_dd126
    res["emb_ief_dd126_pct"] = ei_dd126

    # Índices causales de exceso de crédito ajustados por duración y carry (HYG ~3,6a vs IEF ~7,5a; LQD ~8,0a vs IEF ~7,5a)
    hyg_pos = hyg.where(hyg > 0.0)
    lqd_pos = lqd.where(lqd > 0.0)
    ief_pos = ief.where(ief > 0.0)
    valid_hy_ief = hyg_pos.notna() & ief_pos.notna()
    valid_ig_ief = lqd_pos.notna() & ief_pos.notna()

    lr_hy = (
        np.log(hyg_pos / hyg_pos.shift(1))
        - 0.45 * np.log(ief_pos / ief_pos.shift(1))
        - (0.035 / 252.0)
    ).where(valid_hy_ief & valid_hy_ief.shift(1, fill_value=False), 0.0)
    lr_ig = (
        np.log(lqd_pos / lqd_pos.shift(1))
        - 1.00 * np.log(ief_pos / ief_pos.shift(1))
        - (0.010 / 252.0)
    ).where(valid_ig_ief & valid_ig_ief.shift(1, fill_value=False), 0.0)

    idx_hy_dur = pd.Series(np.exp(lr_hy.cumsum()), index=df.index, dtype=float).where(valid_hy_ief)
    idx_ig_dur = pd.Series(np.exp(lr_ig.cumsum()), index=df.index, dtype=float).where(valid_ig_ief)

    res["hy_dur_dd252_pct"] = (
        idx_hy_dur / idx_hy_dur.rolling(252, min_periods=63).max().replace(0.0, np.nan) - 1.0
    ) * 100.0
    res["hy_dur_roc63_pct"] = (
        idx_hy_dur / idx_hy_dur.shift(63).replace(0.0, np.nan) - 1.0
    ) * 100.0
    res["ig_dur_dd252_pct"] = (
        idx_ig_dur / idx_ig_dur.rolling(252, min_periods=63).max().replace(0.0, np.nan) - 1.0
    ) * 100.0

    qqq = res["price_qqq"]
    qqq_sma200 = qqq.rolling(window=200, min_periods=200).mean()
    qqq_dist_pct_raw = (qqq / qqq_sma200.replace(0.0, np.nan) - 1.0) * 100.0
    sel_qqq_th = float(th.get("credit_selective_qqq_max_dist_pct", -3.0))
    qqq_below_sma200_confirmed = qqq.notna() & qqq_sma200.notna() & (qqq_dist_pct_raw <= sel_qqq_th)

    hy_buy_th = float(th.get("hy_priority_buy_bp", 500.0))
    bbb_buy_th = float(th.get("bbb_priority_buy_bp", 130.0))
    ccc_buy_th = float(th.get("ccc_priority_buy_bp", 1200.0))
    stlfsi_buy_th = float(th.get("stlfsi_stress_buy", 1.5))
    hy_trig = hy_bp.notna() & (hy_bp > hy_buy_th)
    bbb_trig = bbb_bp.notna() & (bbb_bp > bbb_buy_th)
    ccc_trig = ccc_bp.notna() & (ccc_bp > ccc_buy_th)
    stlfsi_trig = stlfsi4.notna() & (stlfsi4 > stlfsi_buy_th)
    trig_count = (
        hy_trig.astype(int)
        + bbb_trig.astype(int)
        + ccc_trig.astype(int)
        + stlfsi_trig.astype(int)
    )
    res["credit_stress_cap_10y"] = (
        stlfsi_trig
        | (hi_dd126.notna() & hl_dd126.notna() & (hi_dd126 <= -12.0) & (hl_dd126 <= -8.0))
    ).fillna(False)
    credit_systemic_buy = (hy_trig | stlfsi_trig | (trig_count >= 2)).fillna(False)
    credit_selective_buy = ((~credit_systemic_buy) & (bbb_trig | ccc_trig) & qqq_below_sma200_confirmed).fillna(False)
    credit_isolated_watch = ((~credit_systemic_buy) & (~credit_selective_buy) & (bbb_trig | ccc_trig)).fillna(False)
    res["credit_systemic_buy"] = credit_systemic_buy
    res["credit_selective_buy"] = credit_selective_buy
    res["credit_isolated_watch"] = credit_isolated_watch
    res["credit_priority_buy"] = (credit_systemic_buy | credit_selective_buy).fillna(False)

    res = res.copy()

    # ==================================================================
    # BLOQUE B — MERCADO, POSICIONAMIENTO Y TÉCNICOS · BOFA (30%)
    # ==================================================================

    # ------------------------------------------------------------------
    # Módulo 6: Sobreextensión Tech, Semis y Factor Growth (10%)
    # ------------------------------------------------------------------
    smh = res["price_smh"]
    iwf = _safe_col(df, "IWF")
    iwd = _safe_col(df, "IWD")

    smh_sma200 = smh.rolling(window=200, min_periods=200).mean()

    res["qqq_sma200"] = qqq_sma200
    res["smh_sma200"] = smh_sma200
    res["qqq_dist_sma200_pct"] = (qqq / qqq_sma200 - 1.0) * 100.0
    res["smh_dist_sma200_pct"] = (smh / smh_sma200 - 1.0) * 100.0

    iwf_iwd_ratio = iwf / iwd.replace(0.0, np.nan)
    res["iwf_iwd_ratio"] = iwf_iwd_ratio
    res["iwf_iwd_2y_minmax"] = rolling_minmax_0_100(iwf_iwd_ratio, window=504, min_periods=126)

    # ------------------------------------------------------------------
    # Módulo 7: Amplitud US y Global — "How Many Stocks Take Part" (7%)
    # ------------------------------------------------------------------
    rsp = _safe_col(df, "RSP")
    spy = res["price_spy"]
    qqqe = _safe_col(df, "QQQE")

    rsp_spy_ratio = rsp / spy.replace(0.0, np.nan)
    qqqe_qqq_ratio = qqqe / qqq.replace(0.0, np.nan)
    rsp_spy_sma200 = rsp_spy_ratio.rolling(window=200, min_periods=200).mean()
    qqqe_qqq_sma200 = qqqe_qqq_ratio.rolling(window=200, min_periods=200).mean()

    res["rsp_spy_ratio"] = rsp_spy_ratio
    res["rsp_spy_sma200"] = rsp_spy_sma200
    res["rsp_spy_roc_3m_pct"] = (rsp_spy_ratio / rsp_spy_ratio.shift(63) - 1.0) * 100.0
    res["qqqe_qqq_ratio"] = qqqe_qqq_ratio
    res["qqqe_qqq_sma200"] = qqqe_qqq_sma200
    res["qqqe_qqq_roc_1m_pct"] = (qqqe_qqq_ratio / qqqe_qqq_ratio.shift(21) - 1.0) * 100.0
    res["qqqe_qqq_roc_3m_pct"] = (qqqe_qqq_ratio / qqqe_qqq_ratio.shift(63) - 1.0) * 100.0

    # Amplitud US (11 ETFs sectoriales) + Amplitud Global BofA (12 mercados globales)
    sec_valid, sec_above, pct_sec = _pct_above_sma200(df, SECTOR_ETFS)
    res["sectors_valid_count"] = sec_valid
    res["sectors_above_sma200_count"] = sec_above
    res["pct_sectors_above_sma200"] = pct_sec

    glb_valid, glb_above, pct_glb = _pct_above_sma200(df, GLOBAL_BREADTH_ETFS)
    res["global_valid_count"] = glb_valid
    res["global_above_sma200_count"] = glb_above
    res["pct_global_above_sma200"] = pct_glb

    # Divergencia bajista: QQQ cerca de máximos de 3M mientras QQQE/QQQ cae activamente
    near_high_factor = float(th.get("qqq_near_high_pct", 0.97))
    drop_1m_th = float(th.get("qqqe_qqq_1m_drop_pct", -1.5))
    qqq_3m_high = qqq.rolling(window=63, min_periods=21).max()
    qqq_near_3m_high = qqq.notna() & qqq_3m_high.notna() & (qqq >= near_high_factor * qqq_3m_high)
    qqqe_below_sma = qqqe_qqq_ratio.notna() & qqqe_qqq_sma200.notna() & (qqqe_qqq_ratio < qqqe_qqq_sma200)
    qqqe_dropping_1m = res["qqqe_qqq_roc_1m_pct"].notna() & (res["qqqe_qqq_roc_1m_pct"] <= drop_1m_th)
    res["qqq_near_3m_high"] = qqq_near_3m_high
    res["breadth_bearish_divergence"] = qqq_near_3m_high & qqqe_below_sma & qqqe_dropping_1m

    # ------------------------------------------------------------------
    # Módulo 8: Volatilidad Nasdaq y Estructura Temporal (6%)
    # ------------------------------------------------------------------
    vxn = _safe_col(df, "^VXN")
    vix = _safe_col(df, "^VIX")
    vix3m = _safe_col(df, "^VIX3M")
    vix_term_ratio = vix / vix3m.replace(0.0, np.nan)

    res["vxn"] = vxn
    res["vix"] = vix
    res["vix3m"] = vix3m
    res["vix_term_ratio"] = vix_term_ratio

    # ------------------------------------------------------------------
    # Módulo 9: Posicionamiento Cross-Asset y Cíclicos vs. Defensivos (7%)
    # Cyclicals/Defensives (0-100 MA5) + BofA Positioning (SPY/TLT, EEM/SPY, XLK/XLP)
    # ------------------------------------------------------------------
    cyc_idx = compute_equal_weight_index(df, CYCLICAL_ETFS)
    def_idx = compute_equal_weight_index(df, DEFENSIVE_ETFS)
    cyc_def_ratio = cyc_idx / def_idx.replace(0.0, np.nan)
    cyc_def_raw_0_100 = rolling_minmax_0_100(cyc_def_ratio, window=504, min_periods=126)
    cyc_def_ma5 = cyc_def_raw_0_100.rolling(window=5, min_periods=1).mean()

    xlk = _safe_col(df, "XLK")
    xlp = _safe_col(df, "XLP")
    xlk_xlp_ratio = xlk / xlp.replace(0.0, np.nan)
    xlk_xlp_2y_pct = rolling_percentile_0_100(xlk_xlp_ratio, window=504, min_periods=126)

    tlt = _safe_col(df, "TLT")
    eem = _safe_col(df, "EEM")
    spy_tlt_ratio = spy / tlt.replace(0.0, np.nan)
    spy_tlt_2y_pct = rolling_percentile_0_100(spy_tlt_ratio, window=504, min_periods=126)
    eem_spy_ratio = eem / spy.replace(0.0, np.nan)
    eem_spy_2y_pct = rolling_percentile_0_100(eem_spy_ratio, window=504, min_periods=126)

    res["cyc_def_ratio"] = cyc_def_ratio
    res["cyc_def_raw_0_100"] = cyc_def_raw_0_100
    res["cyc_def_ma5"] = cyc_def_ma5
    res["xlk_xlp_ratio"] = xlk_xlp_ratio
    res["xlk_xlp_2y_pct"] = xlk_xlp_2y_pct
    res["spy_tlt_ratio"] = spy_tlt_ratio
    res["spy_tlt_2y_pct"] = spy_tlt_2y_pct
    res["eem_spy_ratio"] = eem_spy_ratio
    res["eem_spy_2y_pct"] = eem_spy_2y_pct

    # ------------------------------------------------------------------
    # Contexto Global Diario (informativo): Dólar (UUP), EUR/USD y Cobre/Oro (CPER/GLD)
    # + métricas tácticas de suelos/niveles (SMA20/50, amplitud SMA20)
    # ------------------------------------------------------------------
    uup = _safe_col(df, "UUP")
    cper = _safe_col(df, "CPER")
    gld = _safe_col(df, "GLD")
    cper_med3 = cper.rolling(window=3, min_periods=1).median()
    gld_med3 = gld.rolling(window=3, min_periods=1).median()
    eurusd = _safe_col(df, "EURUSD=X")

    uup_sma200 = uup.rolling(window=200, min_periods=126).mean()
    eurusd_sma200 = eurusd.rolling(window=200, min_periods=126).mean()
    copper_gold_ratio = cper_med3 / gld_med3.replace(0.0, np.nan)
    copper_gold_sma200 = copper_gold_ratio.rolling(window=200, min_periods=126).mean()

    qqq_eur = qqq / eurusd.replace(0.0, np.nan)
    smh_eur = smh / eurusd.replace(0.0, np.nan)
    _, sec_above20, pct_sec20 = _pct_above_sma200(df, SECTOR_ETFS, window=20)

    smh_qqq_ratio = smh / qqq.replace(0.0, np.nan)
    smh_qqq_sma50 = smh_qqq_ratio.rolling(window=50, min_periods=30).mean()
    ccc_vs_20d_min_bp = ccc_bp - ccc_bp.rolling(window=20, min_periods=5).min()
    hy_vs_20d_min_bp = hy_bp - hy_bp.rolling(window=20, min_periods=5).min()
    vxn_jump_20d_pct = (vxn / vxn.rolling(window=20, min_periods=10).min().replace(0.0, np.nan) - 1.0) * 100.0
    vix_term_5d_chg = vix_term_ratio - vix_term_ratio.shift(5)

    global_ctx = pd.DataFrame(
        {
            "uup_price": uup,
            "uup_dist_sma200_pct": (uup / uup_sma200.replace(0.0, np.nan) - 1.0) * 100.0,
            "uup_roc_3m_pct": (uup / uup.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "uup_2y_pct": rolling_percentile_0_100(uup, window=504, min_periods=126),
            "eurusd_price": eurusd,
            "eurusd_sma200": eurusd_sma200,
            "eurusd_dist_sma200_pct": (eurusd / eurusd_sma200.replace(0.0, np.nan) - 1.0) * 100.0,
            "eurusd_roc_3m_pct": (eurusd / eurusd.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "eurusd_2y_pct": rolling_percentile_0_100(eurusd, window=504, min_periods=126),
            "qqq_roc_3m_pct": (qqq / qqq.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "smh_roc_3m_pct": (smh / smh.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "qqq_eur_roc_3m_pct": (qqq_eur / qqq_eur.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "smh_eur_roc_3m_pct": (smh_eur / smh_eur.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "qqq_sma20": qqq.rolling(window=20, min_periods=20).mean(),
            "qqq_sma50": qqq.rolling(window=50, min_periods=50).mean(),
            "qqq_52w_high": qqq.rolling(window=252, min_periods=60).max(),
            "smh_sma20": smh.rolling(window=20, min_periods=20).mean(),
            "smh_sma50": smh.rolling(window=50, min_periods=50).mean(),
            "smh_52w_high": smh.rolling(window=252, min_periods=60).max(),
            "smh_qqq_ratio": smh_qqq_ratio,
            "smh_qqq_sma50": smh_qqq_sma50,
            "smh_qqq_roc_1m_pct": (smh_qqq_ratio / smh_qqq_ratio.shift(21).replace(0.0, np.nan) - 1.0) * 100.0,
            "hyg_lqd_ratio": hyg_lqd_ratio,
            "hyg_lqd_roc_1m_pct": (hyg_lqd_ratio / hyg_lqd_ratio.shift(21).replace(0.0, np.nan) - 1.0) * 100.0,
            "ccc_vs_20d_min_bp": ccc_vs_20d_min_bp,
            "hy_vs_20d_min_bp": hy_vs_20d_min_bp,
            "vxn_jump_20d_pct": vxn_jump_20d_pct,
            "vix_term_5d_chg": vix_term_5d_chg,
            "sectors_above_sma20_count": sec_above20,
            "pct_sectors_above_sma20": pct_sec20,
            "gld_price": gld,
            "gld_roc_3m_pct": (gld_med3 / gld_med3.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "cper_price": cper,
            "cper_roc_3m_pct": (cper_med3 / cper_med3.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "copper_gold_ratio": copper_gold_ratio,
            "copper_gold_sma200": copper_gold_sma200,
            "copper_gold_dist_sma200_pct": (copper_gold_ratio / copper_gold_sma200.replace(0.0, np.nan) - 1.0) * 100.0,
            "copper_gold_roc_3m_pct": (copper_gold_ratio / copper_gold_ratio.shift(63).replace(0.0, np.nan) - 1.0) * 100.0,
            "copper_gold_2y_pct": rolling_percentile_0_100(copper_gold_ratio, window=504, min_periods=126),
        },
        index=df.index,
    )
    # ------------------------------------------------------------------
    # Universo «Venta en Euforia» (Mag7 + Semis): solo precios causales
    # ------------------------------------------------------------------
    euph_cols: dict[str, pd.Series] = {}
    for t in EUPHORIA_TICKERS:
        if t in df.columns:
            euph_cols[f"px_{t.lower()}"] = _safe_col(df, t)
    mag7_avail = tuple(t for t in MAG7_TICKERS if t in df.columns)
    if mag7_avail:
        euph_cols["px_mag7"] = compute_equal_weight_index(df, mag7_avail)
    ipg = _safe_col(df, "IPG3344S")
    if "_native_semis_ip_yoy_pct" in df.columns:
        euph_cols["semis_ip_yoy_pct"] = _safe_col(df, "_native_semis_ip_yoy_pct")
    else:
        euph_cols["semis_ip_yoy_pct"] = (ipg / ipg.shift(252).replace(0.0, np.nan) - 1.0) * 100.0
    euphoria_df = pd.DataFrame(euph_cols, index=df.index)

    return pd.concat([res, global_ctx, euphoria_df], axis=1)
