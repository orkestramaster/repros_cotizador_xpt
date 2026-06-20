"""
Servicio FastAPI: webhook de WhatsApp Cloud API para el bot de cotización.

Endpoints:
  GET  /webhook   -> verificación del webhook (Meta)
  POST /webhook   -> recepción de mensajes
  GET  /health    -> healthcheck
"""
from __future__ import annotations

import logging

from fastapi import BackgroundTasks, FastAPI, Request, Response

from . import state, whatsapp
from .compatibility import get_list
from .config import settings
from .conversation import handle_message

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("main")

app = FastAPI(title="Bot Reprogramaciones WhatsApp")


@app.on_event("startup")
def _startup() -> None:
    missing = settings.validate()
    if missing:
        log.warning("Faltan variables de entorno: %s", ", ".join(missing))
    n = get_list().count
    log.info("Lista de compatibilidad AutoTuner cargada: %d entradas", n)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "compatibility_entries": get_list().count}


@app.get("/webhook")
def verify(request: Request) -> Response:
    """Verificación del webhook (Meta envía hub.challenge)."""
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge", "")
    if mode == "subscribe" and token == settings.wa_verify_token:
        return Response(content=challenge, media_type="text/plain")
    return Response(content="forbidden", status_code=403)


def _process(user_id: str, text: str) -> None:
    try:
        reply = handle_message(user_id, text)
    except Exception:  # noqa: BLE001
        log.exception("Error procesando mensaje de %s", user_id)
        reply = ("Tuvimos un problema procesando tu mensaje. "
                 "Intenta de nuevo o un asesor te atenderá.")
    whatsapp.send_text(user_id, reply)


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks) -> Response:
    """
    Devuelve 200 de inmediato y procesa en segundo plano
    (la IA puede tardar varios segundos; Meta exige respuesta rápida).
    """
    payload = await request.json()
    for msg in whatsapp.parse_incoming(payload):
        if not msg.get("from"):
            continue
        if msg.get("message_id") and state.is_duplicate(msg["message_id"]):
            continue
        if msg.get("unsupported"):
            whatsapp.send_text(
                msg["from"],
                "Por ahora solo proceso mensajes de texto. "
                "Mándame marca, modelo y año de tu vehículo.",
            )
            continue
        background.add_task(_process, msg["from"], msg["text"])
    return Response(content="EVENT_RECEIVED", media_type="text/plain")
