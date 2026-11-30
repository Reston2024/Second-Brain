#!/usr/bin/env bash
# End-to-end smoke test of the dream pass on a synthetic vault, then canary_check on its telemetry.
set -euo pipefail
export DREAM_BASELINE_DIR="$(mktemp -d)"
v="$(./ci/verify-boot.sh)"
python3 dream/run.py --vault "$v" --run-id 2026-12-02-smoke --select --seed 1
cid="$(python3 -c "import json,sys; print(json.loads(open(sys.argv[1]).readline())['chunk_id'])" "$v/_meta/dream-runs/chunks.jsonl")"
cat > "$v/_meta/dream-runs/2026-12-02-smoke/candidates.json" <<EOF
[{"title": "Smoke proposal", "kind": "new-link", "target": "20-Projects/Seed.md",
  "claim": "Raw transcripts stay untouched.", "apply_action": "flag-only",
  "evidence": [{"chunk_id": "$cid", "quote": "keep raw transcripts untouched and only propose changes for review"}],
  "counter_evidence": "One statement in one chat.", "source_transcript": "Conversations/2026-12-02 Verify [v1].md"}]
EOF
python3 -c "import json,sys; print(json.dumps(json.load(open(sys.argv[1]))['selected']))" "$v/_meta/dream-runs/2026-12-02-smoke/selection.json" > "$v/_meta/dream-runs/2026-12-02-smoke/analyzed.json"
python3 dream/run.py --vault "$v" --run-id 2026-12-02-smoke
python3 tools/canary_check.py --policy project/canary-policy.yaml --telemetry "$v/_meta/dream-runs/2026-12-02-smoke/telemetry.json"
echo "verify-smoke: ok"
