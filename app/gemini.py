"""
Cliente de Gemini (Google) que actúa como cerebro para:
  1. Interpretar el mensaje del cliente (marca, modelo, año).
  2. Determinar las motorizaciones posibles del vehículo.
  3. Determinar la marca de ECU, el ECU y el MCU de una motorización concreta.

Usa el SDK `google-genai` con grounding de Búsqueda de Google para datos en vivo.
Toda salida se fuerza a JSON y se parsea de forma robusta.
"""
from __future__ import annotations

import json
import re
from typing import Optional

from google import genai
from google.genai import types

from .config import settings

_client: Optional[genai.Client] = None


def client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def _search_config() -> types.GenerateContentConfig:
    """Config con grounding de búsqueda web activado."""
    return types.GenerateContentConfig(
        tools=[types.Tool(google_search=types.GoogleSearch())],
        temperature=0.1,
    )


def _extract_json(text: str) -> dict:
    """Extrae el primer objeto JSON del texto del modelo."""
    if not text:
        return {}
    # Bloque ```json ... ```
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    raw = m.group(1) if m else None
    if raw is None:
        # Primer { ... } balanceado simple
        start = text.find("{")
        if start == -1:
            return {}
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    raw = text[start : i + 1]
                    break
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _generate(prompt: str) -> str:
    resp = client().models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=_search_config(),
    )
    return getattr(resp, "text", "") or ""


# ---------------------------------------------------------------------------
# 1. Parsear el mensaje libre -> marca, modelo, año
# ---------------------------------------------------------------------------

PARSE_PROMPT = """Eres un asistente que extrae datos de vehículos de mensajes de WhatsApp.
El cliente escribió: "{message}"

Extrae marca, modelo y año del vehículo. El texto puede venir desordenado o con faltas.
Responde SOLO con un objeto JSON:
{{"brand": "<marca o null>", "model": "<modelo o null>", "year": <año entero o null>, "understood": <true si pudiste extraer al menos marca y modelo>}}"""


def parse_vehicle(message: str) -> dict:
    text = _generate(PARSE_PROMPT.format(message=message.replace('"', "'")))
    data = _extract_json(text)
    return {
        "brand": data.get("brand"),
        "model": data.get("model"),
        "year": data.get("year"),
        "understood": bool(data.get("understood")),
    }


# ---------------------------------------------------------------------------
# 2. Determinar motorizaciones posibles
# ---------------------------------------------------------------------------

ENGINES_PROMPT = """Usa búsqueda web para datos reales y actuales.
Vehículo: {brand} {model} {year}.

Lista las motorizaciones (opciones de motor) que ofreció ese vehículo para ese año/mercado.
Para cada motorización da una etiqueta clara que un cliente reconozca (cilindrada, combustible, potencia y/o código de motor).

Responde SOLO con JSON:
{{"engines": [{{"label": "<texto legible, ej '2.0 TSI 190hp (gasolina)'>", "engine_code": "<código de motor si lo conoces, ej 'B48' o null>"}}], "confidence": "<high|medium|low>"}}

Si solo hay una motorización, devuelve un único elemento. Si no encuentras datos fiables, devuelve engines vacío y confidence low."""


def identify_engines(brand: str, model: str, year: Optional[int]) -> dict:
    text = _generate(
        ENGINES_PROMPT.format(brand=brand, model=model, year=year or "")
    )
    data = _extract_json(text)
    engines = data.get("engines") or []
    # saneado
    clean = []
    for e in engines:
        if isinstance(e, dict) and e.get("label"):
            clean.append(
                {"label": str(e["label"]).strip(),
                 "engine_code": (e.get("engine_code") or "").strip() or None}
            )
    return {"engines": clean, "confidence": data.get("confidence", "low")}


# ---------------------------------------------------------------------------
# 3. Determinar ECU brand + ECU + MCU de una motorización concreta
# ---------------------------------------------------------------------------

ECU_PROMPT = """Usa búsqueda web para datos reales (foros de tuning, AutoTuner, Alientech, bases de ECU).
Vehículo: {brand} {model} {year}. Motorización: {engine}.

Determina la unidad de control de motor:
- ecu_brand: fabricante del ECU (Bosch, Continental, Delphi, Denso, Siemens/Continental, Marelli, ZF, etc.)
- ecu: modelo del ECU (ej 'MED17.5.5', 'EDC17C64', 'MG1CS201')
- mcu: microcontrolador si lo conoces (ej 'TC1797', 'TC298', 'MPC5566'), o null
- confidence: high|medium|low según cuán seguro estés

Responde SOLO con JSON:
{{"ecu_brand": "<marca o null>", "ecu": "<modelo o null>", "mcu": "<mcu o null>", "confidence": "<high|medium|low>"}}

Si no puedes determinarlo con razonable certeza, pon los campos en null y confidence low."""


def identify_ecu(
    brand: str, model: str, year: Optional[int], engine: str
) -> dict:
    text = _generate(
        ECU_PROMPT.format(brand=brand, model=model, year=year or "", engine=engine)
    )
    data = _extract_json(text)
    return {
        "ecu_brand": (data.get("ecu_brand") or "").strip() or None,
        "ecu": (data.get("ecu") or "").strip() or None,
        "mcu": (data.get("mcu") or "").strip() or None,
        "confidence": data.get("confidence", "low"),
    }


# ---------------------------------------------------------------------------
# 3b. Para BMW/MINI: determinar el código de motor (N54, B48, ...)
# ---------------------------------------------------------------------------

BMW_ENGINE_PROMPT = """Usa búsqueda web. Vehículo BMW/MINI: {brand} {model} {year}. Motorización: {engine}.

Determina el código de motor BMW (ej N13, N20, N26, N54, N55, B46, B48, B58, S55, S58, S63).
Responde SOLO con JSON: {{"engine_code": "<código o null>", "confidence": "<high|medium|low>"}}"""


def identify_bmw_engine_code(
    brand: str, model: str, year: Optional[int], engine: str
) -> dict:
    text = _generate(
        BMW_ENGINE_PROMPT.format(
            brand=brand, model=model, year=year or "", engine=engine
        )
    )
    data = _extract_json(text)
    return {
        "engine_code": (data.get("engine_code") or "").strip() or None,
        "confidence": data.get("confidence", "low"),
    }
