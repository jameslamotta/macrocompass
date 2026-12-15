"""Exporta los datos calculados de MacroCompass a JSON estáticos para GitHub Pages.

Genera:
  - dashboard.json
  - backtest-qqq.json
  - backtest-smh.json
  - backtest-spy.json
  - euphoria.json

Uso:
    python -m app.export_static --out ../frontend/public/data
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.config import PROJECT_ROOT, load_weights_config
from app.data_fetcher import DataRepository
from app.euphoria import build_euphoria_payload
from app.indicators import compute_all_indicators
from app.llm_briefing import enrich_daily_briefing_with_gemini
from app.scoring import (
    build_backtest_payload,
    build_dashboard_payload,
    compute_module_scores_and_composite,
)

logger = logging.getLogger(__name__)


def export_static_payloads(
    output_dir: Path,
    refresh_data: bool = True,
    force_refresh: bool = False,
    use_llm: bool = True,
) -> dict[str, Path]:
    """Calcula todos los módulos, backtests (10A) y euforia, y los guarda como JSON estáticos."""
    cfg = load_weights_config()
    repo = DataRepository()
    df, metadata = repo.load_aligned_dataframe(
        refresh_if_stale=refresh_data,
        force_refresh=force_refresh,
    )
    ind = compute_all_indicators(df, thresholds=cfg.get("thresholds"))
    scored = compute_module_scores_and_composite(ind, config=cfg)

    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    dash_payload = build_dashboard_payload(scored, metadata=metadata, config=cfg)

    eu_payload: dict[str, object] | None = None
    try:
        eu_payload = build_euphoria_payload(scored)
        eu_path = output_dir / "euphoria.json"
        eu_path.write_text(
            json.dumps(eu_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        written["euphoria"] = eu_path
    except Exception:  # noqa: BLE001 - el módulo de euforia nunca debe tumbar el export principal
        logger.exception("No se pudo generar euphoria.json")

    if use_llm:
        try:
            enrich_daily_briefing_with_gemini(dash_payload, euphoria=eu_payload)
        except Exception:  # noqa: BLE001 - el fallback determinista siempre protege el export
            logger.exception("Error inesperado en enriquecimiento Gemini; se mantiene briefing determinista")

    dash_path = output_dir / "dashboard.json"
    dash_path.write_text(
        json.dumps(dash_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    written["dashboard"] = dash_path

    for ticker in ("QQQ", "SMH", "SPY"):
        bt_payload = build_backtest_payload(scored, ticker=ticker, years=10)
        bt_path = output_dir / f"backtest-{ticker.lower()}.json"
        bt_path.write_text(
            json.dumps(bt_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        written[ticker] = bt_path

    briefing_src = (dash_payload.get("summary", {}).get("daily_briefing") or {}).get("source", "deterministic")
    logger.info(
        "Exportación estática completada (%s · score %.1f · briefing: %s · modo FRED: %s) -> %s",
        dash_payload["as_of_date"],
        dash_payload["summary"]["growth_macro_score"],
        briefing_src,
        metadata.get("fred_source_mode"),
        output_dir,
    )
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Exporta dashboard.json y backtests QQQ/SMH/SPY para GitHub Pages"
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=PROJECT_ROOT / "frontend" / "public" / "data",
        help="Directorio destino para los archivos JSON estáticos.",
    )
    parser.add_argument(
        "--no-refresh",
        action="store_true",
        help="Usa únicamente la caché local SQLite sin descargar datos nuevos.",
    )
    parser.add_argument(
        "--force-refresh",
        action="store_true",
        help="Fuerza la descarga fresca de todas las series desde FRED y Yahoo Finance.",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Omite el enriquecimiento con Gemini y usa solo el briefing determinista.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    written = export_static_payloads(
        output_dir=args.out,
        refresh_data=not args.no_refresh,
        force_refresh=args.force_refresh,
        use_llm=not args.no_llm,
    )
    for name, path in written.items():
        print(f"OK {name}: {path} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
