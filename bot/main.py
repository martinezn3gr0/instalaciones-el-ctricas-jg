from __future__ import annotations

import argparse
import logging
import sys

from apscheduler.schedulers.blocking import BlockingScheduler
from flask import Flask, jsonify, request

import config
from services.meta_client import verificar_firma_meta
from services.quote_assistant import procesar_webhook_evolution, procesar_webhook_meta
from services.tip_generator import ejecutar_tip_diario
from services.whatsapp import get_whatsapp_client


def _setup_logging() -> None:
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def cmd_tip() -> int:
    try:
        r = ejecutar_tip_diario()
        print(f"Tip enviado id={r.get('id')} enviado={r.get('enviado')}")
        return 0
    except Exception as e:
        logging.error(f"Error al ejecutar tip diario: {e}")
        return 1


def cmd_schedule() -> int:
    try:
        h, m = config.TIP_SCHEDULE_HOUR.split(":")
        sched = BlockingScheduler()
        sched.add_job(ejecutar_tip_diario, "cron", hour=int(h), minute=int(m), id="tip")
        print(f"Tip diario programado a las {config.TIP_SCHEDULE_HOUR}")
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass
    except Exception as e:
        logging.error(f"Error en el scheduler: {e}")
        return 1
    return 0


def cmd_listen() -> int:
    app = Flask(__name__)
    client = get_whatsapp_client()
    log = logging.getLogger(__name__)

    @app.get("/health")
    def health():
        return jsonify(
            {
                "ok": True,
                "provider": config.WHATSAPP_PROVIDER,
                "business": config.BUSINESS_NAME,
            }
        )

    @app.get("/webhook/meta")
    def meta_verify():
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        if mode == "subscribe" and token == config.META_VERIFY_TOKEN:
            log.info("Webhook Meta verificado exitosamente")
            return challenge or "", 200
        return "Forbidden", 403

    @app.post("/webhook/meta")
    def meta_webhook():
        raw = request.get_data()
        sig = request.headers.get("X-Hub-Signature-256")
        if not verificar_firma_meta(raw, sig):
            return jsonify({"ok": False, "error": "invalid_signature"}), 403
        
        body = request.get_json(silent=True) or {}
        try:
            results = procesar_webhook_meta(body, client=client)
        except Exception:
            log.exception("Error procesando webhook Meta")
            return jsonify({"ok": False}), 200
        return jsonify({"ok": True, "processed": len(results)}), 200

    @app.post("/webhook/evolution")
    def webhook_evolution():
        body = request.get_json(silent=True) or {}
        event = str(body.get("event") or body.get("type") or "")
        
        if event and "messag" not in event.lower() and "MESSAGES" not in event:
            return jsonify({"ignored": True, "event": event}), 200
            
        try:
            results = procesar_webhook_evolution(body, client=client)
        except Exception:
            log.exception("Error procesando webhook Evolution")
            return jsonify({"ok": False}), 200
        return jsonify({"ok": True, "processed": len(results)}), 200

    log.info(
        "Listener en :%s provider=%s",
        config.WEBHOOK_PORT,
        config.WHATSAPP_PROVIDER,
    )
    
    # Nota: Usar app.run() solo para desarrollo. En producción usar gunicorn o waitress.
    app.run(host=config.WEBHOOK_HOST, port=config.WEBHOOK_PORT, debug=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    _setup_logging()
    p = argparse.ArgumentParser(description="Bot WhatsApp CLI")
    p.add_argument("comando", choices=["tip", "schedule", "listen"])
    args = p.parse_args(argv)
    
    commands = {
        "tip": cmd_tip, 
        "schedule": cmd_schedule, 
        "listen": cmd_listen
    }
    return commands[args.comando]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
