"""Pruebas de cálculos de los 9 módulos V2, escalas de unidades y manejo robusto de NaN."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.config import GLOBAL_BREADTH_ETFS, SECTOR_ETFS
from app.data_fetcher import align_all_to_trading_calendar
from app.indicators import (
    compute_all_indicators,
    compute_equal_weight_index,
    rolling_minmax_0_100,
)
from tests.conftest import generate_synthetic_raw_data


def test_net_liquidity_unit_unification():
    """WALCL y WTREGEN (millones USD) y RRPONTSYD (miles de millones USD) se unifican a $B."""
    idx = pd.bdate_range("2024-01-02", periods=5)
    df = pd.DataFrame(
        {
            "WALCL": [7_000_000.0] * 5,    # $7,000B
            "WTREGEN": [800_000.0] * 5,    # $800B
            "RRPONTSYD": [400.0] * 5,      # $400B
            "QQQ": [400.0] * 5,
            "SMH": [200.0] * 5,
            "SPY": [500.0] * 5,
        },
        index=idx,
    )
    ind = compute_all_indicators(df)
    assert np.allclose(ind["net_liquidity_bn"], 5_800.0)


def test_credit_spread_bp_conversion_and_priority_buy():
    """HY>500, STLFSI4>1.5 o >=2 triggers disparan siempre; BBB/CCC aislado exige confirmación pura de crédito/bonos (sin QQQ)."""
    n_warm = 200
    idx = pd.bdate_range("2024-01-02", periods=n_warm + 8)
    # Penúltima y última sesiones: HY=410 con +60bp vs 350 (no llega a +75bp); en última HY=410 pero BAA10Y ensanchado >= +40bp y P>=55
    hy = [3.50] * n_warm + [3.50, 5.25, 4.10, 4.10, 4.10, 3.60, 4.30, 4.10]
    bbb = [1.05] * n_warm + [1.05, 1.20, 1.35, 1.10, 1.35, 1.10, 1.35, 1.10]
    ccc = [9.00] * n_warm + [9.00, 9.50, 9.50, 12.80, 12.80, 9.20, 9.50, 12.80]
    stl = [-0.2] * n_warm + [-0.2, 0.1, 0.2, 0.3, 0.2, 1.75, 0.2, 0.3]
    baa = [1.60] * n_warm + [1.60, 1.60, 1.60, 1.60, 1.60, 1.60, 1.60, 2.25]
    # Aunque QQQ se hunda en las sesiones 2-3, no debe disparar alerta selectiva si el crédito/bonos no confirma
    qqq = [400.0] * n_warm + [420.0, 420.0, 300.0, 300.0, 420.0, 420.0, 420.0, 420.0]
    df = pd.DataFrame(
        {
            "BAMLH0A0HYM2": hy,
            "BAMLC0A4CBBB": bbb,
            "BAMLH0A3HYC": ccc,
            "BAA10Y": baa,
            "STLFSI4": stl,
            "QQQ": qqq,
            "SMH": [200.0] * (n_warm + 8),
            "SPY": [500.0] * (n_warm + 8),
        },
        index=idx,
    )
    ind = compute_all_indicators(df)
    tail = ind.iloc[n_warm:]
    assert np.allclose(tail["hy_oas_bp"], [350.0, 525.0, 410.0, 410.0, 410.0, 360.0, 430.0, 410.0])
    assert np.allclose(tail["bbb_oas_bp"], [105.0, 120.0, 135.0, 110.0, 135.0, 110.0, 135.0, 110.0])
    assert np.allclose(tail["ccc_oas_bp"], [900.0, 950.0, 950.0, 1280.0, 1280.0, 920.0, 950.0, 1280.0])
    assert list(tail["credit_priority_buy"]) == [
        False,  # todo normal
        True,   # HY > 500 (sistémico)
        False,  # BBB aislado aunque QQQ se desplome (sin confirmación de crédito)
        False,  # CCC aislado aunque QQQ se desplome (sin confirmación de crédito)
        True,   # BBB + CCC simultáneos (>= 2 triggers)
        True,   # STLFSI4 > 1.5 (sistémico)
        True,   # BBB aislado confirmado por HY>=380 & +80bp 3M (puro bono)
        True,   # CCC aislado confirmado por BAA10Y +65bp & P100 (puro bono)
    ]


def test_real_rates_policy_spread_and_cycle_labels():
    """DFII10 calcula deltas en pb, DGS2-EFFR detecta sesgo Fed y asigna etiquetas de ciclo."""
    idx = pd.bdate_range("2024-01-02", periods=80)
    dfii10 = np.full(80, 1.50)
    dfii10[70:] = 1.95  # +45 bp vs 21d y 63d -> Presión de Tipos
    sahm = np.full(80, 0.10)
    sahm[75:] = 0.55    # >= 0.50 -> Alerta Recesión tiene precedencia
    effr = np.full(80, 4.00)
    dgs2 = np.full(80, 4.00)
    dgs2[60:70] = 4.65  # +65 bp -> Restrictivo (Hawkish)
    dgs2[70:] = 3.35    # -65 bp -> Pivote / Recortes (Dovish)

    df = pd.DataFrame(
        {
            "DFII10": dfii10,
            "T10Y2Y": np.full(80, 0.25),
            "EFFR": effr,
            "DGS2": dgs2,
            "SAHMREALTIME": sahm,
            "QQQ": np.full(80, 450.0),
            "SMH": np.full(80, 220.0),
            "SPY": np.full(80, 520.0),
        },
        index=idx,
    )
    ind = compute_all_indicators(df)
    assert pytest.approx(ind["dfii10_chg_1m_bp"].iloc[72], abs=1e-6) == 45.0
    assert pytest.approx(ind["dfii10_chg_3m_bp"].iloc[72], abs=1e-6) == 45.0
    assert pytest.approx(ind["policy_spread_bp"].iloc[65], abs=1e-6) == 65.0
    assert ind["policy_stance_label"].iloc[65] == "Restrictivo (Hawkish)"
    assert ind["policy_stance_label"].iloc[72] == "Pivote / Recortes (Dovish)"
    assert ind["cycle_label"].iloc[65] == "Expansión"
    assert ind["cycle_label"].iloc[72] == "Presión de Tipos"
    assert ind["cycle_label"].iloc[77] == "Alerta Recesión"


def test_growth_and_inflation_yoy_and_annualized_rates():
    """M3 (INDPRO YoY, ICSA 4W MA en miles) y M4 (Core PCE YoY y 3M anualizada) calculan exacto."""
    n = 300
    idx = pd.bdate_range("2023-01-02", periods=n)
    # 2% anual compuesto exacto en 252 sesiones para PCEPILFE
    t = np.arange(n, dtype=float)
    pce = 100.0 * (1.03 ** (t / 252.0))
    indpro = 100.0 * (1.04 ** (t / 252.0))
    icsa = np.full(n, 210_000.0)
    icsa[-20:] = 252_000.0  # +20% sobre mínimo 52S (210k)

    df = pd.DataFrame(
        {
            "CFNAIMA3": np.full(n, 0.25),
            "INDPRO": indpro,
            "PERMIT": np.full(n, 1400.0),
            "ICSA": icsa,
            "PCEPILFE": pce,
            "CPILFESL": pce * 2.5,
            "T5YIE": np.full(n, 2.30),
            "T10YIE": np.full(n, 2.35),
            "T5YIFR": np.full(n, 2.40),
            "QQQ": np.full(n, 450.0),
            "SMH": np.full(n, 220.0),
            "SPY": np.full(n, 520.0),
        },
        index=idx,
    )
    ind = compute_all_indicators(df)
    assert ind["core_pce_yoy_pct"].iloc[-1] == pytest.approx(3.0, abs=1e-4)
    assert ind["core_pce_3m_ann_pct"].iloc[-1] == pytest.approx(3.0, abs=1e-4)
    assert ind["indpro_yoy_pct"].iloc[-1] == pytest.approx(4.0, abs=1e-4)
    assert ind["icsa_4w_ma"].iloc[-1] == pytest.approx(252.0, abs=1e-4)
    assert ind["icsa_vs_52w_min_pct"].iloc[-1] == pytest.approx(20.0, abs=1e-4)


def test_nan_handling_late_xlc_global_breadth_and_flat_minmax():
    """Sectores con inicio tardío, amplitud global (12 ETFs), SPY/TLT y series planas operan sin errores."""
    market, fred = generate_synthetic_raw_data(n_days=900, seed=7, late_xlc=True)
    df = align_all_to_trading_calendar(market, fred)
    ind = compute_all_indicators(df)

    # En día 250 (antes de XLC): 10 sectores US válidos y los 12 mercados globales válidos
    assert ind["sectors_valid_count"].iloc[250] == len(SECTOR_ETFS) - 1
    assert pd.notna(ind["pct_sectors_above_sma200"].iloc[250])
    assert ind["global_valid_count"].iloc[250] == len(GLOBAL_BREADTH_ETFS)
    assert 0.0 <= ind["pct_global_above_sma200"].iloc[250] <= 100.0

    # En día 700: todos los sectores US y ratios BofA Positioning (SPY/TLT, EEM/SPY) válidos
    assert ind["sectors_valid_count"].iloc[700] == len(SECTOR_ETFS)
    assert 0.0 <= ind["spy_tlt_2y_pct"].iloc[700] <= 100.0
    assert 0.0 <= ind["eem_spy_2y_pct"].iloc[700] <= 100.0
    assert 0.0 <= ind["hyg_ief_2y_minmax"].iloc[700] <= 100.0

    # Ventana plana en rolling_minmax_0_100 debe devolver 50.0 (nunca NaN/inf)
    flat = pd.Series([10.0] * 200, index=pd.bdate_range("2024-01-02", periods=200))
    scaled = rolling_minmax_0_100(flat, window=150, min_periods=50)
    assert np.allclose(scaled.iloc[60:], 50.0)


def test_equal_weight_index_tolerates_leading_nans():
    """compute_equal_weight_index tolera NaNs iniciales y nunca produce infinitos."""
    idx = pd.bdate_range("2024-01-02", periods=10)
    df = pd.DataFrame(
        {
            "XLY": [100.0, 102.0, 104.04, 104.04, 106.12, 108.0, 109.0, 110.0, 111.0, 112.0],
            "XLK": [np.nan, np.nan, np.nan, 200.0, 204.0, 208.0, 210.0, 212.0, 214.0, 216.0],
        },
        index=idx,
    )
    eq = compute_equal_weight_index(df, ("XLY", "XLK"))
    assert eq.iloc[0] == pytest.approx(100.0)
    assert eq.notna().all()
    assert np.isfinite(eq).all()


def test_wei_baa10y_and_selective_credit_tiers():
    """WEI, BAA10Y (10A) y la regla selectiva CCC con confirmación pura de crédito/bonos (sin QQQ)."""
    n_warm = 200
    idx = pd.bdate_range("2024-01-02", periods=n_warm + 2)
    # Penúltima: CCC=1354 (>1200), HY=371 (+21bp), BAA10Y=1.9 (+40bp no llega hasta última, o HY < 380) -> watch
    # Última: CCC=1354, HY=395 (+45bp pero BAA10Y=2.8 vs 1.5 -> +130bp & P100) -> compra selectiva confirmada
    qqq = [400.0] * n_warm + [300.0, 450.0]  # Desplome QQQ NO activa; subida QQQ NO bloquea
    wei = np.linspace(1.0, 2.5, n_warm + 2)
    baa = np.concatenate([np.full(n_warm, 1.5), [1.7, 2.8]])
    df = pd.DataFrame(
        {
            "WEI": wei,
            "BAA10Y": baa,
            "BAMLH0A0HYM2": [3.50] * n_warm + [3.71, 3.71],
            "BAMLC0A4CBBB": [1.10] * n_warm + [1.25, 1.25],
            "BAMLH0A3HYC": [9.00] * n_warm + [13.54, 13.54],
            "STLFSI4": [-0.22] * (n_warm + 2),
            "QQQ": qqq,
            "SMH": [200.0] * (n_warm + 2),
            "SPY": [500.0] * (n_warm + 2),
        },
        index=idx,
    )
    ind = compute_all_indicators(
        df,
        thresholds={"credit_selective_baa_3m_bp": 40.0, "credit_selective_baa_pct_10y": 55.0},
    )
    assert pytest.approx(ind["wei"].iloc[-1], abs=1e-6) == 2.5
    assert ind["wei_4w_ma"].iloc[-1] < ind["wei"].iloc[-1]
    assert ind["wei_chg_3m"].iloc[-1] > 0.0
    assert pytest.approx(ind["baa10y_bp"].iloc[-1], abs=1e-6) == 280.0
    assert pytest.approx(ind["baa10y_pct_10y"].iloc[-1], abs=1e-6) == 100.0
    assert ind["baa10y_median_10y_bp"].iloc[-1] < 280.0

    # Penúltima fila: BAA10Y +20bp (<40bp) y HY=371 (<380) -> watch aunque QQQ se desplome
    row_watch = ind.iloc[-2]
    assert bool(row_watch["credit_priority_buy"]) is False
    assert bool(row_watch["credit_selective_buy"]) is False
    assert bool(row_watch["credit_isolated_watch"]) is True

    # Última fila: BAA10Y +130bp & P100 -> selective buy confirmado puro bono aunque QQQ esté alto
    row_buy = ind.iloc[-1]
    assert bool(row_buy["credit_priority_buy"]) is True
    assert bool(row_buy["credit_selective_buy"]) is True
    assert bool(row_buy["credit_isolated_watch"]) is False
