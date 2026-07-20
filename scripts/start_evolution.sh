#!/usr/bin/env bash
# Arranca Evolution API v2 + PostgreSQL en localhost:8080
# NOTA: Evolution v2 NO soporta MongoDB (solo postgresql o mysql).
set -euo pipefail

API_KEY="${AUTHENTICATION_API_KEY:-giss_joge_20161109}"
SERVER_URL="${SERVER_URL:-http://localhost:8080}"
IMAGE="${EVOLUTION_IMAGE:-docker.io/evoapicloud/evolution-api:v2.2.0}"
PG_IMAGE="${PG_IMAGE:-docker.io/library/postgres:16-alpine}"
NETWORK="evolution-net"
PG_USER="evolution"
PG_PASS="evolution"
PG_DB="evolution"

http_code() {
  local c
  c=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 2 --max-time 5 "$1" 2>/dev/null) || true
  c=$(echo "$c" | tr -cd '0-9')
  [[ -z "$c" ]] && c="000"
  echo "$c"
}

echo "→ Red $NETWORK"
docker network create "$NETWORK" 2>/dev/null || true

echo "→ PostgreSQL (Evolution v2 no usa Mongo)"
if docker ps -a --format '{{.Names}}' 2>/dev/null | grep -qx evolution-postgres; then
  docker start evolution-postgres >/dev/null || true
else
  docker run -d --name evolution-postgres --network "$NETWORK" \
    -e POSTGRES_USER="$PG_USER" \
    -e POSTGRES_PASSWORD="$PG_PASS" \
    -e POSTGRES_DB="$PG_DB" \
    -v evolution_pg_data:/var/lib/postgresql/data \
    "$PG_IMAGE"
fi

echo "  Esperando Postgres…"
for i in $(seq 1 30); do
  if docker exec evolution-postgres pg_isready -U "$PG_USER" >/dev/null 2>&1; then
    echo "  Postgres listo"
    break
  fi
  sleep 1
done

echo "→ Evolution API ($IMAGE)"
docker rm -f evolution-api 2>/dev/null || true
docker run -d --name evolution-api --network "$NETWORK" -p 8080:8080 \
  -e SERVER_URL="$SERVER_URL" \
  -e AUTHENTICATION_API_KEY="$API_KEY" \
  -e DATABASE_ENABLED=true \
  -e DATABASE_PROVIDER=postgresql \
  -e DATABASE_CONNECTION_URI="postgresql://${PG_USER}:${PG_PASS}@evolution-postgres:5432/${PG_DB}?schema=public" \
  -e DATABASE_CONNECTION_CLIENT_NAME=evolution_jg \
  -e CACHE_REDIS_ENABLED=false \
  "$IMAGE"

echo "→ Esperando http://127.0.0.1:8080 …"
for i in $(seq 1 60); do
  code=$(http_code "http://127.0.0.1:8080/")
  echo "  intento $i → HTTP $code"
  st=$(docker inspect -f '{{.State.Status}}' evolution-api 2>/dev/null || echo missing)
  exitc=$(docker inspect -f '{{.State.ExitCode}}' evolution-api 2>/dev/null || echo '?')

  if [[ "$st" == "exited" || "$st" == "missing" ]]; then
    echo "❌ Contenedor detenido (status=$st exit=$exitc)."
    docker logs --tail 60 evolution-api 2>&1 || true
    if [[ "$exitc" == "132" ]]; then
      echo "CPU antigua (Illegal instruction) → usa Evolution en otra PC/Cloud."
    fi
    exit 1
  fi

  if [[ "$code" != "000" ]]; then
    echo "✅ Evolution responde HTTP $code"
    echo ""
    echo "Crea la instancia:"
    cat <<EOF
curl -s -X POST "http://127.0.0.1:8080/instance/create" \\
  -H "Content-Type: application/json" \\
  -H "apikey: ${API_KEY}" \\
  -d '{"instanceName":"jg","integration":"WHATSAPP-BAILEYS","qrcode":true}'
EOF
    exit 0
  fi
  sleep 2
done

echo "❌ Timeout."
docker ps -a --filter name=evolution --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' || true
docker logs --tail 60 evolution-api 2>&1 || true
exit 1
