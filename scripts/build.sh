#!/usr/bin/env bash
# Assemble the one Lambda code bundle, .build/app/ (the template's CodeUri):
#   frostkit/ farmers/ forecast/ advisory/ frostapi/   the packages (no tests, no caches)
#   emos.py truth_sources.py                           the model library and station list, top level
#   model_data/                                        coefficients*, accuracy.json, replay/, season*/, season_index.json, retro/
#   contracts/demo.json                                demo settings
#   requirements.txt                                   empty: stdlib + boto3 from the runtime
# SAM is never pointed at a source folder, so no .venv can be packaged.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/.build/app"
MODEL="$ROOT/services/forecast/model"

fail() { echo "build: $*" >&2; exit 1; }

copy_tree() {  # copy_tree <source dir> <name in bundle>
  rsync -a --exclude '__pycache__' --exclude '*.pyc' --exclude 'tests' --exclude '*.md' "$1/" "$OUT/$2/"
}

rm -rf "$OUT"
mkdir -p "$OUT/model_data" "$OUT/contracts"

copy_tree "$ROOT/shared/frostkit" frostkit
for entry in farmers:services/farmers/farmers forecast:services/forecast/forecast \
             advisory:services/advisory/advisory frostapi:web/api/frostapi; do
  src="$ROOT/${entry#*:}"
  [[ -f "$src/__init__.py" ]] || fail "package missing: $src/__init__.py"
  copy_tree "$src" "${entry%%:*}"
done

cp "$MODEL/emos.py" "$MODEL/truth_sources.py" "$OUT/"
for item in coefficients.json coefficients_holdout accuracy.json replay season season_extra season_index.json; do
  [[ -e "$MODEL/$item" ]] || fail "model file missing: $MODEL/$item"
  rsync -a --exclude '__pycache__' "$MODEL/$item" "$OUT/model_data/"
done
[[ ! -d "$MODEL/retro" ]] || rsync -a "$MODEL/retro" "$OUT/model_data/"

cp "$ROOT/contracts/demo.json" "$OUT/contracts/demo.json"
: > "$OUT/requirements.txt"

stray="$(find "$OUT" \( -name '.venv' -o -name 'tests' -o -name 'node_modules' \) -print -quit)"
[[ -z "$stray" ]] || fail "refusing to package $stray"

echo "build: .build/app ready ($(du -sh "$OUT" | cut -f1))"
