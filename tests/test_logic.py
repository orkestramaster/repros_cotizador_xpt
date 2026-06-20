"""
Tests de la lógica de precios y compatibilidad (sin red, sin Gemini).
Ejecuta: python -m pytest tests/ -q   (o python tests/test_logic.py)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.pricing import (  # noqa: E402
    quote_bmw, quote_standard, render_message, get_brand_group,
    is_bmw_mini, is_unsupported, normalize_engine,
)
from app.compatibility import get_list  # noqa: E402


def check(name, cond):
    print(("PASS" if cond else "FAIL"), "-", name)
    assert cond, name


def run():
    # --- Grupos de marca ---
    check("VW es grupo A", get_brand_group("VW") == "A")
    check("Volkswagen es grupo A", get_brand_group("Volkswagen") == "A")
    check("Audi es grupo B", get_brand_group("Audi") == "B")
    check("Porsche es grupo C", get_brand_group("Porsche") == "C")
    check("Ferrari no soportada", is_unsupported("Ferrari"))
    check("Land Rover no soportada", is_unsupported("land rover"))
    check("BMW es bmw/mini", is_bmw_mini("BMW") and is_bmw_mini("Mini"))

    # --- Precios estándar (Grupo A, compatible) ---
    q = quote_standard("VW", "Golf", 2019, "2.0 TSI", "Bosch", "MED17.5.5",
                       "TC1797", compatible=True)
    check("Grupo A Stage1 12000", q.stage1_price == 12000)
    check("Grupo A Stage2 14000", q.stage2_price == 14000)
    check("Grupo A disponible", q.available)
    msg = render_message(q)
    check("Mensaje dice Sí la hay", "Sí la hay" in msg)
    check("Mensaje incluye Stage 1", "Stage 1" in msg and "$12,000" in msg)

    # --- Grupo B ---
    q = quote_standard("Audi", "A4", 2018, "2.0", "Bosch", "MED17.1",
                       "TC1797", compatible=True)
    check("Grupo B Stage1 14000", q.stage1_price == 14000)
    check("Grupo B Stage2 16000", q.stage2_price == 16000)

    # --- Grupo C ---
    q = quote_standard("Porsche", "911", 2017, "3.0", "Bosch", "MG1",
                       "TC298", compatible=True)
    check("Grupo C Stage1 18000", q.stage1_price == 18000)
    check("Grupo C Stage2 20000", q.stage2_price == 20000)

    # --- No compatible (no en lista AutoTuner) ---
    q = quote_standard("VW", "Golf", 2019, "2.0", "Bosch", "XYZ999",
                       "ZZZ", compatible=False)
    check("No compatible -> no disponible", not q.available)
    check("No compatible -> mensaje No la hay",
          "No la hay" in render_message(q))

    # --- Marca no soportada ---
    q = quote_standard("Ferrari", "488", 2020, "3.9", "Bosch", "MED17",
                       "TC298", compatible=True)
    check("Ferrari -> no disponible aunque compatible", not q.available)

    # --- BMW: motor MHD 16000 ---
    q = quote_bmw("BMW", "335i", 2013, "N55")
    check("BMW N55 -> MHD", q.method == "MHD")
    check("BMW N55 -> 16000", q.bmw_price == 16000)
    check("BMW 2013 sin desbloqueo", q.unlock_price is None)

    # --- BMW: S63 -> 20000 ---
    q = quote_bmw("BMW", "M5", 2015, "S63")
    check("BMW S63 -> 20000", q.bmw_price == 20000 and q.method == "MHD")

    # --- BMW/MINI Bootmod3 15000 ---
    q = quote_bmw("Mini", "Cooper S", 2018, "B48")
    check("Mini B48 -> Bootmod3 15000",
          q.method == "Bootmod3" and q.bmw_price == 15000)

    # --- BMW 2020+ con desbloqueo +16500 ---
    q = quote_bmw("BMW", "M340i", 2021, "B58")
    check("BMW 2021 B58 -> Bootmod? no, B58 es MHD 16000", q.bmw_price == 16000)
    check("BMW 2021 -> desbloqueo 16500", q.unlock_price == 16500)
    msg = render_message(q)
    check("BMW msg incluye Total 32500",
          "$32,500" in msg and "Desbloqueo" in msg)

    # --- BMW motor no soportado ---
    q = quote_bmw("BMW", "X", 2010, "M57")
    check("BMW M57 no soportado", not q.available)

    # --- normalize_engine ---
    check("normaliza 'motor n54' -> N54", normalize_engine("motor n54") == "N54")
    check("normaliza 'B 48' -> B48", normalize_engine("B48") == "B48")

    # --- Compatibilidad real contra el dataset ---
    lst = get_list()
    check("Dataset cargado (>700)", lst.count > 700)
    check("Bosch ME17.3.0 / TC1724 compatible",
          lst.is_compatible("Bosch", "ME17.3.0", "TC1724"))
    check("Marca inventada no compatible",
          not lst.is_compatible("Acme", "FOO123", "BAR"))

    print("\nTODOS LOS TESTS PASARON")


if __name__ == "__main__":
    run()
