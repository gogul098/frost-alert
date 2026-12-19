#!/usr/bin/env bash
# Build and deploy the frost-alert stack, the way that works in this account (BUILD_PLAN section 0):
# CloudFormation cannot use the `aws login` session token, so the template is packaged to the artifacts
# bucket and deployed through the frost-cfn-exec role. `sam deploy --resolve-s3` does not work here.
#
# Parameters not given keep their deployed values, so armed schedules stay armed. Optional:
#   SCHEDULES_ENABLED=true|false   FROST_AREA_ADJUST=on|off   FROST_VOLUNTEER_CODES=a,b,c (secret, never committed)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export AWS_REGION=ap-southeast-2 AWS_DEFAULT_REGION=ap-southeast-2
# `.aws-profile` (git-ignored, one line) picks the AWS project; AWS_PROFILE in the shell wins.
if [[ -z "${AWS_PROFILE:-}" && -f "$ROOT/.aws-profile" ]]; then export AWS_PROFILE="$(tr -d '[:space:]' < "$ROOT/.aws-profile")"; fi
STACK=frost-alert
MAX_TEMPLATE_BYTES=51200

fail() { echo "deploy: $*" >&2; exit 1; }

hhmm="$(TZ=Asia/Kolkata date +%H%M)"
if ((10#$hhmm >= 1615 && 10#$hhmm < 1645)) && [[ -z "${FROST_FORCE_DEPLOY:-}" ]]; then
  fail "no deploys between 16:15 and 16:45 IST (the 16:30 run). FROST_FORCE_DEPLOY=1 overrides."
fi

ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
ARTIFACTS="frost-sam-artifacts-$ACCOUNT"
ROLE="arn:aws:iam::$ACCOUNT:role/frost-cfn-exec"

scripts/build.sh
sam build --template-file template.yaml --build-dir .aws-sam/build >/dev/null
sam package --template-file .aws-sam/build/template.yaml --s3-bucket "$ARTIFACTS" --s3-prefix "$STACK" \
  --output-template-file .aws-sam/packaged.yaml >/dev/null
size="$(wc -c < .aws-sam/packaged.yaml | tr -d ' ')"
((size < MAX_TEMPLATE_BYTES)) || fail "packaged template is $size bytes; it is sent inline and must stay under $MAX_TEMPLATE_BYTES"

status="$(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].StackStatus' --output text 2>/dev/null || echo NONE)"
if [[ "$status" == ROLLBACK_COMPLETE ]]; then
  echo "deploy: $STACK is ROLLBACK_COMPLETE (a failed first create); deleting it first"
  aws cloudformation delete-stack --stack-name "$STACK" --role-arn "$ROLE"
  aws cloudformation wait stack-delete-complete --stack-name "$STACK"
fi

sha="$(git rev-parse --short HEAD 2>/dev/null || echo dev)"
[[ -z "$(git status --porcelain 2>/dev/null)" ]] || sha="$sha-dirty"
overrides=("GitSha=$sha")
[[ -z "${SCHEDULES_ENABLED:-}" ]] || overrides+=("SchedulesEnabled=$SCHEDULES_ENABLED")
[[ -z "${FROST_AREA_ADJUST:-}" ]] || overrides+=("AreaAdjust=$FROST_AREA_ADJUST")
[[ -z "${FROST_FIELD_MODEL:-}" ]] || overrides+=("FieldModel=$FROST_FIELD_MODEL")
[[ -z "${FROST_FIELD_RETRAIN:-}" ]] || overrides+=("FieldRetrainEnabled=$FROST_FIELD_RETRAIN")
[[ -z "${FROST_PUSH_ALERTS:-}" ]] || overrides+=("PushAlerts=$FROST_PUSH_ALERTS")
[[ -z "${FROST_VOLUNTEER_CODES:-}" ]] || overrides+=("VolunteerCodes=$FROST_VOLUNTEER_CODES")

echo "deploy: $STACK ($size-byte template, ${overrides[*]//VolunteerCodes=*/VolunteerCodes=***})"
if ! aws cloudformation deploy --stack-name "$STACK" --template-file .aws-sam/packaged.yaml \
    --role-arn "$ROLE" --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND \
    --parameter-overrides "${overrides[@]}" --no-fail-on-empty-changeset; then
  echo "deploy: failed; latest failure events:" >&2
  aws cloudformation describe-stack-events --stack-name "$STACK" --max-items 40 \
    --query 'StackEvents[?contains(ResourceStatus, `FAILED`)].[LogicalResourceId, ResourceStatusReason]' --output text >&2
  exit 1
fi

aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Outputs[].[OutputKey, OutputValue]' --output text
