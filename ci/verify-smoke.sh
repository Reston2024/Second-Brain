#!/usr/bin/env bash
# Exercise the one or two user flows that must never break (end-to-end, against the booted app).
# Replace at step 10. Keep it fast and reliable; save traces under evidence-pack/<sha>/ on failure.
set -euo pipefail
echo "ci/verify-smoke.sh is not configured: add the critical-flow smoke test" >&2
exit 1
