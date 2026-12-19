#!/usr/bin/env bash
set -eu
export PATH="$PWD/.sam-env/bin:$PATH" SAM_CLI_TELEMETRY=0 AWS_EC2_METADATA_DISABLED=true AWS_DEFAULT_REGION=ap-south-1
.venv/bin/python -m scripts.package_api
sam validate --lint
sam build
exec sam local start-api --port 8045 --warm-containers LAZY
