#!/usr/bin/env bash
# Puts the Android app where the website can offer it: scripts/fetch_apk.sh [RUN_ID]
# Downloads the APK built by the `apk` workflow (default: its latest successful run on main) with the GitHub
# CLI into web/app/public/frost-alert.apk. The file is not kept in git. deploy_web.sh shows "Get the Android
# app" only when that file is there, so a checkout without it simply has no button.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
out="$ROOT/web/app/public/frost-alert.apk"

run="${1:-}"
if [[ -z "$run" ]]; then
  run="$(gh run list --workflow apk --branch main --status success --limit 1 --json databaseId --jq '.[0].databaseId // empty')"
fi
[[ -n "$run" ]] || { echo "fetch_apk: no successful run of the apk workflow on main" >&2; exit 1; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
gh run download "$run" --dir "$tmp"
apk="$(find "$tmp" -name '*.apk' -type f | head -1)"
[[ -n "$apk" ]] || { echo "fetch_apk: run $run has no APK attached" >&2; exit 1; }
cp "$apk" "$out"
echo "fetch_apk: $(basename "$apk") from run $run -> web/app/public/frost-alert.apk ($(wc -c < "$out" | tr -d ' ') bytes)"
echo "fetch_apk: sha256 $(shasum -a 256 "$out" | cut -d' ' -f1)"

# The app opens full screen (no address bar) only when the website vouches for the key that signed this APK.
links="$ROOT/web/app/public/.well-known/assetlinks.json"
cert="$(unzip -p "$out" 'META-INF/*.RSA' 2>/dev/null | openssl pkcs7 -inform DER -print_certs 2>/dev/null \
  | openssl x509 -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2 || true)"
if [[ -z "$cert" ]]; then
  echo "fetch_apk: could not read the signing certificate; check assetlinks.json by hand (android/README.md)" >&2
elif grep -q "$cert" "$links"; then
  echo "fetch_apk: signed by $cert, which assetlinks.json lists: the app opens full screen"
else
  echo "fetch_apk: WARNING: signed by $cert, which assetlinks.json does not list." >&2
  echo "fetch_apk: the app will show the browser's address bar until that fingerprint is put in $links" >&2
fi
