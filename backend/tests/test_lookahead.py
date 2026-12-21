"""Pruebas estrictas de ausencia de look-ahead bias (causalidad e invarianza por truncado V2)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.config import load_weights_config
from app.data_fetcher import align_all_to_trading_calendar, align_series_to_calendar
from app.indicators import compute_all_indicators
from app.scoring import compute_module_scores_and_composite
from tests.conftest import generate_synthetic_raw_data


def test_publication_lags_prevent_future_leakage():
    """Verifica retardos causales en series semanales, mensuales y trimestrales (WALCL, SAHM, CFNAI, PCE, SLOOS, ICSA, STLFSI4)."""
    calendar = pd.bdate_range("2024-01-02", "2024-06-28")

    # WALCL semanal (+1 día hábil)
    walcl = pd.Series(
        [7_000_000.0, 7_500_000.0],
        index=pd.to_datetime(["2024-01-31", "2024-02-07"]),
        name="WALCL",
    )
    aligned_walcl = align_series_to_calendar(
        walcl, calendar, lag_spec={"unit": "business_days", "lag": 1}
    )
    assert aligned_walcl.loc[pd.Timestamp("2024-02-07")] == 7_000_000.0
    assert aligned_walcl.loc[pd.Timestamp("2024-02-08")] == 7_500_000.0

    # SAHMREALTIME mensual (+35 días naturales)
    sahm = pd.Series(
        [0.10, 0.60],
        index=pd.to_datetime(["2024-02-01", "2024-03-01"]),
        name="SAHMREALTIME",
    )
    aligned_sahm = align_series_to_calendar(
        sahm, calendar, lag_spec={"unit": "calendar_days", "lag": 35}
    )
    assert aligned_sahm.loc[pd.Timestamp("2024-04-04")] == 0.10
    assert aligned_sahm.loc[pd.Timestamp("2024-04-05")] == 0.60

    # PCEPILFE mensual (+58 días naturales: 2024-03-01 -> 2024-04-28, primer hábil 2024-04-29)
    pce = pd.Series(
        [120.0, 125.0],
        index=pd.to_datetime(["2024-02-01", "2024-03-01"]),
        name="PCEPILFE",
    )
    aligned_pce = align_series_to_calendar(
        pce, calendar, lag_spec={"unit": "calendar_days", "lag": 58}
    )
    assert aligned_pce.loc[pd.Timestamp("2024-04-26")] == 120.0
    assert aligned_pce.loc[pd.Timestamp("2024-04-29")] == 125.0

    # CFNAIMA3 mensual (+55 días naturales: 2024-03-01 -> 2024-04-25)
    cfnai = pd.Series(
        [0.10, -0.85],
        index=pd.to_datetime(["2024-02-01", "2024-03-01"]),
        name="CFNAIMA3",
    )
    aligned_cfnai = align_series_to_calendar(
        cfnai, calendar, lag_spec={"unit": "calendar_days", "lag": 55}
    )
    assert aligned_cfnai.loc[pd.Timestamp("2024-04-24")] == 0.10
    assert aligned_cfnai.loc[pd.Timestamp("2024-04-25")] == -0.85

    # DRTSCILM trimestral (+35 días naturales: 2024-04-01 -> 2024-05-06)
    sloos = pd.Series(
        [5.0, 45.0],
        index=pd.to_datetime(["2024-01-01", "2024-04-01"]),
        name="DRTSCILM",
    )
    aligned_sloos = align_series_to_calendar(
        sloos, calendar, lag_spec={"unit": "calendar_days", "lag": 35}
    )
    assert aligned_sloos.loc[pd.Timestamp("2024-05-03")] == 5.0
    assert aligned_sloos.loc[pd.Timestamp("2024-05-06")] == 45.0

    # ICSA semanal (+5 días naturales: sábado 2024-03-09 -> jueves 2024-03-14)
    icsa = pd.Series(
        [210_000.0, 340_000.0],
        index=pd.to_datetime(["2024-03-02", "2024-03-09"]),
        name="ICSA",
    )
    aligned_icsa = align_series_to_calendar(
        icsa, calendar, lag_spec={"unit": "calendar_days", "lag": 5}
    )
    assert aligned_icsa.loc[pd.Timestamp("2024-03-13")] == 210_000.0
    assert aligned_icsa.loc[pd.Timestamp("2024-03-14")] == 340_000.0


    # Verificar lags de publicación causales configurados en weights.yaml (Propuesta A)
    cfg = load_weights_config()
    lags = cfg["publication_lags"]
    assert lags["WALCL"] == {"unit": "business_days", "lag": 2}
    assert lags["WTREGEN"] == {"unit": "business_days", "lag": 2}
    assert lags["EFFR"] == {"unit": "business_days", "lag": 1}
    assert lags["SAHMREALTIME"] == {"unit": "calendar_days", "lag": 38}
    assert lags["CFNAIMA3"] == {"unit": "calendar_days", "lag": 58}
    assert lags["INDPRO"] == {"unit": "calendar_days", "lag": 49}
    assert lags["IPG3344S"] == {"unit": "calendar_days", "lag": 49}
    assert lags["PERMIT"] == {"unit": "calendar_days", "lag": 52}
    assert lags["PCEPILFE"] == {"unit": "calendar_days", "lag": 62}
    assert lags["CPILFESL"] == {"unit": "calendar_days", "lag": 46}
    assert lags["DRTSCILM"] == {"unit": "calendar_days", "lag": 42}
    assert lags["WEI"] == {"unit": "calendar_days", "lag": 5}
    assert lags["CCSA"] == {"unit": "calendar_days", "lag": 12}
    assert lags["BAA10Y"] == {"unit": "business_days", "lag": 0}


def test_strict_no_lookahead_prefix_invariance():
    """Truncar todas las 59 series en T_cut e inyectar shocks futuros NO altera ningún módulo, ExpZ ni señal <= T_cut."""
    cfg = load_weights_config()
    market_full, fred_full = generate_synthetic_raw_data(n_days=1300, seed=123, late_xlc=True)

    all_dates = market_full["SPY"].index
    cutoff_date = all_dates[900]

    # Escenario A: datos truncados estrictamente a <= cutoff_date
    market_trunc = {k: v[v.index <= cutoff_date].copy() for k, v in market_full.items()}
    fred_trunc = {k: v[v.index <= cutoff_date].copy() for k, v in fred_full.items()}

    df_trunc = align_all_to_trading_calendar(market_trunc, fred_trunc, cfg["publication_lags"])
    scored_trunc = compute_module_scores_and_composite(
        compute_all_indicators(df_trunc, cfg["thresholds"]),
        config=cfg,
    )

    # Escenario B: historia completa con shocks extremos inyectados DESPUÉS de cutoff_date
    market_shocked = {}
    for k, v in market_full.items():
        s = v.copy()
        s.loc[s.index > cutoff_date] = s.loc[s.index > cutoff_date] * (4.0 if k == "QQQ" else 0.25)
        market_shocked[k] = s

    fred_shocked = {}
    for k, v in fred_full.items():
        s = v.copy()
        s.loc[s.index > cutoff_date] = s.loc[s.index > cutoff_date] + 999.0
        fred_shocked[k] = s

    df_full = align_all_to_trading_calendar(market_shocked, fred_shocked, cfg["publication_lags"])
    scored_full = compute_module_scores_and_composite(
        compute_all_indicators(df_full, cfg["thresholds"]),
        config=cfg,
    )

    scored_full_prefix = scored_full.loc[scored_trunc.index]

    numeric_cols = [
        c for c in scored_trunc.columns if pd.api.types.is_numeric_dtype(scored_trunc[c])
    ]
    assert "macro_subscore" in numeric_cols
    assert "market_subscore" in numeric_cols
    assert "score_economic_growth" in numeric_cols
    assert "score_inflation" in numeric_cols

    for col in numeric_cols:
        a = scored_trunc[col].to_numpy(dtype=float)
        b = scored_full_prefix[col].to_numpy(dtype=float)
        assert np.allclose(a, b, rtol=0.0, atol=1e-9, equal_nan=True), (
            f"Look-ahead bias detectado en columna '{col}'"
        )

    for bool_col in (
        "breadth_bearish_divergence",
        "credit_priority_buy",
        "credit_stress_cap_10y",
        "tech_early_warning",
        "euphoria_confirmed",
        "capitulation_confirmed",
        "tactical_washout_buy",
        "green_union",
        "v4_hike_wall_rebound",
    ):
        assert (scored_trunc[bool_col].fillna(False) == scored_full_prefix[bool_col].fillna(False)).all(), (
            f"Look-ahead bias detectado en flag '{bool_col}'"
        )


def test_live_as_of_unlocks_published_latest_without_altering_history():
    """live_as_of desbloquea datos ya publicados (<= live_as_of) solo en la fecha final, sin alterar histórico ni filtrar futuro."""
    cal = pd.bdate_range("2026-10-01", "2026-12-18")
    live_ts = cal[-1]
    spy = pd.Series(np.linspace(550.0, 580.0, len(cal)), index=cal, name="SPY")
    indpro = pd.Series(
        [100.0, 102.0, 105.0, 120.0],
        index=pd.to_datetime(["2026-09-01", "2026-10-01", "2026-11-01", "2026-12-22"]),
        name="INDPRO",
    )
    permit = pd.Series(
        [1400.0, 1450.0, 1500.0, 1800.0],
        index=pd.to_datetime(["2026-09-01", "2026-10-01", "2026-11-01", "2026-12-25"]),
        name="PERMIT",
    )
    lags = {
        "INDPRO": {"unit": "calendar_days", "lag": 49},  # 2026-11-01 + 49d = 2026-12-20 (> 12-18)
        "PERMIT": {"unit": "calendar_days", "lag": 52},  # 2026-11-01 + 52d = 2026-12-23 (> 12-18)
    }

    df_causal = align_all_to_trading_calendar({"SPY": spy}, {"INDPRO": indpro, "PERMIT": permit}, lags)
    unlocked: list[str] = []
    df_live = align_all_to_trading_calendar(
        {"SPY": spy},
        {"INDPRO": indpro, "PERMIT": permit},
        lags,
        live_as_of=live_ts,
        unlocked_out=unlocked,
    )

    assert "INDPRO" in unlocked
    assert "PERMIT" in unlocked
    # Todo el histórico previo a live_ts es estrictamente idéntico
    assert np.allclose(
        df_causal["INDPRO"].iloc[:-1].to_numpy(dtype=float),
        df_live["INDPRO"].iloc[:-1].to_numpy(dtype=float),
        equal_nan=True,
    )
    assert np.allclose(
        df_causal["PERMIT"].iloc[:-1].to_numpy(dtype=float),
        df_live["PERMIT"].iloc[:-1].to_numpy(dtype=float),
        equal_nan=True,
    )
    # En live_ts se desbloquea el dato de noviembre (105 / 1500), NO el futuro de diciembre (120 / 1800)
    assert df_causal["INDPRO"].iloc[-1] == 102.0
    assert df_live["INDPRO"].iloc[-1] == 105.0
    assert df_causal["PERMIT"].iloc[-1] == 1450.0
    assert df_live["PERMIT"].iloc[-1] == 1500.0
