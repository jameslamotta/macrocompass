"""Configuración centralizada de MacroCompass V2 (.env + config/weights.yaml)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "weights.yaml"
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "macrocompass.db"

# Cargar variables de entorno desde raíz del proyecto y/o backend/
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)

FRED_SERIES: tuple[str, ...] = (
    # M1: Liquidez y condiciones financieras
    "WALCL",
    "WTREGEN",
    "RRPONTSYD",
    "NFCI",
    # M2: Política monetaria y tipos reales
    "DFII10",
    "T10Y2Y",
    "EFFR",
    "DGS2",
    # M3: Crecimiento económico, actividad y empleo
    "SAHMREALTIME",
    "CFNAIMA3",
    "INDPRO",
    "ICSA",
    "CCSA",
    "PERMIT",
    "WEI",
    # M4: Inflación y expectativas
    "PCEPILFE",
    "CPILFESL",
    "T5YIE",
    "T10YIE",
    "T5YIFR",
    # M5: Estrés crediticio y financiero
    "BAMLH0A0HYM2",
    "BAMLC0A4CBBB",
    "BAMLH0A3HYC",
    "BAA10Y",
    "STLFSI4",
    "DRTSCILM",
)

SECTOR_ETFS: tuple[str, ...] = (
    "XLK",
    "XLF",
    "XLV",
    "XLY",
    "XLP",
    "XLE",
    "XLI",
    "XLB",
    "XLU",
    "XLRE",
    "XLC",
)

CYCLICAL_ETFS: tuple[str, ...] = ("XLY", "XLI", "XLF", "XLK", "XLB", "XLC")
DEFENSIVE_ETFS: tuple[str, ...] = ("XLP", "XLU", "XLV")

# Credit Market Technicals (crédito relativo a Treasuries) y Equity vs Bond
CREDIT_AND_BOND_ETFS: tuple[str, ...] = ("HYG", "LQD", "EMB", "IEF", "TLT")

# Amplitud Global sin solapamientos: 12 mercados individuales (sin SPY/EFA/EEM/VGK duplicados)
GLOBAL_BREADTH_ETFS: tuple[str, ...] = (
    "EWU",
    "EWG",
    "EWQ",
    "EWJ",
    "FXI",
    "EWY",
    "EWT",
    "EWZ",
    "EWC",
    "EWA",
    "INDA",
    "EWW",
)

# Contexto global en tiempo real: Dólar EE. UU. (UUP) y ratio Cobre/Oro (CPER / GLD)
GLOBAL_CONTEXT_ETFS: tuple[str, ...] = ("UUP", "CPER", "GLD")

# Lista deduplicada de todos los ETFs ajustados por dividendos
# (conserva VGK como fallback de ^STOXX, EEM para M9 y añade IWM para M9 Small vs Large)
EQUITY_ETFS: tuple[str, ...] = tuple(
    dict.fromkeys(
        (
            "QQQ",
            "SMH",
            "SPY",
            "IWM",
            "IWF",
            "IWD",
            "RSP",
            "QQQE",
            "VGK",
            "EEM",
            *SECTOR_ETFS,
            *CREDIT_AND_BOND_ETFS,
            *GLOBAL_BREADTH_ETFS,
            *GLOBAL_CONTEXT_ETFS,
        )
    )
)

VOL_INDICES: tuple[str, ...] = ("^VXN", "^VIX", "^VIX3M")

ALL_MARKET_TICKERS: tuple[str, ...] = (*EQUITY_ETFS, *VOL_INDICES)

# Módulo «Venta en Euforia»: Mag7 y Semiconductores (fuera del scoring principal)
MAG7_TICKERS: tuple[str, ...] = ("NVDA", "GOOGL", "AMZN", "META", "TSLA", "NBIS", "BN", "TEM", "LMND", "COIN")
SEMIS_TICKERS: tuple[str, ...] = ("SMH", "SOXX", "NVDA", "TSM", "AMD", "ASML", "MU", "MRVL")
EUPHORIA_TICKERS: tuple[str, ...] = tuple(dict.fromkeys((*MAG7_TICKERS, *SEMIS_TICKERS)))
EUPHORIA_EXTRA_TICKERS: tuple[str, ...] = tuple(t for t in EUPHORIA_TICKERS if t not in EQUITY_ETFS)
# Producción industrial de semiconductores (ciclo físico del sector)
EUPHORIA_FRED_SERIES: tuple[str, ...] = ("IPG3344S",)

# Divisas e índices de referencia europeos fuera del scoring principal
FX_TICKERS: tuple[str, ...] = ("EURUSD=X",)
BENCHMARK_INDICES: tuple[str, ...] = ("^STOXX",)


@lru_cache(maxsize=1)
def load_weights_config(path: Path | None = None) -> dict[str, Any]:
    """Lee y valida config/weights.yaml."""
    cfg_path = path or CONFIG_PATH
    with open(cfg_path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict) or "weights" not in data:
        raise ValueError(f"Archivo de configuración inválido: {cfg_path}")
    return data


def get_env_settings() -> dict[str, Any]:
    """Devuelve credenciales y opciones operativas desde variables de entorno."""
    grounding_raw = os.getenv("GEMINI_ENABLE_GROUNDING", "true").strip().lower()
    if grounding_raw in ("conditional", "auto", "smart"):
        grounding_mode = "conditional"
    elif grounding_raw in ("0", "false", "no", "off", "never"):
        grounding_mode = "never"
    else:
        grounding_mode = "always"
    return {
        "fred_api_key": os.getenv("FRED_API_KEY", "").strip() or None,
        "telegram_bot_token": os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or None,
        "telegram_chat_id": os.getenv("TELEGRAM_CHAT_ID", "").strip() or None,
        "smtp_host": os.getenv("SMTP_HOST", "").strip() or None,
        "smtp_port": int(os.getenv("SMTP_PORT", "587") or "587"),
        "smtp_user": os.getenv("SMTP_USER", "").strip() or None,
        "smtp_pass": os.getenv("SMTP_PASS", "").strip() or None,
        "alert_email_from": os.getenv("ALERT_EMAIL_FROM", "").strip() or None,
        "alert_email_to": os.getenv("ALERT_EMAIL_TO", "").strip() or None,
        "cache_ttl_hours": float(os.getenv("CACHE_TTL_HOURS", "4") or "4"),
        "db_path": Path(os.getenv("MACROCOMPASS_DB_PATH", str(DEFAULT_DB_PATH))),
        "dashboard_url": os.getenv("DASHBOARD_URL", "").strip() or None,
        "gemini_api_key": os.getenv("GEMINI_API_KEY", "").strip() or None,
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-helium").strip() or "gemini-helium",
        "gemini_thinking_level": os.getenv("GEMINI_THINKING_LEVEL", "MEDIUM").strip().upper() or "MEDIUM",
        "gemini_enable_grounding": grounding_mode == "always",
        "gemini_grounding_mode": grounding_mode,
    }
