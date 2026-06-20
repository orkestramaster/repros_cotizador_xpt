"""
Motor de precios y reglas de negocio para reprogramaciones.

Todos los precios en MXN. Fuente: definición del proceso acordada con el cliente.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Tablas de precios por grupo de marca (vehículos NO BMW/MINI)
# ---------------------------------------------------------------------------

GROUP_A = {  # Stage 1: 12,000  | Stage 2: 14,000
    "vw", "volkswagen", "fiat", "ford", "subaru", "seat", "suzuki", "honda",
    "toyota", "chirey", "chevrolet", "chrysler", "ram", "gmc", "dodge", "gac",
    "geely", "haval", "hyundai", "renault", "jac", "jaecoo", "jeep", "kia",
    "mazda", "mg", "mitsubishi", "nissan", "peugeot",
}

GROUP_B = {  # Stage 1: 14,000  | Stage 2: 16,000
    "audi", "mercedes", "mercedes-benz", "mercedes benz", "buick", "cadillac",
    "abarth", "cupra", "acura", "infiniti", "mustang", "volvo",
}

GROUP_C = {  # Stage 1: 18,000  | Stage 2: 20,000
    "porsche",
}

# Marcas no soportadas aunque aparezcan en la lista de AutoTuner
UNSUPPORTED = {
    "aston martin", "aston-martin", "mclaren", "ferrari", "bentley", "jaguar",
    "lamborghini", "land rover", "land-rover", "landrover", "maserati",
}

GROUP_PRICES = {
    "A": {"stage1": 12000, "stage2": 14000},
    "B": {"stage1": 14000, "stage2": 16000},
    "C": {"stage1": 18000, "stage2": 20000},
}

# ---------------------------------------------------------------------------
# Reglas BMW / MINI (no usan AutoTuner; reglas propias por motor)
# ---------------------------------------------------------------------------

BMW_BRANDS = {"bmw", "mini"}

# Motor -> (método, precio). Motores en MAYÚSCULAS sin espacios.
BMW_ENGINE_RULES = {
    # MHD $16,000
    "N13": ("MHD", 16000),
    "N54": ("MHD", 16000),
    "N55": ("MHD", 16000),
    "B58": ("MHD", 16000),
    "S55": ("MHD", 16000),
    "S58": ("MHD", 16000),
    # MHD $20,000
    "S63": ("MHD", 20000),
    # Bootmod3 $15,000 (BMW y MINI)
    "N20": ("Bootmod3", 15000),
    "N26": ("Bootmod3", 15000),
    "B46": ("Bootmod3", 15000),
    "B48": ("Bootmod3", 15000),
}

BMW_UNLOCK_SURCHARGE = 16500  # BMW/MINI año >= 2020
BMW_UNLOCK_FROM_YEAR = 2020


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Minúsculas, sin acentos, espacios colapsados."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.strip().lower())


def normalize_engine(engine: str) -> str:
    """Normaliza un código de motor BMW a la forma 'N54', 'B48', etc."""
    if not engine:
        return ""
    m = re.search(r"[A-Za-z]\d{2,3}", engine)
    return m.group(0).upper() if m else engine.strip().upper()


def get_brand_group(brand: str) -> Optional[str]:
    b = normalize(brand)
    if b in GROUP_A:
        return "A"
    if b in GROUP_B:
        return "B"
    if b in GROUP_C:
        return "C"
    return None


def is_unsupported(brand: str) -> bool:
    return normalize(brand) in UNSUPPORTED


def is_bmw_mini(brand: str) -> bool:
    return normalize(brand) in BMW_BRANDS


# ---------------------------------------------------------------------------
# Resultado de cotización
# ---------------------------------------------------------------------------

@dataclass
class Quote:
    available: bool
    brand: str = ""
    model: str = ""
    year: Optional[int] = None
    engine: str = ""
    ecu_brand: str = ""
    ecu: str = ""
    mcu: str = ""
    # Para no-BMW:
    stage1_price: Optional[int] = None
    stage2_price: Optional[int] = None
    # Para BMW/MINI:
    method: str = ""
    bmw_price: Optional[int] = None
    unlock_price: Optional[int] = None  # recargo desbloqueo si aplica
    # Motivo cuando no está disponible:
    reason: str = ""
    notes: list = field(default_factory=list)


def _fmt(n: int) -> str:
    return f"${n:,.0f}"


# ---------------------------------------------------------------------------
# Cotización BMW / MINI
# ---------------------------------------------------------------------------

def quote_bmw(brand: str, model: str, year: Optional[int], engine: str) -> Quote:
    eng = normalize_engine(engine)
    rule = BMW_ENGINE_RULES.get(eng)
    if rule is None:
        return Quote(
            available=False,
            brand=brand, model=model, year=year, engine=eng,
            reason=(
                f"El motor {eng or '(no identificado)'} de {brand} no está en "
                "la lista de motores soportados (N13, N54, N55, B58, S55, S58, "
                "S63, N20, N26, B46, B48)."
            ),
        )
    method, price = rule
    unlock = None
    if year is not None and year >= BMW_UNLOCK_FROM_YEAR:
        unlock = BMW_UNLOCK_SURCHARGE
    return Quote(
        available=True,
        brand=brand, model=model, year=year, engine=eng,
        method=method, bmw_price=price, unlock_price=unlock,
    )


# ---------------------------------------------------------------------------
# Cotización resto de marcas (requiere compatibilidad AutoTuner verificada)
# ---------------------------------------------------------------------------

def quote_standard(
    brand: str, model: str, year: Optional[int], engine: str,
    ecu_brand: str, ecu: str, mcu: str, compatible: bool,
) -> Quote:
    if is_unsupported(brand):
        return Quote(
            available=False, brand=brand, model=model, year=year, engine=engine,
            reason=f"{brand} es una marca no soportada para reprogramación.",
        )

    group = get_brand_group(brand)
    if group is None:
        return Quote(
            available=False, brand=brand, model=model, year=year, engine=engine,
            ecu_brand=ecu_brand, ecu=ecu, mcu=mcu,
            reason=(
                f"La marca {brand} no está en nuestra tabla de precios. "
                "Un asesor puede revisarlo manualmente."
            ),
        )

    if not compatible:
        return Quote(
            available=False, brand=brand, model=model, year=year, engine=engine,
            ecu_brand=ecu_brand, ecu=ecu, mcu=mcu,
            reason=(
                f"El ECU {ecu_brand} {ecu} / MCU {mcu} no aparece en la lista "
                "de compatibilidad de AutoTuner."
            ),
        )

    prices = GROUP_PRICES[group]
    return Quote(
        available=True, brand=brand, model=model, year=year, engine=engine,
        ecu_brand=ecu_brand, ecu=ecu, mcu=mcu,
        stage1_price=prices["stage1"], stage2_price=prices["stage2"],
    )


# ---------------------------------------------------------------------------
# Renderizado del mensaje de WhatsApp
# ---------------------------------------------------------------------------

def render_message(q: Quote) -> str:
    veh = " ".join(str(x) for x in [q.brand, q.model, q.year] if x).strip()

    if not q.available:
        return f"No la hay.\n{q.reason}".strip()

    # BMW / MINI
    if q.method:
        lines = [f"Sí la hay — {veh}."]
        if q.engine:
            lines.append(f"Motor: {q.engine}")
        lines.append(f"Método: {q.method}")
        lines.append(f"Reprogramación: {_fmt(q.bmw_price)} MXN")
        if q.unlock_price:
            lines.append(f"Desbloqueo (2020+): {_fmt(q.unlock_price)} MXN")
            lines.append(f"Total: {_fmt(q.bmw_price + q.unlock_price)} MXN")
        return "\n".join(lines)

    # Resto de marcas
    lines = [f"Sí la hay — {veh}."]
    ecu_line = " ".join(x for x in [q.ecu_brand, q.ecu] if x)
    if ecu_line:
        lines.append(f"ECU: {ecu_line}")
    if q.mcu:
        lines.append(f"MCU: {q.mcu}")
    lines.append(f"Stage 1: {_fmt(q.stage1_price)} MXN")
    lines.append(f"Stage 2: {_fmt(q.stage2_price)} MXN")
    return "\n".join(lines)
