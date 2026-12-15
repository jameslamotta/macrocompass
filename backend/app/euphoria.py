"""Módulo «Venta en Euforia y Recompra» · Mag7 y Semiconductores.

Calcula un Euphoria Score 0–100 por activo, estrictamente causal (solo usa datos <= t),
combinando cinco componentes calibrados sobre 10 años de historia propia:

  * Extensión (34%)        → 75% percentil 10A de distancia a SMA200 + 25% distancia a SMA50.
  * Momento maduro (22%)   → 55% RSI semanal causal (14 semanas) + 45% percentil ROC 126.
  * Parabolicidad (15%)    → aceleración 3M vs ritmo anual positivo, condicionada a tendencia alcista madura.
  * Fuerza relativa (14%)  → ratio frente a su referencia (QQQ o SMH) sobre su SMA200.
  * Contexto (15%)         → Score MacroCompass, complacencia (^VXN), concentración (QQQE/QQQ) y ciclo semis (IPG3344S).

Traduce el score en una escalera conservadora de venta parcial (10% / 15% / 20% de la posición inicial
y núcleo ≥ 55%) con confirmación de giro en el tercer tramo, e identifica además la «Zona de Recompra»
cuando un líder cotiza muy lavado bajo su SMA200. Las métricas forward solo se usan en backtest.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.config import MAG7_TICKERS, SEMIS_TICKERS

PERCENTILE_WINDOW = 2520  # ~10 años de sesiones
PERCENTILE_MIN_PERIODS = 252

COMPONENT_WEIGHTS: dict[str, float] = {
    "extension": 0.34,
    "momentum": 0.22,
    "parabolic": 0.15,
    "relative": 0.14,
    "context": 0.15,
}

COMPONENT_LABELS: dict[str, str] = {
    "extension": "Extensión",
    "momentum": "Momento",
    "parabolic": "Parabolicidad",
    "relative": "Fuerza relativa",
    "context": "Contexto",
}

ASSET_NAMES: dict[str, str] = {
    "MAG7": "Cesta Big Tech (equiponderada)",
    "NVDA": "NVIDIA",
    "GOOGL": "Alphabet (Google)",
    "AMZN": "Amazon",
    "META": "Meta Platforms",
    "TSLA": "Tesla",
    "SMH": "VanEck Semiconductor ETF",
    "SOXX": "iShares Semiconductor ETF",
    "TSM": "TSMC (ADR)",
    "AMD": "AMD",
    "ASML": "ASML (ADR)",
    "MU": "Micron Technology",
    "MRVL": "Marvell Technology",
}

CORE_PCT = 55

# Escalera conservadora de venta (5 niveles de menor a mayor euforia)
LADDER: list[dict[str, Any]] = [
    {
        "key": "hold",
        "label": "Mantener",
        "range": "< 65",
        "min": 0,
        "sell_pct": 0,
        "cum_pct": 0,
        "tone": "slate",
        "action": "Mantener la posición completa: sin señales de exceso alcista.",
    },
    {
        "key": "watch",
        "label": "Vigilar",
        "range": "65–75",
        "min": 65,
        "sell_pct": 0,
        "cum_pct": 0,
        "tone": "teal",
        "action": "Congelar nuevas compras en fuerza, subir el stop chandelier y preparar órdenes de recorte.",
    },
    {
        "key": "trim1",
        "label": "Recorte 1",
        "range": "≥ 75 + Ext. P82",
        "min": 75,
        "sell_pct": 10,
        "cum_pct": 10,
        "tone": "amber",
        "action": "Vender el 10% de la posición inicial para asegurar plusvalías en fuerza.",
    },
    {
        "key": "trim2",
        "label": "Recorte 2",
        "range": "≥ 85 (o ≥ 75 + puerta macro)",
        "min": 85,
        "sell_pct": 15,
        "cum_pct": 25,
        "tone": "orange",
        "action": "Vender un 15% adicional (acumulado 25%) y ajustar el stop al nivel chandelier.",
    },
    {
        "key": "sell",
        "label": "Venta táctica",
        "range": "≥ 90 + confirmación",
        "min": 90,
        "sell_pct": 20,
        "cum_pct": 45,
        "tone": "red",
        "action": "Vender un 20% adicional (acumulado 45%) tras confirmación de giro y conservar el núcleo del 55%.",
    },
]
_LADDER_BY_KEY = {lv["key"]: lv for lv in LADDER}
_REBUY_META: dict[str, Any] = {
    "key": "rebuy",
    "label": "Zona recompra",
    "tone": "green",
    "sell_pct": 0,
    "cum_pct": 0,
    "action": (
        "Sin euforia: activo muy castigado bajo su SMA200. Zona de recompra escalonada de tramos previos "
        "(confirmar estabilización de suelo en Sección 1 antes de cargar)."
    ),
}


# ======================================================================
# Utilidades causales
# ======================================================================

def _f(val: Any, digits: int = 2) -> float | None:
    try:
        v = float(val)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(v):
        return None
    return round(v, digits)


def _col(df: pd.DataFrame, col: str) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").astype(float)
    return pd.Series(np.nan, index=df.index, dtype=float)


def _pct_rank(s: pd.Series, window: int = PERCENTILE_WINDOW, min_periods: int = PERCENTILE_MIN_PERIODS) -> pd.Series:
    """Percentil causal (0–100) de la observación actual dentro de su ventana histórica."""
    return s.rolling(window=window, min_periods=min_periods).rank(method="max", pct=True) * 100.0


def _interp(x: pd.Series, xp: list[float], fp: list[float]) -> pd.Series:
    arr = x.to_numpy(dtype=float)
    out = np.interp(arr, xp, fp)
    out[np.isnan(arr)] = np.nan
    return pd.Series(out, index=x.index, dtype=float)


def _rsi_wilder(price: pd.Series, n: int = 14) -> pd.Series:
    delta = price.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = rsi.where(~((avg_loss == 0.0) & (avg_gain > 0.0)), 100.0)
    return rsi.where(price.notna())


def _rsi_weekly_causal(price: pd.Series, weeks: int = 14) -> pd.Series:
    """RSI semanal estrictamente causal (variación de 5 sesiones suavizada 14 semanas).

    Evita falsos positivos de sobrecompra en las primeras semanas de un rebote alcista.
    """
    d5 = price - price.shift(5)
    gain = d5.clip(lower=0.0)
    loss = (-d5).clip(lower=0.0)
    span = weeks * 5
    avg_gain = gain.ewm(alpha=1.0 / span, adjust=False, min_periods=span).mean()
    avg_loss = loss.ewm(alpha=1.0 / span, adjust=False, min_periods=span).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = rsi.where(~((avg_loss == 0.0) & (avg_gain > 0.0)), 100.0)
    return rsi.where(price.notna())


def _weighted(parts: list[tuple[pd.Series, float]], index: pd.Index) -> pd.Series:
    num = pd.Series(0.0, index=index, dtype=float)
    den = pd.Series(0.0, index=index, dtype=float)
    for s, w in parts:
        num = num + s.fillna(0.0) * w
        den = den + s.notna().astype(float) * w
    return (num / den.replace(0.0, np.nan)).astype(float)


# ======================================================================
# Contexto macro común
# ======================================================================

def compute_euphoria_context(scored: pd.DataFrame) -> pd.DataFrame:
    """Componente de contexto (0–100) común a todos los activos y puerta macro."""
    idx = scored.index
    score = _col(scored, "growth_macro_score")
    vxn = _col(scored, "vxn")
    conc = _col(scored, "qqqe_qqq_roc_3m_pct")
    ew = (
        scored["tech_early_warning"].fillna(False).astype(bool)
        if "tech_early_warning" in scored.columns
        else pd.Series(False, index=idx)
    )

    ctx = _weighted(
        [
            (_interp(score, [45.0, 62.0, 76.0, 90.0], [0.0, 45.0, 78.0, 100.0]), 0.55),
            (_interp(vxn, [14.0, 17.0, 22.0, 30.0], [100.0, 80.0, 30.0, 0.0]), 0.25),
            (_interp(conc, [-6.0, -3.0, 0.0, 3.0], [100.0, 70.0, 30.0, 0.0]), 0.20),
        ],
        idx,
    )
    ctx = ctx.where(~ew, np.maximum(ctx.fillna(80.0), 80.0)).clip(0.0, 100.0)

    semis_cycle = _pct_rank(_col(scored, "semis_ip_yoy_pct"))
    ctx_semis = (0.8 * ctx + 0.2 * semis_cycle).where(semis_cycle.notna(), ctx)

    gate = (score >= 76.0) | ew
    return pd.DataFrame(
        {
            "ctx": ctx,
            "ctx_semis": ctx_semis,
            "gate": gate.astype(bool),
            "ew": ew,
            "score": score,
            "vxn": vxn,
            "conc": conc,
        },
        index=idx,
    )


# ======================================================================
# Euphoria Score por activo (estrictamente causal)
# ======================================================================

def compute_euphoria_frame(
    price: pd.Series,
    bench: pd.Series | None,
    ctx: pd.Series,
    gate: pd.Series,
) -> pd.DataFrame:
    """Calcula componentes, Euphoria Score calibrado, confirmación y nivel para un activo."""
    idx = price.index
    p = price.astype(float)
    sma200 = p.rolling(200, min_periods=200).mean()
    sma50 = p.rolling(50, min_periods=50).mean()
    sma20 = p.rolling(20, min_periods=20).mean()
    dist200 = (p / sma200 - 1.0) * 100.0
    dist50 = (p / sma50 - 1.0) * 100.0
    dd52 = (p / p.rolling(252, min_periods=60).max() - 1.0) * 100.0

    # 1) Extensión (34%): SMA200 + SMA50 en percentil 10A
    ext200 = _pct_rank(dist200)
    ext = _weighted([(ext200, 0.75), (_pct_rank(dist50), 0.25)], idx)

    # 2) Momento maduro (22%): RSI semanal causal + percentil ROC 6M
    rsi_w = _rsi_weekly_causal(p, 14)
    rsi_d = _rsi_wilder(p, 14)
    roc126 = (p / p.shift(126) - 1.0) * 100.0
    rsi_part = ((rsi_w - 48.0) / 30.0 * 100.0).clip(0.0, 100.0)
    mom = _weighted([(rsi_part, 0.55), (_pct_rank(roc126), 0.45)], idx)

    # 3) Parabolicidad condicionada (15%): solo cuenta en tendencia alcista madura cerca de máximos
    ret63 = (p / p.shift(63) - 1.0) * 100.0
    ret252 = (p / p.shift(252) - 1.0) * 100.0
    accel = ret63 - np.maximum(0.0, ret252) / 4.0
    bull_maturity = ((dist200 / 10.0).clip(0.0, 1.0) * ((dd52 + 15.0) / 10.0).clip(0.0, 1.0)).fillna(0.0)
    para = (_pct_rank(accel) * bull_maturity).clip(0.0, 100.0)

    # 4) Fuerza relativa extrema (14%)
    if bench is not None and bench.notna().sum() > 200:
        ratio = p / bench.astype(float).replace(0.0, np.nan)
        rs_raw = (ratio / ratio.rolling(200, min_periods=200).mean() - 1.0) * 100.0
        rel = _pct_rank(rs_raw)
    else:
        rs_raw = pd.Series(np.nan, index=idx, dtype=float)
        rel = pd.Series(np.nan, index=idx, dtype=float)

    # Mezcla + restauración causal de cola superior (1.25x >50) sin aplastar la zona de suelo
    raw = _weighted(
        [
            (ext, COMPONENT_WEIGHTS["extension"]),
            (mom, COMPONENT_WEIGHTS["momentum"]),
            (para, COMPONENT_WEIGHTS["parabolic"]),
            (rel, COMPONENT_WEIGHTS["relative"]),
            (ctx, COMPONENT_WEIGHTS["context"]),
        ],
        idx,
    ).where(ext.notna())

    euph = pd.Series(
        np.where(raw > 50.0, 50.0 + 1.25 * (raw - 50.0), raw),
        index=idx,
        dtype=float,
    ).clip(0.0, 100.0)
    # Bajo la SMA200 nunca puede haber señal de euforia (techo 45)
    euph = euph.where(dist200 >= 0.0, np.minimum(euph, 45.0))

    # Stop dinámico chandelier (aprox. con cierres: máx. 22s − 3 × rango medio diario)
    stop = p.rolling(22, min_periods=22).max() - 3.0 * p.diff().abs().rolling(22, min_periods=22).mean()

    # Confirmación de agotamiento: cierre < SMA20, divergencia bajista RSI o ruptura de stop chandelier
    below_sma20 = (p < sma20) & sma20.notna()
    near_high = p >= 0.98 * p.rolling(63, min_periods=20).max()
    rsi_div = near_high & (rsi_d < rsi_d.rolling(63, min_periods=20).max() - 8.0)
    below_stop = (p < stop) & stop.notna()
    confirm = (below_sma20 | rsi_div | below_stop).fillna(False)

    # Clasificación en niveles (exigiendo extensión real P>=82 para recortes en fuerza)
    level = pd.Series(np.nan, index=idx, dtype=object)
    e = euph
    g = gate.reindex(idx).fillna(False).astype(bool)
    ext_high = ext200 >= 82.0

    level = level.mask(e.notna(), "hold")
    level = level.mask((e <= 22.0) & (dist200 <= -5.0), "rebuy")
    level = level.mask(e >= 65.0, "watch")
    level = level.mask((e >= 75.0) & ext_high, "trim1")
    level = level.mask(((e >= 85.0) & ext_high) | ((e >= 75.0) & ext_high & g), "trim2")
    level = level.mask((e >= 90.0) & confirm, "sell")

    return pd.DataFrame(
        {
            "price": p,
            "sma200": sma200,
            "sma50": sma50,
            "sma20": sma20,
            "dist_sma200_pct": dist200,
            "dist_sma50_pct": dist50,
            "ext200_pct": ext200,
            "rsi14": rsi_d,
            "rsi14_weekly": rsi_w,
            "roc126_pct": roc126,
            "ret63_pct": ret63,
            "accel_pct": accel,
            "rs_vs_bench_pct": rs_raw,
            "c_extension": ext,
            "c_momentum": mom,
            "c_parabolic": para,
            "c_relative": rel,
            "c_context": ctx.reindex(idx),
            "euphoria": euph,
            "below_sma20": below_sma20.fillna(False),
            "rsi_divergence": rsi_div.fillna(False),
            "below_stop": below_stop.fillna(False),
            "confirm": confirm,
            "level": level,
            "chandelier_stop": stop,
        },
        index=idx,
    )


# ======================================================================
# Backtest (estadísticas forward, solo descriptivas)
# ======================================================================

def _episode_starts(e: pd.Series, threshold: float, lookback: int = 12, below: bool = False) -> list[int]:
    arr = e.to_numpy(dtype=float)
    starts: list[int] = []
    for i in range(lookback, len(arr)):
        if np.isnan(arr[i]):
            continue
        if below:
            if arr[i] > threshold:
                continue
            prev = arr[i - lookback : i]
            if np.all(~np.isnan(prev) & (prev > threshold)):
                starts.append(i)
        else:
            if arr[i] < threshold:
                continue
            prev = arr[i - lookback : i]
            if np.all(~np.isnan(prev) & (prev < threshold)):
                starts.append(i)
    return starts


def backtest_thresholds(frame: pd.DataFrame, years: int = 10) -> dict[str, Any]:
    window = frame.iloc[-252 * years :]
    p = window["price"].to_numpy(dtype=float)
    e = window["euphoria"]
    n = len(p)

    def fwd(i: int, h: int) -> float | None:
        if i + h >= n or np.isnan(p[i]) or np.isnan(p[i + h]) or p[i] <= 0:
            return None
        return (p[i + h] / p[i] - 1.0) * 100.0

    base6 = [fwd(i, 126) for i in range(n)]
    base6v = [x for x in base6 if x is not None]
    baseline_6m = _f(np.mean(base6v), 1) if base6v else None
    baseline_pos = _f(100.0 * np.mean([x > 0 for x in base6v]), 0) if base6v else None

    base1y = [fwd(i, 252) for i in range(n)]
    base1yv = [x for x in base1y if x is not None]
    baseline_1y = _f(np.mean(base1yv), 1) if base1yv else None
    baseline_pos_1y = _f(100.0 * np.mean([x > 0 for x in base1yv]), 0) if base1yv else None

    def _stats_for(starts: list[int], threshold: int, label: str, kind: str = "sell") -> dict[str, Any]:
        r1 = [x for x in (fwd(i, 21) for i in starts) if x is not None]
        r3 = [x for x in (fwd(i, 63) for i in starts) if x is not None]
        r6 = [x for x in (fwd(i, 126) for i in starts) if x is not None]
        r12 = [x for x in (fwd(i, 252) for i in starts) if x is not None]
        dds, ups, days = [], [], []
        for i in starts:
            if i + 63 < n:
                fut = p[i + 1 : i + 64]
                fut = fut[~np.isnan(fut)]
                if fut.size:
                    dds.append(min(0.0, (fut.min() / p[i] - 1.0) * 100.0))
            if i + 126 < n:
                fut6 = p[i + 1 : i + 127]
                if np.any(~np.isnan(fut6)):
                    k = int(np.nanargmax(fut6))
                    ups.append(max(0.0, (fut6[k] / p[i] - 1.0) * 100.0))
                    days.append(k + 1)
        return {
            "threshold": threshold,
            "level_label": label,
            "kind": kind,
            "episodes": len(starts),
            "avg_1m_pct": _f(np.mean(r1), 1) if r1 else None,
            "avg_3m_pct": _f(np.mean(r3), 1) if r3 else None,
            "avg_6m_pct": _f(np.mean(r6), 1) if r6 else None,
            "avg_1y_pct": _f(np.mean(r12), 1) if r12 else None,
            "pct_positive_6m": _f(100.0 * np.mean([x > 0 for x in r6]), 0) if r6 else None,
            "pct_positive_1y": _f(100.0 * np.mean([x > 0 for x in r12]), 0) if r12 else None,
            "avg_max_dd_3m_pct": _f(np.mean(dds), 1) if dds else None,
            "avg_extra_upside_6m_pct": _f(np.mean(ups), 1) if ups else None,
            "median_days_to_peak": int(np.median(days)) if days else None,
        }

    rows = [
        _stats_for(_episode_starts(e, 75.0), 75, "Recorte 1", "sell"),
        _stats_for(_episode_starts(e, 85.0), 85, "Recorte 2", "sell"),
        _stats_for(_episode_starts(e, 90.0), 90, "Venta táctica", "sell"),
    ]
    rebuy_stats = _stats_for(_episode_starts(e, 22.0, below=True), 22, "Zona recompra (≤22)", "rebuy")

    return {
        "years": years,
        "baseline_avg_6m_pct": baseline_6m,
        "baseline_pct_positive_6m": baseline_pos,
        "baseline_avg_1y_pct": baseline_1y,
        "baseline_pct_positive_1y": baseline_pos_1y,
        "by_threshold": rows,
        "rebuy_stats": rebuy_stats,
    }


def compare_ladder_vs_hold(
    frame: pd.DataFrame,
    macro_score: pd.Series | None = None,
    effr: pd.Series | None = None,
    years: int = 10,
) -> dict[str, Any] | None:
    """Escalera conservadora (10/15/20%, caja en monetario EFFR, ejecución t+1) frente a comprar y mantener."""
    window = frame.iloc[-252 * years :]
    window = window[window["price"].notna()]
    if len(window) < 260:
        return None
    p = window["price"].to_numpy(dtype=float)
    s200 = window["sma200"].to_numpy(dtype=float)
    s50 = window["sma50"].to_numpy(dtype=float)
    e = window["euphoria"].to_numpy(dtype=float)
    lv = window["level"].to_numpy(dtype=object)
    mv = macro_score.reindex(window.index).to_numpy(dtype=float) if macro_score is not None else np.full(len(p), np.nan)
    rf_daily = (
        (effr.reindex(window.index).fillna(2.0).to_numpy(dtype=float) / 100.0) / 252.0
        if effr is not None
        else np.full(len(p), 0.02 / 252.0)
    )
    n = len(p)

    units = 1.0
    cash = 0.0
    cycle_units = units
    done: set[str] = set()
    trades = 0
    cooldown = 0
    equity = np.empty(n, dtype=float)
    equity[0] = units * p[0]
    pct = {"trim1": 0.10, "trim2": 0.15, "sell": 0.20}
    chain = {"trim1": ["trim1"], "trim2": ["trim1", "trim2"], "sell": ["trim1", "trim2", "sell"]}

    for t in range(1, n):
        cash *= 1.0 + max(0.0, float(rf_daily[t]))
        sig = lv[t - 1]
        exec_px = p[t]
        if cooldown > 0:
            cooldown -= 1
        if cooldown == 0 and isinstance(sig, str) and sig in chain:
            for step in chain[sig]:
                if step not in done:
                    q = min(units, cycle_units * pct[step])
                    if q > 0:
                        units -= q
                        cash += q * exec_px
                        trades += 1
                    done.add(step)
        elif done and cash > 0:
            rebuy = (
                (not np.isnan(s200[t - 1]) and p[t - 1] <= s200[t - 1])
                or (not np.isnan(s50[t - 1]) and p[t - 1] <= s50[t - 1] and not np.isnan(e[t - 1]) and e[t - 1] < 48.0)
                or (not np.isnan(mv[t - 1]) and mv[t - 1] < 30.0)
            )
            if rebuy:
                units += cash / exec_px
                cash = 0.0
                trades += 1
                done = set()
                cycle_units = units
                cooldown = 10
        equity[t] = units * p[t] + cash

    yrs = n / 252.0

    def stats(curve: np.ndarray) -> tuple[float | None, float | None, float | None]:
        if curve[0] <= 0 or yrs <= 0:
            return None, None, None
        cagr = ((curve[-1] / curve[0]) ** (1.0 / yrs) - 1.0) * 100.0
        peak = np.maximum.accumulate(curve)
        mdd = float(np.min(curve / peak - 1.0)) * 100.0
        ex = np.diff(curve) / curve[:-1] - rf_daily[1:]
        sd = float(np.std(ex))
        sharpe = (float(np.mean(ex)) / sd * np.sqrt(252.0)) if sd > 1e-9 else None
        return _f(cagr, 1), _f(mdd, 1), _f(sharpe, 2)

    l_cagr, l_mdd, l_sharpe = stats(equity)
    h_cagr, h_mdd, h_sharpe = stats(p.copy())
    verdict = None
    if l_cagr is not None and h_cagr is not None and l_mdd is not None and h_mdd is not None:
        d_cagr = round(l_cagr - h_cagr, 1)
        d_mdd = round(l_mdd - h_mdd, 1)
        better_sharpe = (l_sharpe is not None and h_sharpe is not None and l_sharpe >= h_sharpe)
        if d_cagr >= 0 and d_mdd >= 0.5:
            verdict = f"La escalera mejoró rentabilidad ({d_cagr:+.1f} pp/año), Sharpe y redujo la caída máxima en {d_mdd:.1f} pp."
        elif d_cagr >= 0:
            verdict = f"La escalera mejoró la rentabilidad ({d_cagr:+.1f} pp/año) con una caída máxima similar."
        elif better_sharpe and d_mdd >= 0.5:
            verdict = (
                f"La escalera mejoró el ratio Sharpe ({l_sharpe:.2f} vs {h_sharpe:.2f}) y recortó la caída máxima en {d_mdd:.1f} pp "
                f"cediendo solo {abs(d_cagr):.1f} pp/año de rentabilidad."
            )
        elif d_mdd >= 0.5:
            verdict = (
                f"La escalera sacrificó {abs(d_cagr):.1f} pp/año a cambio de recortar la caída máxima en {d_mdd:.1f} pp: "
                "actúa como seguro frente a desplomes, manteniendo el 55% invertido en el núcleo."
            )
        else:
            verdict = (
                f"Tendencia muy persistente: la escalera costó {abs(d_cagr):.1f} pp/año sin recortar la caída máxima; "
                "priorizar el stop chandelier frente a ventas tempranas."
            )
    return {
        "years": round(yrs, 1),
        "ladder_cagr_pct": l_cagr,
        "ladder_max_dd_pct": l_mdd,
        "ladder_sharpe": l_sharpe,
        "hold_cagr_pct": h_cagr,
        "hold_max_dd_pct": h_mdd,
        "hold_sharpe": h_sharpe,
        "trades": trades,
        "verdict": verdict,
    }


# ======================================================================
# Payload
# ======================================================================

def _component_reading(key: str, row: pd.Series, bench_label: str | None) -> str:
    if key == "extension":
        d = _f(row["dist_sma200_pct"], 1)
        d50 = _f(row.get("dist_sma50_pct"), 1)
        if d is None:
            return "N/D"
        return f"{d:+.1f}% vs SMA200 · {d50:+.1f}% vs SMA50" if d50 is not None else f"{d:+.1f}% vs SMA200"
    if key == "momentum":
        rw = _f(row.get("rsi14_weekly"), 0)
        roc = _f(row["roc126_pct"], 1)
        parts = []
        if rw is not None:
            parts.append(f"RSI semanal {rw:.0f}")
        if roc is not None:
            parts.append(f"ROC 6M {roc:+.1f}%")
        return " · ".join(parts) if parts else "N/D"
    if key == "parabolic":
        a = _f(row["accel_pct"], 1)
        r3 = _f(row["ret63_pct"], 1)
        d = _f(row["dist_sma200_pct"], 1)
        if a is None:
            return "N/D"
        if d is not None and d < 0:
            return f"3M {r3:+.1f}% · bajo SMA200 (sin parabolicidad alcista)" if r3 is not None else "bajo SMA200"
        return f"3M {r3:+.1f}% · aceleración {a:+.1f} pp vs ritmo anual" if r3 is not None else f"aceleración {a:+.1f} pp"
    if key == "relative":
        rs = _f(row["rs_vs_bench_pct"], 1)
        return f"{rs:+.1f}% vs tendencia frente a {bench_label}" if (rs is not None and bench_label) else "N/D"
    return "Score MacroCompass, ^VXN y concentración QQQE/QQQ"


def _level_key_now(
    e: float | None,
    ext200: float | None,
    dist200: float | None,
    gate: bool,
    confirm: bool,
) -> tuple[str | None, bool]:
    """Devuelve (nivel, falta_confirmación)."""
    if e is None:
        return None, False
    ext_ok = ext200 is not None and ext200 >= 82.0
    if e >= 90.0 and confirm:
        return "sell", False
    if (e >= 85.0 and ext_ok) or (e >= 75.0 and ext_ok and gate):
        return "trim2", e >= 90.0
    if e >= 75.0 and ext_ok:
        return "trim1", False
    if e >= 65.0:
        return "watch", False
    if e <= 22.0 and dist200 is not None and dist200 <= -5.0:
        return "rebuy", False
    return "hold", False


def _price_levels(frame: pd.DataFrame) -> dict[str, Any]:
    last = frame.iloc[-1]
    sma200 = _f(last["sma200"], 2)
    sma50 = _f(last.get("sma50"), 2)
    hist = frame["dist_sma200_pct"].dropna().iloc[-PERCENTILE_WINDOW:]
    out: dict[str, Any] = {"sma200": sma200, "sma50": sma50, "rebuy": sma200, "trim1": None, "trim2": None, "sell": None}
    if sma200 is None or len(hist) < PERCENTILE_MIN_PERIODS:
        return out
    for key, q in (("trim1", 0.85), ("trim2", 0.92), ("sell", 0.97)):
        dq = float(hist.quantile(q))
        out[key] = _f(sma200 * (1.0 + dq / 100.0), 2)
        out[f"{key}_dist_pct"] = _f(dq, 1)
    return out


def _series_points(frame: pd.DataFrame, years: int = 5, step: int = 5) -> list[dict[str, Any]]:
    w = frame.iloc[-252 * years :]
    w = w[w["price"].notna()]
    if w.empty:
        return []
    pos = list(range(0, len(w), step))
    if pos[-1] != len(w) - 1:
        pos.append(len(w) - 1)
    pts = []
    for i in pos:
        r = w.iloc[i]
        lvl = r["level"]
        pts.append(
            {
                "date": w.index[i].strftime("%Y-%m-%d"),
                "price": _f(r["price"], 2),
                "sma200": _f(r["sma200"], 2),
                "euphoria": _f(r["euphoria"], 1),
                "level": lvl if isinstance(lvl, str) else None,
            }
        )
    return pts


def _asset_universe(scored: pd.DataFrame) -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = []
    if "px_mag7" in scored.columns and scored["px_mag7"].notna().sum() > 260:
        assets.append({"ticker": "MAG7", "col": "px_mag7", "baskets": ["mag7"], "bench": "QQQ", "semis_ctx": False})
    seen = {"MAG7"}
    for t in (*MAG7_TICKERS, *SEMIS_TICKERS):
        if t in seen:
            continue
        seen.add(t)
        col = f"px_{t.lower()}"
        if col not in scored.columns or scored[col].notna().sum() < 260:
            continue
        baskets = [b for b, members in (("mag7", MAG7_TICKERS), ("semis", SEMIS_TICKERS)) if t in members]
        bench = "QQQ" if (t in MAG7_TICKERS or t in ("SMH", "SOXX")) else "SMH"
        assets.append({"ticker": t, "col": col, "baskets": baskets, "bench": bench, "semis_ctx": "semis" in baskets and "mag7" not in baskets})
    return assets


def build_euphoria_frames(scored: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], list[dict[str, Any]]]:
    """Calcula el contexto y los frames de cada activo disponible (uso interno y tests de causalidad)."""
    ctx = compute_euphoria_context(scored)
    bench_cols = {"QQQ": "price_qqq", "SMH": "price_smh"}
    frames: dict[str, pd.DataFrame] = {}
    universe = _asset_universe(scored)
    for a in universe:
        bench_col = bench_cols.get(a["bench"])
        bench = _col(scored, bench_col) if bench_col else None
        if a["ticker"] in ("QQQ", "SMH") and a["bench"] == a["ticker"]:
            bench = None
        c = ctx["ctx_semis"] if a["semis_ctx"] else ctx["ctx"]
        frames[a["ticker"]] = compute_euphoria_frame(_col(scored, a["col"]), bench, c, ctx["gate"])
    return ctx, frames, universe


def build_euphoria_payload(scored: pd.DataFrame, years: int = 10) -> dict[str, Any]:
    """Construye el payload completo del módulo de Venta en Euforia y Recompra (Mag7 y Semis)."""
    ctx, frames, universe = build_euphoria_frames(scored)
    as_of = scored.index[-1].strftime("%Y-%m-%d") if len(scored.index) else None
    last_ctx = ctx.iloc[-1] if len(ctx) else None
    effr_s = _col(scored, "effr") if "effr" in scored.columns else None
    macro_s = _col(scored, "growth_macro_score") if "growth_macro_score" in scored.columns else None

    gate_now = bool(last_ctx["gate"]) if last_ctx is not None else False
    ew_now = bool(last_ctx["ew"]) if last_ctx is not None else False
    score_now = _f(last_ctx["score"], 1) if last_ctx is not None else None
    ctx_now = _f(last_ctx["ctx"], 0) if last_ctx is not None else None
    if ctx_now is None:
        ctx_text = "Sin datos suficientes para valorar el contexto de mercado."
    elif ctx_now >= 70:
        ctx_text = "Contexto caliente: Score alto, volatilidad deprimida o liderazgo muy concentrado. Las señales de recorte individual ganan fiabilidad."
    elif ctx_now >= 40:
        ctx_text = "Contexto templado: el mercado no está eufórico en conjunto; los recortes dependen de la extensión y parabolicidad de cada activo."
    else:
        ctx_text = "Contexto frío (miedo / capitulación): no es momento de vender en euforia; el foco pasa a identificar líderes en zona de recompra escalonada."
    if gate_now:
        ctx_text += " Puerta macro activa (Score ≥ 76 o Alerta Tech): basta Euphoria ≥ 75 con extensión P82 para pasar a Recorte 2."

    assets_out: list[dict[str, Any]] = []
    for a in universe:
        t = a["ticker"]
        fr = frames[t]
        valid = fr[fr["price"].notna()]
        if valid.empty:
            continue
        last = valid.iloc[-1]
        e_now = _f(last["euphoria"], 1)
        e_series = valid["euphoria"]
        e_1m = (
            _f(e_now - float(e_series.iloc[-22]), 1)
            if (e_now is not None and len(e_series) >= 22 and np.isfinite(e_series.iloc[-22]))
            else None
        )
        confirm = bool(last["confirm"])
        ext200_now = _f(last.get("ext200_pct"), 1)
        dist200_now = _f(last.get("dist_sma200_pct"), 1)
        lvl_key, missing_conf = _level_key_now(e_now, ext200_now, dist200_now, gate_now, confirm)
        lvl = _REBUY_META if lvl_key == "rebuy" else (_LADDER_BY_KEY.get(lvl_key) if lvl_key else None)
        action = lvl["action"] if lvl else "Sin datos suficientes."
        if missing_conf:
            action += " Euphoria ≥ 90 pero falta confirmación (cierre bajo SMA20, divergencia RSI o ruptura del stop chandelier) para ejecutar la venta táctica."

        bench_label = a["bench"] if t not in ("MAG7",) else "QQQ"
        components = [
            {
                "key": key,
                "label": COMPONENT_LABELS[key],
                "weight": COMPONENT_WEIGHTS[key],
                "score": _f(last[f"c_{key}"], 0),
                "reading": _component_reading(key, last, bench_label),
            }
            for key in ("extension", "momentum", "parabolic", "relative", "context")
        ]

        price = _f(last["price"], 2)
        stop = _f(last["chandelier_stop"], 2)
        hi52 = valid["price"].iloc[-252:].max()
        kpis = {
            "dist_sma200_pct": dist200_now,
            "rsi14": _f(last["rsi14"], 0),
            "rsi14_weekly": _f(last.get("rsi14_weekly"), 0),
            "roc126_pct": _f(last["roc126_pct"], 1),
            "ret63_pct": _f(last["ret63_pct"], 1),
            "rs_vs_bench_pct": _f(last["rs_vs_bench_pct"], 1),
            "benchmark": bench_label,
            "chandelier_stop": stop,
            "stop_dist_pct": _f((stop / price - 1.0) * 100.0, 1) if (stop and price) else None,
            "drawdown_52w_pct": _f((float(last["price"]) / float(hi52) - 1.0) * 100.0, 1) if np.isfinite(hi52) and hi52 > 0 else None,
        }
        levels = _price_levels(valid)
        confirmation = {
            "confirmed": confirm,
            "below_sma20": bool(last["below_sma20"]),
            "rsi_divergence": bool(last["rsi_divergence"]),
            "below_stop": bool(last.get("below_stop", False)),
            "sma20": _f(last["sma20"], 2),
            "text": (
                "Confirmación de agotamiento presente: el impulso empieza a fallar."
                if confirm
                else "Sin confirmación de agotamiento: el impulso sigue intacto (no anticipar la venta táctica)."
            ),
        }
        assets_out.append(
            {
                "ticker": t,
                "name": ASSET_NAMES.get(t, t),
                "baskets": a["baskets"],
                "price": price,
                "euphoria_score": e_now,
                "euphoria_1m_delta": e_1m,
                "level": lvl_key,
                "level_label": lvl["label"] if lvl else "N/D",
                "level_tone": lvl["tone"] if lvl else "slate",
                "missing_confirmation": missing_conf,
                "action": action,
                "components": components,
                "kpis": kpis,
                "price_levels": levels,
                "confirmation": confirmation,
                "backtest": backtest_thresholds(valid, years=years),
                "strategy_comparison": compare_ladder_vs_hold(valid, macro_score=macro_s, effr=effr_s, years=years),
                "series": _series_points(valid),
            }
        )

    # Resumen (mantiene claves de LADDER + cuenta de rebuy)
    counts: dict[str, int] = {lv["key"]: 0 for lv in LADDER}
    counts["rebuy"] = 0
    for x in assets_out:
        if x["level"] in counts:
            counts[x["level"]] += 1

    scored_assets = [x for x in assets_out if x["euphoria_score"] is not None]
    top = sorted(scored_assets, key=lambda x: x["euphoria_score"], reverse=True)[:3]
    most_oversold = sorted(scored_assets, key=lambda x: x["euphoria_score"])[:3]
    in_trim = [x for x in assets_out if x["level"] in ("trim1", "trim2", "sell")]
    in_rebuy = [x for x in assets_out if x["level"] == "rebuy"]

    if not assets_out:
        headline = "Sin datos de precios para Mag7 y semiconductores."
    elif in_trim:
        names = ", ".join(x["ticker"] for x in sorted(in_trim, key=lambda x: -(x["euphoria_score"] or 0))[:5])
        headline = (
            f"{len(in_trim)} de {len(assets_out)} activos en zona de recorte ({names}): ejecutar la escalera conservadora "
            "(10% / 15% / 20%) y mantener siempre el núcleo del 55%."
        )
    elif counts["watch"]:
        names = ", ".join(x["ticker"] for x in assets_out if x["level"] == "watch")
        headline = f"Ningún activo en recorte todavía; {counts['watch']} en vigilancia ({names}): congelar compras nuevas y subir stops."
    elif in_rebuy:
        names = ", ".join(x["ticker"] for x in sorted(in_rebuy, key=lambda x: x["euphoria_score"] or 99)[:5])
        headline = (
            f"Sin euforia: {len(in_rebuy)} de {len(assets_out)} activos en Zona de Recompra ({names}). "
            "No toca vender; preparar recompra/acumulación escalonada conforme se confirme suelo en la Sección 1."
        )
    else:
        headline = "Ningún activo muestra euforia ni castigo extremo: mantener posiciones núcleo sin sobreoperar."

    baskets = {}
    for b, label, members in (("mag7", "Magnificent 7", MAG7_TICKERS), ("semis", "Semiconductores", SEMIS_TICKERS)):
        vals = [x["euphoria_score"] for x in assets_out if b in x["baskets"] and x["ticker"] != "MAG7" and x["euphoria_score"] is not None]
        baskets[b] = {
            "label": label,
            "tickers": list(members),
            "avg_euphoria": _f(np.mean(vals), 1) if vals else None,
            "max_euphoria": _f(np.max(vals), 1) if vals else None,
        }

    return {
        "as_of_date": as_of,
        "profile": "conservadora",
        "profile_label": "Escalera conservadora (10% / 15% / 20% · núcleo ≥ 55%)",
        "ladder": LADDER,
        "core_pct": CORE_PCT,
        "component_weights": COMPONENT_WEIGHTS,
        "macro_context": {
            "growth_macro_score": score_now,
            "vxn": _f(last_ctx["vxn"], 1) if last_ctx is not None else None,
            "qqqe_qqq_roc_3m_pct": _f(last_ctx["conc"], 1) if last_ctx is not None else None,
            "tech_alert_active": ew_now,
            "gate_active": gate_now,
            "context_score": ctx_now,
            "text": ctx_text,
        },
        "baskets": baskets,
        "summary": {
            "counts": counts,
            "trim_count": len(in_trim),
            "rebuy_count": len(in_rebuy),
            "top": [{"ticker": x["ticker"], "euphoria_score": x["euphoria_score"], "level_label": x["level_label"]} for x in top],
            "most_oversold": [
                {"ticker": x["ticker"], "euphoria_score": x["euphoria_score"], "dist_sma200_pct": x["kpis"]["dist_sma200_pct"]}
                for x in most_oversold
            ],
            "headline": headline,
        },
        "assets": assets_out,
        "disclaimer": "Herramienta informativa y educativa; no constituye asesoramiento financiero ni recomendación personalizada.",
    }
