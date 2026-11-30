#!/usr/bin/env bash
# Acceptance tests for G3. Default: pytest over tests/acceptance. Replace for other stacks.
set -euo pipefail
if compgen -G "tests/acceptance/test_*.py" > /dev/null; then
  python3 -m pytest tests/acceptance -q
else
  echo "ci/test.sh: no runnable acceptance tests found; configure this script for your stack" >&2
  exit 1
fi
