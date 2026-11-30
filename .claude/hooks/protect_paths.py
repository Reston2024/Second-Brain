#!/usr/bin/env python3
"""PreToolUse hook: block agent edits that would bypass the gates.

- project/record.jsonl: always blocked (append only through tools/record.py).
- tests/acceptance/: blocked once G1 is approved and not reopened. To change
  acceptance tests, the owner reopens G1 (tools/record.py reopen G1 ...).

Exit 2 blocks the tool call and shows the reason to Claude; exit 0 defers to the
normal permission flow. This is a convenience layer: CODEOWNERS review and the
gatecheck hash comparison in CI are the controls that hold even if a hook is bypassed.
"""
import json
import os
import sys
from pathlib import Path

root = Path(os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())).resolve()
sys.path.insert(0, str(root / "tools"))

try:
    data = json.load(sys.stdin)
except json.JSONDecodeError:
    sys.exit(0)
tool_input = data.get("tool_input") or {}
raw = tool_input.get("file_path") or tool_input.get("notebook_path")
if not raw:
    sys.exit(0)
try:
    rel = Path(raw).resolve().relative_to(root).as_posix()
except ValueError:
    sys.exit(0)

if rel == "project/record.jsonl":
    print("Blocked: the project record is append-only. Use python3 tools/record.py.", file=sys.stderr)
    sys.exit(2)

if rel.startswith("tests/acceptance/"):
    try:
        import wf  # noqa: E402
        os.environ["B2P_ROOT"] = str(root)
        state = wf.gate_state(wf.read_record(root)).get("G1")
    except Exception as exc:  # fail closed if the record cannot be read
        print(f"Blocked: cannot read the gate record ({exc}).", file=sys.stderr)
        sys.exit(2)
    if state and state.get("kind") == "gate" and state.get("decision") == "approved":
        print("Blocked: acceptance tests are frozen by the G1 approval. Ask the owner to reopen G1 "
              "(python3 tools/record.py reopen G1 --by <owner> --note <why>).", file=sys.stderr)
        sys.exit(2)
sys.exit(0)
