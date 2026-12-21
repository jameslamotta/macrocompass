"""Pruebas del motor de scoring V4 (Propuesta A: ExpZ 65% Macro / 35% Mercado, 0% Cobre, 3 Alertas V4 y C6 conservador)."""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest

from app.config import load_weights_config
from app.data_fetcher import align_all_to_trading_calendar
from app.indicators import compute_all_indicators
from app.insights import build_tactical_radar
from app.scoring import (
    build_backtest_payload,
    build_dashboard_payload,
    classify_regime,
    compute_module_scores_and_composite,
    compute_ticker_signals,
)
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
        "hyg_ief_dd126_pct": -4.2,
        "hyg_lqd_dd126_pct": -2.8,
        "emb_ief_dd126_pct": -3.8,
        "hy_dur_dd252_pct": -2.0,
        "hy_dur_roc63_pct": 0.0,
        "ig_dur_dd252_pct": -1.0,
        "credit_priority_buy": False,
        "credit_stress_cap_10y": False,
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


def test_weights_split_65_macro_35_market():
    """Los pesos suman exactamente 100%, con 65% Macro Puro (5 módulos) y 35% Mercado (4 módulos) y parámetros V4."""
    cfg = load_weights_config()
    weights = cfg["weights"]
    groups = cfg["module_groups"]
    assert len(weights) == 9
    assert pytest.approx(sum(weights.values()), abs=1e-9) == 1.0

    macro_w = sum(w for k, w in weights.items() if groups[k] == "macro")
    market_w = sum(w for k, w in weights.items() if groups[k] == "market")
    assert pytest.approx(macro_w, abs=1e-9) == 0.65
    assert pytest.approx(market_w, abs=1e-9) == 0.35
    assert pytest.approx(weights["inflation"], abs=1e-9) == 0.10
    assert pytest.approx(weights["price_of_risk"], abs=1e-9) == 0.12

    expz_cfg = cfg["expz_standardization"]
    assert float(expz_cfg["gamma"]) == 22.0
    assert int(expz_cfg["min_periods"]) == 504
    assert int(expz_cfg["window"]) == 0
    assert bool(expz_cfg["macro_stress_transmission"]) is False
    assert float(cfg["alerts_v4"]["amber_min"]) == 70.0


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

    # Donde todos los 9 módulos están presentes, 0.65*macro + 0.35*market == composite exacto
    full_mask = scored[score_cols[:9]].notna().all(axis=1)
    assert full_mask.any()
    expected = 0.65 * scored.loc[full_mask, "macro_subscore"] + 0.35 * scored.loc[full_mask, "market_subscore"]
    assert np.allclose(scored.loc[full_mask, "growth_macro_score"], expected, atol=1e-9)

    # Atribución aditiva exacta ExpZ en filas sin recorte [0, 100]
    contrib_cols = [f"contrib_{k}" for k in cfg["weights"]]
    unclipped_mask = (
        full_mask
        & (scored["macro_subscore"] > 0.0)
        & (scored["macro_subscore"] < 100.0)
        & (scored["market_subscore"] > 0.0)
        & (scored["market_subscore"] < 100.0)
    )
    assert unclipped_mask.any()
    reconstructed = 50.0 + scored.loc[unclipped_mask, contrib_cols].sum(axis=1)
    assert np.allclose(reconstructed, scored.loc[unclipped_mask, "growth_macro_score"], atol=1e-6)

    # En el payload del dashboard, la suma de contribuciones ponderadas concilia con < 0.25 pts
    dash = build_dashboard_payload(scored, {}, config=cfg)
    mod_sum = sum(float(m["weighted_contribution"]) for m in dash["modules"])
    assert abs(mod_sum - float(dash["summary"]["growth_macro_score"])) < 0.25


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
        core_cpi_yoy_pct=np.nan,
        core_cpi_3m_ann_pct=np.nan,
        t5yie=np.nan,
        t5yifr=np.nan,
        t5yie_chg_3m_bp=np.nan,
    )
    s_no_infl = compute_module_scores_and_composite(row_no_infl, cfg)
    assert pd.isna(s_no_infl["score_inflation"].iloc[0])
    assert pd.notna(s_no_infl["macro_subscore"].iloc[0])
    assert 0.0 <= s_no_infl["growth_macro_score"].iloc[0] <= 100.0


def test_credit_priority_buy_and_growth_recession_asymmetry():
    """M5 continuo puro crédito: calma sin ruido OAS, estrés tipo dic-2026 en [30, 45] y sistémico <= 16; M3 <= 22; M4 >= 80."""
    base_m5 = float(compute_module_scores_and_composite(_make_single_row_indicators())["score_price_of_risk"].iloc[0])
    row_calm_oas = _make_single_row_indicators(hy_oas_bp=280.0, bbb_oas_bp=95.0, ccc_oas_bp=800.0, ccc_hy_spread_bp=520.0)
    m5_calm_oas = float(compute_module_scores_and_composite(row_calm_oas)["score_price_of_risk"].iloc[0])
    assert pytest.approx(m5_calm_oas, abs=1e-9) == base_m5
    assert m5_calm_oas > 40.0

    # Escenario tipo 2026-12-18 (HY 371 / +105pb, CCC 1354, BBB 125, BAA10Y 159/+17, STLFSI4 -0.22, SLOOS +1.7)
    row_dec2026_stress = _make_single_row_indicators(
        hy_oas_bp=371.0,
        hy_chg_3m_bp=105.0,
        bbb_oas_bp=125.0,
        ccc_oas_bp=1354.0,
        ccc_hy_spread_bp=983.0,
        baa10y_bp=159.0,
        baa10y_chg_3m_bp=17.0,
        stlfsi4=-0.22,
        sloos_ci=1.7,
        hy_dur_dd252_pct=-2.2,
        hy_dur_roc63_pct=-1.0,
        ig_dur_dd252_pct=-1.2,
        emb_ief_dd126_pct=-2.0,
    )
    m5_dec = float(compute_module_scores_and_composite(row_dec2026_stress)["score_price_of_risk"].iloc[0])
    assert 30.0 <= m5_dec <= 45.0

    row_hy_stress = _make_single_row_indicators(hy_oas_bp=540.0, ccc_oas_bp=1370.0, credit_priority_buy=True)
    assert compute_module_scores_and_composite(row_hy_stress)["score_price_of_risk"].iloc[0] <= 16.0

    row_stress_cap = _make_single_row_indicators(
        hyg_ief_dd126_pct=-11.0,
        hyg_lqd_dd126_pct=-7.5,
        emb_ief_dd126_pct=-10.0,
        credit_priority_buy=True,
        credit_stress_cap_10y=True,
    )
    assert compute_module_scores_and_composite(row_stress_cap)["score_price_of_risk"].iloc[0] <= 16.0

    row_stlfsi = _make_single_row_indicators(stlfsi4=2.1, credit_priority_buy=True, credit_stress_cap_10y=False)
    assert compute_module_scores_and_composite(row_stlfsi)["score_price_of_risk"].iloc[0] <= 16.0

    row_rec = _make_single_row_indicators(cfnai=-0.95, indpro_yoy_pct=-4.0, sahm=0.60)
    assert compute_module_scores_and_composite(row_rec)["score_economic_growth"].iloc[0] <= 22.0

    row_hot_infl = _make_single_row_indicators(
        core_pce_yoy_pct=3.8,
        core_pce_3m_ann_pct=4.1,
        core_cpi_yoy_pct=3.6,
        core_cpi_3m_ann_pct=4.0,
        t5yie=2.9,
        t5yifr=2.8,
        t5yie_chg_3m_bp=35.0,
    )
    assert compute_module_scores_and_composite(row_hot_infl)["score_inflation"].iloc[0] >= 80.0


def test_macro_purity_zero_equity_contamination_and_uncapped_breadth():
    """Shocks extremos en bolsa/volatilidad (QQQ, SPY, SMH, ^VXN, ^VIX, sectores) NO alteran M1-M5 ni macro_subscore."""
    from app.config import GLOBAL_BREADTH_ETFS, SECTOR_ETFS

    cfg = load_weights_config()
    market_base, fred_base = generate_synthetic_raw_data(n_days=900, seed=77)
    market_shock = {k: v.copy() for k, v in market_base.items()}
    equity_vol_keys = {
        "QQQ", "SPY", "SMH", "IWM", "IWF", "IWD", "RSP", "QQQE", "VGK", "EEM",
        "^VXN", "^VIX", "^VIX3M", *SECTOR_ETFS, *GLOBAL_BREADTH_ETFS,
    }
    for k in equity_vol_keys:
        if k in market_shock:
            market_shock[k] = market_shock[k] * (0.4 if not k.startswith("^") else 2.5)

    df_a = align_all_to_trading_calendar(market_base, fred_base, cfg["publication_lags"])
    df_b = align_all_to_trading_calendar(market_shock, fred_base, cfg["publication_lags"])
    sc_a = compute_module_scores_and_composite(compute_all_indicators(df_a, cfg["thresholds"]), cfg)
    sc_b = compute_module_scores_and_composite(compute_all_indicators(df_b, cfg["thresholds"]), cfg)

    for col in (
        "score_liquidity",
        "score_real_rates",
        "score_economic_growth",
        "score_inflation",
        "score_price_of_risk",
        "raw_macro",
        "macro_subscore",
    ):
        assert np.allclose(
            sc_a[col].to_numpy(dtype=float),
            sc_b[col].to_numpy(dtype=float),
            atol=1e-12,
            equal_nan=True,
        ), f"Contaminación bursátil detectada en {col}"
    for bcol in ("credit_priority_buy", "credit_systemic_buy", "credit_selective_buy", "credit_isolated_watch"):
        assert (sc_a[bcol] == sc_b[bcol]).all(), f"Contaminación bursátil detectada en flag {bcol}"

    m7_healthy = compute_module_scores_and_composite(
        _make_single_row_indicators(
            pct_sectors_above_sma200=100.0,
            pct_global_above_sma200=100.0,
            rsp_spy_roc_3m_pct=9.0,
            qqqe_qqq_roc_3m_pct=10.0,
            breadth_bearish_divergence=False,
        )
    )
    m7_div = compute_module_scores_and_composite(
        _make_single_row_indicators(
            pct_sectors_above_sma200=100.0,
            pct_global_above_sma200=100.0,
            rsp_spy_roc_3m_pct=9.0,
            qqqe_qqq_roc_3m_pct=10.0,
            breadth_bearish_divergence=True,
        )
    )
    assert float(m7_healthy["score_market_breadth"].iloc[0]) >= 90.0
    assert pytest.approx(float(m7_div["score_market_breadth"].iloc[0]), abs=1e-6) == 100.0


def test_module_sentiment_labels_and_narrative_consistency():
    """M2/M4 nunca muestran 'Alcista', M5 usa etiquetas de crédito y M2/M6/M7/M8 evitan bugs narrativos."""
    from app.scoring import classify_module_sentiment

    assert classify_module_sentiment("real_rates", 73.0)["label"] == "Restrictivo"
    assert classify_module_sentiment("inflation", 66.0)["label"] == "Presión Alta"
    assert classify_module_sentiment("price_of_risk", 38.0)["label"] == "Estrés Crediticio"
    assert classify_module_sentiment("price_of_risk", 80.0)["label"] == "Complacencia"
    for mod in ("liquidity", "real_rates", "economic_growth", "inflation", "price_of_risk", "macro"):
        for sc in (10.0, 32.0, 50.0, 70.0, 88.0):
            assert "alcista" not in classify_module_sentiment(mod, sc)["label"].lower()

    row = _make_single_row_indicators(
        dfii10=2.86,
        dfii10_chg_3m_bp=24.0,
        policy_spread_bp=67.0,
        qqq_dist_sma200_pct=-1.2,
        smh_dist_sma200_pct=-10.9,
        pct_sectors_above_sma200=64.0,
        sectors_above_sma200_count=7.0,
        pct_global_above_sma200=8.0,
        global_above_sma200_count=1.0,
        vxn=23.5,
        vix_term_ratio=0.86,
    )
    scored = compute_module_scores_and_composite(row)
    dash = build_dashboard_payload(scored, {})
    mods = {m["id"]: m for m in dash["modules"]}
    assert "rango saludable" not in mods["tech_extension"]["interpretation"].lower()
    assert "solo el 64%" not in mods["market_breadth"]["interpretation"].lower()
    assert "divergente" in mods["market_breadth"]["interpretation"].lower()
    assert mods["real_rates"]["interpretation"].lower().count("múltiplos") <= 1
    assert mods["volatility"]["interpretation"].lower().count("en los últimos meses") == 0
    assert "qqq" not in mods["price_of_risk"]["interpretation"].lower()


def test_amber_v4_extension_persistence_and_regime_gate():
    """Alerta Ámbar V2 (A7d) valida sus 3 pilares causales (frenazo, blowoff parabólico y triple grieta), persistencia 2d y filtro anti-ruido."""
    cfg = load_weights_config()
    n = 145
    idx = pd.bdate_range("2026-01-02", periods=n)
    px_qqq = np.concatenate([np.full(120, 400.0), np.linspace(450.0, 500.0, 25)])
    base = pd.DataFrame(
        {
            "price_qqq": px_qqq,
            "price_spy": np.linspace(480.0, 580.0, n),
            "price_smh": np.linspace(200.0, 260.0, n),
            "qqq_dist_sma200_pct": np.full(n, 14.0),
            "growth_macro_score": np.full(n, 74.5),
            "macro_subscore": np.full(n, 76.0),
            "market_subscore": np.full(n, 71.7),
            "vxn": np.full(n, 16.0),
            "net_liq_roc_3m_pct": np.full(n, 1.0),
            "dfii10_max_shock_bp": np.full(n, 5.0),
            "breadth_bearish_divergence": np.zeros(n, dtype=bool),
            "qqqe_qqq_roc_1m_pct": np.full(n, 0.5),
            "iwf_iwd_2y_minmax": np.full(n, 50.0),
            "smh_qqq_ratio": np.full(n, 0.50),
            "smh_qqq_sma50": np.full(n, 0.50),
            "smh_qqq_roc_1m_pct": np.full(n, 0.5),
            "ccc_vs_20d_min_bp": np.full(n, 5.0),
        },
        index=idx,
    )

    # 0) Filtro anti-ruido: rally sano con choque macro + 1 sola grieta y SIN frenazo (patrón may-24 / oct-25) -> NO dispara
    df_noise = base.copy()
    df_noise.iloc[-2:, df_noise.columns.get_loc("dfii10_max_shock_bp")] = 35.0
    df_noise.iloc[-2:, df_noise.columns.get_loc("breadth_bearish_divergence")] = True
    sig_noise = compute_ticker_signals(df_noise, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_noise["c_macro_shock"].iloc[-1]) is True
    assert bool(sig_noise["c_frag"].iloc[-1]) is True
    assert bool(sig_noise["mom_stall"].iloc[-1]) is False
    assert bool(sig_noise["amber_unmasked"].iloc[-1]) is False

    # 1) Persistencia 2d: 1 solo día en Pilar 1 (frenazo + divf) -> NO dispara
    df_1d = base.copy()
    df_1d.iloc[-1, df_1d.columns.get_loc("breadth_bearish_divergence")] = True
    df_1d.iloc[-1, df_1d.columns.get_loc("vxn")] = 21.0  # >= +15% sobre mínimo 10d
    sig_1d = compute_ticker_signals(df_1d, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_1d["mom_stall"].iloc[-1]) is True
    assert bool(sig_1d["amber_unmasked"].iloc[-1]) is False

    # 2) Pilar 1 (2d): frenazo (^VXN >= +15%) + divergencia de amplitud con Score >= 74 y Mercado >= 68 -> SÍ dispara
    df_p1 = df_1d.copy()
    df_p1.iloc[-2, df_p1.columns.get_loc("breadth_bearish_divergence")] = True
    df_p1.iloc[-2, df_p1.columns.get_loc("vxn")] = 21.0
    sig_p1 = compute_ticker_signals(df_p1, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_p1["amber_unmasked"].iloc[-1]) is True
    assert bool(sig_p1["amber_masked"].iloc[-1]) is True

    # 3) Pilar 2 (2d): extensión parabólica (qd >= +19%) con Mercado >= 80 y Score >= 70 (patrón jul-2024) -> SÍ dispara
    df_p2 = base.copy()
    df_p2["growth_macro_score"] = 70.4
    df_p2["market_subscore"] = 81.9
    df_p2["qqq_dist_sma200_pct"] = 20.1
    df_p2.iloc[-2:, df_p2.columns.get_loc("breadth_bearish_divergence")] = True
    sig_p2 = compute_ticker_signals(df_p2, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_p2["amber_unmasked"].iloc[-1]) is True

    # 4) Pilar 3 (2d): convergencia de 3 grietas en euforia (Score >= 75 + shock macro + divf + crédito) sin frenazo -> SÍ dispara
    df_p3 = base.copy()
    df_p3["growth_macro_score"] = 78.2
    df_p3.iloc[-2:, df_p3.columns.get_loc("dfii10_max_shock_bp")] = 35.0
    df_p3.iloc[-2:, df_p3.columns.get_loc("breadth_bearish_divergence")] = True
    df_p3.iloc[-2:, df_p3.columns.get_loc("ccc_vs_20d_min_bp")] = 55.0
    sig_p3 = compute_ticker_signals(df_p3, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_p3["amber_unmasked"].iloc[-1]) is True

    # 5) Score < 70 corta la puerta de régimen incluso con extensión parabólica y triple grieta
    df_gated = df_p3.copy()
    df_gated["growth_macro_score"] = 68.0
    df_gated["qqq_dist_sma200_pct"] = 20.5
    sig_gated = compute_ticker_signals(df_gated, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_gated["amber_regime_gate"].iloc[-1]) is False
    assert bool(sig_gated["amber_unmasked"].iloc[-1]) is False


def test_backtest_decouples_euphoria_red_from_amber_tech_alert():
    """build_backtest_payload separa puntos rojos (Score >= 76) de puntos ámbar enmascarados (C4) y ejecuta t+1."""
    dates = pd.bdate_range("2026-01-02", periods=4)
    df = pd.DataFrame(
        {
            "price_qqq": [500.0, 510.0, 505.0, 460.0],
            "growth_macro_score": [55.0, 74.0, 77.5, 22.0],
            "macro_subscore": [55.0, 72.0, 78.0, 20.0],
            "market_subscore": [55.0, 77.7, 76.6, 25.7],
            "tech_early_warning": [False, True, True, False],
        },
        index=dates,
    )
    bt = build_backtest_payload(df, ticker="QQQ", years=10)
    assert bt["stats"]["red_zone"]["days"] == 1
    assert bt["stats"]["euphoria_score_only"]["days"] == 1
    assert bt["stats"]["tech_early_warning"]["days"] == 1
    assert bt["stats"]["green_zone"]["days"] == 1
    by_sig = [p["signal"] for p in bt["series"]]
    assert by_sig == [None, "amber", "red", "green"]
    assert bt["series"][1]["amber_marker"] == 510.0
    assert bt["series"][1]["red_marker"] is None
    assert bt["series"][2]["red_marker"] == 505.0
    assert bt["series"][2]["amber_marker"] is None
    assert "avg_fwd_1y_pct" in bt["stats"]["baseline"]
    assert "hit_rate_1y_pct" in bt["stats"]["baseline"]

    # Serie de 258 sesiones (< 260 umbral de reglas confirmadas) con ejecución causal t+1 exacto (+20% a 252 sesiones)
    dates_1y = pd.bdate_range("2025-01-02", periods=258)
    prices_1y = 100.0 + (20.0 / 252.0) * (np.arange(258) - 1)
    scores_1y = np.full(258, 50.0)
    scores_1y[0] = 20.0  # Señal en t=0 -> ejecución en t+1 (precio=100.0) -> t+253 (precio=120.0, +20.0%)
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


def test_v4_signals_mutual_exclusivity_domain_bounds_and_conservative_c6(synthetic_aligned_df):
    """Valida exclusividad mutua V4, política C6 conservadora, coherencia de backtest y bloqueo C11 del radar."""
    cfg = load_weights_config()
    ind = compute_all_indicators(synthetic_aligned_df, cfg["thresholds"])
    scored = compute_module_scores_and_composite(ind, cfg)

    expected_c6 = {
        "QQQ": ("QQQ", 1.00),
        "SPY": ("SPY", 0.78),
        "SMH": ("QQQ", 1.00),
    }
    for ticker, (exp_ref, exp_beta) in expected_c6.items():
        sig = compute_ticker_signals(scored, ticker=ticker, config=cfg, assert_invariants=True)
        assert sig["signal_reference_ticker"] == exp_ref
        assert sig["beta_dd"] == pytest.approx(exp_beta, abs=1e-9)

    bt = build_backtest_payload(scored, ticker="SMH", years=10, config=cfg)
    assert bt["macro_weight_pct"] == 65.0
    assert bt["market_weight_pct"] == 35.0
    assert bt["signal_reference_ticker"] == "QQQ"

    # Cero colisiones R/A/G y cero días de señal perdidos
    signal_points = 0
    for pt in bt["series"]:
        active_markers = sum(
            1 for m in (pt["red_marker"], pt["amber_marker"], pt["green_marker"]) if m is not None
        )
        assert active_markers <= 1
        assert active_markers == (1 if pt["signal"] is not None else 0)
        if pt["signal"] is not None:
            signal_points += 1

    total_stat_days = (
        bt["stats"]["red_zone"]["days"]
        + bt["stats"]["tech_early_warning"]["days"]
        + bt["stats"]["green_zone"]["days"]
    )
    assert signal_points == total_stat_days

    assert set(bt["window_stats"].keys()) == {"3M", "6M", "1A", "2A", "5A", "Todo"}
    gz = bt["stats"]["green_zone"]
    assert gz["cap_episodes"] + gz["tac_episodes"] == gz["episodes"]

    ew_calm = {"active": False, "conditions_met": 1, "required": 2, "regime_gate_met": False, "conditions": []}
    sig_none = {
        "signal": "none",
        "subtype": "none",
        "red_active": False,
        "amber_active": False,
        "green_active": False,
        "capitulation_confirmed": False,
        "tactical_washout_buy": False,
    }
    tr = build_tactical_radar(
        scored,
        scored.iloc[-1],
        73.5,
        "Calentamiento",
        ew_calm,
        False,
        [],
        cfg=cfg,
        active_signal_state=sig_none,
    )
    assert tr["tranche_plan"]["mode"] == "sell"


def test_unclipped_covid_bounce_downside_rv20_and_distribution_sell_guards():
    """Valida rebote sin clipeo en 0.0 (abr-2020), M8 semivolatilidad bajista y filtro anti-flash-crash en ventas."""
    cfg = load_weights_config()

    # 1) Rebote sobre growth_macro_score_unclipped desbloquea capitulation_confirmed aunque sc siga en 0.0
    idx = pd.bdate_range("2020-01-02", periods=260)
    px = np.full(260, 220.0)
    px[220:240] = np.linspace(220.0, 165.0, 20)
    px[240:] = np.linspace(170.0, 205.0, 20)
    sc = np.full(260, 50.0)
    sc[225:] = 0.0
    sc_u = np.full(260, 50.0)
    sc_u[225:245] = -25.0
    sc_u[245:] = np.linspace(-24.0, -5.0, 15)  # rebote +19 pts aunque sc siga en 0.0
    mkt = np.full(260, 50.0)
    mkt[225:245] = 5.0
    mkt[245:] = np.linspace(6.0, 22.0, 15)
    df_covid = pd.DataFrame(
        {
            "price_qqq": px,
            "growth_macro_score": sc,
            "growth_macro_score_unclipped": sc_u,
            "macro_subscore": np.full(260, 10.0),
            "market_subscore": mkt,
            "vxn": np.where(np.arange(260) < 245, 45.0, 26.0),
            "vix_term_ratio": np.where(np.arange(260) < 245, 1.15, 0.90),
            "core_pce_yoy_pct": np.full(260, 1.8),
            "policy_spread_bp": np.full(260, -40.0),
            "net_liq_roc_3m_pct": np.full(260, 15.0),
        },
        index=idx,
    )
    sig_covid = compute_ticker_signals(df_covid, ticker="QQQ", config=cfg, assert_invariants=True)
    assert sig_covid["capitulation_confirmed"].iloc[-10:].any()

    # 2) M8 semivolatilidad bajista NO castiga un melt-up parabólico como pánico
    idx_m = pd.bdate_range("2024-01-02", periods=60)
    meltup_px = 400.0 * np.exp(np.linspace(0.0, 0.25, 60))
    crash_px = 400.0 * np.exp(np.linspace(0.0, -0.25, 60))
    r_up = np.log(pd.Series(meltup_px, index=idx_m) / pd.Series(meltup_px, index=idx_m).shift(1))
    r_dn = np.log(pd.Series(crash_px, index=idx_m) / pd.Series(crash_px, index=idx_m).shift(1))
    down_rv_up = float(np.sqrt((np.minimum(r_up, 0.0) ** 2).rolling(20).mean().iloc[-1] * 2.0 * 252.0) * 100.0)
    down_rv_dn = float(np.sqrt((np.minimum(r_dn, 0.0) ** 2).rolling(20).mean().iloc[-1] * 2.0 * 252.0) * 100.0)
    assert down_rv_up == pytest.approx(0.0, abs=1e-9)
    assert down_rv_dn > 8.0

    # 3) M7 en máximos (qqq_near_3m_high) no penaliza hacia miedo una divergencia QQQE/QQQ negativa
    ind_m7 = pd.DataFrame(
        {
            "pct_sectors_smooth": [75.0, 75.0],
            "pct_global_smooth": [70.0, 70.0],
            "rsp_spy_roc_3m_pct": [-5.0, -5.0],
            "qqqe_qqq_roc_3m_pct": [-6.0, -6.0],
            "qqq_near_3m_high": [False, True],
            "breadth_bearish_divergence": [False, False],
            "pct_sectors_above_sma20": [65.0, 65.0],
        },
        index=pd.bdate_range("2025-01-02", periods=2),
    )
    sc_m7 = compute_module_scores_and_composite(ind_m7, cfg)
    assert sc_m7["score_market_breadth"].iloc[1] > sc_m7["score_market_breadth"].iloc[0] + 5.0


def test_sell_engine_strict2d_macro_crack_rollover_and_bounce_guard():
    """Valida las 4 guardas del motor de ventas R9: armado 2d, divergencia Macro/Mercado, SMA10 rápida y anti-rebote."""
    cfg = load_weights_config()
    n = 260
    idx = pd.bdate_range("2025-01-02", periods=n)

    def _base_df() -> pd.DataFrame:
        px = np.linspace(400.0, 520.0, n)
        return pd.DataFrame(
            {
                "price_qqq": px,
                "growth_macro_score": np.full(n, 60.0),
                "growth_macro_score_unclipped": np.full(n, 60.0),
                "macro_subscore": np.full(n, 62.0),
                "market_subscore": np.full(n, 56.0),
                "vxn": np.full(n, 18.0),
                "vix_term_ratio": np.full(n, 0.88),
                "core_pce_yoy_pct": np.full(n, 2.9),
                "policy_spread_bp": np.full(n, 45.0),
                "net_liq_roc_3m_pct": np.full(n, 1.0),
                "ccc_vs_20d_min_bp": np.full(n, 55.0),
            },
            index=idx,
        )

    # A) Un pico aislado de 1 solo día >= 76 NO arma euforia (exige red_arm_days=2 sesiones)
    df_1d = _base_df()
    df_1d.iloc[240, df_1d.columns.get_loc("growth_macro_score")] = 77.0
    df_1d.iloc[240, df_1d.columns.get_loc("macro_subscore")] = 79.0
    df_1d.iloc[245:255, df_1d.columns.get_loc("price_qqq")] = 498.0  # rompe SMA20 y SMA50
    df_1d.iloc[245:255, df_1d.columns.get_loc("growth_macro_score")] = 70.0
    df_1d.iloc[245:255, df_1d.columns.get_loc("macro_subscore")] = 76.0
    sig_1d = compute_ticker_signals(df_1d, ticker="QQQ", config=cfg, assert_invariants=True)
    assert not sig_1d["red_confirmed"].iloc[245:255].any()

    # B) Macro >= 80 + Mercado cayendo >= 10 pts y < SMA50 dispara venta aunque Composite parezca plano
    df_mc = _base_df()
    # 5 sesiones de sobrecalentamiento macro >= 82 con sc = 74.5 (debajo de 76)
    df_mc.iloc[240:252, df_mc.columns.get_loc("macro_subscore")] = 84.0
    df_mc.iloc[240:248, df_mc.columns.get_loc("market_subscore")] = 68.0
    df_mc.iloc[240:248, df_mc.columns.get_loc("growth_macro_score")] = 74.5
    # Ruptura de precio bajo SMA50 + desplome de mercado (-14 pts), pero Composite sube a 75.0 por subida macro
    df_mc.iloc[248:254, df_mc.columns.get_loc("price_qqq")] = np.linspace(510.0, 495.0, 6)
    df_mc.iloc[248:254, df_mc.columns.get_loc("macro_subscore")] = 86.0
    df_mc.iloc[248:254, df_mc.columns.get_loc("market_subscore")] = np.linspace(60.0, 52.0, 6)
    df_mc.iloc[248:254, df_mc.columns.get_loc("growth_macro_score")] = 75.0
    sig_mc = compute_ticker_signals(df_mc, ticker="QQQ", config=cfg, assert_invariants=True)
    assert sig_mc["red_confirmed"].iloc[248:254].any()

    # C) Día de rebote violento (+3.2%) bloquea el disparo de venta (anti-whipsaw post-flash-crash)
    df_bnc = _base_df()
    df_bnc.iloc[235:240, df_bnc.columns.get_loc("growth_macro_score")] = 78.0
    df_bnc.iloc[235:240, df_bnc.columns.get_loc("macro_subscore")] = 80.0
    df_bnc.iloc[240:250, df_bnc.columns.get_loc("price_qqq")] = np.linspace(518.0, 496.0, 10)
    df_bnc.iloc[240:250, df_bnc.columns.get_loc("growth_macro_score")] = 70.0
    df_bnc.iloc[240:250, df_bnc.columns.get_loc("macro_subscore")] = 79.0
    # Sesión 250 rebota +3.2% en un solo día -> no debe confirmar venta ese día
    df_bnc.iloc[250, df_bnc.columns.get_loc("price_qqq")] = 496.0 * 1.032
    df_bnc.iloc[250, df_bnc.columns.get_loc("growth_macro_score")] = 70.0
    df_bnc.iloc[250, df_bnc.columns.get_loc("macro_subscore")] = 79.0
    sig_bnc = compute_ticker_signals(df_bnc, ticker="QQQ", config=cfg, assert_invariants=True)
    assert not bool(sig_bnc["red_confirmed"].iloc[250])


def test_w4_tuning_and_informational_hike_wall_rebound_notice():
    """Valida las 4 mejoras W4 (B1 desinflación, B2 washout bajo Macro alta + cooldown Rojo, S2 2d, Ámbar blowoff) y el aviso bajo Muro de Subidas."""
    cfg = load_weights_config()
    n = 260
    idx = pd.bdate_range("2025-01-02", periods=n)

    def _base_bull() -> pd.DataFrame:
        px = np.linspace(420.0, 560.0, n)
        return pd.DataFrame(
            {
                "price_qqq": px,
                "growth_macro_score": np.full(n, 58.0),
                "growth_macro_score_unclipped": np.full(n, 58.0),
                "macro_subscore": np.full(n, 64.0),
                "market_subscore": np.full(n, 47.0),
                "vxn": np.full(n, 19.0),
                "vix_term_ratio": np.full(n, 0.88),
                "core_pce_yoy_pct": np.full(n, 2.6),
                "core_pce_3m_ann_pct": np.full(n, 2.3),
                "policy_spread_bp": np.full(n, -10.0),
                "net_liq_roc_3m_pct": np.full(n, 2.0),
                "dfii10_max_shock_bp": np.full(n, 5.0),
                "qqq_dist_sma200_pct": np.full(n, 10.0),
            },
            index=idx,
        )

    # 1) B1: bear_exhaustion con Macro enfriándose (-4 pts) y Mercado rebotando (+9 pts) confirma giro aunque sc_bounce < 2.5
    df_b1 = _base_bull()
    df_b1["price_qqq"] = np.concatenate([np.full(140, 400.0), np.linspace(400.0, 260.0, 100), np.linspace(260.0, 290.0, 20)])
    df_b1["growth_macro_score"] = np.full(n, 45.0)
    df_b1["growth_macro_score_unclipped"] = np.full(n, 45.0)
    df_b1["macro_subscore"] = np.full(n, 58.0)
    df_b1["market_subscore"] = np.full(n, 21.0)
    df_b1["core_pce_yoy_pct"] = np.full(n, 5.1)
    df_b1["core_pce_3m_ann_pct"] = np.full(n, 4.3)
    df_b1["policy_spread_bp"] = np.full(n, 5.0)
    # En últimas 5 sesiones: Macro cae 58 -> 54 (-4), Mercado sube 21 -> 30 (+9), Score compuesto casi plano (45 -> 45.6, < +2.5)
    df_b1.iloc[255:, df_b1.columns.get_loc("macro_subscore")] = 54.0
    df_b1.iloc[255:, df_b1.columns.get_loc("market_subscore")] = 30.0
    df_b1.iloc[255:, df_b1.columns.get_loc("growth_macro_score")] = 45.6
    df_b1.iloc[255:, df_b1.columns.get_loc("growth_macro_score_unclipped")] = 45.6
    sig_b1 = compute_ticker_signals(df_b1, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_b1["capitulation_confirmed"].iloc[-5:].any())

    # 2) B2: Lavado Táctico en V desacoplado de Macro alta (sc=58 <= 60, mkt_min10=28 <= 34, dd15=-11%)
    #    y SIN bloqueo por pico bruto >=76 sin confirmar techo Rojo
    df_b2 = _base_bull()
    df_b2.iloc[215:218, df_b2.columns.get_loc("growth_macro_score")] = 77.0  # pico no confirmado (<63d antes)
    df_b2.iloc[242:252, df_b2.columns.get_loc("price_qqq")] = np.linspace(550.0, 490.0, 10)  # dd ~ -11.5%
    df_b2.iloc[245:252, df_b2.columns.get_loc("market_subscore")] = 28.0
    df_b2.iloc[245:252, df_b2.columns.get_loc("vxn")] = 31.0
    df_b2.iloc[245:252, df_b2.columns.get_loc("vix_term_ratio")] = 1.03
    df_b2.iloc[252:, df_b2.columns.get_loc("price_qqq")] = np.linspace(505.0, 536.0, 8)  # dd ~ -4%, > SMA10 & > SMA200
    df_b2.iloc[252:, df_b2.columns.get_loc("market_subscore")] = 48.0
    df_b2.iloc[252:, df_b2.columns.get_loc("growth_macro_score")] = 58.0
    df_b2.iloc[252:, df_b2.columns.get_loc("growth_macro_score_unclipped")] = 58.0
    df_b2.iloc[252:, df_b2.columns.get_loc("vix_term_ratio")] = 0.92
    sig_b2 = compute_ticker_signals(df_b2, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_b2["tactical_washout_buy"].iloc[-8:].any())

    # 3) S2: Confirmación rápida 2d < SMA20 bajo Macro >= 78 + >=2 grietas + caída rápida diff5 <= -4
    df_s2 = _base_bull()
    df_s2["core_pce_yoy_pct"] = np.full(n, 3.0)
    df_s2["policy_spread_bp"] = np.full(n, 45.0)
    df_s2["ccc_vs_20d_min_bp"] = np.full(n, 55.0)
    df_s2.iloc[245:256, df_s2.columns.get_loc("growth_macro_score")] = 78.0
    df_s2.iloc[245:256, df_s2.columns.get_loc("macro_subscore")] = 82.0
    df_s2.iloc[252:258, df_s2.columns.get_loc("price_qqq")] = [558.0, 556.0, 555.0, 553.0, 540.0, 539.0]  # solo 2 días < SMA20
    df_s2.iloc[256:258, df_s2.columns.get_loc("growth_macro_score")] = 71.0
    df_s2.iloc[256:258, df_s2.columns.get_loc("macro_subscore")] = 80.0
    sig_s2 = compute_ticker_signals(df_s2, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_s2["red_confirmed"].iloc[257])

    # 4) Amber blowoff: qd >= 19% + shock macro + sc >= 74 + mkt >= 73 durante 2 días mantiene Ámbar activa
    df_amb = _base_bull()
    df_amb["qqq_dist_sma200_pct"] = np.full(n, 20.2)
    df_amb["net_liq_roc_3m_pct"] = np.full(n, -3.1)
    df_amb["growth_macro_score"] = np.full(n, 75.4)
    df_amb["market_subscore"] = np.full(n, 76.1)
    sig_amb = compute_ticker_signals(df_amb, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_amb["amber_masked"].iloc[-1])

    # 5) Aviso informativo «Rebote táctico bajo Muro de Subidas»: activo cuando hay rebote fuerte de Mercado bajo hike_wall,
    #    pero NUNCA activa green_union ni altera la señal Verde estructural
    df_hw = _base_bull()
    df_hw["price_qqq"] = np.concatenate([np.full(180, 720.0), np.linspace(720.0, 610.0, 70), np.linspace(620.0, 675.0, 10)])
    df_hw["policy_spread_bp"] = np.full(n, 67.0)
    df_hw["core_pce_yoy_pct"] = np.full(n, 3.26)
    df_hw["macro_subscore"] = np.full(n, 62.0)
    df_hw["market_subscore"] = np.concatenate([np.full(240, 45.0), np.full(12, 8.0), np.linspace(12.0, 32.0, 8)])
    df_hw["growth_macro_score"] = 0.65 * df_hw["macro_subscore"] + 0.35 * df_hw["market_subscore"]
    df_hw["growth_macro_score_unclipped"] = df_hw["growth_macro_score"]
    df_hw["vix_term_ratio"] = np.where(np.arange(n) < 252, 1.08, 0.87)
    sig_hw = compute_ticker_signals(df_hw, ticker="QQQ", config=cfg, assert_invariants=True)
    assert bool(sig_hw["hike_wall"].iloc[-1]) is True
    assert bool(sig_hw["hike_wall_rebound"].iloc[-1]) is True
    assert bool(sig_hw["green_union"].iloc[-1]) is False

    df_hw["v4_hike_wall"] = sig_hw["hike_wall"]
    df_hw["v4_hike_wall_rebound"] = sig_hw["hike_wall_rebound"]
    df_hw["v4_mkt_min15"] = sig_hw["mkt_min15"]
    df_hw["v4_mkt_min20"] = sig_hw["mkt_min20"]
    df_hw["qqq_sma15"] = sig_hw["sma15"]
    df_hw["qqq_sma200"] = sig_hw["sma200"]
    ew_off = {"active": False, "conditions_met": 0, "required": 2, "regime_gate_met": False, "conditions": []}
    radar_hw = build_tactical_radar(
        df_hw,
        df_hw.iloc[-1],
        float(df_hw["growth_macro_score"].iloc[-1]),
        {"key": "neutral", "label": "Neutral"},
        ew_off,
        False,
        [],
        cfg=cfg,
    )
    assert radar_hw["v4_gates"]["hike_wall_rebound"] is True
    assert radar_hw["hike_wall_rebound"]["active"] is True
    assert "bear-market rally" in radar_hw["hike_wall_rebound"]["caution"]



