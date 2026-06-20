"""Cliente mínimo de WhatsApp Cloud API (Meta) para enviar mensajes."""
from __future__ import annotations

import logging

import httpx

from .config import settings

log = logging.getLogger("whatsapp")


def send_text(to: str, body: str) -> bool:
    """Envía un mensaje de texto. `to` en formato internacional sin '+'."""
    if not settings.wa_access_token or not settings.wa_phone_number_id:
        log.warning("WhatsApp no configurado; mensaje a %s no enviado:\n%s", to, body)
        return False

    url = f"{settings.wa_base_url}/{settings.wa_phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {settings.wa_access_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body[:4096]},
    }
    try:
        r = httpx.post(url, headers=headers, json=payload, timeout=30)
        if r.status_code >= 400:
            log.error("Error WhatsApp %s: %s", r.status_code, r.text)
            return False
        return True
    except httpx.HTTPError as e:
        log.error("Fallo de red enviando WhatsApp: %s", e)
        return False


def parse_incoming(payload: dict) -> list[dict]:
    """
    Extrae mensajes de texto entrantes del webhook de WhatsApp Cloud API.
    Devuelve lista de {from, text, message_id}.
    """
    out: list[dict] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    out.append({
                        "from": msg.get("from"),
                        "text": "",
                        "message_id": msg.get("id"),
                        "unsupported": True,
                    })
                    continue
                out.append({
                    "from": msg.get("from"),
                    "text": msg.get("text", {}).get("body", ""),
                    "message_id": msg.get("id"),
                    "unsupported": False,
                })
    return out
