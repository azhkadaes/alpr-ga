#!/usr/bin/env bash
# Starts the API (under the shared fake clock) and the Vite dev server; writes their PIDs to the scratch dir.
set -euo pipefail
. "$(dirname "$0")/env.sh"
cd "$REPO/apps/backend"
nohup faketime -f "${ITEM1_OFFSET}s" "$ITEM1_VENV/bin/uvicorn" app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" \
  > "$ITEM1_SCRATCH/backend.log" 2>&1 &
echo $! > "$ITEM1_SCRATCH/backend.pid"
cd "$REPO/apps/frontend"
VITE_API_PROXY_TARGET="http://127.0.0.1:$BACKEND_PORT" nohup npx vite dev --host 127.0.0.1 --port "$FRONTEND_PORT" --strictPort \
  > "$ITEM1_SCRATCH/frontend.log" 2>&1 &
echo $! > "$ITEM1_SCRATCH/frontend.pid"
