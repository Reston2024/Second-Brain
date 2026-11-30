#!/usr/bin/env bash
# deploy/canary.sh <digest> - deploy exactly this digest to the canary slice.
# Fails closed until configured for your deployment target.
set -euo pipefail
echo "deploy/canary.sh is not configured for this project" >&2
exit 1
