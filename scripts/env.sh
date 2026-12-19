# Source me (bash or zsh): `source scripts/env.sh`. Exports the deployed stack's outputs and the settings
# the Lambdas get, so scripts can run package code from the laptop against the real tables and bucket.
FROST_ROOT="$(git rev-parse --show-toplevel)"
export FROST_ROOT AWS_REGION=ap-southeast-2 AWS_DEFAULT_REGION=ap-southeast-2
# A local, git-ignored file `.aws-profile` (one line: an AWS CLI profile name) picks the AWS project the scripts
# use; an AWS_PROFILE already set in the shell wins.
if [[ -z "${AWS_PROFILE:-}" && -f "$FROST_ROOT/.aws-profile" ]]; then
  export AWS_PROFILE="$(tr -d '[:space:]' < "$FROST_ROOT/.aws-profile")"
fi
_frost_outputs="$(aws cloudformation describe-stacks --stack-name frost-alert \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text)" || {
  echo "env.sh: cannot read stack frost-alert (deployed? signed in with aws login?)" >&2
  return 1
}
while read -r _key _value; do
  case "$_key" in
    ApiUrl) export API_URL="$_value" ;;
    WebUrl) export WEB_URL="$_value" ;;
    DataBucket) export BUCKET="$_value" ;;
    StateMachineArn) export STATE_MACHINE_ARN="$_value" ;;
    AmplifyAppId) export AMPLIFY_APP_ID="$_value" ;;
  esac
done <<< "$_frost_outputs"
unset _frost_outputs _key _value
# Tables use their default names (frost-<name>). Model files come from the checkout, not S3.
export PIPELINE_MODE=sfn MODEL_SOURCE=local VOICE_MODE="${VOICE_MODE:-polly}" VOICE_ID=Kajal VOICE_ENGINE=neural
export AREA_ADJUST="${AREA_ADJUST:-off}"
export FIELD_MODEL="${FIELD_MODEL:-off}"
export PUSH_ALERTS="${PUSH_ALERTS:-off}"
export PYTHONPATH="$FROST_ROOT/shared:$FROST_ROOT/services/farmers:$FROST_ROOT/services/forecast:$FROST_ROOT/services/forecast/model:$FROST_ROOT/services/advisory:$FROST_ROOT/web/api"
export FROST_PY="$FROST_ROOT/.venv/bin/python"
