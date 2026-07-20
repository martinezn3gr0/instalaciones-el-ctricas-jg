"""IA: tips + análisis. Proveedores: local | gemini | groq."""

from __future__ import annotations

import json
import logging
import random
import re
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)

_TIPS_RESPALDO = [
    {
        "tema": "Seguridad",
        "tip": "⚡ Nunca sobrecargues un contacto ni uses extensiones dañadas. Si se calienta, desconéctalo.",
    },
    {
        "tema": "Ahorro",
        "tip": "💡 Apaga luces y desconecta cargadores que no uses; el standby eleva tu recibo.",
    },
    {
        "tema": "Hogar",
        "tip": "🔌 Antes de taladrar, localiza cableado. Un golpe puede causar cortocircuito.",
    },
    {
        "tema": "Mantenimiento",
        "tip": "🛠️ Si un breaker se dispara seguido, no lo fuerces: revisa la instalación.",
    },
    {
        "tema": "Protección",
        "tip": "☔ En lluvias, evita aparatos cerca de humedad y usa tierra física en baños/cocina.",
    },
]


def _parse_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.error(f"Error al decodificar JSON de la IA: {e}. Texto recibido: {cleaned[:200]}")
        raise ValueError("La respuesta de la IA no tiene un formato JSON válido.") from e


def _generar_gemini(prompt: str) -> str:
    import google.generativeai as genai

    genai.configure(api_key=config.GEMINI_API_KEY)
    last: Exception | None = None
    for name in dict.fromkeys([config.GEMINI_MODEL, "gemini-2.0-flash-lite", "gemini-2.0-flash"]):
        try:
            model = genai.GenerativeModel(name)
            resp = model.generate_content(prompt)
            text = (resp.text or "").strip()
            if text:
                return text
        except Exception as exc:
            last = exc
            logger.warning("Gemini %s: %s", name, str(exc)[:160])
    raise RuntimeError(f"Gemini falló: {last}")


def _generar_groq(prompt: str) -> str:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.GROQ_MODEL,
        "messages": [
            {"role": "system", "content": "Responde solo lo pedido. Si piden JSON, solo JSON válido sin markdown adicional."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.5,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=45)
    if not resp.ok:
        raise RuntimeError(f"Groq {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    if not text:
        raise RuntimeError("Groq devolvió vacío")
    return text


def _generar(prompt: str) -> str:
    provider = config.AI_PROVIDER
    if provider == "groq" and config.groq_disponible():
        return _generar_groq(prompt)
    if provider == "gemini" and config.gemini_disponible():
        return _generar_gemini(prompt)
    
    if config.groq_disponible():
        try:
            return _generar_groq(prompt)
        except Exception as exc:
            logger.warning("Groq falló: %s", exc)
    if config.gemini_disponible():
        return _generar_gemini(prompt)
        
    raise RuntimeError("Sin proveedor IA (usa AI_PROVIDER=local o configura GROQ/GEMINI)")


def generar_tip_electrico(tips_previos: list[str] | None = None) -> dict[str, str]:
    previos = tips_previos or []
    if config.AI_PROVIDER == "local" or (
        not config.gemini_disponible() and not config.groq_disponible()
    ):
        candidatos = [t for t in _TIPS_RESPALDO if t["tip"] not in previos]
        elegido = random.choice(candidatos or _TIPS_RESPALDO)
        logger.info("Tip local (sin API IA)")
        return elegido

    historial = "\n".join(f"- {t}" for t in previos[:20]) or "(ninguno)"
    prompt = f"""Eres experto eléctrico de "{config.BUSINESS_NAME}".
Genera UN tip breve (máx 280 chars) para WhatsApp, México/LATAM.
NO repitas:\n{historial}
SOLO JSON: {{"tema":"...","tip":"..."}}"""
    try:
        data = _parse_json(_generar(prompt))
        tip = str(data.get("tip", "")).strip()
        tema = str(data.get("tema", "General")).strip() or "General"
        if tip:
            return {"tip": tip, "tema": tema}
    except Exception as exc:
        logger.warning("Tip respaldo por fallo IA: %s", exc)
        
    candidatos = [t for t in _TIPS_RESPALDO if t["tip"] not in previos]
    return random.choice(candidatos or _TIPS_RESPALDO)

def ejecutar_tip_diario() -> dict[str, Any]:
    tips_previos = listar_tips_recientes(50)
    resultado = generar_tip_electrico(tips_previos)
    
    tip_texto = resultado.get("tip")
    tema = resultado.get("tema", "General")
    
    if not tip_texto:
        raise RuntimeError("No se generó tip")
        
    # Si ya existe pero estamos en modo local y ya no hay de otra, 
    # podemos permitirlo o agregarle un identificador para que pase la validación:
    if tip_ya_exitente := tip_ya_existe(tip_texto):
        # Opcional: si quieres evitar el error en local, descomenta la siguiente línea:
        # tip_texto = f"{tip_texto} ⚡"
        pass
        
    guardado = guardar_tip(tip_texto, tema=tema)
    tip_id = guardado.get("id")
    
    client = get_whatsapp_client()
    destino = tip_destino()
    
    res = client.enviar_mensaje(destino, f"*{tema}*\n\n{tip_texto}")
    meta_id = res.get("message_id") if isinstance(res, dict) else None
    
    marcar_tip_enviado(tip_id, destino, meta_message_id=meta_id)
    return {"id": tip_id, "enviado": True}
def analizar_mensaje_cliente(mensaje: str) -> dict[str, Any]:
    def _heuristica() -> dict[str, Any]:
        lower = mensaje.lower()
        keys = (
            "cotiz", "instal", "repar", "luz", "cable", "eléctrico", "electrico",
            "urgente", "corto", "breaker", "tablero", "contacto",
        )
        return {
            "es_cliente_potencial": any(k in lower for k in keys),
            "tipo_trabajo": None,
            "ubicacion": None,
            "urgencia": "alta" if "urgent" in lower else "desconocida",
            "nombre": None,
            "resumen": mensaje[:120],
        }

    if config.AI_PROVIDER == "local" or (
        not config.gemini_disponible() and not config.groq_disponible()
    ):
        return _heuristica()

    prompt = f"""Asistente de cotizaciones de "{config.BUSINESS_NAME}".
¿Es cliente potencial eléctrico? Extrae datos.
Mensaje: \"\"\"{mensaje[:2000]}\"\"\"
SOLO JSON:
{{"es_cliente_potencial":true,"tipo_trabajo":null,"ubicacion":null,"urgencia":"desconocida","nombre":null,"resumen":""}}"""
    try:
        data = _parse_json(_generar(prompt))
        urg = str(data.get("urgencia") or "desconocida").lower()
        if urg not in {"baja", "media", "alta", "desconocida"}:
            urg = "desconocida"
        return {
            "es_cliente_potencial": bool(data.get("es_cliente_potencial")),
            "tipo_trabajo": data.get("tipo_trabajo") or None,
            "ubicacion": data.get("ubicacion") or None,
            "urgencia": urg,
            "nombre": data.get("nombre") or None,
            "resumen": str(data.get("resumen") or "").strip(),
        }
    except Exception as exc:
        logger.warning("Análisis local por fallo IA: %s", exc)
        return _heuristica()


def redactar_confirmacion(analisis: dict[str, Any]) -> str:
    partes = [
        f"¡Hola! Gracias por contactar a *{config.BUSINESS_NAME}*. ✅",
        "",
        "Recibimos tu mensaje y registramos tu solicitud:",
    ]
    if analisis.get("tipo_trabajo"):
        partes.append(f"• Trabajo: {analisis['tipo_trabajo']}")
    if analisis.get("ubicacion"):
        partes.append(f"• Ubicación: {analisis['ubicacion']}")
    if analisis.get("urgencia") and analisis["urgencia"] != "desconocida":
        partes.append(f"• Urgencia: {analisis['urgencia']}")
    partes += ["", "Un asesor te contactará pronto. ¡Buen día! ⚡"]
    return "\n".join(partes)
