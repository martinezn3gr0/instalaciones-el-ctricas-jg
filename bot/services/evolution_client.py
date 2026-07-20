"""Cliente Evolution API (WhatsApp)."""

from __future__ import annotations

import logging
import re
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


class EvolutionClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        instance: str | None = None,
        timeout: int = 30,
    ) -> None:
        self.base_url = (base_url or config.EVOLUTION_BASE_URL).rstrip("/")
        self.api_key = api_key or config.EVOLUTION_API_KEY
        self.instance = instance or config.EVOLUTION_INSTANCE
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "apikey": self.api_key,
        }

    def send_text(self, to: str, text: str) -> dict[str, Any]:
        """
        Evolution v2: POST /message/sendText/{instance}
        Body: { "number": "52155...", "text": "..." }
        """
        number = _digits(to.split("@")[0])
        url = f"{self.base_url}/message/sendText/{self.instance}"
        payload = {"number": number, "text": text}
        logger.info("Evolution sendText → %s (%d chars)", number, len(text))
        resp = requests.post(url, json=payload, headers=self._headers(), timeout=self.timeout)
        if not resp.ok:
            logger.error("Evolution error %s: %s", resp.status_code, resp.text[:500])
            resp.raise_for_status()
        try:
            data = resp.json()
        except ValueError:
            data = {"ok": True}
        # Normalizar id de mensaje si existe
        key = data.get("key") or {}
        data["_wamid"] = key.get("id") or data.get("messageId")
        return data


def extraer_mensajes_evolution(body: dict[str, Any]) -> list[dict[str, str]]:
    """
    Normaliza webhooks típicos de Evolution v1/v2.
    event: messages.upsert | MESSAGES_UPSERT
    """
    resultados: list[dict[str, str]] = []
    if not isinstance(body, dict):
        return resultados

    data = body.get("data") or body.get("payload") or body
    # Lista de mensajes
    messages = data if isinstance(data, list) else [data]
    if isinstance(data, dict) and "messages" in data:
        messages = data["messages"]

    for msg in messages:
        if not isinstance(msg, dict):
            continue
        # Ignorar propios
        key = msg.get("key") or {}
        if key.get("fromMe") is True:
            continue
        remote = str(key.get("remoteJid") or msg.get("remoteJid") or "")
        if not remote or "@g.us" in remote:
            continue
        telefono = remote.split("@")[0]

        message = msg.get("message") or {}
        text = (
            message.get("conversation")
            or (message.get("extendedTextMessage") or {}).get("text")
            or msg.get("body")
            or msg.get("text")
            or ""
        )
        if isinstance(text, dict):
            text = text.get("text") or ""
        text = str(text).strip()
        if not text:
            continue
        message_id = str(key.get("id") or msg.get("id") or "")
        resultados.append({"from": telefono, "body": text, "message_id": message_id})
    return resultados
