"""Pruebas del motor de scoring V2 (9 módulos, 70% Macro / 30% Mercado, regímenes y Alerta Tech)."""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest

from app.config import load_weights_config
from app.data_fetcher import align_all_to_trading_calendar
from app.indicators import compute_all_indicators
from app.scoring import classify_regime, compute_module_scores_and_composite
from tests.conftest import generate_synthetic_raw_data


def _make_single_row_indicators(**overrides) -> pd.DataFrame:
    """Crea un DataFrame de 1 fila con indicadores neutros V2 personalizables para probar scoring."""
    base = {
        "price_qqq": 500.0,
        "price_smh": 250.0,
        "price_spy": 580.0,
        # M1
        "walcl_bn": 6800.0,
        "tga_bn": 750.0,
        "rrp_bn": 50.0,
        "net_liquidity_bn": 6000.0,
        "net_liq_chg_3m_bn": 50.0,
        "net_liq_roc_3m_pct": 1.0,
        "nfci": -0.30,
        # M2
        "dfii10": 1.80,
        "dfii10_chg_1m_bp": 5.0,
        "dfii10_chg_3m_bp": 8.0,
        "dfii10_max_shock_bp": 8.0,
        "t10y2y": 0.30,
        "effr": 4.00,
        "dgs2": 4.05,
        "policy_spread_bp": 5.0,
        "policy_stance_label": "Neutral",
        "sahm": 0.10,
        "cycle_label": "Expansión",
        # M3
        "cfnai": 0.0,
        "indpro_yoy_pct": 1.0,
        "permit_yoy_pct": 2.0,
        "icsa_k": 220.0,
        "icsa_4w_ma": 220.0,
        "icsa_vs_52w_min_pct": 10.0,
        # M4
        "core_pce_yoy_pct": 2.2,
        "core_pce_3m_ann_pct": 2.2,
        "core_cpi_yoy_pct": 2.4,
        "t5yie": 2.20,
        "t10yie": 2.25,
        "t5yifr": 2.30,
        "t5yie_chg_3m_bp": 0.0,
        # M5
        "hy_oas_bp": 380.0,
        "hy_chg_1m_bp": 0.0,
        "hy_chg_3m_bp": 0.0,
        "hy_pct_10y": 50.0,
        "hy_median_hist_bp": 380.0,
        "bbb_oas_bp": 115.0,
        "bbb_chg_1m_bp": 0.0,
        "bbb_chg_3m_bp": 0.0,
        "bbb_pct_10y": 50.0,
        "bbb_median_hist_bp": 115.0,
        "ccc_oas_bp": 950.0,
        "ccc_chg_1m_bp": 0.0,
        "ccc_chg_3m_bp": 0.0,
        "ccc_pct_10y": 50.0,
        "ccc_median_hist_bp": 950.0,
        "stlfsi4": -0.10,
        "sloos_ci": 5.0,
        "hyg_ief_2y_minmax": 50.0,
        "emb_ief_2y_minmax": 50.0,
        "lqd_ief_2y_minmax": 50.0,
        "credit_priority_buy": False,
        # M6
        "qqq_sma200": 480.0,
        "smh_sma200": 240.0,
        "qqq_dist_sma200_pct": 4.0,
        "smh_dist_sma200_pct": 4.0,
        "iwf_iwd_ratio": 1.8,
        "iwf_iwd_2y_minmax": 50.0,
        # M7
        "rsp_spy_ratio": 0.30,
        "rsp_spy_sma200": 0.30,
        "rsp_spy_roc_3m_pct": 0.5,
        "qqqe_qqq_ratio": 0.18,
        "qqqe_qqq_sma200": 0.18,
        "qqqe_qqq_roc_1m_pct": 0.0,
        "qqqe_qqq_roc_3m_pct": 0.0,
        "sectors_valid_count": 11.0,
        "sectors_above_sma200_count": 6.0,
        "pct_sectors_above_sma200": 54.5,
        "global_valid_count": 12.0,
        "global_above_sma200_count": 6.0,
        "pct_global_above_sma200": 50.0,
        "qqq_near_3m_high": False,
        "breadth_bearish_divergence": False,
        # M8
        "vxn": 22.0,
        "vix": 18.0,
        "vix3m": 20.0,
        "vix_term_ratio": 0.90,
        # M9
        "cyc_def_ratio": 1.1,
        "cyc_def_raw_0_100": 50.0,
        "cyc_def_ma5": 50.0,
        "xlk_xlp_ratio": 2.5,
        "xlk_xlp_2y_pct": 50.0,
        "spy_tlt_ratio": 6.0,
        "spy_tlt_2y_pct": 50.0,
        "eem_spy_ratio": 0.08,
        "eem_spy_2y_pct": 50.0,
    }
    base.update(overrides)
    return pd.DataFrame([base], index=pd.DatetimeIndex(["2026-12-03"]))


def test_weights_split_70_macro_30_market():
    """Los pesos suman exactamente 100%, con 70% Macro Puro (5 módulos) y 30% Mercado BofA (4 módulos)."""
    cfg = load_weights_config()
    weights = cfg["weights"]
    groups = cfg["module_groups"]
    assert len(weights) == 9
    assert pytest.approx(sum(weights.values()), abs=1e-9) == 1.0

    macro_w = sum(w for k, w in weights.items() if groups[k] == "macro")
    market_w = sum(w for k, w in weights.items() if groups[k] == "market")
    assert pytest.approx(macro_w, abs=1e-9) == 0.70
    assert pytest.approx(market_w, abs=1e-9) == 0.30


def test_scores_and_subscores_always_bounded_0_100(synthetic_aligned_df):
    cfg = load_weights_config()
    ind = compute_all_indicators(synthetic_aligned_df, cfg["thresholds"])
    scored = compute_module_scores_and_composite(ind, cfg)

    score_cols = [
        "score_liquidity",
        "score_real_rates",
        "score_economic_growth",
        "score_inflation",
        "score_price_of_risk",
        "score_tech_extension",
        "score_market_breadth",
        "score_volatility",
        "score_cyclicals_defensives",
        "macro_subscore",
        "market_subscore",
        "growth_macro_score",
    ]
    for col in score_cols:
        valid = scored[col].dropna()
        assert not valid.empty, f"Sin valores válidos en {col}"
        assert (valid >= 0.0).all() and (valid <= 100.0).all(), f"Fuera de rango [0, 100] en {col}"

    # Donde todos los 9 módulos están presentes, 0.70*macro + 0.30*market == composite exacto
    full_mask = scored[score_cols[:9]].notna().all(axis=1)
    assert full_mask.any()
    expected = 0.70 * scored.loc[full_mask, "macro_subscore"] + 0.30 * scored.loc[full_mask, "market_subscore"]
    assert np.allclose(scored.loc[full_mask, "growth_macro_score"], expected, atol=1e-9)


def test_credit_backfill_and_weight_renormalization():
    """Sin HY/BBB/CCC previos (límite FRED 3A), M5 usa STLFSI4/SLOOS/HYG-IEF; si un módulo entero falta, renormaliza."""
    cfg = load_weights_config()
    market, fred = generate_synthetic_raw_data(n_days=1100, seed=99, late_credit_csv=True)
    df = align_all_to_trading_calendar(market, fred, cfg["publication_lags"])
    ind = compute_all_indicators(df, cfg["thresholds"])
    scored = compute_module_scores_and_composite(ind, cfg)

    # En día 500 aún no hay HY/BBB/CCC (empiezan en día 750), pero M5 sigue cubierto por STLFSI4/SLOOS/HYG-IEF
    assert pd.isna(ind["hy_oas_bp"].iloc[500])
    assert pd.notna(scored["score_price_of_risk"].iloc[500])
    assert 0.0 <= scored["growth_macro_score"].iloc[500] <= 100.0

    # Si faltan todos los datos de inflación, growth_macro_score y macro_subscore siguen siendo válidos
    row_no_infl = _make_single_row_indicators(
        core_pce_yoy_pct=np.nan,
        core_pce_3m_ann_pct=np.nan,
        t5yie=np.nan,
        t5yie_chg_3m_bp=np.nan,
    )
    s_no_infl = compute_module_scores_and_composite(row_no_infl, cfg)
    assert pd.isna(s_no_infl["score_inflation"].iloc[0])
    assert pd.notna(s_no_infl["macro_subscore"].iloc[0])
    assert 0.0 <= s_no_infl["growth_macro_score"].iloc[0] <= 100.0


def test_credit_priority_buy_and_growth_recession_asymmetry():
    """Estrés crediticio (HY/BBB/CCC/STLFSI4) cae a <= 16; recesión (Sahm/CFNAI) lleva M3 a <= 22."""
    row_hy = _make_single_row_indicators(hy_oas_bp=540.0, credit_priority_buy=True)
    assert compute_module_scores_and_composite(row_hy)["score_price_of_risk"].iloc[0] <= 16.0

    row_ccc = _make_single_row_indicators(ccc_oas_bp=1350.0, credit_priority_buy=True)
    assert compute_module_scores_and_composite(row_ccc)["score_price_of_risk"].iloc[0] <= 16.0

    row_stlfsi = _make_single_row_indicators(stlfsi4=2.1, credit_priority_buy=True)
    assert compute_module_scores_and_composite(row_stlfsi)["score_price_of_risk"].iloc[0] <= 16.0

    row_rec = _make_single_row_indicators(cfnai=-0.95, indpro_yoy_pct=-4.0, sahm=0.60)
    assert compute_module_scores_and_composite(row_rec)["score_economic_growth"].iloc[0] <= 22.0

    row_hot_infl = _make_single_row_indicators(core_pce_yoy_pct=3.8, core_pce_3m_ann_pct=4.1, t5yie=2.9, t5yie_chg_3m_bp=35.0)
    assert compute_module_scores_and_composite(row_hot_infl)["score_inflation"].iloc[0] >= 80.0


def test_early_warning_tech_exact_3_of_4_combinations():
    """Alerta Temprana Tech se activa exactamente con >= 3 de 4 condiciones y nunca con <= 2."""
    cond_overrides = {
        "c1": {"qqq_dist_sma200_pct": 17.5},          # QQQ > +15%
        "c2": {"vxn": 15.8},                          # ^VXN < 17.5
        "c3": {"dfii10_max_shock_bp": 38.0},          # DFII10 > +30 bp
        "c4": {"breadth_bearish_divergence": True},   # Divergencia QQQE/QQQ
    }

    keys = list(cond_overrides.keys())
    for k in range(0, 5):
        for combo in itertools.combinations(keys, k):
            merged = {}
            for key in combo:
                merged.update(cond_overrides[key])
            row = _make_single_row_indicators(**merged)
            scored = compute_module_scores_and_composite(row)
            assert int(scored["ew_conditions_met"].iloc[0]) == k
            assert bool(scored["tech_early_warning"].iloc[0]) is (k >= 3), (
                f"Falló combinación {combo} (k={k})"
            )

    alt_row = _make_single_row_indicators(
        qqq_dist_sma200_pct=10.0,
        smh_dist_sma200_pct=24.0,
        vxn=16.5,
        net_liq_roc_3m_pct=-1.2,
        dfii10_max_shock_bp=5.0,
        breadth_bearish_divergence=False,
        iwf_iwd_2y_minmax=89.0,
    )
    alt_scored = compute_module_scores_and_composite(alt_row)
    assert int(alt_scored["ew_conditions_met"].iloc[0]) == 4
    assert bool(alt_scored["tech_early_warning"].iloc[0]) is True


def test_regime_classification_and_playbook():
    assert classify_regime(80.0)["label"] == "Euforia extrema"
    assert classify_regime(85.0)["label"] == "Euforia extrema"
    assert "FOMO" in classify_regime(81.0)["playbook"]
    assert classify_regime(79.0)["label"] == "Calentamiento"
    assert classify_regime(65.0)["label"] == "Calentamiento"
    assert classify_regime(64.0)["label"] == "Neutral"
    assert classify_regime(40.0)["label"] == "Neutral"
    assert classify_regime(39.0)["label"] == "Miedo / Estrés"
    assert classify_regime(25.0)["label"] == "Miedo / Estrés"
    cap_edge = classify_regime(24.5, sahm_value=0.60)
    assert cap_edge["label"] == "Capitulación"
    assert cap_edge["sahm_caution"] is True
    assert "Sahm >= 0.50" in cap_edge["playbook"]
