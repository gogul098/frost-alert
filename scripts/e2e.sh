#!/usr/bin/env bash
# The checks of BUILD_PLAN 5.3, non-zero exit on the first failure.
#   scripts/e2e.sh local [--upto N]   export static files, start frostapi.local on :8100, check it (no AWS)
#   scripts/e2e.sh aws [--upto N]     the deployed stack and the live link
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
target="${1:-}"
shift || true
case "$target" in
  aws)
    source "$ROOT/scripts/env.sh"
    exec "$FROST_PY" "$ROOT/scripts/e2e.py" aws "$@"
    ;;
  local)
    PY="$ROOT/.venv/bin/python"
    export PYTHONPATH="$ROOT/shared:$ROOT/services/farmers:$ROOT/services/forecast:$ROOT/services/forecast/model:$ROOT/services/advisory:$ROOT/web/api"
    mkdir -p "$ROOT/.build"
    "$PY" "$ROOT/scripts/export_static.py" --local >/dev/null
    "$PY" -m frostapi.local --port 8100 >"$ROOT/.build/e2e-local-api.log" 2>&1 &
    api_pid=$!
    trap 'kill "$api_pid" 2>/dev/null' EXIT
    for _ in $(seq 50); do
      curl -sf http://127.0.0.1:8100/v1/ping >/dev/null && break
      sleep 0.2
    done
    API_URL=http://127.0.0.1:8100 "$PY" "$ROOT/scripts/e2e.py" local "$@"
    ;;
  *) echo "usage: $0 local|aws [--upto N]" >&2; exit 2 ;;
esac
