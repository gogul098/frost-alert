#!/usr/bin/env bash
# The whole app on a laptop with no AWS: static data (no voice), the API on :8100 over in-memory tables,
# and the web app on :5173.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/shared:$ROOT/services/farmers:$ROOT/services/forecast:$ROOT/services/forecast/model:$ROOT/services/advisory:$ROOT/web/api"

.venv/bin/python scripts/export_static.py --local
.venv/bin/python -m frostapi.local &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null' EXIT
(cd web/app && npm run dev)
