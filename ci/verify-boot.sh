#!/usr/bin/env bash
# Boot the app for the verify skill. Replace at step 10 with your real start command and a
# readiness probe (for example: start the server, then poll /healthz until 200 or timeout).
set -euo pipefail
echo "ci/verify-boot.sh is not configured: add the start command and readiness probe" >&2
exit 1
