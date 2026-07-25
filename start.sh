#!/usr/bin/env bash
# Starts the Notes RAG backend (FastAPI/uvicorn) and frontend (Vite) dev servers.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PID_DIR="$ROOT_DIR/.run"
mkdir -p "$PID_DIR"
BACKEND_PID_FILE="$PID_DIR/backend.pid"
FRONTEND_PID_FILE="$PID_DIR/frontend.pid"
LOG_DIR="$ROOT_DIR/.run/logs"
mkdir -p "$LOG_DIR"

if [ -f "$BACKEND_PID_FILE" ] && kill -0 "$(cat "$BACKEND_PID_FILE")" 2>/dev/null; then
  echo "Backend already running (PID $(cat "$BACKEND_PID_FILE"))."
else
  echo "Starting backend..."
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
  if [ ! -x "$PYTHON_BIN" ]; then
    echo "No venv found at .venv — falling back to system python3."
    PYTHON_BIN="python3"
  fi
  nohup "$PYTHON_BIN" -m uvicorn backend.api.main:app --reload \
    > "$LOG_DIR/backend.log" 2>&1 &
  echo $! > "$BACKEND_PID_FILE"
  echo "Backend started (PID $(cat "$BACKEND_PID_FILE")). Logs: $LOG_DIR/backend.log"
fi

if [ -f "$FRONTEND_PID_FILE" ] && kill -0 "$(cat "$FRONTEND_PID_FILE")" 2>/dev/null; then
  echo "Frontend already running (PID $(cat "$FRONTEND_PID_FILE"))."
else
  echo "Starting frontend..."
  (cd "$ROOT_DIR/frontend" && nohup npx vite > "$LOG_DIR/frontend.log" 2>&1 &
   echo $! > "$FRONTEND_PID_FILE")
  echo "Frontend started (PID $(cat "$FRONTEND_PID_FILE")). Logs: $LOG_DIR/frontend.log"
fi

echo ""
echo "Notes RAG is starting up:"
echo "  Backend:  http://localhost:8000"
echo "  Frontend: http://localhost:5173"
echo ""
echo "Run ./stop.sh to stop both."
