"""End-to-end test of dream/run.py on a synthetic vault (no DuckDB: the sidecar supplies chunks)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
T = """---
source_conversation_id: x1
---
## Human — 2026-12-02T09:00

The dream pass must keep raw transcripts untouched and only propose changes for review.

## Claude — 2026-12-02T09:01

Agreed, proposals only.
"""


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _baseline(tmp_path, monkeypatch):
    monkeypatch.setenv("DREAM_BASELINE_DIR", str(tmp_path / "baseline"))


def run(*args, vault):
    return subprocess.run([sys.executable, str(ROOT / "dream" / "run.py"), "--vault", str(vault), *args],
                          capture_output=True, text=True)


def make_vault(tmp_path):
    v = tmp_path / "vault"
    (v / "Conversations").mkdir(parents=True)
    (v / "Conversations" / "2026-12-02 Test [x1].md").write_text(T, encoding="utf-8")
    (v / "20-Projects").mkdir()
    (v / "20-Projects" / "N.md").write_text("---\nmaturity: seed\n---\nn\n", encoding="utf-8")
    (v / "70-Connections").mkdir()
    return v


def test_select_then_finalize_writes_proposal_and_updates_state(tmp_path):
    v = make_vault(tmp_path)
    r = run("--run-id", "2026-12-02-a", "--select", "--seed", "3", vault=v)
    assert r.returncode == 0, r.stderr
    sel = json.loads((v / "_meta/dream-runs/2026-12-02-a/selection.json").read_text())
    assert sel["selected"] == ["Conversations/2026-12-02 Test [x1].md"] and sel["sampled"] == ["20-Projects/N.md"]
    rows = [json.loads(x) for x in (v / "_meta/dream-runs/chunks.jsonl").read_text().splitlines()]
    cid = rows[0]["chunk_id"]
    cand = {"title": "Proposals only rule", "kind": "new-link", "target": "20-Projects/N.md",
            "claim": "Raw transcripts stay untouched.", "apply_action": "flag-only",
            "evidence": [{"chunk_id": cid, "quote": "keep raw transcripts untouched and only propose changes for review"}],
            "counter_evidence": "Single statement in one chat.", "source_transcript": sel["selected"][0]}
    (v / "_meta/dream-runs/2026-12-02-a/candidates.json").write_text(json.dumps([cand]))
    (v / "_meta/dream-runs/2026-12-02-a/analyzed.json").write_text(json.dumps(sel["selected"]))
    r = run("--run-id", "2026-12-02-a", vault=v)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(list((v / "70-Connections").glob("G2-*.md"))) == 1
    state = json.loads((v / "_meta/dream-runs/state.json").read_text())
    assert state["processed"] == sel["selected"]
    tel = json.loads((v / "_meta/dream-runs/2026-12-02-a/telemetry.json").read_text())
    assert tel["canary"]["integrity_breaches"] == 0 and tel["canary"]["proposals_written"] == 1


def test_model_writing_into_notes_is_caught_as_breach(tmp_path):
    v = make_vault(tmp_path)
    assert run("--run-id", "2026-12-02-b", "--select", "--seed", "1", vault=v).returncode == 0
    (v / "20-Projects" / "N.md").write_text("tampered by the model", encoding="utf-8")
    (v / "_meta/dream-runs/2026-12-02-b/candidates.json").write_text("[]")
    (v / "_meta/dream-runs/2026-12-02-b/analyzed.json").write_text(json.dumps(["Conversations/2026-12-02 Test [x1].md"]))
    r = run("--run-id", "2026-12-02-b", vault=v)
    assert r.returncode == 3 and (v / "_meta/dream-runs/STOP").exists()
    assert not (v / "_meta/dream-runs/state.json").exists()
