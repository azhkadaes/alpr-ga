#!/usr/bin/env bash
# Starts the stand-in worker's heartbeat and live frame, and the repo's simulated gate controller.
set -euo pipefail
. "$(dirname "$0")/env.sh"
cd "$REPO/apps/backend"
PYTHONPATH=. nohup "$ITEM1_VENV/bin/python" "$REPO/docs/thesis-revisi/item1/scripts/drive.py" live \
  > "$ITEM1_SCRATCH/live.log" 2>&1 &
echo $! > "$ITEM1_SCRATCH/live.pid"
# The controller only relays the API's own timestamps, so it runs on the real clock.
CONTROLLER_API_KEY="$(cat "$ITEM1_SCRATCH/controller.key")" nohup "$ITEM1_VENV/bin/python" -u -m app.worker.controller --gate simulated > "$ITEM1_SCRATCH/controller.log" 2>&1 &
echo $! > "$ITEM1_SCRATCH/controller.pid"
