"""Enriquecimiento editorial del briefing diario con Gemini Helium (REST API + fallback determinista).

Diseño:
  - Recibe el payload cuantitativo ya calculado (Score 0–100, M1–M9, cuadrante, confirmación de suelo,
    pulso industrial Cobre/Oro, dólar UUP, análogo histórico 10A, cambios 1D/5D y resumen Big Tech/Semis).
  - Llama a `gemini-helium` (por defecto) mediante REST `v1beta/models/{model}:generateContent`
    con cabecera `x-goog-api-key`, `thinkingConfig.thinkingLevel`, JSON estructurado (`responseMimeType`)
    y Google Search Grounding opcional/condicional para incorporar el catalizador macro/tech real de la sesión.
  - Respeta las reglas de la familia Gemini 4 / Helium: NO envía `temperature`, `top_p`, `top_k` ni
    `candidateCount`, y no impone un `maxOutputTokens` bajo que pueda truncar tokens de pensamiento.
  - Valida estrictamente la salida (2–4 párrafos, 3 tarjetas tácticas, cero menciones a BofA/BoA), aplica
    reintentos con backoff exponencial ante picos transitorios 5xx/503 y hace fallback transparente al
    briefing determinista ante cualquier fallo persistente o si falta `GEMINI_API_KEY`.
"""

from __future__ import annotations

from datetime import date
import json
import logging
from pathlib import Path
import re
import time
from typing import Any

import requests

from app.config import get_env_settings

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_GEMINI_MODEL = "gemini-helium"
VALID_THINKING_LEVELS = {"MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"}
_MODEL_LABELS: dict[str, str] = {
    "gemini-helium": "Gemini Helium",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-4-neon": "Gemini 4 Neon",
    "gemini-4-carbon": "Gemini 4 Carbon",
}
BRIEFING_CACHE_SCORE_TOLERANCE = 1.0
_CACHED_EDITORIAL_KEYS: tuple[str, ...] = (
    "headline",
    "paragraphs",
    "tactical_brief",
    "market_catalyst",
    "watch_next",
    "source",
    "model",
    "model_label",
    "grounded",
    "sources",
)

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
    "escalonada 10/15/20% respetando núcleo 55%). Si mencionas por primera vez un concepto propio o técnico del modelo "
    "(como 'Muro de Subidas', 'Trampa Goldilocks', 'Canarios de Techo', 'Lavado Táctico en V', 'Regla de Sahm' o "
    "'Policy Spread'), aclara en pocas palabras qué significa en español llano para que se entienda a la primera.\n"
    "5. Estructura exacta en JSON:\n"
    "   - headline: titular ejecutivo potente y concreto (máx. 120 caracteres, sin emojis).\n"
    "   - paragraphs: entre 2 y 4 párrafos bien hilados (60–115 palabras cada uno; usa 2 en días tranquilos/neutrales "
    "     y 3–4 cuando haya extremos de capitulación/euforia, divergencias fuertes o varias claves operativas que merezcan espacio propio, sin relleno):\n"
    "     * Bloque 1: diagnóstico del ciclo, contraste Macro vs Mercado & Posicionamiento, y pulso reciente de 5 y 20 sesiones (S&P 500, Nasdaq, Semis, STOXX 600 y volatilidad).\n"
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
    """Construye un resumen JSON compacto y 100% factual para enviar a Gemini Helium."""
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
    meta_dq = (dashboard.get("metadata") or {}).get("data_quality")
    return {
        "as_of_date": dashboard.get("as_of_date"),
        "data_quality": meta_dq,
        "score": summary.get("growth_macro_score"),
        "macro_subscore": summary.get("macro_subscore"),
        "market_subscore": summary.get("market_subscore"),
        "regime": (summary.get("regime") or {}).get("label"),
        "score_1w_delta": summary.get("score_1w_delta"),
        "score_1m_delta": summary.get("score_1m_delta"),
        "early_warning_tech_active": bool((summary.get("early_warning_tech") or {}).get("active")),
        "credit_priority_buy_active": bool(summary.get("credit_priority_buy")),
        "credit_alert_tier": summary.get("credit_alert_tier"),
        "credit_priority_triggers": summary.get("credit_priority_triggers") or [],
        "credit_watch_triggers": summary.get("credit_watch_triggers") or [],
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
            "v4_gates": radar.get("v4_gates"),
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
        "recent_shifts_5d_20d": briefing.get("recent_shifts"),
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


def _safe_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _compute_euphoria_mode_active(
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
) -> bool:
    summary = dashboard.get("summary") or {}
    radar = summary.get("tactical_radar") or {}
    if bool((radar.get("goldilocks_trap") or {}).get("active")):
        return True
    if not isinstance(euphoria, dict) or not euphoria.get("assets"):
        return False
    tr = euphoria.get("top_risk")
    if not isinstance(tr, dict) or tr.get("phase") == "correction":
        return False
    eu_summary = euphoria.get("summary") or {}
    counts = eu_summary.get("counts") or {}
    tr_score = float(tr.get("score") or 0.0)
    trim_n = int(counts.get("trim1") or 0) + int(counts.get("trim2") or 0) + int(counts.get("sell") or 0)
    watch_n = int(counts.get("watch") or 0)
    armed_n = sum(1 for a in (euphoria.get("assets") or []) if isinstance(a, dict) and a.get("armed"))
    g_score = float(summary.get("growth_macro_score") or 0.0)
    return tr_score >= 35.0 or trim_n > 0 or armed_n > 0 or watch_n >= 3 or g_score >= 68.0


def should_enable_grounding(
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
    *,
    previous_snapshot: dict[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """Decide si activar Google Search Grounding en modo condicional.

    Activa búsqueda web únicamente cuando un catalizador externo aporta valor real:
      1. Cierre semanal (viernes).
      2. Cambio de régimen respecto a la sesión previa en caché.
      3. Zona extrema del Score (Euforia >= euphoria_min o Capitulación < capitulation_max).
      4. Alerta o señal táctica crítica (Alerta Temprana Tech, Crédito Prioritario, Trampa
         Goldilocks, confirmación de giro de euforia/capitulación, washout en V, Top Risk
         elevado/crítico o activos Mag7/Semis armados / en Recorte 2 o Venta táctica).
      5. Movimiento brusco en 1 sesión (|ΔScore 1D| >= 2.5 pts, |SPY 1D| >= 1.5%,
         |QQQ 1D| >= 2.0% o |SMH 1D| >= 3.0%).
    """
    reasons: list[str] = []
    as_of_str = str(dashboard.get("as_of_date") or "").strip()
    if as_of_str:
        try:
            if date.fromisoformat(as_of_str).weekday() == 4:
                reasons.append("weekly_close_friday")
        except ValueError:
            pass

    summary = dashboard.get("summary") or {}
    cur_regime = (summary.get("regime") or {}).get("key")
    if isinstance(previous_snapshot, dict) and previous_snapshot.get("as_of_date") != as_of_str:
        prev_regime = previous_snapshot.get("regime_key")
        if cur_regime and prev_regime and cur_regime != prev_regime:
            reasons.append(f"regime_change:{prev_regime}->{cur_regime}")

    zt = summary.get("zone_thresholds") or {}
    cap_max = _safe_float(zt.get("capitulation_max"))
    euph_min = _safe_float(zt.get("euphoria_min"))
    cap_bound = cap_max if cap_max is not None else 25.0
    euph_bound = euph_min if euph_min is not None else 76.0
    score_val = _safe_float(summary.get("growth_macro_score"))
    if score_val is not None:
        if score_val >= euph_bound:
            reasons.append("extreme_euphoria")
        elif score_val < cap_bound:
            reasons.append("extreme_capitulation")

    if (summary.get("early_warning_tech") or {}).get("active"):
        reasons.append("early_warning_tech")
    if summary.get("credit_priority_buy"):
        reasons.append("credit_priority_buy")

    radar = summary.get("tactical_radar") or {}
    if (radar.get("goldilocks_trap") or {}).get("active"):
        reasons.append("goldilocks_trap")
    if radar.get("euphoria_confirmed"):
        reasons.append("euphoria_confirmed")
    if radar.get("capitulation_confirmed"):
        reasons.append("capitulation_confirmed")
    if (radar.get("v_washout") or {}).get("active"):
        reasons.append("v_washout")

    if isinstance(euphoria, dict):
        tr = euphoria.get("top_risk") or {}
        if isinstance(tr, dict) and tr.get("phase") != "correction" and tr.get("level") in ("high", "critical"):
            reasons.append(f"top_risk_{tr['level']}")
        eu_summary = euphoria.get("summary") or {}
        counts = eu_summary.get("counts") or {}
        assets = euphoria.get("assets") or []
        armed_n = int(eu_summary.get("armed_count") or sum(1 for a in assets if isinstance(a, dict) and a.get("armed")))
        severe_trim_n = int(counts.get("trim2") or 0) + int(counts.get("sell") or 0)
        if armed_n > 0:
            reasons.append("euphoria_armed_assets")
        elif severe_trim_n > 0:
            reasons.append("euphoria_trim2_or_sell")

    shifts = ((summary.get("daily_briefing") or {}).get("recent_shifts")) or {}
    if isinstance(shifts, dict):
        for key, threshold, tag in (
            ("score_1d_delta", 2.5, "score_1d_jump"),
            ("spy_1d_pct", 1.5, "spy_1d_move"),
            ("qqq_1d_pct", 2.0, "qqq_1d_move"),
            ("smh_1d_pct", 3.0, "smh_1d_move"),
        ):
            val = _safe_float(shifts.get(key))
            if val is not None and abs(val) >= threshold:
                reasons.append(tag)

    return len(reasons) > 0, reasons


def _resolve_grounding_setting(
    enable_grounding: bool | str | None,
    env: dict[str, Any],
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None,
    previous_snapshot: dict[str, Any] | None,
) -> tuple[bool, list[str]]:
    if isinstance(enable_grounding, bool):
        return enable_grounding, (["forced_on"] if enable_grounding else [])
    if isinstance(enable_grounding, str):
        raw = enable_grounding.strip().lower()
        if raw in ("conditional", "auto", "smart"):
            return should_enable_grounding(dashboard, euphoria=euphoria, previous_snapshot=previous_snapshot)
        enabled = raw not in ("0", "false", "no", "off", "never")
        return enabled, (["forced_on"] if enabled else [])

    mode = str(env.get("gemini_grounding_mode") or "").strip().lower()
    if mode == "conditional":
        return should_enable_grounding(dashboard, euphoria=euphoria, previous_snapshot=previous_snapshot)
    if mode == "never":
        return False, []
    if mode == "always":
        return True, ["forced_on"]

    enabled = bool(env.get("gemini_enable_grounding", True))
    return enabled, (["forced_on"] if enabled else [])


def _extract_snapshot_anchor_metrics(dashboard: dict[str, Any]) -> dict[str, Any]:
    """Extrae métricas ancla (cierre NY, QQQ, Policy spread y alerta crédito) para validar caché Gemini."""
    meta = dashboard.get("metadata") or {}
    dq = meta.get("data_quality") or {}
    after_close = dq.get("fetched_after_ny_close")
    if after_close is None:
        from app.data_fetcher import is_fetched_after_ny_close

        after_close = is_fetched_after_ny_close(
            str(dashboard.get("as_of_date") or "").strip() or None,
            meta.get("last_fetched_utc"),
        )

    summary = dashboard.get("summary") or {}
    qqq_price: float | None = None
    key_levels = (summary.get("tactical_radar") or {}).get("key_levels")
    if isinstance(key_levels, list):
        for lv in key_levels:
            if isinstance(lv, dict) and str(lv.get("ticker", "")).upper() == "QQQ":
                qqq_price = _safe_float(lv.get("price"))
                break
    elif isinstance(key_levels, dict):
        qqq_block = key_levels.get("qqq") or key_levels.get("QQQ") or {}
        if isinstance(qqq_block, dict):
            qqq_price = _safe_float(qqq_block.get("price"))

    policy_spread_bp: float | None = None
    for mod in dashboard.get("modules") or []:
        if not isinstance(mod, dict):
            continue
        mod_id = mod.get("id")
        kpis = mod.get("kpis") or {}
        if mod_id == "real_rates" and policy_spread_bp is None:
            policy_spread_bp = _safe_float(kpis.get("policy_spread_bp"))
        elif mod_id == "tech_extension" and qqq_price is None:
            qqq_price = _safe_float(kpis.get("qqq_price"))

    return {
        "fetched_after_ny_close": bool(after_close) if isinstance(after_close, bool) else None,
        "qqq_price": qqq_price,
        "policy_spread_bp": policy_spread_bp,
        "credit_priority_buy": bool(summary.get("credit_priority_buy")),
    }


def build_briefing_cache_snapshot(
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Construye un snapshot persistible de un briefing Gemini válido para reutilizarlo por fecha."""
    as_of_date = str(dashboard.get("as_of_date") or "").strip()
    summary = dashboard.get("summary") or {}
    briefing = summary.get("daily_briefing")
    if not as_of_date or not isinstance(briefing, dict) or briefing.get("source") != "gemini":
        return None
    if _validate_briefing_json(briefing) is None:
        return None

    anchors = _extract_snapshot_anchor_metrics(dashboard)
    editorial = {k: briefing[k] for k in _CACHED_EDITORIAL_KEYS if k in briefing}
    return {
        "as_of_date": as_of_date,
        "score": _safe_float(summary.get("growth_macro_score")),
        "regime_key": (summary.get("regime") or {}).get("key"),
        "early_warning_tech_active": bool((summary.get("early_warning_tech") or {}).get("active")),
        "euphoria_mode_active": (
            _compute_euphoria_mode_active(dashboard, euphoria=euphoria) if euphoria is not None else None
        ),
        "fetched_after_ny_close": anchors["fetched_after_ny_close"],
        "qqq_price": anchors["qqq_price"],
        "policy_spread_bp": anchors["policy_spread_bp"],
        "credit_priority_buy": anchors["credit_priority_buy"],
        "model": briefing.get("model"),
        "briefing": editorial,
    }


def extract_snapshot_from_dashboard(dashboard_payload: Any) -> dict[str, Any] | None:
    """Extrae un snapshot de caché desde un `dashboard.json` previamente publicado en GitHub Pages."""
    if not isinstance(dashboard_payload, dict):
        return None
    return build_briefing_cache_snapshot(dashboard_payload, euphoria=None)


def load_briefing_cache(cache_path: Path | None) -> dict[str, Any] | None:
    """Carga el snapshot de caché de briefing desde disco; devuelve None si no existe o es inválido."""
    if cache_path is None or not cache_path.is_file():
        return None
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("No se pudo leer caché de briefing %s: %s", cache_path, exc)
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("briefing"), dict):
        return None
    return raw


def save_briefing_cache(cache_path: Path, snapshot: dict[str, Any]) -> None:
    """Guarda el snapshot de caché de briefing en disco de forma segura."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )


def fetch_published_dashboard_snapshot(url: str, timeout_sec: float = 10.0) -> dict[str, Any] | None:
    """Descarga el `dashboard.json` publicado para reutilizar su briefing Gemini si coincide la sesión."""
    clean_url = (url or "").strip()
    if not clean_url:
        return None
    try:
        resp = requests.get(clean_url, timeout=timeout_sec)
        if resp.status_code != 200:
            logger.info("Dashboard publicado no disponible en %s (HTTP %s).", clean_url, resp.status_code)
            return None
        payload = resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.info("No se pudo consultar dashboard publicado %s para caché de briefing: %s", clean_url, exc)
        return None
    return extract_snapshot_from_dashboard(payload)


def is_cached_briefing_reusable(
    snapshot: dict[str, Any] | None,
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
    *,
    model: str | None = None,
    max_score_drift: float = BRIEFING_CACHE_SCORE_TOLERANCE,
) -> tuple[bool, str]:
    """Comprueba si un snapshot de briefing Gemini sigue siendo válido para el cierre actual."""
    if not isinstance(snapshot, dict):
        return False, "no_cache"

    briefing = snapshot.get("briefing")
    if not isinstance(briefing, dict) or briefing.get("source") != "gemini":
        return False, "not_gemini"
    if _validate_briefing_json(briefing) is None:
        return False, "invalid_briefing"

    cur_date = str(dashboard.get("as_of_date") or "").strip()
    cached_date = str(snapshot.get("as_of_date") or "").strip()
    if not cur_date or cur_date != cached_date:
        return False, f"date_mismatch:{cached_date or 'none'}!={cur_date or 'none'}"

    expected_model = (model or "").strip()
    cached_model = str(snapshot.get("model") or briefing.get("model") or "").strip()
    if expected_model and cached_model and cached_model != expected_model:
        return False, f"model_mismatch:{cached_model}!={expected_model}"

    cur_anchors = _extract_snapshot_anchor_metrics(dashboard)
    cached_after_close = snapshot.get("fetched_after_ny_close")
    if cached_after_close is False and cur_anchors["fetched_after_ny_close"] is True:
        return False, "intraday_to_eod_upgrade"

    summary = dashboard.get("summary") or {}
    cur_regime = (summary.get("regime") or {}).get("key")
    cached_regime = snapshot.get("regime_key")
    if cur_regime and cached_regime and cur_regime != cached_regime:
        return False, f"regime_changed:{cached_regime}->{cur_regime}"

    cur_score = _safe_float(summary.get("growth_macro_score"))
    cached_score = _safe_float(snapshot.get("score"))
    if cur_score is not None and cached_score is not None and abs(cur_score - cached_score) >= max_score_drift:
        return False, f"score_drifted:{cached_score:.1f}->{cur_score:.1f}"

    cached_credit_buy = snapshot.get("credit_priority_buy")
    if isinstance(cached_credit_buy, bool) and cur_anchors["credit_priority_buy"] != cached_credit_buy:
        return False, "credit_buy_changed"

    cached_pol = _safe_float(snapshot.get("policy_spread_bp"))
    cur_pol = cur_anchors["policy_spread_bp"]
    if cached_pol is not None and cur_pol is not None and abs(cur_pol - cached_pol) >= 5.0:
        return False, f"policy_spread_drifted:{cached_pol:.0f}->{cur_pol:.0f}"

    cached_qqq = _safe_float(snapshot.get("qqq_price"))
    cur_qqq = cur_anchors["qqq_price"]
    if cached_qqq is not None and cur_qqq is not None and cached_qqq > 0.0:
        if abs(cur_qqq - cached_qqq) / cached_qqq >= 0.005:
            return False, f"qqq_price_drifted:{cached_qqq:.2f}->{cur_qqq:.2f}"

    cached_ew = snapshot.get("early_warning_tech_active")
    if isinstance(cached_ew, bool):
        cur_ew = bool((summary.get("early_warning_tech") or {}).get("active"))
        if cur_ew != cached_ew:
            return False, "early_warning_changed"

    cached_euph_mode = snapshot.get("euphoria_mode_active")
    if euphoria is not None and isinstance(cached_euph_mode, bool):
        cur_euph_mode = _compute_euphoria_mode_active(dashboard, euphoria=euphoria)
        if cur_euph_mode != cached_euph_mode:
            return False, "euphoria_mode_changed"

    return True, "cache_hit"


def apply_cached_briefing(
    dashboard: dict[str, Any],
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    """Aplica in-place los campos editoriales de un snapshot Gemini preservando métricas frescas."""
    summary = dashboard.get("summary") or {}
    base_briefing = summary.get("daily_briefing")
    if not isinstance(base_briefing, dict):
        return {}
    cached = snapshot.get("briefing")
    if not isinstance(cached, dict):
        return base_briefing

    enriched = dict(base_briefing)
    for opt_key in ("market_catalyst", "watch_next", "sources"):
        enriched.pop(opt_key, None)
    for key in _CACHED_EDITORIAL_KEYS:
        if key in cached and cached[key] is not None:
            enriched[key] = cached[key]
    enriched["source"] = "gemini"
    enriched["cached"] = True
    summary["daily_briefing"] = enriched
    return enriched


def enrich_daily_briefing_with_gemini(
    dashboard: dict[str, Any],
    euphoria: dict[str, Any] | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
    thinking_level: str | None = None,
    enable_grounding: bool | str | None = None,
    previous_snapshot: dict[str, Any] | None = None,
    timeout_sec: float = 90.0,
    retry_delays: tuple[float, ...] = (5.0, 12.0, 25.0),
) -> dict[str, Any]:
    """Enriquece in-place `dashboard['summary']['daily_briefing']` con Gemini Helium.

    Devuelve el dict `daily_briefing` final. Si falta `GEMINI_API_KEY` o cualquier paso falla,
    preserva íntegro el briefing determinista con `source='deterministic'`.
    """
    summary = dashboard.get("summary") or {}
    base_briefing = summary.get("daily_briefing")
    if not isinstance(base_briefing, dict):
        return {}

    env = get_env_settings()
    key = (api_key if api_key is not None else env.get("gemini_api_key")) or ""
    model_id = (model or env.get("gemini_model") or DEFAULT_GEMINI_MODEL).strip()
    think_lvl = (thinking_level or env.get("gemini_thinking_level") or "MEDIUM").strip().upper()
    grounding, grounding_reasons = _resolve_grounding_setting(
        enable_grounding,
        env,
        dashboard,
        euphoria,
        previous_snapshot,
    )

    base_briefing.setdefault("source", "deterministic")
    if not key:
        logger.info("GEMINI_API_KEY no configurada; se mantiene la lectura determinista enriquecida.")
        return base_briefing

    if grounding:
        logger.info("Google Search Grounding ACTIVADO (motivos: %s).", ", ".join(grounding_reasons) or "config")
    else:
        logger.info("Google Search Grounding OMITIDO en esta sesión (ahorro de cuota API).")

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
    if think_lvl not in ("MINIMAL", "LOW"):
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
                if use_g or use_jm or cur_think not in ("MINIMAL", "LOW"):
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
            enriched["model_label"] = _MODEL_LABELS.get(model_id, model_id)
            enriched["grounded"] = bool(use_g and (sources or validated.get("market_catalyst")))
            enriched["cached"] = False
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
