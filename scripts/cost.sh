#!/usr/bin/env bash
# What the AWS project has actually been billed, by service, from Cost Explorer: scripts/cost.sh [YYYY-MM-DD]
# Prints one line per service from the given day (default: 17 Dec 2026, the day the event opened) to today,
# then the total and the average per day. This is the only source for a running-cost figure in the README:
# run it, then add a row to docs/claims.md before quoting the number. Reads billing data; changes nothing.
# Notes: each run is one Cost Explorer request (AWS charges $0.01 per request); figures lag by up to a day;
# "unblended" cost before credits is shown, so credits on the account do not hide what the app costs to run.
set -euo pipefail
_root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -z "${AWS_PROFILE:-}" && -f "$_root/.aws-profile" ]]; then export AWS_PROFILE="$(tr -d '[:space:]' < "$_root/.aws-profile")"; fi
start="${1:-2026-12-17}"
end="$(date -u +%Y-%m-%d)"
if [[ ! "$start" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then echo "usage: $0 [YYYY-MM-DD]" >&2; exit 2; fi
if [[ "$start" > "$end" || "$start" == "$end" ]]; then echo "cost: the start day must be before today ($end, UTC)" >&2; exit 2; fi

# Cost Explorer lives in us-east-1 whatever Region the app runs in. Credits and refunds are left out.
aws ce get-cost-and-usage --region us-east-1 \
  --time-period "Start=$start,End=$end" --granularity DAILY --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=SERVICE \
  --filter '{"Not":{"Dimensions":{"Key":"RECORD_TYPE","Values":["Credit","Refund"]}}}' \
  --output json |
python3 -c '
import json, sys
start, end = sys.argv[1], sys.argv[2]
days = json.load(sys.stdin)["ResultsByTime"]
by_service = {}
for day in days:
    for group in day["Groups"]:
        cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
        by_service[group["Keys"][0]] = by_service.get(group["Keys"][0], 0.0) + cost
total = sum(by_service.values())
print(f"cost.period {start} to {end} (end day not included), {len(days)} days, USD before credits")
for name, cost in sorted(by_service.items(), key=lambda kv: -kv[1]):
    if cost >= 0.005:
        print(f"cost.service {cost:8.2f}  {name}")
print(f"cost.total   {total:8.2f}")
if days:
    print(f"cost.perDay  {total / len(days):8.2f}")
' "$start" "$end"
