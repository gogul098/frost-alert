#!/usr/bin/env bash
# Before each video take: clear replayed runs, risk, alerts and morning reports for archived dates, and the e2e check's farmers.
# Live nights (from demo.json liveSince) are never touched. Usage: scripts/demo_reset.sh [--dry-run]
set -euo pipefail
source "$(dirname "$0")/env.sh"
"$FROST_PY" "$FROST_ROOT/scripts/demo_reset.py" "$@"
