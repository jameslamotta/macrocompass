"""Fixtures sintéticas reproducibles para pruebas unitarias y anti-look-ahead (V2)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.config import ALL_MARKET_TICKERS, EUPHORIA_EXTRA_TICKERS, FRED_SERIES, load_weights_config
from app.data_fetcher import align_all_to_trading_calendar


def generate_synthetic_raw_data(
    n_days: int = 1400,
    seed: int = 42,
    late_xlc: bool = True,
    late_credit_csv: bool = False,
) -> tuple[dict[str, pd.Series], dict[str, pd.Series]]:
    """Genera series sintéticas realistas de mercado (36 tickers) y FRED (23 series)."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2019-01-02", periods=n_days)

    market: dict[str, pd.Series] = {}
    base_ret = rng.normal(0.0004, 0.011, size=n_days)

    for idx, ticker in enumerate(ALL_MARKET_TICKERS):
        if ticker == "^VXN":
            vals = np.clip(22.0 + np.cumsum(rng.normal(0.0, 0.45, size=n_days)), 12.0, 48.0)
        elif ticker == "^VIX":
            vals = np.clip(18.0 + np.cumsum(rng.normal(0.0, 0.35, size=n_days)), 10.0, 45.0)
        elif ticker == "^VIX3M":
            vals = np.clip(20.0 + np.cumsum(rng.normal(0.0, 0.22, size=n_days)), 13.0, 40.0)
        elif ticker in ("IEF", "TLT", "LQD", "HYG", "EMB"):
            bond_ret = rng.normal(0.0001, 0.005, size=n_days)
            vals = 100.0 * np.exp(np.cumsum(bond_ret))
        else:
            idio = rng.normal(0.0001 * ((idx % 5) - 2), 0.006, size=n_days)
            vals = 100.0 * np.exp(np.cumsum(base_ret + idio))
        s = pd.Series(vals, index=dates, name=ticker, dtype=float)
        if late_xlc and ticker == "XLC":
            s = s.iloc[450:]  # Simular nacimiento tardío de XLC
        market[ticker] = s

    # Series FRED con sus frecuencias reales (diaria, semanal, mensual y trimestral)
    wed_dates = pd.date_range(dates[0], dates[-1], freq="W-WED")
    fri_dates = pd.date_range(dates[0], dates[-1], freq="W-FRI")
    sat_dates = pd.date_range(dates[0], dates[-1], freq="W-SAT")
    month_dates = pd.date_range(dates[0] - pd.DateOffset(months=18), dates[-1], freq="MS")
    quarter_dates = pd.date_range(dates[0], dates[-1], freq="QS")

    fred: dict[str, pd.Series] = {
        # M1: Liquidez y NFCI
        "WALCL": pd.Series(
            7_000_000.0 + np.cumsum(rng.normal(2_000.0, 25_000.0, size=len(wed_dates))),
            index=wed_dates,
            name="WALCL",
        ),
        "WTREGEN": pd.Series(
            np.clip(600_000.0 + np.cumsum(rng.normal(0.0, 20_000.0, size=len(wed_dates))), 100_000.0, 1_500_000.0),
            index=wed_dates,
            name="WTREGEN",
        ),
        "RRPONTSYD": pd.Series(
            np.clip(500.0 + np.cumsum(rng.normal(0.0, 12.0, size=n_days)), 0.0, 2_500.0),
            index=dates,
            name="RRPONTSYD",
        ),
        "NFCI": pd.Series(
            np.clip(-0.35 + np.cumsum(rng.normal(0.0, 0.04, size=len(fri_dates))), -0.9, 1.5),
            index=fri_dates,
            name="NFCI",
        ),
        # M2: Política monetaria y tipos reales
        "DFII10": pd.Series(
            np.clip(1.4 + np.cumsum(rng.normal(0.0, 0.03, size=n_days)), -1.0, 3.0),
            index=dates,
            name="DFII10",
        ),
        "T10Y2Y": pd.Series(
            np.clip(0.3 + np.cumsum(rng.normal(0.0, 0.02, size=n_days)), -1.1, 1.8),
            index=dates,
            name="T10Y2Y",
        ),
        "EFFR": pd.Series(
            np.clip(3.5 + np.cumsum(rng.normal(0.0, 0.015, size=n_days)), 0.05, 5.5),
            index=dates,
            name="EFFR",
        ),
        "DGS2": pd.Series(
            np.clip(3.7 + np.cumsum(rng.normal(0.0, 0.025, size=n_days)), 0.10, 5.5),
            index=dates,
            name="DGS2",
        ),
        # M3: Crecimiento económico, actividad y empleo
        "SAHMREALTIME": pd.Series(
            np.clip(0.10 + rng.normal(0.0, 0.08, size=len(month_dates)), -0.1, 0.45),
            index=month_dates,
            name="SAHMREALTIME",
        ),
        "CFNAIMA3": pd.Series(
            np.clip(0.05 + rng.normal(0.0, 0.25, size=len(month_dates)), -1.8, 1.2),
            index=month_dates,
            name="CFNAIMA3",
        ),
        "INDPRO": pd.Series(
            100.0 * np.exp(np.cumsum(rng.normal(0.0015, 0.005, size=len(month_dates)))),
            index=month_dates,
            name="INDPRO",
        ),
        "ICSA": pd.Series(
            np.clip(220_000.0 + np.cumsum(rng.normal(0.0, 4_000.0, size=len(sat_dates))), 170_000.0, 420_000.0),
            index=sat_dates,
            name="ICSA",
        ),
        "PERMIT": pd.Series(
            np.clip(1450.0 + np.cumsum(rng.normal(0.0, 22.0, size=len(month_dates))), 900.0, 2000.0),
            index=month_dates,
            name="PERMIT",
        ),
        # M4: Inflación y expectativas
        "PCEPILFE": pd.Series(
            110.0 * np.exp(np.cumsum(rng.normal(0.0021, 0.0007, size=len(month_dates)))),
            index=month_dates,
            name="PCEPILFE",
        ),
        "CPILFESL": pd.Series(
            270.0 * np.exp(np.cumsum(rng.normal(0.0023, 0.0009, size=len(month_dates)))),
            index=month_dates,
            name="CPILFESL",
        ),
        "T5YIE": pd.Series(
            np.clip(2.20 + np.cumsum(rng.normal(0.0, 0.018, size=n_days)), 1.0, 3.5),
            index=dates,
            name="T5YIE",
        ),
        "T10YIE": pd.Series(
            np.clip(2.25 + np.cumsum(rng.normal(0.0, 0.015, size=n_days)), 1.1, 3.2),
            index=dates,
            name="T10YIE",
        ),
        "T5YIFR": pd.Series(
            np.clip(2.30 + np.cumsum(rng.normal(0.0, 0.012, size=n_days)), 1.3, 3.0),
            index=dates,
            name="T5YIFR",
        ),
        # M5: Estrés crediticio y financiero
        "BAMLH0A0HYM2": pd.Series(
            np.clip(3.7 + np.cumsum(rng.normal(0.0, 0.05, size=n_days)), 2.5, 8.0),
            index=dates,
            name="BAMLH0A0HYM2",
        ),
        "BAMLC0A4CBBB": pd.Series(
            np.clip(1.15 + np.cumsum(rng.normal(0.0, 0.015, size=n_days)), 0.75, 2.5),
            index=dates,
            name="BAMLC0A4CBBB",
        ),
        "BAMLH0A3HYC": pd.Series(
            np.clip(9.2 + np.cumsum(rng.normal(0.0, 0.09, size=n_days)), 6.5, 16.0),
            index=dates,
            name="BAMLH0A3HYC",
        ),
        "STLFSI4": pd.Series(
            np.clip(-0.30 + np.cumsum(rng.normal(0.0, 0.06, size=len(fri_dates))), -1.0, 2.5),
            index=fri_dates,
            name="STLFSI4",
        ),
        "DRTSCILM": pd.Series(
            np.clip(8.0 + np.cumsum(rng.normal(0.0, 5.0, size=len(quarter_dates))), -30.0, 65.0),
            index=quarter_dates,
            name="DRTSCILM",
        ),
    }

    if late_credit_csv:
        fred["BAMLH0A0HYM2"] = fred["BAMLH0A0HYM2"].iloc[750:]
        fred["BAMLC0A4CBBB"] = fred["BAMLC0A4CBBB"].iloc[750:]
        fred["BAMLH0A3HYC"] = fred["BAMLH0A3HYC"].iloc[750:]

    # Series adicionales de alta frecuencia / largo plazo con RNG independiente (no altera series previas)
    rng_extra = np.random.default_rng(seed + 2000)
    fred["WEI"] = pd.Series(
        np.clip(2.0 + np.cumsum(rng_extra.normal(0.0, 0.15, size=len(sat_dates))), -4.0, 6.0),
        index=sat_dates,
        name="WEI",
    )
    fred["BAA10Y"] = pd.Series(
        np.clip(2.1 + np.cumsum(rng_extra.normal(0.0, 0.03, size=n_days)), 1.2, 5.5),
        index=dates,
        name="BAA10Y",
    )
    fred["CCSA"] = pd.Series(
        np.clip(1_750_000.0 + np.cumsum(rng_extra.normal(0.0, 18_000.0, size=len(sat_dates))), 1_300_000.0, 2_800_000.0),
        index=sat_dates,
        name="CCSA",
    )

    assert set(fred.keys()) == set(FRED_SERIES)

    # Universo «Venta en Euforia»: rng independiente (no altera las series anteriores).
    rng_e = np.random.default_rng(seed + 1000)
    for k, ticker in enumerate(EUPHORIA_EXTRA_TICKERS):
        drift = np.full(n_days, 0.0004)
        # Fase de boom parabólico seguida de corrección para ejercitar los niveles de euforia
        start = int(rng_e.integers(low=min(400, n_days // 3), high=max(min(400, n_days // 3) + 1, n_days - 260)))
        drift[start : start + 140] = 0.0045
        drift[start + 140 : start + 220] = -0.0040
        rets = drift + 0.9 * base_ret + rng_e.normal(0.0, 0.012, size=n_days)
        market[ticker] = pd.Series(100.0 * np.exp(np.cumsum(rets)), index=dates, name=ticker, dtype=float)
    fred["IPG3344S"] = pd.Series(
        100.0 * np.exp(np.cumsum(rng_e.normal(0.004, 0.012, size=len(month_dates)))),
        index=month_dates,
        name="IPG3344S",
    )
    market["EURUSD=X"] = pd.Series(
        np.clip(1.09 + np.cumsum(rng_e.normal(0.0, 0.0045, size=n_days)), 0.95, 1.24),
        index=dates,
        name="EURUSD=X",
        dtype=float,
    )
    return market, fred


@pytest.fixture
def synthetic_aligned_df() -> pd.DataFrame:
    cfg = load_weights_config()
    market, fred = generate_synthetic_raw_data(n_days=1400, seed=42)
    return align_all_to_trading_calendar(
        market_series=market,
        fred_series=fred,
        publication_lags=cfg["publication_lags"],
    )
