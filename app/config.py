"""Configuración leída desde variables de entorno."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Settings:
    # WhatsApp Cloud API (Meta)
    wa_verify_token: str = os.getenv("WA_VERIFY_TOKEN", "")
    wa_access_token: str = os.getenv("WA_ACCESS_TOKEN", "")
    wa_phone_number_id: str = os.getenv("WA_PHONE_NUMBER_ID", "")
    wa_api_version: str = os.getenv("WA_API_VERSION", "v21.0")

    # Gemini (Google AI Studio)
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Operación
    business_name: str = os.getenv("BUSINESS_NAME", "Reprogramaciones")
    # Umbral mínimo de confianza para no preguntar al cliente
    min_confidence: str = os.getenv("MIN_CONFIDENCE", "medium")

    @property
    def wa_base_url(self) -> str:
        return f"https://graph.facebook.com/{self.wa_api_version}"

    def validate(self) -> list[str]:
        missing = []
        for name in ("wa_verify_token", "wa_access_token", "wa_phone_number_id",
                     "gemini_api_key"):
            if not getattr(self, name):
                missing.append(name.upper())
        return missing


settings = Settings()
