"""Fábrica WhatsApp: meta | evolution."""

from __future__ import annotations

from typing import Any, Protocol

import config


class WhatsAppClient(Protocol):
    def send_text(self, to: str, text: str) -> dict[str, Any]: ...


def get_whatsapp_client() -> WhatsAppClient:
    provider = config.WHATSAPP_PROVIDER
    if provider == "meta":
        from services.meta_client import MetaWhatsAppClient

        return MetaWhatsAppClient()
    if provider == "evolution":
        config.require_evolution()
        from services.evolution_client import EvolutionClient

        return EvolutionClient()
    raise RuntimeError(f"WHATSAPP_PROVIDER inválido: {provider!r} (usa meta o evolution)")
