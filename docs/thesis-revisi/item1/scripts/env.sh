# Shared settings for the item 1 screenshot run. Source it: `. env.sh`.
# The backend and every API client run under libfaketime with one fixed offset, so the whole stack
# agrees on a clock that reads 23 Nov 2026 (the UAT day) while time still flows normally.
export ITEM1_SCRATCH="${ITEM1_SCRATCH:-/tmp/claude-0/s/209630271906/scratchpad}"
export ITEM1_VENV="$ITEM1_SCRATCH/venv"
export REPO=/home/user/alpr-ga
export BACKEND_PORT=18741 FRONTEND_PORT=15741
export DATABASE_URL="mysql+pymysql://alpr:alpr@127.0.0.1:3306/alpr"
export ALLOWED_ORIGINS="[\"http://localhost:$FRONTEND_PORT\",\"http://127.0.0.1:$FRONTEND_PORT\"]"
export COOKIE_SECURE=false
export SNAPSHOT_STORAGE_PATH="$ITEM1_SCRATCH/snapshots"
export API_BASE_URL="http://127.0.0.1:$BACKEND_PORT/api/v1"
export FAKETIME_DONT_FAKE_MONOTONIC=1
# 10:38:00 WITA (UTC+8) on the UAT day; the offset is written once and reused by every process.
if [ ! -f "$ITEM1_SCRATCH/faketime_offset" ]; then
  echo "$(( $(date -u -d '2026-11-23 02:38:00' +%s) - $(date -u +%s) ))" > "$ITEM1_SCRATCH/faketime_offset"
fi
export ITEM1_OFFSET="$(cat "$ITEM1_SCRATCH/faketime_offset")"
fake() { faketime -f "${ITEM1_OFFSET}s" "$@"; }
