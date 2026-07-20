"""Tips diarios → IA → Supabase → WhatsApp (Meta o Evolution)."""

from __future__ import annotations

import logging

import ai_agent
import config
import database
from services.whatsapp import WhatsAppClient, get_whatsapp_client

logger = logging.getLogger(__name__)


def formatear_tip(tip: str, tema: str | None = None) -> str:
    head = f"⚡ *Tip eléctrico — {config.BUSINESS_NAME}*"
    if tema:
        head += f"\n_{tema}_"
    return f"{head}\n\n{tip}"


def ejecutar_tip_diario(client: WhatsAppClient | None = None) -> dict:
    client = client or get_whatsapp_client()
    destino = config.tip_destino()
    previos = database.listar_tips_recientes(30)

    generado = None
    for _ in range(3):
        candidato = ai_agent.generar_tip_electrico(previos)
        if database.tip_ya_existe(candidato["tip"]):
            previos = [candidato["tip"], *previos]
            continue
        generado = candidato
        break
    if not generado:
        raise RuntimeError("No se generó tip único")

    registro = database.guardar_tip(generado["tip"], tema=generado["tema"], canal_id=destino)
    mensaje = formatear_tip(generado["tip"], generado["tema"])
    try:
        send = getattr(client, "send_text_or_template", None)
        resp = send(destino, mensaje) if callable(send) else client.send_text(destino, mensaje)
        wamid = resp.get("_wamid") if isinstance(resp, dict) else None
        return database.marcar_tip_enviado(
            registro["id"], destino, meta_message_id=wamid
        )
    except Exception as exc:
        database.marcar_tip_error(registro["id"], str(exc))
        raise
