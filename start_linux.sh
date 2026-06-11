#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

ROLE="${1:-server}"
SERVER="${2:-ws://127.0.0.1:10000}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-10000}"
PYTHON="${PYTHON:-python3}"
RUN_DIR="${RUN_DIR:-./run}"

mkdir -p "$RUN_DIR"

pid_file() {
  echo "$RUN_DIR/$1.pid"
}

log_file() {
  echo "$RUN_DIR/$1.log"
}

is_running() {
  local file="$1"
  [[ -f "$file" ]] && kill -0 "$(cat "$file")" 2>/dev/null
}

start_background() {
  local name="$1"
  shift
  local pid
  local pid_path
  local log_path

  pid_path="$(pid_file "$name")"
  log_path="$(log_file "$name")"

  if is_running "$pid_path"; then
    echo "$name is already running. pid=$(cat "$pid_path")"
    echo "log: $log_path"
    return
  fi

  nohup "$@" >>"$log_path" 2>&1 &
  pid="$!"
  echo "$pid" >"$pid_path"
  echo "$name started in background. pid=$pid"
  echo "log: $log_path"
}

stop_process() {
  local name="$1"
  local pid_path
  pid_path="$(pid_file "$name")"

  if ! is_running "$pid_path"; then
    echo "$name is not running."
    rm -f "$pid_path"
    return
  fi

  kill "$(cat "$pid_path")"
  rm -f "$pid_path"
  echo "$name stopped."
}

status_process() {
  local name="$1"
  local pid_path
  pid_path="$(pid_file "$name")"

  if is_running "$pid_path"; then
    echo "$name running. pid=$(cat "$pid_path")"
  else
    echo "$name not running."
  fi
  echo "log: $(log_file "$name")"
}

usage() {
  echo "Usage:"
  echo "  ./start_linux.sh server"
  echo "  ./start_linux.sh agent ws://server-ip:10000"
  echo "  ./start_linux.sh agent-no-failsafe ws://server-ip:10000"
  echo "  ./start_linux.sh stop-server"
  echo "  ./start_linux.sh stop-agent"
  echo "  ./start_linux.sh status"
  echo "  ./start_linux.sh restart-server"
  echo "  ./start_linux.sh restart-agent ws://server-ip:10000"
  echo
  echo "Environment overrides:"
  echo "  HOST=0.0.0.0 PORT=10000 PYTHON=python3 ./start_linux.sh server"
}

case "$ROLE" in
  server)
    start_background "server" "$PYTHON" -m uvicorn server:app --host "$HOST" --port "$PORT"
    ;;
  agent)
    start_background "agent" "$PYTHON" ./agent.py --server "$SERVER"
    ;;
  agent-no-failsafe)
    start_background "agent" "$PYTHON" ./agent.py --server "$SERVER" --disable-failsafe
    ;;
  stop-server)
    stop_process "server"
    ;;
  stop-agent)
    stop_process "agent"
    ;;
  status)
    status_process "server"
    status_process "agent"
    ;;
  restart-server)
    stop_process "server"
    start_background "server" "$PYTHON" -m uvicorn server:app --host "$HOST" --port "$PORT"
    ;;
  restart-agent)
    stop_process "agent"
    start_background "agent" "$PYTHON" ./agent.py --server "$SERVER"
    ;;
  *)
    usage
    exit 2
    ;;
esac
