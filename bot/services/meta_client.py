"""Cliente Meta WhatsApp Cloud API."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def verificar_firma_meta(raw_body: bytes, signature_header: str | None) -> bool:
    secret = (config.META_APP_SECRET or "").encode("utf-8")
    if not secret:
        logger.warning("META_APP_SECRET vacío: webhook sin firma")
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = signature_header.split("=", 1)[1]
    digest = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, expected)


class MetaWhatsAppClient:
    def __init__(
        self,
        access_token: str | None = None,
        phone_number_id: str | None = None,
        api_version: str | None = None,
        timeout: int = 30,
    ) -> None:
        config.require_meta()
        self.access_token = access_token or config.META_ACCESS_TOKEN
        self.phone_number_id = phone_number_id or config.META_PHONE_NUMBER_ID
        self.api_version = api_version or config.META_API_VERSION
        self.timeout = timeout
        self.base_url = (
            f"https://graph.facebook.com/{self.api_version}/{self.phone_number_id}"
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/messages"
        resp = requests.post(
            url, json=payload, headers=self._headers(), timeout=self.timeout
        )
        if not resp.ok:
            logger.error("Meta error %s: %s", resp.status_code, resp.text[:500])
            resp.raise_for_status()
        data = resp.json()
        messages = data.get("messages") or []
        data["_wamid"] = messages[0].get("id") if messages else None
        return data

    def send_text(self, to: str, text: str) -> dict[str, Any]:
        to_clean = _digits(to.split("@")[0])
        logger.info("Meta sendText → %s (%d chars)", to_clean, len(text))
        return self._post(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to_clean,
                "type": "text",
                "text": {"preview_url": False, "body": text},
            }
        )

    def send_template(self, to: str) -> dict[str, Any]:
        to_clean = _digits(to.split("@")[0])
        name = config.META_TEMPLATE_NAME
        lang = config.META_TEMPLATE_LANG
        logger.info("Meta sendTemplate %s → %s", name, to_clean)
        return self._post(
            {
                "messaging_product": "whatsapp",
                "to": to_clean,
                "type": "template",
                "template": {"name": name, "language": {"code": lang}},
            }
        )

    def send_text_or_template(self, to: str, text: str) -> dict[str, Any]:
        try:
            return self.send_text(to, text)
        except requests.HTTPError as exc:
            body = exc.response.text if exc.response is not None else ""
            if exc.response is not None and exc.response.status_code in {400, 403}:
                logger.warning("Texto libre rechazado; enviando plantilla")
                data = self.send_template(to)
                data["_fallback_template"] = True
                return data
            if any(x in body for x in ("131047", "131026", "470", "template")):
                data = self.send_template(to)
                data["_fallback_template"] = True
                return data
            raise


def extraer_mensajes_meta(webhook_body: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if not isinstance(webhook_body, dict):
        return out
    for entry in webhook_body.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            if "statuses" in value and "messages" not in value:
                continue
            for msg in value.get("messages") or []:
                if msg.get("type") != "text":
                    continue
                body = ((msg.get("text") or {}).get("body") or "").strip()
                if not body:
                    continue
                out.append(
                    {
                        "from": str(msg.get("from") or ""),
                        "body": body,
                        "message_id": str(msg.get("id") or ""),
                    }
                )
    return out
