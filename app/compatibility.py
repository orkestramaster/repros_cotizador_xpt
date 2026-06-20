"""
Verificación de compatibilidad contra la lista de AutoTuner.

El dataset (data/compatibility.json) se genera a partir del PDF oficial:
https://www.autotuner.com/cdn/shop/files/compatibility-list.pdf

La lista está indexada por: marca de ECU (Bosch, Marelli, ...), ECU y MCU.
NO contiene la marca del vehículo: el match se hace sobre ecu_brand + ecu + mcu.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Optional

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "compatibility.json"


def _norm(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    # quitar espacios y caracteres no alfanuméricos para comparar de forma laxa
    return re.sub(r"[^a-z0-9]", "", s.lower())


class CompatibilityList:
    def __init__(self, path: Path = DATA_PATH):
        self.path = path
        self._entries: list[dict] = []
        self._index: set[tuple[str, str, str]] = set()
        self._ecu_index: dict[tuple[str, str], list[dict]] = {}
        self.load()

    def load(self) -> None:
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self._entries = data.get("entries", [])
        self._index.clear()
        self._ecu_index.clear()
        for e in self._entries:
            b, ecu, mcu = _norm(e["ecu_brand"]), _norm(e["ecu"]), _norm(e["mcu"])
            self._index.add((b, ecu, mcu))
            self._ecu_index.setdefault((b, ecu), []).append(e)

    @property
    def count(self) -> int:
        return len(self._entries)

    def is_compatible(
        self, ecu_brand: str, ecu: str, mcu: Optional[str] = None
    ) -> bool:
        """
        True si la combinación está en la lista.
        - Si se da MCU: exige match exacto de (ecu_brand, ecu, mcu).
        - Si no se da MCU: basta con que exista (ecu_brand, ecu).
        El match es laxo (sin acentos/espacios/símbolos).
        """
        b, e = _norm(ecu_brand), _norm(ecu)
        if mcu:
            m = _norm(mcu)
            if (b, e, m) in self._index:
                return True
            # match laxo: a veces el MCU varía en sufijos (TC1797 vs TC1797x)
            for cand in self._ecu_index.get((b, e), []):
                cm = _norm(cand["mcu"])
                if cm and (cm in m or m in cm):
                    return True
            return False
        return (b, e) in self._ecu_index

    def lookup(self, ecu_brand: str, ecu: str) -> list[dict]:
        """Devuelve todas las entradas que coinciden con marca ECU + ECU."""
        return list(self._ecu_index.get((_norm(ecu_brand), _norm(ecu)), []))


# Singleton perezoso
_LIST: Optional[CompatibilityList] = None


def get_list() -> CompatibilityList:
    global _LIST
    if _LIST is None:
        _LIST = CompatibilityList()
    return _LIST
