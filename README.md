# Instalaciones Eléctricas J-G

Stack restaurado tras borrado accidental:

| Pieza | Rol |
|-------|-----|
| `bot/` | Python: tips diarios + cotizaciones vía **Evolution API** + Gemini + Supabase |
| `app/` | **Flutter**: panel para ver clientes y tips |
| `sql/` | Schema Supabase |

## Bot (Python)

```bash
cd bot
cp ../.env.example .env   # completa claves
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh tip              # envía un tip
./run.sh listen           # webhook en :8090/webhook/evolution
```

En Evolution, configura webhook a:
`https://TU_URL_PUBLICA/webhook/evolution` (eventos de mensajes).

## Flutter

```bash
cd app
flutter pub get
flutter run \
  --dart-define=SUPABASE_URL=https://xxx.supabase.co \
  --dart-define=SUPABASE_ANON_KEY=eyJ...
```

## SQL

Las tablas ya existen en tu proyecto Supabase. Si hace falta, ejecuta `sql/schema.sql`.
