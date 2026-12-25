#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8765}"
HOST="${HOST:-127.0.0.1}"

PY_BIN="${PYTHON_BIN:-}"
if [ -z "${PY_BIN}" ]; then
  for cand in python3.13 python3.12 python3; do
    if command -v "${cand}" >/dev/null 2>&1 && "${cand}" -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" 2>/dev/null; then
      PY_BIN="${cand}"
      break
    fi
  done
fi
if [ -z "${PY_BIN}" ]; then
  echo "[Greystone Manor v0.4.0] Error: Python 3.12+ is required (upstream Mind-Runtime uses PEP 695 type syntax)." >&2
  exit 1
fi

echo "Starting Greystone Manor V5 (${PY_BIN}) on http://${HOST}:${PORT} ..."
exec "${PY_BIN}" "${SCRIPT_DIR}/server.py" --host "${HOST}" --port "${PORT}" "$@"
