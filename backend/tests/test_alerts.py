"""Pruebas del motor de alertas (cambio de régimen, Alerta Tech, deduplicación y --dry-run)."""

from __future__ import annotations

from app.alerts import evaluate_alert_trigger, format_alert_message
from app.database import MacroDatabase


def _sample_payload(score: float, regime_key: str, regime_label: str, ew_active: bool) -> dict:
    return {
        "as_of_date": "2026-12-03",
        "summary": {
            "growth_macro_score": score,
            "bofa_scale_0_10": round(score / 10.0, 1),
            "macro_subscore": score - 2.0,
            "market_subscore": min(100.0, score + 4.0),
            "macro_weight_pct": 65,
            "market_weight_pct": 35,
            "regime": {
                "key": regime_key,
                "label": regime_label,
                "color": "red" if score >= 80 else "slate",
                "playbook": "Playbook de prueba.",
            },
            "early_warning_tech": {
                "active": ew_active,
                "conditions_met": 3 if ew_active else 1,
                "required": 3,
                "conditions": [
                    {"id": "extension", "label": "QQQ/SMH", "met": ew_active, "reading": "QQQ +16%"},
                    {"id": "vxn", "label": "^VXN", "met": ew_active, "reading": "^VXN 16.0"},
                    {"id": "liq_rates", "label": "Liq/DFII10", "met": ew_active, "reading": "Liq -1%"},
                    {"id": "breadth_growth", "label": "Amplitud", "met": False, "reading": "Div No"},
                ],
            },
            "credit_priority_buy": False,
            "credit_priority_triggers": [],
        },
        "modules": [
            {"number": 1, "title": "Liquidez Neta", "score": score, "weight": 0.18, "category": "macro"},
            {"number": 6, "title": "Sobreextensión Tech", "score": score, "weight": 0.10, "category": "market"},
        ],
    }


def test_alert_triggers_only_on_regime_change_or_new_tech_warning():
    # 1) Primera ejecución (sin estado previo) -> dispara
    p_neutral = _sample_payload(52.0, "neutral", "Neutral", ew_active=False)
    should, reasons = evaluate_alert_trigger(p_neutral, last_alert=None)
    assert should is True
    assert any("inicial" in r.lower() for r in reasons)

    prev_neutral = {
        "score": 52.0,
        "regime_key": "neutral",
        "regime_label": "Neutral",
        "tech_early_warning": 0,
    }

    # 2) Mismo régimen sin nueva alerta tech -> silencio
    should, reasons = evaluate_alert_trigger(p_neutral, last_alert=prev_neutral)
    assert should is False
    assert reasons == []

    # 3) Cambio de régimen (Neutral -> Euforia extrema) -> dispara
    p_euphoria = _sample_payload(84.0, "euforia_extrema", "Euforia extrema", ew_active=False)
    should, reasons = evaluate_alert_trigger(p_euphoria, last_alert=prev_neutral)
    assert should is True
    assert any("Cambio de régimen" in r for r in reasons)

    # 4) Mismo régimen pero Alerta Temprana Tech pasa de inactiva a activa -> dispara
    p_neutral_ew = _sample_payload(58.0, "neutral", "Neutral", ew_active=True)
    should, reasons = evaluate_alert_trigger(p_neutral_ew, last_alert=prev_neutral)
    assert should is True
    assert any("Alerta Temprana Tech" in r for r in reasons)

    # 5) Si al día siguiente sigue igual (Neutral + Tech EW ya activa) -> silencio (sin spam)
    prev_ew = {
        "score": 58.0,
        "regime_key": "neutral",
        "regime_label": "Neutral",
        "tech_early_warning": 1,
    }
    should, _ = evaluate_alert_trigger(p_neutral_ew, last_alert=prev_ew)
    assert should is False


def test_format_alert_message_and_sqlite_state(tmp_path):
    db = MacroDatabase(tmp_path / "test_alerts.db")
    assert db.get_last_alert() is None

    payload = _sample_payload(83.6, "euforia_extrema", "Euforia extrema", ew_active=True)
    msg = format_alert_message(payload, reasons=["Cambio de régimen"])
    assert "MacroCompass" in msg
    assert "83.6 / 100" in msg
    assert "Macro (65%)" in msg
    assert "Mercado & Posicionamiento (35%)" in msg
    assert "bofa" not in msg.lower()
    assert "ALERTA TEMPRANA TECH ACTIVA" in msg
    assert "ACCIÓN TÁCTICA" in msg
    assert "TENDENCIA Y PROXIMIDAD" in msg

    db.record_alert(
        as_of_date="2026-11-25",
        score=83.5,
        regime_key="euforia_extrema",
        regime_label="Euforia extrema",
        tech_early_warning=True,
        tech_conditions_met=3,
        channels=["local_log_only"],
        message=msg,
        dry_run=False,
        euphoria_signature="NVDA:trim1",
    )
    last = db.get_last_alert()
    assert last is not None
    assert last["regime_key"] == "euforia_extrema"
    assert last["tech_early_warning"] == 1
    assert last["euphoria_signature"] == "NVDA:trim1"


def test_mag7_semis_euphoria_alert_triggers_escalates_and_deduplicates():
    p_neutral = _sample_payload(68.0, "calentamiento", "Calentamiento", ew_active=False)
    p_neutral["summary"]["global_context"] = {
        "kpis": {
            "eurusd_price": 1.045,
            "eurusd_dist_sma200_pct": -3.2,
            "copper_gold_roc_3m_pct": -5.5,
            "cper_roc_3m_pct": -2.1,
            "gld_roc_3m_pct": 3.6,
        },
        "eurusd_signal": {"label": "USD caro · Valorar cobertura EUR", "hedging_stance": "cubrir_nuevos_tramos"},
        "copper_gold_signal": {"label": "Cobre/Oro a la baja · Enfriamiento industrial", "tone": "amber"},
    }
    prev = {
        "as_of_date": "2026-12-10",
        "score": 68.0,
        "regime_key": "calentamiento",
        "regime_label": "Calentamiento",
        "tech_early_warning": 0,
        "euphoria_signature": "",
    }
    euph_trim1 = {
        "assets": [
            {"ticker": "NVDA", "euphoria_score": 78.5, "level": "trim1", "level_label": "Recorte 1", "kpis": {"dist_sma200_pct": 35.0}},
            {"ticker": "AAPL", "euphoria_score": 45.0, "level": "hold", "level_label": "Mantener", "kpis": {"dist_sma200_pct": 6.0}},
        ]
    }
    # 1) NVDA entra en Recorte 1 -> dispara alerta
    should, reasons = evaluate_alert_trigger(p_neutral, last_alert=prev, euphoria_payload=euph_trim1)
    assert should is True
    assert any("Mag7/Semis" in r and "NVDA" in r for r in reasons)

    msg = format_alert_message(p_neutral, reasons, last_alert=prev, euphoria_payload=euph_trim1)
    assert "MAG7 & SEMIS" in msg
    assert "NVDA" in msg
    assert "EUR/USD" not in msg
    assert "COBRE/ORO" in msg

    # 2) Al día siguiente sigue exactamente igual -> silencio (sin spam)
    prev_sent = dict(prev, euphoria_signature="NVDA:trim1")
    should_dup, _ = evaluate_alert_trigger(p_neutral, last_alert=prev_sent, euphoria_payload=euph_trim1)
    assert should_dup is False

    # 3) NVDA escala a Recorte 2 -> vuelve a disparar
    euph_trim2 = {
        "assets": [
            {"ticker": "NVDA", "euphoria_score": 86.2, "level": "trim2", "level_label": "Recorte 2", "kpis": {"dist_sma200_pct": 48.0}},
        ]
    }
    should_esc, reasons_esc = evaluate_alert_trigger(p_neutral, last_alert=prev_sent, euphoria_payload=euph_trim2)
    assert should_esc is True
    assert any("NVDA" in r and "Recorte 2" in r for r in reasons_esc)


def test_proximity_pre_warnings_and_telegram_html_escaping():
    from app.alerts import _plain_to_telegram_html

    prev_warm = {"score": 68.0, "regime_key": "calentamiento", "regime_label": "Calentamiento", "tech_early_warning": 0}
    p_near_euph = _sample_payload(73.2, "calentamiento", "Calentamiento", ew_active=False)
    p_near_euph["summary"]["score_1w_delta"] = 3.8
    p_near_euph["summary"]["score_1m_delta"] = 7.4
    should, reasons = evaluate_alert_trigger(p_near_euph, last_alert=prev_warm)
    assert should is True
    assert any("Aproximación a Euforia" in r for r in reasons)

    # Una vez avisado en pre-euforia (73.2), seguir en 74.5 no repite spam
    prev_near = {"score": 73.2, "regime_key": "calentamiento", "regime_label": "Calentamiento", "tech_early_warning": 0}
    p_still_near = _sample_payload(74.5, "calentamiento", "Calentamiento", ew_active=False)
    should_repeat, _ = evaluate_alert_trigger(p_still_near, last_alert=prev_near)
    assert should_repeat is False

    # Al bajar hacia Capitulación (33 -> 27.5) salta una única aproximación de compra
    prev_fear = {"score": 33.0, "regime_key": "miedo_estres", "regime_label": "Miedo / Estrés", "tech_early_warning": 0}
    p_near_cap = _sample_payload(27.5, "miedo_estres", "Miedo / Estrés", ew_active=False)
    should_cap, reasons_cap = evaluate_alert_trigger(p_near_cap, last_alert=prev_fear)
    assert should_cap is True
    assert any("Aproximación a Capitulación" in r for r in reasons_cap)

    msg = format_alert_message(p_near_euph, reasons=reasons, last_alert=prev_warm)
    assert "PREPARA VENTAS" in msg
    assert "A solo 2.8 pts de Euforia" in msg
    assert "+3.8 pts 1S" in msg

    escaped = _plain_to_telegram_html("🧭 MacroCompass <76 & >25\n• Nota <segura>")
    assert escaped.startswith("<b>🧭 MacroCompass &lt;76 &amp; &gt;25</b>")
    assert "• Nota &lt;segura&gt;" in escaped


def test_weekly_summary_friday_close_holiday_fallback_and_dedup():
    from datetime import date

    prev_tue = {
        "as_of_date": "2026-12-08",
        "score": 30.5,
        "regime_key": "miedo_estres",
        "regime_label": "Miedo / Estrés",
        "tech_early_warning": 0,
    }
    # Miércoles normal -> no dispara resumen semanal
    p_wed = _sample_payload(31.0, "miedo_estres", "Miedo / Estrés", ew_active=False)
    p_wed["as_of_date"] = "2026-12-09"
    should_wed, _ = evaluate_alert_trigger(p_wed, prev_tue, weekly_summary=True, today_utc=date(2026, 12, 9))
    assert should_wed is False

    # Cierre de viernes -> dispara una vez con cabecera de Resumen semanal
    p_fri = _sample_payload(31.2, "miedo_estres", "Miedo / Estrés", ew_active=False)
    p_fri["as_of_date"] = "2026-12-11"
    should_fri, reasons_fri = evaluate_alert_trigger(p_fri, prev_tue, weekly_summary=True, today_utc=date(2026, 12, 11))
    assert should_fri is True
    assert any(r.startswith("Resumen semanal") for r in reasons_fri)
    msg_fri = format_alert_message(p_fri, reasons_fri, prev_tue)
    assert "Resumen semanal (11/12/2026)" in msg_fri

    # Respaldo del sábado con el mismo cierre de viernes -> no duplica
    prev_fri = dict(prev_tue, as_of_date="2026-12-11", score=31.2)
    should_sat_dup, _ = evaluate_alert_trigger(p_fri, prev_fri, weekly_summary=True, today_utc=date(2026, 12, 12))
    assert should_sat_dup is False

    # Viernes festivo en EE. UU. (último cierre jueves 24/12) evaluado el sábado 26/12 -> dispara
    prev_last_wk = dict(prev_tue, as_of_date="2026-12-18")
    p_thu_hol = _sample_payload(31.5, "miedo_estres", "Miedo / Estrés", ew_active=False)
    p_thu_hol["as_of_date"] = "2026-12-24"
    should_hol, reasons_hol = evaluate_alert_trigger(
        p_thu_hol, prev_last_wk, weekly_summary=True, today_utc=date(2026, 12, 26)
    )
    assert should_hol is True
    assert any(r.startswith("Resumen semanal") for r in reasons_hol)


def test_top_risk_pre_warning_triggers_once_and_respects_correction_phase():
    p = _sample_payload(68.0, "calentamiento", "Calentamiento", ew_active=False)
    prev = {
        "as_of_date": "2026-12-10",
        "score": 68.0,
        "regime_key": "calentamiento",
        "regime_label": "Calentamiento",
        "tech_early_warning": 0,
        "euphoria_signature": "TR:low:1",
    }

    def _eu(level, label, score, n, phase="uptrend"):
        return {
            "assets": [
                {
                    "ticker": "NVDA", "euphoria_score": 80.0, "level": "trim1", "level_label": "Recorte 1",
                    "price": 200.0,
                    "kpis": {"dist_sma200_pct": 35.0, "chandelier_stop": 180.0, "stop_dist_pct": -10.0},
                    "price_levels": {"trim1": 190.0, "trim2": 230.0, "sell": 260.0},
                    "confirmation": {"count": 2, "total": 6},
                }
            ],
            "top_risk": {
                "score": score, "level": level, "level_label": label, "triggered": n, "total": 6, "phase": phase,
                "gate_active": level in ("high", "critical"), "qqq_dd_pct": -2.0,
                "checklist": [{"label": "Amplitud corta (sobre SMA50)", "triggered": True, "informative": False}],
            },
        }

    # Escalada a «Elevado» → pre-aviso (además de NVDA nuevo en Recorte 1 si no estaba firmado)
    prev_nvda = dict(prev, euphoria_signature="NVDA:trim1,TR:low:1")
    should, reasons = evaluate_alert_trigger(p, last_alert=prev_nvda, euphoria_payload=_eu("high", "Elevado", 58.0, 4))
    assert should is True
    assert any("Pre-aviso de techo" in r for r in reasons)
    msg = format_alert_message(p, reasons, last_alert=prev_nvda, euphoria_payload=_eu("high", "Elevado", 58.0, 4))
    assert "TECHO TECH" in msg and "Top Risk 58/100" in msg
    assert "stop chandelier $180.00" in msg and "$230.00" in msg  # plan con niveles de precio

    # Mismo estado al día siguiente → silencio (dedupe por token TR)
    prev_same = dict(prev, euphoria_signature="NVDA:trim1,TR:high:4")
    should_dup, _ = evaluate_alert_trigger(p, last_alert=prev_same, euphoria_payload=_eu("high", "Elevado", 58.0, 4))
    assert should_dup is False

    # En fase de corrección no se emite pre-aviso de techo
    should_corr, reasons_corr = evaluate_alert_trigger(
        p, last_alert=prev_nvda, euphoria_payload=_eu("high", "Elevado", 58.0, 4, phase="correction")
    )
    assert not any("Pre-aviso de techo" in r for r in reasons_corr)


def test_tactical_alert_includes_profile_armed_sell_and_macro_brakes():
    p = _sample_payload(74.0, "calentamiento", "Calentamiento", ew_active=False)
    euph = {
        "assets": [
            {
                "ticker": "NVDA",
                "euphoria_score": 89.5,
                "level": "trim2",
                "level_label": "Recorte 2",
                "armed": True,
                "asset_profile": {
                    "key": "high_beta",
                    "label": "Alto beta",
                    "thresholds": {"watch": 68.0, "trim1": 78.0, "trim2": 86.0, "sell": 92.0, "ext_min": 22.0},
                },
                "price": 215.0,
                "kpis": {"dist_sma200_pct": 44.0, "chandelier_stop": 198.0, "stop_dist_pct": -7.9},
                "price_levels": {"trim1": 185.0, "trim2": 210.0, "sell": 240.0},
                "confirmation": {"count": 2, "total": 6, "needed": 3},
            }
        ],
        "top_risk": {
            "score": 61.0,
            "level": "high",
            "level_label": "Elevado",
            "triggered": 4,
            "total": 6,
            "phase": "uptrend",
            "gate_active": True,
            "qqq_dd_pct": -1.8,
            "checklist": [
                {"key": "breadth50", "label": "Amplitud corta (sobre SMA50)", "triggered": True, "informative": False},
                {
                    "key": "credit_brake",
                    "label": "Freno de crédito HYG/LQD · HY OAS (informativo)",
                    "triggered": True,
                    "informative": True,
                    "group": "macro_brake",
                },
                {
                    "key": "rates_brake",
                    "label": "Presión de tipos reales DFII10 (informativo)",
                    "triggered": True,
                    "informative": True,
                    "group": "macro_brake",
                },
            ],
        },
    }
    msg = format_alert_message(p, reasons=["Pre-aviso de techo tecnológico"], euphoria_payload=euph)
    assert "Alto beta" in msg
    assert "Venta táctica ARMADA" in msg
    assert "Frenos macro/crédito: Freno de crédito HYG/LQD · HY OAS; Presión de tipos reales DFII10" in msg
    assert "bofa" not in msg.lower()


def test_goldilocks_trap_and_canaries_alert_trigger_and_dedup():
    p = _sample_payload(69.2, "calentamiento", "Calentamiento", ew_active=False)
    p["summary"]["tactical_radar"] = {
        "goldilocks_trap": {
            "active": True,
            "severity": "high",
            "market_subscore": 91.7,
            "macro_subscore": 59.5,
            "divergence_pts": 32.2,
            "label": "Trampa Goldilocks activa (riesgo elevado)",
            "summary": "Mercado en euforia bajo macro templado.",
            "action": "No perseguir rallies.",
        },
        "top_canaries": {
            "relevant": True,
            "active_count": 3,
            "total": 5,
            "status": "Canarios cantando (riesgo alto de giro)",
            "tone": "red",
            "summary": "3/5 canarios activos.",
            "items": [
                {"id": "c_semis", "label": "Semiconductores liderando a la baja (SMH/QQQ)", "active": True, "reading": "-4%"},
                {"id": "c_credit", "label": "Crédito basura abriéndose (CCC / HY / HYG-LQD)", "active": True, "reading": "+50 pb"},
                {"id": "c_vol", "label": "Volatilidad despertando (^VXN / curva VIX)", "active": True, "reading": "+20%"},
            ],
        },
        "top_confirmation": {"relevant": True, "met_count": 3, "total": 4},
    }
    prev_clean = {
        "as_of_date": "2026-12-02",
        "score": 68.0,
        "regime_key": "calentamiento",
        "regime_label": "Calentamiento",
        "tech_early_warning": 0,
        "euphoria_signature": "",
    }
    should, reasons = evaluate_alert_trigger(p, last_alert=prev_clean)
    assert should is True
    assert any("Trampa Goldilocks" in r for r in reasons)
    assert any("Canarios de techo: 3/5" in r for r in reasons)

    msg = format_alert_message(p, reasons=reasons, last_alert=prev_clean)
    assert "Trampa Goldilocks" in msg
    assert "Canarios de techo 3/5" in msg
    assert "Giro techo 3/4" in msg

    # Deduplicación cuando GT:1 y CN:3 ya se habían notificado
    prev_sent = dict(prev_clean, euphoria_signature="GT:1,CN:3")
    should_dup, _ = evaluate_alert_trigger(p, last_alert=prev_sent)
    assert should_dup is False


def test_confirmed_rollover_turn_and_vwashout_alert_dedup():
    p_v = _sample_payload(48.0, "neutral", "Neutral", ew_active=False)
    p_v["summary"]["tactical_radar"] = {
        "euphoria_confirmed": False,
        "capitulation_confirmed": False,
        "v_washout": {"active": True, "label": "Suelo táctico en V confirmado", "summary": "Washout estabilizado."},
        "signal_phase": {"key": "v_washout_buy", "label": "Suelo táctico en V confirmado"},
    }
    prev = {
        "as_of_date": "2026-12-01",
        "score": 47.0,
        "regime_key": "neutral",
        "regime_label": "Neutral",
        "tech_early_warning": 0,
        "euphoria_signature": "",
    }
    should, reasons = evaluate_alert_trigger(p_v, last_alert=prev)
    assert should is True
    assert any("Suelo táctico en V confirmado" in r for r in reasons)
    msg = format_alert_message(p_v, reasons=reasons, last_alert=prev)
    assert "SUELO TÁCTICO EN V CONFIRMADO" in msg

    prev_vw = dict(prev, euphoria_signature="VW:1")
    should_dup, _ = evaluate_alert_trigger(p_v, last_alert=prev_vw)
    assert should_dup is False


def test_alert_state_3_day_reactivation_and_c11_score_guard(tmp_path):
    """C12: alert_state se actualiza aunque should_send=False para permitir reactivación en día 3; C11: score >= 65 nunca dispara compra."""
    from datetime import date
    from app.alerts import _tactical_action

    db = MacroDatabase(tmp_path / "alerts_c12.sqlite")

    # C11: Con score 73.5 o 68.0 aunque v_washout estuviera activo en un payload sintético, _tactical_action no recomienda compra
    action_73 = _tactical_action(
        score=73.5,
        ew_active=False,
        sahm_caution=False,
        cap_max=25.0,
        euph_min=76.0,
        prox_pts=4.0,
        radar={"v_washout": {"active": True}, "signal_phase": {"key": "v_washout_buy"}},
    )
    assert "SUELO TÁCTICO EN V" not in action_73
    assert "PREPARA VENTAS" in action_73

    action_68 = _tactical_action(
        score=68.0,
        ew_active=False,
        sahm_caution=False,
        cap_max=25.0,
        euph_min=76.0,
        prox_pts=4.0,
        radar={"v_washout": {"active": True}, "signal_phase": {"key": "v_washout_buy"}},
    )
    assert "SUELO TÁCTICO EN V" not in action_68
    assert "CAUTELA ALCISTA" in action_68

    # C12: Día 1 (Alerta Tech ON -> envía y persiste log + alert_state)
    p1 = _sample_payload(72.0, "calentamiento", "Calentamiento", ew_active=True)
    p1["as_of_date"] = "2026-04-06"
    should1, _ = evaluate_alert_trigger(p1, last_alert=db.get_alert_state())
    assert should1 is True
    db.record_alert(
        as_of_date=p1["as_of_date"],
        score=72.0,
        regime_key="calentamiento",
        regime_label="Calentamiento",
        tech_early_warning=True,
        tech_conditions_met=3,
        channels=["local_log_only"],
        message="msg1",
    )
    db.upsert_alert_state(
        as_of_date=p1["as_of_date"],
        score=72.0,
        regime_key="calentamiento",
        regime_label="Calentamiento",
        tech_early_warning=True,
        tech_conditions_met=3,
    )

    # Día 2 (Alerta Tech OFF en el mismo régimen -> should_send=False, pero upsert_alert_state guarda OFF)
    p2 = _sample_payload(70.5, "calentamiento", "Calentamiento", ew_active=False)
    p2["as_of_date"] = "2026-04-07"
    should2, _ = evaluate_alert_trigger(p2, last_alert=db.get_alert_state())
    assert should2 is False
    db.upsert_alert_state(
        as_of_date=p2["as_of_date"],
        score=70.5,
        regime_key="calentamiento",
        regime_label="Calentamiento",
        tech_early_warning=False,
        tech_conditions_met=1,
    )

    # Día 3 (Alerta Tech vuelve a ON en el mismo régimen -> debe volver a disparar)
    p3 = _sample_payload(72.5, "calentamiento", "Calentamiento", ew_active=True)
    p3["as_of_date"] = "2026-04-08"
    should3, reasons3 = evaluate_alert_trigger(p3, last_alert=db.get_alert_state())
    assert should3 is True
    assert any("Alerta Temprana Tech" in r for r in reasons3)

    # Viernes siguiente con weekly_summary=True: compara last_sent_as_of_date ('2026-04-06'), así sí envía
    p4 = _sample_payload(71.0, "calentamiento", "Calentamiento", ew_active=False)
    p4["as_of_date"] = "2026-04-10"
    db.upsert_alert_state(
        as_of_date="2026-04-09",
        score=70.5,
        regime_key="calentamiento",
        regime_label="Calentamiento",
        tech_early_warning=False,
        tech_conditions_met=1,
    )
    should_w, reasons_w = evaluate_alert_trigger(
        p4,
        last_alert=db.get_alert_state(),
        weekly_summary=True,
        today_utc=date(2026, 4, 10),
    )
    assert should_w is True
    assert any("Resumen semanal" in r for r in reasons_w)


def test_off_extreme_zone_disclaimers_in_alerts_and_helper():
    """Valida que salte aviso/disclaimer explícito cuando una compra o venta activa ocurre fuera de Capitulación (<25) o Euforia (≥76)."""
    from app.insights import build_signal_score_disclaimer

    # 1) Venta confirmada con score 66.4 (<76) y Macro 79 -> disclaimer de giro tras techo
    d_sell = build_signal_score_disclaimer("red", "euphoria_confirmed", 66.4, macro_score=79.0)
    assert d_sell["off_extreme_zone"] is True
    assert "por debajo de Euforia" in d_sell["score_disclaimer"]

    # 2) Venta confirmada con score 73.8 (<76) y Macro 84.0 (>=80) -> disclaimer de sobrecalentamiento macro extremo
    d_sell_mac = build_signal_score_disclaimer("red", "euphoria_confirmed", 73.8, macro_score=84.0)
    assert d_sell_mac["off_extreme_zone"] is True
    assert "sobrecalentamiento macro extremo" in d_sell_mac["score_disclaimer"]
    assert "Macro 84.0" in d_sell_mac["score_disclaimer"]

    # 3) Venta con score 78.0 (>=76) -> dentro de zona, SIN disclaimer
    d_sell_in = build_signal_score_disclaimer("red", "euphoria_confirmed", 78.0, macro_score=82.0)
    assert d_sell_in["off_extreme_zone"] is False
    assert d_sell_in["score_disclaimer"] is None

    # 4) Compra por capitulación confirmada con score 33.0 (>=25) -> disclaimer de giro tras suelo
    d_cap = build_signal_score_disclaimer("green", "capitulation_confirmed", 33.0)
    assert d_cap["off_extreme_zone"] is True
    assert "ya ha salido de Capitulación" in d_cap["score_disclaimer"]

    # 5) Compra por lavado táctico en V con score 41.8 (>=25) -> disclaimer de lavado táctico
    d_tac = build_signal_score_disclaimer("green", "tactical_washout_buy", 41.8)
    assert d_tac["off_extreme_zone"] is True
    assert "Lavado Táctico en V" in d_tac["score_disclaimer"]

    # 6) Compra con score 19.5 (<25) -> dentro de zona, SIN disclaimer
    d_cap_in = build_signal_score_disclaimer("green", "capitulation_confirmed", 19.5)
    assert d_cap_in["off_extreme_zone"] is False
    assert d_cap_in["score_disclaimer"] is None

    # 7) Telegram: venta confirmada con score 71.3 (<76) incluye línea ℹ️ de aviso en el mensaje
    p_sell = _sample_payload(71.3, "calentamiento", "Calentamiento", ew_active=False)
    p_sell["summary"]["tactical_radar"] = {
        "euphoria_confirmed": True,
        "capitulation_confirmed": False,
        "v_washout": {"active": False},
        "signal_phase": {"key": "rolling_over", "label": "Girando desde techo"},
    }
    msg_sell = format_alert_message(p_sell, reasons=["Giro de Euforia Global confirmado"])
    assert "ℹ️ Aviso: el score actual (71.3)" in msg_sell
    assert "Euforia (≥76)" in msg_sell

    # 8) Telegram: lavado táctico en V con score 41.8 (>=25) incluye línea ℹ️ de aviso
    p_vw = _sample_payload(41.8, "neutral", "Neutral", ew_active=False)
    p_vw["summary"]["tactical_radar"] = {
        "euphoria_confirmed": False,
        "capitulation_confirmed": False,
        "v_washout": {"active": True},
        "signal_phase": {"key": "v_washout_buy", "label": "Suelo táctico en V"},
    }
    msg_vw = format_alert_message(p_vw, reasons=["Suelo táctico en V confirmado"])
    assert "ℹ️ Aviso: el score actual (41.8)" in msg_vw
    assert "Lavado Táctico en V" in msg_vw

    # 9) Telegram: recorte individual Mag7/Semis con score global 62.0 (<76) incluye aviso en bloque Mag7
    p_mag = _sample_payload(62.0, "neutral", "Neutral", ew_active=False)
    euph_mock = {
        "assets": [
            {
                "ticker": "NVDA",
                "level": "trim1",
                "level_label": "Recorte 1 (10%)",
                "euphoria_score": 86.0,
                "kpis": {},
            }
        ]
    }
    msg_mag = format_alert_message(p_mag, reasons=["NVDA entra en Recorte 1"], euphoria_payload=euph_mock)
    assert "el score global (62.0) está fuera de Euforia" in msg_mag

    # 10) W4: Lavado Táctico en V con score 59.0 y Macro alta (64.4) muestra disclaimer claro y _tactical_action sí reconoce washout
    d_w4 = build_signal_score_disclaimer("green", "tactical_washout_buy", 59.0, macro_score=64.4)
    assert d_w4["off_extreme_zone"] is True
    assert "Macro alta" in d_w4["score_disclaimer_short"]
    assert "64.4" in d_w4["score_disclaimer"]

    # 11) Telegram: aviso informativo «Rebote táctico bajo Muro de Subidas» aparece en el mensaje sin disparar compra Verde
    p_hw = _sample_payload(51.2, "neutral", "Neutral", ew_active=False)
    p_hw["summary"]["tactical_radar"] = {
        "euphoria_confirmed": False,
        "capitulation_confirmed": False,
        "v_washout": {"active": False},
        "hike_wall_rebound": {
            "active": True,
            "label": "Rebote táctico bajo Muro de Subidas",
            "summary": "Mercado descarga pánico con QQQ > SMA15 bajo Muro de Subidas.",
            "caution": "No equivale a una señal Verde estructural (riesgo de bear-market rally tipo jul-2022).",
        },
        "signal_phase": {"key": "neutral_drift", "label": "Equilibrio"},
    }
    msg_hw = format_alert_message(p_hw, reasons=["Resumen semanal (cierre de semana)"])
    assert "Rebote táctico bajo Muro de Subidas" in msg_hw
    assert "No equivale a una señal Verde estructural" in msg_hw


