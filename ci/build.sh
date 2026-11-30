#!/usr/bin/env bash
# Build ONCE and write dist/artifact.tar.gz. Fails closed until configured for this project.
set -euo pipefail
echo "ci/build.sh is not configured: replace it with your build that writes dist/artifact.tar.gz" >&2
exit 1
