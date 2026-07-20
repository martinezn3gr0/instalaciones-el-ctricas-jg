"""Cotizaciones: webhooks Meta o Evolution."""

from __future__ import annotations

import logging
from typing import Any

import ai_agent
import database
from services.evolution_client import EvolutionClient, extraer_mensajes_evolution
from services.meta_client import extraer_mensajes_meta
from services.whatsapp import WhatsAppClient, get_whatsapp_client

logger = logging.getLogger(__name__)


def _procesar_uno(
    chat_id: str,
    body: str,
    client: WhatsAppClient,
    *,
    message_id: str = "",
) -> dict[str, Any]:
    telefono = chat_id.split("@")[0]

    if message_id and (
        database.evento_ya_procesado(message_id) or database.cliente_por_message_id(message_id)
    ):
        return {"omitido": True, "razon": "duplicado", "message_id": message_id}

    if message_id:
        database.registrar_evento(message_id, telefono=telefono, tipo="mensaje_entrante")

    analisis = ai_agent.analizar_mensaje_cliente(body)

    if not analisis.get("es_cliente_potencial"):
        database.guardar_cliente(
            telefono=telefono,
            mensaje_original=body,
            es_cliente_potencial=False,
            message_id=message_id or None,
            resumen=analisis.get("resumen"),
            tipo_trabajo=analisis.get("tipo_trabajo"),
            ubicacion=analisis.get("ubicacion"),
            urgencia=analisis.get("urgencia"),
            nombre=analisis.get("nombre"),
        )
        return {"omitido": True, "razon": "no_potencial"}

    cliente = database.guardar_cliente(
        telefono=telefono,
        mensaje_original=body,
        es_cliente_potencial=True,
        message_id=message_id or None,
        resumen=analisis.get("resumen"),
        tipo_trabajo=analisis.get("tipo_trabajo"),
        ubicacion=analisis.get("ubicacion"),
        urgencia=analisis.get("urgencia"),
        nombre=analisis.get("nombre"),
    )
    confirmacion = ai_agent.redactar_confirmacion(analisis)
    send = getattr(client, "send_text_or_template", None)
    resp = send(chat_id, confirmacion) if callable(send) else client.send_text(chat_id, confirmacion)
    wamid = resp.get("_wamid") if isinstance(resp, dict) else None
    database.marcar_cliente_respondido(cliente["id"], meta_wamid=wamid)
    return {"cliente_id": cliente["id"], "respondido": True, "telefono": telefono}


def procesar_webhook_evolution(
    body: dict[str, Any], client: WhatsAppClient | None = None
) -> list[dict]:
    client = client or get_whatsapp_client()
    return [
        _procesar_uno(m["from"], m["body"], client, message_id=m.get("message_id") or "")
        for m in extraer_mensajes_evolution(body)
    ]


def procesar_webhook_meta(
    body: dict[str, Any], client: WhatsAppClient | None = None
) -> list[dict]:
    client = client or get_whatsapp_client()
    return [
        _procesar_uno(m["from"], m["body"], client, message_id=m.get("message_id") or "")
        for m in extraer_mensajes_meta(body)
    ]
