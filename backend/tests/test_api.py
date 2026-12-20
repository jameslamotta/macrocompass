"""Tests de contrato HTTP para los endpoints de FastAPI (MacroCompass V2)."""

from __future__ import annotations

import json
import re

from fastapi.testclient import TestClient

from app import main as app_main
from app.config import load_weights_config
from app.indicators import compute_all_indicators
from app.scoring import MODULE_SENTIMENT_EXPLANATIONS, compute_module_scores_and_composite

_EXPECTED_MODULE_IDS = (
    "liquidity",
    "real_rates",
    "economic_growth",
    "inflation",
    "price_of_risk",
    "tech_extension",
    "market_breadth",
    "volatility",
    "cyclicals_defensives",
)
_FORBIDDEN_BRAND_RE = re.compile(r"\b(bofa|boa|bank\s+of\s+america)\b", re.IGNORECASE)
_FORBIDDEN_JARGON_RE = re.compile(r"\b(v2|v4(?:\.1)?|v5|expz|propuesta\s+a)\b", re.IGNORECASE)


def test_module_sentiment_explanations_completeness_and_safety():
    """Todos los 9 módulos tienen explicación de sentimiento sin marcas prohibidas ni jerga interna."""
    assert set(MODULE_SENTIMENT_EXPLANATIONS.keys()) == set(_EXPECTED_MODULE_IDS)
    for mod_id in _EXPECTED_MODULE_IDS:
        entry = MODULE_SENTIMENT_EXPLANATIONS[mod_id]
        assert set(entry.keys()) == {"why_it_matters", "fear_signal", "greed_signal"}
        for field, text in entry.items():
            assert isinstance(text, str) and len(text.strip()) >= 20, f"{mod_id}.{field} demasiado corto"
            assert not _FORBIDDEN_BRAND_RE.search(text), f"Marca prohibida en {mod_id}.{field}: {text}"
            assert not _FORBIDDEN_JARGON_RE.search(text), f"Jerga interna en {mod_id}.{field}: {text}"


def test_fastapi_endpoints_with_synthetic_data(synthetic_aligned_df, monkeypatch):
    cfg = load_weights_config()
    ind = compute_all_indicators(synthetic_aligned_df, cfg["thresholds"])
    scored = compute_module_scores_and_composite(ind, cfg)
    fake_meta = {
        "fred_source_mode": "fred_csv_fallback",
        "last_fetched_utc": "2026-12-04T00:00:00+00:00",
        "as_of_date": scored.index[-1].strftime("%Y-%m-%d"),
        "credit_history": {
            "hy_min_date": "2023-12-05",
            "bbb_min_date": "2023-12-05",
            "span_years": 3,
            "is_limited_csv_window": True,
        },
        "refresh_errors": [],
    }

    monkeypatch.setattr(app_main._cache, "get_scored", lambda force_refresh=False: (scored, fake_meta))

    client = TestClient(app_main.app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    health = r_health.json()
    assert health["status"] == "ok"
    assert len(health["weights"]) == 9

    r_eu = client.get("/api/euphoria")
    assert r_eu.status_code == 200
    eu = r_eu.json()
    assert eu["profile"] == "conservadora"
    assert len(eu["assets"]) >= 10
    assert "bofa" not in r_eu.text.lower()

    r_dash = client.get("/api/dashboard")
    assert r_dash.status_code == 200
    dash = r_dash.json()
    # Serialización JSON estricta sin NaN/Infinity y UTF-8 limpio
    serialized = json.dumps(dash, allow_nan=False, ensure_ascii=False)
    assert serialized

    assert len(dash["modules"]) == 9
    assert {m["id"] for m in dash["modules"]} == set(_EXPECTED_MODULE_IDS)
    macro_mods = [m for m in dash["modules"] if m["category"] == "macro"]
    market_mods = [m for m in dash["modules"] if m["category"] == "market"]
    assert len(macro_mods) == 5
    assert len(market_mods) == 4
    assert all("sentiment" in m and "pillar_3p" in m and "pillar_label" in m for m in dash["modules"])
    assert all("section_analysis" in m and m["section_analysis"]["paragraph"] for m in dash["modules"])
    assert all(m["category_label"] == "Mercado & Posicionamiento" for m in market_mods)
    for mod in dash["modules"]:
        expl = mod.get("sentiment_explanation")
        assert isinstance(expl, dict), f"Falta sentiment_explanation en {mod['id']}"
        for field in ("why_it_matters", "fear_signal", "greed_signal"):
            val = expl.get(field)
            assert isinstance(val, str) and len(val.strip()) >= 20, f"Campo inválido {mod['id']}.{field}"
            assert not _FORBIDDEN_BRAND_RE.search(val), f"Marca prohibida en {mod['id']}.sentiment_explanation.{field}"
            assert not _FORBIDDEN_JARGON_RE.search(val), f"Jerga interna en {mod['id']}.sentiment_explanation.{field}"
        if mod["id"] == "market_breadth":
            assert "bofa" in mod["title"].lower()
            assert "bofa" not in str(mod["category_label"]).lower()
        else:
            for field in ("title", "subtitle", "category_label", "interpretation"):
                assert "bofa" not in str(mod[field]).lower()

    summary = dash["summary"]
    assert 0.0 <= summary["growth_macro_score"] <= 100.0
    assert 0.0 <= summary["bofa_scale_0_10"] <= 10.0
    assert 0.0 <= summary["macro_subscore"] <= 100.0
    assert 0.0 <= summary["market_subscore"] <= 100.0
    assert summary["macro_weight_pct"] == 65
    assert summary["market_weight_pct"] == 35
    assert summary["active_signal_state"]["signal"] in ("red", "amber", "green", "none")
    assert len(summary["early_warning_tech"]["conditions"]) == 4
    assert summary["zone_thresholds"]["capitulation_max"] == 25.0
    assert summary["zone_thresholds"]["euphoria_min"] == 76.0
    assert len(summary["daily_briefing"]["paragraphs"]) == 2
    assert len(summary["daily_briefing"]["context_pills"]) == 4
    assert "bofa" not in summary["daily_briefing"]["headline"].lower()
    assert all("bofa" not in p.lower() for p in summary["daily_briefing"]["paragraphs"])

    # Bloque 1: Cuadrante macro 3D (con Cobre), sesgos balanceados, radar táctico V5 y motores 1M
    assert summary["macro_quadrant"]["key"] in ("goldilocks", "reflation", "stagflation", "disinflation")
    assert "financial_lens" in summary["macro_quadrant"]
    assert "copper_axis" in summary["macro_quadrant"]
    assert len(summary["asset_allocation_biases"]) == 5
    assert sum(b["delta_pct"] for b in summary["asset_allocation_biases"]) == 0
    assert sum(b["target_weight_pct"] for b in summary["asset_allocation_biases"]) == 100
    assert summary["tactical_radar"]["consecutive_days_in_regime"] >= 1
    assert summary["tactical_radar"]["decision_verdict"]["action_label"]
    assert "hike_wall" in summary["tactical_radar"]["v4_gates"]
    assert len(summary["tactical_radar"]["tranche_plan"]["steps"]) >= 3
    assert len(summary["tactical_radar"]["bottom_confirmation"]["checks"]) == 4
    assert len(summary["tactical_radar"]["top_confirmation"]["checks"]) == 4
    assert len(summary["tactical_radar"]["top_canaries"]["items"]) == 5
    assert "active" in summary["tactical_radar"]["goldilocks_trap"]
    assert len(summary["tactical_radar"]["key_levels"]) == 3
    assert all(lv["deep_buy_zone"] < lv["price"] for lv in summary["tactical_radar"]["key_levels"] if lv["deep_buy_zone"] is not None)
    assert summary["tactical_radar"]["equity_exposure_guide"]["band"]
    assert len(summary["daily_briefing"]["tactical_brief"]) == 3
    assert "rising" in summary["top_movers_1m"] and "falling" in summary["top_movers_1m"]
    assert all(
        "freshness" in m and "weighted_contribution" in m and "expz_contribution" in m
        for m in dash["modules"]
    )

    # Bloque 2: Contexto global diario (Cobre/Oro, Dólar UUP y ref. EUR/USD)
    assert summary["global_context"] is not None
    assert summary["global_context"]["kpis"]["uup_price"] is not None
    assert summary["global_context"]["kpis"]["eurusd_price"] is not None
    assert summary["global_context"]["eurusd_signal"] is not None
    assert summary["global_context"]["kpis"]["copper_gold_ratio"] is not None
    assert summary["global_context"]["kpis"]["copper_gold_dist_sma200_pct"] is not None
    assert summary["global_context"]["kpis"]["cper_roc_3m_pct"] is not None
    assert summary["global_context"]["kpis"]["gld_roc_3m_pct"] is not None
    assert summary["global_context"]["copper_gold_signal"]["driver_label"]
    assert summary["global_context"]["copper_gold_signal"]["action_note"]
    assert len(summary["global_context"]["series"]) > 50

    for ticker in ("QQQ", "SMH", "SPY"):
        r_bt = client.get(f"/api/backtest?ticker={ticker}&years=5")
        assert r_bt.status_code == 200
        bt = r_bt.json()
        assert bt["ticker"] == ticker
        assert bt["macro_weight_pct"] == 65
        assert bt["market_weight_pct"] == 35
        assert bt["signal_reference_ticker"] == ("SPY" if ticker == "SPY" else "QQQ")
        assert bt["thresholds"]["capitulation_max"] == 25.0
        assert bt["thresholds"]["euphoria_min"] == 76.0
        assert len(bt["series"]) > 50
        assert "macro_score" in bt["series"][-1]
        assert "market_score" in bt["series"][-1]
        assert "amber_marker" in bt["series"][-1]
        assert "dir_hit_3m_pct" in bt["stats"]["red_zone"]
        assert "hit_rate_6m_pct" in bt["stats"]["baseline"]
        assert "avg_max_dd_3m_pct" in bt["stats"]["baseline"]
        assert {"3M", "6M", "1A", "2A", "5A", "Todo"}.issubset(bt["window_stats"].keys())
        assert isinstance(bt["episodes"], list)
