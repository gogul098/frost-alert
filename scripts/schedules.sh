#!/usr/bin/env bash
# Arm or disarm the four IST schedules (16:30, 07:30, 09:30, 11:00) without rebuilding: scripts/schedules.sh on|off|status
# Re-deploys the current template with only SchedulesEnabled changed (later deploys keep the value).
set -euo pipefail
export AWS_REGION=ap-southeast-2 AWS_DEFAULT_REGION=ap-southeast-2
# `.aws-profile` (git-ignored, one line) picks the AWS project; AWS_PROFILE in the shell wins.
_root="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -z "${AWS_PROFILE:-}" && -f "$_root/.aws-profile" ]]; then export AWS_PROFILE="$(tr -d '[:space:]' < "$_root/.aws-profile")"; fi
STACK=frost-alert
SCHEDULES=(frost-nightly-1630-ist frost-close-night-0730-ist frost-truth-0930-ist frost-truth-1100-ist)

show() {
  for name in "${SCHEDULES[@]}"; do
    aws scheduler get-schedule --name "$name" --query '[Name, State, ScheduleExpression, ScheduleExpressionTimezone]' --output text
  done
}

case "${1:-status}" in
  status) show; exit 0 ;;
  on) want=true ;;
  off) want=false ;;
  *) echo "usage: $0 on|off|status" >&2; exit 2 ;;
esac

hhmm="$(TZ=Asia/Kolkata date +%H%M)"
if ((10#$hhmm >= 1615 && 10#$hhmm < 1645)); then
  echo "schedules: not between 16:15 and 16:45 IST" >&2
  exit 1
fi

account="$(aws sts get-caller-identity --query Account --output text)"
params=()
for key in $(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Parameters[].ParameterKey' --output text); do
  if [[ "$key" == SchedulesEnabled ]]; then
    params+=("ParameterKey=$key,ParameterValue=$want")
  else
    params+=("ParameterKey=$key,UsePreviousValue=true")
  fi
done
if out="$(aws cloudformation update-stack --stack-name "$STACK" --use-previous-template --parameters "${params[@]}" \
    --role-arn "arn:aws:iam::$account:role/frost-cfn-exec" \
    --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND 2>&1)"; then
  aws cloudformation wait stack-update-complete --stack-name "$STACK"
elif [[ "$out" != *"No updates are to be performed"* ]]; then
  echo "$out" >&2
  exit 1
fi
show
