# AGENTS.md

## Cursor Cloud specific instructions

This monorepo has three pieces (see `README.md`): a Python WhatsApp bot (`bot/`),
a Flutter admin panel (`app/`), and the shared Supabase schema (`sql/`). Both apps
talk to Supabase; the bot **exits immediately** if `SUPABASE_URL` / `SUPABASE_KEY`
are missing, so a reachable Supabase-style REST backend is mandatory to run anything.

### Backing services (must be started manually — not in the update script)

Docker is installed but the daemon does not auto-start. Start it once per VM:

```bash
sudo dockerd >/tmp/dockerd.log 2>&1 &   # or run inside a tmux session
```

A local Supabase-compatible stack lives at `~/supabase-dev` (Postgres + PostgREST +
an nginx gateway that maps Supabase's `/rest/v1/*` paths to PostgREST). It is what
the bot/app point at for offline development:

```bash
cd ~/supabase-dev && sudo docker compose up -d     # gateway on http://localhost:8000, Postgres on :54322
# apply schema (idempotent):
sudo docker exec -i sb_dev_db psql -U postgres -d postgres < /workspace/sql/schema.sql
```

Non-obvious gotchas with this local backend:
- The nginx gateway strips the `Authorization`/`apikey` headers so PostgREST (which
  has no JWT secret) falls back to its anon DB role, mapped to superuser `postgres`
  which **bypasses RLS**. That is why any dummy `SUPABASE_KEY` works locally and both
  reads and writes succeed. Do not add a JWT secret unless you also mint real JWTs.
- After changing the schema, run `NOTIFY pgrst, 'reload schema';` (via `psql`) so
  PostgREST refreshes its cache; otherwise inserts fail with `PGRST204`.

### WhatsApp delivery

Actually sending/receiving WhatsApp needs real Meta Cloud API or a QR-linked
self-hosted Evolution API (see `scripts/start_evolution.sh`) — external credentials
the VM does not have. For offline pipeline testing, point the Evolution provider at
the local stub at `~/whatsapp-stub/stub.py` (listens on `:8091`, emulates
`POST /message/sendText/{instance}`). This lets the full send path (persist → send →
mark-sent/responded) complete without a real WhatsApp account.

Evolution API notes (self-hosted):
- The Evolution "API key" is **self-defined**, not obtained from a provider: it is
  `AUTHENTICATION_API_KEY` (the script defaults to `giss_joge_20161109`). Each
  instance also gets its own `hash` token on create. Run `scripts/start_evolution.sh`
  with `sudo` (the script calls `docker` without sudo).
- **Gotcha:** the shipped image pins an outdated WhatsApp-Web version, so the QR never
  appears (`qrcode.count` stays 0 and Baileys reconnect-loops). Relaunch the
  `evolution-api` container with `-e CONFIG_SESSION_PHONE_VERSION=<current>`, where the
  current version comes from
  `https://raw.githubusercontent.com/WhiskeySockets/Baileys/master/src/Defaults/baileys-version.json`.
- Linking WhatsApp = create instance (`POST /instance/create`), then scan a **live**
  QR (from `GET /instance/connect/jg` or the Manager UI at `/manager`) with the phone;
  static QR images expire in ~40s. The linked session persists in the
  `evolution_pg_data` Docker volume across container restarts.

### Bot (`bot/`)

Config precedence: `bot/.env` then repo-root `.env` (via `python-dotenv`, which does
**not** override already-set OS env vars — so injected Cursor Secrets win over
`bot/.env`). `bot/.env` is gitignored; a local-dev version already exists on the VM.

```bash
cd bot
./run.sh tip       # generate a daily tip -> persist to Supabase -> send via provider
./run.sh listen    # Flask webhook server on :8090 (/health, /webhook/meta, /webhook/evolution)
./run.sh schedule  # blocking APScheduler cron at TIP_SCHEDULE_HOUR
```
`run.sh` auto-creates `bot/.venv` and installs `requirements.txt` on first run. There
is no automated test suite.

To exercise the inbound lead flow, POST an Evolution webhook to the listener, e.g.
`curl -X POST localhost:8090/webhook/evolution -H 'Content-Type: application/json' -d '{"event":"messages.upsert","data":{"key":{"remoteJid":"5215551234567@s.whatsapp.net","fromMe":false,"id":"WA-1"},"message":{"conversation":"necesito cotizar instalacion electrica urgente"}}}'`
It analyzes the message (local keyword heuristic when `AI_PROVIDER=local`), inserts a
`clientes` lead, and replies via the WhatsApp provider.

### Flutter app (`app/`)

Flutter SDK is installed at `~/flutter` (add `~/flutter/bin` to PATH; already in
`~/.bashrc`). Web is enabled.

```bash
cd app
flutter pub get
flutter analyze                          # lint
flutter run -d web-server --web-port 8080 \
  --dart-define=SUPABASE_URL=http://localhost:8000 \
  --dart-define=SUPABASE_ANON_KEY=local-dev-anon
```
It is a read-only panel over `tips_electricos` and `clientes`. PostgREST already
returns permissive CORS headers, so the web build reaches the gateway from the browser.

### Using a real Supabase / WhatsApp backend

Provide real values as Cursor **Secrets** (they are injected as env vars and take
precedence over `bot/.env`): required `SUPABASE_URL`, `SUPABASE_KEY`; optional
`GEMINI_API_KEY`/`GROQ_API_KEY` (with `AI_PROVIDER=gemini|groq`), and one WhatsApp
provider set — Meta (`META_ACCESS_TOKEN`, `META_PHONE_NUMBER_ID`, …) or Evolution
(`EVOLUTION_BASE_URL`, `EVOLUTION_API_KEY`, `EVOLUTION_INSTANCE`) plus `WHATSAPP_TIP_TO`.
