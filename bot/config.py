"""Configuración — Instalaciones Eléctricas J-G (Meta / Evolution + Supabase + IA)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

_BASE = Path(__file__).resolve().parent
load_dotenv(_BASE / ".env")
load_dotenv(_BASE.parent / ".env")


def _require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        print(f"[config] Falta {name} en .env", file=sys.stderr)
        sys.exit(1)
    return value


def _opt(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip() or default


SUPABASE_URL = _require("SUPABASE_URL")
SUPABASE_KEY = _require("SUPABASE_KEY")

AI_PROVIDER = _opt("AI_PROVIDER", "local").lower()
GEMINI_API_KEY = _opt("GEMINI_API_KEY")
GEMINI_MODEL = _opt("GEMINI_MODEL", "gemini-2.0-flash")
GROQ_API_KEY = _opt("GROQ_API_KEY")
GROQ_MODEL = _opt("GROQ_MODEL", "llama-3.1-8b-instant")

# meta | evolution
WHATSAPP_PROVIDER = _opt("WHATSAPP_PROVIDER", "meta").lower()

# Meta Cloud API
META_ACCESS_TOKEN = _opt("META_ACCESS_TOKEN")
META_PHONE_NUMBER_ID = _opt("META_PHONE_NUMBER_ID")
META_API_VERSION = _opt("META_API_VERSION", "v21.0")
META_VERIFY_TOKEN = _opt("META_VERIFY_TOKEN", "jg_verify_meta")
META_APP_SECRET = _opt("META_APP_SECRET")
META_TEMPLATE_NAME = _opt("META_TEMPLATE_NAME", "hello_world")
META_TEMPLATE_LANG = _opt("META_TEMPLATE_LANG", "en_US")

# Evolution
EVOLUTION_BASE_URL = _opt("EVOLUTION_BASE_URL", "http://localhost:8080").rstrip("/")
EVOLUTION_API_KEY = _opt("EVOLUTION_API_KEY")
EVOLUTION_INSTANCE = _opt("EVOLUTION_INSTANCE", "jg")

WHATSAPP_TIP_TO = _opt("WHATSAPP_TIP_TO")

BUSINESS_NAME = _opt("BUSINESS_NAME", "Instalaciones Eléctricas J-G")
TIP_SCHEDULE_HOUR = _opt("TIP_SCHEDULE_HOUR", "09:00")
WEBHOOK_HOST = _opt("WEBHOOK_HOST", "0.0.0.0")

try:
    WEBHOOK_PORT = int(_opt("WEBHOOK_PORT", "8090"))
except ValueError:
    print("[config] WEBHOOK_PORT debe ser un número entero válido", file=sys.stderr)
    sys.exit(1)

LOG_LEVEL = _opt("LOG_LEVEL", "INFO")


def tip_destino() -> str:
    if not WHATSAPP_TIP_TO:
        print("[config] Falta WHATSAPP_TIP_TO", file=sys.stderr)
        sys.exit(1)
    return WHATSAPP_TIP_TO.replace("+", "").replace(" ", "").split("@")[0]


def require_meta() -> None:
    if WHATSAPP_PROVIDER == "meta" and (not META_ACCESS_TOKEN or not META_PHONE_NUMBER_ID):
        print(
            "[config] Para Meta completa META_ACCESS_TOKEN y META_PHONE_NUMBER_ID en el archivo .env",
            file=sys.stderr,
        )
        sys.exit(1)


def require_evolution() -> None:
    if WHATSAPP_PROVIDER == "evolution" and not EVOLUTION_API_KEY:
        print("[config] Falta EVOLUTION_API_KEY en el archivo .env para el proveedor Evolution", file=sys.stderr)
        sys.exit(1)


def gemini_disponible() -> bool:
    key = (GEMINI_API_KEY or "").strip()
    return bool(key) and key not in {"tu_gemini_key", "pega_tu_token", "CHANGEME"}


def groq_disponible() -> bool:
    key = (GROQ_API_KEY or "").strip()
    return bool(key) and key not in {"tu_groq_key", "pega_tu_token", "CHANGEME"}
