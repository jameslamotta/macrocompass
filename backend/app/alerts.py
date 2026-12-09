"""Sistema de alertas diarias al cierre de NY (Telegram Bot + Email SMTP opcional).

Solo envía notificación cuando cambia el régimen de temperatura o se activa la
Alerta Temprana Tech (transición de inactiva a activa), salvo que se pase --force.

Uso:
    python -m app.alerts --dry-run
    python -m app.alerts
    python -m app.alerts --force
"""

from __future__ import annotations

import argparse
import html
import logging
import smtplib
import sys
from datetime import date, datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import requests

# Permitir ejecución directa (`python backend/app/alerts.py`) además de `python -m app.alerts`
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.config import get_env_settings, load_weights_config
from app.data_fetcher import DataRepository
from app.database import MacroDatabase
from app.indicators import compute_all_indicators
from app.scoring import build_dashboard_payload, compute_module_scores_and_composite

logger = logging.getLogger(__name__)

_SHORT_MODULE_LABELS: dict[str, str] = {
    "liquidity": "Liquidez",
    "real_rates": "Tipos",
    "economic_growth": "Crecimiento",
    "inflation": "Inflación",
    "price_of_risk": "Crédito",
    "tech_extension": "Tech/Semis",
    "market_breadth": "Amplitud",
    "volatility": "Volatilidad",
    "cyclicals_defensives": "Cícl./Def.",
}

_HTML_BOLD_PREFIXES: tuple[str, ...] = (
    "🧭 ",
    "🔴 ",
    "🟠 ",
    "⚪ ",
    "🔵 ",
    "🟢 ",
    "🎯 ",
    "📈 ",
    "⚖️ ",
    "⚡ ",
    "🔎 ",
)


def _get_zone_bounds(summary: dict[str, Any]) -> tuple[float, float, float]:
    """Devuelve (cap_max, euph_min, proximity_pts) desde summary o config/weights.yaml."""
    zt = summary.get("zone_thresholds") or {}
    cfg_zt: dict[str, Any] = {}
    if not zt or "alert_proximity_pts" not in zt:
        try:
            cfg_zt = load_weights_config().get("zone_thresholds", {}) or {}
        except Exception:
            cfg_zt = {}
    cap_max = float(zt.get("capitulation_max", cfg_zt.get("capitulation_max", 25.0)))
    euph_min = float(zt.get("euphoria_min", cfg_zt.get("euphoria_min", 76.0)))
    prox_pts = float(zt.get("alert_proximity_pts", cfg_zt.get("alert_proximity_pts", 4.0)))
    return cap_max, euph_min, prox_pts


def _format_date_es(iso_date: str) -> str:
    parts = iso_date.split("-")
    return f"{parts[2]}/{parts[1]}/{parts[0]}" if len(parts) == 3 else iso_date


def _score_bar(score: float, width: int = 10) -> str:
    clamped = max(0.0, min(100.0, score))
    filled = int(round((clamped / 100.0) * width))
    return "█" * filled + "░" * (width - filled)


def _describe_trend(delta_1w: float | None, delta_1m: float | None) -> str:
    """Resume dirección y ritmo del score a partir de sus deltas semanales y mensuales."""
    w = float(delta_1w) if delta_1w is not None else None
    m = float(delta_1m) if delta_1m is not None else None

    if w is not None and m is not None:
        if w >= 3.0 or (w >= 1.5 and m >= 6.0):
            label = "↗️ Acelerando al alza"
        elif w >= 1.2 or m >= 3.5:
            label = "↗️ Subiendo hacia riesgo"
        elif w <= -3.0 or (w <= -1.5 and m <= -6.0):
            label = "↘️ Enfriándose rápido"
        elif w <= -1.2 or m <= -3.5:
            label = "↘️ Moderándose"
        else:
            label = "→ Lateral / estable"
        return f"{label} ({w:+.1f} pts 1S · {m:+.1f} pts 1M)"
    if w is not None:
        arrow = "↗️ Al alza" if w >= 1.2 else ("↘️ A la baja" if w <= -1.2 else "→ Estable")
        return f"{arrow} ({w:+.1f} pts 1S)"
    if m is not None:
        arrow = "↗️ Al alza" if m >= 3.5 else ("↘️ A la baja" if m <= -3.5 else "→ Estable")
        return f"{arrow} ({m:+.1f} pts 1M)"
    return "→ Sin referencia semanal/mensual"


def _describe_proximity(
    score: float,
    cap_max: float,
    euph_min: float,
    prox_pts: float,
    delta_1w: float | None,
    delta_1m: float | None,
) -> str:
    """Explica a cuántos puntos está el score de Euforia o Capitulación."""
    dist_euph = euph_min - score
    dist_cap = score - cap_max
    rising = (delta_1w is not None and delta_1w >= 1.2) or (delta_1m is not None and delta_1m >= 3.5)
    falling = (delta_1w is not None and delta_1w <= -1.2) or (delta_1m is not None and delta_1m <= -3.5)

    if score >= euph_min:
        return f"En zona de Euforia (+{score - euph_min:.1f} pts sobre ≥{euph_min:.0f})."
    if dist_euph <= prox_pts:
        return f"A solo {dist_euph:.1f} pts de Euforia (≥{euph_min:.0f}) — los indicadores se están acercando a zona de venta."
    if score < cap_max:
        return f"En zona de Capitulación (-{cap_max - score:.1f} pts bajo <{cap_max:.0f})."
    if dist_cap <= prox_pts:
        return f"A solo {dist_cap:.1f} pts de Capitulación (<{cap_max:.0f}) — los indicadores se están acercando a ventana de compra."
    if dist_euph <= 12.0:
        suffix = " (avanzando hacia zona de venta)." if rising else "."
        return f"A {dist_euph:.1f} pts de Euforia (≥{euph_min:.0f}){suffix}"
    if dist_cap <= 15.0:
        suffix = " (acercándose a zona de compra)." if falling else "."
        return f"A {dist_cap:.1f} pts de Capitulación (<{cap_max:.0f}){suffix}"
    return f"A {dist_euph:.1f} pts de Euforia (≥{euph_min:.0f}) y {dist_cap:.1f} pts de Capitulación (<{cap_max:.0f})."


def _tactical_action(
    score: float,
    ew_active: bool,
    sahm_caution: bool,
    cap_max: float,
    euph_min: float,
    prox_pts: float,
) -> str:
    """Devuelve una instrucción operativa directa según zona, proximidad y Alerta Tech."""
    if score >= euph_min:
        return (
            "VENTA PARCIAL · Recorta 15–30% en tecnológicas/beta alta ganadoras "
            "y pasa a liquidez o renta fija corta. Prohibido comprar por FOMO."
        )
    if ew_active:
        return (
            "TOMA PARCIAL TÁCTICA · Alerta Tech activa: valora recortar 10–15% "
            "en tech/semis extendidos y ajusta stops dinámicos."
        )
    if score >= euph_min - prox_pts:
        return (
            f"PREPARA VENTAS · Muy cerca de Euforia (≥{euph_min:.0f}): define órdenes "
            "escalonadas de venta parcial (10–20%) en tech, sube stops y no añadas capital."
        )
    if score >= 65.0:
        return (
            f"CAUTELA ALCISTA · No persigas rallies; identifica qué posiciones tech "
            f"recortarás si el score cruza {euph_min:.0f}."
        )
    if score < cap_max:
        sahm_note = " (Sahm ≥ 0.50: espacia los tramos varias semanas)." if sahm_caution else "."
        return f"VENTANA DE COMPRA · Despliega liquidez en 3–4 tramos en QQQ/SPY y líderes de calidad{sahm_note}"
    if score <= cap_max + prox_pts:
        return (
            f"PREPARA COMPRAS · Muy cerca de Capitulación (<{cap_max:.0f}): ten caja lista "
            "para un primer tramo escalonado en QQQ/SPY; prohibido vender por pánico."
        )
    if score < 40.0:
        return (
            f"NO VENDER POR PÁNICO · Empieza el estrés; prepara lista y tramos "
            f"escalonados por si perfora {cap_max:.0f}."
        )
    return (
        f"MANTENER · Sin señal extrema. Sigue invertido y espera ≥{euph_min:.0f} "
        f"(o Alerta Tech) para recortar tech, o <{cap_max:.0f} para aportar extra."
    )


def _plain_to_telegram_html(message: str) -> str:
    """Convierte el mensaje plano a HTML seguro de Telegram resaltando encabezados clave."""
    styled: list[str] = []
    for line in message.splitlines():
        escaped = html.escape(line, quote=False)
        if any(line.startswith(prefix) for prefix in _HTML_BOLD_PREFIXES):
            styled.append(f"<b>{escaped}</b>")
        else:
            styled.append(escaped)
    return "\n".join(styled)


def evaluate_alert_trigger(
    payload: dict[str, Any],
    last_alert: dict[str, Any] | None,
    force: bool = False,
    weekly_summary: bool = False,
    today_utc: date | None = None,
) -> tuple[bool, list[str]]:
    """Determina si corresponde emitir alerta (cambio de régimen, Alerta Tech, aproximación o resumen semanal)."""
    summary = payload["summary"]
    score = float(summary["growth_macro_score"])
    regime_key = summary["regime"]["key"]
    regime_label = summary["regime"]["label"]
    ew_active = bool(summary["early_warning_tech"]["active"])
    cap_max, euph_min, prox_pts = _get_zone_bounds(summary)

    reasons: list[str] = []
    if force:
        reasons.append("Envío forzado (--force)")
        return True, reasons

    if last_alert is None:
        reasons.append(f"Estado inicial registrado ({regime_label})")
        if ew_active:
            reasons.append("Alerta Temprana Tech ACTIVA")
        return True, reasons

    prev_regime_key = last_alert.get("regime_key")
    prev_regime_label = last_alert.get("regime_label", prev_regime_key)
    prev_ew = bool(last_alert.get("tech_early_warning", 0))
    prev_score_raw = last_alert.get("score")
    prev_score = float(prev_score_raw) if prev_score_raw is not None else None

    if regime_key != prev_regime_key:
        reasons.append(f"Cambio de régimen: {prev_regime_label} → {regime_label}")

    if ew_active and not prev_ew:
        reasons.append("Activación de Alerta Temprana Tech (Riesgo de Techo Tech)")

    # Aviso anticipado único al entrar en los últimos `prox_pts` antes de Euforia o Capitulación
    near_euph_th = euph_min - prox_pts
    near_cap_th = cap_max + prox_pts
    if prev_score is not None and prox_pts > 0:
        if near_euph_th <= score < euph_min and prev_score < near_euph_th:
            reasons.append(
                f"Aproximación a Euforia ({score:.1f}/100 · a {euph_min - score:.1f} pts de ≥{euph_min:.0f})"
            )
        elif cap_max <= score <= near_cap_th and prev_score > near_cap_th:
            reasons.append(
                f"Aproximación a Capitulación ({score:.1f}/100 · a {score - cap_max:.1f} pts de <{cap_max:.0f})"
            )

    # Resumen semanal único al cierre de viernes (o sábado si el viernes fue festivo en EE. UU.)
    as_of_str = str(payload.get("as_of_date") or "")
    last_as_of_str = str(last_alert.get("as_of_date") or "")
    if weekly_summary and not reasons and as_of_str and as_of_str != last_as_of_str:
        try:
            as_of_dt = date.fromisoformat(as_of_str)
        except ValueError:
            as_of_dt = None
        if as_of_dt is not None:
            ref_dt = today_utc or datetime.now(timezone.utc).date()
            if as_of_dt.weekday() == 4 or (ref_dt.weekday() == 5 and as_of_dt.weekday() < 5):
                reasons.append("Resumen semanal (cierre de semana)")

    return len(reasons) > 0, reasons


def format_alert_message(
    payload: dict[str, Any],
    reasons: list[str],
    last_alert: dict[str, Any] | None = None,
) -> str:
    """Construye una alerta compacta y escaneable orientada a acción táctica y tendencia."""
    summary = payload["summary"]
    regime = summary["regime"]
    ew = summary["early_warning_tech"]
    score = float(summary["growth_macro_score"])
    bofa_0_10 = summary.get("bofa_scale_0_10", round(score / 10.0, 1))
    macro_sub = summary.get("macro_subscore")
    market_sub = summary.get("market_subscore")
    macro_w = summary.get("macro_weight_pct", 70)
    market_w = summary.get("market_weight_pct", 30)
    macro_sent = (summary.get("macro_sentiment") or {}).get("label")
    market_sent = (summary.get("market_sentiment") or {}).get("label")
    delta_1w = summary.get("score_1w_delta")
    delta_1m = summary.get("score_1m_delta")
    cap_max, euph_min, prox_pts = _get_zone_bounds(summary)
    date_es = _format_date_es(str(payload["as_of_date"]))
    is_weekly = any(r.startswith("Resumen semanal") for r in reasons)

    color_dot = {
        "red": "🔴",
        "amber": "🟠",
        "slate": "⚪",
        "teal": "🔵",
        "green": "🟢",
    }.get(regime.get("color", "slate"), "⚪")

    title_line = (
        f"🧭 MacroCompass · Resumen semanal ({date_es})"
        if is_weekly
        else f"🧭 MacroCompass · Cierre {date_es}"
    )
    lines = [
        title_line,
        f"{color_dot} {str(regime['label']).upper()} — {score:.1f} / 100 ({bofa_0_10:.1f}/10 BofA)",
        f"[{_score_bar(score)}] 0 🟢{cap_max:.0f} ─── {euph_min:.0f}🔴 100",
        "",
        "🎯 ACCIÓN TÁCTICA",
        f"• {_tactical_action(score, bool(ew.get('active')), bool(regime.get('sahm_caution')), cap_max, euph_min, prox_pts)}",
    ]

    if summary.get("credit_priority_buy"):
        triggers = summary.get("credit_priority_triggers") or []
        trig_str = ", ".join(triggers) if triggers else "estrés crediticio confirmado"
        lines.append(f"• 🟢 Crédito prioritario activo: {trig_str}.")

    lines.extend(
        [
            "",
            "📈 TENDENCIA Y PROXIMIDAD",
            f"• Ritmo: {_describe_trend(delta_1w, delta_1m)}",
            f"• Posición: {_describe_proximity(score, cap_max, euph_min, prox_pts, delta_1w, delta_1m)}",
        ]
    )

    if last_alert is not None:
        prev_s = float(last_alert["score"])
        lines.append(
            f"• Última alerta: {prev_s:.1f} ({last_alert['regime_label']}) → {score:.1f} ({score - prev_s:+.1f} pts)"
        )

    if reasons:
        lines.append(f"• Motivo: {' | '.join(reasons)}")

    if macro_sub is not None and market_sub is not None:
        m_tag = f" · {macro_sent}" if macro_sent else ""
        p_tag = f" · {market_sent}" if market_sent else ""
        lines.extend(
            [
                "",
                "⚖️ BLOQUES",
                f"• Macro Puro ({macro_w}%): {macro_sub:.1f}/100{m_tag}",
                f"• Mercado & BofA ({market_w}%): {market_sub:.1f}/100{p_tag}",
            ]
        )
        div = float(market_sub) - float(macro_sub)
        if abs(div) >= 12.0:
            side = "más caliente" if div > 0 else "más frío"
            lines.append(f"• Divergencia: mercado {div:+.1f} pts ({side} que la macro).")

    # Alerta Temprana Tech ordenada con condiciones cumplidas primero
    gate_parts = ""
    if ew.get("min_score") is not None and ew.get("min_macro_score") is not None:
        gate_state = "OK" if ew.get("regime_gate_met", True) else "bloqueado por régimen"
        gate_parts = f" · filtro ≥{ew['min_score']:.0f}/{ew['min_macro_score']:.0f} {gate_state}"

    lines.append("")
    if ew["active"]:
        lines.append(f"⚡ ALERTA TEMPRANA TECH ACTIVA ({ew['conditions_met']}/{ew['required']}{gate_parts})")
    else:
        lines.append(f"⚡ Alerta Tech: inactiva ({ew['conditions_met']}/4 · dispara ≥{ew['required']}{gate_parts})")

    ordered_conds = sorted(ew["conditions"], key=lambda c: not bool(c.get("met")))
    for cond in ordered_conds:
        mark = "✅" if cond["met"] else "▫️"
        lines.append(f"  {mark} {cond['label']} [{cond['reading']}]")

    # Resumen compacto de módulos en dos líneas (extremos arriba/abajo)
    modules = [m for m in payload["modules"] if m.get("score") is not None]
    if modules:
        def _short_mod(m: dict[str, Any]) -> str:
            short = _SHORT_MODULE_LABELS.get(str(m.get("id", "")), str(m["title"]))
            return f"M{m['number']} {short} {float(m['score']):.0f}"

        by_score_desc = sorted(modules, key=lambda m: float(m["score"]), reverse=True)
        hot = by_score_desc[:4]
        cold = list(reversed(by_score_desc[4:]))
        lines.extend(["", "🔎 MÓDULOS (0 compra — 100 euforia)"])
        lines.append("• Más calientes: " + " · ".join(_short_mod(m) for m in hot))
        if cold:
            lines.append("• Más fríos: " + " · ".join(_short_mod(m) for m in cold))

    dashboard_url = get_env_settings().get("dashboard_url")
    if dashboard_url:
        lines.extend(["", f"🔗 Dashboard: {dashboard_url}"])

    return "\n".join(lines)


def send_telegram(message: str, bot_token: str, chat_id: str, timeout: int = 15) -> None:
    """Envía el mensaje formateado con HTML seguro a Telegram mediante Bot API."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    resp = requests.post(
        url,
        json={
            "chat_id": chat_id,
            "text": _plain_to_telegram_html(message),
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=timeout,
    )
    resp.raise_for_status()


def send_email_smtp(
    subject: str,
    body: str,
    host: str,
    port: int,
    user: str | None,
    password: str | None,
    mail_from: str,
    mail_to: str,
) -> None:
    """Envía el aviso por correo electrónico mediante SMTP con STARTTLS."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = mail_from
    msg["To"] = mail_to
    msg.set_content(body)

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.ehlo()
        if port in (587, 25):
            try:
                server.starttls()
                server.ehlo()
            except smtplib.SMTPException:
                pass
        if user and password:
            server.login(user, password)
        server.send_message(msg)


def run_alert_check(
    dry_run: bool = False,
    force: bool = False,
    refresh_data: bool = True,
    weekly_summary: bool = False,
    db: MacroDatabase | None = None,
) -> dict[str, Any]:
    """Ejecuta el ciclo completo de evaluación, decisión y despacho de alertas."""
    env = get_env_settings()
    cfg = load_weights_config()
    database = db or MacroDatabase(env["db_path"])
    repo = DataRepository(db=database)

    df, metadata = repo.load_aligned_dataframe(refresh_if_stale=refresh_data, force_refresh=False)
    ind = compute_all_indicators(df, thresholds=cfg.get("thresholds"))
    scored = compute_module_scores_and_composite(ind, config=cfg)
    payload = build_dashboard_payload(scored, metadata=metadata, config=cfg)

    last_alert = database.get_last_alert()
    should_send, reasons = evaluate_alert_trigger(
        payload,
        last_alert=last_alert,
        force=force,
        weekly_summary=weekly_summary,
    )
    message = format_alert_message(payload, reasons=reasons, last_alert=last_alert)

    summary = payload["summary"]
    sent_channels: list[str] = []
    errors: list[str] = []

    if should_send and not dry_run:
        if env["telegram_bot_token"] and env["telegram_chat_id"]:
            try:
                send_telegram(message, env["telegram_bot_token"], env["telegram_chat_id"])
                sent_channels.append("telegram")
            except Exception as exc:
                logger.error("Error enviando alerta a Telegram: %s", exc)
                errors.append(f"telegram: {exc}")

        if env["smtp_host"] and env["alert_email_to"]:
            mail_from = env["alert_email_from"] or env["smtp_user"] or "macrocompass@localhost"
            subject = (
                f"[MacroCompass] {summary['regime']['label']} "
                f"({summary['growth_macro_score']:.1f}/100)"
                + (" · ⚠️ Riesgo Techo Tech" if summary["early_warning_tech"]["active"] else "")
            )
            try:
                send_email_smtp(
                    subject=subject,
                    body=message,
                    host=env["smtp_host"],
                    port=env["smtp_port"],
                    user=env["smtp_user"],
                    password=env["smtp_pass"],
                    mail_from=mail_from,
                    mail_to=env["alert_email_to"],
                )
                sent_channels.append("email")
            except Exception as exc:
                logger.error("Error enviando alerta por SMTP: %s", exc)
                errors.append(f"email: {exc}")

        if not sent_channels and not errors:
            sent_channels.append("local_log_only")

        database.record_alert(
            as_of_date=payload["as_of_date"],
            score=summary["growth_macro_score"],
            regime_key=summary["regime"]["key"],
            regime_label=summary["regime"]["label"],
            tech_early_warning=bool(summary["early_warning_tech"]["active"]),
            tech_conditions_met=int(summary["early_warning_tech"]["conditions_met"]),
            channels=sent_channels,
            message=message,
            dry_run=False,
        )

    return {
        "as_of_date": payload["as_of_date"],
        "score": summary["growth_macro_score"],
        "regime": summary["regime"]["label"],
        "tech_early_warning": summary["early_warning_tech"]["active"],
        "should_send": should_send,
        "reasons": reasons,
        "dry_run": dry_run,
        "channels_sent": sent_channels,
        "errors": errors,
        "message": message,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MacroCompass — Evaluador diario de alertas macro (Telegram + SMTP)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Evalúa los datos y muestra la alerta generada sin enviar ni modificar el historial.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Fuerza el disparo aunque no haya cambiado el régimen.",
    )
    parser.add_argument(
        "--weekly-summary",
        action="store_true",
        help="Envía un resumen semanal único al cierre de viernes (o sábado si el viernes fue festivo US).",
    )
    parser.add_argument(
        "--no-refresh",
        action="store_true",
        help="Usa únicamente la caché local SQLite sin descargar datos nuevos.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    result = run_alert_check(
        dry_run=args.dry_run,
        force=args.force,
        refresh_data=not args.no_refresh,
        weekly_summary=args.weekly_summary,
    )

    print("=" * 72)
    print(
        f"MacroCompass Alerts | Fecha: {result['as_of_date']} | "
        f"Dry-Run: {result['dry_run']} | Disparar: {result['should_send']}"
    )
    if result["reasons"]:
        print("Motivos:", " | ".join(result["reasons"]))
    else:
        print("Motivos: Sin cambio de régimen, aproximación, Alerta Tech ni cierre semanal pendiente.")
    if result["channels_sent"]:
        print("Canales enviados:", ", ".join(result["channels_sent"]))
    print("-" * 72)
    print(result["message"])
    print("=" * 72)

    if result["errors"]:
        print("Errores de envío:", result["errors"], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
