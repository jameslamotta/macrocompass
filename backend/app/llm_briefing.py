"""Enriquecimiento editorial del briefing diario con Gemini 4 Hydrogen (REST API + fallback determinista).

Diseño:
  - Recibe el payload cuantitativo ya calculado (Score 0–100, M1–M9, cuadrante, confirmación de suelo,
    pulso industrial Cobre/Oro, dólar UUP, análogo histórico 10A, cambios 1D/5D y resumen Big Tech/Semis).
  - Llama a `gemini-4-hydrogen` (por defecto) mediante REST `v1beta/models/{model}:generateContent`
    con cabecera `x-goog-api-key`, `thinkingConfig.thinkingLevel`, JSON estructurado (`responseJsonSchema`)
    y Google Search Grounding opcional para incorporar el catalizador macro/tech real de la sesión.
  - Respeta las reglas de la familia Gemini 4: NO envía `temperature`, `top_p`, `top_k` ni `candidateCount`,
    y no impone un `maxOutputTokens` bajo que pueda truncar tokens de pensamiento.
  - Valida estrictamente la salida (2–4 párrafos, 3 tarjetas tácticas, cero menciones a BofA/BoA), aplica
    reintentos con backoff exponencial ante picos transitorios 5xx/503 y hace fallback transparente al
    briefing determinista ante cualquier fallo persistente o si falta `GEMINI_API_KEY`.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import requests

from app.config import get_env_settings

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
VALID_THINKING_LEVELS = {"LOW", "MEDIUM", "HIGH", "XHIGH"}

BRIEFING_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "paragraphs": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 2,
            "maxItems": 4,
        },
        "tactical_brief": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["label", "text"],
            },
            "minItems": 3,
            "maxItems": 3,
        },
        "market_catalyst": {"type": "string"},
        "watch_next": {"type": "string"},
    },
    "required": ["headline", "paragraphs", "tactical_brief", "market_catalyst", "watch_next"],
}

SYSTEM_INSTRUCTION = (
    "Eres el estratega jefe de macroeconomía y renta variable tecnológica de una gestora institucional, "
    "escribiendo en español claro, directo y accionable para un inversor de largo plazo en bolsa USA, Tech y Semiconductores.\n"
    "REGLAS INQUEBRANTABLES:\n"
    "1. Usa EXCLUSIVAMENTE las cifras del JSON de hechos proporcionado. NUNCA inventes ni alteres porcentajes, "
    "scores, spreads, precios ni retornos históricos.\n"
    "2. NUNCA escribas 'BofA', 'BoA' ni 'Bank of America'. Usa siempre 'Mercado & Posicionamiento' y la escala 0–100.\n"
    "3. NO dediques atención ni recomendaciones a la divisa EUR/USD ni a coberturas cambiarias EUR-Hedged; el foco "
    "del análisis es ciclo macro, liquidez, pulso industrial adelantado (Cobre/Oro), crédito, mercado y Big Tech/Semis.\n"
    "4. Tono de analista veterano: prioriza la contradicción principal del día (ej. ajuste de múltiplos vs recesión, "
    "divergencia entre Cobre/Oro y tipos reales, suelos aún sin confirmar vs giro confirmado, o euforia con venta "
    "escalonada 10/15/20% respetando núcleo 55%).\n"
    "5. Estructura exacta en JSON:\n"
    "   - headline: titular ejecutivo potente y concreto (máx. 120 caracteres, sin emojis).\n"
    "   - paragraphs: entre 2 y 4 párrafos bien hilados (60–115 palabras cada uno; usa 2 en días tranquilos/neutrales "
    "     y 3–4 cuando haya extremos de capitulación/euforia, divergencias fuertes o varias claves operativas que merezcan espacio propio, sin relleno):\n"
    "     * Bloque 1: diagnóstico del ciclo, contraste Macro vs Mercado & Posicionamiento, cambios recientes 1D/5D y lectura del análogo histórico 10A (con sus retornos reales).\n"
    "     * Bloque 2: motores clave (tipos reales, postura Fed, inflación, crédito HY/CCC, amplitud, ^VXN) y estado de confirmación de suelo o techo (en big_tech_and_semis.top_risk tienes el Top Risk Score de techo tecnológico: si phase es 'correction' NO hables de techo sino de corrección/suelo).\n"
    "     * Bloque 3 (si aporta valor): pulso industrial adelantado Cobre/Oro (CPER/GLD, distinguiendo si se mueve por cobre industrial o por oro refugio, y cruzándolo con M3 crecimiento, dólar UUP y ciclo de semiconductores/IA) junto con la lectura de Big Tech y Semis.\n"
    "     * Bloque 4 (opcional si hay acción táctica clara): hoja de ruta escalonada concreta (tramos de compra o venta parcial 10/15/20% preservando núcleo 55% y niveles clave QQQ/SMH).\n"
    "   - tactical_brief: EXACTAMENTE 3 tarjetas breves ({label, text}, máx. 35 palabras cada texto): "
    "     (1) Escenario y fase, (2) Señal de giro o pulso industrial/riesgo clave a vigilar, (3) Plan táctico escalonado y niveles QQQ/SMH.\n"
    "   - market_catalyst: 1–2 frases concisas sobre el catalizador macro o tecnológico real de los últimos días "
    "     (Fed, IPC/PCE, yields, resultados de semiconductores/Big Tech) apoyado en búsqueda web actual; "
    "     si no dispones de búsqueda web o no hay un catalizador claro verificado, devuelve cadena vacía \"\".\n"
    "   - watch_next: 1 frase breve (máx. 28 palabras) con el próximo nivel técnico o dato macro clave a vigilar.\n"
    "6. Devuelve ÚNICAMENTE un objeto JSON válido con exactamente estas 5 claves raíz: "
    '{"headline": string, "paragraphs": [string, ...], '
    '"tactical_brief": [{"label": string, "text": string}, {"label": string, "text": string}, {"label": string, "text": string}], '
    '"market_catalyst": string, "watch_next": string}. Sin texto adicional ni bloques markdown.'
)

_FORBIDDEN_BRAND_RE = re.compile(r"\b(bofa|boa|bank\s+of\s+america)\b", re.IGNORECASE)


def _compact_facts_for_llm(
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construye un resumen JSON compacto y 100% factual para enviar a Gemini 4 Hydrogen."""
    summary = dashboard.get("summary") or {}
    radar = summary.get("tactical_radar") or {}
    quad = summary.get("macro_quadrant") or {}
    gc = summary.get("global_context") or {}
    briefing = summary.get("daily_briefing") or {}

    modules_compact = []
    for m in dashboard.get("modules") or []:
        modules_compact.append(
            {
                "number": m.get("number"),
                "id": m.get("id"),
                "category": m.get("category"),
                "score": m.get("score"),
                "delta_1m": m.get("score_1m_delta"),
                "status": (m.get("sentiment") or {}).get("label"),
                "kpis": m.get("kpis"),
            }
        )

    euphoria_compact: dict[str, Any] | None = None
    euphoria_mode_active = False
    if euphoria and euphoria.get("assets"):
        eu_summary = euphoria.get("summary") or {}
        counts = eu_summary.get("counts") or {}
        top_hot = sorted(
            [a for a in euphoria["assets"] if a.get("euphoria_score") is not None],
            key=lambda x: x["euphoria_score"],
            reverse=True,
        )[:4]
        top_rebuy = [
            {
                "ticker": a["ticker"],
                "score": a.get("euphoria_score"),
                "dist_sma200_pct": (a.get("kpis") or {}).get("dist_sma200_pct"),
            }
            for a in euphoria["assets"]
            if a.get("level") == "rebuy"
        ][:6]
        armed_assets = [
            {
                "ticker": a["ticker"],
                "profile": (a.get("asset_profile") or {}).get("label"),
                "score": a.get("euphoria_score"),
                "sell_threshold": ((a.get("asset_profile") or {}).get("thresholds") or {}).get("sell"),
                "top_signals": f"{(a.get('confirmation') or {}).get('count', 0)}/{(a.get('confirmation') or {}).get('total', 6)}",
            }
            for a in euphoria["assets"]
            if a.get("armed")
        ][:5]
        euphoria_compact = {
            "counts": counts,
            "armed_count": eu_summary.get("armed_count", len(armed_assets)),
            "headline": eu_summary.get("headline"),
            "hottest": [
                {
                    "ticker": a["ticker"],
                    "profile": (a.get("asset_profile") or {}).get("label"),
                    "score": a.get("euphoria_score"),
                    "level": a.get("level_label"),
                    "armed": bool(a.get("armed")),
                    "dist_sma200_pct": (a.get("kpis") or {}).get("dist_sma200_pct"),
                }
                for a in top_hot
            ],
            "armed_for_tactical_sell": armed_assets,
            "rebuy_candidates": top_rebuy,
        }
        tr = euphoria.get("top_risk") or None
        if tr:
            active_brakes = [
                c.get("label")
                for c in (tr.get("checklist") or [])
                if c.get("triggered") and c.get("group") == "macro_brake"
            ]
            rt_bt = tr.get("real_tops_backtest") or {}
            rt_peaks = (rt_bt.get("peaks") or [])[:4]
            tr_score = float(tr.get("score") or 0.0)
            trim_n = int(counts.get("trim1", 0)) + int(counts.get("trim2", 0)) + int(counts.get("sell", 0))
            watch_n = int(counts.get("watch", 0))
            g_score = float(summary.get("growth_macro_score") or 0.0)
            trap_on = bool((radar.get("goldilocks_trap") or {}).get("active"))
            euphoria_mode_active = (tr.get("phase") != "correction") and (
                tr_score >= 35.0 or trim_n > 0 or len(armed_assets) > 0 or watch_n >= 3 or g_score >= 68.0 or trap_on
            )
            euphoria_compact["euphoria_mode_active"] = euphoria_mode_active
            euphoria_compact["top_risk"] = {
                "score": tr.get("score"),
                "level": tr.get("level_label"),
                "phase": tr.get("phase"),
                "signals_active": f"{tr.get('triggered')} de {tr.get('total')}",
                "active_signals": [c.get("label") for c in (tr.get("checklist") or []) if c.get("triggered") and not c.get("informative")],
                "macro_credit_brakes_active": active_brakes,
                "qqq_dd_from_high_pct": tr.get("qqq_dd_pct"),
                "macro_gate_active": tr.get("gate_active"),
                "reading": tr.get("text"),
            }
            if euphoria_mode_active and rt_peaks:
                euphoria_compact["real_tops_reference"] = {
                    "summary": rt_bt.get("summary"),
                    "recent_peaks": [
                        {
                            "peak_date": pk.get("peak_date"),
                            "max_dd_pct": pk.get("max_dd_pct"),
                            "max_top_risk": pk.get("max_top_risk_window"),
                            "lead_sessions": pk.get("lead_sessions"),
                            "assets_in_trim_pct": pk.get("assets_in_trim_pct"),
                        }
                        for pk in rt_peaks
                    ],
                }

    gc_kpis = gc.get("kpis") or {}
    return {
        "as_of_date": dashboard.get("as_of_date"),
        "score": summary.get("growth_macro_score"),
        "macro_subscore": summary.get("macro_subscore"),
        "market_subscore": summary.get("market_subscore"),
        "regime": (summary.get("regime") or {}).get("label"),
        "score_1w_delta": summary.get("score_1w_delta"),
        "score_1m_delta": summary.get("score_1m_delta"),
        "early_warning_tech_active": bool((summary.get("early_warning_tech") or {}).get("active")),
        "credit_priority_buy_active": bool(summary.get("credit_priority_buy")),
        "credit_priority_triggers": summary.get("credit_priority_triggers") or [],
        "quadrant": {
            "label": quad.get("label"),
            "confidence": (quad.get("confidence") or {}).get("label"),
            "frontier": (quad.get("frontier") or {}).get("label"),
            "drift": (quad.get("drift") or {}).get("label"),
        },
        "tactical_radar": {
            "signal_phase": radar.get("signal_phase"),
            "monetary_headwind": radar.get("monetary_headwind"),
            "goldilocks_trap": radar.get("goldilocks_trap"),
            "top_canaries": radar.get("top_canaries"),
            "top_confirmation": radar.get("top_confirmation"),
            "bottom_confirmation": radar.get("bottom_confirmation"),
            "equity_exposure_guide": radar.get("equity_exposure_guide"),
            "key_levels": radar.get("key_levels"),
        },
        "industrial_and_global_context": {
            "copper_gold": {
                "ratio": gc_kpis.get("copper_gold_ratio"),
                "roc_3m_pct": gc_kpis.get("copper_gold_roc_3m_pct"),
                "dist_sma200_pct": gc_kpis.get("copper_gold_dist_sma200_pct"),
                "percentile_2y": gc_kpis.get("copper_gold_2y_pct"),
                "cper_copper_roc_3m_pct": gc_kpis.get("cper_roc_3m_pct"),
                "gld_gold_roc_3m_pct": gc_kpis.get("gld_roc_3m_pct"),
                "signal": gc.get("copper_gold_signal"),
            },
            "dollar_uup": {
                "roc_3m_pct": gc_kpis.get("uup_roc_3m_pct"),
                "dist_sma200_pct": gc_kpis.get("uup_dist_sma200_pct"),
                "percentile_2y": gc_kpis.get("uup_2y_pct"),
                "signal": gc.get("dollar_signal"),
            },
        },
        "historical_analog_10y": briefing.get("historical_analog"),
        "recent_shifts_1d_5d": briefing.get("recent_shifts"),
        "modules": modules_compact,
        "big_tech_and_semis": euphoria_compact,
    }


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    text = text.strip()
    if not text.startswith("{"):
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    return text.strip()


def _extract_text_and_sources(resp_json: dict[str, Any]) -> tuple[str | None, list[dict[str, str]]]:
    candidates = resp_json.get("candidates") or []
    if not candidates:
        return None, []
    cand = candidates[0] or {}
    parts = ((cand.get("content") or {}).get("parts")) or []
    text_chunks = [
        str(p.get("text", ""))
        for p in parts
        if isinstance(p, dict) and p.get("text") and not p.get("thought")
    ]
    combined = "\n".join(text_chunks).strip() if text_chunks else None

    sources: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    gm = cand.get("groundingMetadata") or {}
    for ch in gm.get("groundingChunks") or []:
        web = (ch or {}).get("web") or {}
        uri = str(web.get("uri") or "").strip()
        title = str(web.get("title") or "").strip()
        if uri.startswith(("http://", "https://")) and uri not in seen_urls:
            seen_urls.add(uri)
            sources.append({"title": title or uri, "url": uri})
            if len(sources) >= 4:
                break

    return combined, sources


def _validate_briefing_json(parsed: Any) -> dict[str, Any] | None:
    if not isinstance(parsed, dict):
        return None

    headline = str(parsed.get("headline") or "").strip()
    paragraphs_raw = parsed.get("paragraphs")
    tactical_raw = parsed.get("tactical_brief")
    catalyst = str(parsed.get("market_catalyst") or "").strip()
    watch_next = str(parsed.get("watch_next") or "").strip()

    if not (12 <= len(headline) <= 200):
        return None
    if not isinstance(paragraphs_raw, list) or not (2 <= len(paragraphs_raw) <= 4):
        return None
    paragraphs = [str(p or "").strip() for p in paragraphs_raw]
    if any(not (50 <= len(p) <= 1300) for p in paragraphs):
        return None

    if not isinstance(tactical_raw, list) or len(tactical_raw) != 3:
        return None
    tactical_brief: list[dict[str, str]] = []
    for item in tactical_raw:
        if not isinstance(item, dict):
            return None
        lbl = str(item.get("label") or "").strip()
        txt = str(item.get("text") or "").strip()
        if not lbl or not txt or len(lbl) > 70 or len(txt) > 360:
            return None
        tactical_brief.append({"label": lbl, "text": txt})

    all_text = " ".join(
        [headline, *paragraphs, catalyst, watch_next, *(f"{t['label']} {t['text']}" for t in tactical_brief)]
    )
    if _FORBIDDEN_BRAND_RE.search(all_text):
        logger.warning("Gemini briefing rechazado por contener referencia prohibida a BofA/BoA.")
        return None

    out: dict[str, Any] = {
        "headline": headline,
        "paragraphs": paragraphs,
        "tactical_brief": tactical_brief,
    }
    if catalyst:
        out["market_catalyst"] = catalyst[:500]
    if watch_next:
        out["watch_next"] = watch_next[:300]
    return out


EUPHORIA_MODE_ADDENDUM = (
    "\n\nMODO EUFORIA / VIGILANCIA DE TECHO ACTIVO:\n"
    "- Contrasta el Top Risk actual, la amplitud interna de Mag7/Semis, los activos ARMADOS para venta táctica, "
    "una eventual Trampa Goldilocks (`tactical_radar.goldilocks_trap`), los Canarios de Techo (`tactical_radar.top_canaries`) "
    "y los frenos de crédito/tipos/liquidez/Cobre-Oro frente a los techos reales de referencia en "
    "`big_tech_and_semis.real_tops_reference` (usando solo sus cifras exactas).\n"
    "- Si tienes búsqueda web activa, verifica específicamente en `market_catalyst` (y en el análisis cualitativo) qué dicen "
    "las últimas revisiones de beneficios tech, guías de semiconductores/NVDA, planes de capex IA de hyperscalers y si la "
    "narrativa de mercado muestra complacencia o dudas sobre el retorno de la inversión en IA.\n"
)


def _call_gemini_generate_content(
    *,
    api_key: str,
    model: str,
    thinking_level: str,
    facts_json: str,
    use_grounding: bool,
    use_json_mode: bool,
    euphoria_mode: bool = False,
    timeout_sec: float = 90.0,
) -> requests.Response:
    url = f"{GEMINI_API_BASE}/{model}:generateContent"
    level = thinking_level.upper() if thinking_level.upper() in VALID_THINKING_LEVELS else "MEDIUM"

    gen_config: dict[str, Any] = {
        "thinkingConfig": {"thinkingLevel": level},
    }
    if use_json_mode:
        # JSON mode ligero (sin responseJsonSchema/constrained-decoding pesado que provoca colas/timeouts);
        # la estructura exacta (2-4 párrafos, 3 tarjetas tácticas, 0 menciones a BofA) se valida en Python.
        gen_config["responseMimeType"] = "application/json"

    euphoria_note = EUPHORIA_MODE_ADDENDUM if euphoria_mode else ""
    body: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            "Genera la «Lectura del Escenario · Contexto y Tendencias» para el cierre indicado "
                            "usando exclusivamente estos hechos cuantitativos (y, si tienes búsqueda web activa, "
                            "identifica el catalizador macro/tech más relevante de los últimos días):"
                            f"{euphoria_note}\n\n"
                            f"{facts_json}"
                        )
                    }
                ],
            }
        ],
        "generationConfig": gen_config,
    }
    if use_grounding:
        body["tools"] = [{"google_search": {}}]

    return requests.post(
        url,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        json=body,
        timeout=timeout_sec,
    )


def _compute_retry_sleep(base_delay: float, resp: requests.Response | None = None) -> float:
    if base_delay <= 0:
        return 0.0
    if resp is not None:
        headers = getattr(resp, "headers", None) or {}
        ra = headers.get("Retry-After") or headers.get("retry-after")
        if ra:
            try:
                return min(max(float(ra), base_delay), 35.0)
            except (TypeError, ValueError):
                pass
    return base_delay


def enrich_daily_briefing_with_gemini(
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
    thinking_level: str | None = None,
    enable_grounding: bool | None = None,
    timeout_sec: float = 90.0,
    retry_delays: tuple[float, ...] = (5.0, 12.0, 25.0),
) -> dict[str, Any]:
    """Enriquece in-place `dashboard['summary']['daily_briefing']` con Gemini 4 Hydrogen.

    Devuelve el dict `daily_briefing` final. Si falta `GEMINI_API_KEY` o cualquier paso falla,
    preserva íntegro el briefing determinista con `source='deterministic'`.
    """
    summary = dashboard.get("summary") or {}
    base_briefing = summary.get("daily_briefing")
    if not isinstance(base_briefing, dict):
        return {}

    env = get_env_settings()
    key = (api_key if api_key is not None else env.get("gemini_api_key")) or ""
    model_id = (model or env.get("gemini_model") or "gemini-4-hydrogen").strip()
    think_lvl = (thinking_level or env.get("gemini_thinking_level") or "MEDIUM").strip().upper()
    grounding = env.get("gemini_enable_grounding", True) if enable_grounding is None else bool(enable_grounding)

    base_briefing.setdefault("source", "deterministic")
    if not key:
        logger.info("GEMINI_API_KEY no configurada; se mantiene la lectura determinista enriquecida.")
        return base_briefing

    facts = _compact_facts_for_llm(dashboard, euphoria=euphoria)
    euphoria_mode = bool(
        (facts.get("big_tech_and_semis") or {}).get("euphoria_mode_active")
        or (((facts.get("tactical_radar") or {}).get("goldilocks_trap") or {}).get("active"))
    )
    facts_json = json.dumps(facts, ensure_ascii=False, separators=(",", ":"))

    attempts: list[tuple[bool, bool, str]] = [(grounding, True, think_lvl)]
    if grounding:
        attempts.append((False, True, think_lvl))
    attempts.append((False, False, think_lvl))
    if think_lvl != "LOW":
        attempts.append((False, False, "LOW"))

    max_retries = len(retry_delays)
    for use_g, use_jm, cur_think in attempts:
        for retry_idx in range(max_retries + 1):
            t0 = time.monotonic()
            try:
                resp = _call_gemini_generate_content(
                    api_key=key,
                    model=model_id,
                    thinking_level=cur_think,
                    facts_json=facts_json,
                    use_grounding=use_g,
                    use_json_mode=use_jm,
                    euphoria_mode=euphoria_mode,
                    timeout_sec=timeout_sec,
                )
            except (requests.Timeout, requests.ConnectionError) as exc:
                elapsed = time.monotonic() - t0
                logger.warning(
                    "Error de red/timeout llamando a Gemini (%s, thinking=%s, grounding=%s, json_mode=%s, "
                    "intento=%d/%d, %.1fs): %s",
                    model_id,
                    cur_think,
                    use_g,
                    use_jm,
                    retry_idx + 1,
                    max_retries + 1,
                    elapsed,
                    exc,
                )
                # Si falla por timeout con grounding, json_mode o thinking alto, pasar rápido al siguiente fallback
                if use_g or use_jm or cur_think != "LOW":
                    break
                if retry_idx < max_retries:
                    delay = retry_delays[retry_idx]
                    if delay > 0:
                        time.sleep(delay)
                    continue
                return base_briefing
            except requests.RequestException as exc:
                logger.warning(
                    "Error HTTP llamando a Gemini (%s, thinking=%s, grounding=%s, json_mode=%s): %s",
                    model_id,
                    cur_think,
                    use_g,
                    use_jm,
                    exc,
                )
                if not use_g and not use_jm:
                    return base_briefing
                break

            elapsed = time.monotonic() - t0
            if resp.status_code == 400 and (use_g or use_jm):
                logger.warning(
                    "Gemini (%s) devolvió HTTP 400 (grounding=%s, json_mode=%s, %.1fs): %s. "
                    "Probando fallback de parámetros.",
                    model_id,
                    use_g,
                    use_jm,
                    elapsed,
                    resp.text[:1200],
                )
                break

            if resp.status_code in (403, 429) and use_g:
                logger.warning(
                    "Gemini (%s) devolvió HTTP %s con google_search grounding (%.1fs): %s. "
                    "Reintentando sin búsqueda web.",
                    model_id,
                    resp.status_code,
                    elapsed,
                    resp.text[:1200],
                )
                break

            if resp.status_code in (500, 502, 503, 504):
                logger.warning(
                    "Gemini (%s) devolvió HTTP %s transitorio (intento %d/%d, grounding=%s, json_mode=%s, %.1fs): %s",
                    model_id,
                    resp.status_code,
                    retry_idx + 1,
                    max_retries + 1,
                    use_g,
                    use_jm,
                    elapsed,
                    resp.text[:1200],
                )
                if retry_idx < max_retries:
                    delay = _compute_retry_sleep(retry_delays[retry_idx], resp)
                    if delay > 0:
                        time.sleep(delay)
                    continue
                if use_g:
                    break
                return base_briefing

            if resp.status_code == 429 and not use_g:
                body_lower = resp.text.lower()
                is_hard_quota = "perday" in body_lower or "limit: 0" in body_lower
                logger.warning(
                    "Gemini (%s) devolvió HTTP 429 sin grounding (intento %d/%d, %.1fs): %s",
                    model_id,
                    retry_idx + 1,
                    max_retries + 1,
                    elapsed,
                    resp.text[:1200],
                )
                if not is_hard_quota and retry_idx < max_retries:
                    delay = _compute_retry_sleep(retry_delays[retry_idx], resp)
                    if delay > 0:
                        time.sleep(delay)
                    continue
                return base_briefing

            if resp.status_code != 200:
                logger.warning(
                    "Gemini (%s) devolvió HTTP %s (%.1fs): %s",
                    model_id,
                    resp.status_code,
                    elapsed,
                    resp.text[:1200],
                )
                return base_briefing

            try:
                text, sources = _extract_text_and_sources(resp.json())
                if not text:
                    logger.warning("Gemini (%s) devolvió respuesta vacía (%.1fs).", model_id, elapsed)
                    break

                parsed = json.loads(_strip_json_fences(text))
                validated = _validate_briefing_json(parsed)
                if validated is None:
                    logger.warning("Salida JSON de Gemini (%s) no superó validación estricta.", model_id)
                    break
            except (ValueError, KeyError) as exc:
                logger.warning(
                    "Error parseando respuesta de Gemini (%s, thinking=%s, grounding=%s, json_mode=%s): %s",
                    model_id,
                    cur_think,
                    use_g,
                    use_jm,
                    exc,
                )
                break

            enriched = dict(base_briefing)
            enriched.update(validated)
            enriched["source"] = "gemini"
            enriched["model"] = model_id
            enriched["model_label"] = "Gemini 4 Hydrogen" if model_id == "gemini-4-hydrogen" else model_id
            enriched["grounded"] = bool(use_g and (sources or validated.get("market_catalyst")))
            if sources:
                enriched["sources"] = sources
            summary["daily_briefing"] = enriched
            logger.info(
                "Briefing diario enriquecido con %s (thinking=%s, grounding=%s, json_mode=%s, "
                "fuentes=%d, párrafos=%d, %.1fs).",
                model_id,
                cur_think,
                use_g,
                use_jm,
                len(sources),
                len(validated["paragraphs"]),
                elapsed,
            )
            return enriched

    return base_briefing
