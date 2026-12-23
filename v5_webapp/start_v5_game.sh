#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8765}"
HOST="${HOST:-127.0.0.1}"
echo "Starting Greystone Manor V5 on http://${HOST}:${PORT} ..."
exec python3 "${SCRIPT_DIR}/server.py" --host "${HOST}" --port "${PORT}" "$@"
