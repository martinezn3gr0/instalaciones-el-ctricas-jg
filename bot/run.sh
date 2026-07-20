#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

VENV=""
if [[ -d .venv ]]; then
  VENV=".venv"
elif [[ -d venv ]]; then
  VENV="venv"
else
  python3 -m venv .venv
  VENV=".venv"
  "$VENV/bin/pip" install -U pip
  "$VENV/bin/pip" install -r requirements.txt
fi

exec "$VENV/bin/python" main.py "$@"
