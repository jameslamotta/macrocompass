"""Motor de ingesta de datos (FRED API + fallback CSV público y Yahoo Finance) con alineación causal."""

from __future__ import annotations

import io
import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf

from app.config import (
    ALL_MARKET_TICKERS,
    BENCHMARK_INDICES,
    EQUITY_ETFS,
    EUPHORIA_EXTRA_TICKERS,
    EUPHORIA_FRED_SERIES,
    FRED_SERIES,
    FX_TICKERS,
    VOL_INDICES,
    get_env_settings,
    load_weights_config,
)
from app.database import MacroDatabase

logger = logging.getLogger(__name__)

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
DEFAULT_START_DATE = "2006-01-01"
FRED_START_DATE = "2004-01-01"


def fetch_fred_csv(series_id: str, timeout: int = 15) -> pd.Series:
    """Descarga una serie de FRED mediante su endpoint CSV público sin necesidad de API Key."""
    url = FRED_CSV_URL.format(series_id=series_id)
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.get(
                url,
                timeout=timeout,
                headers={"User-Agent": "curl/8.5.0", "Accept": "text/csv,*/*"},
            )
            resp.raise_for_status()
            df = pd.read_csv(io.StringIO(resp.text))
            if df.shape[1] < 2:
                raise ValueError(f"Respuesta CSV inesperada de FRED para {series_id}")
            date_col = df.columns[0]
            val_col = df.columns[1]
            dates = pd.to_datetime(df[date_col], errors="coerce")
            vals = pd.to_numeric(df[val_col], errors="coerce")
            series = pd.Series(vals.values, index=dates, name=series_id, dtype=float)
            series = series[~series.index.isna()].dropna().sort_index()
            series = series[~series.index.duplicated(keep="last")]
            return series
        except Exception as exc:
            last_exc = exc
            logger.warning("Intento %d fallido descargando FRED %s: %s", attempt + 1, series_id, exc)
    assert last_exc is not None
    raise last_exc


def fetch_fred_series(
    series_id: str,
    api_key: str | None = None,
    start_date: str = FRED_START_DATE,
) -> tuple[pd.Series, str]:
    """Obtiene una serie de FRED usando fredapi si hay clave y haciendo fallback automático al CSV público."""
    if api_key:
        try:
            from fredapi import Fred

            fred = Fred(api_key=api_key)
            raw = fred.get_series(series_id, observation_start=start_date)
            series = pd.to_numeric(raw, errors="coerce").dropna().sort_index()
            series.index = pd.to_datetime(series.index)
            series.name = series_id
            series = series[~series.index.duplicated(keep="last")]
            if not series.empty:
                return series, "fred_api"
        except Exception as exc:
            logger.warning(
                "FRED API falló para %s (%s); usando fallback CSV público.",
                series_id,
                exc,
            )

    series = fetch_fred_csv(series_id)
    series = series[series.index >= pd.Timestamp(start_date)]
    return series, "fred_csv_fallback"


def _extract_close_from_yf(df: pd.DataFrame, ticker: str) -> pd.Series:
    """Extrae de forma segura la serie de cierre de un DataFrame de yfinance (single o MultiIndex)."""
    if df is None or df.empty:
        return pd.Series(dtype=float, name=ticker)

    if isinstance(df.columns, pd.MultiIndex):
        # yfinance >= 0.2.50 devuelve (Price, Ticker) o (Ticker, Price)
        if ticker in df.columns.get_level_values(-1):
            sub = df.xs(ticker, axis=1, level=-1)
        elif ticker in df.columns.get_level_values(0):
            sub = df.xs(ticker, axis=1, level=0)
        else:
            return pd.Series(dtype=float, name=ticker)
        col = "Close" if "Close" in sub.columns else ("Adj Close" if "Adj Close" in sub.columns else sub.columns[0])
        s = sub[col]
    else:
        col = "Close" if "Close" in df.columns else ("Adj Close" if "Adj Close" in df.columns else df.columns[0])
        s = df[col]

    s = pd.to_numeric(s, errors="coerce").dropna().sort_index()
    idx = pd.to_datetime(s.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    s = s[~s.index.duplicated(keep="last")]
    s.name = ticker
    return s


def fetch_yfinance_tickers(
    tickers: tuple[str, ...],
    start_date: str = DEFAULT_START_DATE,
    auto_adjust: bool = True,
) -> dict[str, pd.Series]:
    """Descarga precios históricos de Yahoo Finance por bloques con fallback por ticker individual."""
    import time

    results: dict[str, pd.Series] = {}
    if not tickers:
        return results

    chunk_size = 16
    for i in range(0, len(tickers), chunk_size):
        chunk = tickers[i : i + chunk_size]
        if i > 0:
            time.sleep(0.6)
        try:
            batch = yf.download(
                list(chunk),
                start=start_date,
                auto_adjust=auto_adjust,
                progress=False,
                threads=False,
            )
            for t in chunk:
                s = _extract_close_from_yf(batch, t)
                if not s.empty:
                    results[t] = s
        except Exception as exc:
            logger.warning("Descarga en lote de yfinance falló (%s); reintentando por ticker.", exc)

    # Fallback individual con pausa breve para tickers que hayan faltado en el lote
    missing = [t for t in tickers if t not in results or results[t].empty]
    for t in missing:
        for attempt in range(2):
            time.sleep(0.8 * (attempt + 1))
            try:
                single = yf.download(
                    t,
                    start=start_date,
                    auto_adjust=auto_adjust,
                    progress=False,
                    threads=False,
                )
                s = _extract_close_from_yf(single, t)
                if not s.empty:
                    results[t] = s
                    break
            except Exception as exc:
                logger.error("Error descargando ticker %s desde yfinance (intento %d): %s", t, attempt + 1, exc)
        # Respaldo adicional via Ticker.history() ante errores transitorios de yf.download
        if t not in results or results[t].empty:
            time.sleep(1.0)
            try:
                hist = yf.Ticker(t).history(start=start_date, auto_adjust=auto_adjust)
                s = _extract_close_from_yf(hist, t)
                if not s.empty:
                    results[t] = s
            except Exception as exc:
                logger.error("Error en fallback Ticker.history para %s: %s", t, exc)

    return results


def apply_publication_lag(
    series: pd.Series,
    unit: str = "business_days",
    lag: int = 0,
) -> pd.Series:
    """Desplaza el índice temporal hacia adelante según el retardo oficial de publicación.

    Garantiza que una serie macro solo está disponible en el calendario bursátil a partir
    de la fecha real en que el mercado pudo conocerla (sin look-ahead bias).
    """
    if series.empty:
        return series.copy()

    s = series.sort_index().copy()
    s.index = pd.to_datetime(s.index).normalize()
    if lag > 0:
        if unit == "business_days":
            s.index = s.index + pd.offsets.BDay(lag)
        elif unit == "calendar_days":
            s.index = s.index + pd.Timedelta(days=lag)
        else:
            raise ValueError(f"Unidad de lag no soportada: {unit}")
    s = s[~s.index.duplicated(keep="last")]
    return s


_NY_TZ = ZoneInfo("America/New_York")
_MONTHS_ES_SHORT = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def is_fetched_after_ny_close(
    as_of_date: str | None,
    fetched_utc: str | None,
) -> bool | None:
    """Indica si `fetched_utc` ocurrió tras el cierre oficial de NY (16:15 ET) de `as_of_date`."""
    if not as_of_date or not fetched_utc:
        return None
    try:
        as_of_d = datetime.strptime(str(as_of_date)[:10], "%Y-%m-%d").date()
        raw_ts = str(fetched_utc).strip()
        if raw_ts.endswith("Z"):
            raw_ts = raw_ts[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw_ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_ny = dt.astimezone(_NY_TZ)
    except ValueError:
        return None
    if dt_ny.date() > as_of_d:
        return True
    if dt_ny.date() == as_of_d and (dt_ny.hour, dt_ny.minute) >= (16, 15):
        return True
    return False


def _fmt_short_date_es(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    parts = str(iso_date)[:10].split("-")
    if len(parts) != 3:
        return iso_date
    return f"{parts[2]}/{parts[1]}"


def _fmt_month_es(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    parts = str(iso_date)[:10].split("-")
    if len(parts) != 3:
        return None
    try:
        m_idx = int(parts[1]) - 1
    except ValueError:
        return None
    if not (0 <= m_idx < 12):
        return None
    return _MONTHS_ES_SHORT[m_idx]


def _fmt_quarter_es(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    parts = str(iso_date)[:10].split("-")
    if len(parts) != 3:
        return None
    try:
        m_num = int(parts[1])
    except ValueError:
        return None
    q = (m_num - 1) // 3 + 1
    return f"Q{q}"


def _days_between_iso(as_of_iso: str | None, other_iso: str | None) -> int | None:
    if not as_of_iso or not other_iso:
        return None
    try:
        a = pd.Timestamp(str(as_of_iso)[:10])
        b = pd.Timestamp(str(other_iso)[:10])
        return max(0, int((a - b).days))
    except Exception:
        return None


def build_data_quality_metadata(
    as_of_date: str | None,
    last_fetched_utc: str | None,
    series_freshness: dict[str, dict[str, Any]],
    credit_history: dict[str, Any],
    live_unlocked_series: list[str] | None = None,
) -> dict[str, Any]:
    """Resume frescura nativa real por bloque y estado intradía/cierre NY para UI y caché LLM."""
    unlocked = sorted(dict.fromkeys(str(s) for s in (live_unlocked_series or []) if s))
    after_close = is_fetched_after_ny_close(as_of_date, last_fetched_utc)

    def _max_dt(sid: str) -> str | None:
        entry = series_freshness.get(sid) or {}
        val = entry.get("max_date")
        return str(val)[:10] if val else None

    def _latest_of(sids: tuple[str, ...]) -> str | None:
        dates = [d for d in (_max_dt(s) for s in sids) if d]
        return max(dates) if dates else None

    def _oldest_of(sids: tuple[str, ...]) -> str | None:
        dates = [d for d in (_max_dt(s) for s in sids) if d]
        return min(dates) if dates else None

    # 1. Mercado y Volatilidad (Yahoo Finance)
    mkt_dt = _latest_of(("QQQ", "SPY", "^VXN")) or as_of_date
    mkt_lag = _days_between_iso(as_of_date, mkt_dt)
    mkt_group = {
        "id": "market",
        "label": "Mercado y Vol.",
        "latest_date": mkt_dt,
        "period_label": _fmt_short_date_es(mkt_dt) or "N/D",
        "lag_days": mkt_lag,
        "status": "fresh" if (mkt_lag is not None and mkt_lag <= 1) else "lagged",
        "detail": "Precios ETFs, amplitud, ^VXN, VIX, Cobre/Oro y dólar al cierre de NY.",
        "caveat": None,
    }

    # 2. Crédito OAS y Tipos diarios (FRED)
    rc_dt = _latest_of(("BAMLH0A0HYM2", "DFII10", "DGS2")) or _max_dt("BAA10Y")
    rc_lag = _days_between_iso(as_of_date, rc_dt)
    rc_caveat = None
    if credit_history.get("is_limited_csv_window"):
        span = credit_history.get("span_years")
        span_txt = f"{span}A" if span else "3A"
        rc_caveat = (
            f"OAS en ventana {span_txt} · contraste 10A vía Baa−10Y"
            if credit_history.get("baa10y_span_years")
            else f"OAS en ventana limitada ({span_txt})"
        )
    rc_group = {
        "id": "rates_credit",
        "label": "Crédito OAS y Tipos",
        "latest_date": rc_dt,
        "period_label": (
            f"{_fmt_short_date_es(rc_dt)} (T-1)"
            if (rc_dt and rc_lag is not None and rc_lag >= 1)
            else (_fmt_short_date_es(rc_dt) or "N/D")
        ),
        "lag_days": rc_lag,
        "status": "fresh" if rc_lag == 0 else ("t_minus_1" if (rc_lag is not None and rc_lag <= 3) else "lagged"),
        "detail": "FRED diario: DFII10, DGS2, T5YIE, OAS (HY/BBB/CCC) y Baa−10Y.",
        "caveat": rc_caveat,
    }

    # 3. Macro Semanal (WEI, ICSA, CCSA, WALCL, STLFSI4, NFCI)
    wk_dt = _latest_of(("WEI", "ICSA", "CCSA", "WALCL", "STLFSI4", "NFCI"))
    wk_lag = _days_between_iso(as_of_date, wk_dt)
    wk_parts = []
    for code, sid in (("WEI", "WEI"), ("ICSA", "ICSA"), ("CCSA", "CCSA"), ("Fed", "WALCL"), ("FSI", "STLFSI4")):
        sd = _fmt_short_date_es(_max_dt(sid))
        if sd:
            wk_parts.append(f"{code} {sd}")
    wk_group = {
        "id": "weekly_macro",
        "label": "Macro Semanal",
        "latest_date": wk_dt,
        "period_label": _fmt_short_date_es(wk_dt) or "N/D",
        "lag_days": wk_lag,
        "status": "weekly" if (wk_lag is not None and wk_lag <= 10) else "lagged",
        "detail": " · ".join(wk_parts) if wk_parts else "Series semanales FRED.",
        "caveat": None,
    }

    # 4. Macro Mensual / Trimestral
    mo_sids = ("PCEPILFE", "CPILFESL", "CFNAIMA3", "INDPRO", "PERMIT", "SAHMREALTIME", "DRTSCILM")
    mo_latest = _latest_of(("PCEPILFE", "CPILFESL", "CFNAIMA3", "INDPRO", "PERMIT", "SAHMREALTIME"))
    mo_oldest = _oldest_of(mo_sids)
    mo_lag = _days_between_iso(as_of_date, mo_oldest or mo_latest)

    pce_m = _fmt_month_es(_max_dt("PCEPILFE"))
    cpi_m = _fmt_month_es(_max_dt("CPILFESL"))
    ind_m = _fmt_month_es(_max_dt("INDPRO"))
    cfn_m = _fmt_month_es(_max_dt("CFNAIMA3"))
    prm_m = _fmt_month_es(_max_dt("PERMIT"))
    sloos_q = _fmt_quarter_es(_max_dt("DRTSCILM"))

    pl_bits: list[str] = []
    if pce_m:
        pl_bits.append(f"PCE {pce_m}")
    if cpi_m and ind_m and cpi_m == ind_m:
        pl_bits.append(f"CPI/INDPRO {cpi_m}")
    else:
        if cpi_m:
            pl_bits.append(f"CPI {cpi_m}")
        if ind_m:
            pl_bits.append(f"INDPRO {ind_m}")
    if cfn_m and cfn_m != pce_m:
        pl_bits.append(f"CFNAI {cfn_m}")
    if sloos_q:
        pl_bits.append(f"SLOOS {sloos_q}")

    det_bits: list[str] = []
    for lbl, sid, is_q in (
        ("Core PCE", "PCEPILFE", False),
        ("Core CPI", "CPILFESL", False),
        ("CFNAI", "CFNAIMA3", False),
        ("INDPRO", "INDPRO", False),
        ("Permisos", "PERMIT", False),
        ("Sahm", "SAHMREALTIME", False),
        ("SLOOS", "DRTSCILM", True),
    ):
        raw_d = _max_dt(sid)
        tok = _fmt_quarter_es(raw_d) if is_q else _fmt_month_es(raw_d)
        if tok and raw_d:
            det_bits.append(f"{lbl} {tok} ({raw_d[:4]})")
    if prm_m and not det_bits:
        det_bits.append(f"Permisos {prm_m}")

    mo_group = {
        "id": "monthly_macro",
        "label": "Macro Mensual / Trim.",
        "latest_date": mo_latest,
        "period_label": " · ".join(pl_bits) if pl_bits else (_fmt_short_date_es(mo_latest) or "N/D"),
        "lag_days": mo_lag,
        "status": "lagged" if (mo_lag is not None and mo_lag > 35) else "fresh",
        "detail": " · ".join(det_bits) if det_bits else "Publicaciones mensuales/trimestrales FRED.",
        "caveat": (
            f"Integrados sin retardo artificial en la lectura actual: {', '.join(unlocked)}"
            if unlocked
            else None
        ),
    }

    return {
        "as_of_date": as_of_date,
        "last_fetched_utc": last_fetched_utc,
        "fetched_after_ny_close": after_close,
        "live_unlocked_series": unlocked,
        "groups": [mkt_group, rc_group, wk_group, mo_group],
    }


def align_series_to_calendar(
    series: pd.Series,
    trading_calendar: pd.DatetimeIndex,
    lag_spec: dict[str, Any] | None = None,
    live_as_of: pd.Timestamp | None = None,
    unlocked_out: list[str] | None = None,
    unlock_label: str | None = None,
    ffill_limit: int | None = None,
) -> pd.Series:
    """Alinea una serie de cualquier frecuencia al calendario bursátil usando solo ffill() causal.

    Nunca utiliza bfill() ni observaciones posteriores a la fecha t. Si se proporciona
    `live_as_of`, desbloquea únicamente en esa fecha final las observaciones ya publicadas
    (`obs_date <= live_as_of`) cuyo lag estático de backtest aún las ocultaba (`shifted > live_as_of`).
    """
    if trading_calendar.empty:
        return pd.Series(dtype=float, name=series.name)
    if series.empty:
        return pd.Series(float("nan"), index=trading_calendar, name=series.name, dtype=float)

    unit = (lag_spec or {}).get("unit", "business_days")
    lag = int((lag_spec or {}).get("lag", 0))
    clean = series.sort_index().copy()
    clean.index = pd.to_datetime(clean.index).normalize()
    clean = clean[~clean.index.duplicated(keep="last")]
    raw_dates = clean.index

    shifted = apply_publication_lag(clean, unit=unit, lag=lag)
    if live_as_of is not None and lag > 0 and not clean.empty:
        live_ts = pd.Timestamp(live_as_of).normalize()
        # Reconstruir desplazamiento 1:1 contra raw_dates para poder detectar observaciones ya publicadas
        shifted_raw_idx = (
            raw_dates + pd.offsets.BDay(lag)
            if unit == "business_days"
            else raw_dates + pd.Timedelta(days=lag)
        )
        unlock_mask = (raw_dates <= live_ts) & (shifted_raw_idx > live_ts)
        if bool(unlock_mask.any()):
            adj_idx = pd.DatetimeIndex(
                [live_ts if flag else ts for flag, ts in zip(unlock_mask, shifted_raw_idx)]
            )
            shifted = pd.Series(clean.to_numpy(dtype=float), index=adj_idx, name=clean.name, dtype=float)
            shifted = shifted.sort_index()
            shifted = shifted[~shifted.index.duplicated(keep="last")]
            if unlocked_out is not None:
                lbl = unlock_label if unlock_label is not None else (str(series.name) if series.name else "")
                if lbl and not lbl.startswith("_native_") and lbl not in unlocked_out:
                    unlocked_out.append(lbl)

    union_idx = shifted.index.union(trading_calendar).sort_values()
    aligned = shifted.reindex(union_idx).ffill(limit=ffill_limit).reindex(trading_calendar)
    aligned.name = series.name
    return aligned


def align_all_to_trading_calendar(
    market_series: dict[str, pd.Series],
    fred_series: dict[str, pd.Series],
    publication_lags: dict[str, dict[str, Any]] | None = None,
    live_as_of: pd.Timestamp | None = None,
    unlocked_out: list[str] | None = None,
) -> pd.DataFrame:
    """Construye el DataFrame maestro diario alineado al calendario de SPY/QQQ sin look-ahead bias."""
    ref_ticker = "SPY" if "SPY" in market_series and not market_series["SPY"].empty else "QQQ"
    if ref_ticker not in market_series or market_series[ref_ticker].empty:
        raise ValueError("No se encontraron datos de calendario maestro (SPY/QQQ).")

    calendar = pd.DatetimeIndex(sorted(market_series[ref_ticker].dropna().index.unique()))
    lags = publication_lags or {}
    columns: dict[str, pd.Series] = {}

    for ticker, s in market_series.items():
        # Para activos bursátiles usamos ffill(limit=5) para puentear festivos sin propagar tickers rotos
        columns[ticker] = align_series_to_calendar(
            s,
            calendar,
            lag_spec={"unit": "business_days", "lag": 0},
            ffill_limit=5,
        )

    for sid, s in fred_series.items():
        columns[sid] = align_series_to_calendar(
            s,
            calendar,
            lag_spec=lags.get(sid),
            live_as_of=live_as_of,
            unlocked_out=unlocked_out,
            unlock_label=sid,
        )

    # Derivadas mensuales sobre malla nativa MS (sin diente de sierra ni desfase por lagunas BLS)
    monthly_specs = (
        ("_native_core_pce_yoy_pct", "PCEPILFE", 12, 1.0),
        ("_native_core_pce_3m_ann_pct", "PCEPILFE", 3, 4.0),
        ("_native_core_cpi_yoy_pct", "CPILFESL", 12, 1.0),
        ("_native_core_cpi_3m_ann_pct", "CPILFESL", 3, 4.0),
        ("_native_indpro_yoy_pct", "INDPRO", 12, 1.0),
        ("_native_permit_yoy_pct", "PERMIT", 12, 1.0),
        ("_native_semis_ip_yoy_pct", "IPG3344S", 12, 1.0),
    )
    for out_col, sid, months_back, ann_pow in monthly_specs:
        if sid not in fred_series:
            continue
        s = pd.to_numeric(fred_series[sid], errors="coerce").dropna().sort_index()
        if s.empty:
            continue
        s.index = pd.to_datetime(s.index).to_period("M").to_timestamp()
        s = s[~s.index.duplicated(keep="last")]
        full_ms = pd.date_range(s.index.min(), s.index.max(), freq="MS")
        sf = s.reindex(full_ms)
        denom = sf.shift(months_back).replace(0.0, np.nan)
        ratio = sf / denom
        rate = pd.Series(
            np.where(ratio.notna() & (ratio > 0.0), (np.power(ratio, ann_pow) - 1.0) * 100.0, np.nan),
            index=full_ms,
            dtype=float,
            name=out_col,
        )
        columns[out_col] = align_series_to_calendar(
            rate.dropna(),
            calendar,
            lag_spec=lags.get(sid),
            live_as_of=live_as_of,
            unlocked_out=unlocked_out,
            unlock_label=sid,
        )

    # Diferencial de política monetaria (DGS2 - EFFR) sobre intersección exacta de fechas nativas
    if "DGS2" in fred_series and "EFFR" in fred_series:
        dgs2_n = pd.to_numeric(fred_series["DGS2"], errors="coerce").dropna().sort_index()
        effr_n = pd.to_numeric(fred_series["EFFR"], errors="coerce").dropna().sort_index()
        if not dgs2_n.empty and not effr_n.empty:
            dgs2_n.index = pd.to_datetime(dgs2_n.index).normalize()
            effr_n.index = pd.to_datetime(effr_n.index).normalize()
            dgs2_n = dgs2_n[~dgs2_n.index.duplicated(keep="last")]
            effr_n = effr_n[~effr_n.index.duplicated(keep="last")]
            common_idx = dgs2_n.index.intersection(effr_n.index)
            if not common_idx.empty:
                pol_nat = ((dgs2_n.loc[common_idx] - effr_n.loc[common_idx]) * 100.0).dropna()
                pol_nat.name = "policy_spread_bp"
                pol_lag = max(
                    int((lags.get("DGS2") or {}).get("lag", 0)),
                    int((lags.get("EFFR") or {}).get("lag", 0)),
                )
                columns["_native_policy_spread_bp"] = align_series_to_calendar(
                    pol_nat,
                    calendar,
                    lag_spec={"unit": "business_days", "lag": pol_lag},
                    live_as_of=live_as_of,
                    unlocked_out=unlocked_out,
                    unlock_label="EFFR",
                )

    df = pd.DataFrame(columns, index=calendar)
    df.index.name = "date"
    return df


class DataRepository:
    """Orquesta caché SQLite, refresco incremental y construcción del DataFrame alineado."""

    def __init__(self, db: MacroDatabase | None = None) -> None:
        self.env = get_env_settings()
        self.cfg = load_weights_config()
        self.db = db or MacroDatabase(self.env["db_path"])

    def _is_fresh(self, source: str, series_id: str, ttl_hours: float) -> bool:
        meta = self.db.get_meta(source, series_id)
        if not meta or meta["row_count"] <= 0:
            return False
        try:
            fetched = datetime.fromisoformat(meta["last_fetched_utc"])
        except ValueError:
            return False
        age = datetime.now(timezone.utc) - fetched
        return age < timedelta(hours=ttl_hours)

    def refresh_all(self, force: bool = False) -> dict[str, Any]:
        """Actualiza en SQLite las series de FRED y Yahoo Finance que estén caducadas o si force=True."""
        ttl = 0.0 if force else float(self.env["cache_ttl_hours"])
        api_key = self.env["fred_api_key"]

        fred_modes: dict[str, str] = {}
        refreshed_fred: list[str] = []
        errors: list[str] = []

        for sid in (*FRED_SERIES, *EUPHORIA_FRED_SERIES):
            if not force and self._is_fresh("fred", sid, ttl):
                meta = self.db.get_meta("fred", sid)
                fred_modes[sid] = meta["fetch_mode"] if meta else "cache"
                continue
            try:
                series, mode = fetch_fred_series(sid, api_key=api_key, start_date=FRED_START_DATE)
                self.db.upsert_series("fred", sid, series, fetch_mode=mode)
                fred_modes[sid] = mode
                refreshed_fred.append(sid)
            except Exception as exc:
                logger.error("Error refrescando FRED %s: %s", sid, exc)
                errors.append(f"FRED:{sid}: {exc}")

        stale_equities = tuple(
            t for t in (*EQUITY_ETFS, *EUPHORIA_EXTRA_TICKERS) if force or not self._is_fresh("yfinance", t, ttl)
        )
        stale_vols = tuple(
            t for t in (*VOL_INDICES, *FX_TICKERS, *BENCHMARK_INDICES) if force or not self._is_fresh("yfinance", t, ttl)
        )
        refreshed_yf: list[str] = []

        if stale_equities:
            fetched_eq = fetch_yfinance_tickers(stale_equities, start_date=DEFAULT_START_DATE, auto_adjust=True)
            for t, s in fetched_eq.items():
                self.db.upsert_series("yfinance", t, s, fetch_mode="yfinance_adj")
                refreshed_yf.append(t)
            for t in stale_equities:
                if t not in fetched_eq:
                    errors.append(f"YF:{t}: sin datos")

        if stale_vols:
            fetched_vol = fetch_yfinance_tickers(stale_vols, start_date=DEFAULT_START_DATE, auto_adjust=False)
            for t, s in fetched_vol.items():
                self.db.upsert_series("yfinance", t, s, fetch_mode="yfinance_spot")
                refreshed_yf.append(t)
            for t in stale_vols:
                if t not in fetched_vol:
                    errors.append(f"YF:{t}: sin datos")

        return {
            "refreshed_fred": refreshed_fred,
            "refreshed_yfinance": refreshed_yf,
            "fred_modes": fred_modes,
            "errors": errors,
        }

    def load_aligned_dataframe(
        self,
        refresh_if_stale: bool = True,
        force_refresh: bool = False,
        use_live_latest: bool = True,
    ) -> tuple[pd.DataFrame, dict[str, Any]]:
        """Devuelve el DataFrame maestro diario y metadatos de fuentes/frescura."""
        refresh_info = {"refreshed_fred": [], "refreshed_yfinance": [], "errors": []}
        if refresh_if_stale or force_refresh:
            refresh_info = self.refresh_all(force=force_refresh)

        market_data: dict[str, pd.Series] = {}
        for t in ALL_MARKET_TICKERS:
            market_data[t] = self.db.load_series("yfinance", t)
        for t in (*EUPHORIA_EXTRA_TICKERS, *FX_TICKERS, *BENCHMARK_INDICES):
            s = self.db.load_series("yfinance", t)
            if not s.empty:
                market_data[t] = s

        fred_data: dict[str, pd.Series] = {}
        for sid in FRED_SERIES:
            fred_data[sid] = self.db.load_series("fred", sid)
        for sid in EUPHORIA_FRED_SERIES:
            s = self.db.load_series("fred", sid)
            if not s.empty:
                fred_data[sid] = s

        live_as_of: pd.Timestamp | None = None
        if use_live_latest:
            ref_s = market_data.get("SPY")
            if ref_s is None or ref_s.dropna().empty:
                ref_s = market_data.get("QQQ")
            if ref_s is not None and not ref_s.dropna().empty:
                live_as_of = pd.Timestamp(ref_s.dropna().index.max()).normalize()

        unlocked_series: list[str] = []
        df = align_all_to_trading_calendar(
            market_series=market_data,
            fred_series=fred_data,
            publication_lags=self.cfg.get("publication_lags", {}),
            live_as_of=live_as_of,
            unlocked_out=unlocked_series,
        )

        meta_rows = self.db.get_all_meta()
        fred_meta = {m["series_id"]: m for m in meta_rows if m["source"] == "fred"}
        series_freshness: dict[str, dict[str, Any]] = {
            m["series_id"]: {
                "source": m["source"],
                "max_date": m.get("max_date"),
                "min_date": m.get("min_date"),
            }
            for m in meta_rows
        }
        any_api = any(m.get("fetch_mode") == "fred_api" for m in fred_meta.values())
        any_csv = any(m.get("fetch_mode") == "fred_csv_fallback" for m in fred_meta.values())
        fred_source_mode = "fred_api" if (any_api and not any_csv) else ("mixed" if any_api else "fred_csv_fallback")

        hy_meta = fred_meta.get("BAMLH0A0HYM2", {})
        bbb_meta = fred_meta.get("BAMLC0A4CBBB", {})
        ccc_meta = fred_meta.get("BAMLH0A3HYC", {})
        baa_meta = fred_meta.get("BAA10Y", {})
        last_updated = max((m["last_fetched_utc"] for m in meta_rows), default=None)

        def _span_years(meta_entry: dict[str, Any]) -> int | None:
            if not (meta_entry.get("min_date") and meta_entry.get("max_date")):
                return None
            try:
                days_span = (
                    pd.Timestamp(meta_entry["max_date"]) - pd.Timestamp(meta_entry["min_date"])
                ).days
                return max(1, round(days_span / 365.25))
            except Exception:
                return None

        hy_span_years = _span_years(hy_meta)
        baa10y_span_years = _span_years(baa_meta)
        as_of_iso = df.index[-1].strftime("%Y-%m-%d") if not df.empty else None
        credit_history = {
            "hy_min_date": hy_meta.get("min_date"),
            "hy_max_date": hy_meta.get("max_date"),
            "bbb_min_date": bbb_meta.get("min_date"),
            "bbb_max_date": bbb_meta.get("max_date"),
            "ccc_min_date": ccc_meta.get("min_date"),
            "ccc_max_date": ccc_meta.get("max_date"),
            "baa10y_min_date": baa_meta.get("min_date"),
            "baa10y_max_date": baa_meta.get("max_date"),
            "baa10y_span_years": baa10y_span_years,
            "span_years": hy_span_years,
            "is_limited_csv_window": (hy_span_years is not None and hy_span_years < 5)
            or fred_source_mode != "fred_api",
        }
        data_quality = build_data_quality_metadata(
            as_of_date=as_of_iso,
            last_fetched_utc=last_updated,
            series_freshness=series_freshness,
            credit_history=credit_history,
            live_unlocked_series=unlocked_series,
        )

        metadata = {
            "fred_source_mode": fred_source_mode,
            "last_fetched_utc": last_updated,
            "as_of_date": as_of_iso,
            "credit_history": credit_history,
            "series_freshness": series_freshness,
            "data_quality": data_quality,
            "refresh_errors": refresh_info.get("errors", []),
        }
        return df, metadata
