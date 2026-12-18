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

from app.config import PROJECT_ROOT, get_env_settings, load_weights_config
from app.data_fetcher import DataRepository
from app.euphoria import build_euphoria_payload
from app.indicators import compute_all_indicators
from app.llm_briefing import (
    DEFAULT_GEMINI_MODEL,
    apply_cached_briefing,
    build_briefing_cache_snapshot,
    enrich_daily_briefing_with_gemini,
    fetch_published_dashboard_snapshot,
    is_cached_briefing_reusable,
    load_briefing_cache,
    save_briefing_cache,
)
from app.scoring import (
    build_backtest_payload,
    build_dashboard_payload,
    compute_module_scores_and_composite,
)

logger = logging.getLogger(__name__)

VALID_LLM_MODES = ("auto", "cache-only", "force", "off")


def resolve_daily_briefing(
    dash_payload: dict[str, object],
    eu_payload: dict[str, object] | None = None,
    *,
    llm_mode: str = "auto",
    briefing_cache_path: Path | None = None,
    published_dashboard_url: str | None = None,
    model: str | None = None,
) -> dict[str, object]:
    """Resuelve el briefing diario combinando caché por fecha, modo cache-only y Gemini API."""
    mode = (llm_mode or "auto").strip().lower()
    if mode not in VALID_LLM_MODES:
        mode = "auto"

    summary = dash_payload.get("summary")
    base_briefing = summary.get("daily_briefing") if isinstance(summary, dict) else None
    if mode == "off" or not isinstance(base_briefing, dict):
        return base_briefing if isinstance(base_briefing, dict) else {}

    expected_model = (model or get_env_settings().get("gemini_model") or DEFAULT_GEMINI_MODEL).strip()
    local_snapshot = load_briefing_cache(briefing_cache_path)
    previous_snapshot = local_snapshot

    if mode in ("auto", "cache-only"):
        ok, reason = is_cached_briefing_reusable(
            local_snapshot,
            dash_payload,  # type: ignore[arg-type]
            euphoria=eu_payload,  # type: ignore[arg-type]
            model=expected_model,
        )
        if ok and local_snapshot is not None:
            result = apply_cached_briefing(dash_payload, local_snapshot)  # type: ignore[arg-type]
            logger.info(
                "Briefing Gemini reutilizado desde caché local (%s · 0 llamadas API).",
                dash_payload.get("as_of_date"),
            )
            return result

        if published_dashboard_url:
            published_snapshot = fetch_published_dashboard_snapshot(published_dashboard_url)
            if published_snapshot is not None:
                if previous_snapshot is None or str(published_snapshot.get("as_of_date") or "") > str(
                    previous_snapshot.get("as_of_date") or ""
                ):
                    previous_snapshot = published_snapshot

                pub_ok, pub_reason = is_cached_briefing_reusable(
                    published_snapshot,
                    dash_payload,  # type: ignore[arg-type]
                    euphoria=eu_payload,  # type: ignore[arg-type]
                    model=expected_model,
                )
                if pub_ok:
                    result = apply_cached_briefing(dash_payload, published_snapshot)  # type: ignore[arg-type]
                    if briefing_cache_path is not None:
                        try:
                            save_briefing_cache(briefing_cache_path, published_snapshot)
                        except OSError as exc:
                            logger.warning("No se pudo persistir caché hidratada en %s: %s", briefing_cache_path, exc)
                    logger.info(
                        "Briefing Gemini reutilizado desde dashboard publicado (%s · 0 llamadas API).",
                        dash_payload.get("as_of_date"),
                    )
                    return result
                reason = f"local={reason}, published={pub_reason}"

        if mode == "cache-only":
            logger.info(
                "Modo cache-only sin caché reusable (%s); se omite llamada a Gemini (0 llamadas API).",
                reason,
            )
            return base_briefing

        logger.info("Caché de briefing no reusable (%s); generando nuevo briefing con Gemini.", reason)

    result = enrich_daily_briefing_with_gemini(
        dash_payload,  # type: ignore[arg-type]
        euphoria=eu_payload,  # type: ignore[arg-type]
        model=model,
        previous_snapshot=previous_snapshot,
    )
    if result.get("source") == "gemini" and briefing_cache_path is not None:
        new_snapshot = build_briefing_cache_snapshot(
            dash_payload,  # type: ignore[arg-type]
            euphoria=eu_payload,  # type: ignore[arg-type]
        )
        if new_snapshot is not None:
            try:
                save_briefing_cache(briefing_cache_path, new_snapshot)
            except OSError as exc:
                logger.warning("No se pudo guardar caché de briefing en %s: %s", briefing_cache_path, exc)
    return result


def export_static_payloads(
    output_dir: Path,
    refresh_data: bool = True,
    force_refresh: bool = False,
    use_llm: bool = True,
    llm_mode: str | None = None,
    briefing_cache_path: Path | None = None,
    published_dashboard_url: str | None = None,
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

    effective_llm_mode = llm_mode if llm_mode is not None else ("auto" if use_llm else "off")
    if effective_llm_mode != "off":
        try:
            resolve_daily_briefing(
                dash_payload,
                eu_payload=eu_payload,
                llm_mode=effective_llm_mode,
                briefing_cache_path=briefing_cache_path,
                published_dashboard_url=published_dashboard_url,
            )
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

    briefing_obj = dash_payload.get("summary", {}).get("daily_briefing") or {}
    briefing_src = briefing_obj.get("source", "deterministic")
    cache_tag = " (caché)" if briefing_obj.get("cached") else ""
    logger.info(
        "Exportación estática completada (%s · score %.1f · briefing: %s%s · modo FRED: %s) -> %s",
        dash_payload["as_of_date"],
        dash_payload["summary"]["growth_macro_score"],
        briefing_src,
        cache_tag,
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
    parser.add_argument(
        "--llm-mode",
        choices=VALID_LLM_MODES,
        default=None,
        help="Control de llamadas a Gemini: auto (caché + API si falta), cache-only (0 llamadas API), force, off.",
    )
    parser.add_argument(
        "--force-llm",
        action="store_true",
        help="Ignora la caché de briefing y fuerza una nueva llamada a Gemini.",
    )
    parser.add_argument(
        "--briefing-cache",
        type=Path,
        default=None,
        help="Ruta al archivo JSON local para cachear el último briefing Gemini por fecha de cierre.",
    )
    parser.add_argument(
        "--published-dashboard-url",
        type=str,
        default=None,
        help="URL del dashboard.json ya publicado en GitHub Pages como caché secundaria de briefing.",
    )
    args = parser.parse_args(argv)

    if args.no_llm:
        llm_mode = "off"
    elif args.force_llm:
        llm_mode = "force"
    elif args.llm_mode is not None:
        llm_mode = args.llm_mode
    else:
        llm_mode = "auto"

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    written = export_static_payloads(
        output_dir=args.out,
        refresh_data=not args.no_refresh,
        force_refresh=args.force_refresh,
        use_llm=llm_mode != "off",
        llm_mode=llm_mode,
        briefing_cache_path=args.briefing_cache,
        published_dashboard_url=args.published_dashboard_url,
    )
    for name, path in written.items():
        print(f"OK {name}: {path} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
