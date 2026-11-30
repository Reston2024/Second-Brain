#!/usr/bin/env bash
# Acceptance + unit tests for G3 (SP-001). Static safety checks on dream/ come first.
set -euo pipefail
if grep -rnE '\beval\(|\bexec\(|subprocess|os\.system|os\.popen|__import__|importlib|pickle|marshal|(import|from) (requests|urllib|http|httpx|aiohttp|socket|ftplib|smtplib)\b' dream/*.py; then
  echo "ci/test.sh: forbidden call in dream/ (no eval/exec/subprocess/network)" >&2; exit 1
fi
if grep -n 'duckdb.connect' dream/*.py | grep -v 'read_only=True'; then
  echo "ci/test.sh: duckdb.connect without read_only=True" >&2; exit 1
fi
python3 -m pytest tests/acceptance tests/unit -q
