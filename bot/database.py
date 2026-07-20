"""Supabase: tips_electricos, clientes, whatsapp_eventos."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from supabase import Client, create_client

import config

logger = logging.getLogger(__name__)
_client: Client | None = None
_TIP_EXTRA = {"estado", "error_msg", "meta_message_id"}
_CLIENTE_EXTRA = {"message_id", "resumen", "estado", "meta_wamid"}


def get_client() -> Client:
    global _client
    if _client is None:
        if not config.SUPABASE_URL or not config.SUPABASE_KEY:
            raise RuntimeError("SUPABASE_URL y SUPABASE_KEY son requeridos en la configuración.")
        _client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)
    return _client


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _insert(table: str, payload: dict[str, Any], extra: set[str]) -> dict[str, Any]:
    data = {k: v for k, v in payload.items() if v is not None or k in {"enviado", "respondido", "es_cliente_potencial"}}
    try:
        res = get_client().table(table).insert(data).execute()
    except Exception as exc:
        if "PGRST204" in str(exc) or "schema cache" in str(exc):
            slim = {k: v for k, v in data.items() if k not in extra}
            res = get_client().table(table).insert(slim).execute()
        else:
            logger.error(f"Error al insertar en {table}: {exc}")
            raise
    if not res.data:
        raise RuntimeError(f"Insert falló en {table}: no se retornaron datos")
    return res.data[0]


def _update(table: str, row_id: str, update: dict[str, Any], extra: set[str]) -> dict[str, Any]:
    try:
        res = get_client().table(table).update(update).eq("id", row_id).execute()
    except Exception as exc:
        if "PGRST204" in str(exc) or "schema cache" in str(exc):
            slim = {k: v for k, v in update.items() if k not in extra}
            res = get_client().table(table).update(slim).eq("id", row_id).execute()
        else:
            logger.error(f"Error al actualizar en {table} (id={row_id}): {exc}")
            raise
    return (res.data or [{}])[0]


def evento_ya_procesado(message_id: str) -> bool:
    if not message_id:
        return False
    try:
        res = (
            get_client()
            .table("whatsapp_eventos")
            .select("id")
            .eq("message_id", message_id)
            .limit(1)
            .execute()
        )
        return bool(res.data)
    except Exception as exc:
        logger.warning(f"Error al verificar evento procesado: {exc}")
        return False


def registrar_evento(message_id: str, *, telefono: str | None = None, tipo: str = "mensaje") -> dict | None:
    if not message_id:
        return None
    try:
        res = (
            get_client()
            .table("whatsapp_eventos")
            .insert({"message_id": message_id, "telefono": telefono, "tipo": tipo})
            .execute()
        )
        return (res.data or [None])[0]
    except Exception as exc:
        logger.warning(f"Error al registrar evento {message_id}: {exc}")
        return None


def listar_tips_recientes(limite: int = 30) -> list[str]:
    try:
        res = (
            get_client()
            .table("tips_electricos")
            .select("tip")
            .eq("enviado", True)
            .order("enviado_at", desc=True)
            .limit(limite)
            .execute()
        )
        return [r["tip"] for r in (res.data or []) if r.get("tip")]
    except Exception as exc:
        logger.warning(f"Error al listar tips recientes: {exc}")
        return []


def tip_ya_existe(tip: str) -> bool:
    try:
        res = get_client().table("tips_electricos").select("id").eq("tip", tip).limit(1).execute()
        return bool(res.data)
    except Exception as exc:
        logger.warning(f"Error al verificar si tip existe: {exc}")
        return False


def guardar_tip(tip: str, *, tema: str | None = None, canal_id: str | None = None) -> dict[str, Any]:
    return _insert(
        "tips_electricos",
        {
            "tip": tip,
            "tema": tema,
            "canal_id": canal_id,
            "enviado": False,
            "estado": "pendiente",
        },
        _TIP_EXTRA,
    )


def marcar_tip_enviado(tip_id: str, canal_id: str, *, meta_message_id: str | None = None) -> dict[str, Any]:
    upd: dict[str, Any] = {
        "enviado": True,
        "enviado_at": _now(),
        "canal_id": canal_id,
        "estado": "enviado",
    }
    if meta_message_id:
        upd["meta_message_id"] = meta_message_id
    return _update("tips_electricos", tip_id, upd, _TIP_EXTRA)


def marcar_tip_error(tip_id: str, error_msg: str) -> dict[str, Any]:
    try:
        return _update(
            "tips_electricos",
            tip_id,
            {"estado": "error", "error_msg": error_msg[:2000]},
            _TIP_EXTRA,
        )
    except Exception as exc:
        logger.error(f"Error al marcar tip con error (id={tip_id}): {exc}")
        return {}


def cliente_por_message_id(message_id: str) -> dict | None:
    if not message_id:
        return None
    try:
        res = (
            get_client()
            .table("clientes")
            .select("*")
            .eq("message_id", message_id)
            .limit(1)
            .execute()
        )
        return (res.data or [None])[0]
    except Exception as exc:
        logger.warning(f"Error al buscar cliente por message_id: {exc}")
        return None


def guardar_cliente(**kwargs: Any) -> dict[str, Any]:
    payload = {
        "telefono": kwargs.get("telefono"),
        "nombre": kwargs.get("nombre"),
        "tipo_trabajo": kwargs.get("tipo_trabajo"),
        "ubicacion": kwargs.get("ubicacion"),
        "urgencia": kwargs.get("urgencia"),
        "mensaje_original": kwargs.get("mensaje_original"),
        "resumen": kwargs.get("resumen"),
        "message_id": kwargs.get("message_id"),
        "es_cliente_potencial": kwargs.get("es_cliente_potencial", True),
        "respondido": kwargs.get("respondido", False),
        "estado": kwargs.get("estado", "nuevo"),
    }
    return _insert("clientes", payload, _CLIENTE_EXTRA)


def marcar_cliente_respondido(cliente_id: str, *, meta_wamid: str | None = None) -> dict[str, Any]:
    upd: dict[str, Any] = {"respondido": True, "estado": "contactado"}
    if meta_wamid:
        upd["meta_wamid"] = meta_wamid
    return _update("clientes", cliente_id, upd, _CLIENTE_EXTRA)
