#!/usr/bin/env bash
# Everything, in order: stack -> model files to S3 -> demo farmers -> static data and clips -> web -> checks.
set -euo pipefail
cd "$(dirname "$0")/.."

scripts/deploy_stack.sh
source scripts/env.sh
aws s3 sync .build/app/model_data "s3://$BUCKET/model/" --delete --only-show-errors
scripts/seed.sh
"$FROST_PY" scripts/export_static.py
scripts/deploy_web.sh
scripts/e2e.sh aws
