#!/usr/bin/env bash
# Linux / macOS / Git Bash 一键启动
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ ! -x "$ROOT/backend/.venv/bin/python" ] && [ ! -x "$ROOT/backend/.venv/Scripts/python.exe" ]; then
  python3 -m venv "$ROOT/backend/.venv"
  "$ROOT/backend/.venv/bin/python" -m pip install -r "$ROOT/backend/requirements.txt" || \
  "$ROOT/backend/.venv/Scripts/python.exe" -m pip install -r "$ROOT/backend/requirements.txt"
fi

PY="$ROOT/backend/.venv/bin/python"
[ -x "$PY" ] || PY="$ROOT/backend/.venv/Scripts/python.exe"

(cd "$ROOT/backend" && "$PY" -m uvicorn app.main:app --host 0.0.0.0 --port 8000) &
BACKEND_PID=$!

if [ ! -d "$ROOT/frontend/node_modules" ]; then
  (cd "$ROOT/frontend" && npm install)
fi
(cd "$ROOT/frontend" && npm run dev) &
FRONTEND_PID=$!

echo "后端: http://127.0.0.1:8000/docs"
echo "前端: http://localhost:5173"
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
wait
