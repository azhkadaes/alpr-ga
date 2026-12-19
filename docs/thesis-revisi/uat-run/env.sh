# Settings for the container UAT run (19 Dec 2026). Same stack as item1/scripts/env.sh, but on the real clock.
. "$(dirname "${BASH_SOURCE[0]}")/../item1/scripts/env.sh"
export ITEM1_OFFSET=0
export UAT_OUT="$REPO/docs/thesis-revisi/uat-run"
