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


def test_selloff_damping_on_rates_and_inflation_and_breadth_scaling():
    """M2 y M4 se atenúan bajo SMA 200 (sin afectar >= +4%); M7 reescala amplitud alcista."""
    hot_uptrend = _make_single_row_indicators(
        qqq_dist_sma200_pct=8.0,
        dfii10_max_shock_bp=50.0,
        core_pce_yoy_pct=4.0,
        core_pce_3m_ann_pct=4.2,
        t5yie=2.9,
        t5yie_chg_3m_bp=35.0,
        pct_sectors_above_sma200=75.0,
        pct_global_above_sma200=75.0,
    )
    hot_crash = _make_single_row_indicators(
        qqq_dist_sma200_pct=-15.0,
        dfii10_max_shock_bp=50.0,
        core_pce_yoy_pct=4.0,
        core_pce_3m_ann_pct=4.2,
        t5yie=2.9,
        t5yie_chg_3m_bp=35.0,
        pct_sectors_above_sma200=75.0,
        pct_global_above_sma200=75.0,
    )
    s_up = compute_module_scores_and_composite(hot_uptrend).iloc[0]
    s_down = compute_module_scores_and_composite(hot_crash).iloc[0]

    assert s_up["score_real_rates"] >= 78.0
    assert s_down["score_real_rates"] < 20.0
    assert s_up["score_inflation"] >= 80.0
    assert s_down["score_inflation"] < 30.0
    assert pytest.approx(s_up["score_market_breadth"], abs=1e-6) == 66.0


def test_early_warning_tech_exact_3_of_4_combinations_and_regime_gate():
    """Alerta Temprana Tech exige >= 3/4 pilares, madurez de ciclo y puerta de régimen (Score >= 67.5 y Mercado >= 77 o Macro >= 72)."""
    hot_regime = {
        "net_liq_roc_3m_pct": 0.5,
        "nfci": -0.75,
        "dfii10": 1.60,
        "dfii10_max_shock_bp": 15.0,
        "policy_spread_bp": 70.0,
        "cfnai": 0.55,
        "indpro_yoy_pct": 4.0,
        "icsa_vs_52w_min_pct": 2.0,
        "permit_yoy_pct": 12.0,
        "core_pce_yoy_pct": 3.1,
        "core_pce_3m_ann_pct": 3.2,
        "t5yie": 2.6,
        "t5yie_chg_3m_bp": 15.0,
        "hy_oas_bp": 290.0,
        "bbb_oas_bp": 90.0,
        "ccc_oas_bp": 720.0,
        "stlfsi4": -0.65,
        "sloos_ci": -12.0,
        "hyg_ief_2y_minmax": 88.0,
        "emb_ief_2y_minmax": 84.0,
        "qqq_dist_sma200_pct": 12.0,
        "smh_dist_sma200_pct": 18.0,
        "iwf_iwd_2y_minmax": 80.0,
        "pct_sectors_above_sma200": 92.0,
        "pct_global_above_sma200": 90.0,
        "vxn": 19.0,
        "vix_term_ratio": 0.90,
        "cyc_def_ma5": 88.0,
        "spy_tlt_2y_pct": 86.0,
        "eem_spy_2y_pct": 80.0,
        "xlk_xlp_2y_pct": 85.0,
    }
    cond_overrides = {
        "c1": {"qqq_dist_sma200_pct": 17.5},          # QQQ > +16.5%
        "c2": {"vxn": 16.5},                          # ^VXN < 17.5
        "c3": {"dfii10_max_shock_bp": 35.0},          # DFII10 > +28 bp
        "c4": {"breadth_bearish_divergence": True},   # Divergencia QQQE/QQQ
    }

    keys = list(cond_overrides.keys())
    for k in range(0, 5):
        for combo in itertools.combinations(keys, k):
            merged = dict(hot_regime)
            for key in combo:
                merged.update(cond_overrides[key])
            row = _make_single_row_indicators(**merged)
            scored = compute_module_scores_and_composite(row)
            assert bool(scored["ew_regime_gate_met"].iloc[0]) is True
            assert int(scored["ew_conditions_met"].iloc[0]) == k
            assert bool(scored["tech_early_warning"].iloc[0]) is (k >= 3), (
                f"Falló combinación {combo} (k={k})"
            )

    # Con las 4 condiciones técnicas activas pero régimen macro y de mercado fríos/neutros -> filtrada (False)
    gated_out = _make_single_row_indicators(
        qqq_dist_sma200_pct=20.0,
        vxn=15.5,
        net_liq_roc_3m_pct=-3.5,
        breadth_bearish_divergence=True,
        iwf_iwd_2y_minmax=95.0,
    )
    s_gated = compute_module_scores_and_composite(gated_out)
    assert int(s_gated["ew_conditions_met"].iloc[0]) == 4
    assert bool(s_gated["ew_regime_gate_met"].iloc[0]) is False
    assert bool(s_gated["tech_early_warning"].iloc[0]) is False

    # Rama moderna (SMH > +26%, VIX/VIX3M <= 0.85 con VXN=20.5, ERP comprimido DFII10 >= 1.95% + SMH > +34%, IWF/IWD > 92 con QQQE/QQQ estrechándose)
    # y con Macro templado (~60 < 72) pero Mercado muy caliente (>= 77, caso Jul-2024 / Goldilocks) -> SÍ dispara
    goldilocks_tech_stretch = _make_single_row_indicators(
        qqq_dist_sma200_pct=15.5,
        smh_dist_sma200_pct=36.0,
        vxn=20.5,
        vix_term_ratio=0.82,
        dfii10=2.05,
        dfii10_max_shock_bp=5.0,
        net_liq_roc_3m_pct=0.5,
        iwf_iwd_2y_minmax=96.0,
        qqqe_qqq_ratio=0.16,
        qqqe_qqq_sma200=0.18,
        qqqe_qqq_roc_1m_pct=-1.2,
        pct_sectors_above_sma200=85.0,
        pct_global_above_sma200=85.0,
        cyc_def_ma5=90.0,
        spy_tlt_2y_pct=90.0,
        eem_spy_2y_pct=80.0,
        xlk_xlp_2y_pct=92.0,
        hy_oas_bp=310.0,
        bbb_oas_bp=95.0,
        ccc_oas_bp=760.0,
        stlfsi4=-0.55,
        sloos_ci=-5.0,
        hyg_ief_2y_minmax=82.0,
        emb_ief_2y_minmax=80.0,
    )
    alt_scored = compute_module_scores_and_composite(goldilocks_tech_stretch)
    assert float(alt_scored["macro_subscore"].iloc[0]) < 72.0
    assert float(alt_scored["market_subscore"].iloc[0]) >= 77.0
    assert int(alt_scored["ew_conditions_met"].iloc[0]) == 4
    assert bool(alt_scored["ew_regime_gate_met"].iloc[0]) is True
    assert bool(alt_scored["tech_early_warning"].iloc[0]) is True

    # M7: Amplitud sana al 100% sin divergencia se topa en 74.0; con divergencia sube a 92.0
    m7_healthy = compute_module_scores_and_composite(
        _make_single_row_indicators(pct_sectors_above_sma200=100.0, pct_global_above_sma200=100.0, breadth_bearish_divergence=False)
    )
    m7_div = compute_module_scores_and_composite(
        _make_single_row_indicators(pct_sectors_above_sma200=100.0, pct_global_above_sma200=100.0, breadth_bearish_divergence=True)
    )
    assert pytest.approx(float(m7_healthy["score_market_breadth"].iloc[0]), abs=1e-6) == 74.0
    assert pytest.approx(float(m7_div["score_market_breadth"].iloc[0]), abs=1e-6) == 92.0


def test_backtest_decouples_euphoria_red_from_amber_tech_alert():
    """build_backtest_payload separa puntos rojos (Score >= 78) de puntos ámbar (solo Alerta Tech)."""
    from app.scoring import build_backtest_payload

    dates = pd.bdate_range("2026-01-02", periods=4)
    df = pd.DataFrame(
        {
            "price_qqq": [500.0, 510.0, 505.0, 460.0],
            "growth_macro_score": [55.0, 74.0, 77.5, 22.0],
            "macro_subscore": [55.0, 72.0, 78.0, 20.0],
            "market_subscore": [55.0, 78.7, 76.3, 26.7],
            "tech_early_warning": [False, True, True, False],
        },
        index=dates,
    )
    bt = build_backtest_payload(df, ticker="QQQ", years=10)
    assert bt["stats"]["red_zone"]["days"] == 1
    assert bt["stats"]["euphoria_score_only"]["days"] == 1
    assert bt["stats"]["tech_early_warning"]["days"] == 2
    assert bt["stats"]["green_zone"]["days"] == 1
    by_sig = [p["signal"] for p in bt["series"]]
    assert by_sig == [None, "amber", "red", "green"]
    assert bt["series"][1]["amber_marker"] == 510.0
    assert bt["series"][1]["red_marker"] is None
    assert bt["series"][2]["red_marker"] == 505.0
    assert bt["series"][2]["amber_marker"] is None
    assert "avg_fwd_1y_pct" in bt["stats"]["baseline"]
    assert "hit_rate_1y_pct" in bt["stats"]["baseline"]

    # Serie de 300 sesiones (+20% exacto a 252 sesiones) para validar cálculo de retorno +1A
    dates_1y = pd.bdate_range("2025-01-02", periods=300)
    prices_1y = np.linspace(100.0, 100.0 + (20.0 * 299 / 252), 300)
    scores_1y = np.full(300, 50.0)
    scores_1y[0] = 20.0  # Capitulación en t=0 -> t+252 es exactamente 120.0 (+20.0%)
    df_1y = pd.DataFrame(
        {
            "price_qqq": prices_1y,
            "growth_macro_score": scores_1y,
            "macro_subscore": scores_1y,
            "market_subscore": scores_1y,
            "tech_early_warning": False,
        },
        index=dates_1y,
    )
    bt_1y = build_backtest_payload(df_1y, ticker="QQQ", years=10)
    assert bt_1y["stats"]["green_zone"]["avg_fwd_1y_pct"] == pytest.approx(20.0, abs=0.1)
    assert bt_1y["stats"]["green_zone"]["hit_rate_1y_pct"] == 100.0
    assert bt_1y["episodes"][0]["fwd_1y_pct"] == pytest.approx(20.0, abs=0.1)


def test_regime_classification_and_playbook():
    assert classify_regime(76.0)["label"] == "Euforia extrema"
    assert classify_regime(85.0)["label"] == "Euforia extrema"
    assert "FOMO" in classify_regime(77.0)["playbook"]
    assert "fase de euforia" in classify_regime(77.0)["playbook"]
    assert classify_regime(75.5)["label"] == "Calentamiento"
    assert classify_regime(65.0)["label"] == "Calentamiento"
    assert classify_regime(64.0)["label"] == "Neutral"
    assert classify_regime(40.0)["label"] == "Neutral"
    assert classify_regime(39.0)["label"] == "Miedo / Estrés"
    assert classify_regime(25.0)["label"] == "Miedo / Estrés"
    cap_edge = classify_regime(24.5, sahm_value=0.60)
    assert cap_edge["label"] == "Capitulación"
    assert cap_edge["sahm_caution"] is True
    assert "espaciar las compras" in cap_edge["playbook"]

