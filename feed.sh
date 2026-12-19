#!/usr/bin/env bash
# Manage only the private ingestion stack. Run from the repository root.
set -euo pipefail
export AWS_PROFILE=blindspot AWS_DEFAULT_REGION=ap-south-1 AWS_REGION=ap-south-1 AWS_PAGER=""
export PATH="$PWD/.sam-env/bin:$PATH" SAM_CLI_TELEMETRY=0
state=${1:-}
case "$state" in
  ENABLED|DISABLED) ;;
  *) echo "Usage: bash feed.sh ENABLED|DISABLED" >&2; exit 2 ;;
esac
if [[ "$state" == ENABLED ]]; then
  aws secretsmanager describe-secret --secret-id blindspot/openaq --query Name --output text
fi
.venv/bin/python -m scripts.package_feed
sam validate --template-file ingestion.yaml --lint
sam deploy --template-file ingestion.yaml --stack-name blindspot-feed --resolve-s3 \
  --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset \
  --parameter-overrides ScheduleState="$state"
