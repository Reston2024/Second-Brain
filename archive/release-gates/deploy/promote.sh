#!/usr/bin/env bash
# deploy/promote.sh <digest> - expand the authorized digest to full traffic.
# Fails closed until configured for your deployment target.
set -euo pipefail
echo "deploy/promote.sh is not configured for this project" >&2
exit 1
