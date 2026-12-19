"""Tests para el análogo histórico 10A, pulso reciente 1D/5D y enriquecimiento con Gemini Helium."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from app.config import load_weights_config
from app.data_fetcher import align_all_to_trading_calendar
from app.export_static import resolve_daily_briefing
from app.indicators import compute_all_indicators
from app.insights import compute_historical_analog, compute_recent_shifts
from app.llm_briefing import (
    build_briefing_cache_snapshot,
    enrich_daily_briefing_with_gemini,
    is_cached_briefing_reusable,
    load_briefing_cache,
    save_briefing_cache,
    should_enable_grounding,
)
from app.scoring import build_dashboard_payload, compute_module_scores_and_composite
from tests.conftest import generate_synthetic_raw_data


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict[str, Any] | None = None, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict[str, Any]:
        return self._payload


def _build_synthetic_dashboard() -> tuple[pd.DataFrame, dict[str, Any]]:
    cfg = load_weights_config()
    market, fred = generate_synthetic_raw_data(n_days=900, seed=77)
    aligned = align_all_to_trading_calendar(market, fred, cfg["publication_lags"])
    scored = compute_module_scores_and_composite(compute_all_indicators(aligned, cfg["thresholds"]), cfg)
    dash = build_dashboard_payload(scored, metadata={"fred_source_mode": "synthetic"}, config=cfg)
    return scored, dash


def test_historical_analog_is_causal_and_excludes_recent_window():
    scored, dash = _build_synthetic_dashboard()
    analog = compute_historical_analog(scored, years=10, exclude_recent_sessions=63)
    assert analog is not None
    assert 10 <= analog["similarity_pct"] <= 99
    # Debe excluir estrictamente las últimas 63 sesiones
    cutoff_dt = pd.Timestamp(scored.index[-64])
    assert pd.Timestamp(analog["date"]) <= cutoff_dt
    assert analog["summary"]
    assert dash["summary"]["daily_briefing"]["historical_analog"]["date"] == analog["date"]

    shifts = compute_recent_shifts(scored)
    assert isinstance(shifts["highlights"], list)
    assert len(shifts["highlights"]) >= 1
    assert isinstance(shifts["highlights_5d"], list)
    assert isinstance(shifts["highlights_20d"], list)
    labels_5d = {p["label"] for p in shifts["highlights_5d"]}
    labels_20d = {p["label"] for p in shifts["highlights_20d"]}
    assert {"Score", "S&P 500", "Nasdaq", "Semis", "STOXX 600"}.issubset(labels_5d)
    assert {"Score", "S&P 500", "Nasdaq", "Semis", "STOXX 600"}.issubset(labels_20d)
    assert dash["summary"]["daily_briefing"]["recent_shifts"]["highlights_5d"]
    assert dash["summary"]["daily_briefing"]["recent_shifts"]["highlights_20d"]


def test_gemini_enrichment_falls_back_cleanly_without_api_key(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    orig_headline = dash["summary"]["daily_briefing"]["headline"]

    result = enrich_daily_briefing_with_gemini(dash, api_key="")
    assert result["source"] == "deterministic"
    assert result["headline"] == orig_headline


def test_gemini_helium_request_contract_grounding_and_validation(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    captured: list[dict[str, Any]] = []

    valid_json = {
        "headline": "Capitulación en curso: oportunidad gradual sin giro confirmado",
        "paragraphs": [
            "A cierre del día el modelo mantiene un tono de estrés controlado, con Macro y Mercado & Posicionamiento alineados y el análogo histórico 10A apuntando a asimetría positiva a 12 meses si se respeta la disciplina por tramos.",
            "Los tipos reales elevados y el dólar firme aconsejan valorar cobertura EUR en nuevas aportaciones y preparar entradas escalonadas en Big Tech y Semiconductores solo cuando se confirme estabilización en volatilidad y amplitud.",
            "En términos tácticos, conviene reservar pólvora seca para los tramos 2 y 3 hasta que la curva de volatilidad y la amplitud de corto plazo confirmen un giro limpio del mercado.",
        ],
        "tactical_brief": [
            {"label": "Escenario actual", "text": "Ajuste financiero en curso; evitar compras impulsivas de golpe."},
            {"label": "Giro de suelo", "text": "Vigilar caída de ^VXN, amplitud >45% sobre SMA20 y QQQ sobre SMA20."},
            {"label": "Plan y divisa EUR", "text": "Tramo 1 pequeño con cobertura EUR y reserva de pólvora seca para tramos 2 y 3."},
        ],
        "market_catalyst": "El repunte reciente del Treasury a 10 años tras los datos de inflación mantuvo presión sobre múltiplos tecnológicos.",
        "watch_next": "Dato semanal de subsidios y cierre de QQQ frente a su SMA20.",
    }

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        captured.append({"url": url, "headers": headers, "body": json, "timeout": timeout})
        return _FakeResponse(
            200,
            {
                "candidates": [
                    {
                        "content": {"parts": [{"text": __import__("json").dumps(valid_json, ensure_ascii=False)}]},
                        "groundingMetadata": {
                            "groundingChunks": [
                                {"web": {"uri": "https://www.reuters.com/markets/us-yields", "title": "Reuters Markets"}},
                                {"web": {"uri": "https://www.bloomberg.com/markets", "title": "Bloomberg"}},
                            ]
                        },
                    }
                ]
            },
        )

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)
    res = enrich_daily_briefing_with_gemini(
        dash,
        api_key="test-key-123",
        model="gemini-helium",
        thinking_level="MEDIUM",
        enable_grounding=True,
    )

    assert len(captured) == 1
    req = captured[0]
    assert req["url"].endswith("/models/gemini-helium:generateContent")
    assert req["headers"]["x-goog-api-key"] == "test-key-123"
    gen_cfg = req["body"]["generationConfig"]
    assert gen_cfg["thinkingConfig"] == {"thinkingLevel": "MEDIUM"}
    assert gen_cfg["responseMimeType"] == "application/json"
    assert "responseJsonSchema" not in gen_cfg
    # Reglas oficiales Gemini 4 / Helium: no enviar temperature/top_p/top_k/candidateCount
    for forbidden in ("temperature", "topP", "top_p", "topK", "top_k", "candidateCount"):
        assert forbidden not in gen_cfg
    assert req["body"]["tools"] == [{"google_search": {}}]
    user_prompt = req["body"]["contents"][0]["parts"][0]["text"]
    assert "copper_gold" in user_prompt
    assert "eurusd" not in user_prompt

    assert res["source"] == "gemini"
    assert res["model"] == "gemini-helium"
    assert res["model_label"] == "Gemini Helium"
    assert res["grounded"] is True
    assert 2 <= len(res["paragraphs"]) <= 4
    assert len(res["tactical_brief"]) == 3
    assert len(res["sources"]) == 2
    assert res["historical_analog"] is not None


def test_gemini_retries_without_grounding_on_400_and_blocks_bofa(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    orig_headline = dash["summary"]["daily_briefing"]["headline"]
    calls: list[bool] = []

    def fake_post_400_then_bofa(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        has_tools = "tools" in json
        calls.append(has_tools)
        if has_tools:
            return _FakeResponse(400, text="tools cannot be combined with schema")
        # Devuelve una respuesta que viola la regla anti-BofA -> debe rechazarse y caer al determinista
        bad_payload = {
            "headline": "Lectura según el indicador BofA Bull & Bear",
            "paragraphs": [
                "A" * 100 + " según BofA en el día de hoy.",
                "B" * 100 + " manteniendo disciplina en cartera.",
            ],
            "tactical_brief": [
                {"label": "A", "text": "Texto 1"},
                {"label": "B", "text": "Texto 2"},
                {"label": "C", "text": "Texto 3"},
            ],
            "market_catalyst": "",
            "watch_next": "Vigilar cierre semanal.",
        }
        return _FakeResponse(
            200,
            {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(bad_payload)}]}}]},
        )

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post_400_then_bofa)
    res = enrich_daily_briefing_with_gemini(dash, api_key="test-key", enable_grounding=True)

    # Primero intentó con grounding (True), luego reintentó sin grounding (False)
    assert calls[0] is True
    assert False in calls
    # Al colar "BofA", se rechazó y preservó el briefing determinista intacto
    assert res["source"] == "deterministic"
    assert res["headline"] == orig_headline


def test_gemini_retries_without_grounding_on_429_and_succeeds(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    calls: list[bool] = []

    ok_payload = {
        "headline": "Estrés financiero sin recesión: preparar tramos en tech con cobertura EUR",
        "paragraphs": [
            "MacroCompass marca estrés técnico en zona baja del histórico, con el bloque Macro y Mercado & Posicionamiento alineados mientras el análogo 10A apunta a recuperación progresiva a 6 y 12 meses.",
            "Con tipos reales exigentes y dólar caro en EUR/USD, la estrategia prioriza paciencia en el tramo inicial y vigilancia estricta de las señales de giro en volatilidad y amplitud.",
        ],
        "tactical_brief": [
            {"label": "Escenario", "text": "Ajuste de múltiplos por tipos reales sin contracción económica."},
            {"label": "Giro de suelo", "text": "Esperar caída de ^VXN y sectores recuperando la SMA20."},
            {"label": "Plan y divisa", "text": "Preparar compras escalonadas valorando cobertura EUR."},
        ],
        "market_catalyst": "",
        "watch_next": "Cierre de QQQ frente a SMA20 y evolución de HY OAS.",
    }

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        has_tools = "tools" in json
        calls.append(has_tools)
        if has_tools:
            return _FakeResponse(429, text='{"error":{"code":429,"message":"Search grounding quota exceeded"}}')
        return _FakeResponse(
            200,
            {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(ok_payload, ensure_ascii=False)}]}}]},
        )

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)
    res = enrich_daily_briefing_with_gemini(dash, api_key="test-key", enable_grounding=True)
    assert calls == [True, False]
    assert res["source"] == "gemini"
    assert res["model"] == "gemini-helium"
    assert res["grounded"] is False


def test_gemini_retries_on_transient_503_and_succeeds(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    n_calls = 0

    ok_payload = {
        "headline": "Estrés financiero sin recesión: disciplina escalonada en tech",
        "paragraphs": [
            "MacroCompass marca estrés técnico en zona baja del histórico, con el bloque Macro y Mercado & Posicionamiento alineados y el análogo 10A apuntando a recuperación progresiva a 6 y 12 meses.",
            "Con tipos reales exigentes y dólar caro en EUR/USD, conviene preparar compras escalonadas valorando cobertura EUR y esperar confirmación en volatilidad y amplitud.",
        ],
        "tactical_brief": [
            {"label": "Escenario", "text": "Ajuste de múltiplos por tipos reales sin contracción económica."},
            {"label": "Giro de suelo", "text": "Esperar caída de ^VXN y sectores recuperando la SMA20."},
            {"label": "Plan y divisa", "text": "Preparar compras escalonadas valorando cobertura EUR."},
        ],
        "market_catalyst": "",
        "watch_next": "Cierre de QQQ frente a SMA20 y evolución de HY OAS.",
    }

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        nonlocal n_calls
        n_calls += 1
        if n_calls < 3:
            return _FakeResponse(503, text='{"error":{"code":503,"status":"UNAVAILABLE"}}')
        return _FakeResponse(
            200,
            {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(ok_payload, ensure_ascii=False)}]}}]},
        )

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)
    res = enrich_daily_briefing_with_gemini(
        dash,
        api_key="test-key",
        enable_grounding=False,
        retry_delays=(0.0, 0.0, 0.0),
    )
    assert n_calls == 3
    assert res["source"] == "gemini"
    assert res["model"] == "gemini-helium"


def test_gemini_falls_back_cleanly_after_503_exhausted(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    orig_headline = dash["summary"]["daily_briefing"]["headline"]
    n_calls = 0

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        nonlocal n_calls
        n_calls += 1
        return _FakeResponse(503, text='{"error":{"code":503,"status":"UNAVAILABLE"}}')

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)
    res = enrich_daily_briefing_with_gemini(
        dash,
        api_key="test-key",
        enable_grounding=False,
        retry_delays=(0.0, 0.0),
    )
    # 1 intento inicial + 2 reintentos = 3 llamadas; no desperdicia otra tanda sin schema
    assert n_calls == 3
    assert res["source"] == "deterministic"
    assert res["headline"] == orig_headline


def test_gemini_falls_back_to_plain_mode_on_json_mode_timeout(monkeypatch):
    import requests

    monkeypatch.delenv("GEMINI_THINKING_LEVEL", raising=False)
    _, dash = _build_synthetic_dashboard()
    modes_called: list[tuple[bool, str]] = []

    ok_payload = {
        "headline": "Estrés técnico en zona baja: paciencia táctica y foco en confirmación",
        "paragraphs": [
            "MacroCompass sigue en fase de miedo con Macro y Mercado & Posicionamiento alineados y el análogo histórico 10A apuntando a asimetría constructiva a medio plazo si se evita precipitarse.",
            "Con tipos reales exigentes y USD fuerte en EUR/USD, la operativa prioriza esperar confirmación en volatilidad y amplitud antes de desplegar los tramos fuertes en Big Tech y Semis.",
        ],
        "tactical_brief": [
            {"label": "Escenario", "text": "Corrección financiera sin recesión real."},
            {"label": "Giro de suelo", "text": "Vigilar caída de ^VXN y QQQ recuperando la SMA20."},
            {"label": "Plan y EUR/USD", "text": "Mantener caja táctica y valorar cobertura EUR."},
        ],
        "market_catalyst": "",
        "watch_next": "Cierre de QQQ frente a SMA20 y evolución del crédito CCC.",
    }

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        gen_cfg = json.get("generationConfig", {})
        has_json_mime = "responseMimeType" in gen_cfg
        lvl = (gen_cfg.get("thinkingConfig") or {}).get("thinkingLevel", "")
        modes_called.append((has_json_mime, lvl))
        if has_json_mime:
            raise requests.Timeout("simulated read timeout in json_mode")
        wrapped = "```json\n" + __import__("json").dumps(ok_payload, ensure_ascii=False) + "\n```"
        return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": wrapped}]}}]})

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)
    res = enrich_daily_briefing_with_gemini(
        dash,
        api_key="test-key",
        enable_grounding=False,
        retry_delays=(0.0, 0.0),
    )
    assert modes_called == [(True, "MEDIUM"), (False, "MEDIUM")]
    assert res["source"] == "gemini"
    assert res["model"] == "gemini-helium"


def test_gemini_euphoria_mode_activates_in_uptrend_and_suppresses_in_correction(monkeypatch):
    _, dash = _build_synthetic_dashboard()
    captured: list[dict[str, Any]] = []

    ok_payload = {
        "headline": "Euforia tecnológica concentrada: activar recortes parciales sin tocar el núcleo",
        "paragraphs": [
            "Con Top Risk en nivel elevado y amplitud deteriorándose cerca de máximos como en julio de 2024, la disciplina aconseja ejecutar los tramos de recorte calibrados por perfil manteniendo intacto el núcleo del 55%.",
            "Las revisiones de beneficios y el ritmo de capex en infraestructura de IA siguen sosteniendo a los líderes, pero los frenos de crédito y tipos reales justifican subir stops chandelier y vigilar señales de agotamiento.",
        ],
        "tactical_brief": [
            {"label": "Techo y análogo", "text": "Divergencia de amplitud similar a techos tácticos previos; no perseguir precios."},
            {"label": "Escalera Mag7/Semis", "text": "Ejecutar Recorte 2 en activos extendidos y vigilar ventas tácticas armadas."},
            {"label": "Riesgo y núcleo", "text": "Subir stops chandelier y conservar el 55% estructural."},
        ],
        "market_catalyst": "Debate sobre retorno del capex IA de hyperscalers y guía trimestral de semiconductores.",
        "watch_next": "Amplitud sobre SMA50, ruptura de ^VXN y soporte chandelier en líderes de semiconductores.",
    }

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        captured.append(json)
        return _FakeResponse(
            200,
            {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(ok_payload, ensure_ascii=False)}]}}]},
        )

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)

    euph_hot = {
        "summary": {"trim_count": 2, "armed_count": 1, "rebuy_count": 0},
        "assets": [
            {
                "ticker": "NVDA",
                "euphoria_score": 91.0,
                "level": "trim2",
                "level_label": "Recorte 2",
                "armed": True,
                "confirmation": {"count": 2, "needed": 3},
            }
        ],
        "top_risk": {
            "score": 58.0,
            "level": "high",
            "level_label": "Elevado",
            "phase": "uptrend",
            "triggered": 4,
            "total": 6,
            "qqq_dd_pct": -1.4,
            "checklist": [
                {"key": "breadth50", "label": "Amplitud corta (sobre SMA50)", "triggered": True, "informative": False},
                {
                    "key": "credit_brake",
                    "label": "Freno de crédito HYG/LQD · HY OAS (informativo)",
                    "triggered": True,
                    "informative": True,
                    "group": "macro_brake",
                },
            ],
            "real_tops_backtest": {
                "peaks": [
                    {
                        "peak_date": "2024-07-10",
                        "max_dd_pct": -13.6,
                        "max_top_risk_window": 68.0,
                        "lead_sessions": -3,
                        "avoided_dd_pct": -12.8,
                    }
                ],
                "summary": {"detected_peaks": 4, "total_peaks": 4, "precision_pct": 100.0},
            },
        },
    }

    res_hot = enrich_daily_briefing_with_gemini(dash, euphoria=euph_hot, api_key="test-key", enable_grounding=True)
    assert res_hot["source"] == "gemini"
    usr_hot = captured[-1]["contents"][0]["parts"][0]["text"]
    assert "MODO EUFORIA / VIGILANCIA DE TECHO ACTIVO" in usr_hot
    assert '"euphoria_mode_active":true' in usr_hot
    assert "armed_for_tactical_sell" in usr_hot
    assert "macro_credit_brakes_active" in usr_hot
    assert "real_tops_reference" in usr_hot

    # Si QQQ ya está en fase de corrección y no hay activos calientes, NO debe activarse Modo Euforia
    dash_cold = json.loads(json.dumps(dash))
    dash_cold["summary"]["growth_macro_score"] = 36.0
    euph_corr = json.loads(json.dumps(euph_hot))
    euph_corr["top_risk"]["phase"] = "correction"
    euph_corr["summary"] = {"trim_count": 0, "armed_count": 0, "rebuy_count": 1}
    euph_corr["assets"] = [
        {"ticker": "NVDA", "euphoria_score": 18.0, "level": "rebuy", "level_label": "Zona recompra", "armed": False}
    ]

    enrich_daily_briefing_with_gemini(dash_cold, euphoria=euph_corr, api_key="test-key", enable_grounding=False)
    usr_cold = captured[-1]["contents"][0]["parts"][0]["text"]
    assert "MODO EUFORIA / VIGILANCIA DE TECHO ACTIVO" not in usr_cold
    assert '"euphoria_mode_active":false' in usr_cold


def _calm_tuesday_dashboard() -> dict[str, Any]:
    return {
        "as_of_date": "2026-12-15",  # Martes
        "summary": {
            "growth_macro_score": 52.0,
            "regime": {"key": "neutral", "label": "Neutral"},
            "zone_thresholds": {"capitulation_max": 25.0, "euphoria_min": 76.0},
            "early_warning_tech": {"active": False},
            "credit_priority_buy": False,
            "tactical_radar": {
                "goldilocks_trap": {"active": False},
                "euphoria_confirmed": False,
                "capitulation_confirmed": False,
                "v_washout": {"active": False},
            },
            "daily_briefing": {
                "headline": "Escenario neutral determinista",
                "paragraphs": ["Párrafo determinista 1.", "Párrafo determinista 2."],
                "source": "deterministic",
                "recent_shifts": {
                    "score_1d_delta": 0.4,
                    "spy_1d_pct": 0.3,
                    "qqq_1d_pct": 0.5,
                    "smh_1d_pct": 0.8,
                },
                "historical_analog": {"date": "2019-06-10", "similarity_pct": 81},
            },
        },
        "modules": [],
    }


def _valid_gemini_briefing_json() -> dict[str, Any]:
    return {
        "headline": "Ciclo en equilibrio: disciplina táctica sin extremos ni prisas",
        "paragraphs": [
            "Al cierre de la sesión, MacroCompass se mantiene en territorio neutral con el bloque Macro y Mercado & Posicionamiento equilibrados, sin tensiones extremas en crédito ni volatilidad.",
            "Con tipos reales moderados y amplitud constructiva, el plan prioriza mantener la exposición estructural y esperar señales claras en extremos o alertas tecnológicas antes de mover tramos tácticos.",
        ],
        "tactical_brief": [
            {"label": "Escenario", "text": "Régimen neutral sin señales de capitulación ni euforia."},
            {"label": "Vigilancia", "text": "Seguir amplitud sobre SMA50, crédito HY y pulso Cobre/Oro."},
            {"label": "Plan táctico", "text": "Mantener cartera estructural y conservar pólvora seca."},
        ],
        "market_catalyst": "",
        "watch_next": "Próximo dato de inflación PCE y cierre semanal de QQQ y SMH.",
    }


def test_conditional_grounding_triggers_only_on_relevant_events(monkeypatch):
    calm = _calm_tuesday_dashboard()
    enabled, reasons = should_enable_grounding(calm)
    assert enabled is False
    assert reasons == []

    # 1) Cierre semanal (viernes 2026-12-18)
    friday = json.loads(json.dumps(calm))
    friday["as_of_date"] = "2026-12-18"
    en_fri, r_fri = should_enable_grounding(friday)
    assert en_fri is True
    assert "weekly_close_friday" in r_fri

    # 2) Cambio de régimen frente al snapshot previo
    prev = {"as_of_date": "2026-12-14", "regime_key": "fear"}
    en_reg, r_reg = should_enable_grounding(calm, previous_snapshot=prev)
    assert en_reg is True
    assert "regime_change:fear->neutral" in r_reg

    # 3) Movimiento diario brusco en semiconductores (SMH >= 3%)
    shock = json.loads(json.dumps(calm))
    shock["summary"]["daily_briefing"]["recent_shifts"]["smh_1d_pct"] = -3.4
    en_shk, r_shk = should_enable_grounding(shock)
    assert en_shk is True
    assert "smh_1d_move" in r_shk

    # 4) Integración en enrich_daily_briefing_with_gemini con GEMINI_ENABLE_GROUNDING=conditional
    captured_tools: list[bool] = []

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        captured_tools.append("tools" in json)
        return _FakeResponse(
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": __import__("json").dumps(_valid_gemini_briefing_json(), ensure_ascii=False)}]
                        }
                    }
                ]
            },
        )

    monkeypatch.setenv("GEMINI_ENABLE_GROUNDING", "conditional")
    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)

    res_calm = enrich_daily_briefing_with_gemini(json.loads(json.dumps(calm)), api_key="test-key")
    assert res_calm["source"] == "gemini"
    assert res_calm["grounded"] is False

    res_fri = enrich_daily_briefing_with_gemini(friday, api_key="test-key")
    assert res_fri["source"] == "gemini"
    assert captured_tools == [False, True]


def test_briefing_cache_reuse_invalidation_and_cache_only_mode(tmp_path, monkeypatch):
    cache_file = tmp_path / "briefing_cache.json"
    api_calls = 0

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        nonlocal api_calls
        api_calls += 1
        return _FakeResponse(
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": __import__("json").dumps(_valid_gemini_briefing_json(), ensure_ascii=False)}]
                        }
                    }
                ]
            },
        )

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-helium")
    monkeypatch.setenv("GEMINI_ENABLE_GROUNDING", "conditional")
    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)

    # 1) Primera ejecución (auto): cache miss -> 1 llamada API y guarda caché local
    dash1 = _calm_tuesday_dashboard()
    res1 = resolve_daily_briefing(dash1, llm_mode="auto", briefing_cache_path=cache_file)
    assert api_calls == 1
    assert res1["source"] == "gemini"
    assert res1["model"] == "gemini-helium"
    assert res1["model_label"] == "Gemini Helium"
    assert res1["cached"] is False
    assert cache_file.is_file()

    # 2) Segunda ejecución mismo día con micro-variación de 0.4 pts (< 1.5) -> cache HIT (0 llamadas API)
    dash2 = _calm_tuesday_dashboard()
    dash2["summary"]["growth_macro_score"] = 52.4
    dash2["summary"]["daily_briefing"]["recent_shifts"]["spy_1d_pct"] = 0.6
    res2 = resolve_daily_briefing(dash2, llm_mode="auto", briefing_cache_path=cache_file)
    assert api_calls == 1
    assert res2["source"] == "gemini"
    assert res2["cached"] is True
    # Preserva las métricas frescas del build actual
    assert res2["recent_shifts"]["spy_1d_pct"] == 0.6

    # 3) Modo cache-only en push cuando cambia la fecha -> 0 llamadas API y NO sobrescribe caché válida
    dash_next = _calm_tuesday_dashboard()
    dash_next["as_of_date"] = "2026-12-16"
    res_push = resolve_daily_briefing(dash_next, llm_mode="cache-only", briefing_cache_path=cache_file)
    assert api_calls == 1
    assert res_push["source"] == "deterministic"
    assert load_briefing_cache(cache_file)["as_of_date"] == "2026-12-15"

    # 4) Modo auto en la nueva fecha -> cache miss -> nueva llamada API y actualiza caché
    res_next = resolve_daily_briefing(dash_next, llm_mode="auto", briefing_cache_path=cache_file)
    assert api_calls == 2
    assert res_next["source"] == "gemini"
    assert res_next["cached"] is False
    assert load_briefing_cache(cache_file)["as_of_date"] == "2026-12-16"

    # 5) Modo force mismo día -> ignora caché y fuerza llamada API
    res_force = resolve_daily_briefing(_calm_tuesday_dashboard(), llm_mode="force", briefing_cache_path=cache_file)
    assert api_calls == 3
    assert res_force["source"] == "gemini"
    assert res_force["cached"] is False


def test_briefing_cache_hydrates_from_published_dashboard_url(tmp_path, monkeypatch):
    cache_file = tmp_path / "briefing_cache.json"
    published_dash = _calm_tuesday_dashboard()
    published_dash["summary"]["daily_briefing"].update(_valid_gemini_briefing_json())
    published_dash["summary"]["daily_briefing"]["source"] = "gemini"
    published_dash["summary"]["daily_briefing"]["model"] = "gemini-helium"
    published_dash["summary"]["daily_briefing"]["model_label"] = "Gemini Helium"
    published_dash["summary"]["daily_briefing"]["grounded"] = False

    def fake_get(url: str, timeout: float):
        return _FakeResponse(200, published_dash)

    def fail_post(*args, **kwargs):
        raise AssertionError("No debería llamar a Gemini API cuando existe briefing publicado válido")

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-helium")
    monkeypatch.setattr("app.llm_briefing.requests.get", fake_get)
    monkeypatch.setattr("app.llm_briefing.requests.post", fail_post)

    # Sin caché local, un push (cache-only) recupera el briefing de GitHub Pages e hidrata el caché local
    fresh_dash = _calm_tuesday_dashboard()
    res = resolve_daily_briefing(
        fresh_dash,
        llm_mode="cache-only",
        briefing_cache_path=cache_file,
        published_dashboard_url="https://example.github.io/macrocompass/data/dashboard.json",
    )
    assert res["source"] == "gemini"
    assert res["cached"] is True
    assert cache_file.is_file()
    saved = load_briefing_cache(cache_file)
    assert saved is not None and saved["as_of_date"] == "2026-12-15"

    # Verifica invalidación por deriva fuerte de score (>= 1.5 pts) y por cambio de modelo
    drifted = _calm_tuesday_dashboard()
    drifted["summary"]["growth_macro_score"] = 54.0
    ok, reason = is_cached_briefing_reusable(saved, drifted, model="gemini-helium")
    assert ok is False
    assert reason.startswith("score_drifted:")

    ok_model, reason_model = is_cached_briefing_reusable(saved, _calm_tuesday_dashboard(), model="gemini-4-hydrogen")
    assert ok_model is False
    assert reason_model == "model_mismatch:gemini-helium!=gemini-4-hydrogen"

    assert build_briefing_cache_snapshot(published_dash) is not None
    save_briefing_cache(cache_file, saved)


def test_gemini_helium_supports_minimal_thinking_level(monkeypatch):
    captured_levels: list[str] = []

    def fake_post(url: str, headers: dict[str, str], json: dict[str, Any], timeout: float):
        lvl = (json.get("generationConfig", {}).get("thinkingConfig") or {}).get("thinkingLevel", "")
        captured_levels.append(lvl)
        return _FakeResponse(
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": __import__("json").dumps(_valid_gemini_briefing_json(), ensure_ascii=False)}]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr("app.llm_briefing.requests.post", fake_post)
    res = enrich_daily_briefing_with_gemini(
        _calm_tuesday_dashboard(),
        api_key="test-key",
        model="gemini-helium",
        thinking_level="MINIMAL",
        enable_grounding=False,
    )
    assert captured_levels == ["MINIMAL"]
    assert res["source"] == "gemini"
    assert res["model"] == "gemini-helium"
    assert res["model_label"] == "Gemini Helium"


def test_briefing_cache_invalidates_on_intraday_to_eod_and_anchor_drift():
    """Valida key_levels tipo lista, invalidación intradía->cierre NY, drifts ancla y tolerancia 1.0."""

    def _make_dash(
        *,
        fetched_utc: str,
        score: float = 44.9,
        qqq_px: float = 676.54,
        policy_bp: float = 57.0,
        credit_buy: bool = False,
    ) -> dict[str, Any]:
        dash = _calm_tuesday_dashboard()
        dash["as_of_date"] = "2026-12-18"
        dash["metadata"] = {
            "last_fetched_utc": fetched_utc,
            "data_quality": {"fetched_after_ny_close": fetched_utc >= "2026-12-18T21:15:00Z"},
        }
        dash["summary"]["growth_macro_score"] = score
        dash["summary"]["credit_priority_buy"] = credit_buy
        dash["summary"]["tactical_radar"] = {
            "key_levels": [
                {"ticker": "QQQ", "price": qqq_px},
                {"ticker": "SMH", "price": 432.0},
            ]
        }
        dash["modules"] = [
            {"id": "real_rates", "number": 2, "category": "macro", "kpis": {"policy_spread_bp": policy_bp}}
        ]
        return dash

    intraday = _make_dash(fetched_utc="2026-12-18T17:04:00Z")
    intraday["summary"]["daily_briefing"].update(_valid_gemini_briefing_json())
    intraday["summary"]["daily_briefing"]["source"] = "gemini"
    intraday["summary"]["daily_briefing"]["model"] = "gemini-helium"
    intraday["summary"]["daily_briefing"]["model_label"] = "Gemini Helium"
    intraday["summary"]["daily_briefing"]["grounded"] = False

    snap = build_briefing_cache_snapshot(intraday)
    assert snap is not None
    assert snap["fetched_after_ny_close"] is False
    assert snap["qqq_price"] == 676.54
    assert snap["policy_spread_bp"] == 57.0
    assert snap["credit_priority_buy"] is False

    # Intradía -> cierre oficial NY invalida caché
    eod_same = _make_dash(fetched_utc="2026-12-19T06:16:00Z")
    ok, reason = is_cached_briefing_reusable(snap, eod_same, model="gemini-helium")
    assert ok is False
    assert reason == "intraday_to_eod_upgrade"

    # Base EOD cache para probar drifts individuales
    eod_base = _make_dash(fetched_utc="2026-12-19T06:16:00Z")
    eod_base["summary"]["daily_briefing"] = intraday["summary"]["daily_briefing"]
    eod_snap = build_briefing_cache_snapshot(eod_base)
    assert eod_snap is not None and eod_snap["fetched_after_ny_close"] is True

    # Micro-variación 0.4 -> HIT
    ok_hit, reason_hit = is_cached_briefing_reusable(
        eod_snap, _make_dash(fetched_utc="2026-12-19T07:00:00Z", score=45.3), model="gemini-helium"
    )
    assert ok_hit is True and reason_hit == "cache_hit"

    # Deriva 1.2 (>= 1.0) -> invalida
    ok_sc, reason_sc = is_cached_briefing_reusable(
        eod_snap, _make_dash(fetched_utc="2026-12-19T07:00:00Z", score=46.1), model="gemini-helium"
    )
    assert ok_sc is False and reason_sc.startswith("score_drifted:")

    # Policy spread drift >= 5 pb -> invalida
    ok_pol, reason_pol = is_cached_briefing_reusable(
        eod_snap, _make_dash(fetched_utc="2026-12-19T07:00:00Z", policy_bp=67.0), model="gemini-helium"
    )
    assert ok_pol is False and reason_pol.startswith("policy_spread_drifted:")

    # QQQ price drift >= 0.5% -> invalida
    ok_qqq, reason_qqq = is_cached_briefing_reusable(
        eod_snap, _make_dash(fetched_utc="2026-12-19T07:00:00Z", qqq_px=681.0), model="gemini-helium"
    )
    assert ok_qqq is False and reason_qqq.startswith("qqq_price_drifted:")

    # Cambio en credit_priority_buy -> invalida
    ok_cr, reason_cr = is_cached_briefing_reusable(
        eod_snap, _make_dash(fetched_utc="2026-12-19T07:00:00Z", credit_buy=True), model="gemini-helium"
    )
    assert ok_cr is False and reason_cr == "credit_buy_changed"





