#!/usr/bin/env bash
# deploy/rollback.sh <digest> - remove this digest from the canary and restore the last good version.
# Rehearse before G5 for Tier 3. Fails closed until configured.
set -euo pipefail
echo "deploy/rollback.sh is not configured for this project" >&2
exit 1
