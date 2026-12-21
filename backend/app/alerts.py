"""Sistema de alertas diarias al cierre de NY (Telegram Bot + Email SMTP opcional).

Envía notificación únicamente cuando ocurre un evento relevante (salvo --force):
  1) Cambio de régimen de temperatura (Capitulación / Miedo / Neutral / Calentamiento / Euforia).
  2) Activación de la Alerta Temprana Tech (transición de inactiva a activa).
  3) Aproximación a ±4 pts de Euforia o Capitulación (aviso único).
  4) Nueva señal o escalada de venta en euforia en Mag7 / Semiconductores (Recorte 1 / Recorte 2 / Venta táctica).
  5) Resumen semanal único al cierre del viernes (con --weekly-summary).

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
from app.euphoria import build_euphoria_payload
from app.indicators import compute_all_indicators
from app.insights import build_signal_score_disclaimer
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
    "🔥 ",
    "🏭 ",
    "🔎 ",
)

_SELL_LEVEL_RANK: dict[str, int] = {"trim1": 1, "trim2": 2, "sell": 3}
_SELL_LEVEL_SHORT: dict[str, str] = {"trim1": "Recorte 1 (10%)", "trim2": "Recorte 2 (+15%)", "sell": "Venta táctica (+20%)"}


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


def _parse_euphoria_signature(sig: str | None) -> dict[str, str]:
    """Convierte 'NVDA:trim2,SMH:trim1' en {'NVDA': 'trim2', 'SMH': 'trim1'}."""
    out: dict[str, str] = {}
    if not sig:
        return out
    for part in str(sig).split(","):
        if ":" in part:
            t, lv = part.split(":", 1)
            t, lv = t.strip(), lv.strip()
            if t and lv in _SELL_LEVEL_RANK:
                out[t] = lv
    return out


_TOP_RISK_RANK: dict[str, int] = {"low": 0, "moderate": 1, "high": 2, "critical": 3}


def _top_risk_token(top_risk: dict[str, Any] | None) -> str:
    """Token deduplicable del Top Risk (p. ej. 'TR:high:4') incluido en la firma de euforia."""
    if not top_risk or top_risk.get("level") not in _TOP_RISK_RANK:
        return ""
    return f"TR:{top_risk['level']}:{int(top_risk.get('triggered') or 0)}"


def _parse_top_risk_signature(sig: str | None) -> tuple[str | None, int | None]:
    """Extrae (nivel, señales activas) del token 'TR:nivel:n' de una firma previa."""
    if not sig:
        return None, None
    for part in str(sig).split(","):
        part = part.strip()
        if part.startswith("TR:"):
            bits = part.split(":")
            if len(bits) == 3 and bits[1] in _TOP_RISK_RANK:
                try:
                    return bits[1], int(bits[2])
                except ValueError:
                    return bits[1], None
    return None, None


def _radar_top_tokens(radar: dict[str, Any] | None) -> list[str]:
    """Tokens deduplicables de Trampa Goldilocks, Canarios, Giro Euforia, Giro Capitulación y Washout en V."""
    if not isinstance(radar, dict):
        return []
    tokens: list[str] = []
    if (radar.get("goldilocks_trap") or {}).get("active"):
        tokens.append("GT:1")
    canaries = radar.get("top_canaries") or {}
    if canaries.get("relevant") and canaries.get("active_count") is not None:
        tokens.append(f"CN:{int(canaries['active_count'])}")
    if radar.get("euphoria_confirmed"):
        tokens.append("EC:1")
    if radar.get("capitulation_confirmed"):
        tokens.append("CC:1")
    if (radar.get("v_washout") or {}).get("active"):
        tokens.append("VW:1")
    return tokens


def _parse_radar_top_tokens(sig: str | None) -> tuple[bool, int | None]:
    """Extrae (goldilocks_trap_prev, canaries_prev) de una firma previa."""
    gt_prev = False
    cn_prev: int | None = None
    if not sig:
        return gt_prev, cn_prev
    for part in str(sig).split(","):
        part = part.strip()
        if part == "GT:1":
            gt_prev = True
        elif part.startswith("CN:"):
            try:
                cn_prev = int(part.split(":", 1)[1])
            except ValueError:
                pass
    return gt_prev, cn_prev


def _parse_radar_confirmation_tokens(sig: str | None) -> tuple[bool, bool, bool]:
    """Extrae (euphoria_confirmed_prev, capitulation_confirmed_prev, v_washout_prev) de una firma previa."""
    ec = cc = vw = False
    if not sig:
        return ec, cc, vw
    for part in str(sig).split(","):
        p = part.strip()
        if p == "EC:1":
            ec = True
        elif p == "CC:1":
            cc = True
        elif p == "VW:1":
            vw = True
    return ec, cc, vw


def _extract_euphoria_alert_state(euphoria_payload: dict[str, Any] | None) -> dict[str, Any]:
    """Extrae activos en zona de venta (trim1/trim2/sell), zona de recompra y firma deduplicable."""
    if not euphoria_payload or not isinstance(euphoria_payload, dict):
        return {"sell_assets": [], "rebuy_assets": [], "watch_assets": [], "signature": "", "full_signature": "", "top_risk": None}
    assets = euphoria_payload.get("assets") or []
    sell_assets = sorted(
        [a for a in assets if a.get("level") in _SELL_LEVEL_RANK],
        key=lambda a: (-_SELL_LEVEL_RANK.get(str(a.get("level")), 0), -(a.get("euphoria_score") or 0.0)),
    )
    watch_assets = sorted(
        [a for a in assets if a.get("level") == "watch"],
        key=lambda a: -(a.get("euphoria_score") or 0.0),
    )
    rebuy_assets = sorted(
        [a for a in assets if a.get("level") == "rebuy"],
        key=lambda a: (a.get("euphoria_score") if a.get("euphoria_score") is not None else 999.0),
    )
    sig = ",".join(f"{a['ticker']}:{a['level']}" for a in sorted(sell_assets, key=lambda x: str(x["ticker"])))
    top_risk = euphoria_payload.get("top_risk") if isinstance(euphoria_payload.get("top_risk"), dict) else None
    token = _top_risk_token(top_risk)
    full_sig = ",".join(x for x in (sig, token) if x)
    return {
        "sell_assets": sell_assets,
        "watch_assets": watch_assets,
        "rebuy_assets": rebuy_assets,
        "signature": sig,
        "full_signature": full_sig,
        "top_risk": top_risk,
    }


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
    radar: dict[str, Any] | None = None,
) -> str:
    """Devuelve una instrucción operativa coherente con el Radar Táctico y el plan por tramos."""
    phase_key = ((radar or {}).get("signal_phase") or {}).get("key")
    headwind = bool(((radar or {}).get("monetary_headwind") or {}).get("active"))
    euph_conf = bool((radar or {}).get("euphoria_confirmed"))
    v_wash = bool(((radar or {}).get("v_washout") or {}).get("active")) and (score <= 60.0)
    top_met = int(((radar or {}).get("top_confirmation") or {}).get("met_count") or 0)
    bottom = (radar or {}).get("bottom_confirmation") or {}
    b_met = bottom.get("met_count")
    b_tot = bottom.get("total", 4)

    if phase_key == "post_cap_impulse":
        return (
            "IMPULSO POST-SUELO (NO VENDER PRONTO) · Primer tramo alcista tras capitulación reciente: "
            "mantén posiciones con stop chandelier ceñido sin precipitar recortes estructurales."
        )
    if euph_conf or (score >= euph_min and (phase_key == "rolling_over" or top_met >= 2)):
        return (
            "VENTA ESCALONADA CONFIRMADA · Giro de techo activo: recorta 10/15/20% en Mag7 y Semis extendidos "
            "(conservando núcleo 55%) y aparca en monetario/caja remunerada. Prohibido comprar por FOMO."
        )
    if score >= euph_min:
        if ew_active:
            return (
                "TOMA PARCIAL EN EXTENDIDAS · Euforia + Alerta Tech activa: deshaz un primer tramo (10–15%) "
                "solo en las posiciones más estiradas y sube stops chandelier en el resto."
            )
        return (
            "EUFORIA CON INERCIA INTACTA · Prohibido comprar por FOMO y sube stops chandelier; "
            "espera primera grieta (<SMA20 + giro del score o Alerta Tech) antes de recortar para no vender pronto."
        )
    if ew_active:
        return (
            "VALORACIÓN / EXTENSIÓN TECH EXIGENTE · Alerta Temprana Tech activa: buen momento para deshacer "
            "un tramo (10–15%) en posiciones muy extendidas (ver Sección 3) y ajustar stops chandelier."
        )
    if (v_wash or phase_key == "v_washout_buy") and (score <= 60.0):
        return (
            "SUELO TÁCTICO EN V CONFIRMADO · Pánico rápido de volatilidad ya calmado con tendencia primaria alcista: "
            "ventana táctica para añadir en líderes tech/semis."
        )
    if score >= euph_min - prox_pts:
        return (
            f"PREPARA VENTAS · Muy cerca de Euforia (≥{euph_min:.0f}): define órdenes "
            "escalonadas de venta parcial (10/15/20%) en Mag7/Semis, sube stops y no añadas capital."
        )
    if score >= 65.0:
        return (
            f"CAUTELA ALCISTA · No persigas rallies; identifica qué Mag7/Semis "
            f"recortarás si salta Alerta Tech o gira tras ≥{euph_min:.0f}."
        )
    if score < cap_max:
        if phase_key == "falling_knife" or headwind:
            b_txt = f" · Confirmación suelo {b_met}/{b_tot}" if b_met is not None else ""
            return (
                f"CAPITULACIÓN EN CAÍDA (NO APRESURARSE) · Oportunidad estratégica pero aún sin giro confirmado{b_txt}: "
                "limitarse a preparar niveles o a un tramo 1 pequeño y espaciar tramos 2–3 varias semanas."
            )
        sahm_note = " (Sahm ≥ 0.50: espacia los tramos varias semanas)." if sahm_caution else "."
        return f"VENTANA DE COMPRA · Señal estabilizada en capitulación: despliega liquidez en 3–4 tramos en QQQ/SMH/líderes tech{sahm_note}"
    if score <= cap_max + prox_pts:
        return (
            f"PREPARA COMPRAS · Muy cerca de Capitulación (<{cap_max:.0f}): ten caja lista "
            "para un primer tramo escalonado en QQQ/SPY; prohibido vender por pánico."
        )
    if score < 40.0:
        if phase_key == "turning_up":
            return (
                "GIRO POST-CAPITULACIÓN CONFIRMADO · Rebote validado desde zona de suelo: "
                "ventana favorable para completar tramos 2–3 en QQQ/SMH y líderes."
            )
        return (
            f"NO VENDER POR PÁNICO · Empieza el estrés; prepara lista y tramos "
            f"escalonados por si perfora {cap_max:.0f}."
        )
    return (
        f"MANTENER · Sin señal extrema. Sigue invertido y espera Alerta Tech o giro tras ≥{euph_min:.0f} "
        f"para recortar extendidas, o <{cap_max:.0f} para aportar extra."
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


def _usd(x: Any) -> str:
    try:
        return f"${float(x):,.2f}"
    except (TypeError, ValueError):
        return "N/D"


def _asset_trade_plan(a: dict[str, Any]) -> str:
    """Plan táctico con perfil, niveles de precio, estado armado y señales de techo."""
    lv = str(a.get("level") or "")
    pl = a.get("price_levels") or {}
    kp = a.get("kpis") or {}
    conf = a.get("confirmation") or {}
    prof = a.get("asset_profile") or {}
    parts: list[str] = []
    if prof.get("label"):
        parts.append(str(prof["label"]))
    if a.get("armed"):
        parts.append("🎯 Venta táctica ARMADA")
    elif a.get("holding_rocket"):
        parts.append("🚀 inercia vertical sin grietas")
    stop = kp.get("chandelier_stop")
    if stop is not None and lv in ("trim1", "trim2", "sell", "watch"):
        sd = kp.get("stop_dist_pct")
        parts.append(f"stop chandelier {_usd(stop)}" + (f" ({sd:+.1f}%)" if sd is not None else ""))
    if lv == "watch" and pl.get("trim1") is not None:
        parts.append(f"1.er recorte (10%) ≈ {_usd(pl['trim1'])}")
    elif lv == "trim1" and pl.get("trim2") is not None:
        parts.append(f"próximo: Recorte 2 (+15%) ≳ {_usd(pl['trim2'])}")
    elif lv == "trim2" and pl.get("sell") is not None:
        parts.append(f"próximo: Venta táctica (+20%) ≳ {_usd(pl['sell'])} con confirmación")
    elif lv == "sell":
        parts.append("conservar el núcleo del 55%")
    if conf.get("total"):
        parts.append(f"señales de techo {conf.get('count', 0)}/{conf['total']}")
    return " · ".join(parts)


def _top_risk_block(tr: dict[str, Any] | None) -> list[str]:
    """Bloque compacto del Top Risk de mercado (detalle solo si hay riesgo elevado o ≥ 3 señales)."""
    if not tr or tr.get("score") is None:
        return []
    icon = {"low": "⚪", "moderate": "🟡", "high": "🟠", "critical": "🔴"}.get(str(tr.get("level")), "⚪")
    n, total = int(tr.get("triggered") or 0), int(tr.get("total") or 6)
    out = ["", f"🧨 TECHO TECH: {icon} Top Risk {tr['score']:.0f}/100 ({tr.get('level_label')}) · {n} de {total} señales"]
    if tr.get("phase") == "correction":
        qd = tr.get("qqq_dd_pct")
        out.append(f"• QQQ corrige {qd:+.1f}% desde máximos: riesgo de techo atenuado (fase de corrección).")
        return out
    detail = n >= 3 or str(tr.get("level")) in ("high", "critical")
    if detail:
        active = [c["label"] for c in (tr.get("checklist") or []) if c.get("triggered") and not c.get("informative")]
        if active:
            out.append("• Activas: " + "; ".join(active[:4]))
        brakes = [
            c["label"].replace(" (informativo)", "")
            for c in (tr.get("checklist") or [])
            if c.get("triggered") and c.get("group") == "macro_brake"
        ]
        if brakes:
            out.append("• Frenos macro/crédito: " + "; ".join(brakes[:4]))
        if tr.get("gate_active"):
            out.append("• Puerta macro por Top Risk activa: Recorte 2 habilitado sobre umbral de perfil.")
    return out


def evaluate_alert_trigger(
    payload: dict[str, Any],
    last_alert: dict[str, Any] | None,
    force: bool = False,
    weekly_summary: bool = False,
    today_utc: date | None = None,
    euphoria_payload: dict[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """Determina si corresponde emitir alerta (régimen, Alerta Tech, aproximación, Mag7/Semis o resumen semanal)."""
    summary = payload["summary"]
    score = float(summary["growth_macro_score"])
    regime_key = summary["regime"]["key"]
    regime_label = summary["regime"]["label"]
    ew_active = bool(summary["early_warning_tech"]["active"])
    cap_max, euph_min, prox_pts = _get_zone_bounds(summary)

    euph_state = _extract_euphoria_alert_state(euphoria_payload)

    reasons: list[str] = []
    if force:
        reasons.append("Envío forzado (--force)")
        return True, reasons

    if last_alert is None:
        reasons.append(f"Estado inicial registrado ({regime_label})")
        if ew_active:
            reasons.append("Alerta Temprana Tech ACTIVA")
        if euph_state["sell_assets"]:
            top_s = ", ".join(f"{a['ticker']} ({a['level_label']})" for a in euph_state["sell_assets"][:4])
            reasons.append(f"Venta en Euforia Mag7/Semis: {top_s}")
        return True, reasons

    prev_regime_key = last_alert.get("regime_key")
    prev_regime_label = last_alert.get("regime_label", prev_regime_key)
    prev_ew = bool(last_alert.get("tech_early_warning", 0))
    prev_score_raw = last_alert.get("score")
    prev_score = float(prev_score_raw) if prev_score_raw is not None else None
    prev_euph_map = _parse_euphoria_signature(last_alert.get("euphoria_signature"))

    if regime_key != prev_regime_key:
        reasons.append(f"Cambio de régimen: {prev_regime_label} → {regime_label}")

    if ew_active and not prev_ew:
        reasons.append("Activación de Alerta Temprana Tech (Valoración / Extensión Tech Exigente)")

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

    # Nueva señal o escalada en Mag7 / Semiconductores (trim1 / trim2 / sell)
    escalated: list[str] = []
    for a in euph_state["sell_assets"]:
        t = str(a["ticker"])
        lv = str(a["level"])
        prev_lv = prev_euph_map.get(t)
        if prev_lv is None or _SELL_LEVEL_RANK[lv] > _SELL_LEVEL_RANK.get(prev_lv, 0):
            escalated.append(f"{t} ({_SELL_LEVEL_SHORT.get(lv, lv)})")
    if escalated:
        reasons.append("Venta en Euforia Mag7/Semis: " + ", ".join(escalated[:5]))

    # Pre-aviso de techo tecnológico (Top Risk de mercado): solo en fase alcista, ante escalada de nivel o de señales
    tr = euph_state.get("top_risk")
    if tr and tr.get("phase") != "correction" and tr.get("level") in _TOP_RISK_RANK:
        prev_lvl, prev_n = _parse_top_risk_signature(last_alert.get("euphoria_signature"))
        cur_rank = _TOP_RISK_RANK[tr["level"]]
        prev_rank = _TOP_RISK_RANK.get(prev_lvl or "low", 0)
        n_now = int(tr.get("triggered") or 0)
        total = int(tr.get("total") or 6)
        if cur_rank >= 2 and cur_rank > prev_rank:
            reasons.append(
                f"Pre-aviso de techo tech: Top Risk {tr.get('score'):.0f}/100 ({tr.get('level_label')}) · {n_now} de {total} señales"
            )
        elif cur_rank >= 1 and n_now >= 3 and (prev_n is None or prev_n < 3):
            reasons.append(f"Pre-aviso de techo tech: {n_now} de {total} señales de techo activas (Top Risk {tr.get('score'):.0f}/100)")

    # Trampa Goldilocks, Canarios y Confirmaciones de Giro (Sección 1 · deduplicados por firma)
    radar = summary.get("tactical_radar") or {}
    prev_sig = last_alert.get("euphoria_signature")
    prev_gt, prev_cn = _parse_radar_top_tokens(prev_sig)
    prev_ec, prev_cc, prev_vw = _parse_radar_confirmation_tokens(prev_sig)
    gtrap = radar.get("goldilocks_trap") or {}
    if gtrap.get("active") and not prev_gt:
        ms = gtrap.get("market_subscore")
        mc = gtrap.get("macro_subscore")
        detail = f" (Mercado {ms:.0f} vs Macro {mc:.0f})" if (ms is not None and mc is not None) else ""
        reasons.append(f"Trampa Goldilocks activa{detail}")
    canaries = radar.get("top_canaries") or {}
    if canaries.get("relevant") and int(canaries.get("active_count") or 0) >= 3 and (prev_cn is None or prev_cn < 3):
        reasons.append(f"Canarios de techo: {int(canaries['active_count'])}/{int(canaries.get('total') or 5)} activos")
    if radar.get("euphoria_confirmed") and not prev_ec:
        reasons.append("Giro de Euforia Global confirmado (ventana óptima de recorte)")
    if radar.get("capitulation_confirmed") and not prev_cc:
        reasons.append("Giro de Capitulación confirmado (ventana para tramos 2–3)")
    if (radar.get("v_washout") or {}).get("active") and not prev_vw:
        reasons.append("Suelo táctico en V confirmado (washout de volatilidad estabilizado)")

    # Resumen semanal único al cierre de viernes (o sábado si el viernes fue festivo en EE. UU.)
    as_of_str = str(payload.get("as_of_date") or "")
    last_as_of_str = str(last_alert.get("last_sent_as_of_date") or last_alert.get("as_of_date") or "")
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
    euphoria_payload: dict[str, Any] | None = None,
) -> str:
    """Construye una alerta compacta orientada a acción táctica, Mag7/Semis y pulso industrial Cobre/Oro."""
    summary = payload["summary"]
    regime = summary["regime"]
    ew = summary["early_warning_tech"]
    radar = summary.get("tactical_radar") or {}
    quad = summary.get("macro_quadrant") or {}
    gctx = summary.get("global_context") or {}
    score = float(summary["growth_macro_score"])
    macro_sub = summary.get("macro_subscore")
    market_sub = summary.get("market_subscore")
    macro_w = summary.get("macro_weight_pct", 65)
    market_w = summary.get("market_weight_pct", 35)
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
        f"{color_dot} {str(regime['label']).upper()} — {score:.1f} / 100",
        f"[{_score_bar(score)}] 0 🟢{cap_max:.0f} ─── {euph_min:.0f}🔴 100",
        "",
        "🎯 ACCIÓN TÁCTICA",
        f"• {_tactical_action(score, bool(ew.get('active')), bool(regime.get('sahm_caution')), cap_max, euph_min, prox_pts, radar=radar)}",
    ]

    # Disclaimer explícito si salta alerta de compra/venta/techo con el score fuera de Capitulación (<25) o Euforia (≥76)
    active_sig = summary.get("active_signal_state") or radar.get("active_signal_state") or {}
    off_zone_disclaimer = active_sig.get("score_disclaimer")
    if not off_zone_disclaimer:
        if bool(radar.get("euphoria_confirmed")):
            sig_kind, sig_sub = "red", "euphoria_confirmed"
        elif bool(ew.get("active")):
            sig_kind, sig_sub = "amber", "tech_early_warning"
        elif bool(radar.get("capitulation_confirmed")):
            sig_kind, sig_sub = "green", "capitulation_confirmed"
        elif bool((radar.get("v_washout") or {}).get("active")) and score <= 60.0:
            sig_kind, sig_sub = "green", "tactical_washout_buy"
        else:
            sig_kind, sig_sub = None, None
        off_zone_disclaimer = build_signal_score_disclaimer(
            sig_kind,
            sig_sub,
            score,
            macro_score=macro_sub,
            cap_max=cap_max,
            euph_min=euph_min,
        ).get("score_disclaimer")
    if off_zone_disclaimer:
        lines.append(f"• ℹ️ {off_zone_disclaimer}")

    hw_reb = radar.get("hike_wall_rebound") or {}
    if hw_reb.get("active"):
        lines.append(
            f"• ℹ️ {hw_reb.get('label', 'Rebote táctico bajo Muro de Subidas')}: {hw_reb.get('caution', 'no equivale a señal Verde estructural (riesgo de bear-market rally).')}"
        )

    if quad.get("label"):
        q_str = (quad.get("frontier") or {}).get("label") or quad["label"]
        conf = (quad.get("confidence") or {}).get("label")
        phase_lbl = ((radar.get("signal_phase") or {}).get("label")) or ""
        extra = f" · {phase_lbl}" if phase_lbl else ""
        conf_txt = f" ({conf})" if conf else ""
        lines.append(f"• Cuadrante: {q_str}{conf_txt}{extra}")

    if summary.get("credit_priority_buy"):
        triggers = summary.get("credit_priority_triggers") or []
        trig_str = ", ".join(triggers) if triggers else "estrés crediticio confirmado"
        lines.append(f"• 🟢 Crédito prioritario activo: {trig_str}.")

    if (radar.get("monetary_headwind") or {}).get("active"):
        lines.append("• ⚠️ Freno monetario activo: espaciar tramos 3–4 semanas.")

    gtrap = radar.get("goldilocks_trap") or {}
    if gtrap.get("active"):
        ms = gtrap.get("market_subscore")
        mc = gtrap.get("macro_subscore")
        mm_txt = f" (Mercado {ms:.0f} vs Macro {mc:.0f})" if (ms is not None and mc is not None) else ""
        lines.append(f"• ⚠️ {gtrap.get('label', 'Trampa Goldilocks activa')}{mm_txt}: no perseguir rallies; gestionar recortes en Sección 3.")

    canaries = radar.get("top_canaries") or {}
    if canaries.get("relevant") and int(canaries.get("active_count") or 0) >= 2:
        c_active = [c["label"].split(" (")[0] for c in (canaries.get("items") or []) if c.get("active")]
        tconf = radar.get("top_confirmation") or {}
        t_txt = f" · Giro techo {tconf.get('met_count', 0)}/{tconf.get('total', 4)}" if tconf.get("relevant") else ""
        lines.append(
            f"• 🐤 Canarios de techo {canaries['active_count']}/{canaries.get('total', 5)}{t_txt}: "
            + ("; ".join(c_active[:4]) if c_active else str(canaries.get("status", "")))
        )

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

    # Bloque Mag7 & Semiconductores (Escalera conservadora 10/15/20 · núcleo 55%)
    euph_state = _extract_euphoria_alert_state(euphoria_payload)
    if euphoria_payload and (euphoria_payload.get("assets") or []):
        lines.extend(["", "🔥 MAG7 & SEMIS (ESCALERA 10/15/20 · NÚCLEO 55%)"])
        if euph_state["sell_assets"]:
            for a in euph_state["sell_assets"][:6]:
                lv = str(a["level"])
                sc = a.get("euphoria_score")
                sc_txt = f"{sc:.0f}/100" if sc is not None else "N/D"
                miss = " (falta confirmación)" if a.get("missing_confirmation") else ""
                lines.append(f"• 🔴 {a['ticker']} ({sc_txt}): {_SELL_LEVEL_SHORT.get(lv, a.get('level_label', lv))}{miss}")
                plan = _asset_trade_plan(a)
                if plan:
                    lines.append(f"   ↳ {plan}")
            if score < euph_min:
                lines.append(
                    f"• ℹ️ Aviso: el score global ({score:.1f}) está fuera de Euforia (≥{euph_min:.0f}); "
                    "estos recortes responden a sobreextensión individual del activo."
                )
        elif euph_state["watch_assets"]:
            w_txt = ", ".join(f"{a['ticker']} ({a['euphoria_score']:.0f})" for a in euph_state["watch_assets"][:5] if a.get("euphoria_score") is not None)
            lines.append(f"• 🟡 Sin recortes activos · En vigilancia: {w_txt}")
            for a in euph_state["watch_assets"][:3]:
                plan = _asset_trade_plan(a)
                if plan:
                    lines.append(f"   ↳ {a['ticker']}: {plan}")
        elif euph_state["rebuy_assets"]:
            r_list = ", ".join(
                f"{a['ticker']} ({a['euphoria_score']:.0f}, {(a.get('kpis') or {}).get('dist_sma200_pct', 0):+.0f}% vs SMA200)"
                for a in euph_state["rebuy_assets"][:4]
                if a.get("euphoria_score") is not None
            )
            lines.append(f"• 🟢 Sin euforia · {len(euph_state['rebuy_assets'])} activos en Zona de Recompra: {r_list}")
            if score >= cap_max:
                lines.append(
                    f"• ℹ️ Aviso: el score global ({score:.1f}) está fuera de Capitulación (<{cap_max:.0f}); "
                    "esta zona de recompra refleja castigo individual del activo."
                )
        else:
            lines.append("• ⚪ Todos los Mag7 y Semis en zona neutral (Mantener núcleo).")

    lines.extend(_top_risk_block(euph_state.get("top_risk")))

    # Pulso industrial adelantado Cobre / Oro (CPER/GLD) — sin EUR/USD en Telegram
    cg_sig = gctx.get("copper_gold_signal") if isinstance(gctx, dict) else None
    if isinstance(cg_sig, dict) and cg_sig.get("label"):
        cg_kpis = gctx.get("kpis") or {}
        cg_3m = cg_kpis.get("copper_gold_roc_3m_pct")
        cper_3m = cg_kpis.get("cper_roc_3m_pct")
        gld_3m = cg_kpis.get("gld_roc_3m_pct")
        roc_txt = f"{cg_3m:+.1f}% 3M" if cg_3m is not None else ""
        legs_txt = (
            f" (CPER {cper_3m:+.1f}% vs GLD {gld_3m:+.1f}%)"
            if (cper_3m is not None and gld_3m is not None)
            else ""
        )
        sep = " · " if roc_txt else ""
        lines.extend(["", f"🏭 COBRE/ORO: {roc_txt}{legs_txt}{sep}{cg_sig.get('label', '')}"])

    if macro_sub is not None and market_sub is not None:
        m_tag = f" · {macro_sent}" if macro_sent else ""
        p_tag = f" · {market_sent}" if market_sent else ""
        lines.extend(
            [
                "",
                "⚖️ BLOQUES",
                f"• Macro ({macro_w}%): {macro_sub:.1f}/100{m_tag}",
                f"• Mercado & Posicionamiento ({market_w}%): {market_sub:.1f}/100{p_tag}",
            ]
        )
        div = float(market_sub) - float(macro_sub)
        if abs(div) >= 12.0:
            side = "más caliente" if div > 0 else "más frío"
            lines.append(f"• Divergencia: mercado {div:+.1f} pts ({side} que la macro).")

    # Alerta Temprana Tech ordenada con condiciones cumplidas primero
    gate_parts = ""
    if ew.get("min_score") is not None:
        gate_state = "OK" if ew.get("regime_gate_met", True) else "bloqueado por régimen"
        persist_d = int(ew.get("persist_days") or 2)
        min_mkt = ew.get("min_market_score")
        mkt_txt = f" · Mercado ≥{float(min_mkt):.0f}" if min_mkt is not None else ""
        gate_parts = f" · Score ≥{float(ew['min_score']):.0f}{mkt_txt} · persist. {persist_d} ses. ({gate_state})"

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

    try:
        euphoria_payload = build_euphoria_payload(scored)
    except Exception:  # noqa: BLE001
        logger.exception("No se pudo calcular el módulo de euforia Mag7/Semis en alertas")
        euphoria_payload = None

    _euph_state = _extract_euphoria_alert_state(euphoria_payload)
    euph_sig = _euph_state["signature"]  # solo activos en zona de venta (asunto del email)
    _radar_toks = _radar_top_tokens((payload.get("summary") or {}).get("tactical_radar"))
    euph_full_sig = ",".join(x for x in (_euph_state["full_signature"], *_radar_toks) if x)
    prev_state = database.get_alert_state()
    last_sent = database.get_last_alert()
    should_send, reasons = evaluate_alert_trigger(
        payload,
        last_alert=prev_state,
        force=force,
        weekly_summary=weekly_summary,
        euphoria_payload=euphoria_payload,
    )
    message = format_alert_message(
        payload,
        reasons=reasons,
        last_alert=last_sent or prev_state,
        euphoria_payload=euphoria_payload,
    )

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
                + (" · 🔥 Euforia Mag7/Semis" if euph_sig else "")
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
            euphoria_signature=euph_full_sig,
        )

    if not dry_run:
        database.upsert_alert_state(
            as_of_date=payload["as_of_date"],
            score=summary["growth_macro_score"],
            regime_key=summary["regime"]["key"],
            regime_label=summary["regime"]["label"],
            tech_early_warning=bool(summary["early_warning_tech"]["active"]),
            tech_conditions_met=int(summary["early_warning_tech"]["conditions_met"]),
            euphoria_signature=euph_full_sig,
        )

    return {
        "as_of_date": payload["as_of_date"],
        "score": summary["growth_macro_score"],
        "regime": summary["regime"]["label"],
        "tech_early_warning": summary["early_warning_tech"]["active"],
        "euphoria_signature": euph_sig,
        "should_send": should_send,
        "reasons": reasons,
        "dry_run": dry_run,
        "channels_sent": sent_channels,
        "errors": errors,
        "message": message,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MacroCompass — Evaluador diario de alertas macro y Mag7/Semis (Telegram + SMTP)"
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
        print("Motivos: Sin cambio de régimen, aproximación, Alerta Tech, Mag7/Semis ni cierre semanal pendiente.")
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
