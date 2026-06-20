"""
Lógica conversacional del bot de cotización.

Flujo:
  IDLE -> recibe vehículo (marca, modelo, año)
       -> si hay varias motorizaciones: AWAITING_ENGINE (pregunta cuál)
       -> si una sola: cotiza directamente
  AWAITING_ENGINE -> recibe la elección de motor -> cotiza
"""
from __future__ import annotations

import logging

from . import gemini, state
from .compatibility import get_list
from .pricing import (
    Quote, is_bmw_mini, is_unsupported, normalize_engine,
    quote_bmw, quote_standard, render_message,
)

log = logging.getLogger("conversation")

S_IDLE = "idle"
S_AWAITING_ENGINE = "awaiting_engine"

_CONF_RANK = {"low": 0, "medium": 1, "high": 2}


def _meets_confidence(conf: str, minimum: str = "medium") -> bool:
    return _CONF_RANK.get(conf, 0) >= _CONF_RANK.get(minimum, 1)


def handle_message(user_id: str, text: str) -> str:
    text = (text or "").strip()
    sess = state.get(user_id)

    if sess and sess.get("step") == S_AWAITING_ENGINE:
        return _handle_engine_choice(user_id, text, sess)

    return _handle_new_vehicle(user_id, text)


# ---------------------------------------------------------------------------

def _handle_new_vehicle(user_id: str, text: str) -> str:
    parsed = gemini.parse_vehicle(text)
    if not parsed["understood"] or not parsed.get("brand"):
        state.clear(user_id)
        return (
            "Hola, con gusto te cotizo tu reprogramación. "
            "Mándame *marca, modelo y año* de tu vehículo.\n"
            "Ejemplo: Volkswagen Golf 2019"
        )

    brand = parsed["brand"]
    model = parsed.get("model") or ""
    year = parsed.get("year")

    if is_unsupported(brand):
        state.clear(user_id)
        return render_message(
            Quote(available=False, brand=brand, model=model, year=year,
                  reason=f"{brand} es una marca no soportada para reprogramación.")
        )

    engines = gemini.identify_engines(brand, model, year)["engines"]

    if len(engines) == 1:
        return _quote_and_reply(user_id, brand, model, year, engines[0])

    if len(engines) == 0:
        # No pudimos determinar la motorización: pedir al cliente
        state.set(user_id, {
            "step": S_AWAITING_ENGINE, "brand": brand, "model": model,
            "year": year, "engines": [],
        })
        return (
            f"Para {brand} {model} {year or ''}".strip() + ":\n"
            "¿Qué motorización tiene? Indícame cilindrada y combustible "
            "(ej: 2.0 turbo gasolina) o el código de motor si lo sabes."
        )

    # Varias motorizaciones -> preguntar cuál
    state.set(user_id, {
        "step": S_AWAITING_ENGINE, "brand": brand, "model": model,
        "year": year, "engines": engines,
    })
    lines = [f"{brand} {model} {year or ''}".strip() +
             " tiene varias motorizaciones. ¿Cuál es la tuya?"]
    for i, e in enumerate(engines, 1):
        lines.append(f"{i}. {e['label']}")
    lines.append("\nResponde con el número o el nombre del motor.")
    return "\n".join(lines)


def _handle_engine_choice(user_id: str, text: str, sess: dict) -> str:
    brand, model, year = sess["brand"], sess["model"], sess["year"]
    engines = sess.get("engines") or []

    chosen = None
    # ¿Eligió por número?
    digits = "".join(c for c in text if c.isdigit())
    if engines and digits:
        idx = int(digits) - 1
        if 0 <= idx < len(engines):
            chosen = engines[idx]
    # ¿Coincidencia por texto?
    if chosen is None and engines:
        low = text.lower()
        for e in engines:
            if e["label"].lower() in low or low in e["label"].lower():
                chosen = e
                break
    # Si no había lista (engines == []), tomamos el texto libre como motor
    if chosen is None:
        if not engines:
            chosen = {"label": text, "engine_code": None}
        else:
            # No entendimos la elección: repetir opciones
            lines = ["No identifiqué esa opción. ¿Cuál es tu motor?"]
            for i, e in enumerate(engines, 1):
                lines.append(f"{i}. {e['label']}")
            return "\n".join(lines)

    return _quote_and_reply(user_id, brand, model, year, chosen)


# ---------------------------------------------------------------------------

def _quote_and_reply(user_id, brand, model, year, engine_opt) -> str:
    """Calcula la cotización final y limpia el estado."""
    state.clear(user_id)
    engine_label = engine_opt.get("label", "")
    engine_code = engine_opt.get("engine_code")

    if is_bmw_mini(brand):
        code = engine_code
        if not code:
            res = gemini.identify_bmw_engine_code(brand, model, year, engine_label)
            code = res.get("engine_code")
        q = quote_bmw(brand, model, year, normalize_engine(code or engine_label))
        return render_message(q)

    # Resto de marcas: identificar ECU y verificar compatibilidad AutoTuner
    ecu = gemini.identify_ecu(brand, model, year, engine_label)
    if not ecu["ecu_brand"] or not ecu["ecu"]:
        return (
            f"No pude confirmar automáticamente el ECU de tu {brand} {model} "
            f"{year or ''}".strip() + ".\n"
            "Si conoces la marca y modelo del ECU (ej: Bosch MED17.5.5) "
            "compártelo, o un asesor lo revisará manualmente."
        )

    compatible = get_list().is_compatible(
        ecu["ecu_brand"], ecu["ecu"], ecu.get("mcu")
    )
    q = quote_standard(
        brand, model, year, engine_label,
        ecu["ecu_brand"], ecu["ecu"], ecu.get("mcu") or "", compatible,
    )
    return render_message(q)
