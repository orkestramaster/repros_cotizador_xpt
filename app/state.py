"""
Almacén de estado conversacional en memoria con expiración.

Para una sola instancia es suficiente. Si escalas a varias réplicas,
sustituye este módulo por Redis (misma interfaz get/set/clear).
"""
from __future__ import annotations

import time
from typing import Any, Optional

_TTL_SECONDS = 60 * 30  # 30 min de inactividad
_store: dict[str, dict[str, Any]] = {}


def get(user_id: str) -> Optional[dict]:
    rec = _store.get(user_id)
    if rec is None:
        return None
    if time.time() - rec["_ts"] > _TTL_SECONDS:
        _store.pop(user_id, None)
        return None
    return rec["data"]


def set(user_id: str, data: dict) -> None:
    _store[user_id] = {"_ts": time.time(), "data": data}


def clear(user_id: str) -> None:
    _store.pop(user_id, None)


def is_duplicate(message_id: str) -> bool:
    """Evita procesar el mismo message_id dos veces (reintentos de Meta)."""
    key = f"_msg:{message_id}"
    now = time.time()
    # limpieza perezosa
    for k in list(_store.keys()):
        if k.startswith("_msg:") and now - _store[k]["_ts"] > 600:
            _store.pop(k, None)
    if key in _store:
        return True
    _store[key] = {"_ts": now, "data": {}}
    return False
