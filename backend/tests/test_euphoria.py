"""Tests del módulo «Venta en Euforia» y de los contratos de coherencia de la Fase 1."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.config import load_weights_config
from app.data_fetcher import align_all_to_trading_calendar
from app.euphoria import LADDER, build_euphoria_frames, build_euphoria_payload
from app.indicators import compute_all_indicators
from app.insights import build_asset_allocation_biases, build_macro_quadrant
from app.scoring import compute_module_scores_and_composite
from tests.conftest import generate_synthetic_raw_data


@pytest.fixture(scope="module")
def scored_synthetic() -> pd.DataFrame:
    cfg = load_weights_config()
    market, fred = generate_synthetic_raw_data(n_days=1600, seed=42)
    aligned = align_all_to_trading_calendar(market, fred, cfg["publication_lags"])
    return compute_module_scores_and_composite(compute_all_indicators(aligned, cfg["thresholds"]), cfg)


def test_euphoria_payload_contract(scored_synthetic):
    payload = build_euphoria_payload(scored_synthetic)
    assert payload["profile"] == "conservadora"
    assert payload["core_pct"] == 55
    for key in ("as_of_date", "ladder", "macro_context", "baskets", "summary", "assets", "disclaimer"):
        assert key in payload
    assert set(payload["baskets"]) == {"mag7", "semis"}

    tickers = {a["ticker"] for a in payload["assets"]}
    assert {
        "MAG7", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "NBIS",
        "BN", "TEM", "LMND", "COIN",
        "SMH", "SOXX", "TSM", "AMD", "ASML", "MU", "MRVL",
    } == tickers
    assert {"AAPL", "MSFT", "AVGO", "OPEN"}.isdisjoint(tickers)
    nvda = next(a for a in payload["assets"] if a["ticker"] == "NVDA")
    assert set(nvda["baskets"]) == {"mag7", "semis"}
    for t in ("NBIS", "BN", "TEM", "LMND", "COIN"):
        asset = next(a for a in payload["assets"] if a["ticker"] == t)
        assert set(asset["baskets"]) == {"mag7"}

    for a in payload["assets"]:
        if a["euphoria_score"] is not None:
            assert 0.0 <= a["euphoria_score"] <= 100.0
        assert len(a["components"]) == 5
        for c in a["components"]:
            if c["score"] is not None:
                assert 0.0 <= c["score"] <= 100.0
        assert len(a["backtest"]["by_threshold"]) == 3
        assert "baseline_avg_1y_pct" in a["backtest"]
        assert "avg_1y_pct" in a["backtest"]["by_threshold"][0]
        assert a["series"], "cada activo debe incluir serie para el gráfico"
        for pt in a["series"]:
            if pt["euphoria"] is not None:
                assert 0.0 <= pt["euphoria"] <= 100.0

    # El payload debe ser JSON estricto (sin NaN/Infinity)
    json.dumps(payload, allow_nan=False)
    assert "bofa" not in json.dumps(payload, ensure_ascii=False).lower()


def test_conservative_ladder_10_15_20_and_core_55():
    sells = {lv["key"]: lv["sell_pct"] for lv in LADDER}
    assert sells == {"hold": 0, "watch": 0, "trim1": 10, "trim2": 15, "sell": 20}
    assert LADDER[-1]["cum_pct"] == 45
    assert 100 - LADDER[-1]["cum_pct"] == 55


def test_euphoria_score_has_no_lookahead():
    cfg = load_weights_config()
    market_full, fred_full = generate_synthetic_raw_data(n_days=1300, seed=123)
    cutoff = market_full["SPY"].index[900]

    market_trunc = {k: v[v.index <= cutoff].copy() for k, v in market_full.items()}
    fred_trunc = {k: v[v.index <= cutoff].copy() for k, v in fred_full.items()}
    market_shock = {}
    for k, v in market_full.items():
        s = v.copy()
        s.loc[s.index > cutoff] = s.loc[s.index > cutoff] * (4.0 if k in ("NVDA", "QQQ") else 0.25)
        market_shock[k] = s
    fred_shock = {}
    for k, v in fred_full.items():
        s = v.copy()
        s.loc[s.index > cutoff] = s.loc[s.index > cutoff] + 999.0
        fred_shock[k] = s

    def _frames(m, f):
        aligned = align_all_to_trading_calendar(m, f, cfg["publication_lags"])
        scored = compute_module_scores_and_composite(compute_all_indicators(aligned, cfg["thresholds"]), cfg)
        return build_euphoria_frames(scored)

    ctx_a, frames_a, _ = _frames(market_trunc, fred_trunc)
    ctx_b, frames_b, _ = _frames(market_shock, fred_shock)
    idx = ctx_a.index
    assert np.allclose(ctx_a["ctx"].to_numpy(float), ctx_b.loc[idx, "ctx"].to_numpy(float), atol=1e-9, equal_nan=True)
    for t, fa in frames_a.items():
        fb = frames_b[t].loc[idx]
        for col in ("euphoria", "c_extension", "c_momentum", "c_parabolic", "c_relative", "chandelier_stop"):
            assert np.allclose(fa[col].to_numpy(float), fb[col].to_numpy(float), atol=1e-9, equal_nan=True), (
                f"Look-ahead en {t}.{col}"
            )
        assert (fa["level"].fillna("na") == fb["level"].fillna("na")).all(), f"Look-ahead en nivel de {t}"


def test_macro_quadrant_exposes_confidence_frontier_drift(scored_synthetic):
    q = build_macro_quadrant(scored_synthetic, scored_synthetic.iloc[-1])
    for key in (
        "growth_axis",
        "growth_monthly_axis",
        "copper_axis",
        "inflation_axis",
        "confidence",
        "frontier",
        "drift",
        "position",
        "position_3m",
        "financial_lens",
    ):
        assert key in q
    assert q["confidence"]["key"] in ("alta", "media", "baja")
    assert -2.0 <= q["position"]["x"] <= 2.0 and -2.0 <= q["position"]["y"] <= 2.0
    assert q["financial_lens"]["status"] in ("stress", "caution", "supportive", "neutral")
    # El cuadrante debe ser coherente con el signo de los ejes
    assert q["growth_up"] == (q["growth_axis"] >= 0)
    assert q["inflation_up"] == (q["inflation_axis"] >= 0)

    # Deriva nunca debe afirmar 'se consolida' si un eje erosiona >= 0.10 hacia cero
    if q["drift"] and q["drift"]["consolidating"]:
        g_now = q["growth_axis"]
        i_now = q["inflation_axis"]
        dg = q["drift"]["growth_3m_delta"]
        di = q["drift"]["inflation_3m_delta"]
        assert not (g_now >= 0 and dg <= -0.10)
        assert not (g_now < 0 and dg >= 0.10)
        assert not (i_now >= 0 and di <= -0.10)
        assert not (i_now < 0 and di >= 0.10)


def _biases(**kw):
    base = dict(
        score_now=20.0,
        macro_sub=22.0,
        market_sub=18.0,
        quadrant={"key": "reflation", "growth_up": True},
        ew_active=False,
        credit_buy=False,
        sahm_now=0.2,
        dfii10_now=2.8,
        pce_yoy_now=3.2,
    )
    base.update(kw)
    return {b["id"]: b for b in build_asset_allocation_biases(**base)}


def test_capitulation_falling_knife_keeps_cash_and_real_yield_rule():
    b = _biases(phase_key="falling_knife", monetary_headwind=True)
    assert b["cash"]["stance"] != "infraponderar"
    assert b["cash"]["adjusted_by"]
    assert b["defensives"]["stance"] != "infraponderar"
    assert b["tech"]["stance"] == "sobreponderar"
    assert "tramo 1" in b["tech"]["rationale"]
    # Tipos reales ≥ 2,5% con Score < 40 → bonos sobreponderar (TIPS/IEF), nunca infraponderar
    assert b["bonds"]["stance"] == "sobreponderar"
    # Presupuesto estrictamente balanceado (suma 100%, delta neto 0%)
    assert sum(v["delta_pct"] for v in b.values()) == 0
    assert sum(v["target_weight_pct"] for v in b.values()) == 100

    b2 = _biases(phase_key="turning_up", monetary_headwind=False)
    assert b2["cash"]["stance"] == "infraponderar"
    assert sum(v["delta_pct"] for v in b2.values()) == 0

    b3 = _biases(score_now=55.0, phase_key="neutral_drift", dfii10_now=2.6)
    assert b3["bonds"]["stance"] != "infraponderar"
    assert sum(v["delta_pct"] for v in b3.values()) == 0


def test_v5_section1_v41_sync_hike_wall_and_copper_budget():
    from app.insights import build_tactical_radar

    # 1) Señal Verde V4.1 en Estanflación (patrón 06/01/2023): Tech DEBE ser Sobreponderar y presupuesto balanceado
    b_jan23 = _biases(
        score_now=29.5,
        macro_sub=31.4,
        market_sub=26.2,
        quadrant={"key": "stagflation", "growth_up": False},
        cap_confirmed=True,
        monetary_headwind=True,
        dfii10_now=1.5,
        pce_yoy_now=4.6,
    )
    assert b_jan23["tech"]["stance"] == "sobreponderar"
    assert b_jan23["broad_equity"]["stance"] == "sobreponderar"
    assert sum(v["delta_pct"] for v in b_jan23.values()) == 0
    assert sum(v["target_weight_pct"] for v in b_jan23.values()) == 100

    # 2) Muro de Subidas con Score >= 25 + Cobre débil (patrón 16/12/2026): pausa táctica, nunca 3 OW / 0 UW
    b_wall = _biases(
        score_now=26.7,
        macro_sub=33.7,
        market_sub=13.8,
        quadrant={"key": "reflation", "growth_up": True},
        credit_buy=True,
        hike_wall=True,
        financial_stress=True,
        copper_cooling=True,
        monetary_headwind=True,
        dfii10_now=2.77,
        pce_yoy_now=3.26,
    )
    assert b_wall["tech"]["stance"] == "neutral"
    assert b_wall["broad_equity"]["stance"] == "infraponderar"
    assert b_wall["bonds"]["stance"] == "sobreponderar"
    assert b_wall["cash"]["stance"] == "sobreponderar"
    assert sum(v["delta_pct"] for v in b_wall.values()) == 0
    assert sum(v["target_weight_pct"] for v in b_wall.values()) == 100

    # 3) Radar V5 con Muro de Subidas y caída profunda de SMH (-35%): T1 en espera, deep_buy_zone < spot
    idx = pd.bdate_range("2026-01-02", periods=60)
    df = pd.DataFrame(
        {
            "growth_macro_score": np.linspace(38.0, 26.7, 60),
            "macro_subscore": np.linspace(45.0, 33.7, 60),
            "market_subscore": np.linspace(30.0, 13.8, 60),
            "price_qqq": np.full(60, 638.94),
            "qqq_sma15": np.full(60, 644.0),
            "qqq_sma20": np.full(60, 646.3),
            "qqq_sma50": np.full(60, 681.3),
            "qqq_sma200": np.full(60, 685.7),
            "qqq_52w_high": np.full(60, 759.7),
            "qqq_dist_sma200_pct": np.full(60, -6.8),
            "price_smh": np.full(60, 432.29),
            "smh_sma20": np.full(60, 435.9),
            "smh_sma50": np.full(60, 493.6),
            "smh_sma200": np.full(60, 527.4),
            "smh_52w_high": np.full(60, 668.9),
            "price_spy": np.full(60, 696.15),
            "core_pce_yoy_pct": np.full(60, 3.26),
            "policy_spread_bp": np.full(60, 53.0),
            "hy_oas_bp": np.linspace(360.0, 391.0, 60),
            "vix_term_ratio": np.linspace(0.93, 0.97, 60),
            "vxn": np.full(60, 30.5),
            "pct_sectors_above_sma200": np.full(60, 27.0),
            "pct_sectors_above_sma20": np.full(60, 18.0),
            "sectors_above_sma20_count": np.full(60, 2.0),
            "sahm": np.full(60, -0.03),
            "capitulation_armed": np.full(60, True),
            "v4_hike_wall": np.full(60, True),
            "v4_stag_bear": np.full(60, True),
            "v4_bounce_ok": np.full(60, False),
            "v4_turn_ok": np.full(60, False),
        },
        index=idx,
    )
    radar = build_tactical_radar(
        scored=df,
        latest=df.iloc[-1],
        score_now=26.7,
        regime={"key": "miedo_estres", "label": "Miedo / Estrés", "playbook": ""},
        early_warning={"active": False, "conditions_met": 2, "required": 2},
        credit_buy=True,
        credit_triggers=["US CCC OAS 1370 pb (>1200)"],
    )
    assert radar["decision_verdict"]["action_key"] == "wait_prepare"
    assert radar["v4_gates"]["hike_wall"] is True
    assert radar["tranche_plan"]["steps"][0]["met"] is False
    assert radar["bottom_confirmation"]["met_count"] == 1
    smh_lvl = next(l for l in radar["key_levels"] if l["ticker"] == "SMH")
    assert smh_lvl["deep_buy_zone"] < smh_lvl["price"]
    assert smh_lvl["deep_buy_label"] == "−40% máx."
    assert smh_lvl["v4_trigger_price"] is not None



def test_top_signals_checklist_and_confirmation_contract(scored_synthetic):
    payload = build_euphoria_payload(scored_synthetic)
    for a in payload["assets"]:
        c = a["confirmation"]
        assert c["total"] == 6 and c["needed"] == 3
        assert len(c["signals"]) == 6
        assert c["count"] == sum(1 for s in c["signals"] if s["active"])
        # La confirmación exige ≥ 3 de las 6 señales
        assert c["confirmed"] == (c["count"] >= 3)


def test_top_risk_payload_contract_and_bounds(scored_synthetic):
    payload = build_euphoria_payload(scored_synthetic)
    tr = payload["top_risk"]
    assert tr is not None
    assert 0.0 <= tr["score"] <= 100.0
    assert tr["level"] in {"low", "moderate", "high", "critical"}
    assert tr["phase"] in {"uptrend", "correction"}
    assert abs(sum(c["weight"] for c in tr["components"]) - 1.0) < 1e-9
    counted = [c for c in tr["checklist"] if not c["informative"]]
    assert tr["total"] == len(counted) == 6
    assert tr["triggered"] == sum(1 for c in counted if c["triggered"])
    assert {"vol_complacency", "vix_curve"} <= {c["key"] for c in tr["checklist"] if c["informative"]}
    assert tr["series"] and len(tr["backtest"]["by_level"]) == 3
    assert payload["summary"]["top_risk_level"] == tr["level_label"]
    json.dumps(payload, allow_nan=False)
    assert "bofa" not in json.dumps(payload, ensure_ascii=False).lower()


def test_top_risk_has_no_lookahead():
    cfg = load_weights_config()
    market_full, fred_full = generate_synthetic_raw_data(n_days=1300, seed=77)
    cutoff = market_full["SPY"].index[900]
    market_trunc = {k: v[v.index <= cutoff].copy() for k, v in market_full.items()}
    fred_trunc = {k: v[v.index <= cutoff].copy() for k, v in fred_full.items()}
    market_shock = {}
    for k, v in market_full.items():
        s = v.copy()
        s.loc[s.index > cutoff] = s.loc[s.index > cutoff] * (0.2 if k in ("NVDA", "QQQ", "QQQE", "^VXN") else 3.0)
        market_shock[k] = s

    def _ctx(m, f):
        aligned = align_all_to_trading_calendar(m, f, cfg["publication_lags"])
        scored = compute_module_scores_and_composite(compute_all_indicators(aligned, cfg["thresholds"]), cfg)
        return build_euphoria_frames(scored)

    ctx_a, frames_a, _ = _ctx(market_trunc, fred_trunc)
    ctx_b, frames_b, _ = _ctx(market_shock, fred_full)
    idx = ctx_a.index
    for col in ("top_risk", "tr_breadth", "tr_vol", "tr_confirm", "pct_above_sma50", "tr_heat_factor", "hyg_lqd_roc_3m_pct"):
        assert np.allclose(ctx_a[col].to_numpy(float), ctx_b.loc[idx, col].to_numpy(float), atol=1e-9, equal_nan=True), (
            f"Look-ahead en {col}"
        )
    for t, fa in frames_a.items():
        fb = frames_b[t].loc[idx]
        for col in ("th_trim1", "th_trim2", "th_sell"):
            assert np.allclose(fa[col].to_numpy(float), fb[col].to_numpy(float), atol=1e-9, equal_nan=True), (
                f"Look-ahead en umbral {t}.{col}"
            )
        assert (fa["top_signals"].fillna(-1) == fb["top_signals"].fillna(-1)).all(), f"Look-ahead en señales de {t}"
        assert (fa["armed_waiting"] == fb["armed_waiting"]).all(), f"Look-ahead en armed_waiting de {t}"
        assert (fa["holding_rocket"] == fb["holding_rocket"]).all(), f"Look-ahead en holding_rocket de {t}"
        assert (fa["level"].fillna("na") == fb["level"].fillna("na")).all(), f"Look-ahead en nivel de {t}"


def test_asset_profiles_and_chandelier_series(scored_synthetic):
    payload = build_euphoria_payload(scored_synthetic)
    by_ticker = {a["ticker"]: a for a in payload["assets"]}

    for t in ("MAG7", "SMH", "SOXX"):
        assert by_ticker[t]["asset_profile"]["key"] == "basket_etf"
    for t in ("NVDA", "MU", "MRVL", "AMD", "TSLA", "NBIS", "TEM", "LMND", "COIN"):
        assert by_ticker[t]["asset_profile"]["key"] == "high_beta"
    for t in ("GOOGL", "AMZN", "META", "TSM", "ASML", "BN"):
        assert by_ticker[t]["asset_profile"]["key"] == "large_cap"

    for a in payload["assets"]:
        th = a["asset_profile"]["thresholds"]
        assert th["watch"] < th["trim1"] < th["trim2"] < th["sell"] <= 97.0
        assert "chandelier_stop" in a["series"][-1]
        cmp = a["strategy_comparison"]
        assert cmp is not None and "after_tax_es" not in cmp


def test_armed_sell_window_and_rocket_hook_logic():
    from app.euphoria import classify_levels

    idx = pd.date_range("2025-01-01", periods=55, freq="B")
    # Sube en cohete sin grietas (0..4), toca pico 94 en t=5 (queda armada), enfría a 72 en t=15 con confirm=True -> sell
    e_vals = np.full(len(idx), 55.0)
    e_vals[1] = 76.0
    e_vals[2] = 79.0
    e_vals[3] = 82.0  # cohete vertical sin grietas (0 señales, sin caída desde pico)
    e_vals[4] = 78.5  # primera caída de 3.5 pts desde pico 82 -> habilita trim1
    e_vals[5] = 94.0  # cruza th_sell=90 sin confirmación -> queda armada (trim2)
    e_vals[15] = 72.0  # dentro de ventana de 30 sesiones, ya enfriado -> si confirm=True debe disparar sell
    e_vals[45] = 68.0  # 40 sesiones tras el pico (>30) -> ventana expirada, no dispara sell

    e = pd.Series(e_vals, index=idx)
    dist = pd.Series(30.0, index=idx)
    ext = pd.Series(92.0, index=idx)
    confirm = pd.Series(False, index=idx)
    confirm.iloc[15] = True
    confirm.iloc[45] = True
    gate = pd.Series(False, index=idx)
    sigs = pd.Series(0, index=idx)
    sigs.iloc[15] = 3
    sigs.iloc[45] = 3

    lvl, armed_w, hold_r = classify_levels(e, dist, ext, confirm, gate, top_signals=sigs)

    # En t=3 sube vertical sin grietas -> diferido en watch con holding_rocket=True
    assert bool(hold_r.iloc[3]) is True
    assert lvl.iloc[3] == "watch"
    # En t=4 pierde 3.5 pts desde el pico -> ejecuta trim1
    assert lvl.iloc[4] == "trim1"
    # En t=5 toca 94 sin confirm -> trim2 y armed_waiting=True
    assert lvl.iloc[5] == "trim2"
    assert bool(armed_w.iloc[5]) is True
    # En t=15 (10 sesiones tras el pico 94) llega confirm >= 3/6 con score 72 -> dispara Venta táctica ('sell')
    assert lvl.iloc[15] == "sell"
    assert bool(armed_w.iloc[15]) is False
    # En t=45 (40 sesiones tras el pico > 30) la ventana armada ya expiró -> no vende
    assert lvl.iloc[45] != "sell"


def test_top_risk_macro_brakes_and_real_tops_backtest(scored_synthetic):
    payload = build_euphoria_payload(scored_synthetic)
    tr = payload["top_risk"]
    assert tr is not None
    # Las 6 señales principales que puntúan no cambian
    assert tr["total"] == 6
    brakes = [c for c in tr["checklist"] if c.get("group") == "macro_brake"]
    assert len(brakes) == 4
    assert all(c["informative"] is True for c in brakes)
    assert {c["key"] for c in brakes} == {"credit_brake", "rates_brake", "liquidity_brake", "capex_cycle_brake"}
    assert tr["macro_brakes_total"] == 4
    assert 0 <= tr["macro_brakes_active"] <= 4

    rt = tr["real_tops_backtest"]
    assert rt["reference"] == "QQQ"
    assert rt["min_drawdown_pct"] == -12.0
    assert isinstance(rt["peaks"], list)
    for k in ("total_peaks", "detected_peaks", "warning_episodes", "true_warnings", "false_alarms"):
        assert k in rt["summary"]


def test_goldilocks_trap_canaries_and_top_confirmation():
    from app.insights import build_tactical_radar

    # 1) Sesgo Tech nunca debe ser 'sobreponderar' cuando hay Trampa Goldilocks
    b_trap_2 = _biases(
        score_now=58.0,
        macro_sub=48.0,
        market_sub=82.0,
        quadrant={"key": "goldilocks", "growth_up": True},
        goldilocks_trap=True,
        top_canaries_count=2,
    )
    assert b_trap_2["tech"]["stance"] == "neutral"
    assert b_trap_2["tech"]["adjusted_by"] == "Trampa Goldilocks"
    assert b_trap_2["cash"]["stance"] == "sobreponderar"

    b_trap_3 = _biases(
        score_now=64.0,
        macro_sub=54.0,
        market_sub=88.0,
        quadrant={"key": "goldilocks", "growth_up": True},
        goldilocks_trap=True,
        top_canaries_count=3,
    )
    assert b_trap_3["tech"]["stance"] == "infraponderar"
    assert b_trap_3["tech"]["adjusted_by"] == "Trampa Goldilocks"

    # 2) Radar táctico detecta Trampa Goldilocks + 5 Canarios + Confirmación de Giro de Techo (4 checks)
    idx = pd.bdate_range("2026-01-02", periods=30)
    scored = pd.DataFrame(
        {
            "growth_macro_score": np.linspace(64.0, 69.0, 30),
            "macro_subscore": np.full(30, 59.5),
            "market_subscore": np.full(30, 91.2),
            "qqq_dist_sma200_pct": np.full(30, 16.5),
            "price_qqq": np.full(30, 510.0),
            "qqq_sma20": np.full(30, 518.0),  # QQQ < SMA20
            "qqq_sma50": np.full(30, 495.0),
            "qqq_sma200": np.full(30, 438.0),
            "qqq_52w_high": np.full(30, 525.0),
            "price_smh": np.full(30, 260.0),
            "smh_sma20": np.full(30, 268.0),
            "smh_sma50": np.full(30, 252.0),
            "smh_sma200": np.full(30, 210.0),
            "smh_52w_high": np.full(30, 280.0),
            "qqq_near_3m_high": np.full(30, True),
            "smh_qqq_ratio": np.full(30, 0.50),
            "smh_qqq_sma50": np.full(30, 0.53),
            "smh_qqq_roc_1m_pct": np.full(30, -4.5),  # Canario 1: semis
            "ccc_vs_20d_min_bp": np.full(30, 55.0),   # Canario 2: crédito CCC
            "hy_vs_20d_min_bp": np.full(30, 22.0),
            "hyg_lqd_roc_1m_pct": np.full(30, -1.8),
            "hy_oas_bp": np.full(30, 320.0),
            "vxn": np.full(30, 21.0),
            "vxn_jump_20d_pct": np.full(30, 24.0),    # Canario 3: VXN despertando
            "vix_term_ratio": np.full(30, 0.94),
            "vix_term_5d_chg": np.full(30, 0.06),
            "breadth_bearish_divergence": np.full(30, True),  # Canario 4: amplitud
            "pct_sectors_above_sma20": np.full(30, 36.0),
            "sectors_above_sma20_count": np.full(30, 4.0),
            "pct_sectors_above_sma200": np.full(30, 72.0),
            "dfii10_max_shock_bp": np.full(30, 38.0),         # Canario 5: tipos reales
            "net_liq_roc_3m_pct": np.full(30, -2.5),
            "sahm": np.full(30, 0.15),
        },
        index=idx,
    )
    radar = build_tactical_radar(
        scored=scored,
        latest=scored.iloc[-1],
        score_now=69.0,
        regime={"key": "calentamiento", "label": "Calentamiento", "playbook": ""},
        early_warning={"active": False, "conditions_met": 3, "required": 3},
        credit_buy=False,
        credit_triggers=[],
    )
    assert radar["goldilocks_trap"]["active"] is True
    assert radar["goldilocks_trap"]["severity"] == "high"
    assert radar["top_canaries"]["relevant"] is True
    assert radar["top_canaries"]["total"] == 5
    assert radar["top_canaries"]["active_count"] == 5
    assert radar["top_confirmation"]["relevant"] is True
    assert radar["top_confirmation"]["total"] == 4
    assert radar["top_confirmation"]["met_count"] == 4
    assert radar["tranche_plan"]["mode"] == "sell"


def test_recovery_immunity_sma20_rocket_and_dual_rebuy():
    from app.euphoria import _simulate_ladder_curve, classify_levels

    idx = pd.bdate_range("2026-01-02", periods=10)
    e = pd.Series([80.0, 95.0, 95.0, 95.0, 88.0, 15.0, 15.0, 50.0, 50.0, 50.0], index=idx)
    dist = pd.Series([30.0, 40.0, 40.0, 35.0, 28.0, -15.0, -15.0, 5.0, 5.0, 5.0], index=idx)
    ext = pd.Series([92.0, 96.0, 96.0, 94.0, 90.0, 5.0, 5.0, 50.0, 50.0, 50.0], index=idx)
    confirm = pd.Series(False, index=idx)
    gate = pd.Series(False, index=idx)
    sigs = pd.Series(0.0, index=idx)
    trend_intact = pd.Series([True, True, True, False, False, False, False, True, True, True], index=idx)
    rec_wave = pd.Series([False, False, True, False, False, False, False, False, False, False], index=idx)
    rebuy_r = pd.Series([False, False, False, False, False, False, True, False, False, False], index=idx)

    lvl, _, hold_r = classify_levels(
        e,
        dist,
        ext,
        confirm,
        gate,
        top_signals=sigs,
        trend_intact_above_sma20=trend_intact,
        in_recovery_wave=rec_wave,
        rebuy_ready=rebuy_r,
    )
    # En t=1 con e=95 >= th_sell pero precio limpio sobre SMA20>SMA50 (trend_intact=True) -> sigue protegido en watch
    assert lvl.iloc[1] == "watch" and bool(hold_r.iloc[1]) is True
    # En t=2 en primera onda post-suelo (rec_wave=True) -> protegido en watch
    assert lvl.iloc[2] == "watch" and bool(hold_r.iloc[2]) is True
    # En t=4 pierde SMA20 y cae 7 pts desde pico 95 -> ejecuta trim2
    assert lvl.iloc[4] == "trim2"
    # En t=5 e=15 bajo SMA200 pero aún cayendo (rebuy_ready=False) -> hold; en t=6 estabiliza -> rebuy
    assert lvl.iloc[5] == "hold"
    assert lvl.iloc[6] == "rebuy"

    # Simulación de escalera: NO recompra en el primer cruce bajista de SMA200 (t=2) mientras sigue bajo SMA20,
    # y SÍ recompra cuando el lavado profundo gira sobre SMA20 (t=5)
    p = np.array([100.0, 100.0, 78.0, 65.0, 55.0, 60.0, 72.0])
    s200 = np.array([80.0, 80.0, 80.0, 80.0, 80.0, 80.0, 80.0])
    s50 = np.array([90.0, 90.0, 85.0, 75.0, 65.0, 62.0, 65.0])
    s20 = np.array([95.0, 95.0, 84.0, 72.0, 60.0, 58.0, 63.0])
    ev = np.array([92.0, 80.0, 35.0, 20.0, 14.0, 18.0, 45.0])
    lv = np.array(["sell", "hold", "hold", "hold", "hold", "hold", "hold"], dtype=object)
    mv = np.full(len(p), 40.0)
    rf = np.zeros(len(p))
    eq, trades = _simulate_ladder_curve(p, s200, s50, ev, lv, mv, rf, s20=s20)
    # 3 tramos vendidos en t=1 (a 100.0) + 1 recompra en t=6 (a 72.0, tras cerrar 60 > s20=58 con e=18<=24) = 4 trades, equity final > Buy&Hold (72.0)
    assert trades == 4
    assert eq[-1] > p[-1]


def test_series_points_zero_dropped_signals_and_backtest_causality():
    """C8: _series_points retiene todos los días activos; C9: backtest_thresholds usa umbrales PiT y entrada causal t+1."""
    from app.euphoria import _series_points, backtest_thresholds

    n = 360
    idx = pd.date_range("2024-01-02", periods=n, freq="B")
    # Precios: subida lineal hasta 260, caída t=260..320 (para verificar t+1 en episodio de venta en t=200)
    prices = np.full(n, 100.0)
    prices[201] = 200.0  # t+1 respecto a señal en t=200
    prices[201 + 63] = 170.0  # -15.0% exacto desde p[201] (en t=200 p[200]=100 daría +70% erróneo sin t+1)
    prices[201 + 126] = 180.0  # -10.0% desde p[201]

    e = np.full(n, 50.0)
    th1 = np.full(n, 75.0)
    th2 = np.full(n, 85.0)
    th3 = np.full(n, 90.0)
    lvl = np.full(n, "hold", dtype=object)

    # Señales activas en índices no múltiplos de 5 para verificar C8 (step=5)
    e[200] = 80.0
    lvl[13] = "trim1"
    lvl[14] = "trim2"
    lvl[17] = "sell"
    lvl[19] = "rebuy"

    frame = pd.DataFrame(
        {
            "price": prices,
            "sma200": np.full(n, 95.0),
            "chandelier_stop": np.full(n, 92.0),
            "euphoria": e,
            "th_trim1": th1,
            "th_trim2": th2,
            "th_sell": th3,
            "level": lvl,
        },
        index=idx,
    )

    pts = _series_points(frame, years=2, step=5)
    pt_dates = {p["date"] for p in pts}
    for sig_i in (13, 14, 17, 19):
        assert idx[sig_i].strftime("%Y-%m-%d") in pt_dates

    bt_base = backtest_thresholds(frame, years=2)
    r1_base = bt_base["by_threshold"][0]
    assert r1_base["episodes"] == 1
    assert r1_base["avg_3m_pct"] == pytest.approx(-15.0, abs=0.2)

    # Cambiar el umbral futuro en el último día NO debe reescribir episodios pasados (invarianza causal PiT C9)
    frame_shifted = frame.copy()
    frame_shifted.iloc[-1, frame_shifted.columns.get_loc("th_trim1")] = 84.0
    bt_shifted = backtest_thresholds(frame_shifted, years=2)
    assert bt_shifted["by_threshold"][0]["episodes"] == 1
    assert bt_shifted["by_threshold"][0]["avg_3m_pct"] == pytest.approx(-15.0, abs=0.2)
    assert bt_shifted["by_threshold"][0]["threshold"] == 84


def test_bottom_confirmation_parity_2026_12_18_scenario():
    """Paridad 1:1 de Puertas de Confirmación en escenario tipo 2026-12-18 (Score 46.2 >= 42, Hike Wall, CCC watch)."""
    from app.insights import build_tactical_radar

    idx = pd.bdate_range("2026-09-25", periods=60)
    scores = np.full(60, 46.2)
    scores[-15] = 24.5  # mínimo dentro de la ventana de 25d y 15d
    mkt = np.full(60, 33.0)
    mkt[-12] = 13.8     # mínimo de pánico en 20d
    vxn = np.full(60, 24.0)
    vxn[-12] = 38.5     # pico >= 32 en 20d

    df = pd.DataFrame(
        {
            "growth_macro_score": scores,
            "macro_subscore": np.full(60, 53.3),
            "market_subscore": mkt,
            "price_qqq": np.full(60, 678.0),
            "qqq_sma10": np.full(60, 660.0),
            "qqq_sma15": np.full(60, 652.0),
            "qqq_sma20": np.full(60, 648.0),
            "qqq_sma50": np.full(60, 662.0),
            "qqq_sma200": np.full(60, 686.0),
            "qqq_52w_high": np.full(60, 725.0),
            "qqq_dist_sma200_pct": np.full(60, -1.2),
            "price_smh": np.full(60, 432.0),
            "smh_sma20": np.full(60, 425.0),
            "smh_sma50": np.full(60, 445.0),
            "smh_sma200": np.full(60, 460.0),
            "smh_52w_high": np.full(60, 510.0),
            "price_spy": np.full(60, 696.0),
            "core_pce_yoy_pct": np.full(60, 3.26),
            "policy_spread_bp": np.full(60, 67.0),
            "hy_oas_bp": np.full(60, 371.0),
            "vix_term_ratio": np.full(60, 0.90),
            "vxn": vxn,
            "pct_sectors_above_sma200": np.full(60, 45.0),
            "pct_sectors_above_sma20": np.full(60, 55.0),
            "sectors_above_sma20_count": np.full(60, 6.0),
            "sahm": np.full(60, -0.03),
            "capitulation_armed": np.full(60, True),
            "v4_hike_wall": np.full(60, True),
            "v4_stag_bear": np.full(60, True),
            "v4_bounce_ok": np.full(60, True),
            "v4_turn_ok": np.full(60, True),
            "v4_fresh_pullback_ok": np.full(60, True),
            "v4_cap_score_window_ok": np.full(60, False),
            "v4_sc_min_arm": np.full(60, 24.5),
            "v4_mkt_min20": np.full(60, 13.8),
            "v4_vxn_max20": np.full(60, 38.5),
        },
        index=idx,
    )

    radar = build_tactical_radar(
        scored=df,
        latest=df.iloc[-1],
        score_now=46.2,
        regime={"key": "neutral", "label": "Neutral", "playbook": ""},
        early_warning={"active": False, "conditions_met": 0, "required": 2},
        credit_buy=False,
        credit_triggers=[],
        credit_alert_tier="watch",
        credit_watch_triggers=["US CCC OAS 1354 pb (>1200)"],
    )

    bc = radar["bottom_confirmation"]
    assert len(bc["checks"]) == 4
    checks = {c["id"]: c for c in bc["checks"]}

    assert checks["b_armed"]["met"] is True
    assert "24.5" in checks["b_armed"]["reading"]
    assert "13.8" in checks["b_armed"]["reading"]
    assert "Ventana:" in checks["b_armed"]["reading"]

    assert checks["b_macro_gate"]["met"] is False

    assert checks["b_bounce"]["met"] is False
    assert "≥+2.5" in checks["b_bounce"]["reading"]
    assert "≥+2)" not in checks["b_bounce"]["reading"]
    assert "Fuera de ventana" in checks["b_bounce"]["reading"]

    assert checks["b_price_vol"]["met"] is True

    assert bc["met_count"] == 2
    assert radar["v4_gates"]["score_window_ok"] is False
    assert radar["monetary_headwind"]["active"] is True

    next_trig = radar["decision_verdict"]["next_trigger"]
    assert "QQQ > SMA20" not in next_trig
    assert "<42" in next_trig

    prox = radar["proximity"]
    assert prox["credit_triggers"] == []
    assert prox["credit_alert_tier"] == "watch"
    assert prox["credit_watch_triggers"] == ["US CCC OAS 1354 pb (>1200)"]


def test_enrich_modules_freshness_metadata():
    """enrich_modules_with_deltas_and_freshness usa fechas nativas, sin '(OAS informativo)' ni 'bofa'."""
    from app.insights import enrich_modules_with_deltas_and_freshness

    idx = pd.bdate_range("2026-10-01", periods=30)
    scored = pd.DataFrame(
        {
            "score_economic_growth": np.linspace(50.0, 55.0, 30),
            "score_price_of_risk": np.linspace(45.0, 62.0, 30),
            "cfnai": np.full(30, -0.10),
            "core_pce_yoy_pct": np.full(30, 3.10),
        },
        index=idx,
    )
    modules = [
        {"id": "economic_growth", "number": 3, "title": "Crecimiento", "category": "macro", "weight": 0.13, "score": 55.0},
        {"id": "price_of_risk", "number": 5, "title": "Crédito", "category": "macro", "weight": 0.13, "score": 62.0},
    ]
    metadata = {
        "series_freshness": {
            "WEI": {"source": "fred", "max_date": "2026-12-12", "min_date": "2008-01-05"},
            "INDPRO": {"source": "fred", "max_date": "2026-11-01", "min_date": "2004-01-01"},
            "CFNAIMA3": {"source": "fred", "max_date": "2026-10-01", "min_date": "2004-01-01"},
            "BAMLH0A0HYM2": {"source": "fred", "max_date": "2026-12-17", "min_date": "2023-12-19"},
            "STLFSI4": {"source": "fred", "max_date": "2026-12-11", "min_date": "2004-01-02"},
            "DRTSCILM": {"source": "fred", "max_date": "2026-10-01", "min_date": "2004-01-01"},
        }
    }
    enrich_modules_with_deltas_and_freshness(scored, modules, "2026-12-18", metadata=metadata)

    m3_fresh = modules[0]["freshness"]
    assert "WEI 12/12" in m3_fresh["observation_period"]
    assert "INDPRO Nov" in m3_fresh["observation_period"]
    assert "CFNAI Oct" in m3_fresh["observation_period"]
    assert m3_fresh["lag_days"] is not None

    m5_fresh = modules[1]["freshness"]
    assert "OAS 17/12 (T-1)" in m5_fresh["observation_period"]
    assert "FSI 11/12" in m5_fresh["observation_period"]
    assert "SLOOS Q4" in m5_fresh["observation_period"]
    assert "(OAS informativo)" not in m5_fresh["lag_note"]
    assert "bofa" not in json.dumps(modules, ensure_ascii=False).lower()

