#!/usr/bin/env bash
# Build web/app (with whatever export_static.py wrote into public/) and publish it to the Amplify app as a
# manual zip deployment on branch main. Prints the live link.
set -euo pipefail
source "$(dirname "$0")/env.sh"
APP="$FROST_ROOT/web/app"
ZIP="$FROST_ROOT/.build/web.zip"

[[ -f "$APP/package.json" ]] || { echo "deploy_web: $APP/package.json not found" >&2; exit 1; }
[[ -f "$APP/public/data/config.json" ]] || { echo "deploy_web: run scripts/export_static.py first" >&2; exit 1; }
# A local export (export_static.py --local, e2e.sh local) points the app at localhost and has no clips.
exported_api="$("$FROST_PY" -c 'import json, sys; print(json.load(open(sys.argv[1]))["apiUrl"])' "$APP/public/data/config.json")"
[[ "$exported_api" == "$API_URL" ]] || {
  echo "deploy_web: public/data was exported for $exported_api, not $API_URL; run scripts/export_static.py" >&2
  exit 1
}
# The Android app: when scripts/fetch_apk.sh has put the APK in public/ (it is not in git), the site offers it.
if [[ -z "${VITE_APK_URL:-}" && -f "$APP/public/frost-alert.apk" ]]; then export VITE_APK_URL="./frost-alert.apk"; fi
(cd "$APP" && npm ci --no-audit --no-fund && npm run build)
mkdir -p "$(dirname "$ZIP")"
rm -f "$ZIP"
(cd "$APP/dist" && zip -qr "$ZIP" .)

read -r job_id upload_url < <(aws amplify create-deployment --app-id "$AMPLIFY_APP_ID" --branch-name main \
  --query '[jobId, zipUploadUrl]' --output text)
curl --fail --silent --show-error -X PUT -H 'Content-Type: application/zip' --upload-file "$ZIP" "$upload_url"
aws amplify start-deployment --app-id "$AMPLIFY_APP_ID" --branch-name main --job-id "$job_id" >/dev/null

for _ in $(seq 60); do
  status="$(aws amplify get-job --app-id "$AMPLIFY_APP_ID" --branch-name main --job-id "$job_id" \
    --query 'job.summary.status' --output text)"
  case "$status" in
    SUCCEED) echo "deploy_web: live at $WEB_URL (job $job_id)"; exit 0 ;;
    FAILED|CANCELLED) echo "deploy_web: Amplify job $job_id $status" >&2; exit 1 ;;
  esac
  sleep 5
done
echo "deploy_web: job $job_id still $status after 5 minutes" >&2
exit 1
