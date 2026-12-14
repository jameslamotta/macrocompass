"""Tests de contrato HTTP para los endpoints de FastAPI (MacroCompass V2)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import main as app_main
from app.config import load_weights_config
from app.indicators import compute_all_indicators
from app.scoring import compute_module_scores_and_composite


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

    r_dash = client.get("/api/dashboard")
    assert r_dash.status_code == 200
    dash = r_dash.json()
    assert len(dash["modules"]) == 9
    macro_mods = [m for m in dash["modules"] if m["category"] == "macro"]
    market_mods = [m for m in dash["modules"] if m["category"] == "market"]
    assert len(macro_mods) == 5
    assert len(market_mods) == 4
    assert all("sentiment" in m and "pillar_3p" in m and "pillar_label" in m for m in dash["modules"])
    assert all("section_analysis" in m and m["section_analysis"]["paragraph"] for m in dash["modules"])
    assert all(m["category_label"] == "Mercado & Posicionamiento" for m in market_mods)
    for mod in dash["modules"]:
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
    assert summary["macro_weight_pct"] == 70
    assert summary["market_weight_pct"] == 30
    assert len(summary["early_warning_tech"]["conditions"]) == 4
    assert summary["zone_thresholds"]["capitulation_max"] == 25.0
    assert summary["zone_thresholds"]["euphoria_min"] == 76.0
    assert len(summary["daily_briefing"]["paragraphs"]) == 2
    assert len(summary["daily_briefing"]["context_pills"]) == 4
    assert "bofa" not in summary["daily_briefing"]["headline"].lower()
    assert all("bofa" not in p.lower() for p in summary["daily_briefing"]["paragraphs"])

    for ticker in ("QQQ", "SMH", "SPY"):
        r_bt = client.get(f"/api/backtest?ticker={ticker}&years=5")
        assert r_bt.status_code == 200
        bt = r_bt.json()
        assert bt["ticker"] == ticker
        assert bt["thresholds"]["capitulation_max"] == 25.0
        assert bt["thresholds"]["euphoria_min"] == 76.0
        assert len(bt["series"]) > 50
        assert "macro_score" in bt["series"][-1]
        assert "market_score" in bt["series"][-1]
        assert "amber_marker" in bt["series"][-1]
