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
    assert {"MAG7", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "SMH", "SOXX", "TSM", "AMD", "ASML", "MU", "MRVL"} == tickers
    assert {"AAPL", "MSFT", "AVGO"}.isdisjoint(tickers)
    nvda = next(a for a in payload["assets"] if a["ticker"] == "NVDA")
    assert set(nvda["baskets"]) == {"mag7", "semis"}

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
    for key in ("growth_axis", "inflation_axis", "confidence", "frontier", "drift", "position"):
        assert key in q
    assert q["confidence"]["key"] in ("alta", "media", "baja")
    assert -2.0 <= q["position"]["x"] <= 2.0 and -2.0 <= q["position"]["y"] <= 2.0
    # El cuadrante debe ser coherente con el signo de los ejes
    assert q["growth_up"] == (q["growth_axis"] >= 0)
    assert q["inflation_up"] == (q["inflation_axis"] >= 0)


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

    b2 = _biases(phase_key="turning_up", monetary_headwind=False)
    assert b2["cash"]["stance"] == "infraponderar"

    b3 = _biases(score_now=55.0, phase_key="neutral_drift", dfii10_now=2.6)
    assert b3["bonds"]["stance"] != "infraponderar"
