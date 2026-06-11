#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

ROLE="${1:-server}"
SERVER="${2:-ws://127.0.0.1:10000}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-10000}"
PYTHON="${PYTHON:-python3}"

case "$ROLE" in
  server)
    exec "$PYTHON" -m uvicorn server:app --host "$HOST" --port "$PORT"
    ;;
  agent)
    exec "$PYTHON" ./agent.py --server "$SERVER"
    ;;
  agent-no-failsafe)
    exec "$PYTHON" ./agent.py --server "$SERVER" --disable-failsafe
    ;;
  *)
    echo "Usage:"
    echo "  ./start_linux.sh server"
    echo "  ./start_linux.sh agent ws://server-ip:10000"
    echo "  ./start_linux.sh agent-no-failsafe ws://server-ip:10000"
    echo
    echo "Environment overrides:"
    echo "  HOST=0.0.0.0 PORT=10000 PYTHON=python3 ./start_linux.sh server"
    exit 2
    ;;
esac
