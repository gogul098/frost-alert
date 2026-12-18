#!/usr/bin/env bash
# Seed the demo farmers into the deployed tables (safe to run twice). Usage: scripts/seed.sh [per-town, default 4]
set -euo pipefail
source "$(dirname "$0")/env.sh"
"$FROST_PY" -m farmers.seed --per-cell "${1:-4}"
